"""Fake-backed cache/stage contracts plus offline real-model acceptance."""

import hashlib
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar

import numpy as np
import pytest

from unwrapathon.config import Settings as PipelineSettings
from unwrapathon.contracts import EvidenceRecord
from unwrapathon.embed import stage
from unwrapathon.embed.cache import EmbeddingCache
from unwrapathon.embed.model import ENCODING_SCHEME, Embedder
from unwrapathon.embed.stage import round_embeddings
from unwrapathon.ingest.stage import run_stage as ingest_stage
from unwrapathon.io import read_jsonl, write_bytes_atomic
from unwrapathon.log import drain_fallbacks
from unwrapathon.paths import cache_dir, processed_dir

FIXTURE = Path(__file__).parent / "fixtures" / "raw_sample.jsonl"


def Settings(**kwargs):
    """Historical local encoder/cache contracts; OpenAI defaults have separate tests."""
    return PipelineSettings(**{"embed_model": "BAAI/bge-small-en-v1.5", **kwargs})


class FakeEmbedder:
    dim = 384
    encoded: ClassVar[list[str]] = []

    def __init__(self, model_name="fake/model", fallback=None, batch_size=64):
        self.model_name = model_name

    def load(self):
        pass

    def encode(self, texts):
        self.encoded.extend(texts)
        rows = []
        for text in texts:
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
            vector = np.random.default_rng(int(digest[:16], 16)).normal(size=self.dim)
            rows.append(vector / np.linalg.norm(vector))
        return np.asarray(rows, dtype=np.float32).reshape((-1, self.dim))


@pytest.fixture(autouse=True)
def isolated_data(monkeypatch, tmp_path):
    monkeypatch.setattr("unwrapathon.embed.model.Settings", Settings)
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    FakeEmbedder.encoded = []
    drain_fallbacks()
    yield
    drain_fallbacks()


@pytest.fixture
def fake_stage(monkeypatch):
    monkeypatch.setattr(stage, "Embedder", FakeEmbedder)
    ingest_stage("sample", Settings(), [str(FIXTURE)])
    return processed_dir("sample")


def test_second_run_zero_encodes(fake_stage):
    first = stage.run_stage("sample", Settings())
    encoded = list(FakeEmbedder.encoded)
    second = stage.run_stage("sample", Settings())
    assert first["new_vectors"] == len(set(encoded)) > 0
    assert second["new_vectors"] == 0
    assert FakeEmbedder.encoded == encoded
    assert second["cache_hits"] == second["n_blocks"] + second["n_records"]
    assert first["blocks_per_s"] > 0 and second["blocks_per_s"] is None
    assert json.loads((fake_stage / "embed_stats.json").read_text(encoding="utf-8")) == second
    assert set(second) == {"model_used", "dim", "n_blocks", "n_records", "new_vectors", "cache_hits",
                           "blocks_per_s", "near_duplicates", "knn_edges", "mean_degree",
                           "isolated_blocks", "fallbacks", "encoding_scheme", "embedding_grid",
                           "embedding_sha256", "batch_size"}


def test_single_block_record_shares_vector(fake_stage):
    records = read_jsonl(fake_stage / "records.jsonl", EvidenceRecord)
    stats = stage.run_stage("sample", Settings())
    block_emb = np.load(fake_stage / "block_embeddings.npy")
    record_emb = np.load(fake_stage / "record_embeddings.npy")
    assert block_emb.dtype == record_emb.dtype == np.float32
    assert (fake_stage / "record_ids.txt").read_text(encoding="utf-8").splitlines() == [r.record_id for r in records]
    assert (fake_stage / "block_ids.txt").read_text(encoding="utf-8").splitlines() == [b.block_id for r in records for b in r.blocks]
    offset = 0
    for index, record in enumerate(records):
        if len(record.blocks) == 1:
            np.testing.assert_array_equal(record_emb[index], block_emb[offset])
            assert FakeEmbedder.encoded.count(record.content) == 1
        offset += len(record.blocks)
    assert stats["new_vectors"] == len(set(FakeEmbedder.encoded))
    expected = round_embeddings(FakeEmbedder().encode([r.content for r in records]), Settings().embedding_grid)
    np.testing.assert_array_equal(record_emb, expected)


