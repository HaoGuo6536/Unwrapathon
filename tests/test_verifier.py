"""E4 adversarial cases, exact normalisation rules, and pure verifier checks."""

import ast
from copy import deepcopy
from pathlib import Path
from uuid import UUID

import pytest
from fixtures.adversarial_citations import (
    A1,
    A2,
    A3,
    A4,
    B1,
    BAD_CASES,
    BOUNDARY_QUOTE,
    EXACT,
    GOOD_CASES,
    MEMBER_RECORD_IDS,
    RAW_TEXTS,
    UNKNOWN,
)

from unwrapathon.config import Settings
from unwrapathon.contracts import (
    Citation,
    CitationFailure,
    EvidenceRecord,
    FailureReason,
    Provenance,
    SourceType,
    Theme,
    ThemeLabel,
    Verdict,
)
from unwrapathon.verify import match_normalise, verify, verify_theme


def make_label(citations: list[Citation]) -> ThemeLabel:
    return ThemeLabel(label="Playback issues", summary="Playback is unreliable.",
                      citations=citations, confidence=0.99)


@pytest.mark.parametrize("citation,reason", [
    pytest.param(citation, reason, id=name) for name, citation, reason in BAD_CASES
])
def test_e4_bad_caught(citation: Citation, reason: FailureReason) -> None:
    result = verify(make_label([citation]), MEMBER_RECORD_IDS, RAW_TEXTS)
    assert result.verdict is Verdict.REJECTED
    assert (result.checked, result.passed) == (1, 0)
    assert result.failures == [CitationFailure(**citation.model_dump(), reason=reason)]
    assert result.explanation == f"0/1 passed; {reason.value}×1"


@pytest.mark.parametrize("citation", [
    pytest.param(citation, id=name) for name, citation in GOOD_CASES
])
def test_e4_good_pass(citation: Citation) -> None:
    result = verify(make_label([citation]), MEMBER_RECORD_IDS, RAW_TEXTS)
    assert result.verdict is Verdict.PARTIAL
    assert (result.checked, result.passed, result.failures) == (1, 1, [])
    assert result.explanation == "1/1 passed"


@pytest.mark.parametrize("good,bad,verdict", [
    (3, 0, Verdict.VERIFIED), (2, 0, Verdict.PARTIAL), (1, 0, Verdict.PARTIAL),
    (3, 1, Verdict.PARTIAL), (0, 3, Verdict.REJECTED), (0, 0, Verdict.REJECTED),
])
def test_verdict_rules(good: int, bad: int, verdict: Verdict) -> None:
    citations = [case[1] for case in GOOD_CASES[:good]] + [BAD_CASES[0][1]] * bad
    result = verify(make_label(citations), MEMBER_RECORD_IDS, RAW_TEXTS)
    assert result.verdict is verdict
    assert (result.checked, result.passed) == (good + bad, good)
    assert len(result.failures) == bad
    if not citations:
        assert result.explanation == "0/0 passed; no citations"


@pytest.mark.parametrize("record_id,quote,reason", [
    (UNKNOWN, "0123456789", FailureReason.ID_UNKNOWN),
    ("rec-123", "0123456789", FailureReason.ID_UNKNOWN),
    (B1, "0123456789", FailureReason.ID_NOT_IN_THEME),
    (A1, "not here", FailureReason.QUOTE_TOO_SHORT),
])
def test_check_order(record_id: str, quote: str, reason: FailureReason) -> None:
    result = verify(make_label([Citation(record_id=record_id, quote=quote)]),
                    MEMBER_RECORD_IDS, RAW_TEXTS)
    assert [failure.reason for failure in result.failures] == [reason]


def test_malformed_id_in_dataset_still_unknown() -> None:
    citation = Citation(record_id="rec-123", quote=EXACT.quote)
    result = verify(make_label([citation]), ["rec-123"], {"rec-123": EXACT.quote})
    assert result.failures[0].reason is FailureReason.ID_UNKNOWN


