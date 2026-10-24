"""Embed records and blocks, mark near-duplicates, and export the block graph."""

import hashlib
import json
from pathlib import Path

import numpy as np

from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord
from unwrapathon.embed.cache import EmbeddingCache, text_key
from unwrapathon.embed.model import ENCODING_SCHEME, Embedder
from unwrapathon.graph.export import save_graph
from unwrapathon.graph.knn import knn_graph
from unwrapathon.ingest.near_dupe import mark_near_duplicates
from unwrapathon.io import write_bytes_atomic, write_json_atomic
from unwrapathon.log import drain_fallbacks
from unwrapathon.paths import processed_dir


def _set_near_duplicate(line: bytes, root: str | None) -> bytes:
    """Replace only the top-level JSON value, leaving all other bytes intact."""
    text = line.decode("utf-8")
    decoder = json.JSONDecoder()

    def skip(position: int) -> int:
        while position < len(text) and text[position] in " \t\r\n":
            position += 1
        return position

    position = skip(0) + 1  # validated EvidenceRecord JSON object
    while True:
        position = skip(position)
        if text[position] == "}":
            prefix = ", " if text[skip(0) + 1:position].strip() else ""
            value = prefix + '"near_duplicate_of": ' + json.dumps(root)
            return (text[:position] + value + text[position:]).encode("utf-8")
        key, position = decoder.raw_decode(text, position)
        position = skip(position) + 1  # colon
        start = skip(position)
        _, end = decoder.raw_decode(text, start)
        if key == "near_duplicate_of":
            return (text[:start] + json.dumps(root) + text[end:]).encode("utf-8")
        position = skip(end)
        if text[position] == ",":
            position += 1


def _save_rows(directory: Path, name: str, vectors: np.ndarray, ids: list[str]) -> None:
    write_bytes_atomic(directory / f"{name}_embeddings.npy", lambda stream: np.save(stream, vectors))
    data = ("".join(identity + "\n" for identity in ids)).encode("utf-8")
    write_bytes_atomic(directory / f"{name}_ids.txt", lambda stream: stream.write(data))


def round_embeddings(vectors: np.ndarray, grid: float) -> np.ndarray:
    """Quantise once without re-normalising; cache rows remain unrounded."""
    if not np.isfinite(grid) or grid <= 0:
        raise ValueError("embedding grid must be finite and positive")
    matrix = np.asarray(vectors)
    if matrix.ndim != 2 or not np.isfinite(matrix).all():
        raise ValueError("embeddings must be a finite matrix")
    return (np.rint(matrix.astype(np.float64) / grid) * grid).astype(np.float32)


def embedding_sha256(vectors: np.ndarray, ids: list[str]) -> str:
    """Hash ordered float32 matrix bytes and unambiguously framed row IDs."""
    matrix = np.asarray(vectors, dtype="<f4", order="C")
    if matrix.ndim != 2 or len(matrix) != len(ids) or not np.isfinite(matrix).all():
        raise ValueError("embedding hash requires finite, row-aligned inputs")
    header = json.dumps([list(matrix.shape), ids], ensure_ascii=False,
                        separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(len(header).to_bytes(8, "big") + header)
    digest.update(matrix.tobytes())
    return digest.hexdigest()


def run_stage(dataset: str, settings: Settings, embed_model: str | None = None, *,
              offline: bool = False) -> dict:
    directory = processed_dir(dataset)
    records_path = directory / "records.jsonl"
    original = records_path.read_bytes()
    lines = original.splitlines(keepends=True)
    records = [EvidenceRecord.model_validate_json(line) for line in lines if line.strip()]
    blocks = [block for record in records for block in record.blocks]
    embedder = Embedder(
        model_name=embed_model if embed_model is not None else settings.embed_model,
        fallback=None if embed_model is not None else settings.embed_fallback,
    )
    embedder.offline = offline
    cache = EmbeddingCache(embedder.model_name,
                           encoding_scheme=getattr(embedder, "encoding_scheme", ENCODING_SCHEME))
    keys = [text_key(block.text) for block in blocks] + [record.content_hash for record in records]
    if not cache.has_all(keys):
        # Resolve any load fallback once, before either encode, so blocks and records
        # always come from one model and model_used names it.
        embedder.load()
    block_emb = cache.get_or_encode([block.text for block in blocks], embedder)
    blocks_encoded, block_seconds = cache.new_vectors, cache.encode_seconds
    record_emb = cache.get_or_encode(
        [record.content for record in records], embedder,
        hashes=[record.content_hash for record in records],
    )
    block_emb = round_embeddings(block_emb, settings.embedding_grid)
    record_emb = round_embeddings(record_emb, settings.embedding_grid)
    marked = mark_near_duplicates(
        records, record_emb, settings.near_dupe_cosine,
        non_latin_max=settings.near_dupe_non_latin_max,
    )
    _save_rows(directory, "block", block_emb, [block.block_id for block in blocks])
    _save_rows(directory, "record", record_emb, [record.record_id for record in records])
    roots = iter(record.near_duplicate_of for record in records)
    rewritten = b"".join(_set_near_duplicate(line, next(roots)) if line.strip() else line for line in lines)
    if rewritten != original:
        write_bytes_atomic(records_path, lambda stream: stream.write(rewritten))
    graph = knn_graph(block_emb, settings.knn_k, settings.knn_min_sim, settings.knn_mutual)
    save_graph(dataset, graph)
    degrees = np.diff(graph.indptr)
    stats = {
        "model_used": cache.model_name,
        "encoding_scheme": cache.encoding_scheme,
        "embedding_grid": settings.embedding_grid,
        "batch_size": getattr(embedder, "batch_size", None),
        "embedding_sha256": embedding_sha256(block_emb, [block.block_id for block in blocks]),
        "dim": int(block_emb.shape[1]) if len(block_emb) else embedder.dim,
        "n_blocks": len(blocks), "n_records": len(records),
        "new_vectors": cache.new_vectors, "cache_hits": cache.cache_hits,
        "blocks_per_s": blocks_encoded / block_seconds if blocks_encoded else None,
        "near_duplicates": len(marked), "knn_edges": graph.nnz // 2,
        "mean_degree": float(degrees.mean()) if len(degrees) else 0.0,
        "isolated_blocks": int(np.count_nonzero(degrees == 0)),
        "fallbacks": drain_fallbacks(),
    }
    write_json_atomic(directory / "embed_stats.json", stats)
    return stats
