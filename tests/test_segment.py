"""Segmentation offsets, packing limits, paragraph boundaries, and distributions."""

import re
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import pytest

from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord, RawItem
from unwrapathon.ingest.ingest import ingest
from unwrapathon.ingest.normalise import normalise
from unwrapathon.ingest.segment import block_distribution, segment
from unwrapathon.io import read_jsonl

FIXTURE = Path(__file__).parent / "fixtures" / "raw_sample.jsonl"


def record_for(text: str) -> EvidenceRecord:
    item = read_jsonl(FIXTURE, RawItem)[0].model_copy(update={"text": text})
    return ingest([item]).records[0]


def test_offsets_round_trip() -> None:
    record = next(record for record in ingest(read_jsonl(FIXTURE, RawItem)).records
                  if record.provenance.external_id == "long")
    blocks = segment(record)
    assert "\n\n" in record.content and len(record.content) > 280
    assert 3 <= len(blocks) <= 6
    for ordinal, block in enumerate(blocks):
        assert record.content[block.char_start:block.char_end] == block.text
        assert block.block_id == f"{record.record_id}:{ordinal}"
        assert block.record_id == record.record_id and block.ordinal == ordinal
        assert block.theme_id is None and block.embedding is None
    # Every non-whitespace character is covered, without overlap or truncation.
    assert re.sub(r"\s+", "", "".join(block.text for block in blocks)) == re.sub(r"\s+", "", record.content)
    assert all(left.char_end <= right.char_start for left, right in pairwise(blocks))


@pytest.mark.parametrize("text", ["x" * 20, "x" * 280, "x" * 281, "x" * 301,
                                     "x" * 1000, "word " * 300, "A sentence! " * 120])
def test_block_bounds(text: str) -> None:
    record = record_for(text)
    blocks = segment(record)
    if len(record.content) <= 280:
        assert len(blocks) == 1 and blocks[0].text == record.content
    else:
        assert all(0 < len(block.text) <= 300 for block in blocks)
    assert "".join(block.text for block in blocks).replace(" ", "") == record.content.replace(" ", "")


def test_greedy_sentence_packing() -> None:
    text = ("a" * 98 + ". ") * 4
    blocks = segment(record_for(text))
    assert [len(block.text) for block in blocks] == [299, 99]


def test_paragraph_break_respects_minimum() -> None:
    settings = replace(Settings(), single_block_max_chars=20, block_min_chars=40)
    assert [block.text for block in segment(record_for("a" * 40 + "\n\n" + "b" * 50), settings)] == ["a" * 40, "b" * 50]
    short_paragraph = "a" * 39 + "\n\n" + "b" * 50
    assert [block.text for block in segment(record_for(short_paragraph), settings)] == [short_paragraph]


def test_long_span_cuts_at_last_space() -> None:
    text = "a" * 250 + " " + "b" * 80
    blocks = segment(record_for(text))
    assert [block.text for block in blocks] == ["a" * 250, "b" * 80]


@pytest.mark.parametrize("normalised", [False, True])
def test_hard_cut_trims_whitespace_edges(normalised: bool) -> None:
    text = "a" * 299 + "\xa0 " + "b" * 50
    record = record_for(text)
    record.content = normalise(text) if normalised else text
    blocks = segment(record)
    assert [block.text for block in blocks] == ["a" * 299, "b" * 50]
    for block in blocks:
        assert block.text == block.text.strip()
        assert record.content[block.char_start:block.char_end] == block.text


@pytest.mark.parametrize("sentence", ["Sentence one is long enough to matter.",
                                      "Sentence one is long enough to matter here."])
def test_short_final_block_merges_back(sentence: str) -> None:
    record = record_for(normalise((sentence + "\n\nHi.\n\n") * 8))
    blocks = segment(record)
    assert all(40 <= len(block.text) <= 300 for block in blocks)
    assert blocks[-1].text.endswith("\n\nHi.")
    for ordinal, block in enumerate(blocks):
        assert block.ordinal == ordinal and block.block_id == f"{record.record_id}:{ordinal}"
        assert record.content[block.char_start:block.char_end] == block.text
    assert re.sub(r"\s+", "", "".join(block.text for block in blocks)) == re.sub(r"\s+", "", record.content)


def test_short_final_block_kept_when_merge_exceeds_limit() -> None:
    record = record_for("a" * 299 + "\n\nHi.")
    assert [block.text for block in segment(record)] == ["a" * 299, "Hi."]


def test_settings_control_segmentation() -> None:
    record = record_for("word " * 30)
    settings = replace(Settings(), single_block_max_chars=25, block_min_chars=10, block_max_chars=50)
    assert all(len(block.text) <= 50 for block in segment(record, settings))
    assert len(segment(record)) == 1
    with pytest.raises(ValueError, match="block_max_chars"):
        segment(record, replace(settings, block_max_chars=0))


def test_distribution_over_six_and_empty() -> None:
    record = record_for("x" * 2001)
    record.blocks = segment(record)
    stats = block_distribution([record])
    assert stats["blocks_per_record"][">6"] == 1
    assert sum(stats["blocks_per_record"].values()) == 1
    assert stats["block_length"] == {"min": 201, "median": 300, "max": 300}
    assert block_distribution([])["block_length"] == {"min": 0, "median": 0, "max": 0}


def test_hard_cut_does_not_leave_tiny_first_block() -> None:
    from unwrapathon.contracts import EvidenceRecord, Provenance, SourceType

    content = "a b" + "c" * 400
    record = EvidenceRecord(
        record_id="r", source_type=SourceType.APP_STORE, source_uri="https://x.test/r",
        content=content, content_raw=content, content_hash="h", timestamp_source=0.0,
        timestamp_ingested=0.0,
        provenance=Provenance(adapter="app_store", adapter_version="1", fetched_at=0.0,
                              external_id="r"),
    )
    blocks = segment(record, Settings())
    assert all(len(b.text) >= Settings().block_min_chars for b in blocks[:-1])
    assert all(content[b.char_start:b.char_end] == b.text for b in blocks)