def test_blocks_per_s_counts_only_new_blocks(fake_stage, monkeypatch):
    import unwrapathon.embed.cache as cache_module

    records = read_jsonl(fake_stage / "records.jsonl", EvidenceRecord)
    block_texts = {block.text for record in records for block in record.blocks}
    ticks = iter([10.0, 12.0, 20.0, 23.0])
    monkeypatch.setattr(cache_module.time, "perf_counter", lambda: next(ticks))
    stats = stage.run_stage("sample", Settings())
    assert stats["blocks_per_s"] == len(block_texts) / 2.0
    assert stats["new_vectors"] > len(block_texts)  # long-record vectors are extra


def test_model_slug_windows_safe():
    name = "vendor/model:revision"
    cache = EmbeddingCache(name)
    assert cache.directory.name == ("vendor_model_revision-" + hashlib.sha256(name.encode()).hexdigest()[:8]
                                    + "--" + ENCODING_SCHEME + "-"
                                    + hashlib.sha256(ENCODING_SCHEME.encode()).hexdigest()[:8])
    assert "/" not in cache.directory.name and ":" not in cache.directory.name


def test_model_slugs_do_not_collide():
    assert EmbeddingCache("a/b").directory != EmbeddingCache("a__b").directory


def test_encoding_schemes_and_legacy_cache_never_mix():
    embedder = FakeEmbedder()
    model = embedder.model_name
    legacy = cache_dir("embeddings") / ("fake_model-" + hashlib.sha256(model.encode()).hexdigest()[:8])
    legacy.mkdir(parents=True)
    (legacy / "cache.npz").write_bytes(b"legacy must stay untouched")
    canonical = EmbeddingCache(model)
    canonical.get_or_encode(["alpha"], embedder)
    assert canonical.new_vectors == 1
    assert (legacy / "cache.npz").read_bytes() == b"legacy must stay untouched"
    embedder.encoding_scheme = "other/scheme"
    other = EmbeddingCache(model, encoding_scheme=embedder.encoding_scheme)
    other.get_or_encode(["alpha"], embedder)
    assert other.new_vectors == 1 and other.directory != canonical.directory
    assert other.directory != EmbeddingCache(model, encoding_scheme="other_scheme").directory
    # A reused object must switch schemes before trusting a warm hit.
    canonical.get_or_encode(["alpha"], embedder)
    assert canonical.directory == other.directory
    assert canonical.encoding_scheme == embedder.encoding_scheme


def test_cache_reopen_order_and_model_separation():
    embedder = FakeEmbedder()
    cache = EmbeddingCache(embedder.model_name)
    first = cache.get_or_encode(["alpha", "beta", "alpha"], embedder)
    assert cache.new_vectors == 2 and cache.cache_hits == 1
    reopened = EmbeddingCache(embedder.model_name)
    second = reopened.get_or_encode(["beta", "alpha"], embedder)
    np.testing.assert_array_equal(first[[1, 0]], second)
    assert reopened.new_vectors == 0 and reopened.cache_hits == 2
    other = FakeEmbedder(model_name="other/model")
    separated = EmbeddingCache(other.model_name)
    separated.get_or_encode(["alpha"], other)
    assert separated.new_vectors == 1 and separated.directory != cache.directory
    with np.load(cache.path, allow_pickle=False) as data:
        assert data["hashes"].dtype == np.dtype("U64")
        assert data["hashes"].tolist() == [
            hashlib.sha256(text.encode("utf-8")).hexdigest() for text in ("alpha", "beta")
        ]
        np.testing.assert_array_equal(data["vectors"], first[:2])
    assert list(cache.directory.iterdir()) == [cache.path]
    assert not list(cache.directory.glob("*.tmp"))


