"""Synthetic temporal API, causal recurrences, metrics, training and artifact checks."""

import hashlib
import json
import runpy
from dataclasses import asdict, replace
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
from unwrapathon.temporal.detector import (
    DetectorParams,
    detect,
    features_for_params,
    head_features,
    head_flags,
    load_detector_params,
)
from unwrapathon.temporal.gate import GateParams, HeadParams, gaps, run_gate
from unwrapathon.temporal.profile import GateProfile, fit_profile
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
    artifact_settings,
    detectable_events,
    diagnosis,
    e3_verdicts,
    evaluate,
    event_metrics,
    observed_events,
    panel_summary,
    pool_metrics,
    score_bars,
    select_threshold,
    train_detector,
    train_gate,
    train_panels,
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
    assert report["message"] and report["optimizer"] == "L-BFGS-B"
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
    assert not e3_verdicts({"gate": metrics, "EMA": metrics})["max_delay_guard_eligible_le_1"]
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
    assert output.count("| Method |") == 2
    assert len([line for line in output.splitlines() if line.startswith("|")]) == 14
    with pytest.raises(SystemExit):
        main(["--train-seed", "1", "--heldout-seed", "1"])


def test_head_threshold_fixed() -> None:
    below = np.nextafter(0.5, 0.0)
    p = [[below, 0.5, 0.5, 0.9, 0.9, 0.9, below]]
    n = [[5, 5, 5, 4, 5, 5, 5]]
    expected = [[False, False, True, False, False, True, False]]
    assert_array_equal(head_flags(p, n), expected)
    # Literal-score configuration cannot change the probability threshold.
    assert_array_equal(head_flags(p, n, replace(Settings(), emerging_threshold=0.1)), expected)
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
    expected_features = features_for_params(run_gate(training.n, training.N),
                                            training.n, training.N, DetectorParams())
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
    assert verdicts["bucket_f1_gt_ema"] == (
        metrics["gate+head"]["bucket_f1"] > metrics["EMA"]["bucket_f1"])
    if metrics["gate+head"]["persistent_recall"] < .9:
        assert not e3_verdicts(metrics, original=True)["max_delay_all_le_1"]


def test_saved_artifact_reproduces_heldout_metrics() -> None:
    # Pins the committed E3 numbers to the saved detector without retraining.
    target = paths.data_dir() / "cache" / "gate" / "gate_params.json"
    if not target.exists():
        pytest.skip("no trained gate artifact; run scripts/train_gate.py")
    payload = json.loads(target.read_text(encoding="utf-8"))
    generator = payload["generator"]
    heldout = make_series(generator["K"], generator["T"], payload["seeds"]["heldout"])
    settings = artifact_settings(payload)
    output = detect(heldout.n, heldout.N, GateParams.from_dict(payload), settings)
    metrics = json.loads(json.dumps(event_metrics(heldout, output.emerging, settings),
                                    default=io._default))
    # Old metric fields stay pinned; the added observed denominator is independent.
    assert {k: metrics[k] for k in payload["metrics"]["gate+head"]} == payload["metrics"]["gate+head"]


def test_profile_none_is_unchanged() -> None:
    # Captured before any edit: all arrays AND event identities from seed 11.
    data = make_series(seed=11, profile=None)
    digest = hashlib.sha256()
    for key in ("n", "N", "labels", "base", "rate"):
        digest.update(getattr(data, key).tobytes())
    digest.update(json.dumps([asdict(e) for e in data.events], sort_keys=True).encode())
    assert digest.hexdigest() == "7540734a598e6d804939e82d3fc7f724255941a4928045250d20494e18f240f5"


