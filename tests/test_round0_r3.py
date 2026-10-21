"""R3 backend contracts, metadata, and inclusive final-theme collapse guard."""

import builtins
import json
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from test_measure_e9 import measure_e9
from test_themes import records_for

from unwrapathon.config import Settings
from unwrapathon.io import write_jsonl_atomic
from unwrapathon.themes.round0 import _hdbscan, round0, round0_labelprop
from unwrapathon.themes.stage import run_stage


@pytest.mark.parametrize("themes,reference,share,share_ok,count_ok", [
    (15, 20, 0.2, True, True),
    (25, 20, 0.2, True, True),
    (14, 20, 0.2, True, False),
    (26, 20, 0.2, True, False),
    (20, 20, np.nextafter(0.2, 1), False, True),
    (20, 20, 0.19, True, True),
    (0, 20, 0, False, False),
    (0, 0, 0, False, False),
    (20, 20, float("nan"), False, True),
])
def test_collapse_guard_boundaries(themes, reference, share, share_ok, count_ok):
    assert measure_e9.collapse_guard(themes, reference, share) == {
        "largest_share_passed": share_ok, "theme_count_passed": count_ok,
        "passed": share_ok and count_ok,
    }


@pytest.mark.parametrize("backend", ["hdbscan", "sklearn"])
@pytest.mark.parametrize("cap", [0.1, None])
def test_both_hdbscan_constructor_caps(monkeypatch, backend, cap):
    import hdbscan
    import sklearn.cluster

    seen = {}

    class Stub:
        def __init__(self, **kwargs):
            seen.update(kwargs)

        def fit_predict(self, emb):
            return np.zeros(len(emb), dtype=int)

    monkeypatch.setattr(hdbscan if backend == "hdbscan" else sklearn.cluster, "HDBSCAN", Stub)
    original = builtins.__import__

    def importing(name, *args, **kwargs):
        if backend == "sklearn" and name == "hdbscan":
            raise ImportError("exercise fallback")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", importing)
    meta = {}
    _hdbscan(np.ones((109, 3)), Settings(), meta, max_cluster_share=cap)
    assert meta["hdbscan_impl"] == backend
    assert meta["max_cluster_size"] == (10 if cap else None)
    assert meta["max_cluster_share"] == cap
    assert seen["metric"] == "euclidean"
    assert seen["min_cluster_size"] == 8 and seen["min_samples"] == 5
    assert seen["core_dist_n_jobs" if backend == "hdbscan" else "n_jobs"] == 1
    if cap:
        assert seen["max_cluster_size"] == 109 // 10
    else:
        assert "max_cluster_size" not in seen


def test_stage_persists_actual_round0_settings(tmp_path, monkeypatch):
    import umap

    class StubUMAP:
        def __init__(self, **kwargs):
            assert "precomputed_knn" in kwargs

        def fit_transform(self, emb):
            return emb

    monkeypatch.setattr(umap, "UMAP", StubUMAP)
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    directory = tmp_path / "processed" / "r3"
    directory.mkdir(parents=True)
    write_jsonl_atomic(directory / "records.jsonl", records_for(40))
    np.save(directory / "block_embeddings.npy", np.random.default_rng(9).normal(size=(40, 5)))
    (directory / "block_ids.txt").write_text("\n".join(f"b{i}" for i in range(40)), encoding="utf-8")
    run_stage("r3", Settings())
    meta = json.loads((directory / "themes_meta.json").read_text(encoding="utf-8"))
    assert meta["umap_knn"] == "precomputed_exact"
    # 40 rows: the 10% cap (4) is below the floor (8), so it is skipped and recorded.
    assert meta["max_cluster_size"] is None and meta["max_cluster_share"] == 0.1
    assert meta["max_cluster_cap_skipped"] == "cap 4 < min_cluster_size 8"


def test_labelprop_seeds_remain_uncapped(monkeypatch):
    import hdbscan
    from scipy.sparse import csr_matrix

    class Stub:
        def __init__(self, **kwargs):
            assert "max_cluster_size" not in kwargs

        def fit_predict(self, emb):
            return np.full(len(emb), -1)

    monkeypatch.setattr(hdbscan, "HDBSCAN", Stub)
    meta = {}
    round0_labelprop(np.ones((100, 3)), csr_matrix((100, 100)), Settings(), meta=meta)
    assert meta["umap_knn"] == "not_used"
    assert meta["max_cluster_size"] is None and meta["max_cluster_share"] is None


@pytest.mark.parametrize("n", [0, 1, 7])
def test_tiny_round0_never_constructs_umap_or_hdbscan(monkeypatch, n):
    import hdbscan
    import umap

    def forbidden(**kwargs):
        pytest.fail("tiny inputs must remain noise without fitting")

    monkeypatch.setattr(umap, "UMAP", forbidden)
    monkeypatch.setattr(hdbscan, "HDBSCAN", forbidden)
    assert round0(np.ones((n, 3)), Settings()).tolist() == [-1] * n


