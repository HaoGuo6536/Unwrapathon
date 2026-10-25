"""R3 backend contracts, metadata, and inclusive final-theme collapse guard."""

import builtins
import importlib.util
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from test_themes import records_for

from unwrapathon.config import Settings
from unwrapathon.io import write_jsonl_atomic
from unwrapathon.themes.round0 import (
    _hdbscan,
    _rescue_over_cap,
    round0,
    round0_labelprop,
)
from unwrapathon.themes.stage import run_stage

SPEC = importlib.util.spec_from_file_location(
    "measure_e9", Path(__file__).resolve().parents[1] / "scripts/measure_e9.py",
)
measure_e9 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(measure_e9)


def capped_fit(sizes, centers):
    from hdbscan import HDBSCAN

    rng = np.random.default_rng(42)
    emb = np.concatenate([rng.normal([center, 0], 0.001, size=(size, 2))
                          for size, center in zip(sizes, centers)])
    fitted = HDBSCAN(min_cluster_size=8, min_samples=5, max_cluster_size=len(emb) // 10,
                     metric="euclidean", core_dist_n_jobs=1).fit(emb)
    return emb, fitted


def test_cap_rescues_one_compact_blob_and_preserves_selected_labels():
    emb, fitted = capped_fit([30] + [10] * 7, [0] + list(range(10, 80, 10)))
    assert np.all(fitted.labels_[:30] == -1)
    meta = {}
    labels = _hdbscan(emb, Settings(), meta, max_cluster_share=0.1)
    assert len(set(labels[:30])) == 1 and labels[0] == fitted.labels_.max() + 1
    np.testing.assert_array_equal(labels[30:], fitted.labels_[30:])
    assert meta["cap_guard"] == "rescue_unselected_over_cap_v1"
    assert meta["cap_rescued"] == [30]


def test_cap_rescues_two_blobs_not_their_over_cap_ancestor():
    emb, fitted = capped_fit([30, 30] + [10] * 4, [0, 1, 100, 110, 120, 130])
    assert np.all(fitted.labels_[:60] == -1)
    tree = fitted.condensed_tree_.to_numpy()
    clusters = tree[tree["child_size"] > 1]
    large = clusters[clusters["child_size"] == 30]
    assert len(large) == 2 and len(set(large["parent"])) == 1
    meta = {}
    labels = _hdbscan(emb, Settings(), meta, max_cluster_share=0.1)
    assert meta["cap_rescued"] == [30, 30]
    assert len(set(labels[:30])) == len(set(labels[30:60])) == 1
    assert labels[0] != labels[30]
    # New labels follow node id, not traversal or member order.
    for offset, node in enumerate(sorted(large["child"])):
        members = tree["child"][(tree["parent"] == node) & (tree["child_size"] == 1)]
        assert np.all(labels[members] == fitted.labels_.max() + 1 + offset)
    np.testing.assert_array_equal(labels[60:], fitted.labels_[60:])


def test_cap_leaves_over_cap_nodes_with_selected_descendants_unchanged():
    emb, fitted = capped_fit([10] * 10, [0, 0.1] + list(range(100, 900, 100)))
    tree = fitted.condensed_tree_.to_numpy()
    assert np.any((tree["child_size"] > 10) & (tree["child_size"] < len(emb)))
    meta = {}
    labels = _hdbscan(emb, Settings(), meta, max_cluster_share=0.1)
    np.testing.assert_array_equal(labels, fitted.labels_)
    assert meta["cap_guard"] == "rescue_unselected_over_cap_v1"
    assert meta["cap_rescued"] == []


def test_cap_uses_library_selected_clusters(monkeypatch):
    from hdbscan.plots import CondensedTree

    original = CondensedTree._select_clusters
    seen = []

    def selection(self):
        selected = original(self)
        seen.append(selected)
        return selected

    emb, fitted = capped_fit([30] + [10] * 7, [0] + list(range(10, 80, 10)))
    expected = fitted.condensed_tree_._select_clusters()
    monkeypatch.setattr(CondensedTree, "_select_clusters", selection)
    meta = {}
    labels = _hdbscan(emb, Settings(), meta, max_cluster_share=0.1)
    assert seen == [expected]
    assert meta["cap_selection_source"] == "condensed_tree._select_clusters"
    np.testing.assert_array_equal(labels[30:], fitted.labels_[30:])


