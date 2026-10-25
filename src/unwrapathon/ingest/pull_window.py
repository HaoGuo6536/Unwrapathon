"""Windowed review pulls shared by the pull scripts (PLAN-020 D3).

A first pull covers [end - days, end], where end is now or the midnight after an end date. An extension pulls only the older part,
[now - days, coverage since), and merges it into the same day's raw file. A first pull
whose window holds more than max_items reviews can instead sample every day at one rate.
"""

import math
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from datetime import date as Date
from pathlib import Path
from threading import Lock

from unwrapathon.contracts import RawItem
from unwrapathon.ingest.cache import (
    extend_raw_cache,
    read_coverage,
    write_coverage,
    write_raw_cache,
)
from unwrapathon.io import read_jsonl
from unwrapathon.log import get_logger


def plan(target: Path, days: float, now: float, extend: bool,
         max_items: int | None) -> tuple[float, float, int | None] | None:
    """(since, until, remaining max_items), or None when there is nothing to pull."""
    logger = get_logger(__name__)
    since = now - days * 86400
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        return since, now, max_items
    if not extend:
        logger.info("cache exists, not fetching: %s", target)
        return None
    coverage = read_coverage(target)
    if coverage is None:
        logger.info("cache has no window record (a whole-window pull); not extending: %s", target)
        return None
    until = coverage["since"]
    if since >= until:
        logger.info("cache already covers %s days: %s", days, target)
        return None
    if max_items is not None:
        max_items -= len(read_jsonl(target, RawItem))
        if max_items <= 0:
            logger.info("cache already holds --max-items reviews: %s", target)
            return None
    return since, until, max_items


def fetch_windows(fetch: Callable[[float, float], Iterable[RawItem]], since: float, until: float,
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

        def on_total(total: int) -> None:
            nonlocal quota
            quota = round(total * rate)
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
            since: float, days: float, max_items: int | None, until: float | None = None) -> int:
    """Write or extend the day file, then record the oldest instant it now covers.

    until is the window's end when it stops before the pull time (an end date)."""
    if target.exists():
        until = until if until is not None else (read_coverage(target) or {}).get("until")
        count = extend_raw_cache(source, items, day, app=app)
    else:
        count = write_raw_cache(source, items, day, app=app)
    # A pull cut short by max_items covers back to its oldest kept review, not `since`.
    truncated = max_items is not None and len(items) >= max_items and items
    write_coverage(target, min(item.source_timestamp for item in items) if truncated else since, days, until)
    return count
