"""Shared evidence, theme, and verification contracts."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class SourceType(StrEnum):
    REDDIT = "reddit"
    APP_STORE = "app_store"
    YOUTUBE = "youtube"
    TWITTER_SUPPORT = "twitter_support"
    STEAM = "steam"


# Shape borrowed from UT-DOM src/knowledge/egks/contracts.py:39, 413–430 (VerificationVerdict, VerificationResult).
class Verdict(StrEnum):
    VERIFIED = "VERIFIED"
    PARTIAL = "PARTIAL"
    REJECTED = "REJECTED"


class FailureReason(StrEnum):
    ID_NOT_IN_THEME = "ID_NOT_IN_THEME"
    ID_UNKNOWN = "ID_UNKNOWN"
    QUOTE_NOT_VERBATIM = "QUOTE_NOT_VERBATIM"
    QUOTE_TOO_SHORT = "QUOTE_TOO_SHORT"
    OUTSIDE_MEMBER_SPAN = "OUTSIDE_MEMBER_SPAN"
    FRAGMENT_TOO_SHORT = "FRAGMENT_TOO_SHORT"
    NOT_WORD_ALIGNED = "NOT_WORD_ALIGNED"


class RawItem(BaseModel):
    source_type: SourceType
    source_uri: str
    external_id: str
    author_hash: str
    text: str
    source_timestamp: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class Provenance(BaseModel):
    adapter: str
    adapter_version: str
    fetched_at: float
    external_id: str


# Names borrowed from UT-DOM src/knowledge/egks/contracts.py:59–75 (TrustBreakdown).
class TrustBreakdown(BaseModel):
    source_reliability: float
    temporal_freshness: float
    corroboration: float
    citation_quality: float
    internal_consistency: float
    provenance_integrity: float
    total: float


class Block(BaseModel):
    block_id: str
    record_id: str
    ordinal: int
    char_start: int
    char_end: int
    text: str
    embedding: list[float] | None = Field(default=None, exclude=True)
    theme_id: str | None = None


# Shape borrowed from UT-DOM src/knowledge/egks/contracts.py:97–135 (EvidenceRecord).
class EvidenceRecord(BaseModel):
    record_id: str
    source_type: SourceType
    source_uri: str
    content: str
    content_raw: str
    content_hash: str
    timestamp_source: float
    timestamp_ingested: float
    provenance: Provenance
    embedding: list[float] | None = Field(default=None, exclude=True)
    trust: TrustBreakdown | None = None
    blocks: list[Block] = Field(default_factory=list)
    near_duplicate_of: str | None = None


class TemporalState(BaseModel):
    bucket_seconds: int
    origin: float
    n: list[int] = Field(default_factory=list)
    x: list[float] = Field(default_factory=list)
    s: list[float] = Field(default_factory=list)
    a: list[float] = Field(default_factory=list)
    e: list[float] = Field(default_factory=list)
    emerging: bool = False
    fading: bool = False
    emerging_score: float = 0.0
    rank_score: float | None = None


class Citation(BaseModel):
    record_id: str
    quote: str


class ThemeLabel(BaseModel):
    label: str
    summary: str
    citations: list[Citation]
    confidence: float


class CitationFailure(BaseModel):
    record_id: str
    quote: str
    reason: FailureReason


# Shape borrowed from UT-DOM src/knowledge/egks/contracts.py:413–430 (VerificationResult).
class VerificationResult(BaseModel):
    verdict: Verdict
    checked: int
    passed: int
    failures: list[CitationFailure] = Field(default_factory=list)
    explanation: str


class Theme(BaseModel):
    theme_id: str
    member_block_ids: list[str]
    member_record_ids: list[str]
    centroid: list[float] = Field(default_factory=list)
    parent_theme_id: str | None = None
    bucket_counts: dict[int, int] = Field(default_factory=dict)
    state: TemporalState | None = None
    label: ThemeLabel | None = None
    verification: VerificationResult | None = None
