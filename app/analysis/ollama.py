"""Ollama provider — uses /api/chat with structured JSON when supported."""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Optional

import httpx
from pydantic import ValidationError

from app.analysis.base import BaseAnalyzer
from app.analysis.heuristic import HeuristicAnalyzer
from app.analysis.schemas import AnalysisResult
from app.models import Article, Source
from app.settings import get_settings

logger = logging.getLogger(__name__)

# JSON Schema for Ollama structured outputs (Ollama 0.5+). Falls back to format: "json" if rejected.
ANALYSIS_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "bias_score": {
            "type": "number",
            "description": "Political lean of the article text from -1.0 (left) to +1.0 (right).",
        },
        "confidence": {
            "type": "integer",
            "description": "Confidence 0-100 in the bias assessment.",
        },
        "bias_explanation": {
            "type": "string",
            "description": "2-4 sentences citing specific wording, framing, sourcing, or omissions.",
        },
        "neutral_summary": {
            "type": "string",
            "description": "Factual summary: one short paragraph, then newline, then 4-6 lines starting with '- '.",
        },
        "left_perspective": {
            "type": "string",
            "description": "Progressive-leaning reading of the story; start with 'Supporters may argue...'; 200+ words; use bullets.",
        },
        "right_perspective": {
            "type": "string",
            "description": "Conservative-leaning reading; start with 'Critics may worry...'; 200+ words; use bullets.",
        },
    },
    "required": [
        "bias_score",
        "confidence",
        "bias_explanation",
        "neutral_summary",
        "left_perspective",
        "right_perspective",
    ],
}

SYSTEM_PROMPT = """You analyze news excerpts for media bias and competing political readings.

Rules:
- Base every claim on the provided title and excerpt; quote or paraphrase concrete phrases when useful.
- bias_score: use the full [-1, +1] range from evidence (word choice, whose voices lead, what is omitted, causal framing). Do not default to 0 without justification.
- confidence: lower when the excerpt is too short or apolitical to tell.
- neutral_summary: lead with a tight neutral paragraph, then exactly 4-6 bullet lines, each starting with "- ".
- left_perspective: MUST begin with the exact phrase "Supporters may argue". Then explain how progressive readers would read the piece (equity, collective action, regulation, rights, international cooperation, etc.) with 3-5 bullet lines starting with "- ".
- right_perspective: MUST begin with the exact phrase "Critics may worry". Then explain how conservative readers would read it (liberty, markets, tradition, sovereignty, skepticism of elite institutions, fiscal restraint, etc.) with 3-5 bullet lines starting with "- ".
- Each perspective should be substantive (at least ~200 words including bullets) and must not copy the other side's bullet list; they should disagree in emphasis where politics allows.
- Output must be a single JSON object only — no markdown fences, no commentary."""

USER_TEMPLATE = """Publication: {publication}

Title: {title}

Excerpt:
{excerpt}

Return one JSON object with keys: bias_score, confidence, bias_explanation, neutral_summary, left_perspective, right_perspective."""


def _strip_code_fence(text: str) -> str:
    text = text.strip()
    m = re.match(r"^```(?:json)?\s*\n?(.*?)\n?```\s*$", text, re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return text


def _extract_json_object(text: str) -> str:
    """Take raw model output and return a substring that should parse as one JSON object."""
    text = _strip_code_fence(text)
    start = text.find("{")
    if start < 0:
        return text
    depth = 0
    for i, ch in enumerate(text[start:], start=start):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    return text[start:]


def _parse_model_json(content: str) -> dict[str, Any]:
    blob = _extract_json_object(content)
    return json.loads(blob)


class OllamaAnalyzer(BaseAnalyzer):
    """Calls local Ollama via /api/chat. Falls back to heuristic if unavailable or unparseable."""

    def __init__(self) -> None:
        settings = get_settings()
        base = settings.ollama_url.rstrip("/")
        self._chat_url = base + "/api/chat"
        self._model = settings.ollama_model
        self._timeout = settings.ollama_timeout
        self._fallback = HeuristicAnalyzer()

    def _post_chat(self, payload: dict[str, Any]) -> str:
        # trust_env=False: corporate HTTP(S)_PROXY often breaks localhost to Ollama on Windows.
        with httpx.Client(timeout=self._timeout, trust_env=False) as client:
            resp = client.post(self._chat_url, json=payload)
            resp.raise_for_status()
        body = resp.json()
        msg = body.get("message") or {}
        content = msg.get("content")
        if not content:
            raise ValueError("Ollama response missing message.content")
        return content

    def _build_payload(self, user_content: str, structured: bool) -> dict[str, Any]:
        fmt: str | dict[str, Any] = ANALYSIS_JSON_SCHEMA if structured else "json"
        return {
            "model": self._model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            "stream": False,
            "format": fmt,
            "options": {
                "temperature": 0.35,
                "num_predict": 8192,
                "top_p": 0.9,
            },
        }

    def _call_ollama(self, title: str, excerpt: str, publication: str) -> AnalysisResult:
        user_content = USER_TEMPLATE.format(
            publication=publication,
            title=title,
            excerpt=excerpt or "(no excerpt)",
        )
        for structured in (True, False):
            payload = self._build_payload(user_content, structured=structured)
            content: str | None = None
            try:
                content = self._post_chat(payload)
                data = _parse_model_json(content)
                result = AnalysisResult(**data)
                result.provider = "ollama"
                return result
            except httpx.HTTPStatusError as e:
                body = (e.response.text or "")[:1200]
                logger.error(
                    "Ollama HTTP %s: %s",
                    e.response.status_code,
                    body or e,
                )
                if structured and e.response.status_code == 400:
                    logger.info("Ollama rejected JSON schema format; retrying with format=json.")
                    continue
                if structured:
                    logger.warning("Retrying with loose JSON mode after HTTP error.")
                    continue
                raise
            except (httpx.HTTPError, json.JSONDecodeError, ValueError, TypeError, ValidationError) as e:
                if isinstance(e, json.JSONDecodeError):
                    logger.error(
                        "Ollama JSON parse failed: %s (content prefix: %r)",
                        e,
                        (content or "")[:400],
                    )
                elif isinstance(e, ValidationError):
                    logger.error("Ollama output failed validation: %s", e)
                if structured:
                    logger.warning(
                        "Ollama structured call failed (%s); retrying with loose JSON mode.",
                        e,
                    )
                    continue
                raise

    def analyze(self, article: Article, source: Optional[Source] = None) -> AnalysisResult:
        try:
            publication = source.name if source else "Unknown"
            result = self._call_ollama(article.title, article.excerpt or "", publication)
            logger.info("Ollama analysis succeeded for article %s.", article.id)
            return result
        except Exception as e:
            logger.error(
                "Ollama analysis failed for article %s — using heuristic. Error: %r. "
                "Check GET /api/admin/ollama-health (with admin token). Common fixes: Ollama running, "
                "OLLAMA_MODEL matches `ollama list`, use 127.0.0.1 if localhost proxy issues.",
                article.id,
                e,
                exc_info=True,
            )
            fallback_result = self._fallback.analyze(article, source=source)
            fallback_result.provider = "heuristic"
            return fallback_result
