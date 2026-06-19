"""Pydantic schemas for analysis input/output."""
from __future__ import annotations

from pydantic import BaseModel, field_validator


class AnalysisResult(BaseModel):
    bias_score: float = 0.0
    confidence: int = 0
    bias_explanation: str = ""
    neutral_summary: str = ""
    left_perspective: str = ""
    right_perspective: str = ""
    provider: str = "heuristic"

    @field_validator("bias_explanation", "neutral_summary", "left_perspective", "right_perspective", mode="before")
    @classmethod
    def coerce_text_fields(cls, v):
        if v is None:
            return ""
        if isinstance(v, list):
            return "\n".join(str(x).strip() for x in v if x is not None)
        return str(v).strip()

    @field_validator("bias_score", mode="before")
    @classmethod
    def clamp_bias(cls, v):
        try:
            v = float(v)
        except (TypeError, ValueError):
            v = 0.0
        return max(-1.0, min(1.0, v))

    @field_validator("confidence", mode="before")
    @classmethod
    def clamp_confidence(cls, v):
        try:
            v = int(v)
        except (TypeError, ValueError):
            v = 0
        return max(0, min(100, v))

    def to_dict(self) -> dict:
        return self.model_dump()
