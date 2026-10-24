"""Windowed review pulls shared by the pull scripts (PLAN-020 D3).

A first pull covers [now - days, now]. An extension pulls only the older part,
[now - days, coverage since), and merges it into the same day's raw file.
"""

from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import date as Date
from pathlib import Path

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
    """Fetch equal sub-windows at once, then keep the newest max_items, newest first."""
    windows = max(1, windows)
    edges = [since + (until - since) * index / windows for index in range(windows + 1)]
    if windows == 1:
        batches = [list(fetch(since, until))]
    else:
        with ThreadPoolExecutor(windows) as pool:
            batches = list(pool.map(lambda pair: list(fetch(*pair)), zip(edges, edges[1:])))
    unique = {}
    for item in sorted((item for batch in batches for item in batch),
                       key=lambda item: (-item.source_timestamp, item.external_id)):
        unique.setdefault(item.external_id, item)
    items = list(unique.values())
    return items[:max_items] if max_items is not None else items


def publish(source: str, items: list[RawItem], day: Date, app: str | None, target: Path,
            since: float, days: float, max_items: int | None) -> int:
    """Write or extend the day file, then record the oldest instant it now covers."""
    if target.exists():
        count = extend_raw_cache(source, items, day, app=app)
    else:
        count = write_raw_cache(source, items, day, app=app)
    # A pull cut short by max_items covers back to its oldest kept review, not `since`.
    truncated = max_items is not None and len(items) >= max_items and items
    write_coverage(target, min(item.source_timestamp for item in items) if truncated else since, days)
    return count
