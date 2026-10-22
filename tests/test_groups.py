"""Offline grouping, citation provenance, retry/cache and file-stage integration."""

import asyncio
import json
from collections import Counter
from types import SimpleNamespace

import numpy as np
import pytest
from fixtures.style_variants import STYLES, make_corpus
from fixtures.synthetic_topics import TOPICS
from test_label import Fake, gemini, no_network  # noqa: F401 -- Shared network guard fixture.
from test_run_artifact import make_dataset

from unwrapathon import paths
from unwrapathon.config import Settings
from unwrapathon.contracts import (
    EvidenceRecord,
    Theme,
    ThemeLabel,
    Verdict,
    VerificationResult,
)
from unwrapathon.group.stage import run_stage
from unwrapathon.ingest.spans import build_member_spans
from unwrapathon.io import read_jsonl, write_json_atomic, write_jsonl_atomic
from unwrapathon.label import run as label_run
from unwrapathon.label.prompt import build_group_prompt
from unwrapathon.report.run_artifact import build_run
from unwrapathon.temporal.detector import DetectorParams
from unwrapathon.temporal.gate import HeadParams
from unwrapathon.temporal.stage import group_states
from unwrapathon.temporal.stage import run_stage as temporal_stage
from unwrapathon.themes.groups import (
    TAU_GROUP,
    TAU_GROUP_RAW,
    ThemeGroup,
    _merge_raw_groups,
    group_id_for,
    group_themes,
)
from unwrapathon.verify.verifier import verify


class Vectors:
    model_name = "actual-embed"
    encoding_scheme = "single_text_v1"

    def __init__(self, vectors):
        self.vectors = np.asarray(vectors)
        self.texts = []

    def encode(self, texts):
        self.texts.extend(texts)
        return self.vectors


def labelled(theme_id, verdict=Verdict.VERIFIED):
    return Theme(theme_id=theme_id, member_block_ids=[], member_record_ids=[],
                 label=ThemeLabel(label=theme_id, summary="Some topic.", citations=[], confidence=.9),
                 verification=VerificationResult(verdict=verdict, checked=3, passed=3,
                                                 explanation="test grouping input"))


def test_unlabelled_rejected_and_children_not_clustered():
    themes = [labelled("a"), labelled("b", Verdict.PARTIAL), labelled("c"),
              labelled("bad", Verdict.REJECTED), labelled("none"), labelled("unchecked"), labelled("child")]
    themes[-3].label = None
    themes[-2].verification = None
    themes[-1].parent_theme_id = "a"
    vectors = Vectors([[1, 0], [1, 0], [0, 1]])
    groups = group_themes(themes, vectors)
    assert {tuple(group.theme_ids) for group in groups} == {("a", "b"), ("c",), ("bad",), ("none",), ("unchecked",)}
    assert vectors.texts == ["a. Some topic.", "b. Some topic.", "c. Some topic."]


def test_style_variants_merge_and_ids_ignore_input_order():
    rows = make_corpus()
    assert Counter((row.topic, row.style) for row in rows) == {
        (topic, style): 20 for topic in range(8) for style in STYLES}
    assert all(row.timestamp > 0 for row in rows)
    themes = [labelled(f"{topic}_{style}") for topic in range(8) for style in STYLES]
    vectors = np.array([np.eye(8)[int(theme.theme_id[0])]
                        for theme in sorted(themes, key=lambda theme: theme.theme_id)])
    first = group_themes(themes, Vectors(vectors))
    second = group_themes(list(reversed(themes)), Vectors(vectors))
    assert first == second and len(first) == len(TOPICS)
    assert all(len(group.theme_ids) == 3 and len({tid[0] for tid in group.theme_ids}) == 1 for group in first)
    assert group_id_for(["a", "bc"]) != group_id_for(["ab", "c"])


def test_fixed_cut_is_similarity_not_distance():
    assert TAU_GROUP == .45
    vectors = [[1, 0], [.5, np.sqrt(.75)], [-1, 0], [-.5, -np.sqrt(.75)]]
    groups = group_themes([labelled(tid) for tid in "abcd"], Vectors(vectors))
    assert {tuple(group.theme_ids) for group in groups} == {("a", "b"), ("c", "d")}


@pytest.mark.parametrize("similarity,expected", [
    (.46, {("a", "b"), ("c", "d")}), (.44, {("a",), ("b",), ("c",), ("d",)})])
