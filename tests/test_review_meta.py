"""A1 joins by provenance, preserves nulls and never invents Steam stars."""

import json

import pytest

from unwrapathon.contracts import EvidenceRecord, Provenance
from unwrapathon.io import write_json_atomic, write_jsonl_atomic
from unwrapathon.report.review_meta import (
    build_review_meta,
    polarity,
    write_review_meta,
)


def record(i, source="app_store", external=None, duplicate=None):
    return EvidenceRecord(record_id=f"00000000-0000-0000-0000-{i:012d}", source_type=source,
                          source_uri="https://example.org/review", content="The same retained review text.",
                          content_raw="The same retained review text.", content_hash=str(i),
                          timestamp_source=0, timestamp_ingested=0, near_duplicate_of=duplicate,
                          provenance=Provenance(adapter=source, adapter_version="1", fetched_at=0,
                                                external_id=external or str(i)))


def dataset(tmp_path, records, raw):
    write_jsonl_atomic(tmp_path / "records.jsonl", records)
    write_jsonl_atomic(tmp_path / "raw.jsonl", raw)
    write_json_atomic(tmp_path / "dataset.json", {"raw_files": ["raw.jsonl"]})
    return tmp_path


def item(source, external, **metadata):
    return {"source_type": source, "external_id": str(external), "metadata": metadata}


def test_join_source_and_id_not_text_or_position(tmp_path):
    records = [record(1), record(2, "steam", "1"), record(3, duplicate=record(1).record_id), record(4)]
    directory = dataset(tmp_path, records, [
        item("steam", 1, voted_up=False, votes_up=12, playtime_at_review=90, score=1),
        item("app_store", 3, score=4, thumbsUpCount=1),
        item("app_store", 1, score=2, thumbsUpCount=7, appVersion="9.1"),
        item("app_store", "text-identical-but-different-id", score=5),
    ])
    result = build_review_meta(directory)
    assert result[records[0].record_id] == {"stars": 2, "recommended": None, "helpful_votes": 7,
                                          "app_version": "9.1", "playtime_hours": None}
    assert result[records[1].record_id] == {"stars": None, "recommended": False, "helpful_votes": 12,
                                          "app_version": None, "playtime_hours": 1.5}
    assert result[records[2].record_id]["stars"] == 4  # Metadata retained; counts exclude it.
    assert all(value is None for value in result[records[3].record_id].values())
    assert all(set(value) == {"stars", "recommended", "helpful_votes", "app_version", "playtime_hours"}
               for value in result.values())
    assert not (directory / "review_meta.json").exists()
    target = directory / "out" / "review_meta.json"
    write_review_meta(result, target)
    first = target.read_bytes()
    write_review_meta(build_review_meta(directory), target)
    assert target.read_bytes() == first


def test_conflicts_null_per_field_and_do_not_recover(tmp_path):
    r = record(1)
    directory = dataset(tmp_path, [r], [
        item("app_store", 1, score=2, thumbsUpCount=3, appVersion="1"),
        item("app_store", 1, score=1, thumbsUpCount=3, appVersion="2"),
        item("app_store", 1, score=2, thumbsUpCount=3, appVersion="1"),
    ])
    result = build_review_meta(directory)[r.record_id]
    assert result["stars"] is result["app_version"] is None
    assert result["helpful_votes"] == 3


def test_previous_only_for_absent_raw_key(tmp_path):
    records = [record(1), record(2)]
    directory = dataset(tmp_path, records, [item("app_store", 1, score=True, thumbsUpCount=-1)])
    write_json_atomic(directory / "review_meta.json", {r.record_id: {"stars": 5} for r in records})
    values = build_review_meta(directory)
    assert values[records[0].record_id]["stars"] is None
    assert values[records[1].record_id]["stars"] == 5


@pytest.mark.parametrize("metadata", [
    {"voted_up": 0, "votes_up": True, "playtime_at_review": -1},
    {"voted_up": "false", "votes_up": 2.5, "playtime_at_review": float("inf")},
])
def test_invalid_steam_fields_are_null(tmp_path, metadata):
    r = record(1, "steam")
    directory = dataset(tmp_path, [r], [item("steam", 1, **metadata)])
    assert all(v is None for v in build_review_meta(directory)[r.record_id].values())


@pytest.mark.parametrize("source,metadata,expected", [
    ("app_store", {"stars": 1}, "negative"), ("app_store", {"stars": 2}, "negative"),
    ("app_store", {"stars": 3}, "neutral"), ("app_store", {"stars": 4}, "positive"),
    ("app_store", {"stars": 5}, "positive"), ("app_store", {"stars": True}, "unrated"),
    ("app_store", {"stars": None}, "unrated"), ("steam", {"recommended": False}, "negative"),
    ("steam", {"recommended": True}, "positive"), ("steam", {"stars": 1}, "unrated"),
    ("youtube", {"stars": 1, "recommended": False}, "unrated"),
])
def test_polarity(source, metadata, expected):
    assert polarity(source, metadata) == expected


def test_raw_missing_fails_instead_of_silently_changing_counts(tmp_path):
    directory = dataset(tmp_path, [record(1)], [])
    manifest = json.loads((directory / "dataset.json").read_text())
    manifest["raw_files"] = ["missing.jsonl"]
    write_json_atomic(directory / "dataset.json", manifest)
    with pytest.raises(FileNotFoundError):
        build_review_meta(directory)
