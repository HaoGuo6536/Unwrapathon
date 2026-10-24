"""Scheduling and output equivalence with deterministic local model clients."""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event

import pytest
from fixtures.purity_judge_corpus import FakeJudge, make_judge_dataset
from test_label import gemini
from test_run_artifact import load_script
from test_run_pipeline_purity import LabelClient

from unwrapathon.config import Settings
from unwrapathon.io import read_jsonl, write_jsonl_atomic
from unwrapathon.label import stage as label_stage
from unwrapathon.label.models import LabelAttempt
from unwrapathon.label.relabel import RelabelPrefetch
from unwrapathon.temporal import stage as temporal_stage
from unwrapathon.themes import purity


@pytest.fixture
def settings():
    return Settings(min_records=3, theme_purity_min_interval=0)


@pytest.fixture(autouse=True)
def isolated_fallbacks():
    from unwrapathon.log import drain_fallbacks

    drain_fallbacks()
    yield
    drain_fallbacks()


def make_dataset():
    directory, _, _, _, records = make_judge_dataset()
    # Keep Monday-aligned weekly origins after the epoch (Windows rejects negative timestamps).
    for record in records:
        record.timestamp_source += 20000 * 86400
    write_jsonl_atomic(directory / "records.jsonl", records)
    return directory


def publish(dataset, settings, bucket=None, prefetch=None, client=None):
    temporal_stage.run_stage(dataset, settings, bucket=bucket)
    if prefetch is not None:
        prefetch.take()  # A fallback would hide a broken overlap implementation in these checks.
    return label_stage.run_stage(dataset, settings, provider="gemini", prefetch=prefetch,
                                 client=client or LabelClient())


@pytest.mark.parametrize("bucket", [None, "week"])
@pytest.mark.parametrize("batch_size", [1, 40])
def test_overlap_matches_serial_attempts_counts_and_membership(tmp_path, monkeypatch, settings, bucket, batch_size):
    settings = replace(settings, theme_purity_batch_size=batch_size)

    class Judge(FakeJudge):
        def generate_content(self, **kwargs):
            result = super().generate_content(**kwargs)
            prompt = json.loads(kwargs["contents"])
            extra = {row["id"] for row in prompt["blocks"] if "Review 1." in row["text"]}
            payload = json.loads(result.text)
            for row in payload["judgements"]:
                if row["id"] in extra:
                    row["belongs"] = False
            result.text = json.dumps(payload)
            return result

    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path / "serial"))
    serial_dir = make_dataset()
    serial_judge, serial_label = Judge(), LabelClient()
    expected_purity = purity.run_stage("purity", settings, provider="gemini", client=serial_judge)
    expected_stats = publish("purity", settings, bucket, client=serial_label)
    expected = {name: (serial_dir / name).read_bytes()
                for name in ("themes.jsonl", "labels.jsonl", "purity_spotcheck.md", "temporal.json")}

    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path / "overlap"))
    directory = make_dataset()
    label, judge = LabelClient(), Judge()
    prefetch = RelabelPrefetch("purity", settings, provider="gemini", bucket=bucket, client=label)
    try:
        actual_purity = purity.run_stage("purity", settings, provider="gemini", client=judge, relabel=prefetch)
        actual_stats = publish("purity", settings, bucket, prefetch)
        for name, payload in expected.items():
            if name == "temporal.json":
                # Only runtime measurements differ; compare the complete semantic payload.
                before, after = json.loads(payload), json.loads((directory / name).read_bytes())
                before["meta"].pop("seconds", None)
                after["meta"].pop("seconds", None)
                assert after == before
            else:
                assert (directory / name).read_bytes() == payload, name
        for key in ("batches", "themes", "removed_blocks", "api_calls", "cache_hits", "status", "agreement"):
            assert actual_purity[key] == expected_purity[key], key
        for key in expected_stats.keys() - {"wall_time_s", "fallbacks"}:
            assert actual_stats[key] == expected_stats[key], key
        assert len(label.calls) == len(serial_label.calls)
        assert len(judge.calls) == len(serial_judge.calls)
        attempts = read_jsonl(directory / "labels.jsonl", LabelAttempt)
        assert attempts[0].theme_id == "t1"  # The final size order differs from the original order.
    finally:
        prefetch.close()
    assert prefetch.executor is None


