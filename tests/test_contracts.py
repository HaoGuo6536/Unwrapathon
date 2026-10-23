"""Contract serialization and schema compatibility checks."""

import hashlib
import json
from typing import Any

import pytest
from pydantic import BaseModel

from unwrapathon import contracts as c

RECORD_ID = "3d66ac5e-53e8-59e5-9097-7469fe7df2db"
TEXT = "The latest update keeps signing me out of the app."
PROVENANCE = c.Provenance(
    adapter="app_store", adapter_version="1.0", fetched_at=1792533600.0,
    external_id="review-123",
)
TRUST = c.TrustBreakdown(
    source_reliability=0.7, temporal_freshness=0.9, corroboration=0.6,
    citation_quality=0.75, internal_consistency=0.8, provenance_integrity=1.0,
    total=0.7775,
)
BLOCK = c.Block(
    block_id=f"{RECORD_ID}:0", record_id=RECORD_ID, ordinal=0,
    char_start=0, char_end=len(TEXT), text=TEXT, embedding=[0.6, 0.8],
    theme_id="theme-login",
)
RECORD = c.EvidenceRecord(
    record_id=RECORD_ID, source_type=c.SourceType.APP_STORE,
    source_uri="https://play.google.com/store/apps/details?id=example.app",
    content=TEXT, content_raw=TEXT,
    content_hash=hashlib.sha256(TEXT.encode("utf-8")).hexdigest(),
    timestamp_source=1792447200.0, timestamp_ingested=1792533600.0,
    provenance=PROVENANCE, embedding=[0.6, 0.8], trust=TRUST, blocks=[BLOCK],
    near_duplicate_of="8b87fd72-b0a1-508e-92c8-783eb6f28409",
)
STATE = c.TemporalState(
    bucket_seconds=604800, origin=1791842400.0, n=[5, 20], x=[0.05, 0.2],
    s=[0.05, 0.068], a=[0.88, 0.88], e=[0.0, 2.94], emerging=True,
    fading=False, emerging_score=2.94, rank_score=0.7,
)
CITATION = c.Citation(record_id=RECORD_ID, quote=TEXT)
LABEL = c.ThemeLabel(
    label="Repeated sign-outs", summary="Users lose their sessions after updating.",
    citations=[CITATION] * 3, confidence=0.9,
)
FAILURE = c.CitationFailure(
    record_id=RECORD_ID, quote="It logs everyone out every minute.",
    reason=c.FailureReason.QUOTE_NOT_VERBATIM,
)
VERIFICATION = c.VerificationResult(
    verdict=c.Verdict.PARTIAL, checked=4, passed=3, failures=[FAILURE],
    explanation="One quote was paraphrased.",
)
THEME = c.Theme(
    theme_id="theme-login", member_block_ids=[BLOCK.block_id],
    member_record_ids=[RECORD_ID], centroid=[0.6, 0.8], parent_theme_id="theme-account",
    bucket_counts={0: 5, 1: 20}, state=STATE, label=LABEL, verification=VERIFICATION,
)
EXAMPLES = [
    c.RawItem(
        source_type=c.SourceType.APP_STORE, source_uri=RECORD.source_uri,
        external_id="review-123", author_hash="salted-author-digest", text=TEXT,
        source_timestamp=RECORD.timestamp_source,
        metadata={"adapter_version": "1.0", "fetched_at": PROVENANCE.fetched_at},
    ),
    PROVENANCE, TRUST, BLOCK, RECORD, STATE, CITATION, LABEL, FAILURE, VERIFICATION, THEME,
]


def assert_no_embedding(value: Any) -> None:
    if isinstance(value, dict):
        assert "embedding" not in value
        for child in value.values():
            assert_no_embedding(child)
    elif isinstance(value, list):
        for child in value:
            assert_no_embedding(child)


