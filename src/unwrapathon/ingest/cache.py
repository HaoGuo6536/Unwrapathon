"""Write-once raw JSONL cache with cooperative concurrent-writer exclusion."""

from collections.abc import Iterable, Iterator
from datetime import date as Date

from unwrapathon.contracts import RawItem, SourceType
from unwrapathon.io import write_jsonl_atomic
from unwrapathon.log import get_logger
from unwrapathon.paths import raw_path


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
