"""Lazy CPU sentence embeddings with a visible load-only fallback."""

import numpy as np

from unwrapathon.config import Settings
from unwrapathon.log import get_logger, log_fallback

ENCODING_SCHEME = "single_text_v1"


class Embedder:
    encoding_scheme = ENCODING_SCHEME

    def __init__(
        self, model_name: str | None = None,
        fallback: str | None = None, batch_size: int = 64,
    ) -> None:
        # An explicit model with fallback=None disables fallback (e.g. --embed-model);
        # only Embedder() with no model name picks up Settings().embed_fallback.
        if model_name is None:
            settings = Settings()
            model_name = settings.embed_model
            if fallback is None:
                fallback = settings.embed_fallback
        self.model_name = model_name
        self.fallback = fallback
        self.batch_size = batch_size
        self.dim = 384
        self._model = None

    def load(self) -> None:
        """Resolve the model and any load-only fallback without encoding text."""
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            try:
                model = SentenceTransformer(self.model_name, device="cpu")
            except Exception as error:
                if self.fallback is None or self.fallback == self.model_name:
                    raise
                log_fallback(get_logger(__name__), "embedding model",
                             f"{self.model_name} -> {self.fallback}: {error}")
                model = SentenceTransformer(self.fallback, device="cpu")
                self.model_name = self.fallback
            self._model = model
            self.dim = int(model.get_embedding_dimension())

    def encode(self, texts: list[str]) -> np.ndarray:
        self.load()
        if not texts:
            return np.empty((0, self.dim), dtype=np.float32)
        return np.asarray(self._model.encode(
            # batch_size stays accepted for compatibility, but cannot affect vectors.
            # Measured bitwise equal to separate encode([text]) calls; even exact
            # token-length buckets with larger batches failed that check.
            texts, batch_size=1, normalize_embeddings=True,
            convert_to_numpy=True, show_progress_bar=False,
        ), dtype=np.float32)
