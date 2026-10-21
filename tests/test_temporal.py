"""Synthetic temporal API, causal recurrences, metrics, training and artifact checks."""

import json
import runpy
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from time import perf_counter

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from scipy.special import expit

from unwrapathon import io, paths
from unwrapathon.config import Settings
from unwrapathon.temporal import gate
from unwrapathon.temporal.baselines import run_ema, run_zscore
from unwrapathon.temporal.detector import detect, head_features, head_flags
from unwrapathon.temporal.gate import GateParams, HeadParams, gaps, run_gate
from unwrapathon.temporal.signals import (
    display_multiple,
    emerging_flags,
    emerging_score,
    fading_flags,
)
from unwrapathon.temporal.synthetic import (
    Event,
    SyntheticSet,
    make_series,
    persistent_labels,
)
from unwrapathon.temporal.train import (
    detectable_events,
    diagnosis,
    e3_verdicts,
    evaluate,
    event_metrics,
    train_detector,
    train_gate,
)


def test_w0_identity() -> None:
    data = make_series(K=8, T=32, seed=11)
    params = GateParams(mu=(1, 2, 3, 4, 5), sigma=(0.01, 2, 3, 4, 5))
    result = run_gate(data.n, data.N, params)
    ema = run_ema(data.n, data.N, alpha=1 - expit(2.0))
    assert_allclose(result.s, ema.s, rtol=0, atol=1e-9)
    assert_allclose(result.a, expit(2.0), rtol=0, atol=1e-15)
    assert_allclose(result.e, emerging_score(result.x, result.s))
    assert_array_equal(result.e[:, 0], 0)


def test_emerging_needs_two_buckets() -> None:
    flags = emerging_flags([[0, 2, 0, 2, 2, 3]], [[9] * 6])
    assert_array_equal(flags, [[False, False, False, False, True, True]])
    longer = emerging_flags([[2] * 4], [[5] * 4], replace(Settings(), emerging_persist=3))
    assert_array_equal(longer, [[False, False, True, True]])


def test_emerging_needs_min_n() -> None:
    assert_array_equal(emerging_flags([[3] * 5], [[5, 4, 5, 5, 4]]),
                       [[False, False, False, True, False]])


def test_fading_rule() -> None:
    assert_array_equal(fading_flags([[0, 4, 1, 0.99, 8, 2, 1.99], [0] * 7]),
                       [[False, False, False, True, False, False, True], [False] * 7])


def test_share_cancels_traffic() -> None:
    # Default gate: log-N weight is zero and no counts cross the min-n boundary.
    n, N = np.array([[5, 5, 50, 50, 5, 5]]), np.full(6, 500)
    first, doubled = run_gate(n, N), run_gate(2 * n, 2 * N)
    for name in ("x", "s", "e"):
        assert_allclose(getattr(first, name), getattr(doubled, name), rtol=0, atol=1e-15)
    assert_array_equal(emerging_flags(first.e, n), emerging_flags(doubled.e, 2 * n))
    assert_array_equal(fading_flags(first.s), fading_flags(doubled.s))
    # Learned log-N gates are intentionally NOT invariant to changed evidence volume.
    params = GateParams(w=(0, 0, 0, 1, 0), b=-4)
    assert not np.allclose(run_gate(n, N, params).s, run_gate(2 * n, 2 * N, params).s)


def test_synthetic_labels_definition() -> None:
    data = make_series(seed=11)
    again = make_series(seed=11)
    assert_array_equal(data.n, again.n)
    assert_array_equal(data.N, again.N)
    assert data.events == again.events
    expected = np.zeros_like(data.labels)
    for theme in range(data.n.shape[0]):
        high = data.rate[theme] >= 2 * data.base[theme]
        for t in range(high.size):
            expected[theme, t] = high[t] and (
                (t > 0 and high[t - 1]) or (t + 1 < high.size and high[t + 1]))
    assert_array_equal(data.labels, expected)
    assert {event.kind for event in data.events} == {"step", "ramp", "blip"}
    for event in data.events:
        assert data.rate[event.theme, event.onset] >= 2 * data.base[event.theme, event.onset]
        if event.kind == "blip":
            assert not data.labels[event.theme, event.onset:event.end].any()
        else:
            assert data.labels[event.theme, event.onset:event.end].all()
    assert np.all(data.base.sum(axis=0) <= 1)
    assert np.all(data.rate.sum(axis=0) <= 0.95 + 1e-12)
    assert np.all((data.N >= 590 * 0.55 - 1) & (data.N <= 590 * 1.45 + 1))
    assert_array_equal(persistent_labels(np.array([[2, 2, 1, 2, 1, 2, 2]]), np.ones((1, 7))),
                       [[True, True, False, False, False, True, True]])