def test_fast_theme_labels_before_slow_judge_finishes_without_early_publication(tmp_path, monkeypatch, settings):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    directory = make_dataset()
    original = {name: (directory / name).read_bytes() for name in ("themes.jsonl", "labels.jsonl")}
    slow_started, release_slow, fast_labelled = Event(), Event(), Event()

    class SlowJudge(FakeJudge):
        def generate_content(self, **kwargs):
            if json.loads(kwargs["contents"])["label"] == "Downloads fail":
                slow_started.set()
                assert release_slow.wait(10), "slow judge was never released"
            return super().generate_content(**kwargs)

    class Label(LabelClient):
        def take(self, route, kwargs):
            if kwargs["contents"].startswith("Theme: t0\n"):
                fast_labelled.set()
            return super().take(route, kwargs)

    prefetch = RelabelPrefetch("purity", settings, provider="gemini", client=Label())
    try:
        with ThreadPoolExecutor(1) as pool:
            future = pool.submit(purity.run_stage, "purity", settings, provider="gemini",
                                 client=SlowJudge(), relabel=prefetch)
            try:
                assert slow_started.wait(10)
                assert fast_labelled.wait(10), "fast theme waited for an unrelated slow judge"
                assert not future.done()
                assert {name: (directory / name).read_bytes() for name in original} == original
            finally:
                release_slow.set()
            assert future.result(timeout=10)["status"] == "complete"
        publish("purity", settings, prefetch=prefetch)
    finally:
        release_slow.set()
        prefetch.close()


def test_child_waits_for_updated_parent_label(tmp_path, monkeypatch, settings):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    make_dataset()
    parent_started, release_parent, child_started = Event(), Event(), Event()

    class Label(LabelClient):
        async def generate(self, **kwargs):
            prompt = kwargs["contents"]
            if prompt.startswith("Theme: t0\n"):
                parent_started.set()
                assert await asyncio.to_thread(release_parent.wait, 10)
            if prompt.startswith("Theme: child\n"):
                assert "Parent label: Updated ads label\n" in prompt
                child_started.set()
            result = self.take("gemini", kwargs)
            if prompt.startswith("Theme: t0\n"):
                payload = json.loads(result.text)
                payload["label"] = "Updated ads label"
                return gemini(payload)
            return result

    prefetch = RelabelPrefetch("purity", settings, provider="gemini", client=Label())
    try:
        purity.run_stage("purity", settings, provider="gemini", client=FakeJudge(), relabel=prefetch)
        assert parent_started.wait(10)
        assert prefetch.ready["child"].done() and not child_started.is_set()
        release_parent.set()
        publish("purity", settings, prefetch=prefetch)
        assert child_started.is_set()
    finally:
        release_parent.set()
        prefetch.close()


def test_dropped_themes_do_not_request_labels(tmp_path, monkeypatch, settings):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    directory = make_dataset()
    settings = replace(settings, min_records=16)
    client = LabelClient()
    prefetch = RelabelPrefetch("purity", settings, provider="gemini", client=client)
    try:
        purity.run_stage("purity", settings, provider="gemini", client=FakeJudge(), relabel=prefetch)
        purity.empty_temporal("purity", settings)
        result = label_stage.run_stage("purity", settings, provider="gemini", prefetch=prefetch)
        assert result["e5_denominator"] == 0 and not client.calls
        assert not (directory / "labels.jsonl").read_bytes()
    finally:
        prefetch.close()


def test_quota_stop_cancels_unpublished_relabels(tmp_path, monkeypatch, settings):
    from unwrapathon.label import purity_judge
    from unwrapathon.label.client import CallResult

    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    directory = make_dataset()
    original = (directory / "themes.jsonl").read_bytes()
    monkeypatch.setattr(purity_judge.Judge, "request", lambda *_: (CallResult(error="quota"), "quota", True))
    client = LabelClient()
    prefetch = RelabelPrefetch("purity", settings, provider="gemini", client=client)
    try:
        result = purity.run_stage("purity", settings, provider="gemini", relabel=prefetch)
        assert result["status"] == "quota_stop" and prefetch.stopped.is_set()
        assert (directory / "themes.jsonl").read_bytes() == original
        assert not client.calls
    finally:
        prefetch.close()


