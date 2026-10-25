"""Write-once raw JSONL cache with cooperative concurrent-writer exclusion.

PLAN-020 D3: a day's file can also be extended with an older window. A sidecar
`<date>.window.json` records the oldest instant the file covers.
"""

import json
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from datetime import date as Date
from pathlib import Path

from unwrapathon.contracts import RawItem, SourceType
from unwrapathon.io import read_jsonl, write_json_atomic, write_jsonl_atomic
from unwrapathon.log import get_logger
from unwrapathon.paths import raw_path


def coverage_path(target: Path) -> Path:
    return target.with_name(target.stem + ".window.json")


def read_coverage(target: Path) -> dict | None:
    """{"since": unix seconds, "days": requested window} or None (older, whole-window pulls).

    A pull that ends before its pull time (an end date) also records "until"."""
    try:
        data = json.loads(coverage_path(target).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) and isinstance(data.get("since"), (int, float)) else None
    except (OSError, ValueError):
        return None


def coverage_until(target: Path, coverage: dict, now: float) -> float:
    """Where a windowed file's coverage ends: its recorded "until", else its pull time.

    Files are named for the day they were pulled, so an older file ends no later than
    the midnight after that day."""
    if isinstance(coverage.get("until"), (int, float)):
        return coverage["until"]
    try:
        label = datetime.combine(Date.fromisoformat(target.stem), datetime.min.time(), UTC)
    except ValueError:
        return now
    return min(now, label.timestamp() + 86400)


def pulled_days(raw_files, now: float) -> int | None:
    """Whole days that every windowed raw file covers; None if any is a whole pull."""
    days = []
    for name in raw_files:
        coverage = read_coverage(Path(name))
        if coverage is None:
            return None
        days.append((coverage_until(Path(name), coverage, now) - coverage["since"]) / 86400)
    return int(min(days)) if days else None


def write_coverage(target: Path, since: float, days: float, until: float | None = None,
                   sample: dict | None = None) -> None:
    """sample is {"rate", "max_items"} when the pull kept one share of every day's reviews:
    the window is spanned but not complete, and the sample fits only that window and limit."""
    write_json_atomic(coverage_path(target), {"since": since, "days": days,
                                              **({"until": until} if until is not None else {}),
                                              **({"sample": sample} if sample is not None else {})})


def discard_raw_cache(target: Path) -> None:
    """Remove a day file and its window record so the next pull writes it afresh."""
    lock = target.with_suffix(".jsonl.lock")
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        raise FileExistsError(
            f"pull lock {lock} is held; delete it if no other pull is running"
        ) from None
    try:
        coverage_path(target).unlink(missing_ok=True)
        target.unlink(missing_ok=True)
    finally:
        lock.unlink()
    get_logger(__name__).info("discarded %s", target)


def extend_raw_cache(source: str | SourceType, items: Iterable[RawItem], date: Date | str,
                     app: str | None = None) -> int:
    """Merge an older window into an existing day file; existing items always win."""
    target = raw_path(SourceType(source).value, date, app=app)
    lock = target.with_suffix(".jsonl.lock")
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        raise FileExistsError(
            f"pull lock {lock} is held; delete it if no other pull is running"
        ) from None
    try:
        existing = read_jsonl(target, RawItem)
        seen = {item.external_id for item in existing}
        added = []
        for item in items:
            if item.source_type != SourceType(source):
                raise ValueError("Raw item source_type does not match cache source")
            if item.external_id not in seen:
                seen.add(item.external_id)
                added.append(item)
        if added:
            write_jsonl_atomic(target, existing + added)
    finally:
        lock.unlink()
    get_logger(__name__).info("extended %s with %d older items", target, len(added))
    return len(added)


def write_raw_cache(source: str | SourceType, items: Iterable[RawItem], date: Date | str,
                    app: str | None = None) -> int:
    target = raw_path(SourceType(source).value, date, app=app)
    if target.exists():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    lock = target.with_suffix(".jsonl.lock")
    count = 0
    oldest = newest = None

    def counted() -> Iterator[RawItem]:
        nonlocal count, oldest, newest
        for item in items:
            if item.source_type != SourceType(source):
                raise ValueError("Raw item source_type does not match cache source")
            timestamp = item.source_timestamp
            oldest = timestamp if oldest is None else min(oldest, timestamp)
            newest = timestamp if newest is None else max(newest, timestamp)
            count += 1
            yield item

    # The shared atomic writer replaces files; serialize cache writers and recheck
    # under an exclusive lock so a second same-day pull cannot overwrite the first.
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        raise FileExistsError(
            f"pull lock {lock} is held; delete it if no other pull is running"
        ) from None
    try:
        if target.exists():
            raise FileExistsError(target)
        write_jsonl_atomic(target, counted())
    finally:
        lock.unlink()
    get_logger(__name__).info(
        "wrote %d items to %s; oldest=%s newest=%s (unix seconds)",
        count, target, oldest, newest,
    )
    return count