def test_fgdn_citation_comment() -> None:
    expected = "# Idea borrowed from UT-DOM src/memory/fgdn/fgdn_config.py:137 (decay_bias_init = 2.0) and fgdn_core.py:181–196 (retention-biased sigmoid decay)."
    assert expected in Path(gate.__file__).read_text(encoding="utf-8")


def test_train_improves_or_reports() -> None:
    data = make_series(K=8, T=32, seed=17)
    started = perf_counter()
    result = train_gate(data, maxiter=200)
    assert perf_counter() - started < 10
    assert np.isfinite(result.final_loss)
    assert result.final_loss <= result.initial_loss
    report = result.diagnostics()
    assert report["improved"] == (result.final_loss < result.initial_loss - 1e-9)
    assert report["near_zero_w"] == (max(abs(w) for w in result.params.w) <= 1e-6)
    assert report["message"] and report["optimizer"] == "Nelder-Mead"
    if not report["improved"]:
        assert_allclose(result.params.w, 0, atol=1e-6)
    metrics = evaluate(make_series(K=8, T=32, seed=18), result.params)
    assert e3_verdicts(metrics)["bucket_f1_gt_ema"] == (
        metrics["gate"]["bucket_f1"] > metrics["EMA"]["bucket_f1"])


def test_gate_params_round_trip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    params = GateParams(w=(1, -2, 3, -4, 5), b=0.4,
                        mu=(0.01, 0.02, 0, 6, 2), sigma=(0.03, 0.04, 0.05, 0.2, 3))
    target = paths.cache_dir("gate") / "gate_params.json"
    io.write_json_atomic(target, {**params.to_dict(), "metrics": {}})
    restored = GateParams.from_dict(json.loads(target.read_text(encoding="utf-8")))
    assert restored == params
    data = make_series(K=4, T=16, seed=11)
    assert_array_equal(run_gate(data.n, data.N, params).s, run_gate(data.n, data.N, restored).s)
    assert GateParams.from_dict({"w": [0] * 5, "b": 2}) == GateParams()


def test_gap_and_scaled_recurrence() -> None:
    n, N = np.array([[0, 0, 5, 0, 7], [5, 0, 0, 4, 0]]), np.array([0, 500, 600, 400, 700])
    assert_array_equal(gaps(n), [[0, 1, 2, 1, 2], [0, 1, 2, 3, 1]])
    params = GateParams(w=(1, -2, 0.5, 0.3, -0.2), b=1,
                        mu=(0.01, 0.02, 0, 6, 2), sigma=(0.03, 0.04, 0.05, 0.2, 3))
    result = run_gate(n, N, params)
    previous = result.x[:, 0]
    for t in range(n.shape[1]):
        features = np.stack((result.x[:, t], previous, result.x[:, t] - previous,
                             np.full(2, np.log1p(N[t])), gaps(n)[:, t]), axis=1)
        retention = expit(((features - params.mu) / params.sigma) @ params.w + params.b)
        assert_allclose(result.a[:, t], retention)
        previous = retention * previous + (1 - retention) * result.x[:, t]
        assert_allclose(result.s[:, t], previous)
    assert_array_equal(result.x[:, 0], 0)
    assert_allclose(display_multiple(result.e), result.e + 1)


def test_causality_and_zscore() -> None:
    n, N = np.array([[5, 6, 4, 7, 5, 30, 40, 5, 4]]), np.full(9, 500)
    for runner, names in ((run_gate, ("s", "a", "e")), (run_ema, ("s", "e")),
                          (run_zscore, ("s", "z"))):
        full, prefix = runner(n, N), runner(n[:, :7], N[:7])
        for name in names:
            assert_allclose(getattr(full, name)[:, :7], getattr(prefix, name))
    result = run_zscore(n, N)
    history = result.x[:, 1:8]
    assert_allclose(result.z[:, 8], (result.x[:, 8] - history.mean(axis=1)) /
                    (history.std(axis=1) + Settings().eps))
    assert_array_equal(result.z[:, 0], 0)


