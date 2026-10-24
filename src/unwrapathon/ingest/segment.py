"""Sentence/paragraph packing with offsets into normalised evidence content."""

import re
from collections.abc import Iterable, Iterator
from statistics import median
from typing import Any

from unwrapathon.config import Settings
from unwrapathon.contracts import Block, EvidenceRecord
from unwrapathon.log import get_logger

logger = get_logger(__name__)


def _spans(content: str, limit: int, min_chars: int = 0) -> Iterator[tuple[int, int, bool]]:
    start = 0
    paragraph_before = False
    boundaries = [(match.start(), match.end(), "\n\n" in match.group())
                  for match in re.finditer(r"\n\n|(?<=[.!?])\s+", content)]
    boundaries.append((len(content), len(content), False))
    for end, next_start, paragraph_after in boundaries:
        while start < end and content[start].isspace():
            start += 1
        while end > start and content[end - 1].isspace():
            end -= 1
        while end - start > limit:
            cut = content.rfind(" ", start + 1, start + limit + 1)
            # A space too near the start would leave a tiny fragment; cut hard instead.
            if cut <= start or cut - start < min_chars:
                cut = start + limit
            cut_end = cut
            while cut_end > start and content[cut_end - 1].isspace():
                cut_end -= 1
            yield start, cut_end, paragraph_before
            paragraph_before = False
            start = cut
            while start < end and content[start].isspace():
                start += 1
        if start < end:
            yield start, end, paragraph_before
        start = next_start
        paragraph_before = paragraph_after


def segment(record: EvidenceRecord, settings: Settings | None = None) -> list[Block]:
    if settings is None:
        settings = Settings()
    if settings.block_max_chars < 1:
        raise ValueError("block_max_chars must be positive")
    content = record.content
    ranges: list[tuple[int, int]] = []
    if len(content) <= settings.single_block_max_chars:
        ranges.append((0, len(content)))
    else:
        start: int | None = None
        end = 0
        for span_start, span_end, paragraph_before in _spans(content, settings.block_max_chars,
                                                             settings.block_min_chars):
            if start is not None and (
                span_end - start > settings.block_max_chars
                or (paragraph_before and end - start >= settings.block_min_chars)
            ):
                ranges.append((start, end))
                start = None
            if start is None:
                start = span_start
            end = span_end
        if start is not None:
            ranges.append((start, end))
    if len(ranges) > 1:
        previous_start, _ = ranges[-2]
        last_start, last_end = ranges[-1]
        if (last_end - last_start < settings.block_min_chars
                and last_end - previous_start <= settings.block_max_chars):
            ranges[-2:] = [(previous_start, last_end)]
    return [Block(
        block_id=f"{record.record_id}:{ordinal}", record_id=record.record_id,
        ordinal=ordinal, char_start=start, char_end=end, text=content[start:end], theme_id=None,
    ) for ordinal, (start, end) in enumerate(ranges)]


def block_distribution(records: Iterable[EvidenceRecord]) -> dict[str, Any]:
    histogram = dict.fromkeys([str(n) for n in range(1, 7)] + [">6"], 0)
    lengths: list[int] = []
    for record in records:
        count = len(record.blocks)
        if count:
            histogram[str(count) if count <= 6 else ">6"] += 1
        lengths.extend(len(block.text) for block in record.blocks)
    stats = {
        "blocks_per_record": histogram,
        "block_length": {
            "min": min(lengths) if lengths else 0,
            "median": median(lengths) if lengths else 0,
            "max": max(lengths) if lengths else 0,
        },
    }
    logger.info("Blocks per record: %s; block length min/median/max: %s",
                histogram, stats["block_length"])
    return stats
