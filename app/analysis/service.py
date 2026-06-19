"""Analysis service — provider selection and orchestration."""
from __future__ import annotations

import logging
from typing import Optional

from app.analysis.base import BaseAnalyzer
from app.analysis.schemas import AnalysisResult
from app.models import Article, Source
from app.settings import get_settings

logger = logging.getLogger(__name__)


def _get_provider() -> BaseAnalyzer:
    """Build analyzer from current env each time so .env / AI_PROVIDER changes apply after restart.

    (We avoid a process-wide cache so switching AI_PROVIDER does not stick until restart.)"""
    settings = get_settings()
    provider_name = settings.ai_provider.lower().strip()

    if provider_name == "ollama":
        from app.analysis.ollama import OllamaAnalyzer

        logger.info("Using Ollama provider (model: %s, url: %s).", settings.ollama_model, settings.ollama_url)
        return OllamaAnalyzer()
    from app.analysis.heuristic import HeuristicAnalyzer

    logger.info("Using Heuristic provider (AI_PROVIDER=%r).", settings.ai_provider)
    return HeuristicAnalyzer()


def analyze_article(article: Article, source: Optional[Source] = None) -> AnalysisResult:
    """Run analysis via configured provider."""
    provider = _get_provider()
    return provider.analyze(article, source=source)
