"""Tiny synthetic stage artifacts; fixture generation never needs a model or network."""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from unwrapathon.contracts import (
    Block,
    EvidenceRecord,
    Provenance,
    TemporalState,
    Theme,
    ThemeLabel,
    Verdict,
)
from unwrapathon.io import write_json_atomic, write_jsonl_atomic
from unwrapathon.label.models import LabelAttempt
from unwrapathon.report import run_artifact as artifact
from unwrapathon.verify.verifier import verify

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/run_fixture.json"


def make_dataset(tmp_path, monkeypatch):
    """Single source of truth for the committed four-card-state fixture."""
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    directory = tmp_path / "processed" / "fixture"
    records = []
    for i in range(6):
        rid = f"00000000-0000-0000-0000-{i + 1:012d}"
        text = f"Review {i}: downloads stop playing when the phone screen locks."
        records.append(EvidenceRecord(
            record_id=rid, source_type="app_store", source_uri=f"https://example.org/reviews/{i}",
            content=text, content_raw=text, content_hash=f"{i:064x}", timestamp_source=i * 86400,
            timestamp_ingested=6 * 86400,
            provenance=Provenance(adapter="fixture", adapter_version="1", fetched_at=6 * 86400, external_id=str(i)),
            blocks=[Block(block_id=f"b{i}", record_id=rid, ordinal=0, char_start=0, char_end=len(text), text=text)],
            near_duplicate_of=records[0].record_id if i == 3 else None,
        ))
    memberships = [("verified", None, [0, 1, 2, 3]), ("partial", None, [2, 4, 5]),
                   ("rejected", None, [0, 4, 5]), ("unlabelled", "verified", [1, 3])]
    themes = [Theme(theme_id=name, parent_theme_id=parent,
                    member_record_ids=[records[i].record_id for i in members],
                    member_block_ids=[f"b{i}" for i in members], centroid=[1, 0])
              for name, parent, members in memberships]
    write_jsonl_atomic(directory / "records.jsonl", records)
    write_jsonl_atomic(directory / "themes.jsonl", themes)
    write_json_atomic(directory / "dataset.json", {"source_type": "app_store", "window_days": 90,
                                                   "raw_files": ["fixture_raw.jsonl"]})
    directory.mkdir(parents=True, exist_ok=True)
    np.save(directory / "block_embeddings.npy", np.array([[1., 0.]] * 6, dtype=np.float32))
    (directory / "block_ids.txt").write_text("".join(f"b{i}\n" for i in range(6)), encoding="utf-8")
    raw = {r.record_id: r.content_raw for r in records}
    attempts = []
    for theme, passes in ((themes[0], [0, 3]), (themes[1], [1]), (themes[2], [0])):
        for number, passed in enumerate(passes, 1):
            citations = [{"record_id": rid,
                          "quote": raw[rid] if j < passed else "An invented quote that is not present in any record."}
                         for j, rid in enumerate(theme.member_record_ids[:3])]
            label = ThemeLabel(label=f"{theme.theme_id.title()} downloads", summary="Playback stops on screen lock.",
                               citations=citations, confidence=.9)
            attempts.append(LabelAttempt(theme_id=theme.theme_id, attempt=number,
                                         model_requested="requested-model", model_served="served-model",
                                         label=label, verification=verify(label, theme.member_record_ids, raw),
                                         cache_hit=True))
    write_jsonl_atomic(directory / "labels.jsonl", attempts)
    temporal = {}
    for i, theme in enumerate(themes):
        state = TemporalState(bucket_seconds=86400, origin=0, n=[1, 2], x=[.1, .2],
                              s=[.01, .03], a=[.88, .88], e=[1, 3 - i], emerging=i == 1,
                              emerging_score=3 - i, rank_score=[.2, .7, .1, None][i])
        temporal[theme.theme_id] = {"bucket_counts": {0: 1, 1: 2}, "state": state.model_dump(), "p_latest": .9}
    # Illustrative schema/UI payload: this tiny fixture cannot satisfy E10 burn-in/n>=5.
    temporal["verified"]["drift"] = {
        "delta": .2, "p": .8, "shifting": True, "shifting_buckets": [1], "bucket": 1,
        "model_sha256": "0" * 64, "threshold_source": "synthetic_e10",
        "quotes": [{"record_id": records[1].record_id, "block_id": "b1",
                    "quote": records[1].content_raw, "score": .3}],
        "day_blocks": 2, "loose_blocks": 1,
    }
    stats = {
        "ingest_stats.json": {"raw_items": 8, "records": 6, "exact_duplicates": 2, "fallbacks": ["shared", "ingest"]},
        "embed_stats.json": {"model_used": "actual-embed", "near_duplicates": 1, "n_blocks": 6, "fallbacks": ["shared", "embed"]},
        "themes_meta.json": {"round0_path": "labelprop", "hdbscan_impl": "sklearn", "noise_frac": 1 / 6,
                              "n_blocks": 6, "n_themes": 3, "fallbacks": ["themes"]},
        "temporal.json": {"meta": {"gate_source": "trained", "bucket_seconds": 86400, "origin": 0, "latest_bucket": 1},
                          "themes": temporal, "fallbacks": ["temporal", "shared"]},
        "label_stats.json": {"models_served": {"z-model": 1, "served-model": 3}, "fallbacks": ["label"]},
    }
    for filename, payload in stats.items():
        write_json_atomic(directory / filename, payload)
    return directory


