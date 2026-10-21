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
