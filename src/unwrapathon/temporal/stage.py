"""Offline real-data temporal stage; diagnostics never alter detector decisions."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
from numpy.typing import ArrayLike

from unwrapathon import io, paths
from unwrapathon.config import Settings, settings_sha256
from unwrapathon.contracts import EvidenceRecord, TemporalState, Theme
from unwrapathon.ingest.near_dupe import is_countable
from unwrapathon.log import drain_fallbacks, get_logger, log_fallback
from unwrapathon.temporal.baselines import run_ema
from unwrapathon.temporal.buckets import Buckets, bucketise
from unwrapathon.temporal.detector import (
    SCALE_FREE_NAMES,
    DetectorOutput,
    DetectorParams,
    detect,
    features_for_params,
    load_detector_params,
)
from unwrapathon.temporal.drift_readout import load_readout
from unwrapathon.temporal.drift_rule import DriftRule
from unwrapathon.temporal.gate import GateParams, run_gate
from unwrapathon.temporal.readout import emerging_list, rank_scores
from unwrapathon.temporal.signals import emerging_flags, fading_flags

logger = get_logger(__name__)
FEATURE_NAMES = ["x", "previous_s", "e", "log1p_N", "gap"]


def temporal_policy(settings: Settings, bucket_seconds: int) -> dict[str, Any]:
    # The bucket is recorded as run, so a non-daily run never claims (or hashes as) A1/daily.
    rule = "daily" if bucket_seconds == 86400 else f"{bucket_seconds}s"
    return {"candidate": "A1", "bucket_rule": rule, "bucket_seconds": bucket_seconds, "alpha": settings.ema_alpha,
            "selection_rule": "PLAN-016 rule 5",
            "protocol_sha256": "b84086eb532934b8eda48fca65f902fc8f77a2d3223d1d522ddc2d985d692d69",
            "bars_passed": 11, "bars_total": 12,
            "known_failure": {"dataset": "spotify_90d", "bar": "T4", "blip_fpr": 0.20,
                              "maximum_blip_fpr": 0.10}}


def detect_default(n: ArrayLike, N: ArrayLike, settings: Settings | None = None) -> DetectorOutput:
    """A1: exact EMA retention, with the unchanged literal Emerging/Fading rules."""
    settings = settings if settings is not None else Settings()
    # sigmoid(log((1-alpha)/alpha)) rounds differently: use the exact recurrence.
    series = run_ema(n, N, settings)
    return DetectorOutput(series.x, series.s, series.a, series.e,
                          np.full_like(series.x, np.nan), emerging_flags(series.e, n, settings),
                          fading_flags(series.s, settings))


def _load_params(settings: Settings, artifact: Path | None = None) -> tuple[GateParams, str, int | None]:
    if artifact is None:
        return GateParams(b=float(np.log((1 - settings.ema_alpha) / settings.ema_alpha))), "ema_baseline", None
    target = artifact  # Legacy/learned gates are explicit, non-writing diagnostics only.
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise TypeError("gate artifact must be a JSON object")
        generator = payload.get("generator")
        trained_days = generator.get("bucket_days") if isinstance(generator, dict) else None
        return load_detector_params(payload), "trained", trained_days
    except FileNotFoundError:
        detail = "untrained, EMA-equivalent"
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as error:
        detail = f"untrained, EMA-equivalent; cannot parse {target.name}: {error}"
    log_fallback(logger, "temporal gate", detail)
    return GateParams(b=settings.gate_bias_init), "untrained_default", None


def _range_check(
    buckets: Buckets, params: GateParams, settings: Settings,
) -> dict[str, Any] | None:
    if params.head is None:
        return None
    features = features_for_params(run_gate(buckets.n, buckets.N, params, settings),
                                   buckets.n, buckets.N, params)
    names = SCALE_FREE_NAMES.copy() if isinstance(params, DetectorParams) else FEATURE_NAMES
    if isinstance(params, DetectorParams) and params.feature_version == 2:
        names[-1] = "previous_log_ratio"
    abs_z = np.abs((features - params.head.mu) / params.head.sigma)
    fractions = (abs_z > 4).mean(axis=(0, 1))
    outside = [name for name, fraction in zip(names, fractions, strict=True) if fraction > 0.05]
    if outside:
        log_fallback(logger, "temporal gate", f"{', '.join(outside)} outside the synthetic training "
                     "range (|z| > 4 in more than 5% of theme-buckets); outputs unchanged")
    return {"names": names.copy(), "frac_abs_z_gt_4": fractions.tolist(),
            "max_abs_z": abs_z.max(axis=(0, 1)).tolist(),
            "any_feature_fraction": float(np.any(abs_z > 4, axis=-1).mean()),
            "fallback_features": outside}


def _at_readout(
    at: date, t: int, themes: list[Theme], records: list[EvidenceRecord],
    buckets: Buckets, out: DetectorOutput, top: list[int],
) -> dict[str, Any]:
    # Flags first; fill any remaining slots by e without pretending they are Emerging.
    order = sorted(top, key=lambda i: (not bool(out.emerging[i, t]), -out.e[i, t], themes[i].theme_id))
    by_id = {record.record_id: record for record in records}
    rows = []
    for i in order[:3]:
        theme = themes[i]
        members = [by_id[record_id] for record_id in set(theme.member_record_ids)]
        members = sorted((record for record in members
                          if is_countable(record) and buckets.origin + t * buckets.bucket_seconds <= record.timestamp_source
                          < buckets.origin + (t + 1) * buckets.bucket_seconds),
                         key=lambda record: (record.timestamp_source, record.record_id))
        rows.append({"theme_id": theme.theme_id, "flagged": bool(out.emerging[i, t]),
                     "n": int(buckets.n[i, t]), "x": float(out.x[i, t]),
                     "s": float(out.s[i, t]), "e": float(out.e[i, t]),
                     "display_multiple": float(out.e[i, t] + 1),
                     "contents": [record.content[:160] for record in members[:3]]})
    return {"date": at.isoformat(), "bucket": t, "themes": rows}


def _build_states(
    n: np.ndarray, out: DetectorOutput, bucket_seconds: int, origin: float,
    top: list[int], settings: Settings,
) -> list[TemporalState]:
    """Latest-bucket readout; only the supplied peer rows share the softmax."""
    latest = n.shape[1] - 1
    ranks = dict(zip(top, rank_scores(out.s[top, latest], out.e[top, latest], settings), strict=True))
    return [TemporalState(
        bucket_seconds=bucket_seconds, origin=origin,
        n=n[i].tolist(), x=out.x[i].tolist(), s=out.s[i].tolist(),
        a=out.a[i].tolist(), e=out.e[i].tolist(), emerging=bool(out.emerging[i, latest]),
        fading=bool(out.fading[i, latest]), emerging_score=float(out.e[i, latest]),
        rank_score=float(ranks[i]) if i in ranks else None,
    ) for i in range(len(n))]


def group_states(
    n: ArrayLike, N: ArrayLike, bucket_seconds: int, origin: float,
    settings: Settings | None = None, *, deployment: dict[str, Any] | None = None,
) -> list[TemporalState]:
    """Detect union counts on the temporal grid, ranking all groups as peers.

    A temporal.json meta snapshot pins the exact parameters the themes used;
    standalone callers use A1; old pinned gate snapshots retain their parameters.
    """
    settings = settings if settings is not None else Settings()
    if deployment is None:
        params, source, _ = _load_params(settings)
    else:
        params = load_detector_params(deployment["gate_params"])
        source = deployment.get("gate_source")
    n = np.asarray(n)
    if n.ndim == 2 and n.shape[0] == 0:
        return []
    # Pin alpha too: a report/group rerun must not silently use another setting.
    if source == "ema_baseline":
        alpha = (deployment.get("policy") or {}).get("alpha", settings.ema_alpha) if deployment else settings.ema_alpha
        out = detect_default(n, N, replace(settings, ema_alpha=alpha))
    else:
        out = detect(n, N, params, settings)
    return _build_states(n, out, bucket_seconds, origin, list(range(len(n))), settings)


def _theme_space(directory: Path, settings: Settings) -> str:
    """The consolidation space the themes were built in, else this run's setting."""
    try:
        space = json.loads((directory / "themes_meta.json").read_text(encoding="utf-8")).get("consolidation_space")
    except (OSError, ValueError, AttributeError):
        space = None
    return space if isinstance(space, str) else settings.consolidation_space


