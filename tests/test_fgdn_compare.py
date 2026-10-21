"""Toy score contracts only; no real benchmark panels or evaluation seeds."""

import json
from dataclasses import replace

import numpy as np
import pytest
from numpy.testing import assert_array_equal
from scipy.special import expit

import unwrapathon.temporal.fgdn_compare as comparison
from unwrapathon.temporal.drift_synthetic import calibrate, metric_counts, pooled
from unwrapathon.temporal.fgdn_compare import (
    Readout,
    calibrate_novelty,
    claim_score,
    score_flags,
    verify_score_split,
)
from unwrapathon.temporal.vector_gate import shifting_flags


def toy_panel(repeats=1):
    kinds = np.tile(["full", "partial", "within", "blip", "control"], repeats)
    labels = np.zeros((len(kinds), 32), bool)
    labels[np.isin(kinds, ["full", "partial", "within"]), 24:29] = True
    return {"labels": labels, "kinds": kinds, "starts": np.full(len(kinds), 24),
            "lengths": np.full(len(kinds), 4), "midpoints": np.full(len(kinds), 25),
            "ends": np.full(len(kinds), 27)}


def test_calibration_matches_existing_calibrate():
    panel = toy_panel(100)  # enough toy blips for the fixed Wilson margin
    rng = np.random.default_rng(42)
    novelty = rng.uniform(.05, .1, panel["labels"].shape)
    novelty[panel["labels"]] = .873
    novelty[panel["kinds"] == "blip", 24] = 1.3
    novelty[:, :14] = np.nan
    readout = Readout(theta=.723, log_k=1.)
    expected, reference = calibrate(panel, novelty, readout)
    actual, report = calibrate_novelty(panel, novelty, readout)
    assert actual.theta == expected.theta
    assert report == reference
    assert report["feasible"]
    assert any(row["theta"] == readout.theta for row in report["candidates"])
    assert_array_equal(score_flags(novelty, actual.theta), shifting_flags(
        expit(np.exp(actual.log_k) * (novelty - actual.theta)), np.isfinite(novelty)))


def test_receipt_refuses_second_claim(tmp_path):
    claim_score(tmp_path, {"test": 1})
    original = (tmp_path / "heldout.started.json").read_bytes()
    with pytest.raises(FileExistsError):
        claim_score(tmp_path, {"test": 2})
    assert (tmp_path / "heldout.started.json").read_bytes() == original


def test_undefined_never_flags_and_gap_carries_qualification():
    values = np.full((1, 24), np.nan)
    values[0, [3, 14, 17, 18, 20, 21, 23]] = [1., 1., 1., .4, 1., 1., 1.]
    expected = np.zeros((1, 24), bool)
    expected[0, [17, 21, 23]] = True
    for threshold in (.5, 1.):
        flags = score_flags(values, threshold)
        assert_array_equal(flags, expected)
        assert not flags[~np.isfinite(values)].any()
    assert not score_flags(np.full((2, 20), np.nan), .5).any()
    with pytest.raises(ValueError, match="shape"):
        score_flags(np.zeros((2, 3, 4)), .5)


@pytest.fixture
def toy_export():
    shape = (2, 5, 32)
    defined = np.ones(shape, bool)
    values = np.full(shape, .1)
    values[..., :14] = np.nan
    benchmark = {"heldout_defined": defined, "heldout_n": np.full(shape, 8),
                 "heldout_seed": np.array([17, 18]),
                 "heldout_timestamps": np.tile(np.arange(32), (2, 1))}
    scores = {"heldout_nu": values, "heldout_p": values.copy(),
              "heldout_seed": benchmark["heldout_seed"].copy(),
              "heldout_timestamps": benchmark["heldout_timestamps"].copy()}
    exports = {"schema": {key: list(value.shape) for key, value in benchmark.items()}}
    return scores, exports, benchmark


def test_valid_shapes_and_seeds(toy_export):
    verify_score_split(*toy_export, "heldout", [17, 18])


