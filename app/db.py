"""Database engine and initialization for Prophet News Lite."""
from __future__ import annotations

from pathlib import Path

from sqlmodel import Session, SQLModel, create_engine

from app.settings import get_settings

_engine = None


def get_engine():
    global _engine
    if _engine is None:
        settings = get_settings()
        db_url = settings.database_url
        # Ensure data/ directory exists for SQLite
        if db_url.startswith("sqlite"):
            db_file = db_url.split("///")[-1]
            Path(db_file).parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(db_url, echo=False, connect_args={"check_same_thread": False})
    return _engine


def init_db() -> None:
    """Create all tables."""
    # Import models so SQLModel registers them
    import app.models  # noqa: F401

    SQLModel.metadata.create_all(get_engine())


def get_session():
    """FastAPI dependency that yields a DB session."""
    with Session(get_engine()) as session:
        yield session
