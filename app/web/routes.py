"""Web (HTML) routes for Prophet News Lite."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session

from app import crud
from app.db import get_session

TEMPLATES_DIR = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter()


def _bias_label(score: Optional[float]) -> str:
    if score is None:
        return "Unknown"
    if score <= -0.4:
        return "Left"
    if score <= -0.1:
        return "Lean Left"
    if score < 0.1:
        return "Center"
    if score < 0.4:
        return "Lean Right"
    return "Right"


def _bias_color(score: Optional[float]) -> str:
    if score is None:
        return "gray"
    if score <= -0.3:
        return "blue"
    if score < 0.1:
        return "purple"
    return "red"


templates.env.globals["bias_label"] = _bias_label
templates.env.globals["bias_color"] = _bias_color


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------


@router.get("/", response_class=HTMLResponse)
def home(
    request: Request,
    q: Optional[str] = Query(default=None),
    source_id: Optional[int] = Query(default=None),
    session: Session = Depends(get_session),
):
    articles = crud.get_articles(session, query=q, source_id=source_id, limit=30)
    sources = crud.get_all_sources(session)

    # Build articles with analysis + source objects
    source_map = {s.id: s for s in sources}
    articles_with_analysis = []
    for a in articles:
        analysis = crud.get_analysis(session, a.id)
        source = source_map.get(a.source_id) if a.source_id else None
        articles_with_analysis.append((a, analysis, source))

    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "articles_with_analysis": articles_with_analysis,
            "sources": sources,
            "q": q or "",
            "selected_source_id": source_id,
        },
    )


@router.get("/article/{article_id}", response_class=HTMLResponse)
def article_detail(article_id: int, request: Request, session: Session = Depends(get_session)):
    article = crud.get_article(session, article_id)
    if article is None:
        return HTMLResponse("<h1>Article not found</h1>", status_code=404)
    analysis = crud.get_analysis(session, article_id)
    source = crud.get_source(session, article.source_id) if article.source_id else None
    return templates.TemplateResponse(
        "article.html",
        {
            "request": request,
            "article": article,
            "analysis": analysis,
            "source": source,
        },
    )


@router.get("/sources", response_class=HTMLResponse)
def sources_page(request: Request, session: Session = Depends(get_session)):
    sources = crud.get_all_sources(session)
    return templates.TemplateResponse(
        "sources.html",
        {"request": request, "sources": sources},
    )


@router.get("/about", response_class=HTMLResponse)
def about_page(request: Request):
    return templates.TemplateResponse("about.html", {"request": request})


# ---------------------------------------------------------------------------
# HTMX partial endpoints
# ---------------------------------------------------------------------------


@router.get("/search", response_class=HTMLResponse)
def search_partial(
    request: Request,
    q: Optional[str] = Query(default=None),
    source_id: Optional[int] = Query(default=None),
    session: Session = Depends(get_session),
):
    """Return article list partial for HTMX search/filter."""
    articles = crud.get_articles(session, query=q, source_id=source_id, limit=30)
    sources = crud.get_all_sources(session)
    source_map = {s.id: s for s in sources}
    articles_with_analysis = []
    for a in articles:
        analysis = crud.get_analysis(session, a.id)
        source = source_map.get(a.source_id) if a.source_id else None
        articles_with_analysis.append((a, analysis, source))

    return templates.TemplateResponse(
        "partials/article_list.html",
        {
            "request": request,
            "articles_with_analysis": articles_with_analysis,
        },
    )
