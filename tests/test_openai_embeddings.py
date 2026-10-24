"""API encoder correctness and cache isolation without network access."""

import sys
from types import SimpleNamespace as NS

import numpy as np
import pytest

from unwrapathon.config import Settings, require_openai_key
from unwrapathon.embed.cache import EmbeddingCache
from unwrapathon.embed.model import Embedder
from unwrapathon.embed.openai_model import (
    DIMENSIONS,
    ENCODING_SCHEME,
    MAX_INPUT_TOKENS,
    MODEL,
    OpenAIEncoder,
)
from unwrapathon.log import drain_fallbacks


class Tokenizer:
    def encode_ordinary(self, text):
        return [ord(c) for c in text]


class Client:
    def __init__(self):
        self.embeddings = self
        self.calls = []

    def create(self, **kw):
        self.calls.append(kw)
        rows = []
        for i, ids in enumerate(kw["input"]):
            vector = np.zeros(DIMENSIONS)
            vector[0], vector[1] = 1, sum(ids)
            rows.append(NS(index=i, embedding=vector.tolist()))
        return NS(model=MODEL, data=rows[::-1], usage=NS(total_tokens=sum(map(len, kw["input"]))))


def encoder(**kw):
    return OpenAIEncoder(client=Client(), tokenizer=Tokenizer(), **kw)


def test_batching_preserves_order_and_normalizes():
    api = encoder(batch_size=2, concurrency=2)
    texts = ["review", "a", "different", "text", "last"]
    actual = api.encode(texts)
    expected = np.asarray([[1, sum(map(ord, text))] + [0]*382 for text in texts], dtype=np.float32)
    expected /= np.linalg.norm(expected, axis=1, keepdims=True)
    np.testing.assert_array_equal(actual, expected)
    assert api.requests == 3 and api.input_tokens == sum(map(len, texts))
    assert all(c["model"] == MODEL and c["dimensions"] == 384 for c in api.client.calls)


def test_token_limits_and_truncation_are_explicit():
    api = encoder()
    batches = list(api._batches(["a" * 9000] * 10))
    assert api.truncated_inputs == 10
    assert all(len(ids) == MAX_INPUT_TOKENS for b in batches for ids in b)
    assert all(sum(map(len, b)) <= 64000 and len(b) <= 256 for b in batches)


def test_invalid_input_sends_nothing_and_empty_list_is_valid():
    api = encoder()
    assert api.encode([]).shape == (0, 384)
    with pytest.raises(ValueError, match="nonempty"):
        api.encode(["valid", ""])
    assert api.client.calls == []


@pytest.mark.parametrize("kind", ["missing", "duplicate", "dimensions", "nonfinite", "zero", "model"])
def test_rejects_malformed_responses(kind):
    api = encoder()
    response = api.client.create(model=MODEL, input=[[1], [2]])
    if kind == "missing":
        response.data.pop()
    elif kind == "duplicate":
        response.data[0].index = response.data[1].index
    elif kind == "dimensions":
        response.data[0].embedding.pop()
    elif kind == "nonfinite":
        response.data[0].embedding[0] = float("nan")
    elif kind == "zero":
        response.data[0].embedding = [0] * 384
    else:
        response.model = "another-model"
    api.client.create = lambda **kw: response
    with pytest.raises(ValueError):
        api.encode(["a", "b"])


def test_api_failure_propagates_without_local_fallback(monkeypatch):
    embedder = Embedder()
    assert embedder.model_name == MODEL and embedder.fallback is None
    api = encoder()
    def failed(**kw):
        raise RuntimeError("quota exhausted")
    api.client.create = failed
    embedder._model = api
    with pytest.raises(RuntimeError, match="quota exhausted"):
        embedder.encode(["review"])
    assert embedder.model_name == MODEL


def test_cache_and_offline_misses(monkeypatch, tmp_path):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    api = encoder()
    cache = EmbeddingCache(MODEL, encoding_scheme=ENCODING_SCHEME)
    expected = cache.get_or_encode(["review", "review"], api)
    assert api.requests == 1
    offline = OpenAIEncoder(offline=True)
    reloaded = EmbeddingCache(MODEL, encoding_scheme=ENCODING_SCHEME)
    np.testing.assert_array_equal(reloaded.get_or_encode(["review", "review"], offline), expected)
    with pytest.raises(RuntimeError, match="offline"):
        reloaded.get_or_encode(["uncached"], offline)
    assert offline.client is None and offline.tokenizer is None
    assert cache.path != EmbeddingCache(MODEL).path
    assert cache.path != EmbeddingCache("BAAI/bge-small-en-v1.5").path