def test_cut_boundary_at_tau(similarity, expected):
    # u, w, -u, -w already have zero mean, so centring leaves cos(u, w) = similarity.
    w = [similarity, np.sqrt(1 - similarity ** 2)]
    vectors = [[1, 0], w, [-1, 0], [-w[0], -w[1]]]
    groups = group_themes([labelled(tid) for tid in "abcd"], Vectors(vectors))
    assert {tuple(group.theme_ids) for group in groups} == expected


@pytest.mark.parametrize("vectors,expected", [([[1, 1], [1, 1]], 1), ([[0, 0], [0, 0]], 2)])
def test_zero_centred_vectors_use_raw_direction_if_available(vectors, expected):
    assert len(group_themes([labelled("a"), labelled("b")], Vectors(vectors))) == expected


@pytest.mark.parametrize("similarity,expected", [(.7399, 2), (.7401, 1)])
def test_raw_second_pass_cut_boundary(similarity, expected):
    assert TAU_GROUP_RAW == .74
    vectors = [[1, 0], [similarity, np.sqrt(1 - similarity ** 2)]]
    groups = group_themes([labelled("a"), labelled("b")], Vectors(vectors))
    assert len(groups) == expected  # The centred two-theme pass is antipodal.


def test_frequent_topic_component_is_retained_in_second_pass():
    vectors = np.column_stack([np.ones(6), .2 * np.eye(6)])
    centered = vectors - vectors.mean(axis=0)
    unit = centered / np.linalg.norm(centered, axis=1, keepdims=True)
    assert np.max((unit @ unit.T)[np.triu_indices(6, 1)]) < TAU_GROUP
    themes = [labelled(str(i)) for i in range(6)]
    groups = group_themes(themes, Vectors(vectors))
    assert [group.theme_ids for group in groups] == [[str(i) for i in range(6)]]
    assert groups[0].label is None and groups[0].verification is None
    assert groups[0].group_id == group_id_for([str(i) for i in range(6)])


def test_second_pass_averages_all_members_not_seed_groups():
    similarities = np.eye(5)
    similarities[:3, 3] = similarities[3, :3] = .95
    similarities[:3, 4] = similarities[4, :3] = .65
    similarities[3, 4] = similarities[4, 3] = .90
    assert _merge_raw_groups([[0, 1, 2], [3], [4]], similarities) == [[0, 1, 2, 3], [4]]


def test_second_pass_preserves_seeds_and_does_not_follow_one_high_pair():
    similarities = np.array([[1, .7, .62], [.7, 1, .80], [.62, .80, 1]])
    assert _merge_raw_groups([[0, 1], [2]], similarities) == [[0, 1], [2]]


def test_second_pass_inclusive_cut_and_canonical_ties():
    similarities = np.array([[1, .74, .74], [.74, 1, 0], [.74, 0, 1]])
    assert _merge_raw_groups([[2], [1], [0]], similarities) == [[0, 1], [2]]


def test_zero_raw_vectors_cannot_merge_via_centering():
    groups = group_themes([labelled(tid) for tid in "abcd"], Vectors([[0, 0], [0, 0], [1, 0], [1, 0]]))
    assert {tuple(g.theme_ids) for g in groups} == {("a",), ("b",), ("c", "d")}


def test_duplicate_ids_fail_before_encoding():
    with pytest.raises(ValueError, match="unique"):
        group_themes([labelled("a"), labelled("a")], Vectors([]))


def test_empty_and_singleton_do_not_load_model():
    def forbidden(*args):
        raise AssertionError("model unnecessary")
    embedder = SimpleNamespace(encode=forbidden)
    assert group_themes([], embedder) == []
    theme = labelled("one")
    group = group_themes([theme], embedder)[0]
    assert group.label == theme.label and group.verification == theme.verification


@pytest.mark.parametrize("vectors", [[[np.nan, 0], [0, 1]], [[1, 0]], [[], []]])
def test_invalid_vectors_fail_closed(vectors):
    with pytest.raises(ValueError, match="finite and row-aligned"):
        group_themes([labelled("a"), labelled("b")], Vectors(vectors))


@pytest.fixture
def group_inputs(tmp_path, monkeypatch):
    directory = make_dataset(tmp_path, monkeypatch)
    records = {r.record_id: r for r in read_jsonl(directory / "records.jsonl", EvidenceRecord)}
    # Model-generated fixture outputs are loaded and reverified by build_run.
    themes = build_run("fixture").themes
    write_json_atomic(paths.cache_dir("gate") / "gate_params.json",
                      DetectorParams(head=HeadParams(c=1)).to_dict())
    temporal_stage("fixture")
    return directory, themes, records


