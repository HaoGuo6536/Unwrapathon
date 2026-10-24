"""SDK-free persisted labelling models shared by the pipeline and report API."""

from typing import Any

from pydantic import BaseModel, Field

from unwrapathon.contracts import ThemeLabel, VerificationResult


class LabelAttempt(BaseModel):
    theme_id: str
    attempt: int
    model_requested: str
    model_served: str | None = None
    fell_back: bool = False
    stop_reason: str | None = None
    refusal_category: str | None = None
    label: ThemeLabel | None = None
    verification: VerificationResult
    limit_warnings: list[str] = Field(default_factory=list)
    usage: dict[str, Any] = Field(default_factory=dict)
    cache_hit: bool = False
    error: str | None = None
    api_calls: int = 0
    skipped_small_child: bool = False
