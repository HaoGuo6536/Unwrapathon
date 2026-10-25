"""Measurement alternatives are diagnostics, not changes to the E2/E9 bars."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
from fixtures.synthetic_topics import make_corpus
from test_themes import evaluate, themes_for, top_labels

from unwrapathon.config import Settings
from unwrapathon.embed.model import Embedder
from unwrapathon.themes.rounds import consolidate

SPEC = importlib.util.spec_from_file_location(
    "measure_e9", Path(__file__).resolve().parents[1] / "scripts/measure_e9.py",
)
measure_e9 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(measure_e9)


def test_jaccard_matching_is_one_to_one_and_counts_all_reference_themes():
    reference = [{"a", "b"}, {"c"}, {"d"}]
    assert measure_e9.matched_share(reference, [{"a", "b", "z"}, {"c"}]) == 1 / 3
    assert measure_e9.matched_share(reference, []) == 0
    assert measure_e9.matched_share([{"a"}, {"a"}], [{"a"}]) == 0.5
    with pytest.raises(ValueError, match="nonempty"):
        measure_e9.matched_share([], [])


@pytest.mark.parametrize("variant", measure_e9.VARIANTS)
def test_cli_rejects_output_outside_scratch(monkeypatch, tmp_path, variant):
    monkeypatch.setattr("sys.argv", ["measure_e9", "--dataset", "spotify_6w", "--variant", variant,
                                    "--output", str(tmp_path / "outside"),
                                    "--scratch-root", str(tmp_path / "scratch")])
    with pytest.raises(SystemExit) as error:
        measure_e9.main()
    assert error.value.code == 2
    assert not (tmp_path / "outside").exists()


def test_cli_default_runs_cold_warm_on_production_default(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(measure_e9, "measure",
                        lambda *args, **kwargs: seen.setdefault("args", (args, kwargs)) and 0)
    argv = ["measure_e9", "--dataset", "spotify_6w", "--output", str(tmp_path / "scratch" / "run"),
            "--scratch-root", str(tmp_path / "scratch")]
    monkeypatch.setattr("sys.argv", argv)
    assert measure_e9.main() == 0
    assert seen["args"][0][0] == "spotify_6w" and seen["args"][1] == {"two_pass": False}
    seen.clear()
    monkeypatch.setattr("sys.argv", [*argv, "--two-pass"])
    assert measure_e9.main() == 0
    assert seen["args"][1] == {"two_pass": True}


@pytest.fixture(scope="module")
def planted_embeddings():
    texts, truth = make_corpus()
    # The E2 variants were measured on the local model, not the OpenAI default (PLAN-021).
    emb = Embedder(model_name="BAAI/bge-small-en-v1.5", fallback=None).encode(texts)
    order = np.argsort([f"b{i}" for i in range(len(emb))])
    return emb[order], truth[order]


@pytest.mark.parametrize("protected", ["processed", "cache/embeddings"])
def test_cli_protects_real_data_even_with_broad_scratch_root(monkeypatch, tmp_path, protected):
    monkeypatch.setattr(measure_e9, "ROOT", tmp_path)
    destination = tmp_path / "data" / protected / "forbidden"
    monkeypatch.setattr("sys.argv", ["measure_e9", "--dataset", "spotify_6w",
                                    "--output", str(destination), "--scratch-root", str(tmp_path)])
    with pytest.raises(SystemExit) as error:
        measure_e9.main()
    assert error.value.code == 2
    assert not destination.exists()


def test_size_cap_variant_matches_production_and_uncapped_stays_isolated(monkeypatch, tmp_path):
    # The historical uncapped comparison stays isolated from the R3 production cap.
    import hdbscan
    import umap

    seen = []

    class StubUMAP:
        def __init__(self, **kwargs):
            assert "precomputed_knn" in kwargs

        def fit_transform(self, emb):
            return emb

    class StubTree:
        # One root with point children only: nothing for the R6 cap guard to rescue.
        def to_numpy(self):
            rows = [(100, i, 1.0, 1) for i in range(100)]
            return np.array(rows, dtype=[("parent", np.intp), ("child", np.intp),
                                         ("lambda_val", float), ("child_size", np.intp)])

        def _select_clusters(self):
            return [100]

    class StubHDBSCAN:
        def __init__(self, **kwargs):
            seen.append(kwargs)

        def fit(self, emb):
            self.labels_ = np.zeros(len(emb), dtype=np.int64)
            self.condensed_tree_ = StubTree()
            return self

    monkeypatch.setattr(umap, "UMAP", StubUMAP)
    monkeypatch.setattr(hdbscan, "HDBSCAN", StubHDBSCAN)
    emb = np.random.default_rng(9).normal(size=(100, 12))  # Cap 10 >= the floor of 8.
    measure_e9.variant_round0(emb, Settings(), "precomputed_knn+size_cap", tmp_path)
    measure_e9.variant_round0(emb, Settings(), "precomputed_knn", tmp_path)
    measure_e9.variant_round0(emb, Settings(), "production", tmp_path)
    assert seen[0]["max_cluster_size"] == 10
    assert "max_cluster_size" not in seen[1]
    assert seen[2] == seen[0]


def test_consensus90d_requires_6w_cost_gate(tmp_path):
    output = tmp_path / "not_created"
    with pytest.raises(ValueError, match="consensus-cost-result"):
        measure_e9.measure_variant("spotify_90d", output, tmp_path, "consensus5")
    assert not output.exists()


@pytest.mark.slow
@pytest.mark.parametrize("variant", measure_e9.VARIANTS)
def test_e2_variant_diagnostic(planted_embeddings, tmp_path, variant):
    from time import perf_counter

    emb, truth = planted_embeddings
    settings = Settings()
    started = perf_counter()
    labels0 = measure_e9.variant_round0(emb, settings, variant, tmp_path)
    result = consolidate(emb, labels0, settings)
    themes = themes_for(emb, labels0, result)
    diagnostic = evaluate(truth, top_labels(themes, len(emb)))
    repeated0 = measure_e9.variant_round0(emb, settings, variant, tmp_path)
    repeated = themes_for(emb, repeated0, consolidate(emb, repeated0, settings))
    stable = [theme.model_dump() for theme in themes] == [theme.model_dump() for theme in repeated]
    payload = {"variant": variant, **diagnostic, "stable_ids": stable,
               "seconds_two_runs": perf_counter() - started}
    print("E2_VARIANT " + json.dumps(payload), flush=True)
    assert stable
    assert all(0 <= row["purity"] <= 1 for row in diagnostic["per_topic"])
    if variant in {"production", "precomputed_knn"}:
        assert diagnostic["recovered"] >= 7