def test_event_metrics_do_not_hide_misses_or_late_flags() -> None:
    labels = np.zeros((3, 7), dtype=bool)
    labels[0, 1:5] = True
    labels[1, 3:7] = True
    events = (Event(0, "step", 1, 5), Event(1, "ramp", 3, 7), Event(2, "blip", 2, 3))
    data = SyntheticSet(np.zeros((3, 7), dtype=int), np.ones(7, dtype=int), labels, events,
                        np.ones((3, 7)), np.ones((3, 7)), 0)
    flags = np.zeros_like(labels)
    flags[0, 3] = flags[1, 4] = flags[2, 3] = True
    metrics = event_metrics(data, flags)
    assert metrics["persistent_recall"] == 0.5
    assert metrics["blip_fpr"] == 1
    assert metrics["mean_delay"] == metrics["max_delay"] == 1
    assert metrics["missed_events"] == 1
    assert metrics["bucket_f1"] == 4 / 11
    assert not e3_verdicts({"gate": metrics, "EMA": metrics})["max_delay_le_1_no_misses"]
    empty = event_metrics(data, np.zeros_like(flags))
    assert empty["mean_delay"] is None and empty["max_delay"] is None


@pytest.mark.parametrize("kwargs", [{"w": (0, 0)}, {"sigma": (1, 1, 0, 1, 1)},
                                    {"b": float("nan")}])
def test_invalid_params(kwargs: dict) -> None:
    with pytest.raises(ValueError):
        GateParams(**kwargs)


def test_input_shapes_and_empty_traffic() -> None:
    result = run_gate(np.zeros((2, 1)), [0])
    for values in (result.x, result.s, result.e):
        assert_array_equal(values, np.zeros((2, 1)))
    for n, N in (([[1, 2]], [3]), ([[1, -2]], [3, 4]), ([], []), ([[1]], [np.nan])):
        with pytest.raises(ValueError):
            run_gate(n, N)
    with pytest.raises(ValueError):
        GateParams.from_dict({"w": [0] * 5, "b": 2, "mu": [0] * 5})


