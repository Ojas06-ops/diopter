"""REST API routes for Prophet News Lite."""
from __future__ import annotations

import logging
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from app import crud, rss
from app.analysis import service as analysis_service
from app.db import get_session
from app.security import require_admin
from app.settings import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api")


# ---------------------------------------------------------------------------
# Public endpoints
# ---------------------------------------------------------------------------


@router.get("/articles")
def list_articles(
    q: Optional[str] = Query(default=None),
    source_id: Optional[int] = Query(default=None),
    limit: int = Query(default=30, le=100),
    offset: int = Query(default=0),
    session: Session = Depends(get_session),
):
    articles = crud.get_articles(session, query=q, source_id=source_id, limit=limit, offset=offset)
    result = []
    for a in articles:
        analysis = crud.get_analysis(session, a.id)
        result.append(
            {
                "id": a.id,
                "title": a.title,
                "url": a.url,
                "excerpt": a.excerpt[:200] if a.excerpt else "",
                "published_at": a.published_at.isoformat() if a.published_at else None,
                "source_id": a.source_id,
                "bias_score": analysis.bias_score if analysis else None,
                "confidence": analysis.confidence if analysis else None,
                "neutral_summary": analysis.neutral_summary if analysis else None,
            }
        )
    return result


@router.get("/articles/{article_id}")
def get_article(article_id: int, session: Session = Depends(get_session)):
    article = crud.get_article(session, article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found.")
    analysis = crud.get_analysis(session, article_id)
    return {
        "id": article.id,
        "title": article.title,
        "url": article.url,
        "excerpt": article.excerpt,
        "published_at": article.published_at.isoformat() if article.published_at else None,
        "source_id": article.source_id,
        "analysis": {
            "bias_score": analysis.bias_score,
            "confidence": analysis.confidence,
            "bias_explanation": analysis.bias_explanation,
            "neutral_summary": analysis.neutral_summary,
            "left_perspective": analysis.left_perspective,
            "right_perspective": analysis.right_perspective,
            "provider": analysis.provider,
        }
        if analysis
        else None,
    }


# ---------------------------------------------------------------------------
# Admin endpoints
# ---------------------------------------------------------------------------


@router.get("/admin/ollama-health", dependencies=[Depends(require_admin)])
def admin_ollama_health():
    """Check Ollama reachability, installed models, and a minimal chat to the configured model."""
    s = get_settings()
    base = s.ollama_url.rstrip("/")
    out: dict = {
        "ai_provider": s.ai_provider,
        "ollama_url": base,
        "ollama_model": s.ollama_model,
        "tags_reachable": False,
        "installed_models": [],
        "model_matches_config": False,
        "chat_ok": False,
        "chat_error": None,
        "hints": [],
    }
    if s.ai_provider.lower().strip() != "ollama":
        out["hints"].append("Set AI_PROVIDER=ollama in .env and restart the API server (not just the browser).")
        return out
    try:
        with httpx.Client(timeout=15.0, trust_env=False) as c:
            r = c.get(f"{base}/api/tags")
            r.raise_for_status()
            data = r.json()
        out["tags_reachable"] = True
        models = data.get("models") or []
        out["installed_models"] = [m.get("name") for m in models if m.get("name")]
        want = s.ollama_model.strip()
        out["model_matches_config"] = any(
            n == want or n.startswith(want + ":") for n in out["installed_models"]
        )
        if not out["model_matches_config"]:
            out["hints"].append(
                f"OLLAMA_MODEL is {want!r} but no matching name in `ollama list`. "
                "Use the exact tag, e.g. llama3.1:latest or mistral:latest."
            )
    except Exception as e:
        out["chat_error"] = repr(e)
        out["hints"].append(
            "Cannot reach Ollama at OLLAMA_URL. Start Ollama, or try OLLAMA_URL=http://127.0.0.1:11434 "
            "if localhost is hijacked by a proxy."
        )
        return out

    try:
        with httpx.Client(timeout=min(120.0, s.ollama_timeout), trust_env=False) as c:
            r = c.post(
                f"{base}/api/chat",
                json={
                    "model": want,
                    "messages": [{"role": "user", "content": "Reply with exactly: OK"}],
                    "stream": False,
                },
            )
        if r.status_code != 200:
            out["chat_error"] = f"HTTP {r.status_code}: {(r.text or '')[:500]}"
            out["hints"].append("Fix the model name or pull the model: ollama pull <name>")
            return out
        msg = r.json().get("message") or {}
        out["chat_ok"] = bool(msg.get("content"))
        if not out["chat_ok"]:
            out["chat_error"] = "Empty message.content in Ollama response"
    except Exception as e:
        out["chat_error"] = repr(e)

    if out["tags_reachable"] and out["model_matches_config"] and not out["chat_ok"]:
        out["hints"].append("Model is listed but chat failed — try: ollama run " + want)

    return out


@router.post("/admin/ingest", dependencies=[Depends(require_admin)])
def admin_ingest(session: Session = Depends(get_session)):
    """Ingest all RSS feeds."""
    result = rss.ingest_all(session)
    return {"status": "ok", **result}


@router.post("/admin/analyze-latest", dependencies=[Depends(require_admin)])
def admin_analyze_latest(
    n: int = Query(default=20, le=100),
    session: Session = Depends(get_session),
):
    """Analyze up to n latest unanalyzed articles."""
    articles = crud.get_latest_unanalyzed_articles(session, n=n)
    analyzed = 0
    errors = 0
    for article in articles:
        try:
            src = crud.get_source(session, article.source_id) if article.source_id else None
            result = analysis_service.analyze_article(article, source=src)
            crud.save_analysis(session, article.id, result.to_dict(), provider=result.provider)
            analyzed += 1
        except Exception as e:
            logger.error("Analysis failed for article %s: %s", article.id, e)
            errors += 1
    return {"status": "ok", "analyzed": analyzed, "errors": errors}


@router.post("/admin/analyze/{article_id}", dependencies=[Depends(require_admin)])
def admin_analyze_one(
    article_id: int,
    force: bool = Query(default=False),
    session: Session = Depends(get_session),
):
    """Analyze a specific article (skip if already analyzed unless force=true)."""
    article = crud.get_article(session, article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found.")

    existing = crud.get_analysis(session, article_id)
    if existing and not force:
        return {"status": "skipped", "reason": "Already analyzed. Use force=true to recompute."}

    src = crud.get_source(session, article.source_id) if article.source_id else None
    result = analysis_service.analyze_article(article, source=src)
    crud.save_analysis(session, article.id, result.to_dict(), provider=result.provider)
    return {"status": "ok", "article_id": article_id, **result.to_dict()}
