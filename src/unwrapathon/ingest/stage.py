"""Offline raw-cache to evidence stage and its deterministic artifacts."""

import glob
import json
import math
import time
from collections.abc import Iterable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord, RawItem
from unwrapathon.ingest.cache import read_coverage
from unwrapathon.ingest.ingest import ingest
from unwrapathon.ingest.segment import block_distribution, segment
from unwrapathon.io import read_jsonl, write_json_atomic, write_jsonl_atomic
from unwrapathon.log import drain_fallbacks
from unwrapathon.paths import processed_dir


def join_ratings(records, raw_items, previous=None):
    """Join by source/external ID; invalid or conflicting scores become null.

    Preserve existing ratings on incremental ingestion when their raw review is
    absent. A text-identical duplicate never supplies its stars to the winner.
    """
    scores = {}
    for item in raw_items:
        key = (item.source_type.value, item.external_id)
        value = item.metadata.get("score")
        value = value if type(value) is int and 1 <= value <= 5 else None
        if key in scores and scores[key] != value:
            value = None
        scores[key] = value
    previous = previous or {}
    return {record.record_id: scores.get((record.source_type.value, record.provenance.external_id),
                                         previous.get(record.record_id)) for record in records}


def date_window(start_date: str | None, end_date: str | None) -> tuple[float, float]:
    """[start 00:00 UTC, midnight after end) for inclusive ISO dates; open ends are unbounded."""
    def midnight(value: str) -> float:
        return datetime.combine(date.fromisoformat(value), datetime.min.time(), UTC).timestamp()
    since = midnight(start_date) if start_date else -math.inf
    until = midnight(end_date) + 86400 if end_date else math.inf
    if since >= until:
        raise ValueError("start_date must not be after end_date")
    return since, until