def test_cap_selected_clusters_fallback_matches_library(monkeypatch):
    from hdbscan.plots import CondensedTree

    emb, _ = capped_fit([30, 30] + [10] * 4, [0, 1, 100, 110, 120, 130])
    expected = _hdbscan(emb, Settings(), {}, max_cluster_share=0.1)
    monkeypatch.setattr(CondensedTree, "_select_clusters", None)
    meta = {}
    labels = _hdbscan(emb, Settings(), meta, max_cluster_share=0.1)
    np.testing.assert_array_equal(labels, expected)
    assert meta["cap_selection_source"] == "labels_tree_lca"
    assert meta["cap_rescued"] == [30, 30]


def test_cap_never_rescues_root():
    meta = {}
    labels = _hdbscan(np.ones((100, 2)), Settings(), meta, max_cluster_share=0.1)
    assert np.all(labels == -1)
    assert meta["cap_rescued"] == []


@pytest.mark.parametrize("library_selection", [True, False])
def test_cap_walks_descendants_and_fallback_uses_common_ancestor(library_selection):
    # Deliberately non-topological ids. Node 300 is rescued before 500; node
    # 600 includes points in two unselected, under-cap child clusters. The
    # selected node 200 has no direct point rows, so fallback must find its LCA.
    rows = [(100, 500, 1, 30), (100, 200, 1, 8), (100, 600, 1, 12),
            (500, 300, 2, 15), (300, 400, 3, 6), (600, 700, 2, 6),
            (600, 800, 2, 6), (200, 210, 2, 4), (200, 220, 2, 4)]
    for node, start, stop in [(400, 0, 6), (300, 6, 15), (500, 15, 30),
                              (700, 30, 36), (800, 36, 42), (210, 42, 46), (220, 46, 50)]:
        rows.extend((node, point, 4, 1) for point in range(start, stop))
    tree = np.array(rows, dtype=[("parent", "i8"), ("child", "i8"),
                                ("lambda_val", "f8"), ("child_size", "i8")])
    condensed = SimpleNamespace(to_numpy=lambda: tree)
    if library_selection:
        condensed._select_clusters = lambda: [200]
    fitted = SimpleNamespace(condensed_tree_=condensed)
    labels = np.array([-1] * 42 + [0] * 8)
    meta = {"cap_rescued": []}
    actual = _rescue_over_cap(fitted, labels.copy(), 10, meta)
    assert actual.tolist() == [1] * 15 + [-1] * 15 + [2] * 12 + [0] * 8
    assert meta["cap_rescued"] == [15, 12]
    labels[0] = 0
    with pytest.raises(RuntimeError, match="only relabel noise"):
        _rescue_over_cap(fitted, labels, 10, {"cap_rescued": []})


@pytest.mark.parametrize("n,share", [(100, None), (79, 0.1)])
def test_cap_disabled_or_below_floor_is_not_applied(n, share):
    meta = {}
    _hdbscan(np.ones((n, 2)), Settings(), meta, max_cluster_share=share)
    assert meta["cap_guard"] == "not_applied" and meta["cap_rescued"] == []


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
def test_both_hdbscan_constructor_caps(monkeypatch, caplog, backend, cap):
    import hdbscan
    import sklearn.cluster

    seen = {}

    class Stub:
        def __init__(self, **kwargs):
            seen.update(kwargs)

        def fit(self, emb):
            self.labels_ = np.full(len(emb), -1, dtype=int)
            tree = np.array([(len(emb), i, 1.0, 1) for i in range(len(emb))],
                            dtype=[("parent", "i8"), ("child", "i8"),
                                   ("lambda_val", "f8"), ("child_size", "i8")])
            self.condensed_tree_ = SimpleNamespace(to_numpy=lambda: tree, _select_clusters=list)
            return self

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
    assert meta["cap_guard"] == ("not_applied" if not cap else
                                  "unavailable_sklearn" if backend == "sklearn" else
                                  "rescue_unselected_over_cap_v1")
    assert meta["cap_rescued"] == []
    # The guard's fallback is logged only when a cap is in force.
    assert ("FALLBACK: HDBSCAN cap guard: unavailable_sklearn" in caplog.text) == (backend == "sklearn" and bool(cap))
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

        def fit(self, emb):
            self.labels_ = np.full(len(emb), -1)
            return self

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

        def fit(self, emb):
            self.labels_ = np.full(len(emb), -1, dtype=int)
            tree = np.array([(len(emb), i, 1.0, 1) for i in range(len(emb))],
                            dtype=[("parent", "i8"), ("child", "i8"),
                                   ("lambda_val", "f8"), ("child_size", "i8")])
            self.condensed_tree_ = SimpleNamespace(to_numpy=lambda: tree, _select_clusters=list)
            return self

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