def test_stale_evidence_is_not_accepted_and_resume_disables_overlap(tmp_path, monkeypatch, settings):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    directory = make_dataset()
    prefetch = RelabelPrefetch("purity", settings, provider="gemini", client=LabelClient())
    try:
        purity.run_stage("purity", settings, provider="gemini", client=FakeJudge(), relabel=prefetch)
        temporal_stage.run_stage("purity", settings)
        with (directory / "records.jsonl").open("a", encoding="utf-8") as stream:
            stream.write("\n")
        with pytest.raises(ValueError, match="evidence changed"):
            prefetch.take()
        resumed = RelabelPrefetch("purity", settings, provider="gemini")
        assert not resumed.enabled and resumed.take() is None
        resumed.close()
    finally:
        prefetch.close()


def test_runner_uses_overlap_without_sending_labels_twice(tmp_path, monkeypatch, settings):
    from types import SimpleNamespace

    from unwrapathon.label import relabel

    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    directory = make_dataset()
    runner = load_script("run_pipeline")
    label, judge = LabelClient(), FakeJudge()
    original_purity = purity.run_stage
    workers = []

    def start(*args, **kwargs):
        worker = RelabelPrefetch(*args, **kwargs, client=label)
        workers.append(worker)
        return worker

    monkeypatch.setattr(relabel, "RelabelPrefetch", start)
    monkeypatch.setattr(purity, "run_stage", lambda *a, **kw: original_purity(*a, **kw, client=judge))
    args = SimpleNamespace(dataset="purity", offline=False, provider="gemini", bucket=None,
                           label_model=None, purity_model=None)
    result = runner.run_one("purity", args, settings)
    assert result["status"] == "complete"
    assert set(result["downstream_seconds"]) == {"temporal", "label"}
    assert len(workers) == 1 and workers[0].executor is None
    attempts = read_jsonl(directory / "labels.jsonl", LabelAttempt)
    assert len(label.calls) == len(attempts) == 3
    assert all(not attempt.cache_hit and attempt.verification.verdict == "VERIFIED" for attempt in attempts)


def test_child_waits_for_all_parent_judge_batches(tmp_path, monkeypatch, settings):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    make_dataset()
    settings = replace(settings, theme_purity_batch_size=1)
    started, release, child_done = Event(), Event(), Event()
    # Identify requests from the frozen candidate IDs, rather than changing the judge transport.
    _, _, labelled, emb, ids, records, _, _ = purity.load_inputs("purity", settings)
    candidates = purity.select_candidates(labelled, emb, ids, records, settings)
    blocked = candidates["t0"][0]["id"]
    child_ids = {row["id"] for row in candidates["child"]}
    seen_children = set()

    class Judge(FakeJudge):
        def generate_content(self, **kwargs):
            opaque = json.loads(kwargs["contents"])["blocks"][0]["id"]
            if opaque == blocked:
                started.set()
                assert release.wait(10)
            result = super().generate_content(**kwargs)
            if opaque in child_ids:
                seen_children.add(opaque)
                if seen_children == child_ids:
                    child_done.set()
            return result

    prefetch = RelabelPrefetch("purity", settings, provider="gemini", client=LabelClient())
    try:
        with ThreadPoolExecutor(1) as pool:
            future = pool.submit(purity.run_stage, "purity", settings, provider="gemini",
                                 client=Judge(), relabel=prefetch)
            try:
                assert started.wait(10) and child_done.wait(10)
                assert not prefetch.ready["t0"].done()
                assert not prefetch.ready["child"].done()
            finally:
                release.set()
            future.result(timeout=10)
        publish("purity", settings, prefetch=prefetch)
        assert "b000" not in prefetch.resolved["child"].member_block_ids
    finally:
        release.set()
        prefetch.close()
