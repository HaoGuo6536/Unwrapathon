"""Fixture-backed dedupe, provenance, accounting, and stage integration checks."""

import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from uuid import UUID, uuid5

import pytest

from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord, RawItem, SourceType
from unwrapathon.ingest.ingest import NS, ingest, record_id_for
from unwrapathon.ingest.normalise import normalise
from unwrapathon.ingest.stage import run_stage
from unwrapathon.io import read_jsonl, write_jsonl_atomic
from unwrapathon.log import drain_fallbacks, get_logger, log_fallback
from unwrapathon.paths import processed_dir

FIXTURE = Path(__file__).parent / "fixtures" / "raw_sample.jsonl"


@pytest.fixture
def raw_items() -> list[RawItem]:
    return read_jsonl(FIXTURE, RawItem)


@pytest.fixture(autouse=True)
def isolated_data(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))


def assert_balanced(stats: dict) -> None:
    assert stats["raw_items"] == sum(stats[key] for key in (
        "new_records", "too_short", "exact_duplicates", "skipped_existing", "outside_window",
        "repeated_external_id",
    ))


def test_exact_duplicate_dropped_with_pointer() -> None:
    stats = run_stage("sample", Settings(), [str(FIXTURE)])
    directory = processed_dir("sample")
    records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    by_external_id = {record.provenance.external_id: record for record in records}
    duplicates = [json.loads(line) for line in
                  (directory / "duplicates.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(duplicates) == stats["exact_duplicates"] == 2
    for prefix in ("exact", "whitespace"):
        row = next(row for row in duplicates if row["external_id"] == f"{prefix}-late")
        winner = by_external_id[f"{prefix}-early"]
        assert row == {"external_id": f"{prefix}-late",
                       "source_uri": f"https://example.com/reviews/{prefix}-late",
                       "content_hash": winner.content_hash, "duplicate_of": winner.record_id}
        assert f"{prefix}-late" not in by_external_id
    assert stats["new_records"] == stats["records"] == 9
    assert stats["dupe_rate"] == 2 / 12
    assert_balanced(stats)


def test_reingest_adds_zero(raw_items: list[RawItem]) -> None:
    run_stage("sample", Settings(), [str(FIXTURE)])
    directory = processed_dir("sample")
    before = {name: (directory / name).read_bytes()
              for name in ("records.jsonl", "duplicates.jsonl", "dataset.json")}
    stats = run_stage("sample", Settings(), [str(FIXTURE)])
    assert stats["new_records"] == 0
    assert stats["skipped_existing"] == 9
    assert stats["exact_duplicates"] == 2
    assert stats["too_short"] == 1
    for name, content in before.items():
        assert (directory / name).read_bytes() == content
    assert_balanced(stats)


def test_overlapping_files_remove_repeated_external_ids(raw_items: list[RawItem], tmp_path: Path) -> None:
    first, second = tmp_path / "first.jsonl", tmp_path / "second.jsonl"
    write_jsonl_atomic(first, raw_items[:6])
    write_jsonl_atomic(second, raw_items)
    stats = run_stage("overlap", Settings(), [str(second), str(first)])
    directory = processed_dir("overlap")
    duplicates = [json.loads(line) for line in
                  (directory / "duplicates.jsonl").read_text(encoding="utf-8").split("\n") if line.strip()]
    assert stats["raw_items"] == 18
    assert stats["skipped_existing"] == 0 and stats["repeated_external_id"] == 6
    assert stats["exact_duplicates"] == len(duplicates) == 2
    assert stats["new_records"] == 9 and stats["dupe_rate"] == 2 / 12
    assert_balanced(stats)


@pytest.mark.parametrize("earlier_timestamp", [False, True])
def test_repeated_external_id_keeps_first_sorted_item(
    raw_items: list[RawItem], tmp_path: Path, earlier_timestamp: bool,
) -> None:
    original = raw_items[0]
    winner = original.model_copy(update={
        "text": "This version must win the repeated external identity tie.",
        "source_timestamp": original.source_timestamp - int(earlier_timestamp),
        "metadata": {**original.metadata, "fetched_at": original.metadata["fetched_at"] - 1},
    })
    path = tmp_path / "repeated.jsonl"
    write_jsonl_atomic(path, [original, winner])
    stats = run_stage("sorted", Settings(), [str(path)])
    records = read_jsonl(processed_dir("sorted") / "records.jsonl", EvidenceRecord)
    assert len(records) == stats["new_records"] == stats["repeated_external_id"] == 1
    assert records[0].content_raw == winner.text
    assert stats["skipped_existing"] == stats["exact_duplicates"] == 0
    assert_balanced(stats)


def test_incremental_rerun_preserves_existing_records(raw_items: list[RawItem], tmp_path: Path) -> None:
    first = tmp_path / "first.jsonl"
    write_jsonl_atomic(first, raw_items[:6])
    run_stage("incremental", Settings(), [str(first)])
    records_path = processed_dir("incremental") / "records.jsonl"
    existing = read_jsonl(records_path, EvidenceRecord)
    existing[-1].near_duplicate_of = existing[0].record_id
    write_jsonl_atomic(records_path, existing)
    before = {record.record_id: record.model_dump(mode="json") for record in existing}
    stats = run_stage("incremental", Settings(), [str(FIXTURE)])
    records = read_jsonl(records_path, EvidenceRecord)
    assert stats["new_records"] == 6 and stats["skipped_existing"] == 3
    after = {record.record_id: record.model_dump(mode="json") for record in records}
    for record_id, record in before.items():
        assert after[record_id] == record
    assert_balanced(stats)


def test_manifest_raw_files_accumulate(raw_items: list[RawItem], tmp_path: Path) -> None:
    first, second = tmp_path / "z-first.jsonl", tmp_path / "a-second.jsonl"
    write_jsonl_atomic(first, raw_items[:6])
    write_jsonl_atomic(second, raw_items[6:])
    run_stage("manifest", Settings(), [str(first)])
    manifest_path = processed_dir("manifest") / "dataset.json"
    created_at = json.loads(manifest_path.read_text(encoding="utf-8"))["created_at"]
    run_stage("manifest", Settings(), [str(second)])
    run_stage("manifest", Settings(), [str(first)])
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["raw_files"] == sorted({str(first.resolve()), str(second.resolve())})
    assert manifest["created_at"] == created_at


@pytest.mark.parametrize("optimised", [False, True])
def test_accounting_failure_raises_without_asserts(optimised: bool) -> None:
    code = """
import sys
from unwrapathon.config import Settings
from unwrapathon.ingest import stage

original = stage.ingest
def inconsistent(*args, **kwargs):
    result = original(*args, **kwargs)
    result.stats['new_records'] += 1
    return result
stage.ingest = inconsistent
try:
    stage.run_stage('unbalanced', Settings(), [sys.argv[1]])
except RuntimeError as error:
    print(error)
else:
    raise SystemExit('Accounting failure was not rejected')
"""
    completed = subprocess.run(
        [sys.executable, *(["-O"] if optimised else []), "-c", code, str(FIXTURE.resolve())],
        env=os.environ.copy(), capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert all(key in completed.stdout for key in ("raw_items", "new_records", "repeated_external_id"))
    assert not processed_dir("unbalanced").exists()


def test_record_ids_deterministic(raw_items: list[RawItem]) -> None:
    first = ingest(raw_items)
    second = ingest(reversed(raw_items))
    assert [record.record_id for record in first.records] == [record.record_id for record in second.records]
    identity = record_id_for(SourceType.APP_STORE, "review-123")
    assert identity == str(uuid5(NS, "app_store:review-123"))
    assert UUID(identity).version == 5
    assert identity != record_id_for(SourceType.REDDIT, "review-123")


def test_min_length_drop(raw_items: list[RawItem]) -> None:
    short = next(item for item in raw_items if item.external_id == "short")
    assert len(short.text) == 15
    result = ingest([short])
    assert result.stats["too_short"] == 1 and not result.records
    assert len(ingest([short], settings=replace(Settings(), min_record_chars=15)).records) == 1


def test_content_raw_unchanged(raw_items: list[RawItem]) -> None:
    originals = {item.external_id: item for item in raw_items}
    for record in ingest(raw_items).records:
        item = originals[record.provenance.external_id]
        assert record.content_raw == item.text
        assert record.content == normalise(item.text)
        assert record.provenance.adapter == item.source_type.value
        assert record.provenance.adapter_version == item.metadata["adapter_version"]
        assert record.provenance.fetched_at == item.metadata["fetched_at"]


def test_existing_identity_wins_even_if_text_changes(raw_items: list[RawItem], caplog) -> None:
    existing = ingest(raw_items[:1]).records
    edited = raw_items[0].model_copy(update={"text": "Changed text that must not replace existing evidence."})
    result = ingest([edited], existing=existing)
    assert result.records == existing and result.stats["skipped_existing"] == 1
    assert existing[0].record_id in caplog.text


def test_tie_break_and_incremental_dedupe(raw_items: list[RawItem]) -> None:
    later = raw_items[0].model_copy(update={"external_id": "z"})
    earlier = later.model_copy(update={"external_id": "a"})
    result = ingest([later, earlier])
    assert result.records[0].provenance.external_id == "a"
    assert result.duplicates[0]["duplicate_of"] == result.records[0].record_id
    incremental = ingest([later], existing=result.records)
    assert not incremental.stats["new_records"]
    assert incremental.duplicates == result.duplicates


def test_window_days_filters(raw_items: list[RawItem]) -> None:
    stats = run_stage("window", Settings(), [str(FIXTURE)], window_days=2)
    cutoff = max(item.source_timestamp for item in raw_items) - 2 * 86400
    records = read_jsonl(processed_dir("window") / "records.jsonl", EvidenceRecord)
    assert stats["outside_window"] == sum(item.source_timestamp < cutoff for item in raw_items) == 9
    assert len(records) == stats["new_records"] == 3
    assert min(record.timestamp_source for record in records) == cutoff
    assert_balanced(stats)
    manifest = json.loads((processed_dir("window") / "dataset.json").read_text(encoding="utf-8"))
    assert manifest["window_days"] == 2
    zero = run_stage("zero", Settings(), [str(FIXTURE)], window_days=0)
    assert zero["outside_window"] == 11 and zero["new_records"] == 1
    assert_balanced(zero)


def test_dupe_rate_uses_window_selected_items(raw_items: list[RawItem], tmp_path: Path) -> None:
    path = tmp_path / "window-dupes.jsonl"
    outside = raw_items[2].model_copy(update={"source_timestamp": raw_items[0].source_timestamp - 86400})
    write_jsonl_atomic(path, [outside, *raw_items[:2], raw_items[0]])
    stats = run_stage("window_dupes", Settings(), [str(path)], window_days=1)
    assert stats["outside_window"] == stats["repeated_external_id"] == stats["exact_duplicates"] == 1
    assert stats["dupe_rate"] == 1 / 2
    assert_balanced(stats)


@pytest.mark.parametrize("previous, requested", [(None, 2), (2, None), (2, 1)])
def test_changed_window_requires_new_dataset_slug(previous: float | None, requested: float | None) -> None:
    run_stage("window_change", Settings(), [str(FIXTURE)], window_days=previous)
    directory = processed_dir("window_change")
    before = {path.name: path.read_bytes() for path in directory.iterdir()}
    with pytest.raises(ValueError, match="use a new dataset slug"):
        run_stage("window_change", Settings(), [str(FIXTURE)], window_days=requested)
    assert {path.name: path.read_bytes() for path in directory.iterdir()} == before


@pytest.mark.parametrize("window", [-1, float("nan"), float("inf")])
def test_invalid_window(window: float) -> None:
    with pytest.raises(ValueError, match="window_days"):
        run_stage("bad", Settings(), [str(FIXTURE)], window_days=window)


def test_mixed_sources_rejected(raw_items: list[RawItem], tmp_path: Path) -> None:
    mixed = tmp_path / "mixed.jsonl"
    write_jsonl_atomic(mixed, [raw_items[0], raw_items[1].model_copy(update={"source_type": SourceType.REDDIT})])
    with pytest.raises(ValueError, match="source_type"):
        run_stage("mixed", Settings(), [str(mixed)], window_days=0)
    assert not processed_dir("mixed").exists()
    run_stage("existing", Settings(), [str(FIXTURE)])
    write_jsonl_atomic(mixed, [raw_items[0].model_copy(update={"source_type": SourceType.REDDIT})])
    with pytest.raises(ValueError, match="source_type"):
        run_stage("existing", Settings(), [str(mixed)])


def test_artifacts_and_distribution(caplog) -> None:
    drain_fallbacks()
    log_fallback(get_logger("test.ingest"), "test signal", "must reach stats")
    stats = run_stage("sample", Settings(), [str(FIXTURE), str(FIXTURE)])
    directory = processed_dir("sample")
    manifest = json.loads((directory / "dataset.json").read_text(encoding="utf-8"))
    assert set(manifest) == {"dataset", "source_type", "raw_files", "created_at", "window_days"}
    assert manifest["source_type"] == "app_store" and manifest["window_days"] is None
    assert manifest["raw_files"] == [str(FIXTURE.resolve())]
    assert json.loads((directory / "ingest_stats.json").read_text(encoding="utf-8")) == stats
    assert stats["fallbacks"] == ["FALLBACK: test signal: must reach stats"]
    assert drain_fallbacks() == []
    assert list(stats["blocks_per_record"]) == ["1", "2", "3", "4", "5", "6", ">6"]
    assert sum(stats["blocks_per_record"].values()) == stats["records"]
    assert 0 < stats["block_length"]["min"] <= stats["block_length"]["median"] <= stats["block_length"]["max"] <= 300
    assert "block length min/median/max" in caplog.text
    records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    assert records == sorted(records, key=lambda record: (record.timestamp_source, record.record_id))


def test_empty_input_and_unmatched_glob(tmp_path: Path) -> None:
    path = tmp_path / "empty.jsonl"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="source_type"):
        run_stage("empty", Settings(), [str(path)], window_days=1)
    assert not processed_dir("empty").exists()
    with pytest.raises(FileNotFoundError):
        run_stage("missing", Settings(), [str(tmp_path / "missing*.jsonl")])


def test_empty_input_with_existing_records_has_zero_dupe_rate(tmp_path: Path) -> None:
    run_stage("existing_empty", Settings(), [str(FIXTURE)])
    records_path = processed_dir("existing_empty") / "records.jsonl"
    before = records_path.read_bytes()
    path = tmp_path / "empty.jsonl"
    path.write_text("", encoding="utf-8")
    stats = run_stage("existing_empty", Settings(), [str(path)])
    assert stats["new_records"] == stats["raw_items"] == stats["repeated_external_id"] == 0
    assert stats["dupe_rate"] == 0.0 and stats["records"] == 9
    assert records_path.read_bytes() == before
    assert_balanced(stats)


def test_duplicate_log_preserves_unicode_line_separators(raw_items: list[RawItem], tmp_path: Path) -> None:
    duplicate = raw_items[1].model_copy(update={"source_uri": "https://example.com/reviews/line\u2028break"})
    path = tmp_path / "unicode-uri.jsonl"
    write_jsonl_atomic(path, [raw_items[0], duplicate])
    run_stage("unicode_uri", Settings(), [str(path)])
    duplicates_path = processed_dir("unicode_uri") / "duplicates.jsonl"
    before = duplicates_path.read_bytes()
    stats = run_stage("unicode_uri", Settings(), [str(path)])
    assert stats["exact_duplicates"] == 1 and duplicates_path.read_bytes() == before
    assert_balanced(stats)


def test_cli_expands_relative_globs(tmp_path: Path, raw_items: list[RawItem]) -> None:
    for name, items in (("b", raw_items[6:]), ("a", raw_items[:6])):
        write_jsonl_atomic(tmp_path / f"{name}.jsonl", items)
    completed = subprocess.run(
        [sys.executable, "-m", "unwrapathon.ingest", "--dataset", "cli",
         "--raw", "b*.jsonl", "--raw", "a*.jsonl", "--window-days", "2"],
        cwd=tmp_path, env=os.environ.copy(), capture_output=True, text=True, check=True,
    )
    stats = json.loads(completed.stdout)
    assert stats["new_records"] == 3 and stats["outside_window"] == 9
    assert_balanced(stats)
    manifest = json.loads((processed_dir("cli") / "dataset.json").read_text(encoding="utf-8"))
    assert manifest["raw_files"] == [str((tmp_path / f"{name}.jsonl").resolve()) for name in ("a", "b")]


def test_fixture_paraphrase_pair(raw_items: list[RawItem]) -> None:
    earlier, later = [item for item in raw_items if item.external_id.startswith("paraphrase-")]
    assert earlier.external_id != later.external_id
    assert earlier.source_timestamp < later.source_timestamp
    assert min(len(earlier.text), len(later.text)) >= 60
    first, second = earlier.text.split(), later.text.split()
    assert len(first) == len(second) and sum(a != b for a, b in zip(first, second)) == 1


def test_ingestion_citation_comment() -> None:
    path = Path(__file__).resolve().parents[1] / "src" / "unwrapathon" / "ingest" / "ingest.py"
    comment = "# Idea borrowed from UT-DOM src/knowledge/egks/ingestion.py:87–109 (sha256 content hash + duplicate check)."
    assert comment in path.read_text(encoding="utf-8")


def test_ratings_sidecar_join_conflicts_incremental_and_missing(raw_items, tmp_path):
    from unwrapathon.ingest.stage import join_ratings

    # The exact duplicate has different stars: it cannot overwrite the winner.
    items = [r.model_copy(update={"metadata": {**r.metadata, "score": 5 if i == 0 else 1}})
             for i, r in enumerate(raw_items)]
    items[2].metadata.pop("score")
    path = tmp_path / "rated.jsonl"
    write_jsonl_atomic(path, items)
    stats = run_stage("rated", Settings(), [str(path)])
    directory = processed_dir("rated")
    ratings = json.loads((directory / "ratings.json").read_text())
    records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    first = next(r for r in records if r.provenance.external_id == items[0].external_id)
    assert ratings[first.record_id] == 5
    assert stats["missing_ratings"] == 1 and stats["missing_rating_share"] == 1 / len(records)
    conflict = items[0].model_copy(update={"metadata": {**items[0].metadata, "score": 2}})
    assert join_ratings(records, [items[0], conflict, items[0]])[first.record_id] is None
    assert join_ratings(records, [items[0].model_copy(update={"metadata": {"score": True}})])[first.record_id] is None
    assert join_ratings(records, [], ratings) == ratings
    write_jsonl_atomic(path, [])
    run_stage("rated", Settings(), [str(path)])
    assert json.loads((directory / "ratings.json").read_text()) == ratings


def test_missing_rating_uses_training_mean(raw_items, caplog):
    from unwrapathon.ingest.split_stage import rating_values

    records = ingest(raw_items).records
    ratings = {r.record_id: 4 for r in records}
    ratings[records[0].record_id] = None
    params = {"polarity": {"mean": [0., 3.25]}}
    values, stats = rating_values(records, ratings, params)
    assert values[records[0].record_id] == 3.25
    assert values[records[1].record_id] == 4
    assert stats["missing"] == 1 and stats["missing_share"] == 1 / len(records)
    assert "TRAIN mean 3.250000" in caplog.text
    drain_fallbacks()


def test_date_range_keeps_only_those_days(raw_items: list[RawItem]) -> None:
    from datetime import UTC, datetime
    days = sorted({datetime.fromtimestamp(item.source_timestamp, UTC).date() for item in raw_items})
    first, last = days[1].isoformat(), days[-2].isoformat()
    stats = run_stage("dated", Settings(), [str(FIXTURE)], start_date=first, end_date=last)
    kept = [item for item in raw_items
            if first <= datetime.fromtimestamp(item.source_timestamp, UTC).date().isoformat() <= last]
    assert stats["outside_window"] == len(raw_items) - len(kept) > 0
    assert_balanced(stats)
    manifest = json.loads((processed_dir("dated") / "dataset.json").read_text(encoding="utf-8"))
    assert (manifest["start_date"], manifest["end_date"]) == (first, last)
    with pytest.raises(ValueError, match="start_date"):
        run_stage("backwards", Settings(), [str(FIXTURE)], start_date=last, end_date=first)
