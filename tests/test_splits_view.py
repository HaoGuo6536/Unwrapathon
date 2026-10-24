"""PLAN-023 Splits view: length cuts against rule cuts, served per dataset."""

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord
from unwrapathon.ingest.normalise import normalise
from unwrapathon.io import write_jsonl_atomic
from unwrapathon.report.splits import SAMPLE_SIZE, split_comparison

TEXTS = [
    "Great combat and the story is really amazing, but the servers crash every single evening for me.",
    "nice songs but too much ads",
    "Pros: amazing story, great voice acting, tons of choices Cons: performance drops in act 3, some bugs",
]


def record(index, text):
    content = normalise(text)
    return EvidenceRecord(
        record_id=f"00000000-0000-0000-0000-{index:012d}", source_type="steam", source_uri="https://example.org",
        content=content, content_raw=text, content_hash=f"h{index}", timestamp_source=0, timestamp_ingested=0,
        provenance={"adapter": "t", "adapter_version": "1", "fetched_at": 0, "external_id": str(index)})


@pytest.fixture
def directory(tmp_path):
    write_jsonl_atomic(tmp_path / "records.jsonl", [record(i, text) for i, text in enumerate(TEXTS)])
    (tmp_path / "ingest_stats.json").write_text(json.dumps({"segmenter": "rules"}), encoding="utf-8")
    return tmp_path


def test_comparison_marks_each_splitter_and_filters_views(directory):
    data = split_comparison(directory, "all")
    rows = {row["text"][:10]: row for row in data["reviews"]}
    assert data["dataset_segmenter"] == "rules" and data["summary"]["reviews"] == 3
    combat = rows["Great comb"]
    assert combat["length_cuts"] == [] and combat["topic_cuts"] == [{"offset": combat["text"].index("but"), "cue": "but"}]
    assert combat["rule_cuts"] == [combat["text"].index("but")]
    assert rows["nice songs"]["topic_cuts"] == [] and not rows["nice songs"]["sample"]
    assert data["summary"]["cuts_by_cue"] == {"but": 1, "header": 1}
    assert data["summary"]["blocks_length"] == 3 and data["summary"]["blocks_rules"] == 5
    assert {r["text"][:10] for r in split_comparison(directory, "topic")["reviews"]} == {"Great comb", "Pros: amaz"}
    assert split_comparison(directory, "sample")["summary"]["sample_size"] == min(2, SAMPLE_SIZE)
    with pytest.raises(ValueError, match="view"):
        split_comparison(directory, "bogus")


def test_endpoint_serves_the_comparison_beside_the_run(directory):
    from unwrapathon.report.api import create_app

    run = directory / "run.json"
    shutil.copyfile(Path(__file__).parent / "fixtures" / "run_fixture.json", run)
    with TestClient(create_app(run, settings=Settings())) as client:
        body = client.get("/splits?view=topic").json()
        assert body["summary"]["reviews_with_topic_cuts"] == 2 and len(body["reviews"]) == 2
        assert client.get("/splits?view=nope").status_code == 422
    (directory / "records.jsonl").unlink()
    with TestClient(create_app(run, settings=Settings())) as client:
        assert client.get("/splits").status_code == 404