@pytest.fixture
def dataset(tmp_path, monkeypatch):
    return make_dataset(tmp_path, monkeypatch)


def test_fixture_validates():
    run = artifact.RunArtifact.model_validate_json(FIXTURE.read_text(encoding="utf-8"))
    assert len(run.records) == 6
    roots = [t for t in run.themes if t.parent_theme_id is None]
    assert len(roots) == 3
    assert {t.verification.verdict.value for t in roots} == {"VERIFIED", "PARTIAL", "REJECTED"}
    assert len(run.themes) == 4 and run.themes[-1].label is None


def test_drift_round_trip_and_legacy_null(dataset):
    temporal = json.loads((dataset / "temporal.json").read_text(encoding="utf-8"))
    run = artifact.build_run("fixture")
    assert run.themes[0].drift.model_dump() == temporal["themes"]["verified"]["drift"]
    assert all(theme.drift is None for theme in run.themes[1:])
    assert artifact.RunArtifact.model_validate_json(run.model_dump_json()) == run
    del temporal["themes"]["verified"]["drift"]
    write_json_atomic(dataset / "temporal.json", temporal)
    assert all(theme.drift is None for theme in artifact.build_run("fixture").themes)
    legacy = run.model_dump(mode="json")
    for theme in legacy["themes"]:
        del theme["drift"]
    assert all(theme.drift is None for theme in artifact.RunArtifact.model_validate(legacy).themes)


def test_drift_day_counts_are_optional_paired_and_bounded():
    base = {"delta": .2, "p": .8, "shifting": True, "bucket": 1, "model_sha256": "0" * 64,
            "threshold_source": "synthetic_e10"}
    older = artifact.ThemeDrift.model_validate(base)  # A run from before the quote floor.
    assert older.day_blocks is older.loose_blocks is None
    assert artifact.ThemeDrift.model_validate({**base, "day_blocks": 6, "loose_blocks": 6}).loose_blocks == 6
    for bad in ({"day_blocks": 6}, {"loose_blocks": 1}, {"day_blocks": 2, "loose_blocks": 3}):
        with pytest.raises(ValueError):
            artifact.ThemeDrift.model_validate({**base, **bad})


def test_fixture_regenerates_identically(dataset, tmp_path):
    add_group_fixture(dataset)
    target = tmp_path / "regenerated.json"
    artifact.write_run(artifact.build_run("fixture"), target)
    generated, stored = json.loads(target.read_text(encoding="utf-8")), json.loads(FIXTURE.read_text(encoding="utf-8"))
    for payload in (generated, stored):
        payload.pop("generated_at")
        for key in ("commit", "commit_dirty"):
            payload["meta"].pop(key)
        # New optional provenance is absent in the legacy fixture (its temporal.json has no hash).
        assert payload["meta"].pop("embedding_sha256", None) is None
        for key in ("gate_params", "detector", "policy", "settings_sha256"):
            assert payload["meta"].pop(key, None) is None
    assert generated == stored