def test_uuid_spelling_is_not_repaired() -> None:
    citation = Citation(record_id=A1.upper(), quote=EXACT.quote)
    assert UUID(citation.record_id) == UUID(A1)
    result = verify(make_label([citation]), MEMBER_RECORD_IDS, RAW_TEXTS)
    assert result.failures[0].reason is FailureReason.ID_UNKNOWN


def test_explanation_enum_order_and_failure_input_order() -> None:
    bad = [BAD_CASES[index][1] for index in (9, 0, 8, 4, 1)]
    result = verify(make_label([EXACT] * 3 + bad), MEMBER_RECORD_IDS, RAW_TEXTS)
    assert result.explanation == (
        "3/8 passed; ID_NOT_IN_THEME×1, ID_UNKNOWN×1, "
        "QUOTE_NOT_VERBATIM×2, QUOTE_TOO_SHORT×1"
    )
    assert [(f.record_id, f.quote) for f in result.failures] == [
        (c.record_id, c.quote) for c in bad
    ]
    result = verify(make_label([EXACT] * 3 + [BAD_CASES[i][1] for i in (4, 0)]),
                    MEMBER_RECORD_IDS, RAW_TEXTS)
    assert result.explanation == "3/5 passed; ID_NOT_IN_THEME×1, QUOTE_NOT_VERBATIM×1"


@pytest.mark.parametrize("members", [list(MEMBER_RECORD_IDS), set(MEMBER_RECORD_IDS),
                                     frozenset(MEMBER_RECORD_IDS)])
def test_membership_collections(members) -> None:
    assert verify(make_label([EXACT]), members, RAW_TEXTS).passed == 1


def test_duplicate_citations_count_as_specified() -> None:
    assert verify(make_label([EXACT] * 3), MEMBER_RECORD_IDS, RAW_TEXTS).verdict is Verdict.VERIFIED


@pytest.mark.parametrize("confidence", [0.0, 1.0])
def test_confidence_is_not_a_gate(confidence: float) -> None:
    label = make_label([EXACT] * Settings().citations_min)
    label.confidence = confidence
    assert verify(label, MEMBER_RECORD_IDS, RAW_TEXTS).verdict is Verdict.VERIFIED


def test_length_measured_after_normalisation() -> None:
    assert len(BOUNDARY_QUOTE) == Settings().quote_min_chars == 25
    quote = BOUNDARY_QUOTE[:24].replace(" ", "  ")
    assert len(quote) >= 25 and len(match_normalise(quote)) == 24
    result = verify(make_label([Citation(record_id=A1, quote=quote)]),
                    MEMBER_RECORD_IDS, RAW_TEXTS)
    assert result.failures[0].reason is FailureReason.QUOTE_TOO_SHORT
    quote = "é" * 24
    result = verify(make_label([Citation(record_id=A1, quote="e\u0301" * 24)]), [A1], {A1: quote})
    assert result.failures[0].reason is FailureReason.QUOTE_TOO_SHORT


@pytest.mark.parametrize("source,expected", [
    ("cafe\u0301", "café"), ("café", "café"),
    ("  A\n\t\r\v\f\u00a0B  ", " A B "),
    ("MiXeD... …\u200b!", "MiXeD... …\u200b!"), ("", ""),
    *((char, "'") for char in "‘’‚‛"),
    *((char, '"') for char in "“”„‟"),
])
def test_match_normalise(source: str, expected: str) -> None:
    assert match_normalise(source) == expected
    assert match_normalise(expected) == expected


@pytest.mark.parametrize("quote", [
    " " + EXACT.quote, EXACT.quote.upper(), EXACT.quote.replace("update", "updates"),
    EXACT.quote.replace("update", "up\u200bdate"), EXACT.quote.replace("keeps", "…"),
])
def test_no_extra_matching_rules(quote: str) -> None:
    result = verify(make_label([Citation(record_id=A1, quote=quote)]), [A1], {A1: EXACT.quote})
    assert result.failures[0].reason is FailureReason.QUOTE_NOT_VERBATIM