def test_cli_artifact(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    script = Path(__file__).resolve().parents[1] / "scripts/train_gate.py"
    main = runpy.run_path(str(script))["main"]
    assert main(["--themes", "4", "--buckets", "16", "--maxiter", "2",
                 "--train-seed", "21", "--heldout-seed", "22"]) == 0
    payload = json.loads((paths.cache_dir("gate") / "gate_params.json").read_text(encoding="utf-8"))
    assert set(payload["metrics"]) == {"gate", "EMA", "z-score", "EMA+head", "gate+head"}
    assert payload["seeds"] == {"train": 21, "heldout": 22}
    assert datetime.fromisoformat(payload["trained_at"]).utcoffset().total_seconds() == 0
    assert payload["commit"]
    assert GateParams.from_dict(payload)
    assert payload["detector"] == "gate+head" and payload["head"]
    assert payload["protocol"]["head_threshold"] == 0.5
    assert payload["controls"]["EMA+head"]["params"]["w"] == [0] * 5
    assert payload["controls"]["EMA+head"]["params"]["b"] == 2.0
    assert payload["e3_passed"] == all(e3_verdicts(payload["metrics"]).values())
    output = capsys.readouterr().out
    assert output.count("| Method |") == 1
    assert len([line for line in output.splitlines() if line.startswith("|")]) == 7
    with pytest.raises(SystemExit):
        main(["--train-seed", "1", "--heldout-seed", "1"])


def test_head_threshold_fixed() -> None:
    below = np.nextafter(0.5, 0.0)
    p = [[below, 0.5, 0.5, 0.9, 0.9, 0.9, below]]
    n = [[5, 5, 5, 4, 5, 5, 5]]
    expected = [[False, False, True, False, False, True, False]]
    assert_array_equal(head_flags(p, n), expected)
    # Literal-score configuration cannot change the probability threshold.
    assert_array_equal(head_flags(p, n, replace(Settings(), emerging_ratio=0.1)), expected)
    result = detect(n, [100] * 7, GateParams(head=HeadParams()))
    assert_array_equal(result.p, np.full((1, 7), 0.5))
    assert_array_equal(result.emerging, [[False, True, True, False, False, True, True]])
    assert not head_flags([[1]], [[5]]).any()
    with pytest.raises(ValueError):
        head_flags([[1.01]], [[5]])


def test_detectable_subset_definition() -> None:
    rate = np.ones((5, 5))
    rate[:, 1:3] = [[0.05, 0.05], [0.049, 0.05], [0.05, 0.049],
                    [0.02, 0.03], [0.1, 0.1]]
    # Theme 3's later ramp plateau must not rescue early count eligibility.
    events = tuple(Event(i, "ramp" if i == 3 else "step", 1, 5) for i in range(4))
    events += (Event(4, "blip", 1, 2),)
    data = SyntheticSet(np.zeros((5, 5), dtype=int), np.full(5, 100),
                        np.zeros((5, 5), dtype=bool), events, rate / 2, rate, 0)
    assert_array_equal(detectable_events(data), [True, False, False, False, False])
    assert_array_equal(detectable_events(replace(data, n=np.full((5, 5), 1000))),
                       detectable_events(data))
    flags = np.zeros((5, 5), dtype=bool)
    flags[:, 2] = True
    metrics = event_metrics(data, flags)
    assert metrics["detectable_events"] == 1 and metrics["detectable_recall"] == 1
    assert metrics["detectable_mean_delay"] == metrics["detectable_max_delay"] == 1
    assert metrics["blip_events"] == 1 and metrics["blip_fpr"] == 1
    report = diagnosis(data)
    assert report["expected_count_below_min_in_first_two"] == 3
    assert report["observed_count_oracle_recall"] == 0
    assert report["amplitude_lt_3"] == 4 and report["ramps"] == 1


def test_detect_uses_literal_rule_without_head() -> None:
    n, N = np.array([[5, 5, 50, 50, 0, 0]]), np.full(6, 500)
    params = GateParams(w=(0.1, -0.1, 0.2, 0, 0))
    output, series = detect(n, N, params), run_gate(n, N, params)
    for name in ("x", "s", "a", "e"):
        assert_array_equal(getattr(output, name), getattr(series, name))
    assert_array_equal(output.emerging, emerging_flags(series.e, n))
    assert_array_equal(output.fading, fading_flags(series.s))
    assert np.isnan(output.p).all()
    assert output.emerging.any()


def test_gate_params_backward_compatible() -> None:
    old = {"w": [0] * 5, "b": 2, "metrics": {"gate": {}}, "seeds": {"train": 1}}
    assert GateParams.from_dict(old) == GateParams()
    scaled = {**old, "mu": [1, 2, 3, 4, 5], "sigma": [2] * 5}
    assert GateParams.from_dict(scaled).mu == (1, 2, 3, 4, 5)
    learned = GateParams.from_dict(scaled)
    learned = replace(learned, head=HeadParams(v=(1, 2, 3, 4, 5), c=-2))
    assert GateParams.from_dict(json.loads(json.dumps(learned.to_dict()))) == learned
    with pytest.raises(ValueError):
        GateParams.from_dict({**old, "detector": "gate+head"})
    with pytest.raises((KeyError, ValueError)):
        GateParams.from_dict({**old, "head": {"v": [0] * 5, "c": 0}})
    with pytest.raises(ValueError):
        HeadParams(sigma=(0, 1, 1, 1, 1))


def test_head_causal_features_and_round_trip() -> None:
    data = make_series(K=4, T=16, seed=31)
    head = HeadParams(v=(1, -2, 0.7, 0.1, -0.2), c=-1,
                      mu=(0.01, 0.02, 0, 6, 1), sigma=(0.03, 0.04, 1, 0.3, 2))
    params = GateParams(w=(0.1, -0.2, 0.3, 0, 0.1), head=head)
    output = detect(data.n, data.N, params)
    features = head_features(output, data.n, data.N)
    assert_allclose(output.p, expit(np.sum((features - head.mu) / head.sigma * head.v,
                                         axis=-1) + head.c))
    assert_array_equal(features[:, 0, 1], output.x[:, 0])
    assert_array_equal(features[:, 1:, 1], output.s[:, :-1])
    prefix = detect(data.n[:, :10], data.N[:10], GateParams.from_dict(params.to_dict()))
    for name in ("x", "s", "a", "e", "p", "emerging", "fading"):
        assert getattr(output, name).shape == data.n.shape
        assert_array_equal(getattr(output, name)[:, :10], getattr(prefix, name))


def test_joint_training_and_fixed_ema_control() -> None:
    training = make_series(K=8, T=32, seed=17)
    joint = train_detector(training, maxiter=80)
    fixed = train_detector(training, fixed_ema=True, maxiter=80)
    expected_features = head_features(run_gate(training.n, training.N), training.n, training.N)
    for fit in (joint, fixed):
        assert fit.final_loss < fit.initial_loss
        assert fit.diagnostics()["optimizer"] == "L-BFGS-B"
        assert_allclose(fit.params.head.mu, expected_features.mean(axis=(0, 1)))
        expected_std = expected_features.std(axis=(0, 1))
        assert_allclose(fit.params.head.sigma, np.where(expected_std > 1e-12, expected_std, 1))
    assert fixed.params.w == (0,) * 5 and fixed.params.b == 2.0
    assert joint.params.head.mu == fixed.params.head.mu
    heldout = make_series(K=8, T=32, seed=18)
    metrics = evaluate(heldout, GateParams(), head_params=joint.params, ema_head_params=fixed.params)
    assert len({row["detectable_events"] for row in metrics.values()}) == 1
    verdicts = e3_verdicts(metrics)
    assert verdicts["bucket_f1_gt_ema_head"] == (
        metrics["gate+head"]["bucket_f1"] > metrics["EMA+head"]["bucket_f1"])
    if metrics["gate+head"]["missed_events"]:
        assert not verdicts["max_delay_all_le_1_no_misses"]


def test_saved_artifact_reproduces_heldout_metrics() -> None:
    # Pins the committed E3 numbers to the saved detector without retraining.
    target = paths.data_dir() / "cache" / "gate" / "gate_params.json"
    if not target.exists():
        pytest.skip("no trained gate artifact; run scripts/train_gate.py")
    payload = json.loads(target.read_text(encoding="utf-8"))
    generator = payload["generator"]
    heldout = make_series(generator["K"], generator["T"], payload["seeds"]["heldout"])
    output = detect(heldout.n, heldout.N, GateParams.from_dict(payload), Settings())
    metrics = json.loads(json.dumps(event_metrics(heldout, output.emerging, Settings()),
                                    default=io._default))
    assert metrics == payload["metrics"]["gate+head"]


# Real-data temporal stage (PLAN-006 changes 6–9).
def _temporal_record(record_id: str, timestamp: str, near_duplicate_of=None):
    import hashlib

    from unwrapathon.contracts import EvidenceRecord, Provenance

    text = f"Review {record_id}: playback repeatedly stops after the latest update."
    stamp = datetime.fromisoformat(timestamp).timestamp()
    return EvidenceRecord(
        record_id=record_id, source_type="app_store", source_uri=f"https://example.org/{record_id}",
        content=text, content_raw=text, content_hash=hashlib.sha256(text.encode()).hexdigest(),
        timestamp_source=stamp, timestamp_ingested=stamp,
        provenance=Provenance(adapter="fixture", adapter_version="1", fetched_at=stamp,
                              external_id=record_id), near_duplicate_of=near_duplicate_of,
    )


def _temporal_theme(theme_id: str, members: list[str], parent=None):
    from unwrapathon.contracts import Theme

    return Theme(theme_id=theme_id, member_record_ids=members, member_block_ids=[],
                 parent_theme_id=parent)


def _write_temporal_inputs(dataset, records, themes):
    directory = paths.processed_dir(dataset)
    io.write_json_atomic(directory / "dataset.json", {"source_type": "app_store"})
    io.write_jsonl_atomic(directory / "records.jsonl", records)
    io.write_jsonl_atomic(directory / "themes.jsonl", themes)
    return directory


@pytest.fixture
def temporal_inputs(tmp_path, monkeypatch):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    records, members = [], {name: [] for name in ("a", "b", "c", "d")}
    # Stable daily traffic, one persistent surge, one falling theme and two controls.
    for day, counts in enumerate(((1, 8, 3, 2), (1, 8, 3, 2), (8, 1, 3, 2),
                                  (8, 1, 3, 2), (1, 8, 3, 2)), start=12):
        for name, count in zip(members, counts, strict=True):
            for j in range(count):
                record_id = f"{name}-{day}-{j}"
                members[name].append(record_id)
                records.append(_temporal_record(record_id, f"2026-10-{day}T12:00:00+00:00"))
    themes = [_temporal_theme(name, ids) for name, ids in members.items()]
    themes.append(_temporal_theme("child", members["a"], "a"))
    directory = _write_temporal_inputs("fixture", records, themes)
    return records, themes, directory


def test_readout_sums_to_one() -> None:
    from unwrapathon.temporal.readout import emerging_list, rank_scores

    settings = Settings(readout_lambda=0.7)
    scores = rank_scores([0.1, 0.2, 0.3], [-1, 1, 2], settings)
    logits = np.log1p([0.1, 0.2, 0.3]) + 0.7 * np.array([0, 1, 2])
    assert_allclose(scores, np.exp(logits) / np.exp(logits).sum())
    assert scores.sum() == pytest.approx(1)
    assert np.isfinite(rank_scores([0, 1], [100000, 100001], settings)).all()
    assert rank_scores([], [], settings).size == 0
    assert emerging_list(["z", "b", "a", "c"], [True, True, True, False],
                         [3, 4, 4, 100]) == ["a", "b", "z"]


@pytest.mark.parametrize("bucket,origin,seconds", [
    ("day", "2026-10-18T00:00:00+00:00", 86400),
    ("week", "2026-10-12T00:00:00+00:00", 604800),
])
def test_bucket_origin_utc(bucket, origin, seconds) -> None:
    from unwrapathon.temporal.buckets import bucketise

    records = [_temporal_record("sun", "2026-10-18T23:59:00+00:00"),
               _temporal_record("mon", "2026-10-19T00:00:00+00:00")]
    themes = [_temporal_theme("one", ["sun", "mon"])]
    result = bucketise(themes, records, "app_store", Settings(), bucket)
    assert result.origin == datetime.fromisoformat(origin).timestamp()
    assert result.bucket_seconds == seconds and result.latest_bucket == 1
    assert_array_equal(result.n, [[1, 1]])
    assert_array_equal(result.N, [1, 1])
    # An offset representation of Monday 00:00 UTC has the same bucket.
    records[1].timestamp_source = datetime.fromisoformat("2026-10-18T17:00:00-07:00").timestamp()
    assert_array_equal(bucketise(themes, records, "app_store", Settings(), bucket).n, result.n)


def test_near_duplicates_not_counted() -> None:
    from unwrapathon.temporal.buckets import bucketise

    records = [_temporal_record("root", "2026-10-19T00:00:00+00:00"),
               _temporal_record("dupe", "2026-10-01T00:00:00+00:00", "root"),
               _temporal_record("later", "2026-11-01T00:00:00+00:00", "root")]
    result = bucketise([_temporal_theme("one", [r.record_id for r in records])],
                       records, "app_store", Settings(), "day")
    assert_array_equal(result.n, [[1]])
    assert_array_equal(result.N, [1])
    assert result.origin == records[0].timestamp_source


def test_bucket_counts_distinct_records() -> None:
    from unwrapathon.temporal.buckets import bucketise

    records = [_temporal_record("one", "2026-10-12T12:00:00+00:00"),
               _temporal_record("two", "2026-10-14T12:00:00+00:00"),
               _temporal_record("noise", "2026-10-14T12:00:00+00:00")]
    result = bucketise([_temporal_theme("theme", ["one", "one", "two"])],
                       records, "app_store", Settings(), "day")
    assert result.theme_ids == ["theme"]
    assert result.n.dtype == result.N.dtype == np.int64
    assert_array_equal(result.n, [[1, 0, 1]])
    assert_array_equal(result.N, [1, 0, 2])
    assert result.bucket_counts("theme") == {0: 1, 2: 1}
    with pytest.raises(ValueError, match="missing"):
        bucketise([_temporal_theme("bad", ["missing"])], records, "app_store", Settings())
    with pytest.raises(ValueError, match="countable"):
        bucketise([], [], "app_store", Settings())
    with pytest.raises(ValueError, match="countable"):
        bucketise([], [records[0].model_copy(update={"near_duplicate_of": "root"})],
                  "app_store", Settings())


def test_untrained_fallback_logged(temporal_inputs) -> None:
    from unwrapathon.temporal.stage import run_stage

    stats = run_stage("fixture", Settings(gate_bias_init=1.5), bucket="day")
    assert stats["gate_source"] == "untrained_default"
    assert stats["gate_params"]["b"] == 1.5
    assert "FALLBACK: temporal gate: untrained, EMA-equivalent" in stats["fallbacks"]
    assert stats["detector"] == "literal" and stats["feature_range"] is None
    payload = json.loads((temporal_inputs[2] / "temporal.json").read_text(encoding="utf-8"))
    assert all(row["p_latest"] is None for row in payload["themes"].values())


def test_stage_writes_temporal_json(temporal_inputs) -> None:
    from unwrapathon.contracts import TemporalState
    from unwrapathon.temporal.buckets import bucketise
    from unwrapathon.temporal.readout import emerging_list
    from unwrapathon.temporal.stage import run_stage

    records, themes, directory = temporal_inputs
    params = GateParams(w=(0.2, -0.1, 0.3, 0, 0), head=HeadParams(c=1))
    io.write_json_atomic(paths.cache_dir("gate") / "gate_params.json", params.to_dict())
    stats = run_stage("fixture", bucket="day")
    payload = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))
    assert stats == {**payload["meta"], "fallbacks": payload["fallbacks"]}
    assert stats["gate_source"] == "trained" and stats["detector"] == "gate+head"
    assert stats["gate_params"] == params.to_dict()
    assert stats["volume"] == {"median_N": 14, "share_theme_buckets_n_ge_min": 0.25,
                               "n_top_level": 4, "n_children": 1}
    assert stats["n_buckets"] == 5 and stats["latest_bucket"] == 4
    assert stats["origin_iso"] == "2026-10-12T00:00:00+00:00"
    buckets = bucketise(themes, records, "app_store", Settings(), "day")
    out = detect(buckets.n, buckets.N, params)
    assert stats["emerging"] == emerging_list(buckets.theme_ids[:4], out.emerging[:4, -1],
                                               out.e[:4, -1])
    ranks = []
    for i, theme in enumerate(themes):
        row = payload["themes"][theme.theme_id]
        state = TemporalState.model_validate(row["state"])
        for name in ("x", "s", "a", "e"):
            assert_allclose(getattr(state, name), getattr(out, name)[i])
        assert state.n == buckets.n[i].tolist()
        assert state.emerging == bool(out.emerging[i, -1])
        assert state.fading == bool(out.fading[i, -1])
        assert state.emerging_score == out.e[i, -1]
        assert row["p_latest"] == out.p[i, -1]
        assert row["bucket_counts"] == {str(t): n for t, n in buckets.bucket_counts(theme.theme_id).items()}
        assert "p" not in row["state"]
        if theme.parent_theme_id is None:
            ranks.append(state.rank_score)
        else:
            assert state.rank_score is None
    assert sum(ranks) == pytest.approx(1)


