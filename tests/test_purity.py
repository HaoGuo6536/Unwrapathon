"""R19 membership, conservative parsing, cache replay and frozen generation tests."""

import json
from dataclasses import replace
from hashlib import sha256

import numpy as np
import pytest
from fixtures.purity_judge_corpus import FakeJudge, make_judge_dataset
from test_themes import records_for

from unwrapathon.config import Settings
from unwrapathon.contracts import Theme, Verdict
from unwrapathon.io import read_jsonl, write_jsonl_atomic
from unwrapathon.label.purity_judge import agreement, reask_sample
from unwrapathon.themes.build import build_themes
from unwrapathon.themes.purity import (
    load_inputs,
    purify_themes,
    run_stage,
    select_candidates,
)
from unwrapathon.themes.rounds import consolidate


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    return make_judge_dataset()


@pytest.fixture
def settings():
    # The evaluation setting: production skips the agreement re-ask (PLAN-020 A).
    return Settings(min_records=3, theme_purity_min_interval=0, theme_purity_reask_percent=10.0)


def test_off_is_byte_identical_to_prechange_fixture(tmp_path):
    emb = np.array([[1., 0.]] * 12 + [[0., 1.]] + [[-1., 0.]] * 12 + [[0., -1.]], dtype=np.float32)
    labels = np.array([0] * 6 + [1] * 7 + [2] * 12 + [-1])
    settings = Settings(consolidation_space="raw", min_records=3, theme_purity_rule="off")
    themes = build_themes(emb, [f"b{i}" for i in range(len(emb))], records_for(len(emb)), labels,
                          consolidate(emb, labels, settings), settings)
    path = tmp_path / "themes.jsonl"
    write_jsonl_atomic(path, themes)
    # Original build_themes bytes at b31f4f9, before either purity attempt.
    assert sha256(path.read_bytes()).hexdigest() == "e08407dc98e2348bbacb87efd44cc9e6e8e962c11b1293ce425b71c697af1eb3"


def test_off_stage_never_changes_bytes(data, settings):
    directory = data[0]
    before = (directory / "themes.jsonl").read_bytes()
    assert run_stage("purity", replace(settings, theme_purity_rule="off"))["status"] == "off"
    assert (directory / "themes.jsonl").read_bytes() == before


@pytest.mark.parametrize("concurrency", [None, 2, 64])
def test_purity_batches_overlap_without_crossing_responses(data, settings, concurrency):
    from threading import Barrier

    # All ten requests overlap by default; an explicit limit still supports smaller waves.
    barrier = Barrier(min(concurrency or 10, 10), timeout=5)

    class Concurrent(FakeJudge):
        def generate_content(self, **kwargs):
            if json.loads(kwargs["contents"])["batch"] == "A":
                barrier.wait()
            return super().generate_content(**kwargs)

    meta = run_stage("purity", replace(settings, theme_purity_concurrency=concurrency, theme_purity_batch_size=1),
                     client=Concurrent())
    assert meta["status"] == "complete"
    assert meta["removed_blocks"] == 2
    assert sum(row["judged"] for row in meta["themes"].values()) == 10
    assert all(not batch["missing_id_count"] and not batch["unknown_id_count"] for batch in meta["batches"])


def test_off_topic_removed_mixed_kept_and_children_follow(data, settings):
    fake = FakeJudge(flip_reask=True)
    meta = run_stage("purity", settings, client=fake)
    themes = {t.theme_id: t for t in read_jsonl(data[0] / "themes.jsonl", Theme)}
    assert set(themes) == {"t0", "t1", "child"}
    assert "b000" not in themes["t0"].member_block_ids
    assert "b000" not in themes["child"].member_block_ids
    assert "b001" in themes["t0"].member_block_ids  # Mixed review explicitly mentions ads.
    assert meta["removed_blocks"] == 2
    assert meta["agreement"]["agreement"] == 0  # Re-ask never changes the first verdict.
    assert all(len(json.loads(c["contents"])["blocks"]) <= 40 for c in fake.calls)
    text = (data[0] / "purity_spotcheck.md").read_text(encoding="utf-8")
    assert data[4][0].blocks[0].text in text
    assert not (data[0] / "labels.jsonl").exists()  # Stale citations invalidated.


@pytest.mark.parametrize("mode", ["missing", "unknown", "malformed"])
def test_ambiguous_answers_keep_every_block(data, settings, mode):
    before = (data[0] / "themes.jsonl").read_bytes()
    meta = run_stage("purity", settings, client=FakeJudge(mode))
    assert meta["removed_blocks"] == 0
    assert sum(row["missing_id_count"] for row in meta["themes"].values()) == 10
    assert (data[0] / "themes.jsonl").read_bytes() == before


