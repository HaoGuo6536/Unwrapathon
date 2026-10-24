"""Lazy OpenAI or local CPU embeddings, with explicit model-space identity."""

from threading import Lock

import numpy as np

from unwrapathon.config import Settings
from unwrapathon.embed.openai_model import BATCH_SIZE as OPENAI_BATCH_SIZE
from unwrapathon.embed.openai_model import MODEL as OPENAI_MODEL, OpenAIEncoder
from unwrapathon.log import get_logger, log_fallback

# The cache namespace. PLAN-020 D4 batches new texts (below), whose vectors differ from
# single-text passes by at most a few 1e-7; existing cached vectors stay valid and reused.
ENCODING_SCHEME = "single_text_v1"
# Measured fastest on a 16-thread laptop CPU (2026-10-24): 92 texts/s against 55 one at a time.
BATCH_SIZE = 16
# One loaded model per class, name and fallback, shared by every Embedder in a process
# (the warm build worker loads it once; embed, group and the rehearsal reuse it).
_LOADED: dict[tuple, tuple[object, str, str | None]] = {}
_LOCK = Lock()


class Embedder:
    encoding_scheme = ENCODING_SCHEME

    def __init__(
        self, model_name: str | None = None,
        fallback: str | None = None, batch_size: int = BATCH_SIZE,
    ) -> None:
        # An explicit model with fallback=None disables fallback (e.g. --embed-model);
        # only Embedder() with no model name picks up Settings().embed_fallback.
        if model_name is None:
            settings = Settings()
            model_name = settings.embed_model
            if fallback is None:
                fallback = settings.embed_fallback
        if batch_size < 1:
            raise ValueError("batch_size must be positive")
        self.model_name = model_name
        self.fallback = fallback
        self.batch_size = batch_size
        self.dim = 384
        self._model = None
        self.offline = False
        if model_name == OPENAI_MODEL:
            self.fallback = None  # API errors must never switch vector spaces.
            self.encoding_scheme = OpenAIEncoder.encoding_scheme
            self.batch_size = OPENAI_BATCH_SIZE

    def load(self) -> None:
        """Resolve the model and any load-only fallback without encoding text."""
        if self.model_name == OPENAI_MODEL:
            if self._model is None:
                self._model = OpenAIEncoder(offline=self.offline)
            self._model.offline = self.offline
            self._model.load()
            return
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            key = (id(SentenceTransformer), self.model_name, self.fallback)
            with _LOCK:
                if key not in _LOADED:
                    try:
                        model, name, reason = (SentenceTransformer(self.model_name, device="cpu"),
                                               self.model_name, None)
                    except Exception as error:
                        if self.fallback is None or self.fallback == self.model_name:
                            raise
                        model, name = SentenceTransformer(self.fallback, device="cpu"), self.fallback
                        reason = f"{self.model_name} -> {self.fallback}: {error}"
                    _LOADED[key] = model, name, reason
                    if reason is None:
                        # A clean primary load also serves fallback-free requests for it (group, rehearsal).
                        _LOADED.setdefault((key[0], name, None), (model, name, None))
                self._model, name, reason = _LOADED[key]
            if reason is not None:
                # Every stage served a shared fallback model reports it, not only the first.
                log_fallback(get_logger(__name__), "embedding model", reason)
            self.model_name = name
            self.dim = int(self._model.get_embedding_dimension())

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts and self.model_name == OPENAI_MODEL:
            return np.empty((0, self.dim), dtype=np.float32)
        self.load()
        if self.model_name == OPENAI_MODEL:
            return self._model.encode(texts)
        if not texts:
            return np.empty((0, self.dim), dtype=np.float32)
        if self.batch_size == 1:
            # Bitwise equal to separate encode([text]) calls.
            return np.asarray(self._model.encode(
                texts, batch_size=1, normalize_embeddings=True,
                convert_to_numpy=True, show_progress_bar=False,
            ), dtype=np.float32)
        # Canonical batches: order by length, then text, so a given set of texts always
        # forms the same batches, whatever order the caller lists them in.
        order = sorted(range(len(texts)), key=lambda index: (len(texts[index]), texts[index]))
        encoded = np.asarray(self._model.encode(
            [texts[index] for index in order], batch_size=self.batch_size,
            normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False,
        ), dtype=np.float32)
        result = np.empty_like(encoded)
        result[order] = encoded
        return result
