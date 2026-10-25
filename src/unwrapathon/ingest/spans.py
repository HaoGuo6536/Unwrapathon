"""Pure, fail-closed mapping from normalised block offsets to original evidence."""

import unicodedata
from array import array
from collections.abc import Mapping
from functools import lru_cache

from unwrapathon.contracts import Block, EvidenceRecord, Theme
from unwrapathon.ingest.normalise import normalise

_IGNORED = "\u200b\u200c\u200d\u2060\ufeff"


def _countable(char: str) -> int:
    # Like temporal/drift_readout.py's block_quote, count decomposed non-space
    # code points so NFC composition (including Hangul) does not shift offsets.
    return sum(1 for part in unicodedata.normalize("NFD", char)
               if not part.isspace() and part not in _IGNORED)


def _positions(text: str) -> list[int]:
    return [index for index, char in enumerate(text) for _ in range(_countable(char))]


# Label, purity, group, report and Unwrapped map the same records' blocks tens of
# thousands of times per build, so the per-record work is computed once (pure on its
# string arguments, so caching cannot change a result).
@lru_cache(maxsize=16384)
def _round_trips(raw: str, content: str) -> bool:
    return normalise(raw) == content


@lru_cache(maxsize=8192)
def _offset_maps(raw: str, content: str) -> tuple[array, array]:
    """Raw indices of countable code points, and countable code points before each content offset."""
    prefix = array("i", [0])
    for char in content:
        prefix.append(prefix[-1] + _countable(char))
    return array("i", _positions(raw)), prefix


def _raw_bounds(record: EvidenceRecord, block: Block) -> tuple[int, int] | None:
    start, end = block.char_start, block.char_end
    if (block.record_id != record.record_id or not 0 <= start < end <= len(record.content)
            or record.content[start:end] != block.text
            or not _round_trips(record.content_raw, record.content)):
        return None
    if record.content_raw == record.content:
        return start, end
    positions, prefix = _offset_maps(record.content_raw, record.content)
    left, right = prefix[start], prefix[end]
    if not 0 <= left < right <= len(positions):
        return None
    bounds = positions[left], positions[right - 1] + 1
    return bounds if normalise(record.content_raw[bounds[0]:bounds[1]]) == block.text else None


def block_raw_span(record: EvidenceRecord, block: Block) -> str | None:
    """Return the exact raw substring at these offsets, never another occurrence.

    Ingestion can remove zero-width characters and collapse whitespace as well as
    compose Unicode. Require both the full record and the extracted span to round
    trip through that same normaliser. A boundary inside a composition fails closed.
    """
    bounds = _raw_bounds(record, block)
    return None if bounds is None else record.content_raw[bounds[0]:bounds[1]]


def build_member_spans(theme: Theme, records: Mapping[str, EvidenceRecord]) -> dict[str, list[str]]:
    """Original member-block texts in offset order, also for a topic union theme.

    Adjacent member blocks merge into one span (with the raw text between them), so
    a wholly owned record can be quoted across its internal block boundaries. A
    non-member or unmappable block always breaks the run.
    Missing records, missing blocks and inexact mappings grant no quoting scope.
    Empty entries are intentional: a member record with no usable span fails closed.
    """
    members = set(theme.member_block_ids)
    result: dict[str, list[str]] = {}
    for record_id in sorted(set(theme.member_record_ids)):
        spans = result[record_id] = []
        record = records.get(record_id)
        if record is None:
            continue
        runs: list[list[tuple[Block, tuple[int, int]]]] = [[]]
        for block in sorted(record.blocks, key=lambda block: (block.char_start, block.char_end, block.block_id)):
            bounds = _raw_bounds(record, block) if block.block_id in members else None
            if bounds is None:
                runs.append([])
            else:
                runs[-1].append((block, bounds))
        for run in filter(None, runs):
            merged = record.content_raw[run[0][1][0]:run[-1][1][1]]
            if len(run) > 1 and normalise(merged) == record.content[run[0][0].char_start:run[-1][0].char_end]:
                spans.append(merged)
            else:
                spans.extend(record.content_raw[start:end] for _, (start, end) in run)
    return result