def test_atomic_write_failure_preserves_target(tmp_path):
    target = tmp_path / "cache.npz"
    target.write_bytes(b"old")

    def fail(stream):
        stream.write(b"partial")
        raise OSError("simulated write failure")

    with pytest.raises(OSError, match="simulated"):
        write_bytes_atomic(target, fail)
    assert target.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [target]


def test_crash_before_replace_preserves_usable_cache(monkeypatch):
    from unwrapathon import io

    embedder = FakeEmbedder()
    cache = EmbeddingCache(embedder.model_name)
    expected = cache.get_or_encode(["alpha"], embedder)
    before = cache.path.read_bytes()

    def crash(source, target):
        with np.load(source, allow_pickle=False) as data:
            assert len(data["vectors"]) == len(data["hashes"]) == 2
        raise OSError("crash before replace")

    with monkeypatch.context() as patch:
        patch.setattr(io, "_replace", crash)
        with pytest.raises(OSError, match="crash before replace"):
            cache.get_or_encode(["beta"], embedder)
    assert cache.path.read_bytes() == before
    reopened = EmbeddingCache(embedder.model_name)
    np.testing.assert_array_equal(reopened.get_or_encode(["alpha"], embedder), expected)
    assert reopened.new_vectors == 0
    assert list(cache.directory.iterdir()) == [cache.path]


def test_transient_replace_permission_error_is_retried(monkeypatch):
    from unwrapathon import io

    replace = io.os.replace
    calls, sleeps = [], []

    def transient(source, target):
        calls.append((source, target))
        if len(calls) == 1:
            raise PermissionError("target temporarily open")
        replace(source, target)

    monkeypatch.setattr(io.os, "replace", transient)
    monkeypatch.setattr(io.time, "sleep", sleeps.append)
    embedder = FakeEmbedder()
    cache = EmbeddingCache(embedder.model_name)
    expected = cache.get_or_encode(["alpha"], embedder)
    assert len(calls) == 2 and sleeps == [0.1]
    np.testing.assert_array_equal(
        EmbeddingCache(embedder.model_name).get_or_encode(["alpha"], embedder), expected,
    )
    assert list(cache.directory.iterdir()) == [cache.path]


@pytest.mark.parametrize("damage", [
    "garbage", "length", "vector_shape", "vector_dtype", "nonfinite",
    "hash_shape", "hash_dtype", "bad_hash", "duplicate_hash", "object", "missing",
])
def test_corrupt_cache_is_quarantined_and_run_continues(damage, caplog):
    embedder = FakeEmbedder()
    cache = EmbeddingCache(embedder.model_name)
    cache.directory.mkdir(parents=True)
    vectors = np.ones((2, embedder.dim), dtype=np.float32)
    hashes = np.array([hashlib.sha256(text.encode()).hexdigest() for text in ("a", "b")], dtype="U64")
    if damage == "length":
        hashes = hashes[:1]
    elif damage == "vector_shape":
        vectors = vectors.ravel()
    elif damage == "vector_dtype":
        vectors = vectors.astype(np.float64)
    elif damage == "nonfinite":
        vectors[0, 0] = np.nan
    elif damage == "hash_shape":
        hashes = hashes.reshape(2, 1)
    elif damage == "hash_dtype":
        hashes = hashes.astype("S64")
    elif damage == "bad_hash":
        hashes[0] = "not-a-digest"
    elif damage == "duplicate_hash":
        hashes[1] = hashes[0]
    elif damage == "object":
        vectors = vectors.astype(object)
    if damage == "garbage":
        cache.path.write_bytes(b"not an npz")
    elif damage == "missing":
        np.savez(cache.path, vectors=vectors)
    else:
        np.savez(cache.path, vectors=vectors, hashes=hashes)
    broken = cache.path.read_bytes()
    reopened = EmbeddingCache(embedder.model_name)
    assert reopened.rows == {} and not cache.path.exists()
    backups = list(cache.directory.glob("cache.npz.corrupt-*"))
    assert len(backups) == 1 and backups[0].read_bytes() == broken
    assert "FALLBACK: embedding cache" in caplog.text
    vectors = reopened.get_or_encode(["fresh"], embedder)
    assert vectors.shape == (1, embedder.dim) and reopened.new_vectors == 1
    assert len(EmbeddingCache(embedder.model_name).rows) == 1


