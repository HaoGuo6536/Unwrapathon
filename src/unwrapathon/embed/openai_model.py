"""Bounded OpenAI embedding requests; fixed identity includes dimensions and truncation."""

import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from unwrapathon.config import MISSING_OPENAI_KEY, load_env
from unwrapathon.log import get_logger, log_fallback

MODEL = "text-embedding-3-small"
DIMENSIONS = 384
MAX_INPUT_TOKENS = 8191
MAX_BATCH_TOKENS = 64000  # Below the API's 300k aggregate limit.
BATCH_SIZE = 256
CONCURRENCY = 16  # About 35 requests for a 9,000-text build: three rounds instead of nine.
ENCODING_SCHEME = "openai_v1_d384_cl100k_truncate8191"


class OpenAIEncoder:
    model_name = MODEL
    encoding_scheme = ENCODING_SCHEME
    dim = DIMENSIONS

    def __init__(self, *, batch_size=BATCH_SIZE, concurrency=CONCURRENCY, client=None,
                 tokenizer=None, offline=False):
        if not 1 <= batch_size <= 2048 or concurrency < 1:
            raise ValueError("batch_size must be 1..2048 and concurrency must be positive")
        self.batch_size = batch_size
        self.concurrency = concurrency
        self.client = client
        self.tokenizer = tokenizer
        self.offline = offline
        self.input_tokens = 0
        self.requests = 0
        self.truncated_inputs = 0

    def load(self):
        # Offline cache reads must not construct a client or download tokenizer data.
        if self.offline:
            return
        if self.client is None:
            load_env()
            if not os.environ.get("OPENAI_API_KEY"):
                raise RuntimeError(MISSING_OPENAI_KEY)
            import openai

            self.client = openai.OpenAI(timeout=60.0, max_retries=2)

    def _batches(self, texts):
        if self.tokenizer is None:
            import tiktoken

            self.tokenizer = tiktoken.get_encoding("cl100k_base")
        batch, tokens, truncated = [], 0, 0
        for text in texts:
            ids = self.tokenizer.encode_ordinary(text)
            if not ids:
                raise ValueError("OpenAI embeddings require nonempty text")
            truncated += len(ids) > MAX_INPUT_TOKENS
            ids = ids[:MAX_INPUT_TOKENS]
            if batch and (len(batch) >= self.batch_size or tokens + len(ids) > MAX_BATCH_TOKENS):
                yield batch
                batch, tokens = [], 0
            batch.append(ids)
            tokens += len(ids)
        self.truncated_inputs += truncated
        if truncated:
            log_fallback(get_logger(__name__), "embedding input",
                         f"truncated {truncated} texts to {MAX_INPUT_TOKENS} tokens")
        if batch:
            yield batch

    def _request(self, inputs):
        response = self.client.embeddings.create(
            model=MODEL, input=inputs, dimensions=DIMENSIONS, encoding_format="float",
        )
        if response.model != MODEL:
            raise ValueError("OpenAI returned a different embedding model")
        by_index = {row.index: row.embedding for row in response.data}
        if len(response.data) != len(inputs) or set(by_index) != set(range(len(inputs))):
            raise ValueError("OpenAI returned missing, duplicate or invalid row indices")
        vectors = np.asarray([by_index[i] for i in range(len(inputs))], dtype=np.float32)
        if vectors.shape != (len(inputs), DIMENSIONS) or not np.isfinite(vectors).all():
            raise ValueError("OpenAI returned invalid embedding dimensions or values")
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        if np.any(norms <= 1e-12):
            raise ValueError("OpenAI returned a zero embedding")
        return vectors / norms, response.usage.total_tokens

    def encode(self, texts):
        if not texts:
            return np.empty((0, DIMENSIONS), dtype=np.float32)
        if self.offline:
            raise RuntimeError("OpenAI embedding cache miss in offline mode; rebuild online first")
        self.load()
        # Materialize to reject invalid inputs before sending any requests.
        batches = list(self._batches(texts))
        rows = []
        with ThreadPoolExecutor(max_workers=self.concurrency) as pool:
            # map preserves batch order; each response is also ordered by its row index.
            for vectors, tokens in pool.map(self._request, batches):
                rows.append(vectors)
                self.input_tokens += tokens
                self.requests += 1
        return np.concatenate(rows)