def test_profile_fit_recovers_generator() -> None:
    known = GateProfile(32, 1400, 20000, 0.2, 0.08, 0.7, 0.3, 0.12, "known", "fixture")
    data = make_series(seed=1, profile=known)
    fitted = fit_profile(n=data.n, N=data.N)
    assert (fitted.K, fitted.T) == (known.K, known.T)
    # Tolerances fixed for robust moments, not maximum-likelihood estimates.
    assert fitted.N_median == pytest.approx(known.N_median, rel=0.02)
    assert fitted.weekly_amplitude == pytest.approx(known.weekly_amplitude, abs=0.02)
    assert fitted.jitter == pytest.approx(known.jitter, abs=0.015)
    assert fitted.zipf_exponent == pytest.approx(known.zipf_exponent, abs=0.12)
    assert fitted.coverage == pytest.approx(known.coverage, rel=0.15)
    assert fitted.dispersion == pytest.approx(known.dispersion, rel=0.35)
    assert_array_equal(data.labels, persistent_labels(data.rate, data.base))
    assert_array_equal(data.n, make_series(seed=1, profile=known).n)


def test_profile_filters_children_partial_days_and_resists_outlier(tmp_path) -> None:
    known = GateProfile(8, 140, 1000, 0.1, 0.05, 0.7, 0.3, 0.1, "fixture", "fixture")
    data = make_series(seed=1, profile=known)
    days = np.ones(known.T)
    days[[0, -1]] = [0.65, 0.34]
    n, N = data.n.copy(), data.N.copy()
    n[:, [0, -1]], N[[0, -1]] = 1000000, 1000000
    expected = fit_profile(n=n, N=N, coverage_days=days)
    trimmed = fit_profile(n=n[:, 1:-1], N=N[1:-1], bucket_indices=np.arange(1, known.T - 1))
    for key in ("K", "T", "N_median", "weekly_amplitude", "jitter", "zipf_exponent",
                "coverage", "dispersion"):
        assert getattr(expected, key) == getattr(trimmed, key)
    meta = {"dataset": "fixture", "N": N.tolist(), "bucket_seconds": 86400,
            "first_bucket_coverage_days": 0.65, "latest_bucket_coverage_days": 0.34}
    rows = {str(i): {"state": {"n": row.tolist()}} for i, row in enumerate(n)}
    rows["child"] = {"state": {"n": [999999] * known.T}}
    io.write_json_atomic(tmp_path / "temporal.json", {"meta": meta, "themes": rows})
    io.write_jsonl_atomic(tmp_path / "themes.jsonl",
                         [{"theme_id": str(i), "parent_theme_id": None} for i in range(known.K)]
                         + [{"theme_id": "child", "parent_theme_id": "0"}])
    actual = fit_profile(tmp_path)
    assert actual.K == known.K and actual.T == known.T - 2
    assert actual.N_median == expected.N_median and actual.dispersion == expected.dispersion
    N[20] *= 10
    n[:, 20] *= 10
    outlier = fit_profile(n=n, N=N, coverage_days=days)
    assert outlier.N_median == pytest.approx(expected.N_median, rel=0.02)
    assert outlier.weekly_amplitude == pytest.approx(expected.weekly_amplitude, abs=0.02)
    assert outlier.jitter == pytest.approx(expected.jitter, abs=0.02)
    # Traffic shape remains robust, but count-tail dispersion deliberately is not MAD.
    assert outlier.dispersion > expected.dispersion
    assert GateProfile.from_dict(actual.to_dict()) == actual
    with pytest.raises(ValueError, match="hash"):
        GateProfile.from_dict({**actual.to_dict(), "N_median": 2})


def test_sparse_profile_records_poisson_instead_of_failing() -> None:
    # PLAN-016: Hades-like traffic, where no theme reaches the estimator's mean of 5 a day.
    known = GateProfile(20, 120, 14, 0.1, 0.05, 0.9, 0.5, 0.12, "sparse", "fixture")
    data = make_series(seed=1, profile=known)
    fitted = fit_profile(n=data.n, N=data.N)
    assert not fitted.dispersion_estimated
    assert (fitted.dispersion, fitted.poisson_floor, fitted.poisson_floor_p95) == (0.0, 0.0, 0.0)
    assert fitted.N_median == pytest.approx(known.N_median, rel=0.1)
    assert fitted.to_dict()["dispersion_estimated"] is False
    assert GateProfile.from_dict(fitted.to_dict()) == fitted
    with pytest.raises(ValueError, match="must be Poisson"):
        replace(fitted, dispersion=0.1)
    # Daily medians would leave most ranks at zero; pooled shares keep every theme live.
    assert fitted.rank_statistic == "pooled" and min(fitted.rank_shares) > 0
    resampled = make_series(seed=2, profile=fitted)
    assert resampled.base.min() > 0
    assert resampled.labels[[e.theme for e in resampled.events if e.kind != "blip"]].any(axis=1).all()
    dense = make_series(seed=1, profile=GateProfile(8, 140, 1000, 0.1, 0.05, 0.7, 0.3, 0.1, "dense", "fixture"))
    assert fit_profile(n=dense.n, N=dense.N).rank_statistic == "median"