def test_sequential_writers_merge_stale_snapshots():
    embedder = FakeEmbedder()
    first = EmbeddingCache(embedder.model_name)
    second = EmbeddingCache(embedder.model_name)
    alpha = first.get_or_encode(["alpha"], embedder)
    beta = second.get_or_encode(["beta"], embedder)
    gamma = first.get_or_encode(["gamma"], embedder)
    reopened = EmbeddingCache(embedder.model_name)
    np.testing.assert_array_equal(
        reopened.get_or_encode(["alpha", "beta", "gamma"], embedder),
        np.concatenate([alpha, beta, gamma]),
    )
    assert reopened.new_vectors == 0 and reopened.cache_hits == 3


def test_corruption_during_run_preserves_in_memory_hits(caplog):
    embedder = FakeEmbedder()
    cache = EmbeddingCache(embedder.model_name)
    alpha = cache.get_or_encode(["alpha"], embedder)
    cache.path.write_bytes(b"corrupted after initial read")
    combined = cache.get_or_encode(["alpha", "beta"], embedder)
    np.testing.assert_array_equal(combined[:1], alpha)
    assert combined.shape == (2, embedder.dim)
    assert len(EmbeddingCache(embedder.model_name).rows) == 2
    assert len(list(cache.directory.glob("cache.npz.corrupt-*"))) == 1
    assert "FALLBACK: embedding cache" in caplog.text


def test_stale_cache_lock_is_broken_with_fallback(caplog):
    embedder = FakeEmbedder()
    cache = EmbeddingCache(embedder.model_name)
    cache.directory.mkdir(parents=True)
    lock = cache.directory / "cache.npz.lock"
    lock.touch()
    os.utime(lock, (1, 1))
    cache.get_or_encode(["alpha"], embedder)
    assert not lock.exists()
    assert "FALLBACK: embedding cache: breaking stale lock" in caplog.text


def test_cache_lock_waits_for_owner(monkeypatch):
    import unwrapathon.embed.cache as cache_module

    embedder = FakeEmbedder()
    cache = EmbeddingCache(embedder.model_name)
    cache.directory.mkdir(parents=True)
    lock = cache.directory / "cache.npz.lock"
    lock.touch()
    sleeps = []

    def release(seconds):
        sleeps.append(seconds)
        assert not cache.path.exists()
        lock.unlink()

    monkeypatch.setattr(cache_module.time, "sleep", release)
    cache.get_or_encode(["alpha"], embedder)
    assert sleeps == [0.1] and not lock.exists()


def test_cache_lock_timeout_does_not_remove_live_lock(monkeypatch):
    import unwrapathon.embed.cache as cache_module

    embedder = FakeEmbedder()
    cache = EmbeddingCache(embedder.model_name)
    cache.directory.mkdir(parents=True)
    lock = cache.directory / "cache.npz.lock"
    lock.touch()
    ticks = iter([0.0, 30.0])
    monkeypatch.setattr(cache_module.time, "monotonic", lambda: next(ticks))
    with pytest.raises(TimeoutError, match="cache lock"):
        cache.get_or_encode(["alpha"], embedder)
    assert lock.exists() and not cache.path.exists()


def test_fully_cached_stage_does_not_load_model(fake_stage, monkeypatch):
    expected = stage.run_stage("sample", Settings())

    class UnavailableEmbedder(FakeEmbedder):
        def load(self):
            raise AssertionError("warm run must not load the model")

        def encode(self, texts):
            raise AssertionError("warm run must not encode")

    monkeypatch.setattr(stage, "Embedder", UnavailableEmbedder)
    stats = stage.run_stage("sample", Settings())
    assert stats["new_vectors"] == 0
    assert stats["model_used"] == expected["model_used"] == Settings().embed_model