@pytest.mark.parametrize("mismatch", ["nu_shape", "p_shape", "seed_order", "seed_values",
                                     "seed_shape", "timestamps", "manifest", "mask", "range"])
def test_score_shape_seed_and_identity_mismatches_raise(toy_export, mismatch):
    scores, exports, benchmark = toy_export
    if mismatch.endswith("shape") and mismatch != "seed_shape":
        key = "heldout_" + mismatch.removesuffix("_shape")
        scores[key] = scores[key][:, :, :-1]
    elif mismatch == "seed_order":
        scores["heldout_seed"] = scores["heldout_seed"][::-1]
    elif mismatch == "seed_values":
        # Even matching archive identities must match the registered seeds.
        scores["heldout_seed"] = benchmark["heldout_seed"] = np.array([19, 20])
    elif mismatch == "seed_shape":
        scores["heldout_seed"] = scores["heldout_seed"][:, None]
    elif mismatch == "timestamps":
        scores["heldout_timestamps"][0, 0] += 1
    elif mismatch == "manifest":
        exports["schema"]["heldout_defined"] = [2, 5, 31]
    elif mismatch == "mask":
        scores["heldout_nu"][0, 0, 15] = np.nan
    else:
        scores["heldout_p"][0, 0, 15] = 2.
    with pytest.raises(ValueError):
        verify_score_split(scores, exports, benchmark, "heldout", [17, 18])


def test_score_entry_point_is_one_shot_before_generation(tmp_path, toy_export, monkeypatch):
    scores, exports, benchmark = toy_export
    directory = tmp_path / "fgdn"
    directory.mkdir()
    (directory / "calibration.json").write_text("{}", encoding="utf-8")
    panels = []
    for i in range(2):
        panel = toy_panel()
        panel.update({"c": np.zeros((5, 32, 2)), "n": benchmark["heldout_n"][i],
                      "N": np.full(32, 100), "defined": benchmark["heldout_defined"][i],
                      "seed": benchmark["heldout_seed"][i],
                      "timestamps": benchmark["heldout_timestamps"][i]})
        panels.append(panel)
    benchmark.update({"schema_version": np.asarray(2), "burn_in": np.asarray(14),
                      "heldout_c": np.stack([p["c"] for p in panels]),
                      "heldout_N": np.stack([p["N"] for p in panels])})
    np.savez(tmp_path / "drift_benchmark.npz", **benchmark)
    np.savez(tmp_path / "template_encodings.npz", vectors=np.zeros((8, 5, 2, 2)))
    counts = [metric_counts(panel, np.zeros((5, 32), bool)) for panel in panels]
    baselines = {name: {"pooled": pooled(counts)} for name in ("vector", "ema", "no_memory")}
    (tmp_path / "heldout.json").write_text(json.dumps({"results": baselines}), encoding="utf-8")
    monkeypatch.setattr(comparison, "HELDOUT_SEEDS", [17, 18])
    calls = []

    def generate(bank, seed):
        calls.append(seed)
        return panels[seed - 17]

    monkeypatch.setattr(comparison, "make_panel", generate)
    frozen = {"theta": .5, "provenance": {"toy": True}}
    result = comparison.score_heldout(tmp_path, scores, exports, frozen)
    assert calls == [17, 18]
    assert result["results"]["fgdn_nu"]["pooled"]["full_recall"]["total"] == 2
    original = (directory / "heldout.json").read_bytes()
    with pytest.raises(FileExistsError):
        comparison.score_heldout(tmp_path, scores, exports, frozen)
    assert calls == [17, 18]
    assert (directory / "heldout.json").read_bytes() == original


def test_e10_delay_cannot_pass_with_low_recall():
    panel = toy_panel()
    row = pooled([metric_counts(panel, np.zeros((5, 32), bool))])
    baselines = {name: {"pooled": row} for name in ("ema", "no_memory")}
    assert not comparison.e10_checks(row, baselines)["hits_in_window"]
    assert comparison.Readout() == replace(Readout())