def test_group_label_retry_cache_and_union_verification(group_inputs, monkeypatch):
    _, themes, records = group_inputs
    members = [themes[0], themes[1]]
    group = ThemeGroup(group_id=group_id_for([t.theme_id for t in members]),
                       theme_ids=[t.theme_id for t in members])
    # Record 4 belongs to the second member only. A group must accept it.
    chosen = [list(records.values())[i] for i in (0, 2, 4)]
    good = {"label": "Downloads stop", "summary": "Playback stops.", "confidence": .7,
            "citations": [{"record_id": r.record_id, "quote": r.content_raw} for r in chosen]}
    bad = {**good, "citations": [*good["citations"][:2], {"record_id": chosen[2].record_id,
                                                        "quote": "A fabricated quote of sufficient length."}]}
    seen = []
    def observed(label, member_ids, raw, *, member_spans):
        seen.append(set(member_ids))
        from unwrapathon.themes.groups import union_theme
        assert member_spans == build_member_spans(union_theme(group, {t.theme_id: t for t in themes}), records)
        return verify(label, member_ids, raw, member_spans=member_spans)
    monkeypatch.setattr(label_run, "verify", observed)
    fake = Fake(gemini(bad), gemini(good))
    first = asyncio.run(label_run.label_groups([group], themes, records, Settings(), client=fake))[0]
    assert [a.verification.verdict for a in first.label_attempts] == [Verdict.PARTIAL, Verdict.VERIFIED]
    assert seen == [set(members[0].member_record_ids) | set(members[1].member_record_ids)] * 2
    assert "these quotes were not verbatim; copy exactly" in fake.calls[1][1]["contents"]
    second = asyncio.run(label_run.label_groups([group], themes, records, Settings(), offline=True))[0]
    assert first.label == second.label and len(second.label_attempts) == 2
    assert all(a.cache_hit and a.api_calls == 0 for a in second.label_attempts)


def test_group_prompt_excludes_failed_unchecked_and_uncited_text(group_inputs):
    _, themes, records = group_inputs
    prompt = build_group_prompt("group", themes[:2], records)
    assert "invented quote" not in prompt
    assert themes[0].label.label in prompt and themes[1].label.label in prompt
    assert list(records.values())[4].content_raw not in prompt  # failed citation
    records[next(iter(records))].content_raw += " Do not expose this uncited suffix."
    assert "uncited suffix" not in build_group_prompt("group", themes[:2], records)
    themes[0].verification.checked = 0
    assert next(iter(records.values())).content_raw not in build_group_prompt("group", themes[:2], records)


def test_singletons_reuse_labels_without_calls(group_inputs):
    _, themes, records = group_inputs
    groups = [ThemeGroup(group_id=group_id_for([theme.theme_id]), theme_ids=[theme.theme_id]) for theme in themes]
    fake = Fake()
    result = asyncio.run(label_run.label_groups(groups, themes, records, Settings(), client=fake))
    assert not fake.calls
    assert [(g.label, g.verification) for g in result] == [(t.label, t.verification) for t in themes]
    assert all(not g.label_attempts for g in result)


def test_group_stage_report_counts_and_fallback(group_inputs):
    directory, themes, _records = group_inputs
    # Two identical labels need a third eligible direction to avoid zero centring.
    extra = themes[0].model_copy(update={"theme_id": "third", "parent_theme_id": None})
    source_themes = read_jsonl(directory / "themes.jsonl", Theme)
    source_themes.append(extra)
    write_jsonl_atomic(directory / "themes.jsonl", source_themes)
    from unwrapathon.label.models import LabelAttempt
    attempts = read_jsonl(directory / "labels.jsonl", LabelAttempt)
    attempts.append(next(a for a in attempts if a.theme_id == "verified" and a.attempt == 2).model_copy(
        update={"theme_id": "third"}))
    write_jsonl_atomic(directory / "labels.jsonl", attempts)
    vectors = Vectors([[1, 0], [0, 1], [1, 0]])  # partial, third, verified
    good = themes[0].label.model_dump(mode="json")
    stats = run_stage("fixture", Settings(), client=Fake(gemini(good)), embedder=vectors)
    groups = read_jsonl(directory / "groups.jsonl", ThemeGroup)
    assert stats["multi_member_groups"] == stats["api_calls"] == 1
    multi = next(g for g in groups if len(g.theme_ids) == 2)
    assert multi.theme_ids == ["partial", "verified"]
    assert multi.bucket_counts == {0: 1, 1: 1, 2: 1, 4: 1, 5: 1}  # shared r2 once; near-dupe r3 never
    assert multi.state.n == [1, 1, 1, 0, 1, 1]
    grid = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))["meta"]
    expected = group_states([group.state.n for group in groups], grid["N"],
                            grid["bucket_seconds"], grid["origin"], deployment=grid)
    assert [group.state for group in groups] == expected
    assert stats["state_source"] == grid["gate_source"] == "trained"
    assert json.loads((directory / "group_stats.json").read_text())["state_source"] == "trained"
    run = build_run("fixture")
    topic = next(t for t in run.topics if t.topic_id == multi.group_id)
    assert topic.state == multi.state and topic.bucket_counts == multi.bucket_counts
    assert topic.trust.corroboration == pytest.approx(1 - np.exp(-5 / 20))
    assert topic.trust.internal_consistency == 1 and topic.trust.citation_quality == 1
    assert "gemini-served" in run.meta.label_models_served
    stats = run_stage("fixture", Settings(), offline=True, embedder=Vectors(vectors.vectors))
    assert stats["api_calls"] == 0 and stats["cache_hits"] == 1


