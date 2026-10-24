"""Canonical text-only encoding, source quantisation, and input fingerprints."""

import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from unwrapathon.config import Settings
from unwrapathon.embed.model import Embedder
from unwrapathon.embed.stage import embedding_sha256, round_embeddings
from unwrapathon.graph.knn import knn_graph


def test_encode_uses_canonical_batches():
    calls = []

    def encode(texts, **options):
        calls.append((list(texts), options))
        return np.asarray([[len(text)] + [0.0] * 383 for text in texts], dtype=np.float32)

    embedder = Embedder(model_name="BAAI/bge-small-en-v1.5", batch_size=128)
    embedder._model = SimpleNamespace(encode=encode)
    out = embedder.encode(["a different length", "b", "a"])
    # PLAN-020 D4: batches are formed in (length, text) order and results come back in input order.
    assert calls[0][0] == ["a", "b", "a different length"] and calls[0][1]["batch_size"] == 128
    assert out[:, 0].tolist() == [18, 1, 1]
    single = Embedder(model_name="BAAI/bge-small-en-v1.5", batch_size=1)
    single._model = SimpleNamespace(encode=encode)
    single.encode(["x", "yy"])
    assert calls[1] == (["x", "yy"], calls[1][1]) and calls[1][1]["batch_size"] == 1
    assert embedder.encoding_scheme == "single_text_v1"
    with pytest.raises(ValueError, match="batch_size"):
        Embedder(batch_size=0)


@pytest.mark.slow
@pytest.mark.parametrize("model_name", ["BAAI/bge-small-en-v1.5", Settings().embed_fallback])
def test_text_bytes_independent_of_order_and_close_to_single_passes(model_name):
    assert os.environ["HF_HUB_OFFLINE"] == "1"
    texts = ["Offline playback stops when the screen locks.", "Too many ads!",
             "I enjoy discovering music on my commute every morning.",
             "यह ऐप कई दिनों से ठीक से काम नहीं कर रहा है।"]
    embedder = Embedder(model_name=model_name, fallback=None, batch_size=1)
    alone = np.concatenate([embedder.encode([text]) for text in texts])
    for order in ([0, 1, 2, 3], [3, 1, 0, 2], [2, 0, 3, 1]):
        # One text at a time stays bitwise independent of order.
        assert embedder.encode([texts[index] for index in order]).tobytes() == alone[order].tobytes()
    embedder.batch_size = 16
    batched = embedder.encode(texts)
    for order in ([3, 1, 0, 2], [2, 0, 3, 1]):
        # A fixed set of texts forms the same batches in any input order.
        assert embedder.encode([texts[index] for index in order]).tobytes() == batched[order].tobytes()
    np.testing.assert_allclose(batched, alone, atol=1e-5)


def test_rounding_idempotent_and_not_renormalised():
    vectors = np.random.default_rng(42).normal(size=(100, 384)).astype(np.float32)
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    rounded = round_embeddings(vectors, Settings().embedding_grid)
    assert rounded.dtype == np.float32
    assert round_embeddings(rounded, Settings().embedding_grid).tobytes() == rounded.tobytes()
    assert np.any(np.linalg.norm(rounded, axis=1) != 1)
    np.testing.assert_allclose(rounded / 1e-4, np.rint(rounded / 1e-4), atol=2e-4)
    assert vectors.tobytes() != rounded.tobytes()


@pytest.mark.parametrize("grid", [0, -1, np.inf, np.nan])
def test_bad_rounding_grid(grid):
    with pytest.raises(ValueError, match="grid"):
        round_embeddings(np.ones((1, 2)), grid)


def test_embedding_fingerprint_tracks_only_matrix_and_ordered_ids():
    vectors = np.array([[0.1, 0.2], [0.3, 0.4]], dtype=np.float32)
    ids = ["a", "b"]
    expected = embedding_sha256(vectors, ids)
    assert len(expected) == 64
    assert embedding_sha256(vectors.copy(), list(ids)) == expected
    assert embedding_sha256(np.asfortranarray(vectors), ids) == expected
    assert embedding_sha256(vectors.astype(">f4"), ids) == expected
    altered = vectors.copy()
    altered[0, 0] = np.nextafter(altered[0, 0], np.float32(1))
    assert embedding_sha256(altered, ids) != expected
    assert embedding_sha256(vectors, ids[::-1]) != expected
    assert embedding_sha256(vectors[::-1], ids[::-1]) != expected
    assert embedding_sha256(vectors.reshape(1, 4), ["a\nb"]) != expected
    assert embedding_sha256(np.empty((0, 384), dtype=np.float32), []) == embedding_sha256(
        np.empty((0, 384), dtype=np.float32), [])
    with pytest.raises(ValueError, match="row-aligned"):
        embedding_sha256(vectors, ["a"])


