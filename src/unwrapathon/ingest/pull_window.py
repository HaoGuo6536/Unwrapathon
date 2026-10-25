"""Windowed review pulls shared by the pull scripts (PLAN-020 D3).

A first pull covers [end - days, end], where end is now or the midnight after an end date. An extension pulls only the older part,
[now - days, coverage since), and merges it into the same day's raw file. A first pull
whose window holds more than max_items reviews can instead sample every day at one rate.
"""

import hashlib
import json
import math
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from datetime import date as Date
from itertools import pairwise
from pathlib import Path
from threading import Lock

from unwrapathon.contracts import RawItem
from unwrapathon.ingest.cache import (
    extend_raw_cache,
    read_coverage,
    write_coverage,
    write_raw_cache,
)
from unwrapathon.io import read_jsonl, write_jsonl_atomic
from unwrapathon.log import get_logger


def plan(target: Path, days: float, now: float, extend: bool,
         max_items: int | None) -> tuple[float, float, int | None] | None:
    """(since, until, remaining max_items), or None when there is nothing to pull."""
    logger = get_logger(__name__)
    since = max(0, now - days * 86400)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        return since, now, max_items
    if not extend:
        logger.info("cache exists, not fetching: %s", target)
        return None
    coverage = read_coverage(target)
    if coverage is None:
        logger.info("cache coverage is unknown; fetching the requested window: %s", target)
        return since, now, max_items
    until = coverage["since"]
    if since >= until:
        logger.info("cache already covers %s days: %s", days, target)
        return None
    if max_items is not None:
        existing = read_jsonl(target, RawItem)
        max_items -= len(existing)
        if max_items <= 0:
            logger.info("cache already holds --max-items reviews: %s", target)
            return None
        # Steam's end timestamp is inclusive. Budget for cached boundary reviews
        # so increasing a cap by one can still retrieve one genuinely new review.
        if existing and existing[0].source_type.value == "steam":
            max_items += sum(item.source_timestamp == until for item in existing)
    return since, until, max_items


