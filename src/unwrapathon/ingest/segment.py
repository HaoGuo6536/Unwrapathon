"""Sentence/paragraph packing with offsets into normalised evidence content."""

import re
from collections.abc import Iterable, Iterator
from itertools import pairwise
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
    if settings.segmenter == "rules":
        ranges = []
        bounds = [0, *(offset for offset, _ in topic_cuts(content, settings)), len(content)]
        for start, end in pairwise(bounds):
            start, end = _strip(content, start, end)
            if start < end:
                ranges.extend((start + a, start + b) for a, b in _length_ranges(content[start:end], settings))
    elif settings.segmenter == "length":
        ranges = _length_ranges(content, settings)
    else:
        raise ValueError("segmenter must be length or rules")
    return [Block(
        block_id=f"{record.record_id}:{ordinal}", record_id=record.record_id,
        ordinal=ordinal, char_start=start, char_end=end, text=content[start:end], theme_id=None,
    ) for ordinal, (start, end) in enumerate(ranges)]


def _length_ranges(content: str, settings: Settings) -> list[tuple[int, int]]:
    """Sentence/paragraph packing into 40–300-character blocks (the default segmenter)."""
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
    return ranges


# PLAN-023: opt-in topic cuts at high-precision cues. Normalisation turns single line
# breaks into spaces, so list markers are matched inline, not at line starts.
_HEADER = r"(?:pros?|cons?|positives?|negatives?|the good|the bad|the ugly|edit|update|tl;?dr)\s*:"
_BULLETS = "☐☑☒✓✔✗✘❌✅•▪►"
_TRANSITION = (r"(?:my only (?:complaint|gripe|issue|problem|criticism)|the only (?:thing|problem|issue|"
               r"downside|complaint|gripe|negative|criticism)|other than that|apart from that|aside from that|"
               r"on the other hand|that said|that being said|another (?:thing|issue|problem|complaint|gripe))\b")
_STRONG = (  # In priority order: the first cue found at an offset names the cut.
    ("header", re.compile(r"(?i)(?<![^\s.!?,;:])(" + _HEADER + ")")),
    ("bullet", re.compile("([" + _BULLETS + "])")),
    ("transition", re.compile(r"(?i)(?<=[.!?])\s+(" + _TRANSITION + ")")),
    ("paragraph", re.compile(r"\n\n\s*(\S)")),
)
_CONTRAST = re.compile(r"(?i)(?<![^\s,;.!?(])(but|however)\b(?!\s+also\b)")
_NOT_CONTRAST = re.compile(r"(?i)\b(?:nothing|anything|all|not only)$")  # "nothing but fun" is one point


def _strip(content: str, start: int, end: int) -> tuple[int, int]:
    while start < end and content[start].isspace():
        start += 1
    while end > start and content[end - 1].isspace():
        end -= 1
    return start, end


def topic_cuts(content: str, settings: Settings) -> list[tuple[int, str]]:
    """Rule cut offsets (where each new part starts) and the cue that made each one.

    Strong cues always cut, but a part under block_min_chars joins its next part (the
    last joins the previous), so headers stay with their content. "but"/"however" cut
    only when both sides of the containing part keep block_min_chars.
    """
    minimum = settings.block_min_chars
    first, _ = _strip(content, 0, len(content))
    cues: dict[int, str] = {}
    for name, pattern in _STRONG:
        for match in pattern.finditer(content):
            offset = match.start(1)
            if first < offset < len(content):
                cues.setdefault(offset, name)
    cuts = sorted(cues.items())

    def parts(cuts):
        bounds = [0, *(offset for offset, _ in cuts), len(content)]
        return [_strip(content, a, b) for a, b in pairwise(bounds)]

    merged = True
    while merged and cuts:
        merged = False
        for index, (start, end) in enumerate(parts(cuts)):
            if end - start < minimum:
                del cuts[index if index < len(cuts) else index - 1]
                merged = True
                break
    for match in _CONTRAST.finditer(content):
        offset = match.start(1)
        if _NOT_CONTRAST.search(content[:offset].rstrip(" ,;")) or any(o == offset for o, _ in cuts):
            continue
        for start, end in parts(cuts):
            if start < offset < end:
                left, right = _strip(content, start, offset), _strip(content, offset, end)
                if left[1] - left[0] >= minimum and right[1] - right[0] >= minimum:
                    cuts = sorted([*cuts, (offset, match.group(1).lower())])
                break
    return cuts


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
