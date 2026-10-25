"""Small labelled hierarchy with deliberately loose mixed and unrelated blocks."""

import json
from hashlib import sha256
from types import SimpleNamespace

import numpy as np

from unwrapathon.contracts import Block, EvidenceRecord, Provenance, Theme, ThemeLabel
from unwrapathon.io import write_json_atomic, write_jsonl_atomic
from unwrapathon.label.models import LabelAttempt
from unwrapathon.paths import processed_dir
from unwrapathon.themes.rounds import centroid, unit_embeddings
from unwrapathon.verify.verifier import verify


def make_judge_dataset(name="purity"):
    directory = processed_dir(name)
    records, themes, attempts = [], [], []
    vectors = []
    for topic, title in enumerate(("Too many ads", "Downloads fail")):
        start = len(records)
        for j in range(16):
            i = start + j
            text = ("There are no regional language lyrics in this application." if j == 0 else
                    "Great app but too many ads interrupt every song I play." if topic == 0 else
                    "Great app but downloads fail while I am listening offline.")
            text += f" Review {i}."
            rid, bid = f"00000000-0000-0000-0000-{i + 1:012d}", f"b{i:03d}"
            records.append(EvidenceRecord(
                record_id=rid, source_type="app_store", source_uri=f"https://example.test/{i}",
                content=text, content_raw=text, content_hash=f"{i:064x}", timestamp_source=j * 86400,
                timestamp_ingested=20 * 86400,
                provenance=Provenance(adapter="fixture", adapter_version="1", fetched_at=0, external_id=str(i)),
                blocks=[Block(block_id=bid, record_id=rid, ordinal=0, char_start=0,
                              char_end=len(text), text=text)]))
            vector = [0, 1] if j == 0 else [.2, .8] if j == 1 else [1, 0]
            vectors.append(np.asarray(vector) * (1 if topic == 0 else -1))
        members = records[start:]
        themes.append(Theme(theme_id=f"t{topic}", member_block_ids=[r.blocks[0].block_id for r in members],
                            member_record_ids=[r.record_id for r in members],
                            centroid=centroid(unit_embeddings(np.array(vectors[start:]))).tolist()))
        if topic == 0:
            themes.append(themes[-1].model_copy(update={
                "theme_id": "child", "parent_theme_id": "t0",
                "member_block_ids": [r.blocks[0].block_id for r in members[:8]],
                "member_record_ids": [r.record_id for r in members[:8]],
            }))
        for theme in themes:
            if theme.theme_id not in {a.theme_id for a in attempts}:
                label = ThemeLabel(label=title, summary=title, confidence=.9,
                                   citations=[{"record_id": r.record_id, "quote": r.content_raw}
                                              for r in members[2:5]])
                attempts.append(LabelAttempt(theme_id=theme.theme_id, attempt=1, model_requested="fake",
                                             label=label, verification=verify(label, theme.member_record_ids,
                                                                               {r.record_id: r.content_raw for r in records})))
    emb = np.array(vectors, dtype=np.float32)
    ids = [r.blocks[0].block_id for r in records]
    write_jsonl_atomic(directory / "records.jsonl", records)
    write_jsonl_atomic(directory / "themes.jsonl", themes)
    write_jsonl_atomic(directory / "labels.jsonl", attempts)
    write_json_atomic(directory / "label_stats.json", {"themes_sha256": sha256(
        (directory / "themes.jsonl").read_bytes()).hexdigest()})
    np.save(directory / "block_embeddings.npy", emb)
    (directory / "block_ids.txt").write_text("\n".join(ids) + "\n", encoding="utf-8")
    write_json_atomic(directory / "themes_meta.json", {"consolidation_space": "centered"})
    write_json_atomic(directory / "embed_stats.json", {"model_used": "toy", "n_blocks": len(ids)})
    write_json_atomic(directory / "dataset.json", {"source_type": "app_store"})
    return directory, themes, emb, ids, records


class FakeJudge:
    """Deterministic fixture oracle, deliberately not a semantic accuracy measurement."""
    def __init__(self, mode="normal", flip_reask=False):
        self.models = self
        self.calls = []
        self.mode, self.flip_reask = mode, flip_reask

    def generate_content(self, **kwargs):
        from unwrapathon.label.purity_judge import SCHEMA
        assert kwargs["config"].response_json_schema == SCHEMA
        self.calls.append(kwargs)
        prompt = json.loads(kwargs["contents"])
        rows = [{"id": r["id"], "belongs": "lyrics" not in r["text"]} for r in prompt["blocks"]]
        if self.flip_reask and prompt["batch"] == "B":
            rows = [{**row, "belongs": not row["belongs"]} for row in rows]
        if self.mode == "missing":
            rows = []
        if self.mode == "unknown":
            rows.append({"id": "not-an-input-id", "belongs": False})
        if self.mode == "duplicate":
            rows += rows[:1]
        text = "bad JSON" if self.mode == "malformed" else json.dumps({"judgements": rows})
        return SimpleNamespace(text=text, model_version="fake-gemini", usage_metadata=None,
                               candidates=[SimpleNamespace(finish_reason="STOP")], prompt_feedback=None)


class FakeOpenAIJudge:
    """The same oracle behind OpenAI's Responses API shape."""
    def __init__(self):
        self.responses = self
        self.calls = []

    def create(self, **kwargs):
        from unwrapathon.label.client import openai_schema
        from unwrapathon.label.purity_judge import SCHEMA
        assert kwargs["text"]["format"]["schema"] == openai_schema(SCHEMA)
        assert kwargs["text"]["format"]["strict"] is True
        self.calls.append(kwargs)
        prompt = json.loads(kwargs["input"])
        rows = [{"id": r["id"], "belongs": "lyrics" not in r["text"]} for r in prompt["blocks"]]
        return SimpleNamespace(output_text=json.dumps({"judgements": rows}), model="fake-luna",
                               status="completed", incomplete_details=None, output=[],
                               usage=SimpleNamespace(input_tokens=10, output_tokens=5,
                                                     input_tokens_details=None, output_tokens_details=None))

    def close(self):
        pass
