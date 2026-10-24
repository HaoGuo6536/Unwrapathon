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
from unwrapathon.temporal.gate import GateParams, HeadParams
from unwrapathon.temporal.stage import group_states
from unwrapathon.temporal.stage import run_stage as temporal_stage
from unwrapathon.themes.groups import (
    TAU_GROUP,
    ThemeGroup,
    _centroid_groups,
    group_id_for,
    group_themes,
    grouping_algorithm,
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


def corpus(dim=2):
    return np.concatenate([np.eye(dim), -np.eye(dim)])


def test_unlabelled_rejected_and_children_not_clustered():
    themes = [labelled("a"), labelled("b", Verdict.PARTIAL), labelled("c"),
              labelled("bad", Verdict.REJECTED), labelled("none"), labelled("unchecked"), labelled("child")]
    themes[-3].label = None
    themes[-2].verification = None
    themes[-1].parent_theme_id = "a"
    vectors = Vectors([[1, 0], [1, 0], [0, 1]])
    groups = group_themes(themes, vectors, corpus_embeddings=corpus())
    assert {tuple(group.theme_ids) for group in groups} == {("a", "b"), ("c",), ("bad",), ("none",), ("unchecked",)}
    assert vectors.texts == ["a", "b", "c", "a. Some topic.", "b. Some topic.", "c. Some topic."]


def test_style_variants_merge_and_ids_ignore_input_order():
    rows = make_corpus()
    assert Counter((row.topic, row.style) for row in rows) == {
        (topic, style): 20 for topic in range(8) for style in STYLES}
    assert all(row.timestamp > 0 for row in rows)
    themes = [labelled(f"{topic}_{style}") for topic in range(8) for style in STYLES]
    vectors = np.array([np.eye(8)[int(theme.theme_id[0])]
                        for theme in sorted(themes, key=lambda theme: theme.theme_id)])
    first = group_themes(themes, Vectors(vectors), corpus_embeddings=corpus(8))
    second = group_themes(list(reversed(themes)), Vectors(vectors), corpus_embeddings=corpus(8))
    assert first == second and len(first) == len(TOPICS)
    assert all(len(group.theme_ids) == 3 and len({tid[0] for tid in group.theme_ids}) == 1 for group in first)
    assert group_id_for(["a", "bc"]) != group_id_for(["ab", "c"])


def test_fixed_cut_is_similarity_not_distance():
    assert TAU_GROUP == .53
    vectors = [[1, 0], [.6, .8], [-1, 0], [-.6, -.8]]
    groups = group_themes([labelled(tid) for tid in "abcd"], Vectors(vectors), corpus_embeddings=corpus())
    assert {tuple(group.theme_ids) for group in groups} == {("a", "b"), ("c", "d")}


@pytest.mark.parametrize("similarity,expected", [
    (.54, {("a", "b"), ("c", "d")}), (.52, {("a",), ("b",), ("c",), ("d",)})])
def test_cut_boundary_at_tau(similarity, expected):
    # u, w, -u, -w already have zero mean, so centring leaves cos(u, w) = similarity.
    w = [similarity, np.sqrt(1 - similarity ** 2)]
    vectors = [[1, 0], w, [-1, 0], [-w[0], -w[1]]]
    groups = group_themes([labelled(tid) for tid in "abcd"], Vectors(vectors), corpus_embeddings=corpus())
    assert {tuple(group.theme_ids) for group in groups} == expected


@pytest.mark.parametrize("vectors,expected", [([[1, 1], [1, 1]], 1), ([[0, 0], [0, 0]], 2),
                                              ([[1, 0], [1, 0]], 2)])
def test_zero_directions_stay_singleton(vectors, expected):
    groups = group_themes([labelled("a"), labelled("b")], Vectors(vectors),
                          corpus_embeddings=np.array([[1., 0.]]))
    assert len(groups) == expected


@pytest.mark.parametrize("similarity,expected", [(.5299, 2), (.5301, 1)])
def test_two_themes_are_not_artificial_antipodes(similarity, expected):
    vectors = [[1, 0], [similarity, np.sqrt(1 - similarity ** 2)]]
    groups = group_themes([labelled("a"), labelled("b")], Vectors(vectors), corpus_embeddings=corpus())
    assert len(groups) == expected


def test_frequent_topic_component_is_not_its_own_reference():
    vectors = np.column_stack([np.ones(6), .2 * np.eye(6)])
    centered = vectors - vectors.mean(axis=0)
    unit = centered / np.linalg.norm(centered, axis=1, keepdims=True)
    assert np.max((unit @ unit.T)[np.triu_indices(6, 1)]) < TAU_GROUP
    themes = [labelled(str(i)) for i in range(6)]
    groups = group_themes(themes, Vectors(vectors), corpus_embeddings=corpus(7))
    assert [group.theme_ids for group in groups] == [[str(i) for i in range(6)]]
    assert groups[0].label is None and groups[0].verification is None
    assert groups[0].group_id == group_id_for([str(i) for i in range(6)])


def test_centroid_cut_is_inclusive_and_ties_are_canonical():
    vectors = np.array([[1., 0., 0.], [.5, np.sqrt(.75), 0.], [.5, -np.sqrt(.75), 0.]])
    assert _centroid_groups(vectors, .5) == [[0, 1], [2]]


@pytest.mark.parametrize("tau", [.51, .53, .55])
def test_rescaled_label_vectors_keep_corpus_geometry_and_guards(tau):
    # Scale invariance only: the stub embedder ignores the text, so this is not a wording test.
    themes = [labelled(tid) for tid in ("ads_a", "ads_b", "crash", "shuffle", "widget")]
    vectors = np.eye(4)[[0, 0, 1, 2, 3]]
    before = group_themes(themes, Vectors(vectors), corpus_embeddings=corpus(4), tau=tau)
    for theme in themes:
        theme.label.label = "A reworded title for " + theme.theme_id
        theme.label.summary = "A differently worded summary."
    # Different text and vector magnitudes, identical corpus-centred directions.
    after = group_themes(themes, Vectors(vectors * np.arange(1, 6)[:, None]),
                         corpus_embeddings=corpus(4) * 7, tau=tau)
    assert [(g.group_id, g.theme_ids) for g in before] == [(g.group_id, g.theme_ids) for g in after]
    assert {tuple(g.theme_ids) for g in after} == {("ads_a", "ads_b"), ("crash",), ("shuffle",), ("widget",)}


def test_every_founder_guard_skips_veto_and_continues_merging():
    vectors = np.random.default_rng(1074).normal(size=(16, 3))
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    left, right = [0, 1, 4, 8, 10, 11, 15], [2, 12, 13]
    centers = np.array([vectors[g].mean(axis=0) for g in (left, right)])
    centers /= np.linalg.norm(centers, axis=1, keepdims=True)
    assert centers[0] @ centers[1] > TAU_GROUP
    union = vectors[left + right].mean(axis=0)
    union /= np.linalg.norm(union)
    assert np.min(vectors[left + right] @ union) < TAU_GROUP
    # The vetoed highest pair must not prevent the lower pair from adding theme 14.
    groups = _centroid_groups(vectors, TAU_GROUP)
    assert groups == [left, [2, 12, 13, 14], [3, 7, 9], [5, 6]]
    for members in groups:
        center = vectors[members].mean(axis=0)
        center /= np.linalg.norm(center)
        assert np.min(vectors[members] @ center) >= TAU_GROUP


def test_dual_views_use_distinct_texts_and_fixed_weights():
    titles = np.array([[1., 0.], [1., 0.]])
    full = np.array([[1., 0.], [-1., 0.]])
    calls = []

    def encode(texts):
        calls.append(texts)
        return titles if len(calls) == 1 else full

    groups = group_themes([labelled("a"), labelled("b")], SimpleNamespace(encode=encode),
                          corpus_embeddings=corpus())
    assert calls == [["a", "b"], ["a. Some topic.", "b. Some topic."]]
    assert len(groups) == 2  # .75 * 1 + .25 * -1 = .5, below the .53 cut.


def test_corpus_reference_uses_every_normalized_row():
    themes = [labelled("a"), labelled("b")]
    vectors = [[1, 0], [.6, .8]]
    merged = group_themes(themes, Vectors(vectors), corpus_embeddings=corpus())
    separated = group_themes(themes, Vectors(vectors), corpus_embeddings=np.array([[100., 0.]]))
    assert len(merged) == 1 and len(separated) == 2


@pytest.mark.parametrize("reference", [[], [[0, 0]], [[np.nan, 0]], [[np.inf, 0]], [[], []]])
def test_invalid_corpus_fails_closed(reference):
    with pytest.raises(ValueError, match="corpus vectors"):
        group_themes([labelled("a"), labelled("b")], Vectors([[1, 0], [1, 0]]),
                     corpus_embeddings=reference)


def test_zero_raw_vectors_cannot_merge_via_centering():
    groups = group_themes([labelled(tid) for tid in "abcd"], Vectors([[0, 0], [0, 0], [1, 0], [1, 0]]),
                          corpus_embeddings=corpus())
    assert {tuple(g.theme_ids) for g in groups} == {("a",), ("b",), ("c", "d")}


def test_duplicate_ids_fail_before_encoding():
    with pytest.raises(ValueError, match="unique"):
        group_themes([labelled("a"), labelled("a")], Vectors([]), corpus_embeddings=corpus())


def test_empty_and_singleton_do_not_load_model():
    def forbidden(*args):
        raise AssertionError("model unnecessary")
    embedder = SimpleNamespace(encode=forbidden)
    assert group_themes([], embedder, corpus_embeddings=[]) == []
    theme = labelled("one")
    group = group_themes([theme], embedder, corpus_embeddings=[])[0]
    assert group.label == theme.label and group.verification == theme.verification


@pytest.mark.parametrize("vectors", [[[np.nan, 0], [0, 1]], [[1, 0]], [[], []]])
def test_invalid_vectors_fail_closed(vectors):
    with pytest.raises(ValueError, match="finite and row-aligned"):
        group_themes([labelled("a"), labelled("b")], Vectors(vectors), corpus_embeddings=corpus())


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


@pytest.mark.parametrize("concurrency", [None, 1, 3])
def test_group_labels_overlap_within_limit_and_preserve_order(group_inputs, concurrency):
    _, themes, records = group_inputs
    groups = [ThemeGroup(group_id=f"parallel-{i}", theme_ids=[themes[0].theme_id, themes[1].theme_id])
              for i in range(7)]
    active = peak = 0

    class Concurrent(Fake):
        async def generate(self, **kwargs):
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0.001)
            active -= 1
            return gemini(themes[0].label.model_dump())

    result = asyncio.run(label_run.label_groups(
        groups, themes, records, Settings(label_concurrency=concurrency),
        client=Concurrent(), no_label_cache=True))
    assert peak == (concurrency or len(groups))
    assert [group.group_id for group in result] == [group.group_id for group in groups]
    assert all(group.verification.verdict is Verdict.VERIFIED for group in result)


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
    # The fixture corpus points along [1, 0]; label directions must differ from it.
    extra = themes[0].model_copy(update={"theme_id": "third", "parent_theme_id": None})
    source_themes = read_jsonl(directory / "themes.jsonl", Theme)
    source_themes.append(extra)
    write_jsonl_atomic(directory / "themes.jsonl", source_themes)
    from unwrapathon.label.models import LabelAttempt
    attempts = read_jsonl(directory / "labels.jsonl", LabelAttempt)
    attempts.append(next(a for a in attempts if a.theme_id == "verified" and a.attempt == 2).model_copy(
        update={"theme_id": "third"}))
    write_jsonl_atomic(directory / "labels.jsonl", attempts)
    vectors = Vectors([[0, 1], [0, -1], [0, 1]])  # partial, third, verified
    good = themes[0].label.model_dump(mode="json")
    stats = run_stage("fixture", Settings(), client=Fake(gemini(good)), embedder=vectors)
    groups = read_jsonl(directory / "groups.jsonl", ThemeGroup)
    assert stats["multi_member_groups"] == stats["api_calls"] == 1
    assert stats["algorithm"] == grouping_algorithm()
    assert stats["linkage"] == "centroid" and stats["tau_group"] == .53
    assert stats["inputs"]["block_embeddings_sha256"]
    multi = next(g for g in groups if len(g.theme_ids) == 2)
    assert multi.theme_ids == ["partial", "verified"]
    assert multi.bucket_counts == {0: 1, 1: 1, 2: 1, 4: 1, 5: 1}  # shared r2 once; near-dupe r3 never
    assert multi.state.n == [1, 1, 1, 0, 1, 1]
    grid = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))["meta"]
    expected = group_states([group.state.n for group in groups], grid["N"],
                            grid["bucket_seconds"], grid["origin"], deployment=grid)
    assert [group.state for group in groups] == expected
    assert stats["state_source"] == grid["gate_source"] == "ema_baseline"
    assert json.loads((directory / "group_stats.json").read_text())["state_source"] == "ema_baseline"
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
    assert stats["state_source"] == "ema_baseline"
    assert all(a == .88 for group in groups for a in group.state.a)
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


