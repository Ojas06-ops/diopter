"""CRUD helpers for Prophet News Lite."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

from sqlmodel import Session, select

from app.models import Analysis, Article, Source

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------


def get_all_sources(session: Session) -> list[Source]:
    return list(session.exec(select(Source).order_by(Source.name)).all())


def get_source_by_url(session: Session, url: str) -> Optional[Source]:
    return session.exec(select(Source).where(Source.url == url)).first()


def get_source(session: Session, source_id: int) -> Optional[Source]:
    return session.get(Source, source_id)


def upsert_sources_from_seed(session: Session, seed_path: Optional[Path] = None) -> int:
    """Load sources from seed_sources.json and insert any missing ones."""
    if seed_path is None:
        seed_path = Path(__file__).parent / "seed_sources.json"
    with open(seed_path, encoding="utf-8") as f:
        seed = json.load(f)

    added = 0
    for item in seed:
        existing = get_source_by_url(session, item["url"])
        if existing is None:
            src = Source(**item)
            session.add(src)
            added += 1
    session.commit()
    logger.info("Seeded %d new sources.", added)
    return added


# ---------------------------------------------------------------------------
# Articles
# ---------------------------------------------------------------------------


def get_articles(
    session: Session,
    query: Optional[str] = None,
    source_id: Optional[int] = None,
    limit: int = 30,
    offset: int = 0,
) -> list[Article]:
    stmt = select(Article)
    if source_id is not None:
        stmt = stmt.where(Article.source_id == source_id)
    if query:
        q = f"%{query}%"
        from sqlmodel import or_

        stmt = stmt.where(
            or_(
                Article.title.ilike(q),  # type: ignore[union-attr]
                Article.excerpt.ilike(q),  # type: ignore[union-attr]
            )
        )
    stmt = stmt.order_by(Article.published_at.desc()).offset(offset).limit(limit)  # type: ignore[union-attr]
    return list(session.exec(stmt).all())


def get_article(session: Session, article_id: int) -> Optional[Article]:
    return session.get(Article, article_id)


def get_article_by_url(session: Session, url: str) -> Optional[Article]:
    return session.exec(select(Article).where(Article.url == url)).first()


def insert_articles_from_feed(session: Session, items: list[dict]) -> int:
    """Deduplicate by URL and insert new articles."""
    added = 0
    for item in items:
        if get_article_by_url(session, item["url"]):
            continue
        article = Article(**item)
        session.add(article)
        added += 1
    session.commit()
    return added


def get_latest_unanalyzed_articles(session: Session, n: int = 20) -> list[Article]:
    """Return articles that have no Analysis row yet."""
    analyzed_ids = list(session.exec(select(Analysis.article_id)).all())
    stmt = (
        select(Article)
        .order_by(Article.published_at.desc())  # type: ignore[union-attr]
        .limit(n * 5)
    )
    rows = list(session.exec(stmt).all())
    result = [a for a in rows if a.id not in analyzed_ids]
    return result[:n]


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------


def get_analysis(session: Session, article_id: int) -> Optional[Analysis]:
    return session.exec(select(Analysis).where(Analysis.article_id == article_id)).first()


def save_analysis(session: Session, article_id: int, data: dict, provider: str = "heuristic") -> Analysis:
    existing = get_analysis(session, article_id)
    if existing:
        for k, v in data.items():
            if hasattr(existing, k):
                setattr(existing, k, v)
        existing.provider = provider
        session.add(existing)
    else:
        row = {k: v for k, v in data.items() if k != "provider"}
        obj = Analysis(article_id=article_id, provider=provider, **row)
        session.add(obj)
    session.commit()
    return get_analysis(session, article_id)  # type: ignore[return-value]