def test_zero_rate_is_never_a_spike() -> None:
    zero = np.zeros((1, 6))
    assert not persistent_labels(zero, zero).any()
    assert_array_equal(persistent_labels(np.array([[0, 2, 2, 0]]), np.zeros((1, 4))),
                       [[False, True, True, False]])


def test_estimated_dispersion_keeps_pre_field_hashes() -> None:
    known = GateProfile(8, 140, 1000, 0.1, 0.05, 0.7, 0.3, 0.1, "fixture", "fixture")
    fields = known.to_dict()
    assert "dispersion_estimated" not in fields
    fields.pop("content_hash")
    assert known.content_hash == hashlib.sha256(json.dumps(
        fields, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def test_threshold_setting_drives_flags() -> None:
    scores, counts = [[0, 1, 1, 2, 2]], [[5] * 5]
    assert Settings().emerging_threshold == 1
    assert_array_equal(emerging_flags(scores, counts), [[False, False, True, True, True]])
    assert_array_equal(emerging_flags(scores, counts, Settings(emerging_threshold=2)),
                       [[False, False, False, False, True]])
    n, N = [[10, 10, 25, 25]], [100] * 4
    assert detect(n, N).emerging[0, -1]
    assert not detect(n, N, settings=Settings(emerging_threshold=2)).emerging.any()
    assert artifact_settings({"settings": {"emerging_ratio": 2}}).emerging_threshold == 2
    with pytest.raises(ValueError, match="conflicting"):
        artifact_settings({"settings": {"emerging_ratio": 2, "emerging_threshold": 1}})


def test_e3_amendment_uses_eligible_scope_without_hidden_stricter_bar() -> None:
    row = {"persistent_recall": 0.45, "detectable_recall": 0.6, "blip_fpr": 0.1,
           "observed_recall": .9, "observed_max_delay": 1,
           "max_delay": 1, "detectable_max_delay": 1, "missed_events": 11, "bucket_f1": 0.6}
    metrics = {"gate": row, "gate+head": row, "EMA": {"bucket_f1": 0.5},
               "EMA+head": {"bucket_f1": 0.7}}
    assert all(e3_verdicts(metrics).values())
    assert not all(e3_verdicts(metrics, original=True).values())
    for recall in (None, 0.89):
        row["observed_recall"] = recall
        assert not e3_verdicts(metrics)["max_delay_guard_eligible_le_1"]


def test_saved_profiled_artifact_reproduces_heldout_metrics() -> None:
    target = paths.data_dir() / "cache" / "gate" / "gate_params_profiled.json"
    if not target.exists():
        pytest.skip("no profiled artifact; run scripts/train_gate.py --profile")
    payload = json.loads(target.read_text(encoding="utf-8"))
    profile = GateProfile.from_dict(payload["profile"])
    assert profile.content_hash == payload["profile_hash"]
    data = make_series(seed=payload["seeds"]["heldout"], profile=profile)
    actual = json.loads(json.dumps(score_bars(data, payload), default=io._default))
    for bar, result in payload["bars"].items():
        for method, old_row in result["metrics"].items():
            assert {k: actual[bar]["metrics"][method][k] for k in old_row} == old_row
        assert actual[bar]["passed"] == result["passed"]


def test_profile_cli_and_rescore_preserve_unprofiled(tmp_path, monkeypatch, capsys) -> None:
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    profile = GateProfile(4, 16, 500, 0.1, 0.05, 0.8, 0.3, 0.1, "fixture", "fixture")
    profile_path = tmp_path / "profile.json"
    io.write_json_atomic(profile_path, profile.to_dict())
    unprofiled = paths.cache_dir("gate") / "gate_params.json"
    io.write_json_atomic(unprofiled, {"preserve": True})
    original_bytes = unprofiled.read_bytes()
    main = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/train_gate.py"))["main"]
    assert main(["--profile", str(profile_path), "--train-seed", "21", "--heldout-seed", "22",
                 "--maxiter", "2"]) == 0
    target = unprofiled.with_name("gate_params_profiled.json")
    saved_bytes = target.read_bytes()
    payload = json.loads(saved_bytes)
    assert payload["profile_hash"] == profile.content_hash
    assert payload["generator"] == {"version": 2, "K": 4, "T": 16, "bucket_days": 1}
    assert main(["--rescore", str(target)]) == 0
    assert target.read_bytes() == saved_bytes and unprofiled.read_bytes() == original_bytes
    assert json.loads(target.with_name("gate_params_profiled_rescore.json").read_bytes()) == payload["bars"]
    assert "source artifact unchanged" in capsys.readouterr().out


# Real-data temporal stage (PLAN-006 changes 6–9).
def _real_profile_v2():
    # Frozen spotify_90d values printed by --experiment ceiling; no cache needed.
    curve = (.10338924908236424, .09150635520439712, .07946748591909883,
             .07142857142857142, .06597436793035816, .060067668328977114,
             .054918828188517926, .050626837950781614, .044452368217745286,
             .039726884590465326, .035362738267502726, .026378896882494004,
             .01884593613691606, .014588442750876625, .012224938875305624,
             .010551306458256794, .00834493964716806, .006369685167153522,
             .0048543689320388345, .0025774736772179226)
    return GateProfile(20, 88, 409, .021896809908650984, .14049008325632384,
                       1.535649866687323, .8070300344521004, .04394340033555699,
                       "spotify_90d", "frozen-test-values", version=2, rank_shares=curve)


def test_real_profile_round_trip_and_cap_pressure(caplog):
    profile = _real_profile_v2()
    data = make_series(seed=700, profile=profile, inject_events=False)
    fitted = fit_profile(n=data.n, N=data.N)
    assert fitted.coverage == pytest.approx(profile.coverage, rel=.10)
    assert fitted.rank_shares[0] == pytest.approx(profile.rank_shares[0], rel=.20)
    assert data.base[:, 0].sum() == pytest.approx(profile.coverage)
    assert not data.cap_themes
    # The separate stress fixture MUST exercise the safety cap, unlike attempt 1.
    pressure = replace(profile, rank_shares=(.9,) + (.1 / 19,) * 19, coverage=2.)
    capped = make_series(seed=700, profile=pressure, inject_events=False)
    assert capped.cap_themes == 1 and capped.cap_max_scale > 1
    assert capped.rate.max() <= .95 + 1e-12
    assert "peak-share cap seed=700 profile_version=2" in caplog.text
    assert_array_equal(capped.labels, persistent_labels(capped.rate, capped.base))
    assert fitted.dispersion > fitted.poisson_floor_p95


def test_observed_expected_eligibility_are_distinct():
    labels = np.zeros((3, 6), dtype=bool)
    labels[:, 2:5] = True
    n = np.full((3, 6), 5)
    n[0, 2] = 4  # expected eligible, observed ineligible
    rate = np.full((3, 6), .06)
    rate[1, 2:4] = .04  # observed eligible, expected ineligible
    events = tuple(Event(i, "step", 2, 5) for i in range(3))
    data = SyntheticSet(n, np.full(6, 100), labels, events, rate / 2, rate, 0)
    assert_array_equal(detectable_events(data), [True, False, True])
    assert_array_equal(observed_events(data), [False, True, True])
    flags = head_flags(labels.astype(float), n)
    row = event_metrics(data, flags)
    assert row["observed_recall"] == 1 and row["detectable_recall"] == .5
    assert row["persistent_recall"] == 2 / 3
    checks = e3_verdicts({"gate": row, "EMA": {"bucket_f1": 0}})
    assert checks["recall_guard_eligible_ge_0.9"]
    assert not checks["blip_fpr_le_0.1"]  # no blips => undefined, not a vacuous pass
    summary = panel_summary([row, row])
    assert summary["pooled"]["observed_events"] == 4
    assert summary["pooled"]["observed_recall"] == 1
    assert summary["wilson95"]["observed_recall"][0] < 1
    assert pool_metrics([row])["bucket_f1"] == row["bucket_f1"]


def test_bounded_l2_fit_cannot_freeze():
    panels = [make_series(K=8, T=32, seed=s) for s in (17, 18)]
    for method in ("gate", "gate+head"):
        fit = train_panels(panels, method=method, maxiter=80)
        assert fit.final_loss <= fit.initial_loss
        assert max(fit.params.w) <= 0 and fit.params.w[2] == 0
        assert 0 <= fit.params.b <= np.log(.98 / .02)
        extreme = run_gate([[0] * 200 + [1000000] * 5], [1] * 205, fit.params)
        assert extreme.a.max() <= .98 + 1e-12
        # Explicitly reconstruct the literal BCE+L2 objective through run_gate.
        if method == "gate":
            logits = np.concatenate([run_gate(p.n, p.N, fit.params).e - 1 for p in panels])
            labels = np.concatenate([p.labels for p in panels])
            objective = np.mean(np.logaddexp(0, logits) - labels * logits) + .001 * (
                np.sum(np.square(fit.params.w)) + (fit.params.b - 2) ** 2)
            assert fit.final_loss == pytest.approx(objective, abs=1e-12)


@pytest.mark.parametrize("version", [1, 2, 3])
def test_stage_loads_both_feature_versions(temporal_inputs, version):
    from unwrapathon.temporal.buckets import bucketise
    from unwrapathon.temporal.stage import _load_params, run_stage

    params = GateParams(head=HeadParams(v=(1, -.2, .1, 0, .2)))
    if version in (2, 3):
        params = DetectorParams(head=params.head, probability_threshold=.23, feature_version=version)
    target = paths.cache_dir("gate") / "gate_params.json"
    io.write_json_atomic(target, params.to_dict())
    loaded, source, _ = _load_params(Settings(), target)
    assert loaded == params and source == "trained"
    records, themes, _ = temporal_inputs
    buckets = bucketise(themes, records, "app_store", Settings(), "day")
    expected = detect(buckets.n, buckets.N, params)
    actual = detect(buckets.n, buckets.N, loaded)
    assert_array_equal(actual.p, expected.p)
    assert_array_equal(actual.emerging, expected.emerging)
    stats = run_stage("fixture", bucket="day", artifact=target, write=False)
    assert stats["feature_range"]["names"][0] == ("x" if version == 1 else "log_ratio")
    prefix = detect(buckets.n[:, :3], buckets.N[:3], loaded)
    assert_array_equal(actual.p[:, :3], prefix.p)
    assert load_detector_params(params.to_dict()) == params
    with pytest.raises(ValueError, match="feature_version"):
        load_detector_params({**params.to_dict(), "feature_version": 999})


def test_scale_free_feature_values_and_validation_threshold():
    data = make_series(K=8, T=32, seed=17)
    fit = train_detector(data, maxiter=40)
    out = detect(data.n, data.N, fit.params)
    f = features_for_params(out, data.n, data.N, fit.params)
    previous = np.concatenate((out.x[:, :1], out.s[:, :-1]), axis=1)
    assert_allclose(f[..., 0], np.log(out.x + .001) - np.log(previous + .001))
    assert_allclose(f[..., 1], np.log(out.x + .001))
    assert_allclose(f[..., 2], np.log1p(data.n))
    assert_array_equal(f[..., 4], 0)
    calibrated, report = select_threshold([make_series(K=8, T=32, seed=18)], fit.params)
    assert len(report["candidates"]) == 99
    assert calibrated.probability_threshold == report["selected"]["threshold"]
    assert report["selected"]["blip_fpr"] <= .08


def test_event_window_training_objective_and_guards():
    panels = [make_series(K=8, T=32, seed=s) for s in (17, 18)]
    fitted = train_panels(panels, maxiter=40, event_loss_weight=.5)
    assert fitted.final_loss < fitted.initial_loss
    with pytest.raises(ValueError, match="two-bucket"):
        train_panels(panels, Settings(emerging_persist=3), event_loss_weight=.5)
    for panel in panels:
        out = detect(panel.n, panel.N, fitted.params)
        assert np.all(panel.n[out.emerging] >= 5)
        prefix = detect(panel.n[:, :20], panel.N[:20], fitted.params)
        assert_array_equal(prefix.p, out.p[:, :20])


def test_v2_evaluation_stop_and_single_score_receipt(tmp_path, monkeypatch):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    module = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/train_gate.py"))
    experiment = module["experiment"]
    directory = paths.cache_dir("gate")
    profile = _real_profile_v2()
    io.write_json_atomic(directory / "profile_v2.json", profile.to_dict())
    io.write_json_atomic(directory / "ceiling_v2.json", {
        "passed": False, "profile_hash": profile.content_hash})
    monkeypatch.setitem(experiment.__globals__, "make_series",
                        lambda **kwargs: pytest.fail("must not generate panels after STOP"))
    for action in ("train", "score"):
        with pytest.raises(RuntimeError, match="ceiling"):
            experiment(action, 1)
    io.write_json_atomic(directory / "heldout_v2.started.json", {"preserve": True})
    with pytest.raises(RuntimeError, match="frozen"):
        experiment("train", 1)
    io.write_json_atomic(directory / "ceiling_v2.json", {
        "passed": True, "profile_hash": profile.content_hash})
    io.write_json_atomic(directory / "gate_params_profiled_v2.json", {
        "profile_hash": profile.content_hash, "seeds": {"heldout": module["HELDOUT_SEEDS"]}})
    with pytest.raises(FileExistsError):
        experiment("score", 1)
    assert json.loads((directory / "heldout_v2.started.json").read_text()) == {"preserve": True}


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

    stats = run_stage("fixture", Settings(gate_bias_init=1.5), bucket="day",
                      artifact=paths.cache_dir("gate") / "missing.json", write=False)
    assert stats["gate_source"] == "untrained_default"
    assert stats["gate_params"]["b"] == 1.5
    assert "FALLBACK: temporal gate: untrained, EMA-equivalent" in stats["fallbacks"]
    assert stats["detector"] == "literal" and stats["feature_range"] is None
    assert not (temporal_inputs[2] / "temporal.json").exists()


def test_stage_writes_temporal_json(temporal_inputs) -> None:
    from unwrapathon.contracts import TemporalState
    from unwrapathon.temporal.buckets import bucketise
    from unwrapathon.temporal.readout import emerging_list
    from unwrapathon.temporal.stage import (
        _load_params,
        detect_default,
        run_stage,
        settings_sha256,
    )

    records, themes, directory = temporal_inputs
    params = GateParams(w=(0.2, -0.1, 0.3, 0, 0), head=HeadParams(c=1))
    io.write_json_atomic(paths.cache_dir("gate") / "gate_params.json", params.to_dict())
    stats = run_stage("fixture", bucket="day")
    payload = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))
    assert stats == {**payload["meta"], "fallbacks": payload["fallbacks"]}
    assert stats["gate_source"] == "ema_baseline" and stats["detector"] == "literal"
    assert stats["gate_params"] == _load_params(Settings())[0].to_dict()
    assert stats["policy"]["selection_rule"] == "PLAN-016 rule 5"
    assert stats["policy"]["alpha"] == .12
    assert stats["settings_sha256"] == settings_sha256(Settings(), stats["policy"])
    assert stats["out_of_range_fraction"] is None and "not applicable" in stats["out_of_range_note"]
    assert not any("FALLBACK: temporal gate:" in entry for entry in stats["fallbacks"])
    assert stats["volume"] == {"median_N": 14, "share_theme_buckets_n_ge_min": 0.25,
                               "n_top_level": 4, "n_children": 1}
    assert stats["n_buckets"] == 5 and stats["latest_bucket"] == 4
    assert stats["origin_iso"] == "2026-10-12T00:00:00+00:00"
    buckets = bucketise(themes, records, "app_store", Settings(), "day")
    out = detect_default(buckets.n, buckets.N)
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
        assert row["p_latest"] is None
        assert_array_equal(state.a, .88)
        assert row["bucket_counts"] == {str(t): n for t, n in buckets.bucket_counts(theme.theme_id).items()}
        assert "p" not in row["state"]
        if theme.parent_theme_id is None:
            ranks.append(state.rank_score)
        else:
            assert state.rank_score is None
    assert sum(ranks) == pytest.approx(1)


