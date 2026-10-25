"""Drift contracts, analytic gradients, leakage guards and benchmark labels."""

import json
import runpy
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from scipy.optimize import approx_fprime
from scipy.special import expit

from unwrapathon.config import Settings
from unwrapathon.contracts import Block, EvidenceRecord, Provenance, Theme
from unwrapathon.temporal.buckets import bucketise
from unwrapathon.temporal.centroids import build_centroid_series, centre_series
from unwrapathon.temporal.drift_synthetic import (
    HELDOUT_SEEDS,
    TRAIN_SEEDS,
    VALIDATION_SEEDS,
    calibrate,
    export_benchmark,
    label_rule,
    make_panel,
    metric_counts,
    pooled,
)
from unwrapathon.temporal.vector_gate import (
    VectorParams,
    fit_vector_gate,
    initial_params,
    loss_gradient,
    pack,
    prepare,
    rollout,
    run_vector_gate,
    shifting_flags,
)


def fixture_series():
    rng = np.random.default_rng(43)
    raw = rng.normal(size=(3, 30, 4))
    raw /= np.linalg.norm(raw, axis=-1, keepdims=True)
    n = np.full((3, 30), 8)
    n[0, [3, 17, 18]], n[1, 19] = 4, 0
    c, valid, _ = centre_series(raw, n)
    return c, n, np.full(30, 100), valid


def test_vector_gate_is_causal():
    c, n, N, valid = fixture_series()
    params = initial_params(4)
    full = run_vector_gate(c, n, N, params, defined=valid)
    prefix = run_vector_gate(c[:, :23], n[:, :23], N[:23], params, defined=valid[:, :23])
    for name in ("m", "a", "p", "delta", "shifting"):
        assert_allclose(full[name][:, :23], prefix[name], rtol=0, atol=0, equal_nan=True)
    assert not full["shifting"][:, :14].any()
    assert np.isnan(full["p"][:, :14]).all()
    assert_array_equal(full["m"][0, 17], full["m"][0, 16])
    assert_array_equal(full["m"][0, 18], full["m"][0, 16])
    assert not full["shifting"][0, 17:19].any()


def test_vector_gate_zero_rank_is_fixed_decay():
    c, n, N, valid = fixture_series()
    params = initial_params(4, rank=0)
    out = run_vector_gate(c, n, N, params, defined=valid)
    previous = np.zeros((3, 4))
    seen = np.zeros(3, bool)
    for t in range(30):
        for i in range(3):
            if not valid[i, t]:
                continue
            if t < 14 or not seen[i]:
                previous[i] = c[i, t]
            else:
                previous[i] = expit(2) * previous[i] + (1 - expit(2)) * c[i, t]
            seen[i] = True
        assert_allclose(out["m"][:, t], previous, rtol=0, atol=1e-15)
    restored = VectorParams.from_dict(params.to_dict())
    assert_allclose(run_vector_gate(c, n, N, restored)["m"], out["m"])
    # Literal .88 EMA is independently specified, not rounded sigmoid(2).
    ema = run_vector_gate(c, n, N, replace(params, method="ema"))
    assert_allclose(ema["a"][ema["defined"]], .88)


def test_centroid_series_causal_after_burn_in_and_min_n():
    rng = np.random.default_rng(44)
    raw = rng.normal(size=(2, 25, 4))
    n = np.full((2, 25), 5)
    n[0, [1, 15]], n[1, :14] = 4, 0
    full, valid, centre = centre_series(raw, n)
    prefix, _, reference = centre_series(raw[:, :20], n[:, :20])
    assert_allclose(full[:, :20], prefix, equal_nan=True)
    assert_allclose(centre, reference, equal_nan=True)
    assert centre.shape == (4,)
    assert_allclose(centre, raw[0, [0, *range(2, 14)]].mean(axis=0))
    assert np.isnan(full[0, [1, 15]]).all() and not valid[0, [1, 15]].any()
    assert np.isnan(full[1, :14]).all() and not valid[1, :14].any()
    assert valid[1, 14:].all()  # a late theme uses the panel's reference
    out = run_vector_gate(full, n, np.full(25, 100), defined=valid)
    assert np.isnan(out["delta"][1, 14])  # first observation only initialises
    assert np.isfinite(out["delta"][1, 15])
    assert not centre_series(raw[:, :13], n[:, :13])[1].any()
    assert not centre_series(raw, np.zeros_like(n))[1].any()


