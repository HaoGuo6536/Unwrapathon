"""Opt-in paid Gemini smoke test. Never part of offline acceptance."""

import asyncio
import json
import os
from pathlib import Path

import numpy as np
import pytest

from unwrapathon.config import Settings
from unwrapathon.contracts import Block, EvidenceRecord, Theme
from unwrapathon.io import write_jsonl_atomic
from unwrapathon.label.run import label_themes
from unwrapathon.paths import processed_dir


@pytest.mark.live
@pytest.mark.skipif(os.environ.get("RUN_LIVE_TESTS") != "1", reason="requires RUN_LIVE_TESTS=1")
def test_label_live(tmp_path, monkeypatch):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    fixture = json.loads((Path(__file__).parent / "fixtures/label_themes.json").read_text(encoding="utf-8"))
    records, themes, block_ids = [], [], []
    for entry in fixture:
        members, blocks = [], []
        for raw in entry["records"]:
            rid, text = raw["record_id"], raw["content_raw"]
            bid = "block-" + rid
            records.append(EvidenceRecord(
                **raw, source_type="app_store", source_uri="https://example.invalid/" + rid,
                content=text, content_hash="fixture", timestamp_source=0, timestamp_ingested=0,
                provenance={"adapter": "fixture", "adapter_version": "1", "fetched_at": 0,
                            "external_id": rid},
                blocks=[Block(block_id=bid, record_id=rid, ordinal=0, char_start=0,
                              char_end=len(text), text=text)],
            ))
            members.append(rid)
            blocks.append(bid)
        block_ids.extend(blocks)
        themes.append(Theme(theme_id=entry["theme_id"], member_record_ids=members,
                            member_block_ids=blocks, centroid=[1.0, 0.0]))
    root = processed_dir("live_labels")
    write_jsonl_atomic(root / "records.jsonl", records)
    write_jsonl_atomic(root / "themes.jsonl", themes)
    np.save(root / "block_embeddings.npy", np.tile([1.0, 0.0], (len(block_ids), 1)))
    (root / "block_ids.txt").write_text("\n".join(block_ids), encoding="utf-8")
    attempts = asyncio.run(label_themes("live_labels", Settings(min_records=3), no_label_cache=True))
    finals = {attempt.theme_id: attempt for attempt in attempts}
    assert set(finals) == {theme.theme_id for theme in themes}
    for attempt in finals.values():
        assert attempt.label is not None and attempt.error is None
        assert attempt.verification.checked == len(attempt.label.citations) > 0
        assert attempt.verification.verdict is not None