@pytest.mark.parametrize("version", [None, 1, 2, 3])
@pytest.mark.parametrize("bucket", ["day", "week"])
def test_group_states_equal_singleton_theme_states(temporal_inputs, version, bucket):
    from unwrapathon.temporal.stage import group_states, run_stage

    _, themes, directory = temporal_inputs
    settings = Settings(gate_bias_init=1.5, readout_lambda=.7)
    if version is not None:
        params = GateParams(w=(.2, -.1, .3, 0, 0), head=HeadParams(c=1))
        if version != 1:
            params = DetectorParams(w=params.w, head=params.head, feature_version=version,
                                    probability_threshold=.23)
        io.write_json_atomic(paths.cache_dir("gate") / "gate_params.json", params.to_dict())
    run_stage("fixture", settings, bucket=bucket)
    payload = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))
    meta = payload["meta"]
    roots = [payload["themes"][theme.theme_id]["state"]
             for theme in themes if theme.parent_theme_id is None]
    states = group_states([state["n"] for state in roots], meta["N"],
                          meta["bucket_seconds"], meta["origin"], settings)
    assert [state.model_dump(mode="json") for state in states] == roots
    pinned = group_states([state["n"] for state in roots], meta["N"], meta["bucket_seconds"],
                          meta["origin"], replace(settings, ema_alpha=.5), deployment=meta)
    assert pinned == states
    assert all(a == .88 for state in states for a in state.a)
    assert group_states(np.empty((0, len(meta["N"])), dtype=int), meta["N"],
                        meta["bucket_seconds"], meta["origin"], settings) == []


