"""Member-block centroid series with a fixed, explicitly masked burn-in centre."""

from pathlib import Path

import numpy as np

from unwrapathon import io
from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord, Theme
from unwrapathon.ingest.near_dupe import is_countable
from unwrapathon.temporal.buckets import bucketise

BURN_IN = 14


def centre_series(raw, n, burn_in=BURN_IN):
    """Return centred vectors, defined mask, centre; no scores during burn-in.

    One equal-weight mean over all defined theme-bucket centroids in burn-in,
    NOT a mean per theme or a record-count-weighted mean. First burn_in entries
    are retrospective calibration only. Short prefixes or an entirely missing
    panel reference have no defined output; individual themes may start later.
    """
    raw, n = np.asarray(raw, float), np.asarray(n)
    if (raw.ndim != 3 or n.shape != raw.shape[:2] or burn_in < 1
            or not np.isfinite(n).all() or np.any(n < 0)):
        raise ValueError("expected (K,T,D) centroids, nonnegative (K,T) counts and burn_in>=1")
    valid = (n >= 5) & np.isfinite(raw).all(axis=-1)
    centre = np.full(raw.shape[2], np.nan)
    if raw.shape[1] >= burn_in:
        mask = valid[:, :burn_in]
        if mask.any():
            centre = raw[:, :burn_in][mask].mean(axis=0)
    defined = valid & np.isfinite(centre).all()
    centred = np.where(defined[..., None], raw - centre, np.nan)
    return centred, defined, centre


def build_centroid_series(themes, records, embeddings, block_ids, buckets):
    """Count distinct records, average their countable member BLOCK embeddings."""
    embeddings = np.asarray(embeddings, float)
    if (embeddings.ndim != 2 or len(block_ids) != len(embeddings)
            or len(set(block_ids)) != len(block_ids) or not np.isfinite(embeddings).all()
            or buckets.theme_ids != [t.theme_id for t in themes]):
        raise ValueError("aligned finite embeddings, unique block IDs and bucket themes required")
    owners = {b.block_id: r for r in records for b in r.blocks}
    if set(block_ids) != set(owners):
        raise ValueError("embedding IDs must exactly match record blocks")
    positions = {b: i for i, b in enumerate(block_ids)}
    raw = np.full((*buckets.n.shape, embeddings.shape[1]), np.nan)
    for i, theme in enumerate(themes):
        sums = np.zeros((len(buckets.N), embeddings.shape[1]))
        sizes = np.zeros(len(buckets.N), int)
        for block_id in sorted(set(theme.member_block_ids)):
            record = owners[block_id]
            if record.record_id not in theme.member_record_ids:
                raise ValueError("member block does not belong to a member record")
            if not is_countable(record):
                continue
            t = int((record.timestamp_source - buckets.origin) // buckets.bucket_seconds)
            sums[t] += embeddings[positions[block_id]]
            sizes[t] += 1
        norms = np.linalg.norm(sums, axis=1)
        valid = (buckets.n[i] >= 5) & (sizes > 0) & (norms > 1e-12)
        raw[i, valid] = sums[valid] / norms[valid, None]
    c, defined, centre = centre_series(raw, buckets.n)
    return {"c": c.astype(np.float32), "raw": raw.astype(np.float32), "defined": defined,
            "centre": centre, "n": buckets.n, "N": buckets.N,
            "theme_ids": np.asarray(buckets.theme_ids), "origin": np.asarray(buckets.origin),
            "bucket_seconds": np.asarray(buckets.bucket_seconds), "burn_in": np.asarray(BURN_IN)}


def export_dataset(directory: Path):
    """Top-level themes only: do not double-weight parent/child memberships."""
    records = io.read_jsonl(directory / "records.jsonl", EvidenceRecord)
    themes = [t for t in io.read_jsonl(directory / "themes.jsonl", Theme)
              if t.parent_theme_id is None]
    buckets = bucketise(themes, records, "app_store", Settings(), "day")
    arrays = build_centroid_series(
        themes, records, np.load(directory / "block_embeddings.npy", mmap_mode="r"),
        (directory / "block_ids.txt").read_text(encoding="utf-8").splitlines(), buckets)
    arrays.update(schema_version=np.asarray(2), theme_scope=np.asarray("top_level"))
    np.savez_compressed(directory / "centroid_series.npz", **arrays)
    return arrays
