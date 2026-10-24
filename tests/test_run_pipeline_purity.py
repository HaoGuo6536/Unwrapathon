"""Exercise the runner's real purity/temporal/label/group/report tail without network."""

import json
import re
from types import SimpleNamespace

import numpy as np
import pytest
from fixtures.purity_judge_corpus import FakeJudge, make_judge_dataset
from test_label import Fake, gemini
from test_run_artifact import load_script

from unwrapathon.config import Settings
from unwrapathon.embed.model import ENCODING_SCHEME
from unwrapathon.group import stage as group_stage
from unwrapathon.ingest.spans import build_member_spans
from unwrapathon.label import stage as label_stage
from unwrapathon.report.run_artifact import RunArtifact
from unwrapathon.temporal import stage as temporal_stage
from unwrapathon.themes import purity
from unwrapathon.verify.verifier import verify


class LabelClient(Fake):
    def take(self, route, kwargs):
        self.calls.append((route, kwargs))
        rows = re.findall(r'<record id="([^"]+)">(.*?)</record>', kwargs["contents"], re.DOTALL)
        title = "Too many ads" if any("too many ads" in text for _, text in rows) else "Downloads fail"
        return gemini({"label": title, "summary": title, "confidence": .9,
                       "citations": [{"record_id": rid, "quote": text} for rid, text in rows[:3]]})


class Encoder:
    model_name = "toy"
    encoding_scheme = ENCODING_SCHEME

    def encode(self, texts):
        return np.array([[1., 0.] if "Too many ads" in t else [-1., 0.] for t in texts], dtype=np.float32)


@pytest.mark.parametrize("two_pass", [False, True])
def test_purified_runner_downstream_consistency(tmp_path, monkeypatch, two_pass):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    directory, _, _, _, records = make_judge_dataset()
    runner = load_script("run_pipeline")
    settings = Settings(min_records=3, theme_purity_min_interval=0)
    monkeypatch.setattr(runner, "config", SimpleNamespace(load_env=lambda: None, Settings=lambda: settings))
    label_client, judge_client = LabelClient(), FakeJudge()
    real_label, real_group, real_purity = label_stage.run_stage, group_stage.run_stage, purity.run_stage
    seen, drift_memberships = [], []

    def labelled(dataset, settings, **kwargs):
        seen.append("label")
        return real_label(dataset, settings, **{**kwargs, "offline": False, "client": label_client})

    def judged(dataset, settings, **kwargs):
        seen.append("purity")
        return real_purity(dataset, settings, **{**kwargs, "offline": False, "client": judge_client})

    def grouped(dataset, settings, **kwargs):
        seen.append("group")
        return real_group(dataset, settings, **{**kwargs, "offline": False, "client": label_client,
                                               "embedder": Encoder()})

    original_readout = temporal_stage.load_readout
    def drift(directory, themes, *args):
        seen.append("temporal")
        drift_memberships.append({b for t in themes for b in t.member_block_ids})
        return original_readout(directory, themes, *args)

    monkeypatch.setattr(label_stage, "run_stage", labelled)
    monkeypatch.setattr(group_stage, "run_stage", grouped)
    monkeypatch.setattr(purity, "run_stage", judged)
    monkeypatch.setattr(temporal_stage, "load_readout", drift)
    options = [] if two_pass else ["--no-split"]
    assert runner.main(["--dataset", "purity", "--from", "temporal", "--offline", *options]) == 0
    assert seen == ["temporal", "label", "purity", "temporal", "label", "group"]
    assert "b000" in drift_memberships[0] and "b000" not in drift_memberships[-1]
    assert judge_client.calls and label_client.calls
    run = RunArtifact.model_validate_json((directory / "run.json").read_text(encoding="utf-8"))
    assert len(run.topics) == 2 and len(run.themes) == 3
    by_record = {r.record_id: r for r in records}
    raw = {r.record_id: r.content_raw for r in records}
    for theme in run.themes:
        assert "b000" not in theme.member_block_ids and "b016" not in theme.member_block_ids
        result = verify(theme.label, theme.member_record_ids, raw,
                        member_spans=build_member_spans(theme, by_record))
        assert not result.failures
        assert sum(theme.bucket_counts.values()) == theme.record_count
        assert sum(theme.state.n) == theme.record_count
    assert sorted(sum(t.bucket_counts.values()) for t in run.topics) == [15, 15]
    assert run.meta.counts.noise_blocks == 2
    assert all(not t.drift or all(q.block_id in t.member_block_ids for q in t.drift.quotes) for t in run.themes)
    calls = len(label_client.calls)
    real_label("purity", settings, client=label_client)
    assert len(label_client.calls) == calls  # Unchanged prompts reuse the existing label cache.


def test_runner_quota_stop_does_not_run_downstream(tmp_path, monkeypatch):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    make_judge_dataset()
    runner = load_script("run_pipeline")
    seen = []
    def imported(name):
        seen.append(name)
        assert name == "unwrapathon.themes.purity"
        return SimpleNamespace(run_stage=lambda *a, **kw: {"status": "quota_stop"})
    monkeypatch.setattr(runner, "importlib", SimpleNamespace(import_module=imported))
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    assert runner.main(["--dataset", "purity", "--from", "purity", "--offline"]) == 2
    assert seen == ["unwrapathon.themes.purity"]


def test_planner_writes_prompts_but_not_dataset(tmp_path, monkeypatch):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    directory, *_ = make_judge_dataset()
    before = {p.name: p.read_bytes() for p in directory.iterdir()}
    planner = load_script("purity_plan")
    output = tmp_path / "prompts"
    result = planner.plan("purity", output, Settings(min_records=3, theme_purity_reask_percent=10.0))
    assert result["candidates"] == 10 and result["judge_batches"] == 3
    assert result["reask_batches"] == 1 and result["expected_calls_no_retries"] == 7
    assert {p.name: p.read_bytes() for p in directory.iterdir()} == before
    assert len(list(output.glob("judge-*.json"))) == 4
    prompts = [json.loads(p.read_text(encoding="utf-8"))["request"]["user"] for p in output.glob("judge-*.json")]
    assert {json.loads(prompt)["batch"] for prompt in prompts} == {"A", "B"}


def test_all_themes_dropped_still_publishes_valid_empty_run(tmp_path, monkeypatch):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    directory, *_ = make_judge_dataset()
    settings = Settings(min_records=16, theme_purity_min_interval=0)
    # Fill the judge cache using only a fake, then let the actual runner replay it.
    originals = {p.name: p.read_bytes() for p in directory.iterdir()}
    purity.run_stage("purity", settings, client=FakeJudge())
    for name, payload in originals.items():
        (directory / name).write_bytes(payload)
    for name in ("purity.json", "purity_input.json"):
        (directory / name).unlink()
    runner = load_script("run_pipeline")
    monkeypatch.setattr(runner, "config", SimpleNamespace(load_env=lambda: None, Settings=lambda: settings))
    monkeypatch.setattr(group_stage, "Embedder", lambda **kw: Encoder())
    assert runner.main(["--dataset", "purity", "--from", "purity", "--offline"]) == 0
    run = RunArtifact.model_validate_json((directory / "run.json").read_text(encoding="utf-8"))
    assert not run.themes and not run.topics and run.meta.counts.noise_blocks == 32
    assert not json.loads((directory / "temporal.json").read_text())["themes"]