def test_policy_and_canonical_settings_hash_round_trip(dataset):
    import hashlib
    from dataclasses import asdict, replace

    from unwrapathon.config import Settings
    from unwrapathon.report.stage import run_stage
    from unwrapathon.temporal.stage import run_stage as temporal_stage

    settings = Settings(readout_lambda=.7)
    temporal_stage("fixture", settings)
    temporal = json.loads((dataset / "temporal.json").read_text(encoding="utf-8"))["meta"]
    run_stage("fixture", settings)
    run = artifact.RunArtifact.model_validate_json((dataset / "run.json").read_text(encoding="utf-8"))
    assert run.meta.gate_source == "ema_baseline"
    for key in ("gate_params", "detector", "policy", "settings_sha256"):
        assert getattr(run.meta, key) == temporal[key]
    policy = run.meta.policy
    assert (policy["candidate"], policy["bucket_rule"], policy["alpha"]) == ("A1", "daily", .12)
    assert (policy["bars_passed"], policy["bars_total"]) == (11, 12)
    assert policy["known_failure"] == {"dataset": "spotify_90d", "bar": "T4", "blip_fpr": .2,
                                       "maximum_blip_fpr": .1}
    canonical = json.dumps({"settings": asdict(settings), "temporal_policy": policy},
                           sort_keys=True, separators=(",", ":"), allow_nan=False)
    assert run.meta.settings_sha256 == hashlib.sha256(canonical.encode()).hexdigest()
    assert artifact.build_run("fixture", settings=settings, timings={"report": 123}).meta.settings_sha256 == run.meta.settings_sha256
    # run.json copies the temporal stage's hash; a report run under other settings says so.
    changed = artifact.build_run("fixture", settings=replace(settings, emerging_min_n=6))
    assert changed.meta.settings_sha256 == run.meta.settings_sha256
    assert any(f.startswith("FALLBACK: settings:") for f in changed.meta.fallbacks)
    assert not any(f.startswith("FALLBACK: settings:") for f in run.meta.fallbacks)
    assert artifact.settings_sha256(replace(settings, emerging_min_n=6), policy) != run.meta.settings_sha256
    assert artifact.settings_sha256(settings, dict(reversed(list(policy.items())))) == run.meta.settings_sha256
    reordered = replace(settings, bucket_days=dict(reversed(list(settings.bucket_days.items()))))
    assert artifact.settings_sha256(reordered, policy) == run.meta.settings_sha256
    assert artifact.settings_sha256(settings, {**policy, "selection_rule": "changed"}) != run.meta.settings_sha256


def test_build_run_merges_stage_outputs(dataset):
    run = artifact.build_run("fixture")
    theme = run.themes[0]
    assert theme.state.rank_score == .2 and theme.bucket_counts == {0: 1, 1: 2}
    assert len(theme.label_attempts) == 2
    assert theme.label == theme.label_attempts[-1].label
    assert theme.verification.verdict.value == "VERIFIED" and theme.trust.citation_quality == 1
    assert theme.child_theme_ids == ["unlabelled"] and theme.record_count == 3
    assert run.themes[-1].verification is None and run.themes[-1].trust.citation_quality == 0
    assert run.themes[-1].trust.internal_consistency == 1
    assert set(run.records) == {rid for t in run.themes for rid in t.member_record_ids}
    assert theme.trust.temporal_freshness == pytest.approx(np.exp(-3.5 / 30))


def test_current_membership_revokes_stale_verified_badge(dataset):
    themes = artifact.read_jsonl(dataset / "themes.jsonl", Theme)
    themes[0].member_record_ids.pop(0)
    themes[0].member_block_ids.pop(0)
    write_jsonl_atomic(dataset / "themes.jsonl", themes)
    stored = (dataset / "labels.jsonl").read_bytes()
    run = artifact.build_run("fixture")
    theme = run.themes[0]
    assert theme.verification.verdict.value == "PARTIAL"
    assert theme.verification.passed == 2 and theme.verification.checked == 3
    assert theme.verification.failures[0].reason.value == "ID_NOT_IN_THEME"
    assert theme.trust.citation_quality == pytest.approx(2 / 3)
    assert theme.label_attempts[-1].verification.verdict.value == "VERIFIED"
    assert (dataset / "labels.jsonl").read_bytes() == stored
    assert [line for line in run.meta.fallbacks if line.startswith("FALLBACK: label verification:")] == [
        "FALLBACK: label verification: stale label for verified re-verified (VERIFIED -> PARTIAL)"]


def test_unchanged_labels_keep_identical_verification_without_fallback(dataset):
    run = artifact.build_run("fixture")
    for theme in run.themes:
        if theme.label is not None:
            assert theme.verification == theme.label_attempts[-1].verification
    assert not any(line.startswith("FALLBACK: label verification:") for line in run.meta.fallbacks)


@pytest.mark.parametrize("field", ["verdict", "passed", "checked", "failures", "explanation"])
def test_verification_drift_compares_evidence_fields_not_explanation(dataset, field):
    attempts = artifact.read_jsonl(dataset / "labels.jsonl", LabelAttempt)
    stored = attempts[1].verification
    if field == "verdict":
        stored.verdict = Verdict.PARTIAL
    elif field == "passed":
        stored.passed = 2
    elif field == "checked":
        stored.checked = 4
    elif field == "failures":
        stored.failures = attempts[0].verification.failures[:1]
    else:
        stored.explanation = "Historical wording only"
    write_jsonl_atomic(dataset / "labels.jsonl", attempts)
    run = artifact.build_run("fixture")
    theme = run.themes[0]
    assert theme.verification.verdict.value == "VERIFIED"
    assert theme.verification.passed == theme.verification.checked == 3
    assert theme.verification.failures == []
    assert theme.label_attempts[-1].verification == stored
    lines = [line for line in run.meta.fallbacks if line.startswith("FALLBACK: label verification:")]
    expected = [] if field == "explanation" else [
        f"FALLBACK: label verification: stale label for verified re-verified ({stored.verdict.value} -> VERIFIED)"]
    assert lines == expected


