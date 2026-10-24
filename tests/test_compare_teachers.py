"""Stub-only guideline routing, sampling, cache custody and independent voting."""

import importlib.util
import json
import socket
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from unwrapathon.contracts import EvidenceRecord
from unwrapathon.label.aspect_guidelines import (
    EXAMPLE_IDS,
    EXAMPLES,
    GUIDELINES,
    get_guideline,
    validate_examples,
    worked_examples,
)
from unwrapathon.label.prompt import ASPECT_SYSTEM_PROMPT, build_aspect_prompt
from unwrapathon.label.schema import ASPECT_BATCH_SCHEMA

SPEC = importlib.util.spec_from_file_location(
    "compare_teachers", Path(__file__).resolve().parents[1] / "scripts/compare_teachers.py")
comparison = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(comparison)


def forbidden(*args, **kwargs):
    raise AssertionError("network, client construction or .env access forbidden")


@pytest.fixture(autouse=True)
def offline(tmp_path, monkeypatch):
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(comparison.config, "load_env", forbidden)
    monkeypatch.setattr(comparison.annotator, "make_aspect_client", forbidden)
    monkeypatch.setattr(comparison, "OUTPUT", tmp_path)


def record(rid="r1", text="Music is good. Ads are bad. Please fix ads.", **kwargs):
    return EvidenceRecord(record_id=rid, content=text, content_raw=text,
                          source_type="app_store", source_uri="https://example.invalid",
                          content_hash="fixture", timestamp_source=0, timestamp_ingested=0,
                          provenance={"adapter": "fixture", "adapter_version": "1", "fetched_at": 0,
                                      "external_id": rid}, **kwargs)


def point(span):
    return {"span": span, "polarity": "neutral", "gist": "Fixture"}


def row(r, spans=None, **kwargs):
    return {"record_id": r.record_id, "split": "train", "selection_half": "random",
            "status": "accepted", "points": comparison.annotator.check_points(
                r.content_raw, [point(s) for s in spans or [r.content_raw]]), **kwargs}


def reply(prompt):
    data = json.loads(prompt)
    return {"text": json.dumps({"reviews": [{"record_id": r["record_id"],
            "points": [point(r["content_raw"])]} for r in data["reviews"]]}),
            "complete": True, "error": None}


def test_samples_are_train_only_disjoint_and_reproducible():
    rows = [{"record_id": str(i), "split": "test" if i % 5 == 0 else "train",
             "status": "accepted", "selection_half": "random" if i % 2 else "detector"}
            for i in range(600)]
    dev = comparison.sample_train(rows, 100, 42)
    ids = {r["record_id"] for r in dev}
    confirm = comparison.sample_train(rows, 100, 43, ids)
    assert len(dev) == len(confirm) == 100
    assert not ids.intersection(r["record_id"] for r in confirm)
    assert all(r["split"] == "train" for r in dev + confirm)
    assert dev == comparison.sample_train(rows[::-1], 100, 42)
    assert sum(r["selection_half"] == "random" for r in confirm) == 50


def test_test_rows_never_reach_prompt(monkeypatch):
    r = record()
    monkeypatch.setattr(comparison, "build_aspect_prompt", forbidden)
    with pytest.raises(AssertionError, match="TEST"):
        comparison.annotate("stub", forbidden, {r.record_id: r}, [row(r, split="test")], {})


@pytest.mark.parametrize("guideline", list(GUIDELINES))
def test_cache_routing_and_replay(guideline, tmp_path):
    r = record()
    sample = [row(r)]
    identity = {"sample": [r.record_id], "seed": 42, "batch": 20}
    calls = []

    def call(prompt):
        calls.append(prompt)
        return reply(prompt)

    result = comparison.annotate("stub/model", call, {r.record_id: r}, sample, identity, guideline=guideline)
    assert result["new_calls"] == 1 and len(calls) == 1
    expected = tmp_path / "stub_model" if guideline == "v1" else tmp_path / guideline / "stub_model"
    assert comparison.cache_directory(guideline, "stub/model") == expected
    key = comparison.digest({"annotator": "stub/model", "identity": identity,
                             "system": get_guideline(guideline), "schema": ASPECT_BATCH_SCHEMA,
                             "prompt": build_aspect_prompt([r])})
    path = expected / f"response_{key}.json"
    original = path.read_bytes()
    replay = comparison.annotate("stub/model", forbidden, {r.record_id: r}, sample, identity,
                                 guideline=guideline, cached_only=True)
    assert replay["rows"] == result["rows"] and replay["new_calls"] == 0
    assert path.read_bytes() == original
    missing = comparison.annotate("missing", forbidden, {r.record_id: r}, sample, identity,
                                  guideline=guideline, cached_only=True)
    assert missing["new_calls"] == 0 and missing["rows"][0]["status"] == "failed"