def test_duplicate_id_keeps_ambiguous_block(data, settings):
    meta = run_stage("purity", settings, client=FakeJudge("duplicate"))
    assert meta["removed_blocks"] == 0
    assert sum(r["duplicate_id_count"] for r in meta["themes"].values()) == 3


def test_offline_cache_miss_logs_one_fallback_and_keeps(data, settings, caplog, monkeypatch):
    from unwrapathon.label import purity_judge
    monkeypatch.setattr(purity_judge, "make_sync_client", lambda *a: pytest.fail("offline constructed client"))
    before = (data[0] / "themes.jsonl").read_bytes()
    meta = run_stage("purity", settings, offline=True)
    assert meta["api_calls"] == 0 and meta["offline_misses"] == 3
    assert len(meta["fallbacks"]) == 1 and caplog.text.count("FALLBACK: purity:") == 1
    assert (data[0] / "themes.jsonl").read_bytes() == before
    assert meta["agreement"]["cohen_kappa"] is None


def test_unlabelled_rejected_and_partial_eligibility(data, settings):
    _, _, themes, emb, ids, records, _, _ = load_inputs("purity", settings)
    themes[0].verification.verdict = Verdict.REJECTED
    themes[1].label = None
    themes[2].verification.verdict = Verdict.PARTIAL
    candidates = select_candidates(themes, emb, ids, records, settings)
    assert not candidates["t0"] and not candidates["child"]
    assert len(candidates["t1"]) == 4


def test_candidates_deterministic_and_verbatim_block_not_record(data, settings):
    _, _, themes, emb, ids, records, _, _ = load_inputs("purity", settings)
    records[0].content += " Unowned whole-record suffix must never enter the judge."
    expected = select_candidates(themes, emb, ids, records, settings)
    order = np.random.default_rng(12).permutation(len(ids))
    actual = select_candidates(themes[::-1], emb[order], [ids[i] for i in order], records[::-1], settings)
    assert actual == expected
    assert expected["t0"][0]["block_id"] == "b000"
    assert expected["t0"][0]["text"] == records[0].blocks[0].text
    assert "suffix" not in expected["t0"][0]["text"]


def test_minimum_countable_size_drop_and_child_does_not_rescue(data, settings):
    _, themes, emb, ids, records = data
    records[2].near_duplicate_of = records[3].record_id
    result, meta = purify_themes(themes, emb, ids, records, replace(settings, min_records=15),
                                 {"t0": {"b000": False}})
    assert [t.theme_id for t in result] == ["t1"]
    assert meta["themes"]["t0"]["countable_after_judge"] == 14
    assert meta["removed_blocks"] == 16


def test_child_rejection_keeps_block_in_parent(data, settings):
    # On-topic for the broad parent, off-topic for the narrower child label.
    _, themes, emb, ids, records = data
    result, meta = purify_themes(themes, emb, ids, records, settings, {"child": {"b001": False}})
    by_id = {t.theme_id: t for t in result}
    assert "b001" in by_id["t0"].member_block_ids
    assert "b001" not in by_id["child"].member_block_ids
    assert by_id["t0"] == themes[0]  # Unmodified parent keeps its exact form.
    assert meta["removed_blocks"] == 0
    assert meta["themes"]["child"]["rejected_blocks"] == 1 and meta["themes"]["t0"]["rejected_blocks"] == 0


def test_parent_rejection_goes_to_noise_and_children_follow(data, settings):
    _, themes, emb, ids, records = data
    result, meta = purify_themes(themes, emb, ids, records, settings, {"t0": {"b001": False}})
    assert all("b001" not in t.member_block_ids for t in result)
    assert meta["removed_blocks"] == 1
    assert meta["themes"]["child"] | {"rejected_blocks": 0, "removed": 1} == meta["themes"]["child"]


def test_labels_for_another_themes_build_are_refused(data, settings):
    # Founding IDs recur across rebuilds, so only the labelled file hash proves currency.
    directory = data[0]
    (directory / "label_stats.json").write_text(json.dumps({"themes_sha256": "0" * 64}), encoding="utf-8")
    before = (directory / "themes.jsonl").read_bytes()
    with pytest.raises(ValueError, match="re-run the label stage"):
        run_stage("purity", settings, client=FakeJudge())
    assert (directory / "themes.jsonl").read_bytes() == before
    assert not (directory / "purity_input.json").exists()


