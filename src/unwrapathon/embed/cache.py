"""Exact-text, model-separated embedding cache with locked atomic persistence."""

import hashlib
import os
import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from zipfile import BadZipFile

import numpy as np

from unwrapathon.embed.model import ENCODING_SCHEME, Embedder
from unwrapathon.io import _replace, write_bytes_atomic
from unwrapathon.log import get_logger, log_fallback
from unwrapathon.paths import cache_dir

logger = get_logger(__name__)


def text_key(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class EmbeddingCache:
    def __init__(self, model_name: str, *, encoding_scheme: str = ENCODING_SCHEME) -> None:
        self.model_name = model_name
        if not encoding_scheme:
            raise ValueError("encoding_scheme must not be empty")
        self.encoding_scheme = encoding_scheme
        slug = re.sub(r"[^A-Za-z0-9._-]", "_", model_name)
        slug += "-" + hashlib.sha256(model_name.encode()).hexdigest()[:8]
        scheme_slug = re.sub(r"[^A-Za-z0-9._-]", "_", encoding_scheme)
        slug += "--" + scheme_slug + "-" + hashlib.sha256(encoding_scheme.encode()).hexdigest()[:8]
        self.directory = cache_dir("embeddings") / slug
        self.path = self.directory / "cache.npz"
        self.new_vectors = 0
        self.cache_hits = 0
        self.encode_seconds = 0.0
        self.rows: dict[str, np.ndarray] = {}
        if self.path.exists():
            with self._lock():
                self.rows = self._read()

    @contextmanager
    def _lock(self) -> Iterator[None]:
        self.directory.mkdir(parents=True, exist_ok=True)
        lock = self.directory / "cache.npz.lock"
        token = f"{os.getpid()}-{time.time_ns()}"
        deadline = time.monotonic() + 30
        while True:
            try:
                with lock.open("x", encoding="utf-8") as stream:
                    stream.write(token)
                break
            except (FileExistsError, PermissionError):
                # Windows reports a lock file that is mid-deletion as PermissionError.
                try:
                    if time.time() - lock.stat().st_mtime > 600:
                        # Renaming first means only one waiter can break a given stale lock.
                        stale = lock.with_name(f"{lock.name}.stale-{time.time_ns()}")
                        os.replace(lock, stale)
                        log_fallback(logger, "embedding cache", f"breaking stale lock: {lock}")
                        stale.unlink(missing_ok=True)
                        continue
                except FileNotFoundError:
                    continue
                except OSError:
                    pass
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Timed out waiting for embedding cache lock: {lock}") from None
                time.sleep(0.1)
        try:
            yield
        finally:
            # Only remove our own lock: a waiter may have broken it as stale and taken a new one.
            for _ in range(5):
                try:
                    if lock.read_text(encoding="utf-8") == token:
                        lock.unlink()
                    break
                except FileNotFoundError:
                    break
                except PermissionError:
                    time.sleep(0.1)

    def _read(self) -> dict[str, np.ndarray]:
        """Read and validate one generation; caller holds the cache lock."""
        if not self.path.exists():
            return {}
        try:
            with np.load(self.path, allow_pickle=False) as data:
                vectors, hashes = data["vectors"], data["hashes"]
            if (
                vectors.ndim != 2 or vectors.shape[1] == 0 or vectors.dtype != np.float32
                or not np.isfinite(vectors).all()
                or hashes.ndim != 1 or hashes.dtype != np.dtype("U64")
                or len(vectors) != len(hashes) or len(set(hashes)) != len(hashes)
                or any(re.fullmatch(r"[0-9a-f]{64}", key) is None for key in hashes)
            ):
                raise ValueError("invalid or misaligned vectors/hashes")
            return dict(zip(hashes.tolist(), vectors))
        except PermissionError:
            raise  # A file another process holds open is locked, not corrupt.
        except (OSError, ValueError, EOFError, KeyError, TypeError, BadZipFile) as error:
            backup = self.path.with_name(f"cache.npz.corrupt-{time.time_ns() / 1e9:.9f}")
            log_fallback(logger, "embedding cache", f"{self.path}: {error}; moving to {backup}")
            try:
                _replace(self.path, backup)
            except OSError as move_error:
                raise RuntimeError(
                    f"Corrupt embedding cache {self.path} could not be moved aside; "
                    "move it manually and rerun"
                ) from move_error
            return {}

    def has_all(self, keys: list[str]) -> bool:
        return all(key in self.rows for key in keys)

    def _use_model(self, model_name: str, encoding_scheme: str) -> None:
        if model_name != self.model_name or encoding_scheme != self.encoding_scheme:
            actual = EmbeddingCache(model_name, encoding_scheme=encoding_scheme)
            self.model_name = actual.model_name
            self.encoding_scheme = actual.encoding_scheme
            self.directory, self.path, self.rows = actual.directory, actual.path, actual.rows

    def _merge_write(self, additions: dict[str, np.ndarray]) -> None:
        with self._lock():
            # Keep validated in-memory hits if the disk generation became corrupt
            # since construction, while preferring any newer on-disk rows.
            rows = dict(self.rows)
            rows.update(self._read())
            rows.update(additions)
            matrix = np.stack(list(rows.values())).astype(np.float32)
            keys = list(rows)
            write_bytes_atomic(self.path, lambda stream: np.savez(
                stream, vectors=matrix, hashes=np.array(keys, dtype="U64"),
            ))
            self.rows = rows

    def get_or_encode(
        self, texts: list[str], embedder: Embedder, hashes: list[str] | None = None,
    ) -> np.ndarray:
        keys = hashes if hashes is not None else [text_key(text) for text in texts]
        if len(keys) != len(texts):
            raise ValueError("hashes and texts must be row-aligned")
        if any(re.fullmatch(r"[0-9a-f]{64}", key) is None for key in keys):
            raise ValueError("hashes must be sha256 hex digests")
        scheme = getattr(embedder, "encoding_scheme", ENCODING_SCHEME)
        self._use_model(embedder.model_name, scheme)
        if any(key not in self.rows for key in keys):
            # Loading may switch to fallback. Never mix model namespaces, and
            # re-check misses in that namespace before encoding any text.
            embedder.load()
            self._use_model(embedder.model_name, scheme)
        missing = {}
        for key, text in zip(keys, texts):
            if key not in self.rows and key not in missing:
                missing[key] = text
        self.cache_hits += len(keys) - len(missing)
        if missing:
            start = time.perf_counter()
            vectors = np.asarray(embedder.encode(list(missing.values())), dtype=np.float32)
            self.encode_seconds += time.perf_counter() - start
            if vectors.shape != (len(missing), embedder.dim) or not np.isfinite(vectors).all():
                raise ValueError("Encoder returned invalid embedding rows")
            self._merge_write(dict(zip(missing, vectors)))
            self.new_vectors += len(missing)
        if not keys:
            return np.empty((0, embedder.dim), dtype=np.float32)
        return np.stack([self.rows[key] for key in keys]).astype(np.float32)