def test_pooled_centring_equal_weight_defined_buckets_not_themes_or_counts():
    raw = np.zeros((2, 20, 2))
    raw[0, :, 0], raw[1, :, 1] = 1, 1
    n = np.full((2, 20), 500)
    n[1, :13], n[1, 13] = 4, 5
    raw[0, 3] = np.nan
    c, valid, centre = centre_series(raw, n)
    assert_allclose(centre, [13 / 14, 1 / 14])
    assert_allclose(c[valid], raw[valid] - centre)
    changed = raw.copy()
    changed[:, 14:] = 1000
    assert_array_equal(centre_series(changed, n)[2], centre)


def test_pooled_centring_separates_planted_drift():
    # Stationary directions must survive centring; per-theme centring erases them.
    raw = np.zeros((3, 30, 3))
    raw[:2, :, 0], raw[2, :, 1] = 1, 1
    raw[0, 20:] = [0, 0, 1]
    n = np.full((3, 30), 10)
    c, defined, centre = centre_series(raw, n)
    assert_allclose(centre, [2 / 3, 1 / 3, 0])
    out = run_vector_gate(c, n, np.full(30, 100), initial_params(3, method="ema"), defined=defined)
    assert out["delta"][0, 20] > 1
    assert out["delta"][0, 20:23].min() > .4  # EMA starts following the new direction
    assert out["delta"][1, 14:].max() < 1e-12
    assert np.isnan(out["delta"][:, :14]).all()


def test_centroid_uses_blocks_but_guard_counts_distinct_records():
    records, ids, vectors = [], [], []
    for day, count in enumerate((5, 4)):
        for j in range(count + 1):
            rid = f"r{day}-{j}"
            blocks = [Block(block_id=rid + f"-b{k}", record_id=rid, ordinal=k,
                            char_start=0, char_end=1, text="x") for k in range(2)]
            records.append(EvidenceRecord(record_id=rid, source_type="app_store", source_uri="x",
                content="x", content_raw="x", content_hash="x", timestamp_source=day * 86400 + 1,
                timestamp_ingested=0, provenance=Provenance(adapter="test", adapter_version="1",
                    fetched_at=0, external_id=rid), blocks=blocks,
                near_duplicate_of=f"r{day}-0" if j == count else None))
            for k, block in enumerate(blocks):
                ids.append(block.block_id)
                vectors.append([1., 0.] if k == 0 else [0., 1.])
    theme = Theme(theme_id="t", member_block_ids=ids, member_record_ids=[r.record_id for r in records])
    buckets = bucketise([theme], records, "app_store", Settings(), "day")
    arrays = build_centroid_series([theme], records, vectors, ids, buckets)
    assert_array_equal(arrays["n"], [[5, 4]])
    assert_allclose(arrays["raw"][0, 0], np.array([1, 1]) / np.sqrt(2))
    assert np.isnan(arrays["raw"][0, 1]).all()


@pytest.mark.parametrize("length", range(4, 11))
def test_drift_labels_follow_rule(length):
    kinds = np.array(["full", "partial", "within", "blip", "control"])
    labels, midpoints, ends = label_rule(kinds, np.full(5, 24), np.full(5, length), 64)
    for i, target in enumerate((1., .3, 1.)):
        mixture = target * np.arange(1, length + 1) / length
        midpoint = 24 + np.flatnonzero(mixture >= .5 * target)[0]
        expected = np.zeros(64, bool)
        expected[midpoint:24 + length + 2] = True
        assert_array_equal(labels[i], expected)
        assert midpoints[i] == midpoint and ends[i] == 24 + length - 1
    assert not labels[3:].any()