def test_seeded_reask_and_kappa():
    rows = [{"theme_id": f"t{i % 3}", "block_id": f"b{i}"} for i in range(100)]
    evaluation = Settings(theme_purity_reask_percent=10.0)
    first = reask_sample(rows, evaluation)
    assert len(first) == 10 and first == reask_sample(rows[::-1], evaluation)
    assert first != reask_sample(rows, Settings(theme_purity_reask_percent=10.0, theme_purity_seed=19))
    assert reask_sample(rows, Settings()) == []  # Production default: no agreement re-ask.
    assert agreement([(False, False), (False, True), (True, True), (True, False)]) == {
        "compared": 4, "agreement": .5, "cohen_kappa": 0}
    assert agreement([(True, True)])["cohen_kappa"] is None  # Degenerate marginal, not perfect kappa.


def test_cold_warm_prefilled_cache_identity_and_idempotence(data, settings, monkeypatch):
    directory = data[0]
    originals = {p.name: p.read_bytes() for p in directory.iterdir() if p.is_file()}
    run_stage("purity", settings, client=FakeJudge())
    expected = (directory / "themes.jsonl").read_bytes()
    from unwrapathon.label import purity_judge
    monkeypatch.setattr(purity_judge, "make_sync_client", lambda *a: pytest.fail("cache called API"))
    for _ in range(2):
        for name, content in originals.items():
            (directory / name).write_bytes(content)
        for name in ("purity_input.json", "purity.json"):
            (directory / name).unlink()
        result = run_stage("purity", settings, offline=True)
        assert result["api_calls"] == result["offline_misses"] == 0
        assert result["cache_hits"] == 4
        assert (directory / "themes.jsonl").read_bytes() == expected
        run_stage("purity", settings, offline=True)  # Never trims another quarter on resume.
        assert (directory / "themes.jsonl").read_bytes() == expected


def test_quota_stop_leaves_membership_and_resumes_cached_batches(data, settings, monkeypatch):
    from google.genai import errors

    from unwrapathon.label import client as transport
    monkeypatch.setattr(transport.time, "sleep", lambda _: None)
    class Quota(FakeJudge):
        def generate_content(self, **kwargs):
            if len(self.calls) >= 1:
                raise errors.ClientError(429, {"error": {"message": "daily quota"}})
            return super().generate_content(**kwargs)
    before = (data[0] / "themes.jsonl").read_bytes()
    settings = replace(settings, theme_purity_concurrency=1)  # Serial: exactly one answer before the stop.
    stopped = run_stage("purity", settings, client=Quota())
    assert stopped["status"] == "quota_stop"
    assert (data[0] / "themes.jsonl").read_bytes() == before
    fake = FakeJudge()
    resumed = run_stage("purity", settings, client=fake)
    assert resumed["status"] == "complete" and resumed["cache_hits"] == 1
    assert len(fake.calls) == 3


def test_judge_sends_nothing_after_a_quota_answer(data, settings, monkeypatch):
    from google.genai import errors

    from unwrapathon.label import client as transport
    from unwrapathon.label.purity_judge import Judge
    monkeypatch.setattr(transport.time, "sleep", lambda _: None)
    attempts = []

    class Quota(FakeJudge):
        def generate_content(self, **kwargs):
            attempts.append(1)
            raise errors.ClientError(429, {"error": {"message": "daily quota"}})

    judge = Judge(settings, client=Quota())
    kwargs = {"provider": "gemini", "model": "m", "system": "s", "user": "u", "schema": {},
              "effort": "medium", "thinking_level": "low"}
    _, _, quota = judge.request(kwargs)
    assert quota and judge.stopped and len(attempts) == 5
    result, _, quota = judge.request({**kwargs, "user": "another batch"})
    assert quota and result.error == "not sent: quota stop" and len(attempts) == 5


def test_purity_workers_share_one_client(data, settings, monkeypatch):
    from unwrapathon.label import purity_judge
    made = []
    shared = FakeJudge()
    shared.close = lambda: None
    monkeypatch.setattr(purity_judge, "make_sync_client", lambda provider, _: made.append(provider) or shared)
    meta = run_stage("purity", replace(settings, theme_purity_concurrency=None, theme_purity_batch_size=1))
    assert meta["status"] == "complete" and made == ["gemini"]


def test_pacer_spaces_request_starts_across_threads():
    from concurrent.futures import ThreadPoolExecutor
    from time import monotonic

    from unwrapathon.label.purity_judge import _Pacer
    pacer, starts = _Pacer(0.05), []

    def start(_):
        pacer.wait()
        starts.append(monotonic())

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(start, range(4)))
    gaps = [b - a for a, b in zip(sorted(starts), sorted(starts)[1:])]
    assert len(gaps) == 3 and min(gaps) >= 0.045


def test_openai_judge_matches_gemini_membership(data, settings, monkeypatch):
    from fixtures.purity_judge_corpus import FakeOpenAIJudge
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    fake = FakeOpenAIJudge()
    meta = run_stage("purity", settings, client=fake, provider="openai")
    assert meta["status"] == "complete" and meta["provider"] == "openai" and meta["model"] == "gpt-6-luna"
    assert meta["removed_blocks"] == 2
    assert {call["reasoning"]["effort"] for call in fake.calls} == {"low"}