def make_records() -> dict[str, EvidenceRecord]:
    return {
        record_id: EvidenceRecord(
            record_id=record_id, source_type=SourceType.APP_STORE,
            source_uri=f"https://example.com/reviews/{record_id}",
            content="Normalised content deliberately must not be used for matching.",
            content_raw=text, content_hash="fixture", timestamp_source=0.0,
            timestamp_ingested=0.0, provenance=Provenance(
                adapter="fixture", adapter_version="1", fetched_at=0.0, external_id=record_id,
            ),
        ) for record_id, text in RAW_TEXTS.items()
    }


def test_verify_theme_uses_all_raw_records_and_does_not_mutate() -> None:
    theme = Theme(theme_id="A", member_block_ids=[], member_record_ids=list(MEMBER_RECORD_IDS))
    records = make_records()
    label = make_label([EXACT] * 3 + [BAD_CASES[4][1], BAD_CASES[5][1]])
    before = deepcopy((label, theme, records))
    result = verify_theme(label, theme, records)
    assert result == verify(label, theme.member_record_ids, RAW_TEXTS)
    assert [failure.reason for failure in result.failures] == [
        FailureReason.ID_NOT_IN_THEME, FailureReason.QUOTE_NOT_VERBATIM,
    ]
    assert (label, theme, records) == before
    assert theme.verification is None


def test_inputs_not_mutated() -> None:
    label, members, raw = deepcopy((make_label([EXACT, BAD_CASES[0][1]]),
                                    list(MEMBER_RECORD_IDS), RAW_TEXTS))
    before = deepcopy((label, members, raw))
    first = verify(label, members, raw)
    assert verify(label, members, raw) == first
    assert (label, members, raw) == before
    first.failures[0].quote = "Changed only in result"
    assert (label, members, raw) == before


def test_fixture_ids_are_uuid5() -> None:
    assert set(MEMBER_RECORD_IDS) == {A1, A2, A3, A4}
    assert set(RAW_TEXTS) == {*MEMBER_RECORD_IDS, B1}
    assert UNKNOWN not in RAW_TEXTS
    assert all(UUID(record_id).version == 5 for record_id in (*RAW_TEXTS, UNKNOWN))