def test_model_defaults_resolved_at_construction(monkeypatch):
    import unwrapathon.embed.model as model_module

    calls = []

    def settings():
        calls.append(True)
        return SimpleNamespace(embed_model="runtime/model", embed_fallback="runtime/fallback")

    monkeypatch.setattr(model_module, "Settings", settings)
    assert Embedder.__init__.__defaults__[:2] == (None, None)
    embedder = Embedder()
    assert len(calls) == 1
    assert embedder.model_name == "runtime/model" and embedder.fallback == "runtime/fallback"
    assert Embedder(model_name="forced/model", fallback=None).fallback is None


def test_lazy_model_load_and_encode_options(monkeypatch):
    loaded, options = [], []

    class Model:
        def __init__(self, name, device):
            loaded.append((name, device))

        def get_embedding_dimension(self):
            return 384

        def encode(self, texts, **kwargs):
            options.append(kwargs)
            return np.ones((len(texts), 384), dtype=np.float64)

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=Model))
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    embedder = Embedder(batch_size=12)
    assert loaded == []
    assert embedder.encode(["text"]).dtype == np.float32
    assert loaded == [(Settings().embed_model, "cpu")]
    assert embedder.encode([]).shape == (0, 384) and len(loaded) == 1
    assert options == [{"batch_size": 12, "normalize_embeddings": True,
                        "convert_to_numpy": True, "show_progress_bar": False}]
    import os
    assert "HF_HUB_OFFLINE" not in os.environ


def test_fallback_namespace_and_stage_signal(monkeypatch, caplog):
    class Model:
        def __init__(self, name, device):
            if name == Settings().embed_model:
                raise OSError("default unavailable")
            self.fake = FakeEmbedder(name)

        def get_embedding_dimension(self):
            return 384

        def encode(self, texts, **kwargs):
            return self.fake.encode(texts)

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=Model))
    ingest_stage("sample", Settings(), [str(FIXTURE)])
    fallback = Settings().embed_fallback
    # A pre-existing fallback namespace must be reused, not re-encoded under default.
    cache = EmbeddingCache(fallback)
    cache.get_or_encode(["already cached"], FakeEmbedder(fallback))
    embedder = Embedder()
    default_cache = EmbeddingCache(embedder.model_name)
    default_cache.get_or_encode(["already cached"], embedder)
    assert default_cache.model_name == fallback and default_cache.new_vectors == 0
    drain_fallbacks()
    stats = stage.run_stage("sample", Settings())
    assert stats["model_used"] == fallback and stats["fallbacks"]
    assert "FALLBACK: embedding model" in caplog.text
    assert EmbeddingCache(fallback).rows
    assert not EmbeddingCache(Settings().embed_model).directory.exists()
    second = stage.run_stage("sample", Settings())
    assert second["new_vectors"] == 0 and second["model_used"] == fallback


def test_no_fallback_for_encode_exception(monkeypatch):
    calls = []

    class BrokenModel:
        def __init__(self, name, device):
            calls.append(name)

        def get_embedding_dimension(self):
            return 384

        def encode(self, *args, **kwargs):
            raise RuntimeError("encoding failed")

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=BrokenModel))
    with pytest.raises(RuntimeError, match="encoding failed"):
        Embedder().encode(["text"])
    assert calls == [Settings().embed_model] and drain_fallbacks() == []


def test_forced_model_disables_fallback(fake_stage, monkeypatch):
    calls = []

    def factory(**kwargs):
        calls.append(kwargs)
        return FakeEmbedder(**kwargs)

    monkeypatch.setattr(stage, "Embedder", factory)
    stats = stage.run_stage("sample", Settings(), embed_model="forced/model")
    assert calls == [{"model_name": "forced/model", "fallback": None}]
    assert stats["model_used"] == "forced/model"


