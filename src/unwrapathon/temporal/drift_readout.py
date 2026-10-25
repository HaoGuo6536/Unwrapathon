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
from unwrapathon.embed.openai_model import ENCODING_SCHEME as OPENAI_SCHEME
from unwrapathon.embed.openai_model import MODEL as OPENAI_MODEL
from unwrapathon.ingest.near_dupe import is_countable
from unwrapathon.ingest.normalise import normalise
from unwrapathon.log import get_logger, log_fallback
from unwrapathon.temporal.centroids import build_centroid_series
from unwrapathon.temporal.drift_rule import DriftRule, apply_rule, evidence_arrays
from unwrapathon.temporal.vector_gate import VectorParams, run_vector_gate
from unwrapathon.themes.rounds import centroid, consolidation_embeddings
from unwrapathon.verify.verifier import verify

# E10 attempt 2 freeze: docs/records/2026-10-21-eval-e10-drift.md.
MODEL_SHA256 = "3359e2e42724101914c386610445f1a3bc3a17c6911462858fb88d4fab2aaeaf"
# PLAN-022: the same procedure on OpenAI encodings, E10 PASS on seeds 9000-9063
# (docs/records/2026-10-24-eval-e10-openai.md); None would mean not deployed.
OPENAI_MODEL_SHA256 = "6a317c160fd68691878f1188bc2b0603bb957e0b2125c2353af54ff4ece89800"
THRESHOLD_SOURCE = "synthetic_e10"
DAILY_SECONDS = 86400  # The frozen model was trained on daily buckets (burn-in 14).
# [assumed] Quotes come only from a theme's tighter three quarters: members whose
# consolidation-space cosine to the theme centroid is at least the theme's 25th
# percentile. Ranking far from memory otherwise surfaces loose members (owner
# review 2026-10-21: a lyrics insult quoted for an ads theme). Chosen after
# reading the 11 final flags; evaluation-informed, not pre-registered.
QUOTE_FLOOR_PERCENTILE = 25
# PLAN-013 change 14: validation-selected, seed-2 E10 PASS; gate stays frozen.
# Explicit rule=LEGACY_RULE reproduces the original flags and quote payloads.
DEFAULT_RULE = DriftRule(support_share=.5)
logger = get_logger(__name__)