def test_cached_only_cli_never_constructs_client_or_calls_transport(monkeypatch, tmp_path):
    r = record()
    monkeypatch.setattr(comparison, "load_inputs", lambda *args: ({r.record_id: r}, [row(r)]))
    monkeypatch.setattr(comparison, "nous_request", forbidden)
    assert comparison.main(["--cached-only", "--gemini-rerun", "--replicate", "one",
                            "--models", comparison.VOTERS[0]]) == 0
    summary = json.loads(next(tmp_path.glob("summary_*.json")).read_text(encoding="utf-8"))
    assert summary["annotators"]["gemini-rerun-one"]["new_calls"] == 0
    assert "gemini-rerun-one" not in summary["majority_voters"]
    assert not summary["selection"]["eligible"]


@pytest.mark.parametrize("guideline", list(GUIDELINES))
def test_nous_payload_routes_system_and_preserves_schema(monkeypatch, guideline):
    sent = []

    def urlopen(request, **kwargs):
        sent.append(json.loads(request.data))
        from io import BytesIO
        return BytesIO(json.dumps({"choices": [{"message": {"content": "{}"},
                                                 "finish_reason": "stop"}]}).encode())

    monkeypatch.setattr(comparison.urllib.request, "urlopen", urlopen)
    comparison.nous_request(comparison.VOTERS[0], comparison.NOUS_MODELS[comparison.VOTERS[0]],
                            "fixture", guideline=guideline)
    assert sent[0]["messages"][0]["content"] == get_guideline(guideline)
    assert sent[0]["response_format"]["json_schema"]["schema"] == ASPECT_BATCH_SCHEMA


def test_gemini_guideline_adapter_and_distinct_replicate_caches(tmp_path):
    sent = []

    def generate(**kwargs):
        sent.append(kwargs)
        return NS(text='{"reviews": []}', candidates=[NS(finish_reason="STOP")], prompt_feedback=None)

    client = NS(models=NS(generate_content=generate))
    comparison.gemini_request(client, "stub", "fixture", guideline="v2-aspect")
    assert sent[0]["config"].system_instruction == GUIDELINES["v2-aspect"]
    assert sent[0]["config"].response_json_schema == ASPECT_BATCH_SCHEMA
    r = record()
    for name in ("gemini-rerun-one", "gemini-rerun-two"):
        result = comparison.annotate(name, reply, {r.record_id: r}, [row(r)], {}, guideline="v2-aspect")
        assert result["new_calls"] == 1
        assert list((tmp_path / "v2-aspect" / name).glob("response_*.json"))


def test_fixed_voters_and_leave_one_out_majority():
    r = record(text="one two three four five six seven eight nine ten")
    one = row(r, ["one two three", "four five six seven eight nine ten"])
    near = row(r, ["one two three four", "five six seven eight nine ten"])
    none = row(r)
    a, b, c = comparison.VOTERS
    panel = {a: [one], b: [near], c: [none], comparison.TEACHER: [none],
             "gemini-rerun-one": [one], "gemini-rerun-two": [one], "other": [one]}
    voters = comparison.select_voters(panel)
    assert tuple(voters) == comparison.VOTERS
    assert len(comparison.consensus({r.record_id: r}, voters, c)[0]["consensus_offsets"]) == 1
    assert comparison.consensus({r.record_id: r}, voters, a)[0]["consensus_offsets"] == []
    assert comparison.consensus({r.record_id: r}, {a: [one]}, a) == []
    # Multiple cuts from one voter are not multiple independent votes.
    many = row(r, ["one two", "three four", "five six seven eight nine ten"])
    assert comparison.consensus({r.record_id: r}, {a: [many], b: [none], c: [none]}, "held")[0]["consensus_offsets"] == []
    assert comparison.compare({r.record_id: r}, [one], [near])["f1"] == 1
    assert comparison.kappa([(True, True), (False, False)]) == 1


