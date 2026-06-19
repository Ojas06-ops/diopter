"""Application settings loaded from environment variables."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root
load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")


class Settings:
    admin_token: str = os.getenv("ADMIN_TOKEN", "changeme")
    ai_provider: str = os.getenv("AI_PROVIDER", "heuristic")
    ollama_url: str = os.getenv("OLLAMA_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3")
    ollama_timeout: float = float(os.getenv("OLLAMA_TIMEOUT", "180"))
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./data/app.db")


@lru_cache
def get_settings() -> Settings:
    return Settings()