def test_feature_range_fallback(temporal_inputs) -> None:
    from unwrapathon.temporal.buckets import bucketise
    from unwrapathon.temporal.stage import run_stage

    records, themes, directory = temporal_inputs
    params = GateParams(b=10, head=HeadParams(mu=(100,) * 5, sigma=(0.01,) * 5, c=1))
    io.write_json_atomic(paths.cache_dir("gate") / "gate_params.json", params.to_dict())
    stats = run_stage("fixture", bucket="day")
    assert any("FALLBACK: temporal gate:" in entry and "synthetic training range" in entry
               for entry in stats["fallbacks"])
    assert any("memory frozen in 100.0%" in entry for entry in stats["fallbacks"])
    assert stats["retention_gt_0.99_fraction"] == 1
    buckets = bucketise(themes, records, "app_store", Settings(), "day")
    expected = detect(buckets.n, buckets.N, params)
    z = np.abs((head_features(run_gate(buckets.n, buckets.N, params), buckets.n, buckets.N)
                - params.head.mu) / params.head.sigma)
    assert stats["feature_range"]["names"] == ["x", "previous_s", "e", "log1p_N", "gap"]
    assert_allclose(stats["feature_range"]["frac_abs_z_gt_4"], (z > 4).mean(axis=(0, 1)))
    assert_allclose(stats["feature_range"]["max_abs_z"], z.max(axis=(0, 1)))
    payload = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))
    for i, theme in enumerate(themes):
        state = payload["themes"][theme.theme_id]["state"]
        assert state["emerging"] == bool(expected.emerging[i, -1])
        assert state["fading"] == bool(expected.fading[i, -1])
        assert_allclose(state["e"], expected.e[i])