def test_openai_grouping_uses_run_namespace_and_replays_offline(group_inputs, monkeypatch):
    from test_openai_embeddings import encoder
    from unwrapathon.embed.model import Embedder
    from unwrapathon.embed.openai_model import MODEL, ENCODING_SCHEME
    from unwrapathon.group import stage

    directory, _, _ = group_inputs
    stats_path = directory / "embed_stats.json"
    stats = json.loads(stats_path.read_text())
    stats.update(model_used=MODEL, encoding_scheme=ENCODING_SCHEME, dim=384)
    write_json_atomic(stats_path, stats)
    corpus_path = directory / "block_embeddings.npy"
    rows = np.load(corpus_path)
    np.save(corpus_path, np.pad(rows, ((0, 0), (0, 384 - rows.shape[1]))))
    api = encoder()
    embedder = Embedder(MODEL)
    embedder._model = api
    async def no_labels(groups, *args, **kwargs):
        return groups
    monkeypatch.setattr(stage, "label_groups", no_labels)
    first = run_stage("fixture", Settings(), embedder=embedder)
    calls = api.requests
    assert calls > 0 and first["encoding_scheme"] == ENCODING_SCHEME
    second = run_stage("fixture", Settings(), offline=True, embedder=embedder)
    assert api.requests == calls and second["groups"] == first["groups"]
    stats["encoding_scheme"] = "single_text_v1"
    write_json_atomic(stats_path, stats)
    with pytest.raises(ValueError, match="encoding scheme"):
        run_stage("fixture", Settings(), offline=True, embedder=embedder)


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