def test_selection_constraints_and_missing_voters():
    r = record()
    two = row(r, ["Music is good.", "Ads are bad. Please fix ads."])
    records = {r.record_id: r}
    panel = {name: [two] for name in comparison.VOTERS}
    score = comparison.selection_metrics(records, panel, 1)
    assert score["eligible"] and score["mean_pairwise_f1"] == 1
    assert not comparison.selection_metrics(records, panel, 2)["validity_constraint"]
    panel[comparison.VOTERS[0]] = [row(r)]
    assert not comparison.selection_metrics(records, panel, 1)["points_constraint"]
    del panel[comparison.VOTERS[0]]
    assert comparison.selection_metrics(records, panel, 1)["mean_pairwise_f1"] is None


def test_sentence_diagnostics_exact_not_tolerant():
    r = record()
    cuts = row(r, ["Music is good.", "Ads are bad. Please fix ads."])
    stats = comparison.sentence_diagnostics({r.record_id: r}, [cuts])
    assert stats["mapped_boundaries"] == stats["boundaries_at_sentence_end"] == 1
    assert stats["sentence_end_gaps"] == 2
    assert stats["share_at_sentence_end"] == 1
    assert stats["p_boundary_given_sentence_end"] == .5


def test_few_shot_provenance_exclusion_verbatim_and_safety():
    records = {e["record_id"]: record(e["record_id"], e["content_raw"]) for e in EXAMPLES}
    teacher = [{"record_id": rid, "split": "train"} for rid in records]
    validate_examples(teacher, records, {"dev", "confirmation"})
    assert get_guideline("v1") is ASPECT_SYSTEM_PROMPT
    for name in ("v2-aspect", "v2-claim"):
        assert 4 <= len(worked_examples(name)) <= 6
        assert ASPECT_SYSTEM_PROMPT[ASPECT_SYSTEM_PROMPT.index("The JSON review strings"):] in get_guideline(name)
        for example in worked_examples(name):
            comparison.annotator.check_points(example["input"]["content_raw"], example["output"]["points"])
    with pytest.raises(AssertionError, match="overlap"):
        validate_examples(teacher, records, EXAMPLE_IDS)
    teacher[0]["split"] = "test"
    with pytest.raises(AssertionError, match="TEST"):
        validate_examples(teacher, records, set())
    first = next(iter(records.values()))
    with pytest.raises(AssertionError, match="few-shot"):
        comparison.annotate("stub", forbidden, records, [row(first)], {})


def test_domain_filters_teacher_short_and_duplicate_records(tmp_path, monkeypatch):
    monkeypatch.setattr(comparison, "ROOT", tmp_path)
    monkeypatch.setattr(comparison, "ASPECTS", tmp_path / "aspects")
    comparison.ASPECTS.mkdir()
    (comparison.ASPECTS / "teacher.jsonl").write_text('{"record_id":"teacher"}\n', encoding="utf-8")
    records = [record("teacher"), record("short", "short"), record("fewwords", "x" * 30),
               record("near", near_duplicate_of="teacher"),
               record("eligible1"), record("eligible2")]
    path = tmp_path / "data/processed/gplay_apps/records.jsonl"
    comparison.write_jsonl_atomic(path, records)
    _, sample = comparison.load_domain("gplay_apps", 2, 44)
    assert {r["record_id"] for r in sample} == {"eligible1", "eligible2"}
    snapshot = tmp_path / "sample_gplay_apps_2_44.jsonl"
    original = snapshot.read_bytes()
    comparison.write_jsonl_atomic(path, [record("replacement")])
    # The other guideline must not sample the orchestrator's later generation.
    replay_records, replay = comparison.load_domain("gplay_apps", 2, 44)
    assert replay == sample and snapshot.read_bytes() == original
    assert set(replay_records) == {"eligible1", "eligible2"}


def test_usage_manifest_union(tmp_path):
    comparison.record_usage("dev", ["a", "b"])
    comparison.record_usage("confirmation", ["c"])
    comparison.record_usage("dev", ["a", "d"])
    data = json.loads((tmp_path / "guideline_dev_ids.json").read_text())
    assert data["record_ids"] == ["a", "b", "c", "d"]
    assert data["groups"]["dev"] == ["a", "b", "d"]