def fetch_windows(fetch: Callable[[float, float], Iterable[RawItem]], since: float, until: float,
                  windows: int, max_items: int | None, *, checkpoint_dir: Path | None = None,
                  fetch_limited: Callable[[float, float, int], Iterable[RawItem]] | None = None) -> list[RawItem]:
    """Fetch date windows; budget-aware capped pulls consume newest windows first.

    Independent full-window pulls may run concurrently. A cap cannot be handed to
    every worker: older windows would consume it before newer reviews are known.
    """
    if fetch_limited is None and checkpoint_dir is None:
        return _stream_windows(fetch, since, until, windows, max_items)
    windows = max(1, windows)
    edges = [since + (until - since) * index / windows for index in range(windows + 1)]
    if checkpoint_dir is not None:
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        # Stable UTC boundaries allow same-day retries to reuse the interior windows
        # even when the requested start/end have advanced a few seconds.
        if until - since >= windows * 86400:
            edges = [since, *(int(edge // 86400) * 86400 for edge in edges[1:-1]), until]

    def batch(pair, budget=max_items):
        start, end = pair
        key = hashlib.sha256(json.dumps([start, end, budget]).encode()).hexdigest()
        target = checkpoint_dir / f"{key}.jsonl" if checkpoint_dir is not None else None
        candidates = [target] if target is not None else []
        # Existing completed parallel checkpoints may have a larger cap. Their
        # newest prefix is valid for this window's smaller remaining budget too.
        if checkpoint_dir is not None and budget != max_items:
            previous = hashlib.sha256(json.dumps([start, end, max_items]).encode()).hexdigest()
            candidates.append(checkpoint_dir / f"{previous}.jsonl")
        cached = next((path for path in candidates if path.exists()), None)
        if cached is not None:
            items = sorted(read_jsonl(cached, RawItem), key=lambda row: (-row.source_timestamp, row.external_id))
            items = items[:budget] if budget is not None else items
            get_logger(__name__).info("Steam fetch window %d:%d: %d reviews; 0 pages (cached)",
                                      int(start), int(end), len(items))
            return items
        items = list(fetch_limited(start, end, budget) if fetch_limited is not None and budget is not None
                     else fetch(start, end))
        if target is not None:
            # Only validated, completed enumerations become reusable checkpoints.
            write_jsonl_atomic(target, items)
        return items

    if fetch_limited is not None and max_items is not None:
        unique = {}
        for start, end in reversed(list(pairwise(edges))):
            remaining = max_items - len(unique)
            if remaining <= 0:
                break
            # Steam's inclusive end repeats IDs already collected at a boundary.
            overlap = sum(start <= row.source_timestamp <= end for row in unique.values())
            for row in batch((start, end), remaining + overlap):
                unique.setdefault(row.external_id, row)
        return sorted(unique.values(), key=lambda row: (-row.source_timestamp, row.external_id))[:max_items]

    if windows == 1:
        batches = [batch((since, until))]
    else:
        with ThreadPoolExecutor(windows) as pool:
            batches = list(pool.map(batch, pairwise(edges)))
    unique = {}
    for item in sorted((item for batch in batches for item in batch),
                       key=lambda item: (-item.source_timestamp, item.external_id)):
        unique.setdefault(item.external_id, item)
    return list(unique.values())


def _stream_windows(fetch: Callable[[float, float], Iterable[RawItem]], since: float, until: float,
                  windows: int, max_items: int | None) -> list[RawItem]:
    """Fetch equal sub-windows at once, then keep the newest max_items, newest first.

    fetch must yield newest first. A window stops at max_items, or once the newer windows
    already hold max_items reviews, since none of its older ones could then be kept.
    """
    windows = max(1, windows)
    edges = [until - (until - since) * index / windows for index in range(windows + 1)]
    counts, done = [0] * windows, [False] * windows
    failed = False
    lock = Lock()

    def covered(index: int) -> bool:
        """Whether newer windows already hold max_items reviews; the caller holds the lock."""
        total = 0
        for newer in range(index + 1):
            total += counts[newer]
            if max_items is not None and total >= max_items:
                return True
            if not done[newer]:
                return False
        return False

    def run(index: int) -> list[RawItem]:
        nonlocal failed
        start, end = edges[index + 1], edges[index]
        batch = []
        try:
            for item in fetch(start, end):
                # Edges are inclusive, so a review on one belongs to the newer window only.
                if index and item.source_timestamp >= end:
                    continue
                batch.append(item)
                with lock:
                    counts[index] = len(batch)
                    if failed or covered(index):
                        break
        except BaseException:
            with lock:
                failed = True  # Stop the other windows instead of finishing them for nothing.
            raise
        with lock:
            done[index] = True
        return batch

    if windows == 1:
        batches = [run(0)]
    else:
        with ThreadPoolExecutor(windows) as pool:
            batches = list(pool.map(run, range(windows)))
    items = _newest_first(batches)
    return items[:max_items] if max_items is not None else items


def day_edges(since: float, until: float) -> list[float]:
    """until, each UTC midnight after since, then since: the temporal stage's daily buckets."""
    edges = [until]
    midnight = (math.ceil(until / 86400) - 1) * 86400
    while midnight > since:
        edges.append(float(midnight))
        midnight -= 86400
    return [*edges, since]


def sample_days(fetch: Callable[[float, float, Callable[[int], None]], Iterable[RawItem]],
                since: float, until: float, rate: float, workers: int) -> list[RawItem]:
    """Keep about `rate` of every UTC day's reviews (each day's newest), newest first.

    One rate for every day keeps each day's theme shares and relative volume, which the
    daily temporal buckets compare. fetch(start, end, on_total) yields newest first and calls
    on_total with the day's total before its first review, so most days take one request.
    """
    edges = day_edges(since, until)
    failed = False

    def run(index: int) -> list[RawItem]:
        nonlocal failed
        start, end = edges[index + 1], edges[index]
        quota = 0

        def on_total(total: int) -> int:
            nonlocal quota
            quota = round(total * rate)
            return quota
        batch = []
        try:
            for item in fetch(start, end, on_total):
                if index and item.source_timestamp >= end:
                    continue  # A review on a midnight belongs to the newer day.
                if failed or len(batch) >= quota:
                    break
                batch.append(item)
                if len(batch) >= quota:
                    break  # Stop before the next page is requested.
        except BaseException:
            failed = True  # Stop the other days instead of finishing them for nothing.
            raise
        return batch

    with ThreadPoolExecutor(max(1, workers)) as pool:
        return _newest_first(pool.map(run, range(len(edges) - 1)))


def _newest_first(batches: Iterable[list[RawItem]]) -> list[RawItem]:
    unique = {}
    for item in sorted((item for batch in batches for item in batch),
                       key=lambda item: (-item.source_timestamp, item.external_id)):
        unique.setdefault(item.external_id, item)
    return list(unique.values())


def end_of(end_date: Date | None, now: float) -> float:
    """A window's end: the midnight after its inclusive end date, never later than now."""
    if end_date is None:
        return now
    return min(now, datetime.combine(end_date, datetime.min.time(), UTC).timestamp() + 86400)


def publish(source: str, items: list[RawItem], day: Date, app: str | None, target: Path,
            since: float, days: float, max_items: int | None, until: float | None = None,
            sample: dict | None = None) -> int:
    """Write or extend the day file, then record the oldest instant it now covers.

    until is the window's end when it stops before the pull time (an end date); sample
    marks a day-sampled pull (see write_coverage)."""
    if target.exists():
        until = until if until is not None else (read_coverage(target) or {}).get("until")
        count = extend_raw_cache(source, items, day, app=app)
    else:
        count = write_raw_cache(source, items, day, app=app)
    # A pull cut short by max_items covers back to its oldest kept review, not `since`.
    truncated = max_items is not None and len(items) >= max_items and items
    write_coverage(target, min(item.source_timestamp for item in items) if truncated else since, days, until,
                   sample)
    return count