def test_singleton_only_stage_is_reported(group_inputs):
    stats = run_stage("fixture", Settings(), offline=True, embedder=Vectors([[1, 0], [0, 1]]))
    assert stats["api_calls"] == 0
    assert "FALLBACK: topic grouping: singleton-only grouping" in stats["fallbacks"]
    assert stats["fallbacks"][-1] in build_run("fixture").meta.fallbacks


@pytest.mark.parametrize("trained", [True, False])
def test_singleton_states_pin_temporal_deployment_and_traffic(group_inputs, trained):
    directory, _, _ = group_inputs
    target = paths.cache_dir("gate") / "gate_params.json"
    if not trained:
        target.unlink()
    # Keep the Monday origin positive on Windows, and include unassigned traffic.
    records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    for record in records:
        record.timestamp_source += 7 * 86400
    records.append(records[0].model_copy(update={"record_id": "noise", "blocks": []}))
    write_jsonl_atomic(directory / "records.jsonl", records)
    temporal_stage("fixture", Settings(gate_bias_init=1.5), bucket="week")
    snapshot = (directory / "temporal.json").read_bytes()
    temporal = json.loads(snapshot)
    # An artifact replacement after temporal must not change the groups' gate.
    write_json_atomic(target, DetectorParams(b=-2, head=HeadParams(c=-10)).to_dict())
    stats = run_stage("fixture", Settings(gate_bias_init=1.5), offline=True,
                      embedder=Vectors([[1, 0], [0, 1]]))
    groups = read_jsonl(directory / "groups.jsonl", ThemeGroup)
    assert len(groups) == 3
    for group in groups:
        assert group.state.model_dump(mode="json") == temporal["themes"][group.theme_ids[0]]["state"]
    assert stats["state_source"] == ("trained" if trained else "untrained_default")
    assert (directory / "temporal.json").read_bytes() == snapshot


def test_temporal_rerun_after_grouping_drops_stale_topic_states(group_inputs):
    directory, _, _ = group_inputs
    records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    for record in records:
        record.timestamp_source += 7 * 86400  # Keep the weekly Monday origin positive on Windows.
    write_jsonl_atomic(directory / "records.jsonl", records)
    temporal_stage("fixture")
    run_stage("fixture", Settings(), offline=True, embedder=Vectors([[1, 0], [0, 1]]))
    assert all(topic.state is not None for topic in build_run("fixture").topics)
    temporal_stage("fixture", bucket="week")  # New grid; groups were not re-run.
    run = build_run("fixture")
    assert all(topic.state is None for topic in run.topics)
    assert ("FALLBACK: topic state: temporal changed since the group stage; rerun group"
            in run.meta.fallbacks)


def test_temporal_meta_without_traffic_gives_null_states(group_inputs):
    directory, _, _ = group_inputs
    temporal = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))
    del temporal["meta"]["N"]
    write_json_atomic(directory / "temporal.json", temporal)
    stats = run_stage("fixture", Settings(), offline=True, embedder=Vectors([[1, 0], [0, 1]]))
    assert stats["state_source"] is None and stats["temporal_pin"] is None
    assert all(group.state is None for group in read_jsonl(directory / "groups.jsonl", ThemeGroup))


def test_stage_rejects_wrong_embedder(group_inputs):
    vectors = Vectors([[1, 0], [0, 1]])
    vectors.model_name = "wrong-model"
    with pytest.raises(ValueError, match="run's embedding model"):
        run_stage("fixture", Settings(), offline=True, embedder=vectors)