def test_meta_names_models_used(dataset):
    meta = artifact.build_run("fixture").meta
    assert (meta.embedding_model, meta.round0_path, meta.hdbscan_impl, meta.gate_source) == (
        "actual-embed", "labelprop", "sklearn", "trained")
    assert meta.label_models_served == ["served-model", "z-model"]
    assert meta.counts.model_dump() == {"raw_items": 8, "records": 6, "exact_duplicates": 2,
                                        "near_duplicates": 1, "blocks": 6, "noise_blocks": 1, "themes": 3}
    assert (meta.bucket_seconds, meta.bucket_origin, meta.latest_bucket) == (86400, 0, 1)
    assert all(value is None for value in meta.timings_s.model_dump().values())
    write_json_atomic(dataset / "pipeline_timings.json", {"embed": .125})
    assert artifact.build_run("fixture").meta.timings_s.embed == .125


@pytest.mark.parametrize("embed_hash,themes_hash", [
    ("a" * 64, "a" * 64), (None, None),
    ("a" * 64, "b" * 64), ("a" * 64, None), (None, "b" * 64),
])
def test_embedding_hash_propagates_or_fails_closed(dataset, embed_hash, themes_hash):
    for filename, value in (("embed_stats.json", embed_hash), ("themes_meta.json", themes_hash)):
        payload = json.loads((dataset / filename).read_text(encoding="utf-8"))
        if value is not None:
            payload["embedding_sha256"] = value
        write_json_atomic(dataset / filename, payload)
    if embed_hash != themes_hash:
        with pytest.raises(ValueError, match="embedding_sha256 mismatch"):
            artifact.build_run("fixture")
    else:
        run = artifact.build_run("fixture")
        assert run.meta.embedding_sha256 == embed_hash
        artifact.write_run(run, dataset / "run.json")
        assert artifact.RunArtifact.model_validate_json(
            (dataset / "run.json").read_text(encoding="utf-8")).meta.embedding_sha256 == embed_hash


def test_fallbacks_union_across_stats_files(dataset):
    assert artifact.build_run("fixture").meta.fallbacks == ["shared", "ingest", "embed", "themes", "temporal", "label"]


def test_missing_optional_stats_are_null(dataset):
    for name in ("ingest_stats.json", "embed_stats.json", "themes_meta.json", "temporal.json", "label_stats.json"):
        (dataset / name).unlink()
    meta = artifact.build_run("fixture").meta
    for name in ("embedding_model", "round0_path", "hdbscan_impl", "gate_source", "label_models_served",
                 "bucket_seconds", "bucket_origin", "latest_bucket"):
        assert getattr(meta, name) is None
    assert all(value is None for key, value in meta.counts.model_dump().items() if key != "themes")
    assert meta.fallbacks == []


@pytest.mark.parametrize("filename", ["themes.jsonl", "records.jsonl"])
def test_required_inputs_have_clear_errors(dataset, filename):
    (dataset / filename).unlink()
    with pytest.raises(FileNotFoundError, match=filename):
        artifact.build_run("fixture")


def test_block_rows_validated(dataset):
    (dataset / "block_ids.txt").write_text("b0\nb0\n", encoding="utf-8")
    with pytest.raises(ValueError, match="row-aligned"):
        artifact.build_run("fixture")


def test_missing_labels_and_embeddings(dataset):
    for filename in ("labels.jsonl", "block_embeddings.npy", "block_ids.txt"):
        (dataset / filename).unlink()
    run = artifact.build_run("fixture")
    for theme in run.themes:
        assert theme.label is None and theme.verification is None and theme.label_attempts == []
        assert theme.trust.citation_quality == 0 and theme.trust.internal_consistency == 0


def test_final_attempt_without_label_is_unlabelled(dataset):
    attempts = artifact.read_jsonl(dataset / "labels.jsonl", LabelAttempt)
    attempts[1].label = None
    write_jsonl_atomic(dataset / "labels.jsonl", attempts)
    theme = artifact.build_run("fixture").themes[0]
    assert theme.label is None and theme.verification is None and theme.trust.citation_quality == 0
    assert len(theme.label_attempts) == 2


def test_freshness_reference_excludes_near_duplicates(dataset):
    records = artifact.read_jsonl(dataset / "records.jsonl", EvidenceRecord)
    records[5].near_duplicate_of = records[4].record_id
    write_jsonl_atomic(dataset / "records.jsonl", records)
    # The dataset reference is now day 4, not day 5 or wall time.
    assert artifact.build_run("fixture").themes[0].trust.temporal_freshness == pytest.approx(np.exp(-2.5 / 30))