def test_knn_normalises_source_rows_without_mutating_them():
    vectors = np.array([[10., 0.], [3., 4.], [0., 7.]], dtype=np.float32)
    original = vectors.copy()
    graph = knn_graph(vectors, k=2, min_sim=.1).toarray()
    assert graph[0, 1] == pytest.approx(.6)
    assert graph[1, 2] == pytest.approx(.8)
    assert graph[0, 2] == 0
    np.testing.assert_array_equal(vectors, original)


def e9_script():
    path = Path(__file__).resolve().parents[1] / "scripts/measure_e9.py"
    spec = importlib.util.spec_from_file_location("measure_e9", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_e9_cold_inputs_copy_no_embeddings_or_processed(tmp_path):
    script = e9_script()
    source, target = tmp_path / "source", tmp_path / "scratch"
    manifest_dir = source / "processed" / "sample"
    manifest_dir.mkdir(parents=True)
    raw = source / "raw" / "sample.jsonl"
    raw.parent.mkdir()
    raw.write_bytes(b"real raw cache bytes\n")
    (manifest_dir / "dataset.json").write_text(json.dumps({
        "raw_files": [str(raw)], "window_days": 42}), encoding="utf-8")
    (manifest_dir / "stale.npy").write_bytes(b"not copied")
    for name in ("labels", "gate", "embeddings"):
        cache = source / "cache" / name
        cache.mkdir(parents=True)
        (cache / "cache.bin").write_bytes(name.encode())
    paths, window = script.prepare_data("sample", target, source)
    assert window == 42 and len(paths) == 1
    assert Path(paths[0]).is_relative_to(target)
    assert Path(paths[0]).read_bytes() == raw.read_bytes()
    raw.write_bytes(b"source changed")
    assert Path(paths[0]).read_bytes() != raw.read_bytes()
    assert not (target / "cache" / "embeddings").exists()
    assert not (target / "processed").exists()
    for name in ("labels", "gate"):
        assert (target / "cache" / name / "cache.bin").read_bytes() == name.encode()
    with pytest.raises(FileExistsError):
        script.prepare_data("sample", target, source)


def test_e9_matching_is_one_to_one_and_counts_missing_themes():
    script = e9_script()
    reference = [set("abcd"), set("efgh")]
    assert script.matched_share(reference, reference[::-1]) == 1
    assert script.matched_share(reference, [set("abcd")]) == .5
    assert script.matched_share(reference, [set("abcdefgh")]) == 0
    assert script.matched_share(reference, []) == 0


def test_theme_stage_copies_and_checks_actual_source_hash(tmp_path, monkeypatch):
    from test_run_artifact import make_dataset

    from unwrapathon.themes import stage as themes_stage

    directory = make_dataset(tmp_path, monkeypatch)
    matrix = np.load(directory / "block_embeddings.npy", allow_pickle=False)
    ids = (directory / "block_ids.txt").read_text(encoding="utf-8").splitlines()
    stats_path = directory / "embed_stats.json"
    stats = json.loads(stats_path.read_text(encoding="utf-8"))
    digest = embedding_sha256(matrix, ids)
    stats["embedding_sha256"] = digest
    stats_path.write_text(json.dumps(stats), encoding="utf-8")
    monkeypatch.setattr(themes_stage, "cluster_round0", lambda emb, *a, **kw: np.zeros(len(emb), dtype=int))
    meta = themes_stage.run_stage("fixture", Settings(min_records=1))
    assert meta["embedding_sha256"] == digest
    assert json.loads((directory / "themes_meta.json").read_text(
        encoding="utf-8"))["embedding_sha256"] == digest
    np.save(directory / "block_embeddings.npy", matrix * 2)
    with pytest.raises(ValueError, match="embedding_sha256 mismatch"):
        themes_stage.run_stage("fixture", Settings(min_records=1))