def test_prompt_budget_and_failed_pairs_not_just_ids(group_inputs):
    _, themes, records = group_inputs
    theme = themes[0].model_copy(deep=True)
    theme.label.citations.append(theme.label.citations[0].model_copy(update={"quote": "fabricated"}))
    theme.verification = verify(theme.label, theme.member_record_ids,
                                {rid: record.content_raw for rid, record in records.items()})
    theme.label.label = "long member label " * 300
    members = [theme.model_copy(update={"theme_id": f"member-{i}"}) for i in range(100)]
    prompt = build_group_prompt("group", members, records)
    assert len(prompt) <= 24000 and "fabricated" not in prompt
    assert theme.label.citations[0].quote in prompt


def test_rejected_retry_and_nonmember_quote_cannot_pass(group_inputs):
    _, themes, records = group_inputs
    members = [theme.model_copy(update={"member_record_ids": theme.member_record_ids[:1]})
               for theme in themes[:2]]
    group = ThemeGroup(group_id="group", theme_ids=[theme.theme_id for theme in members])
    bad = themes[0].label.model_dump(mode="json")
    bad["citations"] = [bad["citations"][1]] * 3  # known record, outside this union
    fake = Fake(gemini(bad), gemini(bad))
    result = asyncio.run(label_run.label_groups([group], members, records, Settings(), client=fake))[0]
    assert len(fake.calls) == len(result.label_attempts) == 2
    assert all(a.verification.verdict is Verdict.REJECTED for a in result.label_attempts)
    assert all(failure.reason.value == "ID_NOT_IN_THEME" for failure in result.verification.failures)


def test_no_label_file_singletons_and_missing_temporal(group_inputs):
    directory, _, _ = group_inputs
    (directory / "labels.jsonl").unlink()
    (directory / "temporal.json").unlink()
    vectors = Vectors([])
    stats = run_stage("fixture", Settings(), offline=True, embedder=vectors)
    assert not vectors.texts and stats["groups"] == 3 and stats["api_calls"] == 0
    assert stats["state_source"] is None
    assert "FALLBACK: topic state: temporal.json missing or without N; states unavailable" in stats["fallbacks"]
    assert all(group.state is None for group in read_jsonl(directory / "groups.jsonl", ThemeGroup))
    topics = build_run("fixture").topics
    assert all(topic.state is None for topic in topics)
    assert all(topic.label is None and topic.verification is None for topic in topics)
    assert next(t for t in topics if t.theme_ids == ["verified"]).bucket_counts == {0: 1, 1: 1, 2: 1}


def test_union_counts_share_weekly_grid_and_exclude_duplicates(group_inputs):
    from unwrapathon.themes.groups import group_bucket_counts

    _, themes, records = group_inputs
    ids = themes[0].member_record_ids + themes[1].member_record_ids
    assert group_bucket_counts(ids, records, 7 * 86400, -3 * 86400) == {0: 3, 1: 2}


def test_group_prompt_and_label_scope_union_blocks(group_inputs):
    _, themes, records = group_inputs
    members = themes[:2]
    members[0].member_block_ids.remove("b0")
    excluded = records[members[0].member_record_ids[0]].content_raw
    assert excluded not in build_group_prompt("group", members, records)
    group = ThemeGroup(group_id="group", theme_ids=[t.theme_id for t in members])
    bad = members[0].label.model_dump(mode="json")
    fake = Fake(gemini(bad), gemini(bad))
    result = asyncio.run(label_run.label_groups([group], members, records, Settings(), client=fake))[0]
    assert all(a.verification.failures[0].reason.value == "OUTSIDE_MEMBER_SPAN" for a in result.label_attempts)


def test_group_stage_reverifies_theme_member_spans(group_inputs):
    directory, _, _ = group_inputs
    themes = read_jsonl(directory / "themes.jsonl", Theme)
    themes[0].member_block_ids.remove("b0")
    write_jsonl_atomic(directory / "themes.jsonl", themes)
    run_stage("fixture", Settings(), offline=True, embedder=Vectors([[1, 0], [0, 1]]))
    groups = read_jsonl(directory / "groups.jsonl", ThemeGroup)
    singleton = next(g for g in groups if g.theme_ids == ["verified"])
    assert singleton.verification.verdict is Verdict.PARTIAL
    assert singleton.verification.failures[0].reason.value == "OUTSIDE_MEMBER_SPAN"