@pytest.mark.parametrize("bucket,rule", [("day", "daily"), ("week", "604800s")])
def test_policy_records_the_bucket_actually_run(temporal_inputs, bucket, rule):
    from unwrapathon.temporal.stage import group_states, run_stage

    _, themes, directory = temporal_inputs
    stats = run_stage("fixture", bucket=bucket)
    assert (stats["policy"]["bucket_rule"], stats["policy"]["bucket_seconds"]) == (rule, stats["bucket_seconds"])
    assert any(f.startswith("FALLBACK: temporal policy:") for f in stats["fallbacks"]) is (bucket == "week")
    # A snapshot with no policy uses the settings' alpha instead of failing.
    payload = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))
    n = [payload["themes"][theme.theme_id]["state"]["n"] for theme in themes if theme.parent_theme_id is None]
    unpinned = group_states(n, stats["N"], stats["bucket_seconds"], stats["origin"])
    assert group_states(n, stats["N"], stats["bucket_seconds"], stats["origin"],
                        deployment={**stats, "policy": None}) == unpinned


def test_group_states_latest_emerging_fading_and_peer_rank(tmp_path, monkeypatch):
    from unwrapathon.temporal.readout import rank_scores
    from unwrapathon.temporal.stage import detect_default, group_states

    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    n = np.array([[5] * 22 + [50, 50], [40] + [0] * 23])
    N = np.full(24, 100)
    states = group_states(n, N, 86400, 0)
    assert states[0].emerging and not states[0].fading
    assert states[1].fading and not states[1].emerging
    out = detect_default(n, N)
    assert [state.emerging_score for state in states] == out.e[:, -1].tolist()
    assert [state.rank_score for state in states] == rank_scores(out.s[:, -1], out.e[:, -1], Settings()).tolist()
    assert sum(state.rank_score for state in states) == pytest.approx(1)