@pytest.mark.parametrize("instance", EXAMPLES, ids=lambda model: type(model).__name__)
def test_round_trip(instance: BaseModel) -> None:
    serialized = instance.model_dump_json()
    restored = type(instance).model_validate_json(serialized)
    assert_no_embedding(json.loads(serialized))
    # Embeddings are deliberately lossy; every persisted field must survive unchanged.
    assert restored == type(instance).model_validate(instance.model_dump())
    assert restored.model_dump_json() == serialized
    if isinstance(instance, c.Theme):
        assert json.loads(serialized)["centroid"] == [0.6, 0.8]
        assert restored.bucket_counts == {0: 5, 1: 20}
    if isinstance(restored, (c.Block, c.EvidenceRecord)):
        assert restored.embedding is None
    if isinstance(restored, c.EvidenceRecord):
        assert restored.blocks[0].embedding is None


def test_round_trip_covers_every_model() -> None:
    models = {
        value for value in vars(c).values()
        if isinstance(value, type) and issubclass(value, BaseModel) and value is not BaseModel
    }
    assert {type(instance) for instance in EXAMPLES} == models


def test_enums_match_spec() -> None:
    assert {v.value for v in c.SourceType} == {
        "reddit", "app_store", "youtube", "twitter_support", "steam",
    }
    assert {v.value for v in c.Verdict} == {"VERIFIED", "PARTIAL", "REJECTED"}
    assert {v.value for v in c.FailureReason} == {
        "ID_NOT_IN_THEME", "ID_UNKNOWN", "QUOTE_NOT_VERBATIM", "QUOTE_TOO_SHORT",
        "OUTSIDE_MEMBER_SPAN",  # PLAN-012 change 11
        "FRAGMENT_TOO_SHORT", "NOT_WORD_ALIGNED",  # PLAN-017 B1, fragment verifier only
    }
    assert all(isinstance(v, str) for enum in (c.SourceType, c.Verdict, c.FailureReason)
               for v in enum)
    # StrEnum: formatting yields the value, so f"{source_type}:{id}" keys are stable.
    assert f"{c.SourceType.APP_STORE}" == str(c.SourceType.APP_STORE) == "app_store"
    assert f"{c.Verdict.VERIFIED}" == "VERIFIED"
    assert f"{c.FailureReason.ID_UNKNOWN}" == "ID_UNKNOWN"


def test_trust_dimensions() -> None:
    assert list(c.TrustBreakdown.model_fields) == [
        "source_reliability", "temporal_freshness", "corroboration", "citation_quality",
        "internal_consistency", "provenance_integrity", "total",
    ]


def test_mutable_defaults_are_independent() -> None:
    first = c.Theme(theme_id="one", member_block_ids=[], member_record_ids=[])
    second = c.Theme(theme_id="two", member_block_ids=[], member_record_ids=[])
    first.centroid.append(1.0)
    first.bucket_counts[0] = 1
    assert second.centroid == [] and second.bucket_counts == {}
    first_record = c.EvidenceRecord.model_validate(RECORD.model_dump(exclude={"blocks"}))
    second_record = c.EvidenceRecord.model_validate(RECORD.model_dump(exclude={"blocks"}))
    first_record.blocks.append(BLOCK)
    assert second_record.blocks == []
    first_state = c.TemporalState(bucket_seconds=86400, origin=0.0)
    second_state = c.TemporalState(bucket_seconds=86400, origin=0.0)
    for name in ("n", "x", "s", "a", "e"):
        getattr(first_state, name).append(1)
        assert getattr(second_state, name) == []


def test_theme_label_keeps_violating_output() -> None:
    label = c.ThemeLabel(
        label="word " * 9, summary="word " * 61, citations=[], confidence=0.5,
    )
    assert c.ThemeLabel.model_validate_json(label.model_dump_json()) == label
    assert "author_hash" not in c.EvidenceRecord.model_fields
    assert "duplicate_count" not in c.EvidenceRecord.model_fields