def test_huggingface_offline_flag_does_not_disable_openai(monkeypatch):
    # The hub sets this flag only to prevent local-weight downloads for /ask.
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    embedder = Embedder()
    embedder._model = encoder()
    assert embedder.encode(["question"]).shape == (1, 384)


def test_default_stage_cache_replay(monkeypatch, tmp_path):
    from pathlib import Path

    from unwrapathon.config import Settings
    from unwrapathon.embed import stage
    from unwrapathon.ingest.stage import run_stage as ingest

    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    api = encoder()
    def factory(**kw):
        embedder = Embedder(**kw)
        embedder._model = api
        return embedder
    monkeypatch.setattr(stage, "Embedder", factory)
    ingest("fixture", Settings(), [str(Path(__file__).parent / "fixtures/raw_sample.jsonl")])
    first = stage.run_stage("fixture", Settings())
    calls = api.requests
    cached = stage.run_stage("fixture", Settings(), offline=True)
    assert cached["model_used"] == MODEL and cached["encoding_scheme"] == ENCODING_SCHEME
    assert first["embedding_sha256"] == cached["embedding_sha256"]
    assert cached["new_vectors"] == 0 and api.requests == calls


def test_drift_readout_needs_a_detector_for_the_runs_space(tmp_path, caplog):
    import json

    from unwrapathon.temporal.drift_readout import load_readout

    # Without the OpenAI scheme recorded, no frozen detector matches; BGE's never stands in.
    (tmp_path / "embed_stats.json").write_text(json.dumps({"model_used": MODEL}))
    drifts, _ = load_readout(tmp_path, [NS(theme_id="theme")], {}, None)
    assert drifts == {"theme": None}
    assert "no E10 drift model" in caplog.text


@pytest.fixture
def keyless(monkeypatch, tmp_path):
    """No OPENAI_API_KEY (load_env never overrides it); yields loads of a fake local model."""
    loaded = []

    class Local:  # A fresh class per test, so the shared model registry never reuses it.
        def __init__(self, name, device):
            loaded.append(name)

        def get_embedding_dimension(self):
            return DIMENSIONS

        def encode(self, texts, **kwargs):
            rows = np.asarray([np.random.default_rng(sum(map(ord, t))).normal(size=DIMENSIONS)
                               for t in texts], dtype=np.float32)
            return rows / np.linalg.norm(rows, axis=1, keepdims=True)

    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    monkeypatch.setitem(sys.modules, "sentence_transformers", NS(SentenceTransformer=Local))
    drain_fallbacks()
    yield loaded
    drain_fallbacks()


def test_missing_key_stops_without_local_fallback(keyless):
    for embedder in (Embedder(), Embedder(MODEL, fallback=None)):
        with pytest.raises(RuntimeError, match="OPENAI_API_KEY is not set"):
            embedder.encode(["review"])
        assert embedder.model_name == MODEL
    assert keyless == [] and drain_fallbacks() == []
    # Cached replays of an OpenAI run need no key.
    offline = Embedder()
    offline.offline = True
    offline.load()
    assert offline.model_name == MODEL and offline._model.client is None


def test_missing_key_stage_writes_nothing(keyless):
    from pathlib import Path

    from unwrapathon.embed import stage
    from unwrapathon.ingest.stage import run_stage as ingest
    from unwrapathon.paths import processed_dir

    ingest("fixture", Settings(), [str(Path(__file__).parent / "fixtures/raw_sample.jsonl")])
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY is not set"):
        stage.run_stage("fixture", Settings())
    assert keyless == [] and not (processed_dir("fixture") / "embed_stats.json").exists()
    assert not EmbeddingCache("BAAI/bge-small-en-v1.5").directory.exists()


def test_require_openai_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    with pytest.raises(SystemExit, match="OPENAI_API_KEY is not set"):
        require_openai_key()
    monkeypatch.setenv("OPENAI_API_KEY", "test-only-key")
    require_openai_key()