def test_owner_override_splits_distinct_members_and_merges_duplicate_praise(monkeypatch):
    from unwrapathon.themes.groups import OWNER_GROUP_OVERRIDES, apply_group_overrides

    themes = [labelled(tid) for tid in ("ads", "podcast", "praise_a", "praise_b", "other")]
    # The decision comes from reviewed members, not a learned separability claim.
    for theme, center in zip(themes, ([1, 0], [0, 1], [-1, 0], [-1, 0], [0, -1]), strict=True):
        theme.centroid = center
    memberships = [["ads", "podcast"], ["praise_a", "other"], ["praise_b"]]
    before = [ThemeGroup(group_id=group_id_for(ids), theme_ids=ids,
                         label=themes[0].label, verification=themes[0].verification,
                         bucket_counts={0: 99}) for ids in memberships]
    snapshot = [g.model_dump_json() for g in before]
    monkeypatch.setitem(OWNER_GROUP_OVERRIDES, "fixture", {
        "decision": "fixture owner decision", "split": [["podcast"]], "merge": [["praise_a", "praise_b"]]})
    after, stats = apply_group_overrides(before, themes, "fixture")
    by_members = {tuple(g.theme_ids): g for g in after}
    assert set(by_members) == {("ads",), ("podcast",), ("other",), ("praise_a", "praise_b")}
    assert by_members[("praise_a", "praise_b")].label is None
    assert by_members[("praise_a", "praise_b")].verification is None
    assert by_members[("podcast",)].label == themes[1].label
    assert all(not g.bucket_counts and not g.label_attempts and g.state is None for g in after)
    assert all(g.group_id == group_id_for(g.theme_ids) for g in after)
    assert stats["changed"] and stats["policy_sha256"]
    assert [g.model_dump_json() for g in before] == snapshot
    again, repeat = apply_group_overrides(after, themes, "fixture")
    assert again == after and not repeat["changed"]
    assert apply_group_overrides(list(reversed(before)), list(reversed(themes)), "fixture")[0] == after


