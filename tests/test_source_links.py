import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from unwrapathon.contracts import EvidenceRecord, Provenance
from unwrapathon.io import write_jsonl_atomic
from unwrapathon.report.source_links import (
    SIDECAR,
    load_source_links,
    review_source_uri,
)

LISTING = "https://steamcommunity.com/app/440/reviews/?browsefilter=mostrecent"
DIRECT = "https://steamcommunity.com/profiles/76561198000000001/recommended/440/"


def test_source_links_only_replace_the_matching_steam_review():
    record = SimpleNamespace(source_type="steam", source_uri=LISTING)
    assert review_source_uri("r1", record, {"r1": DIRECT}) == DIRECT
    assert review_source_uri("r2", record, {"r1": DIRECT}) == ""
    record.source_type = "app_store"
    assert review_source_uri("r1", record, {"r1": DIRECT}) == LISTING


@pytest.mark.parametrize("candidate", [
    DIRECT.replace("/440/", "/730/"),
    DIRECT.replace("steamcommunity.com", "example.org"),
    DIRECT.replace("https:", "javascript:"),
    DIRECT + "?redirect=evil", DIRECT + "#other", "https://[invalid",
])
def test_source_links_reject_wrong_apps_hosts_and_malformed_links(candidate):
    record = SimpleNamespace(source_type="steam", source_uri=LISTING)
    assert review_source_uri("r1", record, {"r1": candidate}) == ""


def test_direct_and_other_source_links_are_preserved():
    for source, uri in [("steam", DIRECT), ("app_store", "https://play.google.com/review")]:
        record = SimpleNamespace(source_type=source, source_uri=uri)
        assert review_source_uri("r1", record, {"r1": "https://example.org"}) == uri


def test_source_link_sidecars_are_optional_and_tolerate_bad_data(tmp_path):
    assert load_source_links(tmp_path) == {}
    sidecar = tmp_path / SIDECAR
    for bad in ["invalid", "[]", "null"]:
        sidecar.write_text(bad, encoding="utf-8")
        assert load_source_links(tmp_path) == {}
    sidecar.write_text(json.dumps({"r1": DIRECT, "r2": 123}), encoding="utf-8")
    assert load_source_links(tmp_path) == {"r1": DIRECT}


def test_repair_joins_exact_review_ids_and_keeps_evidence_bytes(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "repair_steam_links_test", Path(__file__).parents[1] / "scripts/repair_steam_links.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    records = [EvidenceRecord(
        record_id=rid, source_type="steam", source_uri=LISTING,
        content="A sufficiently long original review.", content_raw="A sufficiently long original review.",
        content_hash=rid, timestamp_source=100, timestamp_ingested=0,
        provenance=Provenance(adapter="steam", adapter_version="1", fetched_at=0, external_id=external),
    ) for rid, external in [("r1", "123"), ("r2", "456")]]
    path = tmp_path / "records.jsonl"
    write_jsonl_atomic(path, records)
    before = path.read_bytes()
    def handler(request):
        assert request.url.params["appid"] == "440"
        reviews = [] if request.url.params["cursor"] != "*" else [
            {"recommendationid": external, "review": "New text must not overwrite the stored evidence.",
             "timestamp_created": 100, "author": {"steamid": "76561198000000001"}}
            for external in ("123", "999")]
        return httpx.Response(200, json={"response": {"reviews": reviews, "cursor": "next", "total_matching": 2}})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = module.repair([tmp_path], client, sleep_s=0, shared_directory=tmp_path / "shared")
    assert result == {"resolved": 1, "unavailable": 1}
    assert load_source_links(tmp_path) == {"r1": DIRECT}
    assert load_source_links(tmp_path / "new-dataset", shared_directory=tmp_path / "shared") == {"r1": DIRECT}
    assert path.read_bytes() == before
