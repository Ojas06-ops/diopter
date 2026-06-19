"""RSS ingestion helpers for Prophet News Lite."""
from __future__ import annotations

import logging
import re
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Optional

import feedparser
from bs4 import BeautifulSoup
from sqlmodel import Session

from app import crud

logger = logging.getLogger(__name__)

EXCERPT_MAX = 800


def _strip_html(text: str) -> str:
    """Remove HTML tags and normalise whitespace."""
    if not text:
        return ""
    soup = BeautifulSoup(text, "html.parser")
    clean = soup.get_text(separator=" ")
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean


def _parse_date(entry) -> Optional[datetime]:
    for attr in ("published", "updated"):
        raw = getattr(entry, attr, None)
        if raw:
            try:
                return parsedate_to_datetime(raw).replace(tzinfo=None)
            except Exception:
                try:
                    return datetime.strptime(raw[:19], "%Y-%m-%dT%H:%M:%S")
                except Exception:
                    pass
    # feedparser may populate published_parsed
    if hasattr(entry, "published_parsed") and entry.published_parsed:
        import time as _time

        return datetime(*entry.published_parsed[:6])
    return None


def _get_image(entry) -> Optional[str]:
    # media_thumbnail
    if hasattr(entry, "media_thumbnail") and entry.media_thumbnail:
        return entry.media_thumbnail[0].get("url")
    # media_content
    if hasattr(entry, "media_content") and entry.media_content:
        return entry.media_content[0].get("url")
    # enclosures
    if hasattr(entry, "enclosures") and entry.enclosures:
        for enc in entry.enclosures:
            if enc.get("type", "").startswith("image"):
                return enc.get("href") or enc.get("url")
    return None


def fetch_feed(source) -> list[dict]:
    """Fetch and parse a single RSS source; return list of article dicts."""
    try:
        feed = feedparser.parse(source.url)
    except Exception as e:
        logger.error("Failed to fetch %s: %s", source.url, e)
        return []

    if feed.bozo and not feed.entries:
        logger.warning("Feed bozo error for %s: %s", source.url, feed.bozo_exception)
        return []

    items = []
    for entry in feed.entries:
        link = getattr(entry, "link", None) or getattr(entry, "id", None)
        if not link:
            continue

        title = _strip_html(getattr(entry, "title", "No title"))
        summary_raw = (
            getattr(entry, "summary", "")
            or getattr(entry, "description", "")
            or ""
        )
        if not summary_raw and hasattr(entry, "content") and entry.content:
            summary_raw = entry.content[0].get("value", "")

        excerpt = _strip_html(summary_raw)[:EXCERPT_MAX]

        items.append(
            {
                "title": title,
                "url": link,
                "excerpt": excerpt,
                "image_url": _get_image(entry),
                "published_at": _parse_date(entry),
                "source_id": source.id,
            }
        )
    return items


def ingest_all(session: Session) -> dict:
    """Ingest all sources in DB, return summary."""
    sources = crud.get_all_sources(session)
    total_added = 0
    failed = 0
    for src in sources:
        try:
            items = fetch_feed(src)
            added = crud.insert_articles_from_feed(session, items)
            total_added += added
            logger.info("Source %s: fetched %d, added %d new.", src.name, len(items), added)
        except Exception as e:
            logger.error("Error processing source %s: %s", src.name, e)
            failed += 1
    return {"sources_processed": len(sources), "articles_added": total_added, "failures": failed}