@pytest.mark.parametrize("child", [False, True])
def test_owner_override_missing_root_fails_before_mutation(monkeypatch, child):
    from unwrapathon.themes.groups import OWNER_GROUP_OVERRIDES, apply_group_overrides

    themes = [labelled("present")]
    if child:
        themes.append(labelled("missing"))
        themes[-1].parent_theme_id = "present"
    before = group_themes(themes, Vectors([]), corpus_embeddings=[])
    snapshot = [g.model_dump_json() for g in before]
    monkeypatch.setitem(OWNER_GROUP_OVERRIDES, "fixture", {
        "decision": "test", "split": [["missing"]], "merge": []})
    with pytest.raises(ValueError, match="missing root theme IDs.*missing"):
        apply_group_overrides(before, themes, "fixture")
    assert [g.model_dump_json() for g in before] == snapshot


def test_owner_override_off_is_byte_identical_to_base(monkeypatch):
    from unwrapathon.themes.groups import OWNER_GROUP_OVERRIDES, apply_group_overrides

    themes = [labelled(tid) for tid in "abc"]
    before = group_themes(themes, Vectors([[1, 0], [1, 0], [-1, 0]]), corpus_embeddings=corpus())
    expected = b"\n".join(g.model_dump_json().encode() for g in before)
    monkeypatch.setitem(OWNER_GROUP_OVERRIDES, "fixture", {"invalid": "must not be read"})
    after, stats = apply_group_overrides(before, themes, "fixture", enabled=False)
    assert b"\n".join(g.model_dump_json().encode() for g in after) == expected
    assert after is before and not stats["enabled"] and stats["decision"] is None
    assert apply_group_overrides(before, themes, "unconfigured")[0] is before


