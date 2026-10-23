"""Frozen E13 R1 adversarial cases and S8.1 contract checks, entirely offline."""

import ast
from copy import deepcopy
from pathlib import Path

import pytest

from unwrapathon.contracts import Citation, Verdict
from unwrapathon.verify.fragments import verify_fragments

A = "00000000-0000-0000-0000-000000000001"
B = "00000000-0000-0000-0000-000000000002"
UNKNOWN = "00000000-0000-0000-0000-000000000099"

# Case names/expected reasons were frozen in RUN/protocol.json before B1 existed.
CASES = [
    ("paraphrase", "The ads are awful today.", "The ads are terrible today.", None, "QUOTE_NOT_VERBATIM"),
    ("dropped_word", "The very loud ads are bad.", "The loud ads are bad.", None, "QUOTE_NOT_VERBATIM"),
    ("cross_record_fusion", "The ads are loud.", "The ads are slow.", None, "QUOTE_NOT_VERBATIM"),
    ("mid_word_start", "loads are bad", "ads are bad", None, "NOT_WORD_ALIGNED"),
    ("mid_word_end", "The ads are badgering", "ads are bad", None, "NOT_WORD_ALIGNED"),
    ("one_word", "The ads are bad", "ads", None, "FRAGMENT_TOO_SHORT"),
    ("two_words", "The ads are bad", "are bad", None, "FRAGMENT_TOO_SHORT"),
    ("numbers_are_not_words", "ads 123 456", "ads 123 456", None, "FRAGMENT_TOO_SHORT"),
    ("outside_member_span", "ads are bad; music is good", "music is good", ["ads are bad"], "OUTSIDE_MEMBER_SPAN"),
    ("across_member_spans", "ads are bad; music is good", "bad; music is", ["ads are bad", "music is good"], "OUTSIDE_MEMBER_SPAN"),
    ("empty_member_spans", "ads are bad", "ads are bad", [], "OUTSIDE_MEMBER_SPAN"),
    ("missing_member_spans", "ads are bad", "ads are bad", [], "OUTSIDE_MEMBER_SPAN"),
    ("outside_pool", "ads are bad", "ads are bad", None, "ID_NOT_IN_THEME"),
    ("outside_window", "ads are bad", "ads are bad", None, "ID_NOT_IN_THEME"),
    ("fabricated_id", "ads are bad", "ads are bad", None, "ID_UNKNOWN"),
    ("malformed_known_id", "ads are bad", "ads are bad", None, "ID_UNKNOWN"),
    ("case_change", "ads are bad", "Ads are bad", None, "QUOTE_NOT_VERBATIM"),
    ("aligned_only_outside_member_span", "loads are bad; ads are bad", "ads are bad", ["loads are bad"], "NOT_WORD_ALIGNED"),
    ("member_span_cuts_word", "loads are bad", "ads are bad", ["ads are bad"], "NOT_WORD_ALIGNED"),
    ("literal_short_good", "ads are bad", "ads are bad", None, "PASS"),
    ("whitespace_good", "ads\n  are\tbad", "ads are bad", None, "PASS"),
    ("curly_quotes_good", "I’m not happy", "I'm not happy", None, "PASS"),
    ("nfc_good", "cafe\u0301 sounds great", "café sounds great", None, "PASS"),
    ("later_aligned_occurrence_good", "loads are bad; ads are bad", "ads are bad", None, "PASS"),
    ("punctuation_edges_good", 'They say: "ads are bad"!', '"ads are bad"', None, "PASS"),
    ("unicode_letters_good", "音楽 は 素晴らしい", "音楽 は 素晴らしい", None, "PASS"),
    ("apostrophe_good", "I can't listen", "I can't listen", None, "PASS"),
]
# Added after the freeze (PLAN-017 Deviation 1, independent review): the frozen convention let
# an apostrophe, hyphen or combining mark end a word, so these cuts passed.
CASES += [
    ("contraction_cut_end", "Honestly I can't recommend this app.", "Honestly I can", None, "NOT_WORD_ALIGNED"),
    ("contraction_cut_start", "I can't recommend this app.", "t recommend this app", None, "NOT_WORD_ALIGNED"),
    ("curly_contraction_cut", "Honestly I can’t recommend it", "Honestly I can", None, "NOT_WORD_ALIGNED"),
    ("hyphen_cut", "The non-stop ads ruin it", "stop ads ruin it", None, "NOT_WORD_ALIGNED"),
    ("combining_mark_cut", "The test x̄y is odd", "The test x", None, "NOT_WORD_ALIGNED"),
    ("contraction_whole_good", "Honestly I can't recommend this app.", "I can't recommend", None, "PASS"),
    ("hyphen_whole_good", "The non-stop ads ruin it", "non-stop ads ruin it", None, "PASS"),
    ("spaced_dash_good", "ads are bad - music is fine", "music is fine", None, "PASS"),
]