def test_generator_exports_no_heldout_labels(tmp_path):
    # Toy embeddings are a UNIT fixture only; the actual benchmark uses Embedder.
    bank = np.random.default_rng(42).normal(size=(8, 5, 4, 6))
    p = make_panel(bank, seed=43, K=10)
    assert_array_equal(p["c"], make_panel(bank, seed=43, K=10)["c"])
    assert set(p["kinds"]) == {"full", "partial", "within", "blip", "control"}
    for i, kind in enumerate(p["kinds"]):
        if kind in {"full", "partial", "within"}:
            target = .3 if kind == "partial" else 1.
            assert p["mixture"][i, p["ends"][i]] == pytest.approx(target)
            assert p["labels"][i, p["midpoints"][i]:p["ends"][i] + 3].all()
    target = tmp_path / "benchmark.npz"
    schema = export_benchmark(target, {"train": [p], "validation": [p], "heldout": [p]})
    assert "train_labels" in schema and "validation_labels" in schema
    assert not any(k.startswith("heldout_") and k.endswith(("labels", "kinds", "mixture", "starts"))
                   for k in schema)
    with np.load(target, allow_pickle=False) as exported:
        assert_array_equal(exported["heldout_c"][0], p["c"])
        assert_array_equal(exported["heldout_raw"][0], p["raw"])
        assert exported["schema_version"] == 2
        assert exported["heldout_centre"].shape == (1, 6)
    assert not set(TRAIN_SEEDS) & set(VALIDATION_SEEDS)
    assert max(TRAIN_SEEDS + VALIDATION_SEEDS) < 1000
    assert HELDOUT_SEEDS == list(range(8000, 8064))
    assert len(VALIDATION_SEEDS) * 10 >= 1000


def test_defined_subsequence_persistence_and_late_misses():
    p = np.array([[.6, np.nan, .6, .4, .6]])
    assert_array_equal(shifting_flags(p, np.isfinite(p), burn_in=0), [[False, False, True, False, False]])
    kinds = np.array(["full", "partial", "within", "blip", "control"])
    starts, lengths = np.full(5, 24), np.array([4, 4, 4, 1, 1])
    labels, midpoints, ends = label_rule(kinds, starts, lengths, 64)
    panel = {"labels": labels, "kinds": kinds, "midpoints": midpoints, "ends": ends}
    flags = np.zeros_like(labels)
    flags[0, midpoints[0] + 3] = True  # late cannot rescue recall
    flags[1, midpoints[1] + 2] = True
    flags[3, starts[3] + 1] = True  # return leakage counts
    counts = metric_counts(panel, flags)
    assert counts["full_hits"] == 0 and counts["partial_hits"] == 1 and counts["blip_hits"] == 1
    assert pooled([counts, counts])["partial_recall"]["total"] == 2


@pytest.mark.parametrize("method", ["vector", "ema", "no_memory"])
def test_analytic_bce_gradient_matches_finite_difference(method):
    c, n, N, _ = fixture_series()
    prepared = prepare(c, n, N)
    params = initial_params(4, method=method)
    params = replace(params, U=params.U * 20, V=params.V * 20,
                     mu=tuple(np.linspace(-.2, .2, 8)), sigma=tuple(np.linspace(.8, 1.2, 8)))
    labels = np.zeros(n.shape, bool)
    labels[:, 20:24] = True
    weights = rollout(prepared, params)["defined"].astype(float)
    weights /= weights.sum()
    values = pack(params)
    loss, analytic = loss_gradient(values, params, prepared, labels, weights)
    numerical = approx_fprime(values, lambda v: loss_gradient(v, params, prepared, labels, weights)[0], 1e-7)
    assert np.isfinite(loss)
    assert_allclose(analytic, numerical, atol=3e-7, rtol=3e-4)


def test_fit_and_score_receipt(tmp_path):
    c, n, N, _ = fixture_series()
    labels = np.zeros_like(n, bool)
    labels[:, 20:24] = True
    params, diagnostics = fit_vector_gate(c, n, N, labels, maxiter=3)
    assert diagnostics["final_loss"] <= diagnostics["initial_loss"]
    assert diagnostics["optimizer"] == "L-BFGS-B"
    assert params.U.shape == (4, 2)
    module = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/train_vector_gate.py"))
    module["claim_score"](tmp_path, {"test": True})
    original = (tmp_path / "heldout.started.json").read_bytes()
    with pytest.raises(FileExistsError):
        module["claim_score"](tmp_path, {"test": False})
    assert (tmp_path / "heldout.started.json").read_bytes() == original