def run_stage(
    dataset: str, settings: Settings, raw_globs: Iterable[str], window_days: float | None = None,
    start_date: str | None = None, end_date: str | None = None,
    *, selection_end: float | None = None, max_items: int | None = None,
    replace_records: bool = False,
) -> dict[str, Any]:
    """start_date/end_date (inclusive UTC days) keep only raw reviews written in that range."""
    directory = processed_dir(dataset)
    if window_days is not None and (not math.isfinite(window_days) or window_days < 0):
        raise ValueError("window_days must be finite and non-negative")
    range_since, range_until = date_window(start_date, end_date)
    if selection_end is not None and not math.isfinite(selection_end):
        raise ValueError("selection_end must be finite")
    if max_items is not None and (type(max_items) is not int or max_items < 1):
        raise ValueError("max_items must be a positive integer")
    raw_files = sorted({str(Path(match).resolve()) for pattern in raw_globs
                        for match in glob.glob(pattern) if Path(match).is_file()})
    if not raw_files:
        raise FileNotFoundError("No raw files matched raw_globs")
    raw_items = [item for path in raw_files for item in read_jsonl(path, RawItem)]
    records_path = directory / "records.jsonl"
    existing = read_jsonl(records_path, EvidenceRecord) if records_path.exists() and not replace_records else []
    manifest_path = directory / "dataset.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    if records_path.exists() and not replace_records and window_days != manifest.get("window_days"):
        raise ValueError("window_days differs from the existing dataset; use a new dataset slug")
    sources = {item.source_type.value for item in raw_items + existing}
    if manifest.get("source_type") is not None:
        sources.add(manifest["source_type"])
    if len(sources) > 1:
        raise ValueError("A dataset must contain exactly one source_type")
    if not sources:
        raise ValueError("Cannot determine source_type from empty input; supply raw items")
    # The date range first, then the window counted back from the selection's end.
    selected = [item for item in raw_items if range_since <= item.source_timestamp < range_until]
    if window_days is not None and selected:
        end = selection_end if selection_end is not None else max(item.source_timestamp for item in selected)
        cutoff = max(0, end - window_days * 86400)
        selected = [item for item in selected if item.source_timestamp >= cutoff]
    if selection_end is not None:
        selected = [item for item in selected if item.source_timestamp <= selection_end]
    outside_window = len(raw_items) - len(selected)
    unique_items: dict[tuple[str, str], RawItem] = {}
    for item in sorted(selected, key=lambda item: (
        item.source_timestamp, item.external_id, item.metadata.get("fetched_at", 0),
    )):
        unique_items.setdefault((item.source_type.value, item.external_id), item)
    repeated_external_id = len(selected) - len(unique_items)
    selected = list(unique_items.values())
    available = len(selected)
    if max_items is not None:
        selected = sorted(selected, key=lambda item: (-item.source_timestamp, item.external_id))[:max_items]
    over_limit = available - len(selected)
    if replace_records and not selected:
        raise ValueError("0 reviews in the selected window; widen the days or check the language")
    # A finite date-filtered pull proves exhaustion only inside that window.
    # Unknown legacy coverage or a capped pull must not imply global exhaustion, and nor
    # must a day sample, which spans the window but keeps only a share of it.
    exhausted = False
    if max_items is not None and available < max_items and selection_end is not None and window_days is not None:
        since = max(0, selection_end - window_days * 86400)
        coverage = [read_coverage(Path(path)) for path in raw_files]
        exhausted = all(row is not None and not row.get("sample") and row["since"] <= since + 1
                        for row in coverage)
    result = ingest(selected, existing=existing, settings=settings)
    existing_ids = {record.record_id for record in existing}
    # Existing records are not re-segmented; preserve downstream block annotations.
    for record in result.records:
        if record.record_id not in existing_ids:
            record.blocks = segment(record, settings)
    duplicates_path = directory / "duplicates.jsonl"
    prior_duplicates = []
    if duplicates_path.exists() and not replace_records:
        prior_duplicates = [json.loads(line) for line in
                            duplicates_path.read_text(encoding="utf-8").split("\n") if line.strip()]
    duplicate_keys = ("external_id", "source_uri", "content_hash", "duplicate_of")
    duplicates = {tuple(row[key] for key in duplicate_keys): row
                  for row in prior_duplicates + result.duplicates}
    stats = result.stats
    stats.update(
        raw_items=len(raw_items), outside_window=outside_window,
        over_limit=over_limit, selected_reviews=len(selected),
        repeated_external_id=repeated_external_id,
        records=len(result.records), blocks=sum(len(record.blocks) for record in result.records),
        dupe_rate=stats["exact_duplicates"] / len(selected) if selected else 0.0,
    )
    if stats["raw_items"] != sum(stats[key] for key in (
        "new_records", "too_short", "exact_duplicates", "skipped_existing", "outside_window",
        "repeated_external_id", "over_limit",
    )):
        raise RuntimeError(f"Ingest accounting mismatch: {stats}")
    stats.update(block_distribution(result.records))
    ratings_path = directory / "ratings.json"
    previous_ratings = json.loads(ratings_path.read_text(encoding="utf-8")) if ratings_path.exists() else {}
    ratings = join_ratings(result.records, raw_items, previous_ratings)
    stats["missing_ratings"] = sum(value is None for value in ratings.values())
    stats["missing_rating_share"] = stats["missing_ratings"] / len(ratings) if ratings else 0.0
    stats["fallbacks"] = drain_fallbacks()
    write_json_atomic(manifest_path, {
        "dataset": dataset, "source_type": next(iter(sources)),
        "raw_files": raw_files if replace_records else sorted(set(manifest.get("raw_files", [])) | set(raw_files)),
        "created_at": manifest.get("created_at", time.time()), "window_days": window_days,
        **({"start_date": start_date} if start_date else {}), **({"end_date": end_date} if end_date else {}),
        **({"selection": {"end": selection_end, "max_items": max_items,
                      "selected_reviews": len(selected), "available_reviews": available,
                      "source_exhausted": exhausted}} if replace_records else {}),
    })
    write_jsonl_atomic(records_path, result.records)
    write_jsonl_atomic(duplicates_path, [duplicates[key] for key in sorted(duplicates)])
    write_json_atomic(ratings_path, ratings)
    write_json_atomic(directory / "ingest_stats.json", stats)
    return stats