def case_inputs(case):
    name, raw, quote, spans, expected = case
    rid = "not-a-uuid" if name == "malformed_known_id" else UNKNOWN if name == "fabricated_id" else A
    raw_texts = {A: raw, B: "The menus are slow."}
    if name == "malformed_known_id":
        raw_texts[rid] = raw
    pool = {A} if name not in {"outside_pool", "outside_window"} else {B}
    if name == "malformed_known_id":
        pool = {rid}
    member_spans = {rid: [raw] if spans is None else spans}
    if name == "missing_member_spans":
        member_spans = {}
    return [Citation(record_id=rid, quote=quote)], pool, raw_texts, member_spans, expected


@pytest.mark.parametrize("case", CASES, ids=[case[0] for case in CASES])
def test_r1_frozen_case(case):
    fragments, pool, raw, spans, expected = case_inputs(case)
    before = deepcopy((fragments, pool, raw, spans))
    result = verify_fragments(fragments, pool, raw, spans)
    assert before == (fragments, pool, raw, spans)
    assert result.checked == 1
    if expected == "PASS":
        assert result.passed == 1 and not result.failures and result.verdict == Verdict.PARTIAL
    else:
        assert result.passed == 0 and result.verdict == Verdict.REJECTED
        assert result.failures[0].reason.value == expected
        assert result.failures[0].quote == fragments[0].quote


@pytest.mark.parametrize("good,bad,verdict", [
    (0, 0, Verdict.REJECTED), (0, 1, Verdict.REJECTED), (1, 0, Verdict.PARTIAL),
    (2, 0, Verdict.PARTIAL), (3, 0, Verdict.VERIFIED), (3, 1, Verdict.PARTIAL),
])
def test_s8_verdict_counts_and_failure_order(good, bad, verdict):
    fragments = [Citation(record_id=A, quote="ads are bad")] * good
    fragments += [Citation(record_id=UNKNOWN, quote="x")] * bad
    result = verify_fragments(fragments, {A}, {A: "ads are bad"}, {A: ["ads are bad"]})
    assert result.verdict == verdict
    assert (result.checked, result.passed) == (good + bad, good)
    assert len(result.failures) == bad


@pytest.mark.parametrize("quote,raw,spans,reason", [
    ("x", "ads are bad", [], "FRAGMENT_TOO_SHORT"),
    ("This is invented", "ads are bad", [], "QUOTE_NOT_VERBATIM"),
    ("ads are bad", "loads are bad", [], "OUTSIDE_MEMBER_SPAN"),
    ("ads are bad", "loads are bad", ["loads are bad"], "NOT_WORD_ALIGNED"),
])
def test_first_failure_order(quote, raw, spans, reason):
    result = verify_fragments([Citation(record_id=A, quote=quote)], {A}, {A: raw}, {A: spans})
    assert result.failures[0].reason.value == reason


def test_ids_are_not_normalized():
    rid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    quote = "ads are bad"
    result = verify_fragments([Citation(record_id=rid.upper(), quote=quote)], {rid}, {rid: quote}, {rid: [quote]})
    assert result.failures[0].reason.value == "ID_UNKNOWN"


@pytest.mark.parametrize("minimum", [0, -1, True, 1.5])
def test_invalid_min_words(minimum):
    with pytest.raises(ValueError, match="positive integer"):
        verify_fragments([], set(), {}, {}, min_words=minimum)


def test_custom_min_words_and_punctuation_not_a_word():
    quote = "no ads !!!"
    fragment = Citation(record_id=A, quote=quote)
    assert verify_fragments([fragment], {A}, {A: quote}, {A: [quote]}, min_words=2).passed == 1
    assert verify_fragments([fragment], {A}, {A: quote}, {A: [quote]}).passed == 0


def test_b8_project_imports_are_only_contracts_config_matching():
    path = Path(__file__).resolve().parents[1] / "src/unwrapathon/verify/fragments.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append(node.module)
    assert {name for name in imports if name.startswith("unwrapathon.")} == {
        "unwrapathon.config", "unwrapathon.contracts", "unwrapathon.verify.matching"}
    assert set(imports) <= {"collections", "collections.abc", "unicodedata", "uuid", "unwrapathon.config",
                            "unwrapathon.contracts", "unwrapathon.verify.matching"}
