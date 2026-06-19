"""Abstract base class for analysis providers."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from app.analysis.schemas import AnalysisResult
from app.models import Article, Source


class BaseAnalyzer(ABC):
    """All analyzers must implement this interface."""

    @abstractmethod
    def analyze(self, article: Article, source: Optional[Source] = None) -> AnalysisResult:
        """Analyze an article and return structured results."""
        ...