def test_at_is_causal(temporal_inputs) -> None:
    from datetime import date

    from unwrapathon.temporal.stage import run_stage

    records, themes, _ = temporal_inputs
    params = GateParams(w=(0.2, -0.1, 0.3, 0, 0), head=HeadParams(c=1))
    io.write_json_atomic(paths.cache_dir("gate") / "gate_params.json", params.to_dict())
    at = date(2026, 10, 15)
    full = run_stage("fixture", bucket="day", at=at)["at"]
    cutoff = datetime.fromisoformat("2026-10-16T00:00:00+00:00").timestamp()
    prefix = [r for r in records if r.timestamp_source < cutoff]
    ids = {r.record_id for r in prefix}
    prefix_themes = [t.model_copy(update={"member_record_ids": [i for i in t.member_record_ids if i in ids]})
                     for t in themes]
    _write_temporal_inputs("prefix", prefix, prefix_themes)
    assert full == run_stage("prefix", bucket="day", at=at)["at"]
    assert full["bucket"] == 3 and len(full["themes"]) == 3
    assert full["themes"][0]["theme_id"] == "a" and full["themes"][0]["flagged"]
    assert any(not row["flagged"] for row in full["themes"])
    for row in full["themes"]:
        assert row["theme_id"] != "child"
        assert row["display_multiple"] == row["e"] + 1
        assert len(row["contents"]) <= 3
        assert all(len(text) <= 160 and "-15-" in text for text in row["contents"])
    for invalid in (date(2026, 10, 11), date(2026, 10, 17)):
        with pytest.raises(ValueError, match="outside"):
            run_stage("fixture", bucket="day", at=invalid)