def test_owner_override_stage_metadata_offline_and_report(group_inputs, monkeypatch):
    from unwrapathon.themes.groups import OWNER_GROUP_OVERRIDES

    directory, _, _ = group_inputs
    vectors = [[0, 1], [0, -1]]
    run_stage("fixture", offline=True, embedder=Vectors(vectors), owner_overrides=False)
    off_bytes = (directory / "groups.jsonl").read_bytes()
    monkeypatch.setitem(OWNER_GROUP_OVERRIDES, "fixture", {
        "decision": "fixture R15", "split": [], "merge": [["verified", "partial"]]})
    stats = run_stage("fixture", offline=True, embedder=Vectors(vectors))
    saved = json.loads((directory / "group_stats.json").read_text())
    assert saved["owner_override"] == stats["owner_override"]
    assert stats["owner_override"]["name"] == "owner_topic_granularity"
    assert stats["owner_override"]["version"] == 1
    assert stats["owner_override"]["decision"] == "fixture R15"
    assert stats["owner_override"]["parameters"]["merge"] == [["verified", "partial"]]
    assert stats["owner_override"]["changed"] and stats["api_calls"] == 0
    merged = next(g for g in read_jsonl(directory / "groups.jsonl", ThemeGroup) if len(g.theme_ids) > 1)
    assert merged.label is None and merged.verification.verdict is Verdict.REJECTED
    assert merged.verification.explanation == "offline"
    assert any("FALLBACK" in message for message in stats["fallbacks"])
    assert any(t.topic_id == merged.group_id for t in build_run("fixture").topics)
    run_stage("fixture", offline=True, embedder=Vectors(vectors), owner_overrides=False)
    assert (directory / "groups.jsonl").read_bytes() == off_bytes


@pytest.mark.parametrize("policy", [
    {"decision": "test", "split": [["a"]], "merge": [["a", "b"]]},
    {"decision": "test", "split": [], "merge": [["a"]]},
    {"decision": "test", "split": [["a", "a"]], "merge": []},
    {"decision": "", "split": [["a"]], "merge": []},
])
def test_owner_override_rejects_ambiguous_or_malformed_policy(monkeypatch, policy):
    from unwrapathon.themes.groups import OWNER_GROUP_OVERRIDES, apply_group_overrides

    themes = [labelled(tid) for tid in "ab"]
    groups = group_themes(themes, Vectors([[1, 0], [1, 0]]), corpus_embeddings=corpus())
    monkeypatch.setitem(OWNER_GROUP_OVERRIDES, "fixture", policy)
    with pytest.raises(ValueError, match="[Oo]wner group override"):
        apply_group_overrides(groups, themes, "fixture")


