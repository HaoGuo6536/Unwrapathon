"""Raw-span round trips, offset identity, and fail-closed theme membership."""

from copy import deepcopy

import pytest

from unwrapathon.contracts import Block, EvidenceRecord, Theme
from unwrapathon.ingest.normalise import normalise
from unwrapathon.ingest.spans import block_raw_span, build_member_spans


def record_with_blocks(raw, texts):
    record = EvidenceRecord(
        record_id="00000000-0000-0000-0000-000000000001", source_type="app_store",
        source_uri="https://example.org/review", content=normalise(raw), content_raw=raw,
        content_hash="fixture", timestamp_source=0, timestamp_ingested=0,
        provenance={"adapter": "fixture", "adapter_version": "1", "fetched_at": 0, "external_id": "1"})
    cursor = 0
    for ordinal, text in enumerate(texts):
        start = record.content.index(text, cursor)
        cursor = start + len(text)
        record.blocks.append(Block(block_id=f"b{ordinal}", record_id=record.record_id, ordinal=ordinal,
                                   char_start=start, char_end=cursor, text=text))
    return record


@pytest.mark.parametrize("raw,texts,expected", [
    ("First block. Second block.", ["First block.", "Second block."], ["First block.", "Second block."]),
    ("  Cafe\u0301\t\tplays\u200b well.\r\n\r\nOther\u2060 text.  ",
     ["Café plays well.", "Other text."], ["Cafe\u0301\t\tplays\u200b well.", "Other\u2060 text."]),
    ("\u1100\u1161\u11a8  sounds\r\n\tclear.", ["각 sounds clear."], ["\u1100\u1161\u11a8  sounds\r\n\tclear."]),
    ("Same\ttext. Same   text.", ["Same text.", "Same text."], ["Same\ttext.", "Same   text."]),
    ("a\u200b\u0301 and music.", ["á and music."], ["a\u200b\u0301 and music."]),
])
def test_exact_raw_round_trip(raw, texts, expected):
    record = record_with_blocks(raw, texts)
    before = deepcopy(record)
    actual = [block_raw_span(record, block) for block in record.blocks]
    assert actual == expected
    assert [normalise(span) for span in actual] == texts
    assert record == before


@pytest.mark.parametrize("change", [
    {"record_id": "other"}, {"char_start": -1}, {"char_end": 999},
    {"text": "wrong"}, {"char_start": 1, "char_end": 1},
])
def test_invalid_offsets_fail_closed(change):
    record = record_with_blocks("Original review text.", ["Original review text."])
    assert block_raw_span(record, record.blocks[0].model_copy(update=change)) is None
    record.content_raw = "The source changed."
    assert block_raw_span(record, record.blocks[0]) is None


def test_boundary_inside_canonical_composition_fails_closed():
    # A single raw character expands under NFC; its pieces cannot be claimed separately.
    record = record_with_blocks("\u0344 music.", [normalise("\u0344 music.")])
    block = record.blocks[0].model_copy(update={"char_end": 1, "text": record.content[:1]})
    assert block_raw_span(record, block) is None


def test_member_spans_are_ordered_and_missing_metadata_grants_nothing():
    record = record_with_blocks("First\tblock. Second block. Third block.",
                                ["First block.", "Second block.", "Third block."])
    record.blocks.reverse()
    theme = Theme(theme_id="theme", member_block_ids=["b2", "b0", "unknown"],
                  member_record_ids=[record.record_id, "missing"])
    before = deepcopy((theme, record))
    assert build_member_spans(theme, {record.record_id: record}) == {
        record.record_id: ["First\tblock.", "Third block."], "missing": []}
    assert (theme, record) == before
    theme.member_block_ids = []
    assert build_member_spans(theme, {record.record_id: record})[record.record_id] == []


def test_adjacent_member_blocks_merge_and_non_members_break_the_run():
    record = record_with_blocks("First\tblock.\r\n\r\nSecond block. Third block.",
                                ["First block.", "Second block.", "Third block."])
    spans = lambda *ids: build_member_spans(Theme(theme_id="t", member_block_ids=list(ids),
                                                 member_record_ids=[record.record_id]),
                                           {record.record_id: record})[record.record_id]
    assert spans("b0", "b1") == ["First\tblock.\r\n\r\nSecond block."]
    assert spans("b0", "b1", "b2") == ["First\tblock.\r\n\r\nSecond block. Third block."]
    assert spans("b0", "b2") == ["First\tblock.", "Third block."]
    assert spans("b1") == ["Second block."]


def _reference_raw_bounds(record, block):
    """The pre-cache implementation, verbatim, as the oracle for the cached one."""
    import unicodedata

    def positions(text):
        return [index for index, char in enumerate(text)
                for part in unicodedata.normalize("NFD", char)
                if not part.isspace() and part not in "\u200b\u200c\u200d\u2060\ufeff"]

    start, end = block.char_start, block.char_end
    if (block.record_id != record.record_id or not 0 <= start < end <= len(record.content)
            or record.content[start:end] != block.text
            or normalise(record.content_raw) != record.content):
        return None
    if record.content_raw == record.content:
        return start, end
    raw = positions(record.content_raw)
    left, right = len(positions(record.content[:start])), len(positions(record.content[:end]))
    if not 0 <= left < right <= len(raw):
        return None
    bounds = raw[left], raw[right - 1] + 1
    return bounds if normalise(record.content_raw[bounds[0]:bounds[1]]) == block.text else None


@pytest.mark.parametrize("raw", [
    "First block. Second block.",
    "  Cafe\u0301\t\tplays\u200b well.\r\n\r\nOther\u2060 text.  ",
    "\u1100\u1161\u11a8  sounds\r\n\tclear. \uac01 again\ufeff!",
    "a\u200b\u0301 and music. e\u0301\u0301 twice \u00e9.",
    "Plain text that needs no mapping at all.",
])
def test_cached_offset_maps_match_the_reference_for_every_block(raw):
    from unwrapathon.ingest.spans import _raw_bounds

    record = record_with_blocks(raw, [])
    content = record.content
    for start in range(len(content)):
        for end in range(start + 1, len(content) + 1):
            block = Block(block_id="b", record_id=record.record_id, ordinal=0,
                          char_start=start, char_end=end, text=content[start:end])
            assert _raw_bounds(record, block) == _reference_raw_bounds(record, block), (start, end)
    stale = Block(block_id="b", record_id=record.record_id, ordinal=0, char_start=0, char_end=3, text="zzz")
    assert _raw_bounds(record, stale) is None and _reference_raw_bounds(record, stale) is None