def _meta(model_sha256=None, rule=None):
    rule = DEFAULT_RULE if rule is None else rule
    return {"model_sha256": model_sha256, "threshold_source": THRESHOLD_SOURCE,
            "rule": rule.to_dict(),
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


def _typical(theme, space_vectors, positions):
    """Member blocks at or above the theme's QUOTE_FLOOR_PERCENTILE closeness to its centre."""
    members = sorted(set(theme.member_block_ids))
    rows = space_vectors[[positions[block_id] for block_id in members]]
    closeness = rows @ centroid(rows)
    floor = np.percentile(closeness, QUOTE_FLOOR_PERCENTILE)
    return {block_id for block_id, value in zip(members, closeness, strict=True) if value >= floor}


def _day_blocks(theme, bucket, owners, buckets):
    """Countable member blocks whose record falls in this bucket, in id order."""
    day = []
    for block_id in sorted(set(theme.member_block_ids)):
        record, _ = owners[block_id]
        if (is_countable(record) and record.record_id in theme.member_record_ids
                and int((record.timestamp_source - buckets.origin) // buckets.bucket_seconds) == bucket):
            day.append(block_id)
    return day


def _quotes(theme, candidates, day_centroid, previous, centre, owners, vectors):
    ranked = []
    for block_id in candidates:
        record, block = owners[block_id]
        vector = vectors[block_id] - centre
        score = _cosine(vector, day_centroid) - _cosine(vector, previous)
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


def _rule_blocks(themes, owners, vectors, buckets):
    """Same countable member blocks, ordering and raw space as centroids.py."""
    grouped = {}
    for i, theme in enumerate(themes):
        for block_id in sorted(set(theme.member_block_ids)):
            record, _ = owners[block_id]
            if is_countable(record) and record.record_id in theme.member_record_ids:
                t = int((record.timestamp_source - buckets.origin) // buckets.bucket_seconds)
                grouped.setdefault((i, t), []).append(vectors[block_id])
    return grouped


def build_readout(themes, records, embeddings, block_ids, buckets, params, model_sha256,
                  space="centered", rule: DriftRule | None = None):
    """Pure readout on the stage grid; E10's top-level pooled centroid logic.

    ``space`` is the themes' consolidation space (S5.2), used only to choose quotes.
    """
    rule = DEFAULT_RULE if rule is None else rule
    drifts = {theme.theme_id: None for theme in themes}
    meta = _meta(model_sha256, rule)
    top = [i for i, theme in enumerate(themes) if theme.parent_theme_id is None]
    if not top:
        return drifts, meta
    roots = [themes[i] for i in top]
    grid = replace(buckets, n=buckets.n[top], theme_ids=[theme.theme_id for theme in roots])
    arrays = build_centroid_series(roots, records, embeddings, block_ids, grid)
    out = run_vector_gate(arrays["c"], arrays["n"], arrays["N"], params,
                          defined=arrays["defined"], burn_in=int(arrays["burn_in"]))
    owners = {block.block_id: (record, block) for record in records for block in record.blocks}
    vectors = dict(zip(block_ids, np.asarray(embeddings, float), strict=True))
    evidence = (evidence_arrays(_rule_blocks(roots, owners, vectors, grid), arrays["centre"], out)
                if rule.loo_delta or rule.support_share else None)
    flags = apply_rule(out, arrays["n"], rule, theta=params.theta, evidence=evidence,
                       burn_in=int(arrays["burn_in"]))
    meta["defined_theme_buckets"] = int(out["defined"].sum())
    meta["flagged_theme_buckets"] = int(flags.sum())
    if meta["defined_theme_buckets"]:
        meta["flagged_share"] = meta["flagged_theme_buckets"] / meta["defined_theme_buckets"]
    positions = {block_id: i for i, block_id in enumerate(block_ids)}
    space_vectors, space_failed = None, False  # Built once, only when some theme is Shifting.
    for i, theme in enumerate(roots):
        defined = np.flatnonzero(out["defined"][i])
        if not len(defined):
            continue
        t = int(defined[-1])
        shifting = bool(flags[i, t])
        if shifting and space_vectors is None and not space_failed:
            try:
                space_vectors = consolidation_embeddings(embeddings, space)
            except ValueError as error:
                # Quotes are evidence only: losing them must not erase the flags.
                space_failed = True
                log_fallback(logger, "temporal drift quotes", f"none chosen; flags kept: {error}")
        pooled = shifting and space_vectors is not None
        quotes, day, candidates = [], [], []
        if pooled:
            day = _day_blocks(theme, t, owners, grid)
            typical = _typical(theme, space_vectors, positions)
            candidates = [block_id for block_id in day if block_id in typical]
            quotes = _quotes(theme, candidates, arrays["c"][i, t], out["m"][i, t - 1],
                             arrays["centre"], owners, vectors)
        drifts[theme.theme_id] = {
            "delta": float(out["delta"][i, t]), "p": float(out["p"][i, t]),
            "shifting": shifting, "shifting_buckets": np.flatnonzero(flags[i]).tolist(),
            "bucket": t, "model_sha256": model_sha256, "threshold_source": THRESHOLD_SOURCE,
            "rule": rule.to_dict(),
            "quotes": quotes,
            # How much of the readout day the quote floor set aside (null unless quotes were chosen).
            "day_blocks": len(day) if pooled else None,
            "loose_blocks": len(day) - len(candidates) if pooled else None,
        }
        meta["shifting_themes"] += int(shifting)
    return drifts, meta


def detector_for(stats: dict) -> tuple[str, str | None]:
    """The frozen detector trained on the run's embedding space (PLAN-022); others fail closed."""
    model = stats.get("model_used")
    if model in (None, "BAAI/bge-small-en-v1.5"):  # Snapshots without a model predate PLAN-021.
        return "v2", MODEL_SHA256
    if model == OPENAI_MODEL and stats.get("encoding_scheme") == OPENAI_SCHEME:
        return "openai_v1", OPENAI_MODEL_SHA256
    raise ValueError(f"no E10 drift model trained for embedding model {model} "
                     f"({stats.get('encoding_scheme')})")


def load_readout(directory: Path, themes, records, buckets, space="centered", rule: DriftRule | None = None):
    """Fail closed for optional drift inputs; scalar temporal processing is independent."""
    digest = None
    try:
        stats_path = directory / "embed_stats.json"
        stats = json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.exists() else {}
        version, expected = detector_for(stats)
        if expected is None:
            raise ValueError(f"E10 drift model for {stats.get('model_used')} is not deployed")
        target = paths.cache_dir("drift") / version / "vector_params.json"
        blob = target.read_bytes()
        actual = hashlib.sha256(blob).hexdigest()
        if actual != expected:
            raise ValueError(f"vector_params.json SHA-256 mismatch: expected {expected}, got {actual}")
        digest = actual
        if buckets.bucket_seconds != DAILY_SECONDS:
            raise ValueError(f"E10 model is daily-trained; grid bucket_seconds={buckets.bucket_seconds}")
        params = VectorParams.from_dict(json.loads(blob)["models"]["vector"]["params"])
        embeddings = np.load(directory / "block_embeddings.npy", allow_pickle=False, mmap_mode="r")
        block_ids = (directory / "block_ids.txt").read_text(encoding="utf-8").splitlines()
        return build_readout(themes, records, embeddings, block_ids, buckets, params, digest, space, rule)
    except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError) as error:
        log_fallback(logger, "temporal drift", f"unavailable; drift is null: {error}")
        return {theme.theme_id: None for theme in themes}, _meta(digest, rule)