def test_records_byte_preservation(fake_stage, monkeypatch):
    path = fake_stage / "records.jsonl"
    original = path.read_bytes()
    # Deliberately noncanonical whitespace, unknown fields, nested misleading keys,
    # CRLF and a blank line must all survive.
    objects = [json.loads(line) for line in original.splitlines()]
    objects[0]["future"] = {"near_duplicate_of": "untouched", "number": 1.25}
    data = b"\r\n".join(json.dumps(obj, ensure_ascii=True, separators=(",", " : ")).encode()
                         for obj in objects) + b"\r\n\r\n"
    data = data.replace(b'"near_duplicate_of" : null', b'"near_duplicate_of" : "stale"')
    path.write_bytes(data)
    stage.run_stage("sample", Settings())
    expected = data.replace(b'"near_duplicate_of" : "stale"', b'"near_duplicate_of" : null')
    assert path.read_bytes() == expected
    path.write_bytes(expected.rstrip(b"\r\n"))
    stage.run_stage("sample", Settings())
    assert path.read_bytes() == expected.rstrip(b"\r\n")
    # Missing optional field is inserted without changing any pre-existing bytes.
    line = b'{"record_id":"r", "nested":{"near_duplicate_of":"nested"}}'
    assert stage._set_near_duplicate(line, "root") == line[:-1] + b', "near_duplicate_of": "root"}'


def test_unchanged_records_are_not_rewritten(fake_stage, monkeypatch):
    stage.run_stage("sample", Settings())
    original = stage.write_bytes_atomic
    writes = []

    def checked_writer(path, write):
        writes.append(Path(path).name)
        assert Path(path).name != "records.jsonl"
        original(path, write)

    monkeypatch.setattr(stage, "write_bytes_atomic", checked_writer)
    stage.run_stage("sample", Settings())
    assert set(writes) == {"block_embeddings.npy", "block_ids.txt", "record_embeddings.npy", "record_ids.txt"}


def test_reingest_after_embed_stays_stable(fake_stage):
    stage.run_stage("sample", Settings())
    before = (fake_stage / "records.jsonl").read_bytes()
    assert ingest_stage("sample", Settings(), [str(FIXTURE)])["new_records"] == 0
    assert (fake_stage / "records.jsonl").read_bytes() == before


def test_empty_stage(monkeypatch):
    monkeypatch.setattr(stage, "Embedder", FakeEmbedder)
    directory = processed_dir("empty")
    directory.mkdir(parents=True)
    (directory / "records.jsonl").write_bytes(b"")
    stats = stage.run_stage("empty", Settings())
    assert stats["n_blocks"] == stats["n_records"] == stats["knn_edges"] == stats["new_vectors"] == 0
    assert stats["blocks_per_s"] is None and stats["mean_degree"] == 0
    assert np.load(directory / "block_embeddings.npy").shape == (0, 384)
    assert (directory / "block_ids.txt").read_bytes() == b""


def test_cli_arguments(fake_stage, monkeypatch, capsys):
    from unwrapathon.embed.__main__ import main

    monkeypatch.setattr(sys, "argv", ["unwrapathon.embed", "--dataset", "sample", "--embed-model", "fake/model"])
    main()
    assert json.loads(capsys.readouterr().out)["model_used"] == "fake/model"


@pytest.mark.slow
@pytest.mark.parametrize("model_name", [Settings().embed_model, Settings().embed_fallback])
def test_real_model_dim_and_norm(model_name):
    assert os.environ["HF_HUB_OFFLINE"] == "1"
    embedder = Embedder(model_name=model_name, fallback=None)
    vectors = embedder.encode(["The app freezes when I open my saved playlist.", "Offline playback works well."])
    assert embedder.model_name == model_name and embedder.dim == 384
    assert vectors.shape == (2, 384) and vectors.dtype == np.float32
    np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-5)