def test_git_unavailable_is_explicit(monkeypatch):
    def unavailable(*args, **kwargs):
        raise OSError("git unavailable")
    monkeypatch.setattr(artifact.subprocess, "run", unavailable)
    assert artifact._git_state() == ("unknown", None)


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"scripts/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_runner_offline_sets_hf_env_before_imports(dataset):
    code = """
import importlib.abc
import json
import os
import runpy
import sys
from unwrapathon import config

config.load_env = lambda: None
observed = []
class ObserveReportImport(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'unwrapathon.report.stage':
            observed.append(os.environ.get('HF_HUB_OFFLINE'))
        return None

sys.meta_path.insert(0, ObserveReportImport())
sys.argv = ['scripts/run_pipeline.py', '--dataset', 'fixture', '--from', 'report',
            '--until', 'report', '--offline']
try:
    runpy.run_path('scripts/run_pipeline.py', run_name='__main__')
except SystemExit as exc:
    assert exc.code == 0
print(json.dumps({'hf': os.environ.get('HF_HUB_OFFLINE'),
                  'at_import': observed, 'modules': sorted(sys.modules)}))
"""
    result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env={**os.environ, "HF_HUB_OFFLINE": "0"},
                            capture_output=True, text=True, timeout=30, check=False)
    assert result.returncode == 0, result.stderr
    observed = json.loads(result.stdout.splitlines()[-1])
    assert observed["hf"] == "1" and observed["at_import"] == ["1"]
    forbidden = ("google.genai", "anthropic", "sentence_transformers", "umap",
                 "unwrapathon.embed", "unwrapathon.themes")
    assert not any(n == prefix or n.startswith(prefix + ".")
                   for n in observed["modules"] for prefix in forbidden)
    assert (dataset / "run.json").is_file()


def test_runner_stage_range():
    runner = load_script("run_pipeline")
    assert runner.stage_range("embed", "temporal", no_split=True) == ("embed", "themes", "temporal")
    assert runner.stage_range("report", "report") == ("report",)
    with pytest.raises(ValueError):
        runner.stage_range("label", "ingest")


def test_runner_passes_options_and_reuses_window(dataset, monkeypatch):
    runner = load_script("run_pipeline")
    calls = []
    def imported(name):
        return SimpleNamespace(run_stage=lambda *a, **kw: calls.append((name, a, kw)))
    # Replace the runner's own reference only: patching importlib.import_module itself
    # also breaks third-party imports (networkx via importlib.resources) during main().
    monkeypatch.setattr(runner, "importlib", SimpleNamespace(import_module=imported))
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    assert runner.main(["--dataset", "fixture", "--until", "group", "--offline", "--no-split", "--embed-model", "embed-x",
                        "--theme-purity-rule", "off",
                        "--label-model", "label-x", "--round0", "labelprop", "--bucket", "week",
                        "--provider", "anthropic"]) == 0
    assert calls[0][2] == {"raw_globs": ["fixture_raw.jsonl"], "window_days": 90}
    assert calls[1][2] == {"embed_model": "embed-x", "offline": True}
    assert calls[2][2] == {"round0": "labelprop"}
    assert calls[3][2] == {"bucket": "week"}
    assert calls[4][2] == {"model": "label-x", "provider": "anthropic", "offline": True}
    assert calls[5][0] == "unwrapathon.group.stage" and calls[5][2] == calls[4][2]
    timings = json.loads((dataset / "pipeline_timings.json").read_text(encoding="utf-8"))
    assert timings["report"] is None and all(timings[s] >= 0 for s in timings if s != "report")


def test_report_runner_subprocess(dataset):
    result = subprocess.run([sys.executable, "scripts/run_pipeline.py", "--dataset", "fixture", "--from", "report",
                             "--offline"], cwd=ROOT, capture_output=True, text=True, timeout=10, check=False)
    assert result.returncode == 0, result.stderr
    run = artifact.RunArtifact.model_validate_json((dataset / "run.json").read_text(encoding="utf-8"))
    timings = json.loads((dataset / "pipeline_timings.json").read_text(encoding="utf-8"))
    assert run.meta.timings_s.report is None and timings["report"] > 0 and "report:" in result.stdout


