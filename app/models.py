"""SQLModel data models for Prophet News Lite.

Note: Relationships are kept simple (no back_populates) to maintain
compatibility across SQLModel/SQLAlchemy 2.x versions.
Use CRUD functions to query related objects explicitly.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class Source(SQLModel, table=True):
    """An RSS news source."""

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    url: str = Field(unique=True)         # RSS feed URL
    homepage: Optional[str] = None
    category: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Article(SQLModel, table=True):
    """A news article ingested from RSS."""

    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    url: str = Field(unique=True, index=True)
    excerpt: str = ""
    image_url: Optional[str] = None
    published_at: Optional[datetime] = None
    ingested_at: datetime = Field(default_factory=datetime.utcnow)

    source_id: Optional[int] = Field(default=None, foreign_key="source.id")


class Analysis(SQLModel, table=True):
    """Bias analysis result for an article."""

    id: Optional[int] = Field(default=None, primary_key=True)
    article_id: int = Field(foreign_key="article.id", unique=True, index=True)
    provider: str = "heuristic"

    bias_score: float = 0.0          # [-1, +1]  left < 0 < right
    confidence: int = 0              # [0, 100]
    bias_explanation: str = ""
    neutral_summary: str = ""
    left_perspective: str = ""
    right_perspective: str = ""

    created_at: datetime = Field(default_factory=datetime.utcnow)