def test_one_model_per_run_when_default_fails_mid_cache(monkeypatch):
    # Blocks cached under the default, records missing, default load fails: every output
    # must come from the fallback, and model_used must name it.
    def seeded(name, texts):
        rows = []
        for text in texts:
            digest = hashlib.sha256(f"{name}|{text}".encode()).hexdigest()
            vector = np.random.default_rng(int(digest[:16], 16)).normal(size=384)
            rows.append(vector / np.linalg.norm(vector))
        return np.asarray(rows, dtype=np.float32).reshape((-1, 384))

    class Model:
        def __init__(self, name, device):
            if name == Settings().embed_model:
                raise OSError("default unavailable")
            self.name = name

        def get_embedding_dimension(self):
            return 384

        def encode(self, texts, **kwargs):
            return seeded(self.name, texts)

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=Model))
    ingest_stage("sample", Settings(), [str(FIXTURE)])
    records = read_jsonl(processed_dir("sample") / "records.jsonl", EvidenceRecord)
    block_texts = [block.text for record in records for block in record.blocks]
    default = Settings().embed_model

    class DefaultOnly(FakeEmbedder):
        def encode(self, texts):
            return seeded(default, texts)

    EmbeddingCache(default).get_or_encode(block_texts, DefaultOnly(default))
    assert not EmbeddingCache(default).has_all([record.content_hash for record in records])
    stats = stage.run_stage("sample", Settings())
    fallback = Settings().embed_fallback
    assert stats["model_used"] == fallback and stats["dim"] == 384
    blocks = np.load(processed_dir("sample") / "block_embeddings.npy")
    np.testing.assert_array_equal(blocks, round_embeddings(seeded(fallback, block_texts), Settings().embedding_grid))


def test_stale_lock_break_keeps_new_owner_lock():
    import unwrapathon.embed.cache as cache_module

    embedder = FakeEmbedder()
    cache = EmbeddingCache(embedder.model_name)
    lock = cache.directory / "cache.npz.lock"
    with cache._lock():
        # Simulate a waiter that broke this lock as stale and took its own.
        lock.write_text("someone-else", encoding="utf-8")
    assert lock.read_text(encoding="utf-8") == "someone-else"
    lock.unlink()
    assert cache_module.text_key("a") == hashlib.sha256(b"a").hexdigest()


def test_lock_acquire_treats_permission_error_as_busy(monkeypatch):
    import pathlib

    import unwrapathon.embed.cache as cache_module

    embedder = FakeEmbedder()
    cache = EmbeddingCache(embedder.model_name)
    cache.directory.mkdir(parents=True, exist_ok=True)
    real_open = pathlib.Path.open
    calls = []

    def flaky_open(self, mode="r", *args, **kwargs):
        if self.name == "cache.npz.lock" and mode == "x" and not calls:
            calls.append(mode)
            raise PermissionError("pending delete")
        return real_open(self, mode, *args, **kwargs)

    monkeypatch.setattr(pathlib.Path, "open", flaky_open)
    monkeypatch.setattr(cache_module.time, "sleep", lambda seconds: None)
    cache.get_or_encode(["alpha"], embedder)
    assert calls == ["x"] and cache.path.exists()


def test_locked_cache_file_is_not_quarantined(monkeypatch):
    embedder = FakeEmbedder()
    EmbeddingCache(embedder.model_name).get_or_encode(["alpha"], embedder)

    def locked(*args, **kwargs):
        raise PermissionError("held open by a scanner")

    monkeypatch.setattr(np, "load", locked)
    with pytest.raises(PermissionError):
        EmbeddingCache(embedder.model_name)
    assert not list(cache_dir("embeddings").rglob("*.corrupt-*"))


def test_unmovable_corrupt_cache_raises_clear_error(monkeypatch):
    import unwrapathon.embed.cache as cache_module

    embedder = FakeEmbedder()
    cache = EmbeddingCache(embedder.model_name)
    cache.directory.mkdir(parents=True, exist_ok=True)
    cache.path.write_bytes(b"not a zip")

    def stuck(source, target, attempts=5):
        raise PermissionError("in use")

    monkeypatch.setattr(cache_module, "_replace", stuck)
    with pytest.raises(RuntimeError, match="could not be moved aside"):
        EmbeddingCache(embedder.model_name)
    assert not (cache.directory / "cache.npz.lock").exists()
