"""Dashboard counts are review-level, rating-derived, and frozen at app load."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from unwrapathon.contracts import EvidenceRecord, Provenance
from unwrapathon.io import read_jsonl, write_json_atomic, write_jsonl_atomic
from unwrapathon.report.api import create_app

FIXTURE = Path(__file__).parent / "fixtures/run_fixture.json"


def test_repaired_steam_links_reach_overview_and_records_without_rewriting_evidence(tmp_path):
    ids, _ = dataset(tmp_path, source="steam")
    listing = "https://steamcommunity.com/app/440/reviews/?browsefilter=mostrecent"
    direct = "https://steamcommunity.com/profiles/76561198000000001/recommended/440/"
    run_path = tmp_path / "run.json"
    payload = json.loads(run_path.read_text(encoding="utf-8"))
    for rid in ids[:2]:
        payload["records"][rid]["source_uri"] = listing
    write_json_atomic(run_path, payload)
    retained = read_jsonl(tmp_path / "records.jsonl", EvidenceRecord)
    for record in retained:
        if record.record_id in ids[:2]:
            record.source_uri = listing
    write_jsonl_atomic(tmp_path / "records.jsonl", retained)
    before = {name: (tmp_path / name).read_bytes() for name in ("run.json", "records.jsonl")}
    write_json_atomic(tmp_path / "steam_review_links.json", {ids[0]: direct})
    with TestClient(create_app(run_path)) as client:
        overview = client.get("/overview").json()
        assert overview["coverage"] == "all_retained"
        assert next(row for row in overview["reviews"] if row["record_id"] == ids[0])["source_uri"] == direct
        assert client.get(f"/records/{ids[0]}").json()["source_uri"] == direct
        assert client.get(f"/records/{ids[1]}").json()["source_uri"] == ""
    assert before == {name: (tmp_path / name).read_bytes() for name in before}


def dataset(directory, source="app_store"):
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    payload["source_type"] = source
    origin = datetime(2026, 10, 18, tzinfo=UTC).timestamp()
    texts = ["Battery battery lasts for days.", "Battery drains within minutes.",
             "Camera performance remains average.", "Unrated account support request.",
             "Beautiful soundtrack and thoughtful dialogue.", "Duplicate battery review excluded."]
    records, metadata = [], {}
    ids = list(payload["records"])
    for index, (rid, row) in enumerate(payload["records"].items()):
        row.update(source_type=source, content_raw=texts[index], timestamp_source=origin + index * 86400)
        records.append(EvidenceRecord(
            record_id=rid, **row, content=row["content_raw"], content_hash=str(index),
            timestamp_ingested=0, near_duplicate_of=ids[0] if index == 5 else None,
            provenance=Provenance(adapter=source, adapter_version="1", fetched_at=0, external_id=str(index)),
        ))
        metadata[rid] = {"stars": [5, 1, 3, None, 4, 1][index],
                         "helpful_votes": [0, 4, 7, None, 1, 99][index],
                         "app_version": "9.1", "playtime_hours": 1.5}
    # A retained noise review is absent from run.json but belongs in the overview.
    noise_id = "00000000-0000-0000-0000-000000000007"
    records.append(EvidenceRecord(
        record_id=noise_id, source_type=source, source_uri="https://example.org/noise",
        content="Batterykeeper saves screenshots.", content_raw="Batterykeeper saves screenshots.",
        content_hash="noise", timestamp_source=origin + 6 * 86400, timestamp_ingested=0,
        provenance=Provenance(adapter=source, adapter_version="1", fetched_at=0, external_id="noise"),
    ))
    metadata[noise_id] = {"stars": 2, "helpful_votes": 2}
    if source == "steam":
        for index, values in enumerate(metadata.values()):
            values["recommended"] = [True, False, None, None, True, False, False][index]
    payload["meta"]["counts"].update(records=7, near_duplicates=1)
    write_json_atomic(directory / "run.json", payload)
    write_jsonl_atomic(directory / "records.jsonl", records)
    write_json_atomic(directory / "review_meta.json", metadata)
    write_json_atomic(directory / "display.json", {"title": "Actual source title"})
    return ids, noise_id


def test_keywords_skip_filler_and_the_products_own_name_but_still_filter(tmp_path):
    dataset(tmp_path)
    write_json_atomic(tmp_path / "display.json", {"title": "Battery Pro: Every Day"})
    retained = read_jsonl(tmp_path / "records.jsonl", EvidenceRecord)
    retained[2].content_raw = retained[2].content = "Camera performance ever remains average, please."
    write_jsonl_atomic(tmp_path / "records.jsonl", retained)
    payload = json.loads((tmp_path / "run.json").read_text(encoding="utf-8"))
    payload["records"][retained[2].record_id]["content_raw"] = retained[2].content_raw
    write_json_atomic(tmp_path / "run.json", payload)
    with TestClient(create_app(tmp_path / "run.json")) as client:
        summary = client.get("/overview").json()
        words = {row["keyword"] for row in summary["keywords"]}
        assert not words & {"battery", "pro", "every", "day", "ever", "please"}
        assert "camera" in words
        # The ranking drops the name; filtering reviews by it still works.
        assert client.get("/overview", params={"keyword": "battery"}).json()["matched_reviews"] == 2


def test_summary_counts_noise_once_excludes_duplicates_and_does_not_sum_topics(tmp_path):
    ids, noise_id = dataset(tmp_path)
    with TestClient(create_app(tmp_path / "run.json")) as client:
        payload = client.get("/overview").json()
    assert payload["product"]["title"] == "Actual source title"
    assert payload["total_reviews"] == payload["matched_reviews"] == 6
    assert payload["coverage"] == "all_retained" and payload["excluded_records"] == 1
    assert payload["coverage_note"] is None
    assert payload["sentiment"] == {"positive": 2, "negative": 2, "neutral": 1, "unrated": 1}
    assert payload["window"] == {"start": "2026-10-18", "end": "2026-10-24", "days": 7}
    assert len(payload["activity"]) == 7
    assert sum(day["count"] for day in payload["activity"]) == 6
    assert all(day["count"] == sum(day[key] for key in ("positive", "neutral", "negative", "unrated"))
               for day in payload["activity"])
    assert payload["activity"][-2]["count"] == 0
    assert payload["activity"][-1]["negative"] == 1
    assert next(word["count"] for word in payload["keywords"] if word["keyword"] == "battery") == 2
    assert payload["capabilities"] == {"ratings": True, "helpful_votes": True}
    assert noise_id in {row["record_id"] for row in payload["reviews"]}
    assert ids[5] not in {row["record_id"] for row in payload["reviews"]}
    assert next(row for row in payload["reviews"] if row["record_id"] == ids[0])["app_version"] == "9.1"
    assert all(row["recommended"] is None and row["playtime_hours"] is None for row in payload["reviews"])


def test_filters_share_keyword_tokenization_and_leave_summary_global(tmp_path):
    ids, _ = dataset(tmp_path)
    with TestClient(create_app(tmp_path / "run.json")) as client:
        baseline = client.get("/overview").json()
        keyword = client.get("/overview?keyword=BATTERY&sort=oldest").json()
        assert [row["record_id"] for row in keyword["reviews"]] == ids[:2]
        assert keyword["matched_reviews"] == 2
        filtered = client.get("/overview?keyword=battery&sentiment=negative&rating=1&q=MINUTES").json()
        assert [row["record_id"] for row in filtered["reviews"]] == [ids[1]]
        assert filtered["matched_reviews"] == 1
        for field in ("total_reviews", "sentiment", "activity", "keywords", "window"):
            assert filtered[field] == baseline[field]
        assert client.get("/overview?q=not-in-any-review").json()["matched_reviews"] == 0


def test_pagination_and_helpful_order_have_deterministic_null_handling(tmp_path):
    ids, noise_id = dataset(tmp_path)
    with TestClient(create_app(tmp_path / "run.json")) as client:
        first = client.get("/overview?sort=helpful&offset=0&limit=2").json()
        second = client.get("/overview?sort=helpful&offset=2&limit=2").json()
        assert [row["record_id"] for row in first["reviews"]] == [ids[2], ids[1]]
        assert [row["record_id"] for row in second["reviews"]] == [noise_id, ids[4]]
        assert first["matched_reviews"] == second["matched_reviews"] == 6
        assert client.get("/overview?offset=999").json()["reviews"] == []
        assert client.get("/overview?sort=helpful&offset=5").json()["reviews"][0]["record_id"] == ids[3]


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1", "sentiment=mixed",
                                   "rating=0", "sort=unknown", "q=" + "a" * 501])
def test_invalid_filters_return_422(tmp_path, query):
    dataset(tmp_path)
    with TestClient(create_app(tmp_path / "run.json")) as client:
        assert client.get("/overview?" + query).status_code == 422


def test_missing_metadata_is_unrated_and_steam_never_invents_stars(tmp_path):
    dataset(tmp_path, "steam")
    with TestClient(create_app(tmp_path / "run.json")) as client:
        payload = client.get("/overview").json()
        assert payload["sentiment"] == {"positive": 2, "negative": 2, "neutral": 0, "unrated": 2}
        assert not payload["capabilities"]["ratings"]
        assert all(row["stars"] is None for row in payload["reviews"])
        assert all(row["app_version"] is None for row in payload["reviews"])
        played = next(row for row in payload["reviews"] if row["recommended"] is True)
        assert played["playtime_hours"] == 1.5
    (tmp_path / "review_meta.json").unlink()
    write_json_atomic(tmp_path / "ratings.json", {rid: 5 for rid in dataset_ids(tmp_path)})
    with TestClient(create_app(tmp_path / "run.json")) as client:
        payload = client.get("/overview").json()
        assert payload["sentiment"]["unrated"] == payload["total_reviews"] == 6
        assert not payload["capabilities"]["ratings"]


def dataset_ids(directory):
    return json.loads((directory / "run.json").read_text(encoding="utf-8"))["records"]


def test_app_store_rating_fallback_and_stale_stage_disclosure(tmp_path):
    ids, _ = dataset(tmp_path)
    (tmp_path / "review_meta.json").unlink()
    write_json_atomic(tmp_path / "ratings.json", {ids[0]: 5, ids[1]: 1, ids[2]: True})
    with TestClient(create_app(tmp_path / "run.json")) as client:
        result = client.get("/overview").json()
        assert result["sentiment"] == {"positive": 1, "negative": 1, "neutral": 0, "unrated": 4}
    lines = (tmp_path / "records.jsonl").read_text(encoding="utf-8").splitlines()
    changed = json.loads(lines[0])
    changed["content_raw"] = "Stale stage data must not be mixed into this run."
    lines[0] = json.dumps(changed)
    (tmp_path / "records.jsonl").write_text("\n".join(lines), encoding="utf-8")
    with TestClient(create_app(tmp_path / "run.json")) as client:
        result = client.get("/overview").json()
        assert result["coverage"] == "theme_members_only"
        assert result["coverage_note"] and result["excluded_records"] is None
        assert result["sentiment"]["unrated"] == 6


def test_snapshot_survives_file_removal_and_standalone_legacy_run(tmp_path):
    dataset(tmp_path)
    app = create_app(tmp_path / "run.json")
    with TestClient(app) as client:
        before = client.get("/overview").json()
        for name in ("run.json", "records.jsonl", "review_meta.json", "display.json"):
            (tmp_path / name).unlink()
        assert client.get("/overview").json() == before
    write_json_atomic(tmp_path / "run.json", json.loads(FIXTURE.read_text(encoding="utf-8")))
    with TestClient(create_app(tmp_path / "run.json")) as client:
        result = client.get("/overview").json()
        assert result["coverage"] == "theme_members_only" and result["coverage_note"]
        assert result["sentiment"]["unrated"] == result["total_reviews"] == 6