def test_partial_runner_preserves_timings_and_writes_report_once(dataset, monkeypatch):
    from unwrapathon.report import stage as report_stage
    runner = load_script("run_pipeline")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    previous = {stage: float(i) for i, stage in enumerate(artifact.Timings.model_fields, 1)}
    write_json_atomic(dataset / "pipeline_timings.json", previous)
    build = Mock(wraps=report_stage.build_run)
    write = Mock(wraps=report_stage.write_run)
    monkeypatch.setattr(report_stage, "build_run", build)
    monkeypatch.setattr(report_stage, "write_run", write)
    monkeypatch.setattr(artifact, "write_run", write)
    monkeypatch.setattr(runner, "perf_counter", Mock(side_effect=[10., 10.25]))
    assert runner.main(["--dataset", "fixture", "--from", "report", "--until", "report", "--offline"]) == 0
    build.assert_called_once()
    assert build.call_args.kwargs["timings"] == previous
    write.assert_called_once()
    run = artifact.RunArtifact.model_validate_json((dataset / "run.json").read_text(encoding="utf-8"))
    assert run.meta.timings_s.model_dump() == previous
    current = json.loads((dataset / "pipeline_timings.json").read_text(encoding="utf-8"))
    assert current == {**previous, "report": .25}
    # A subsequent report includes the prior single build/write's measured duration.
    report_stage.run_stage("fixture")
    next_run = artifact.RunArtifact.model_validate_json((dataset / "run.json").read_text(encoding="utf-8"))
    assert next_run.meta.timings_s.model_dump() == current


@pytest.mark.parametrize("contents", ["not json", "[]", '{"embed": "invalid"}'])
def test_runner_ignores_invalid_prior_timings(dataset, monkeypatch, contents):
    runner = load_script("run_pipeline")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    (dataset / "pipeline_timings.json").write_text(contents, encoding="utf-8")
    assert runner.main(["--dataset", "fixture", "--from", "report", "--until", "report", "--offline"]) == 0
    timings = json.loads((dataset / "pipeline_timings.json").read_text(encoding="utf-8"))
    assert timings["report"] >= 0
    assert all(timings[s] is None for s in timings if s != "report")


def test_serve_uses_loopback_and_explicit_run(monkeypatch):
    server = load_script("serve")
    monkeypatch.setattr(server, "load_env", lambda: None)
    monkeypatch.setattr(server, "require_openai_key", lambda: None)
    mocked = Mock()
    monkeypatch.setattr(server.uvicorn, "run", mocked)
    assert server.main(["--dataset", "fixture", "--run", str(FIXTURE), "--port", "8765"]) == 0
    assert mocked.call_args.kwargs == {"host": "127.0.0.1", "port": 8765}


@pytest.mark.parametrize("ready", [True, False])
def test_e6_measurement_and_cleanup(dataset, monkeypatch, capsys, ready):
    e6 = load_script("measure_e6")
    artifact.write_run(artifact.build_run("fixture"), dataset / "run.json")
    monkeypatch.setattr(e6, "load_env", lambda: None)
    probe = Mock()
    probe.__enter__ = Mock(return_value=probe)
    probe.__exit__ = Mock(return_value=False)
    monkeypatch.setattr(e6.socket, "socket", Mock(return_value=probe))
    real_clock = e6.time.perf_counter
    def clock():
        probe.bind.assert_called_once_with(("127.0.0.1", 8765))
        probe.__exit__.assert_called_once()
        return real_clock()
    monkeypatch.setattr(e6.time, "perf_counter", clock)
    pipeline = Mock()
    monkeypatch.setattr(e6.subprocess, "run", pipeline)
    server = Mock(returncode=1)
    server.poll.return_value = None if ready else 1
    monkeypatch.setattr(e6.subprocess, "Popen", Mock(return_value=server))
    response = Mock(status=200)
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    opener = Mock()
    opener.open.return_value = response
    monkeypatch.setattr(e6, "build_opener", lambda *a: opener)
    args = ["--dataset", "fixture", "--raw", "tiny/*.jsonl"]
    if ready:
        assert e6.main(args) == 0
        output = capsys.readouterr().out
        assert "total_wall_s:" in output and "blocks: 6" in output and "timings_s:" in output
        server.terminate.assert_called_once()
        assert opener.open.call_args.args[0] == "http://127.0.0.1:8765/themes"
    else:
        with pytest.raises(RuntimeError, match="exited"):
            e6.main(args)
    server.wait.assert_called_once()
    command = pipeline.call_args.args[0]
    assert command[0] == sys.executable and "--offline" in command and "tiny/*.jsonl" in command


def test_e6_refuses_occupied_port_before_timing_or_launch(monkeypatch, capsys):
    e6 = load_script("measure_e6")
    monkeypatch.setattr(e6, "load_env", lambda: None)
    probe = Mock()
    probe.__enter__ = Mock(return_value=probe)
    probe.__exit__ = Mock(return_value=False)
    probe.bind.side_effect = OSError("Address already in use")
    monkeypatch.setattr(e6.socket, "socket", Mock(return_value=probe))
    timer, pipeline, server = Mock(), Mock(), Mock()
    monkeypatch.setattr(e6.time, "perf_counter", timer)
    monkeypatch.setattr(e6.subprocess, "run", pipeline)
    monkeypatch.setattr(e6.subprocess, "Popen", server)
    with pytest.raises(SystemExit) as exc:
        e6.main(["--dataset", "fixture", "--raw", "tiny/*.jsonl", "--port", "8765"])
    assert exc.value.code != 0
    assert "127.0.0.1:8765" in capsys.readouterr().err
    probe.bind.assert_called_once_with(("127.0.0.1", 8765))
    probe.__exit__.assert_called_once()
    timer.assert_not_called()
    pipeline.assert_not_called()
    server.assert_not_called()