@pytest.mark.parametrize("kwargs", [{"theme_purity_rule": "capped_mad"},
    {"theme_purity_percent": -1}, {"theme_purity_batch_size": 41},
    {"theme_purity_reask_percent": float("nan")}, {"theme_purity_min_interval": -1}])
def test_invalid_settings_fail(kwargs):
    with pytest.raises(ValueError, match="theme_purity"):
        select_candidates([], np.empty((0, 2)), [], [], Settings(**kwargs))


def test_batch_limit_and_stratified_thirty_spotcheck(data, settings):
    from unwrapathon.label.purity_judge import batches
    from unwrapathon.themes.purity import spotcheck

    assert list(map(len, batches(list(range(83)), 40))) == [40, 40, 3]
    rows = [{"theme_id": f"t{i % 2}", "block_id": f"sample-{i}", "belongs": i < 40,
             "text": f"Verbatim sample {i}: punctuation\nsecond line."} for i in range(80)]
    path = data[0] / "sample.md"
    assert spotcheck(rows, data[1], path, 42) == {"false": 15, "true": 15}
    text = path.read_text(encoding="utf-8")
    assert text.count("| belongs: false") == text.count("| belongs: true") == 15
    assert "## t0" in text and "## t1" in text and text.count("second line.") == 30


def test_interrupted_publication_resumes_from_cache(data, settings, monkeypatch):
    from unwrapathon.themes import purity

    original = purity.write_jsonl_atomic
    def interrupted(path, rows):
        original(path, rows)
        raise OSError("interrupted after themes replace")
    with monkeypatch.context() as patch:
        patch.setattr(purity, "write_jsonl_atomic", interrupted)
        with pytest.raises(OSError, match="interrupted"):
            run_stage("purity", settings, client=FakeJudge())
    result = run_stage("purity", settings, offline=True)
    assert result["status"] == "complete" and result["removed_blocks"] == 2
    assert result["api_calls"] == 0


def test_stale_generation_refuses_new_embeddings(data, settings):
    run_stage("purity", settings, client=FakeJudge())
    emb = data[2].copy()
    emb[0] *= -1
    np.save(data[0] / "block_embeddings.npy", emb)
    with pytest.raises(ValueError, match="generation changed"):
        run_stage("purity", settings, offline=True)


def test_prefetch_sends_each_request_once_and_publishes_identical_output(tmp_path, monkeypatch, settings):
    from unwrapathon.label.models import LabelAttempt
    from unwrapathon.themes.purity import JudgePrefetch

    def build(name):
        monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path / name))
        return make_judge_dataset()[0]

    names = ("themes.jsonl", "purity_spotcheck.md")
    plain_dir, plain_fake = build("plain"), FakeJudge()
    plain = run_stage("purity", settings, client=plain_fake)
    plain_bytes = {n: (plain_dir / n).read_bytes() for n in names}

    directory, early_fake = build("early"), FakeJudge()
    prefetch = JudgePrefetch("purity", settings, client=early_fake)
    finals = {a.theme_id: a for a in read_jsonl(directory / "labels.jsonl", LabelAttempt)}
    for theme in read_jsonl(directory / "themes.jsonl", Theme):  # As label_themes' on_final would.
        if theme.theme_id in finals:
            prefetch.on_final(theme, finals[theme.theme_id])
    for future in list(prefetch.futures.values()):
        future.result()
    sent_early = len(early_fake.calls)
    reasks = sum(b["reask"] for b in plain["batches"])
    assert sent_early == len(plain_fake.calls) - reasks > 0  # Every first-pass batch, before the stage.
    early = run_stage("purity", settings, client=early_fake, prefetch=prefetch)
    assert len(early_fake.calls) == len(plain_fake.calls)  # Nothing sent twice; re-asks sent by the stage.
    assert {n: (directory / n).read_bytes() for n in names} == plain_bytes
    for key in ("batches", "themes", "removed_blocks", "api_calls", "cache_hits", "status", "agreement"):
        assert early[key] == plain[key], key
    assert prefetch.executor is None and not prefetch.futures


def test_prefetch_is_off_for_a_resumed_generation_and_when_purity_is_off(data, settings):
    from unwrapathon.themes.purity import JudgePrefetch

    assert not JudgePrefetch("purity", replace(settings, theme_purity_rule="off")).enabled
    (data[0] / "purity_input.json").write_text("{}", encoding="utf-8")
    prefetch = JudgePrefetch("purity", settings)
    assert not prefetch.enabled and prefetch.on_final(None, None) is None
    prefetch.close()
