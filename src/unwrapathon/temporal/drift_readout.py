"""Optional, hash-pinned E10 inference and exact-span evidence; never trains."""

import hashlib
import json
import re
import unicodedata
from dataclasses import replace
from pathlib import Path

import numpy as np

from unwrapathon import paths
from unwrapathon.contracts import Block, EvidenceRecord, ThemeLabel
from unwrapathon.ingest.near_dupe import is_countable
from unwrapathon.ingest.normalise import normalise
from unwrapathon.log import get_logger, log_fallback
from unwrapathon.temporal.centroids import build_centroid_series
from unwrapathon.temporal.vector_gate import VectorParams, run_vector_gate
from unwrapathon.verify.verifier import verify

# E10 attempt 2 freeze: docs/records/2026-10-21-eval-e10-drift.md.
MODEL_SHA256 = "3359e2e42724101914c386610445f1a3bc3a17c6911462858fb88d4fab2aaeaf"
THRESHOLD_SOURCE = "synthetic_e10"
DAILY_SECONDS = 86400  # The frozen model was trained on daily buckets (burn-in 14).
logger = get_logger(__name__)


def _meta(model_sha256=None):
    return {"model_sha256": model_sha256, "threshold_source": THRESHOLD_SOURCE,
            "shifting_themes": 0, "flagged_theme_buckets": 0,
            "defined_theme_buckets": 0, "flagged_share": None}


def _positions(text):
    # NFD counts survive NFC composition (including Hangul); whitespace and the
    # ingestion normaliser's removed zero-width characters do not consume slots.
    return [i for i, char in enumerate(text)
            for part in unicodedata.normalize("NFD", char)
            if not part.isspace() and part not in "\u200b\u200c\u200d\u2060\ufeff"]


def block_quote(record: EvidenceRecord, block: Block) -> str | None:
    """Map this exact normalised-content span to raw, never search another occurrence."""
    start, end = block.char_start, block.char_end
    if (block.record_id != record.record_id or not 0 <= start < end <= len(record.content)
            or record.content[start:end] != block.text
            or normalise(record.content_raw) != record.content):
        return None
    if record.content_raw == record.content:
        span = record.content_raw[start:end]
    else:
        positions = _positions(record.content_raw)
        left, right = len(_positions(record.content[:start])), len(_positions(record.content[:end]))
        if not 0 <= left < right <= len(positions):
            return None
        span = record.content_raw[positions[left]:positions[right - 1] + 1]
        if normalise(span) != block.text:
            return None  # Includes boundaries cutting a canonical composition.
    # Keep complete words only, including when a 240-character cut bisects one.
    ends = [match.end() for match in re.finditer(r"\S+", span) if match.end() <= 240]
    return span[:ends[-1]] if ends else None


def _cosine(left, right):
    denom = np.linalg.norm(left) * np.linalg.norm(right)
    return float(np.clip(np.dot(left, right) / denom, -1, 1)) if denom > 1e-24 else 0.0


def _quotes(theme, bucket, centroid, previous, centre, owners, vectors, buckets):
    ranked = []
    for block_id in sorted(set(theme.member_block_ids)):
        record, block = owners[block_id]
        if (not is_countable(record) or record.record_id not in theme.member_record_ids
                or int((record.timestamp_source - buckets.origin) // buckets.bucket_seconds) != bucket):
            continue
        vector = vectors[block_id] - centre
        score = _cosine(vector, centroid) - _cosine(vector, previous)
        ranked.append((score, block_id, record, block))
    quotes = []
    for score, block_id, record, block in sorted(ranked, key=lambda row: (-row[0], row[1])):
        quote = block_quote(record, block)
        if quote is None:
            continue
        label = ThemeLabel(label="", summary="", confidence=0,
                           citations=[{"record_id": record.record_id, "quote": quote}])
        # This does not award a badge: it only rejects invalid candidate evidence.
        if verify(label, theme.member_record_ids, {record.record_id: record.content_raw}).failures:
            continue
        quotes.append({"record_id": record.record_id, "block_id": block_id,
                       "quote": quote, "score": score})
        if len(quotes) == 3:
            break
    return quotes


def build_readout(themes, records, embeddings, block_ids, buckets, params, model_sha256):
    """Pure readout on the stage grid; E10's top-level pooled centroid logic."""
    drifts = {theme.theme_id: None for theme in themes}
    meta = _meta(model_sha256)
    top = [i for i, theme in enumerate(themes) if theme.parent_theme_id is None]
    if not top:
        return drifts, meta
    roots = [themes[i] for i in top]
    grid = replace(buckets, n=buckets.n[top], theme_ids=[theme.theme_id for theme in roots])
    arrays = build_centroid_series(roots, records, embeddings, block_ids, grid)
    out = run_vector_gate(arrays["c"], arrays["n"], arrays["N"], params,
                          defined=arrays["defined"], burn_in=int(arrays["burn_in"]))
    meta["defined_theme_buckets"] = int(out["defined"].sum())
    meta["flagged_theme_buckets"] = int(out["shifting"].sum())
    if meta["defined_theme_buckets"]:
        meta["flagged_share"] = meta["flagged_theme_buckets"] / meta["defined_theme_buckets"]
    owners = {block.block_id: (record, block) for record in records for block in record.blocks}
    vectors = dict(zip(block_ids, np.asarray(embeddings, float), strict=True))
    for i, theme in enumerate(roots):
        defined = np.flatnonzero(out["defined"][i])
        if not len(defined):
            continue
        t = int(defined[-1])
        shifting = bool(out["shifting"][i, t])
        drifts[theme.theme_id] = {
            "delta": float(out["delta"][i, t]), "p": float(out["p"][i, t]),
            "shifting": shifting, "shifting_buckets": np.flatnonzero(out["shifting"][i]).tolist(),
            "bucket": t, "model_sha256": model_sha256, "threshold_source": THRESHOLD_SOURCE,
            "quotes": _quotes(theme, t, arrays["c"][i, t], out["m"][i, t - 1],
                              arrays["centre"], owners, vectors, grid) if shifting else [],
        }
        meta["shifting_themes"] += int(shifting)
    return drifts, meta


def load_readout(directory: Path, themes, records, buckets):
    """Fail closed for optional drift inputs; scalar temporal processing is independent."""
    digest = None
    try:
        target = paths.cache_dir("drift") / "v2" / "vector_params.json"
        blob = target.read_bytes()
        actual = hashlib.sha256(blob).hexdigest()
        if actual != MODEL_SHA256:
            raise ValueError(f"vector_params.json SHA-256 mismatch: expected {MODEL_SHA256}, got {actual}")
        digest = actual
        if buckets.bucket_seconds != DAILY_SECONDS:
            raise ValueError(f"E10 model is daily-trained; grid bucket_seconds={buckets.bucket_seconds}")
        params = VectorParams.from_dict(json.loads(blob)["models"]["vector"]["params"])
        embeddings = np.load(directory / "block_embeddings.npy", allow_pickle=False, mmap_mode="r")
        block_ids = (directory / "block_ids.txt").read_text(encoding="utf-8").splitlines()
        return build_readout(themes, records, embeddings, block_ids, buckets, params, digest)
    except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError) as error:
        log_fallback(logger, "temporal drift", f"unavailable; drift is null: {error}")
        return {theme.theme_id: None for theme in themes}, _meta(digest)