def test_feature_range_fallback(temporal_inputs) -> None:
    from unwrapathon.temporal.buckets import bucketise
    from unwrapathon.temporal.stage import run_stage

    records, themes, directory = temporal_inputs
    params = GateParams(b=10, head=HeadParams(mu=(100,) * 5, sigma=(0.01,) * 5, c=1))
    target = paths.cache_dir("gate") / "gate_params.json"
    io.write_json_atomic(target, params.to_dict())
    stats = run_stage("fixture", bucket="day", artifact=target, write=False)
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
    assert not (directory / "temporal.json").exists()
    for i, theme in enumerate(themes[:4]):
        assert stats["top_level_flag_days"][theme.theme_id]["count"] == int(expected.emerging[i].sum())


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
    assert bucketise(themes, records, "app_store", Settings()).bucket_seconds == 86400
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
    stats = run_stage("fixture", bucket="day", artifact=target, write=False)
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
    assert "median_N=14" in result.stdout and "gate_source=ema_baseline" in result.stdout
    assert "emerging=" in result.stdout and "fallbacks=" in result.stdout
    assert "2026-10-15" in result.stdout and "flagged" in result.stdout
    assert "FALLBACK: temporal gate:" not in result.stdout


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


def test_stage_diagnostics_and_nonwriting_artifact(temporal_inputs):
    from unwrapathon.temporal.buckets import bucketise
    from unwrapathon.temporal.stage import run_stage

    records, themes, directory = temporal_inputs
    legacy = GateParams(b=10, head=HeadParams(c=1))
    target = paths.cache_dir("gate") / "gate_params.json"
    io.write_json_atomic(target, legacy.to_dict())
    run_stage("fixture", bucket="day")
    original = (directory / "temporal.json").read_bytes()
    stats = run_stage("fixture", bucket="day", artifact=target, write=False)
    assert stats["gate_source"] == "trained" and stats["gate_params"] == legacy.to_dict()
    buckets = bucketise(themes, records, "app_store", Settings(), "day")
    output = detect(buckets.n, buckets.N, legacy)
    z = np.abs((head_features(output, buckets.n, buckets.N) - legacy.head.mu) / legacy.head.sigma)
    assert stats["retention_gt_0.99_fraction"] == 1
    assert stats["out_of_range_fraction"] == np.any(z > 4, axis=-1).mean()
    assert set(stats["top_level_flag_days"]) == {"a", "b", "c", "d"}
    for i, theme in enumerate(themes[:4]):
        row = stats["top_level_flag_days"][theme.theme_id]
        assert row["count"] == int(output.emerging[i].sum()) == len(row["dates"])
    alternative = directory / "alternative.json"
    candidate = DetectorParams(head=HeadParams(c=-10))
    io.write_json_atomic(alternative, candidate.to_dict())
    memory = run_stage("fixture", bucket="day", artifact=alternative, write=False)
    assert memory["gate_params"] == candidate.to_dict()
    assert all(row["count"] == 0 for row in memory["top_level_flag_days"].values())
    assert (directory / "temporal.json").read_bytes() == original
    with pytest.raises(ValueError, match="diagnostic only"):
        run_stage("fixture", artifact=alternative)