def test_gate_can_increase_retention_during_a_shift():
    c = np.array([[[1., 0.], [1., 0.], [0., 1.], [0., 1.]]])
    params = initial_params(2)
    U, V = np.zeros((2, 2)), np.zeros((2, 8))
    U[:, 0], V[0, 5] = 2., 1.
    params = replace(params, U=U, V=V)
    out = run_vector_gate(c, np.full((1, 4), 10), np.full(4, 100), params, burn_in=0)
    assert np.all(out["a"][0, 2] > out["a"][0, 1])


def test_calibration_uses_margin_and_changes_theta_not_probability_rule():
    total, T = 1200, 24
    kinds = np.array(["full"] * 100 + ["blip"] * 1100)
    midpoints = np.full(total, 18)
    labels = np.zeros((total, T), bool)
    labels[:100, 18:22] = True
    panel = {"labels": labels, "kinds": kinds, "midpoints": midpoints}
    delta = np.zeros((total, T))
    delta[:, :14] = np.nan
    delta[:100, 17:22] = .8
    delta[100:, 18] = 1.5
    delta[100:120, 19] = .7  # twenty returning blips, not a boundary-fit 10%
    params, report = calibrate(panel, delta, initial_params(2))
    selected = report["selected"]
    assert report["feasible"] and selected["full_recall"]["value"] == 1
    assert selected["blip_fpr"]["total"] == 1100
    assert selected["blip_fpr"]["value"] <= .06
    assert selected["blip_fpr"]["wilson95"][1] <= .08
    assert params.theta == selected["theta"] and params.log_k == initial_params(2).log_k
    assert 2.01 in [r["theta"] for r in report["candidates"]]


def test_calibration_includes_quantile_thresholds():
    total, T = 1200, 24
    delta = np.full((total, T), .01337)
    delta[:, :14] = np.nan
    panel = {"labels": np.zeros((total, T), bool),
             "kinds": np.array(["full"] * 100 + ["blip"] * 1100),
             "midpoints": np.full(total, 18)}
    _, report = calibrate(panel, delta, initial_params(2))
    grid = [r["theta"] for r in report["candidates"]]
    assert .01337 in grid and 2.01 in grid


def test_candidate_regularisation_keeps_same_readout_penalty():
    c, n, N, _ = fixture_series()
    prepared = prepare(c, n, N)
    params = initial_params(4, init_scale=.3)
    assert_allclose(params.U, initial_params(4, init_scale=.1).U * 3)
    labels = np.zeros_like(n, bool)
    weights = rollout(prepared, params)["defined"].astype(float)
    weights /= weights.sum()
    values = pack(params)
    low, gradient = loss_gradient(values, params, prepared, labels, weights, l2=.0001)
    high, other = loss_gradient(values, params, prepared, labels, weights, l2=.001)
    assert high - low == pytest.approx(.0009 * (np.square(params.U).sum() + np.square(params.V).sum()))
    assert_allclose(gradient[-2:], other[-2:])
    numerical = approx_fprime(values, lambda v: loss_gradient(
        v, params, prepared, labels, weights, l2=.0001)[0], 1e-7)
    assert_allclose(gradient, numerical, atol=3e-7, rtol=3e-4)


