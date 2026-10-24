"""UTC day/week counts, excluding near-duplicates but retaining all theme rows."""

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord, Theme
from unwrapathon.ingest.near_dupe import is_countable


@dataclass(frozen=True)
class Buckets:
    bucket_seconds: int
    origin: float
    n: NDArray[np.int64]
    N: NDArray[np.int64]
    theme_ids: list[str]
    latest_bucket: int

    def bucket_counts(self, theme_id: str) -> dict[int, int]:
        """Sparse counts for one theme; no zero-valued entries."""
        row = self.n[self.theme_ids.index(theme_id)]
        return {int(t): int(row[t]) for t in np.flatnonzero(row)}


def bucketise(
    themes: list[Theme], records: list[EvidenceRecord], source_type: str,
    settings: Settings, bucket: str | None = None,
) -> Buckets:
    """Count distinct record IDs; unassigned records still contribute to N."""
    if bucket is None:
        if source_type not in settings.bucket_days:
            raise ValueError(f"No bucket_days configured for source {source_type!r}")
        days = settings.bucket_days[source_type]
    elif bucket in ("day", "week"):
        days = 1 if bucket == "day" else 7
    else:
        raise ValueError("bucket must be None, 'day' or 'week'")
    if days not in (1, 7):
        raise ValueError("bucket_days must be 1 or 7")
    seconds = int(days * 86400)
    theme_ids = [theme.theme_id for theme in themes]
    if len(set(theme_ids)) != len(theme_ids):
        raise ValueError("theme_ids must be unique")
    by_id = {record.record_id: record for record in records}
    if len(by_id) != len(records):
        raise ValueError("record_ids must be unique")
    for theme in themes:
        missing = set(theme.member_record_ids) - by_id.keys()
        if missing:
            raise ValueError(f"Theme {theme.theme_id!r} has missing record IDs: {sorted(missing)}")
    countable = [record for record in by_id.values() if is_countable(record)]
    if not countable:
        raise ValueError("No countable records to bucketise")
    timestamps = np.array([record.timestamp_source for record in countable])
    if not np.isfinite(timestamps).all():
        raise ValueError("Countable timestamps must be finite")
    # Integer arithmetic, not datetime: fromtimestamp rounds to whole microseconds, which
    # can push a record just before midnight into the next day and give it index -1.
    day0 = math.floor(float(timestamps.min()) / 86400)
    if days == 7:
        day0 -= (day0 + 3) % 7  # 1970-01-01 was a Thursday; step back to Monday.
    origin = float(day0 * 86400)
    indices = np.floor((timestamps - origin) / seconds).astype(np.int64)
    latest = int(indices.max())
    record_buckets = {record.record_id: int(t) for record, t in zip(countable, indices, strict=True)}
    N = np.bincount(indices, minlength=latest + 1).astype(np.int64)
    n = np.zeros((len(themes), latest + 1), dtype=np.int64)
    for i, theme in enumerate(themes):
        for record_id in set(theme.member_record_ids):
            if record_id in record_buckets:
                n[i, record_buckets[record_id]] += 1
    return Buckets(seconds, origin, n, N, theme_ids, latest)