def test_skipped_small_child_keeps_stored_verification(dataset):
    attempts = artifact.read_jsonl(dataset / "labels.jsonl", artifact.LabelAttempt)
    parent = next(a for a in reversed(attempts) if a.theme_id == "verified")
    skipped = parent.model_copy(update={
        "theme_id": "unlabelled", "attempt": 1, "skipped_small_child": True, "api_calls": 0,
        "verification": parent.verification.model_copy(update={
            "verdict": Verdict.REJECTED, "checked": 0, "passed": 0, "failures": [],
            "explanation": "child too small to verify"}),
    })
    write_jsonl_atomic(dataset / "labels.jsonl", [*attempts, skipped])
    run = artifact.build_run("fixture")
    child = next(t for t in run.themes if t.theme_id == "unlabelled")
    assert child.label == parent.label
    assert child.verification.verdict.value == "REJECTED" and child.verification.checked == 0
    assert not any(line.startswith("FALLBACK: label verification:") for line in run.meta.fallbacks)


def add_group_fixture(directory):
    """Two topics over the existing fixture; preserve all four theme-card states."""
    from unwrapathon.config import Settings
    from unwrapathon.temporal.buckets import bucketise
    from unwrapathon.temporal.gate import GateParams
    from unwrapathon.temporal.stage import group_states
    from unwrapathon.themes.groups import ThemeGroup, group_id_for, union_theme

    run = artifact.build_run("fixture")
    label = run.themes[0].label.model_copy(update={"label": "Downloads stop on screen lock"})
    groups = [ThemeGroup(group_id=group_id_for(["partial", "verified"]),
                         theme_ids=["partial", "verified"], label=label,
                         verification=verify(label, list(run.records),
                                             {rid: record.content_raw for rid, record in run.records.items()})),
              ThemeGroup(group_id=group_id_for(["rejected"]), theme_ids=["rejected"])]
    records = artifact.read_jsonl(directory / "records.jsonl", EvidenceRecord)
    by_id = {theme.theme_id: theme for theme in run.themes}
    buckets = bucketise([union_theme(group, by_id) for group in groups], records, "app_store", Settings())
    states = group_states(buckets.n, buckets.N, buckets.bucket_seconds, buckets.origin,
                          deployment={"gate_params": GateParams().to_dict()})
    for group, state in zip(groups, states, strict=True):
        group.state = state
    write_jsonl_atomic(directory / "groups.jsonl", sorted(groups, key=lambda group: group.group_id))


def test_topics_round_trip_and_union_trust(dataset):
    add_group_fixture(dataset)
    run = artifact.build_run("fixture", timings={"group": .25})
    assert len(run.topics) == 2 and run.meta.timings_s.group == .25
    multi = next(topic for topic in run.topics if len(topic.theme_ids) == 2)
    singleton = next(topic for topic in run.topics if len(topic.theme_ids) == 1)
    assert multi.bucket_counts == {0: 1, 1: 1, 2: 1, 4: 1, 5: 1}
    assert multi.state.n == [1, 1, 1, 0, 1, 1] and multi.verification.verdict is Verdict.VERIFIED
    assert multi.trust.corroboration == pytest.approx(1 - np.exp(-5 / 20))
    assert multi.trust.temporal_freshness == pytest.approx(np.exp(-2.5 / 30))
    assert multi.trust.internal_consistency == 1
    assert singleton.label == run.themes[2].label and singleton.verification == run.themes[2].verification
    assert singleton.trust == run.themes[2].trust
    assert artifact.RunArtifact.model_validate_json(run.model_dump_json()) == run
    old = run.model_dump(mode="json")
    del old["topics"]
    del old["meta"]["timings_s"]["group"]
    legacy = artifact.RunArtifact.model_validate(old)
    assert legacy.topics == [] and legacy.meta.timings_s.group is None


def test_legacy_groups_without_state_still_validate(dataset):
    add_group_fixture(dataset)
    groups = [json.loads(line) for line in (dataset / "groups.jsonl").read_text().splitlines()]
    for group in groups:
        del group["state"]
    write_jsonl_atomic(dataset / "groups.jsonl", groups)
    run = artifact.build_run("fixture")
    assert len(run.topics) == 2 and all(topic.state is None for topic in run.topics)