def test_measure_default_uses_production_and_reported_figures_do_not_gate(monkeypatch, tmp_path):
    monkeypatch.setattr(measure_e9, "prepare_data", lambda *args: ([], None))

    def pipeline(dataset, data, raw, window, log, *, two_pass=False):
        assert not two_pass
        return {"themes_sha256": "same", "new_vectors": 0 if log.stem == "warm" else 1}

    def perturbations(dataset, data, output, *, variant="production"):
        assert variant == "production"
        return [{"seed": seed, "ari": 0.01, "matched_share": 0.0, "passed": True}
                for seed in [None, *range(10)]]

    monkeypatch.setattr(measure_e9, "pipeline", pipeline)
    monkeypatch.setattr(measure_e9, "perturbations", perturbations)
    assert measure_e9.measure("r3", tmp_path / "run", tmp_path) == 0
    result = json.loads((tmp_path / "run/results.json").read_text(encoding="utf-8"))
    assert result["variant"] == "production" and result["verdict"] == "PASS"


def test_final_share_excludes_noise_and_children():
    parent = lambda name, blocks, parent_id=None: SimpleNamespace(
        theme_id=name, member_block_ids=blocks, parent_theme_id=parent_id)
    labels, groups = measure_e9.theme_assignments([
        parent("a", ["a", "b"]), parent("b", ["c"]), parent("child", ["a"], "a"),
    ], ["a", "b", "c", "noise"])
    assert labels.tolist() == [0, 0, 1, -1]
    largest_assigned = measure_e9.largest_assigned_share(groups)
    assert largest_assigned == 2 / 3 and measure_e9.largest_assigned_share([]) == 0.0
    assert not measure_e9.collapse_guard(len(groups), len(groups), largest_assigned)["passed"]


@pytest.mark.parametrize("share", [0, -0.1, 1.1, float("nan")])
def test_invalid_cap_rejected(share):
    with pytest.raises(ValueError, match="round0_max_cluster_share"):
        _hdbscan(np.ones((100, 3)), replace(Settings()), {}, max_cluster_share=share)


def test_round0_caps_at_ten_percent_once_above_the_floor(monkeypatch):
    import hdbscan
    import umap

    seen = {}

    class StubUMAP:
        def __init__(self, **kwargs):
            assert "precomputed_knn" in kwargs

        def fit_transform(self, emb):
            return emb

    class StubHDBSCAN:
        def __init__(self, **kwargs):
            seen.update(kwargs)

        def fit_predict(self, emb):
            return np.zeros(len(emb), dtype=int)

    monkeypatch.setattr(umap, "UMAP", StubUMAP)
    monkeypatch.setattr(hdbscan, "HDBSCAN", StubHDBSCAN)
    meta = {}
    round0(np.random.default_rng(3).normal(size=(80, 6)), Settings(), meta=meta)
    assert seen["max_cluster_size"] == 8 and meta["max_cluster_size"] == 8
    assert "max_cluster_cap_skipped" not in meta
    seen.clear()
    meta = {}
    round0(np.random.default_rng(3).normal(size=(79, 6)), Settings(), meta=meta)
    assert "max_cluster_size" not in seen and meta["max_cluster_cap_skipped"] == "cap 7 < min_cluster_size 8"


@pytest.mark.parametrize("meta,expected", [
    (None, "baseline"),
    ({"umap_knn": "internal", "max_cluster_share": None}, "baseline"),
    ({"umap_knn": "precomputed_exact", "max_cluster_share": None}, "precomputed_knn"),
    ({"umap_knn": "precomputed_exact", "max_cluster_share": 0.1}, "production"),
])
def test_reused_inputs_name_the_variant_that_wrote_them(tmp_path, meta, expected):
    if meta is not None:
        (tmp_path / "themes_meta.json").write_text(json.dumps(meta), encoding="utf-8")
    assert measure_e9.input_variant(tmp_path) == expected


def test_pipeline_mode_is_explicit(monkeypatch, tmp_path):
    class Stop(Exception):
        pass

    commands = []
    monkeypatch.setattr(measure_e9.subprocess, "run", lambda command, **kw: commands.append(command))

    def stop(text):
        raise Stop  # Only the command line matters here.

    monkeypatch.setattr(measure_e9.json, "loads", stop)
    directory = tmp_path / "processed" / "r3"
    directory.mkdir(parents=True)
    (directory / "embed_stats.json").write_text("{}", encoding="utf-8")
    for two_pass in (False, True):
        with pytest.raises(Stop):
            measure_e9.pipeline("r3", tmp_path, [], None, tmp_path / f"{two_pass}.log", two_pass=two_pass)
    assert "--no-split" in commands[0] and "--no-split" not in commands[1]