def test_default_ema_is_exact_and_never_loads_or_checks_a_gate(temporal_inputs, monkeypatch):
    from unwrapathon.temporal import stage

    monkeypatch.setattr(paths, "cache_dir", lambda *_: pytest.fail("default must not read a gate"))
    monkeypatch.setattr(stage, "_range_check", lambda *_: pytest.fail("diagnostic only"))
    monkeypatch.setattr(stage, "detect", lambda *_: pytest.fail("default must use exact EMA"))
    monkeypatch.setattr(stage, "load_readout", lambda _, themes, *_args:
                        ({theme.theme_id: None for theme in themes}, {}))
    stats = stage.run_stage("fixture")
    assert stats["fallbacks"] == []
    params, source, trained = stage._load_params(Settings())
    assert params.w == (0,) * 5 and params.head is None
    assert params.b == np.log(.88 / .12) and source == "ema_baseline" and trained is None
    n = np.array([[0, 5, 20, 20, 0, 0], [10, 0, 0, 0, 0, 0]])
    N = np.array([100, 100, 100, 100, 0, 100])
    expected, out = run_ema(n, N), stage.detect_default(n, N)
    for name in ("x", "a", "s", "e"):
        assert_array_equal(getattr(out, name), getattr(expected, name))
    assert_array_equal(out.a, .88)
    assert_array_equal(out.emerging, emerging_flags(expected.e, n))
    assert_array_equal(out.fading, fading_flags(expected.s))
    assert np.isnan(out.p).all()