def test_topic_reverification_revokes_stale_badge(dataset):
    add_group_fixture(dataset)
    records = artifact.read_jsonl(dataset / "records.jsonl", EvidenceRecord)
    records[0].content_raw = "The old cited wording is no longer present here."
    write_jsonl_atomic(dataset / "records.jsonl", records)
    run = artifact.build_run("fixture")
    multi = next(topic for topic in run.topics if len(topic.theme_ids) == 2)
    assert multi.verification.verdict is Verdict.PARTIAL
    assert multi.trust.citation_quality == pytest.approx(2 / 3)
    assert any("topic verification: stale label" in message for message in run.meta.fallbacks)


@pytest.mark.parametrize("changed", ["themes.jsonl", "labels.jsonl"])
def test_stale_group_inputs_drop_topics_with_fallback(dataset, changed):
    from unwrapathon.themes.groups import group_inputs, grouping_algorithm

    add_group_fixture(dataset)
    write_json_atomic(dataset / "group_stats.json", {"inputs": group_inputs(dataset),
                                                     "algorithm": grouping_algorithm()})
    assert len(artifact.build_run("fixture").topics) == 2
    path = dataset / changed
    path.write_bytes(path.read_bytes() + b"\n")
    # Fingerprints must be checked before parsing even a corrupt stored state.
    (dataset / "groups.jsonl").write_text('{"state": "invalid"}\n', encoding="utf-8")
    run = artifact.build_run("fixture")
    assert run.topics == []
    assert any(line.startswith("FALLBACK: topics: themes or labels changed") for line in run.meta.fallbacks)


@pytest.mark.parametrize("members", [[], ["missing"], ["unlabelled"], ["partial", "partial"]])
def test_invalid_topic_membership_rejected(dataset, members):
    add_group_fixture(dataset)
    run = artifact.build_run("fixture").model_dump(mode="json")
    run["topics"][0]["theme_ids"] = members
    with pytest.raises(ValueError, match="Topic members"):
        artifact.RunArtifact.model_validate(run)


def test_report_scopes_both_theme_and_topic_labels(dataset, monkeypatch):
    from unwrapathon.ingest.spans import build_member_spans
    from unwrapathon.themes.groups import union_theme

    add_group_fixture(dataset)
    records = artifact.read_jsonl(dataset / "records.jsonl", EvidenceRecord)
    record = records[0]
    cut = record.content.index("when")
    record.blocks[0].char_end = cut - 1
    record.blocks[0].text = record.content[:cut - 1]
    record.blocks.append(Block(block_id="other", record_id=record.record_id, ordinal=1,
                               char_start=cut, char_end=len(record.content), text=record.content[cut:]))
    write_jsonl_atomic(dataset / "records.jsonl", records)
    by_record = {record.record_id: record for record in records}
    themes = artifact.read_jsonl(dataset / "themes.jsonl", Theme)
    expected = {theme.theme_id: build_member_spans(theme, by_record) for theme in themes}
    from unwrapathon.themes.groups import ThemeGroup
    for group in artifact.read_jsonl(dataset / "groups.jsonl", ThemeGroup):
        expected[group.group_id] = build_member_spans(union_theme(group, {t.theme_id: t for t in themes}), by_record)
    seen = []
    def observed(label, member_ids, raw, *, member_spans):
        assert member_spans in expected.values()
        seen.append(member_spans)
        return verify(label, member_ids, raw, member_spans=member_spans)
    monkeypatch.setattr(artifact, "verify", observed)
    labels_before = (dataset / "labels.jsonl").read_bytes()
    run = artifact.build_run("fixture")
    assert len(seen) == 4  # Three labelled themes plus the multi-theme topic.
    for card in (run.themes[0], next(t for t in run.topics if len(t.theme_ids) == 2)):
        assert card.verification.verdict is Verdict.PARTIAL
        assert card.verification.failures[0].reason.value == "OUTSIDE_MEMBER_SPAN"
    assert (dataset / "labels.jsonl").read_bytes() == labels_before


@pytest.mark.parametrize("algorithm", [None, {"name": "older_grouping", "version": 1, "parameters": {}}])
def test_groups_from_another_algorithm_drop_topics_with_fallback(dataset, algorithm):
    from unwrapathon.themes.groups import group_inputs

    add_group_fixture(dataset)
    stats = {"inputs": group_inputs(dataset)} | ({"algorithm": algorithm} if algorithm else {})
    write_json_atomic(dataset / "group_stats.json", stats)
    run = artifact.build_run("fixture")
    assert run.topics == []
    assert any(line.startswith("FALLBACK: topics: groups were made by another grouping algorithm")
               for line in run.meta.fallbacks)