def test_no_model_imports() -> None:
    forbidden = {"anthropic", "google", "httpx", "requests", "urllib", "socket",
                 "sentence_transformers", "torch"}
    directory = Path(__file__).resolve().parents[1] / "src/unwrapathon/verify"
    violations = []
    for path in sorted(directory.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            for name in names:
                if name.split(".")[0] in forbidden:
                    violations.append((str(path), node.lineno, name))
    assert not violations, violations


def test_import_loads_no_model_or_network_modules() -> None:
    import subprocess
    import sys

    code = ("import sys, unwrapathon.verify; "
            "print(','.join(sorted({m.split('.')[0] for m in sys.modules})))")
    loaded = set(subprocess.run([sys.executable, "-c", code], check=True, capture_output=True,
                                text=True).stdout.strip().split(","))
    assert not loaded & {"anthropic", "google", "httpx", "requests", "urllib", "socket",
                         "sentence_transformers", "torch"}


def test_non_string_record_id_is_rejected_not_raised() -> None:
    bad = Citation.model_construct(record_id=None, quote="x" * 30)
    label = ThemeLabel.model_construct(label="l", summary="s", citations=[bad], confidence=0.5)
    result = verify(label, MEMBER_RECORD_IDS, RAW_TEXTS)
    assert result.failures[0].reason is FailureReason.ID_UNKNOWN


@pytest.mark.parametrize("spans,passed", [
    ([EXACT.quote], 1), (["The other half of this split review belongs elsewhere."], 0),
    ([EXACT.quote[:20], EXACT.quote[20:]], 0), ([], 0),
])
def test_member_span_must_contain_entire_quote(spans, passed):
    label = make_label([EXACT])
    before = deepcopy((label, spans))
    result = verify(label, MEMBER_RECORD_IDS, RAW_TEXTS, member_spans={A1: spans})
    assert result.passed == passed
    if not passed:
        assert result.failures[0].reason is FailureReason.OUTSIDE_MEMBER_SPAN
        assert result.explanation == "0/1 passed; OUTSIDE_MEMBER_SPAN×1"
    assert (label, spans) == before
    assert verify(label, MEMBER_RECORD_IDS, RAW_TEXTS, member_spans={}).passed == 0


def test_member_quote_with_edge_whitespace_stays_in_scope():
    raw = "Ads interrupt every single song now. Shuffle keeps repeating the same five songs."
    label = make_label([Citation(record_id=A1, quote="Ads interrupt every single song now. ")])
    spans = {A1: ["Ads interrupt every single song now."]}
    assert verify(label, [A1], {A1: raw}).passed == 1
    assert verify(label, [A1], {A1: raw}, member_spans=spans).passed == 1
    other = make_label([Citation(record_id=A1, quote="Shuffle keeps repeating the same five songs. ")])
    assert verify(other, [A1], {A1: raw + " "}, member_spans=spans) \
        .failures[0].reason is FailureReason.OUTSIDE_MEMBER_SPAN


def test_member_span_uses_only_s8_normalisations():
    raw = 'The “cafe\u0301” keeps\n\tplaying when the screen locks.'
    quote = 'The "café" keeps playing when the screen locks.'
    label = make_label([Citation(record_id=A1, quote=quote)])
    assert verify(label, [A1], {A1: raw}, member_spans={A1: [raw]}).passed == 1
    # Zero-width removal is ingestion-only, NOT an extra matching normalisation.
    assert verify(label, [A1], {A1: quote}, member_spans={A1: [quote.replace("keeps", "ke\u200beps")]}) \
        .failures[0].reason is FailureReason.OUTSIDE_MEMBER_SPAN


@pytest.mark.parametrize("citation", [case[1] for case in (*BAD_CASES, *GOOD_CASES)])
def test_e4_explicit_none_is_byte_identical(citation):
    label = make_label([citation])
    assert verify(label, MEMBER_RECORD_IDS, RAW_TEXTS).model_dump_json() == verify(
        label, MEMBER_RECORD_IDS, RAW_TEXTS, member_spans=None).model_dump_json()


def test_span_check_is_last_and_explanation_keeps_enum_order():
    citations = [EXACT, *(case[1] for case in BAD_CASES)]
    legacy = verify(make_label(citations), MEMBER_RECORD_IDS, RAW_TEXTS)
    scoped = verify(make_label(citations), MEMBER_RECORD_IDS, RAW_TEXTS, member_spans={})
    assert scoped.failures[1:] == legacy.failures
    assert scoped.explanation.endswith(", OUTSIDE_MEMBER_SPAN×1")


def test_verify_theme_scopes_when_block_metadata_exists():
    from unwrapathon.contracts import Block
    from unwrapathon.ingest.normalise import normalise

    records = make_records()
    record = records[A1]
    record.content = normalise(record.content_raw)
    record.blocks = [Block(block_id="other", record_id=A1, ordinal=0, char_start=0,
                           char_end=len(record.content), text=record.content)]
    theme = Theme(theme_id="split", member_block_ids=["missing"], member_record_ids=[A1])
    assert verify_theme(make_label([EXACT]), theme, records).failures[0].reason \
        is FailureReason.OUTSIDE_MEMBER_SPAN
    theme.member_block_ids = ["other"]
    assert verify_theme(make_label([EXACT]), theme, records).passed == 1
