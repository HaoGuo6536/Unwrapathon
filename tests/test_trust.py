"""Fixed inputs for every hand-set trust dimension."""

import inspect
import math

import numpy as np
import pytest

from unwrapathon.contracts import EvidenceRecord, Provenance, Theme, VerificationResult
from unwrapathon.report import trust


def inputs():
    records = {}
    for i, (source, uri) in enumerate((("app_store", "https://example.org/review"),
                                        ("reddit", "http://example.org/post"))):
        records[str(i)] = EvidenceRecord(
            record_id=str(i), source_type=source, source_uri=uri,
            content="A sufficiently long customer observation", content_raw="original",
            content_hash="hash", timestamp_source=i * 20 * 86400, timestamp_ingested=0,
            provenance=Provenance(adapter="fixture", adapter_version="1", fetched_at=0, external_id=str(i)),
            near_duplicate_of="0" if i else None,
        )
    theme = Theme(theme_id="t", member_record_ids=["0", "1", "0"],
                  member_block_ids=["a", "b"], centroid=[1, 0])
    verification = VerificationResult(verdict="PARTIAL", checked=4, passed=1, explanation="fixture")
    return theme, records, verification


def test_formulas_fixed_inputs():
    theme, records, verification = inputs()
    result = trust.trust_breakdown(theme, records, verification, "app_store", 40 * 86400,
                                   block_embeddings={"a": np.array([3, 0]), "b": np.array([0, 2])})
    expected = {"source_reliability": 0.65, "temporal_freshness": math.exp(-1),
                "corroboration": 1 - math.exp(-1 / 20), "citation_quality": 0.25,
                "internal_consistency": 0.5, "provenance_integrity": 0.5}
    for key, value in expected.items():
        assert getattr(result, key) == pytest.approx(value)
    assert result.total == pytest.approx(sum(expected[k] * w for k, w in trust.TRUST_WEIGHTS.items()))


def test_weights_sum_to_one():
    assert sum(trust.TRUST_WEIGHTS.values()) == pytest.approx(1)
    assert list(trust.TRUST_FORMULAS) == list(trust.TRUST_WEIGHTS)
    assert trust.TRUST_LABEL == "heuristic trust (hand-set weights)"


def test_citation_quality_is_passed_over_checked():
    theme, records, verification = inputs()
    for checked, passed, expected in ((5, 2, 0.4), (0, 0, 0)):
        verification.checked, verification.passed = checked, passed
        assert trust.trust_breakdown(theme, records, verification, "app_store", 0).citation_quality == expected
    assert trust.trust_breakdown(theme, records, None, "app_store", 0).citation_quality == 0


def test_trust_scorer_contrast_comment():
    assert "# Contrast with UT-DOM src/knowledge/egks/trust_scorer.py:43–50 (citation quality weighted 0.1 there, 0.3 here; SPEC-001 §4.4)." in inspect.getsource(trust)


@pytest.mark.parametrize("source,expected", [("twitter_support", .8), ("app_store", .7),
                                             ("steam", .7), ("reddit", .6), ("youtube", .5)])
def test_source_constants(source, expected):
    theme, records, _ = inputs()
    records["0"].source_type = source
    theme.member_record_ids = ["0"]
    assert trust.trust_breakdown(theme, records, None, source, 0).source_reliability == expected


def test_empty_and_negative_cosines():
    theme = Theme(theme_id="empty", member_record_ids=[], member_block_ids=[], centroid=[])
    assert trust.trust_breakdown(theme, {}, None, "app_store", None).total == 0
    theme, records, _ = inputs()
    result = trust.trust_breakdown(theme, records, None, "app_store", 0,
                                   block_embeddings={"a": np.array([-1, 0]), "b": np.array([0, 0])})
    assert result.internal_consistency == 0
    records["0"].source_uri = "https://[invalid"
    records["1"].source_uri = "https:///missing-host"
    assert trust.trust_breakdown(theme, records, None, "app_store", 0).provenance_integrity == 0