def test_bucket_arg_validation() -> None:
    from unwrapathon.temporal.buckets import bucketise

    records = [_temporal_record("one", "2026-10-18T12:00:00+00:00")]
    themes = [_temporal_theme("one", ["one"])]
    assert bucketise(themes, records, "app_store", Settings()).bucket_seconds == 604800
    assert bucketise(themes, records, "unknown", Settings(), "day").bucket_seconds == 86400
    for bucket in ("month", "", 1):
        with pytest.raises(ValueError, match="bucket"):
            bucketise(themes, records, "app_store", Settings(), bucket)
    for settings, source in ((Settings(), "unknown"),
                             (Settings(bucket_days={"app_store": 2}), "app_store")):
        with pytest.raises(ValueError):
            bucketise(themes, records, source, settings)


@pytest.mark.parametrize("contents", ["{", "[]", '{"w": [0], "b": 2}',
                                     '{"w": [0,0,0,0,0], "b": 2, "head": {}}'])
def test_unparseable_gate_fallback(temporal_inputs, contents) -> None:
    from unwrapathon.temporal.stage import run_stage

    target = paths.cache_dir("gate") / "gate_params.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(contents, encoding="utf-8")
    stats = run_stage("fixture", bucket="day")
    assert stats["gate_source"] == "untrained_default"
    assert any("FALLBACK: temporal gate:" in entry and "untrained, EMA-equivalent" in entry
               and "gate_params.json" in entry for entry in stats["fallbacks"])