def run_stage(
    dataset: str, settings: Settings | None = None, bucket: str | None = None,
    at: date | None = None, *, artifact: Path | None = None, write: bool = True,
    drift_rule: DriftRule | None = None,
) -> dict[str, Any]:
    """Deploy A1; legacy/alternate artifacts require explicit non-writing mode."""
    if artifact is not None and write:
        raise ValueError("alternate artifacts are diagnostic only; use write=False")
    started = perf_counter()
    settings = settings if settings is not None else Settings()
    directory = paths.processed_dir(dataset)
    source_type = json.loads((directory / "dataset.json").read_text(encoding="utf-8"))["source_type"]
    records = io.read_jsonl(directory / "records.jsonl", EvidenceRecord)
    themes = io.read_jsonl(directory / "themes.jsonl", Theme)
    buckets = bucketise(themes, records, source_type, settings, bucket)
    if not themes:
        # The committed detector requires a nonempty (K,T) matrix.
        raise ValueError("Temporal detection requires at least one theme")
    at_bucket = None
    if at is not None:
        stamp = datetime(at.year, at.month, at.day, tzinfo=UTC).timestamp()
        at_bucket = int((stamp - buckets.origin) // buckets.bucket_seconds)
        if not 0 <= at_bucket <= buckets.latest_bucket:
            raise ValueError(f"--at {at.isoformat()} is outside the available buckets")
    params, gate_source, trained_days = (_load_params(settings) if artifact is None
                                        else _load_params(settings, artifact))
    out = (detect_default(buckets.n, buckets.N, settings) if artifact is None
           else detect(buckets.n, buckets.N, params, settings))
    feature_range = _range_check(buckets, params, settings) if artifact is not None else None
    retention = float(np.mean(out.a > 0.99))
    if artifact is not None and retention > 0.5:
        log_fallback(logger, "temporal gate", f"memory frozen in {retention:.1%} of theme-buckets")
    if artifact is None and buckets.bucket_seconds != 86400:
        log_fallback(logger, "temporal policy", "buckets are not daily, so this run is not PLAN-016's "
                                                "A1/daily selection")
    top = [i for i, theme in enumerate(themes) if theme.parent_theme_id is None]
    latest = buckets.latest_bucket
    countable_ts = [record.timestamp_source for record in records if is_countable(record)]
    first_ts, last_ts = min(countable_ts), max(countable_ts)
    theme_states = _build_states(buckets.n, out, buckets.bucket_seconds, buckets.origin, top, settings)
    states = {}
    for i, theme in enumerate(themes):
        state = theme_states[i]
        states[theme.theme_id] = {
            "bucket_counts": buckets.bucket_counts(theme.theme_id), "state": state.model_dump(mode="json"),
            "p_latest": float(out.p[i, latest]) if params.head is not None else None,
        }
    meta = {
        "dataset": dataset, "source_type": source_type, "bucket_seconds": buckets.bucket_seconds,
        "origin": buckets.origin, "origin_iso": datetime.fromtimestamp(buckets.origin, UTC).isoformat(),
        "n_buckets": len(buckets.N), "latest_bucket": latest, "N": buckets.N.tolist(),
        "gate_source": gate_source, "gate_params": params.to_dict(),
        "detector": "gate+head" if params.head is not None else "literal",
        "policy": temporal_policy(settings, buckets.bucket_seconds) if artifact is None else None,
        "gate_trained_bucket_days": trained_days,
        "bucket_matches_training": None if trained_days is None
        else trained_days * 86400 == buckets.bucket_seconds,
        # The first and last buckets are usually partial; shares hide it, the n >= min guard does not.
        "first_bucket_coverage_days": (buckets.origin + buckets.bucket_seconds - first_ts) / 86400,
        "latest_bucket_coverage_days":
            (last_ts - (buckets.origin + latest * buckets.bucket_seconds)) / 86400,
        "feature_range": feature_range, "retention_gt_0.99_fraction": retention,
        "out_of_range_fraction": None if feature_range is None
        else feature_range["any_feature_fraction"],
        "out_of_range_note": "not applicable: no learned head" if feature_range is None else None,
        "top_level_flag_days": {
            themes[i].theme_id: {
                "count": int(out.emerging[i].sum()),
                "dates": [datetime.fromtimestamp(buckets.origin + int(t) * buckets.bucket_seconds,
                                                 UTC).date().isoformat()
                          for t in np.flatnonzero(out.emerging[i])],
            } for i in top
        },
        "volume": {"median_N": float(np.median(buckets.N)),
                   "share_theme_buckets_n_ge_min": float(np.mean(buckets.n[top] >= settings.emerging_min_n))
                   if top else 0.0, "n_top_level": len(top), "n_children": len(themes) - len(top)},
        "emerging": emerging_list([themes[i].theme_id for i in top],
                                  out.emerging[top, latest], out.e[top, latest]),
    }
    meta["settings_sha256"] = settings_sha256(settings, meta["policy"])
    if at is not None:
        meta["at"] = _at_readout(at, at_bucket, themes, records, buckets, out, top)
    meta["seconds"] = perf_counter() - started
    fallbacks = drain_fallbacks()
    # Additive diagnostics only: preserve scalar states, timings and deployment.
    drifts, meta["drift"] = load_readout(directory, themes, records, buckets,
                                         _theme_space(directory, settings), drift_rule)
    for theme_id, row in states.items():
        row["drift"] = drifts[theme_id]
    fallbacks.extend(drain_fallbacks())
    if write:
        io.write_json_atomic(directory / "temporal.json", {"meta": meta, "themes": states,
                                                           "fallbacks": fallbacks})
    return {**meta, "fallbacks": fallbacks}