def test_old_snapshot_without_gate_params_uses_exact_ema(group_inputs):
    directory, _, _ = group_inputs
    temporal = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))
    for key in ("gate_params", "policy", "gate_source", "settings_sha256"):
        temporal["meta"].pop(key, None)
    write_json_atomic(directory / "temporal.json", temporal)
    stats = run_stage("fixture", offline=True, embedder=Vectors([[1, 0], [0, 1]]))
    assert stats["state_source"] == "ema_baseline"
    assert all(a == .88 for g in read_jsonl(directory / "groups.jsonl", ThemeGroup) for a in g.state.a)


def test_ema_deployment_drops_legacy_group_pins(group_inputs):
    directory, _, _ = group_inputs
    temporal = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))
    temporal["meta"].update(gate_source="trained", gate_params=GateParams(b=2).to_dict())
    write_json_atomic(directory / "temporal.json", temporal)
    run_stage("fixture", offline=True, embedder=Vectors([[1, 0], [0, 1]]))
    assert all(topic.state is not None for topic in build_run("fixture").topics)
    temporal_stage("fixture")
    run = build_run("fixture")
    assert all(topic.state is None for topic in run.topics)
    assert "FALLBACK: topic state: temporal changed since the group stage; rerun group" in run.meta.fallbacks


def singletons(themes):
    return [ThemeGroup(group_id=group_id_for([t.theme_id]), theme_ids=[t.theme_id], label=t.label,
                       verification=t.verification) for t in themes if t.parent_theme_id is None]


def test_topic_cap_merges_similar_topics_with_a_reverified_member_label(group_inputs):
    from time import perf_counter

    from unwrapathon.themes.groups import cap_topics
    _, themes, records = group_inputs
    started = perf_counter()
    groups, stats = cap_topics(singletons(themes), themes, records, Vectors([[0, 1], [0, 1]]),
                               corpus_embeddings=corpus(), cap=2, floor=.4)
    assert perf_counter() - started < 3  # PLAN-020 D2: merge only when it is this cheap.
    merged = next(g for g in groups if g.merged_by_cap)
    assert merged.theme_ids == ["partial", "verified"] and not any(g.set_aside for g in groups)
    # The larger member's label, verified against the union (no model call).
    assert merged.label == next(t for t in themes if t.theme_id == "verified").label
    assert merged.verification.verdict is Verdict.VERIFIED
    assert stats["before"] == 3 and stats["after"] == 2 and stats["merged"][0]["label_from"] == group_id_for(
        ["verified"])


def test_topic_cap_sets_aside_what_cannot_merge(group_inputs):
    from unwrapathon.themes.groups import cap_topics
    _, themes, records = group_inputs
    groups, stats = cap_topics(singletons(themes), themes, records, Vectors([[0, 1], [0, -1]]),
                               corpus_embeddings=corpus(), cap=1, floor=.4)
    # Dissimilar topics never merge; unverified and then the smallest are set aside, not dropped.
    assert len(groups) == 3 and not stats["merged"] and stats["after"] == 1
    assert [g.theme_ids for g in groups if not g.set_aside] == [["verified"]]
    unchanged, _ = cap_topics(singletons(themes), themes, records, Vectors([]), corpus_embeddings=corpus(),
                              cap=10, floor=.4)
    assert not any(g.set_aside or g.merged_by_cap for g in unchanged)


def test_group_stage_applies_the_cap_and_report_keeps_set_aside_topics(group_inputs):
    directory, _, _ = group_inputs
    stats = run_stage("fixture", Settings(topic_cap=1), offline=True, embedder=Vectors([[0, 1], [0, -1]]))
    assert stats["topic_cap"]["after"] == 1 and stats["topic_cap"]["seconds"] < 3
    run = build_run("fixture")
    assert len(run.topics) == 3 and sum(not t.set_aside for t in run.topics) == 1