@pytest.mark.parametrize("failure", ["full", "blip", "wilson", "ema", "no_memory"])
def test_validation_stop_blocks_before_receipt_or_generation(tmp_path, monkeypatch, failure):
    module = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/train_vector_gate.py"))
    row = {"full_recall": {"value": .86}, "blip_fpr": {"value": .05, "wilson95": [.03, .07]},
           "bucket_f1": .6}
    models = {name: {"calibration": {"selected": json.loads(json.dumps(row))}}
              for name in ("vector", "ema", "no_memory")}
    for name in ("ema", "no_memory"):
        models[name]["calibration"]["selected"]["bucket_f1"] = .58
    assert module["validation_decision"](models)["passed"]
    vector = models["vector"]["calibration"]["selected"]
    if failure == "full":
        vector["full_recall"]["value"] = .84
    elif failure == "blip":
        vector["blip_fpr"]["value"] = .061
    elif failure == "wilson":
        vector["blip_fpr"]["wilson95"][1] = .081
    else:
        models[failure]["calibration"]["selected"]["bucket_f1"] = .591
    score = module["score_experiment"]
    monkeypatch.setitem(score.__globals__, "CACHE", tmp_path)
    for name in ("claim_score", "encoded_templates", "panels", "provenance"):
        monkeypatch.setitem(score.__globals__, name, lambda *a, **k: pytest.fail("STOP must precede all work"))
    (tmp_path / "vector_params.json").write_text(json.dumps({"models": models}))
    with pytest.raises(RuntimeError, match="validation STOP"):
        score()
    assert not (tmp_path / "heldout.started.json").exists()


def test_preregistration_required_before_preparation_or_fit(tmp_path, monkeypatch):
    module = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/train_vector_gate.py"))
    monkeypatch.setitem(module["check_preregistration"].__globals__, "CACHE", tmp_path)
    (tmp_path / "preregistration.md").write_text("tampered")
    for name in ("prepare_experiment", "train_experiment"):
        with pytest.raises(ValueError, match="pre-registration changed"):
            module[name]()
    assert not (tmp_path / "training.started.json").exists()


def test_trainer_selects_one_embedding_space(monkeypatch, tmp_path):
    module = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/train_vector_gate.py"))
    spaces, names = module["SPACES"], module["main"].__globals__
    assert spaces["BAAI/bge-small-en-v1.5"] == ("v2", module["PREREGISTRATION_SHA256"], HELDOUT_SEEDS)
    directory, _, seeds = spaces["text-embedding-3-small"]
    assert directory == "openai_v1" and seeds == list(range(9000, 9064)) and not set(seeds) & set(HELDOUT_SEEDS)
    seen = []
    monkeypatch.setitem(names, "ROOT", tmp_path)
    monkeypatch.setitem(names, "prepare_experiment", lambda: seen.append(
        (names["CACHE"], names["EMBED_MODEL"], names["HELDOUT_SEEDS"], names["PREREGISTRATION_SHA256"])))
    assert module["main"](["prepare", "--embed-model", "text-embedding-3-small"]) == 0
    assert seen == [(tmp_path / "data/cache/drift/openai_v1", "text-embedding-3-small", seeds,
                     spaces["text-embedding-3-small"][1])]
    with pytest.raises(SystemExit):
        module["main"](["real", "--embed-model", "text-embedding-3-small"])


def test_template_bank_records_its_model_and_never_mixes(monkeypatch, tmp_path):
    from unwrapathon.temporal import drift_synthetic

    class Fake:
        def __init__(self, model, fallback, batch_size):
            assert fallback is None
            self.encoding_scheme = "openai_scheme" if model == "text-embedding-3-small" else "single_text_v1"

        def encode(self, texts):
            return np.ones((len(texts), 3), np.float32)

    monkeypatch.setattr(drift_synthetic, "Embedder", Fake)
    for name in ("bge", "oa"):
        (tmp_path / name).mkdir()
    _, bge = drift_synthetic.encoded_templates(tmp_path / "bge")
    assert (bge["model"], bge["encoding_scheme"]) == ("BAAI/bge-small-en-v1.5", "single_text_v1")
    vectors, meta = drift_synthetic.encoded_templates(tmp_path / "oa", "text-embedding-3-small")
    assert vectors.shape == (8, 5, 40, 3) and meta["encoding_scheme"] == "openai_scheme"
    assert drift_synthetic.encoded_templates(tmp_path / "oa", "text-embedding-3-small")[1] == meta
    with pytest.raises(ValueError, match="provenance mismatch"):
        drift_synthetic.encoded_templates(tmp_path / "bge", "text-embedding-3-small")