def test_temporal_cli(temporal_inputs) -> None:
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "-m", "unwrapathon.temporal", "--dataset", "fixture", "--bucket", "day",
         "--at", "2026-10-15"], capture_output=True, text=True, check=True,
    )
    assert "n_buckets=5" in result.stdout and "bucket_seconds=86400" in result.stdout
    assert "median_N=14" in result.stdout and "gate_source=untrained_default" in result.stdout
    assert "emerging=" in result.stdout and "fallbacks=" in result.stdout
    assert "2026-10-15" in result.stdout and "flagged" in result.stdout
    assert "FALLBACK: temporal gate:" in result.stdout


def test_temporal_cli_prints_non_ascii(temporal_inputs) -> None:
    import subprocess
    import sys

    records, themes, _ = temporal_inputs
    angry = records[0].model_copy(update={"content": "Ads again 😡 — ¡otra vez!"})
    _write_temporal_inputs("fixture", [angry, *records[1:]], themes)
    # Piped stdout on Windows defaults to cp1252; the CLI must still print emoji.
    env = {key: value for key, value in __import__("os").environ.items() if key != "PYTHONIOENCODING"}
    result = subprocess.run(
        [sys.executable, "-m", "unwrapathon.temporal", "--dataset", "fixture", "--bucket", "day",
         "--at", "2026-10-12"], capture_output=True, check=True, env=env,
    )
    assert "😡".encode() in result.stdout


def test_bucket_origin_sub_microsecond_before_midnight() -> None:
    from unwrapathon.temporal.buckets import bucketise

    midnight = datetime.fromisoformat("2026-07-20T00:00:00+00:00").timestamp()
    early = _temporal_record("early", "2026-07-19T12:00:00+00:00").model_copy(
        update={"timestamp_source": midnight - 4e-7})
    late = _temporal_record("late", "2026-07-20T12:00:00+00:00")
    buckets = bucketise([_temporal_theme("t", ["early", "late"])], [early, late], "app_store",
                        Settings(), "day")
    assert buckets.origin == midnight - 86400
    assert buckets.N.tolist() == [1, 1]


def test_bucketise_rejects_duplicate_record_ids() -> None:
    from unwrapathon.temporal.buckets import bucketise

    record = _temporal_record("same", "2026-10-12T12:00:00+00:00")
    with pytest.raises(ValueError, match="unique"):
        bucketise([_temporal_theme("t", ["same"])], [record, record], "app_store", Settings(), "day")


def test_at_readout_skips_near_duplicate_text(temporal_inputs) -> None:
    from unwrapathon.temporal.stage import run_stage

    records, themes, _ = temporal_inputs
    first = next(r for r in records if r.record_id == "a-12-0")
    copy = _temporal_record("a-12-copy", "2026-10-12T13:00:00+00:00", near_duplicate_of="a-12-0")
    copy = copy.model_copy(update={"content": "DUPLICATE TEXT"})
    themes = [t.model_copy(update={"member_record_ids": [*t.member_record_ids, copy.record_id]})
              if t.theme_id == "a" else t for t in themes]
    _write_temporal_inputs("fixture", [*records, copy], themes)
    stats = run_stage("fixture", bucket="day", at=datetime.fromisoformat("2026-10-12").date())
    contents = [c for row in stats["at"]["themes"] for c in row["contents"]]
    assert "DUPLICATE TEXT" not in contents and first.content[:160] in contents
    assert 0 < stats["latest_bucket_coverage_days"] <= 1
    assert stats["gate_trained_bucket_days"] is None and stats["bucket_matches_training"] is None
