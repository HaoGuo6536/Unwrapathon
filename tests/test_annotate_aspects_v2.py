"""Offline selection and named-guideline contracts for teacher v2."""

import hashlib
import json
import socket
from dataclasses import dataclass
from types import SimpleNamespace as NS

import numpy as np
import pytest
from test_annotate_aspects import FakeClient, aspects, record, selection

from unwrapathon.label.aspect_guidelines import GUIDELINES, get_guideline
from unwrapathon.label.cache import cache_key
from unwrapathon.label.prompt import ASPECT_SYSTEM_PROMPT, build_aspect_prompt
from unwrapathon.label.schema import ASPECT_BATCH_SCHEMA


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("network, Gemini client or .env access forbidden")
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(aspects, "make_aspect_client", forbidden)
    monkeypatch.setattr(aspects.config, "load_env", forbidden)


def pool(n=16):
    records = [record(i) for i in range(n)]
    detections = {r.record_id: {"gain": i / 10000, "flagged": i % 3 == 0}
                  for i, r in enumerate(records)}
    return records, detections


@pytest.mark.parametrize("n,options,expected", [
    (16, {"per_half": 4, "test_per_half": 2},
     "9c67c3d82c6d04283f032227f554c80df1c7546507284512fe10e4d41b9457cf"),
    (1600, {}, "a08d9c13d3342412807b09061bf2458456938a71a79cf752b788518205f1a99e"),
])
def test_v1_selection_bytes_pinned_to_pre_change_script(tmp_path, n, options, expected):
    rows, _ = aspects.select_reviews(*pool(n), **options)
    path = tmp_path / "selection.jsonl"
    aspects.write_jsonl_atomic(path, rows)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
    assert aspects.selection_options(650, 150, None, []) == {
        "selection": "random_first_650_650_test150_min20chars_4words_v1"}


def test_v1_response_key_bytes_pinned_to_pre_change_script():
    prompt = "fixed prompt Café"
    base = cache_key(provider="gemini", model="fixed-model", system=ASPECT_SYSTEM_PROMPT,
                     schema=ASPECT_BATCH_SCHEMA, effort="medium", user=prompt,
                     max_tokens=16000, thinking_level="low")
    legacy = aspects.digest({"label_cache_key": base, "aspect_response_version": 2})
    assert legacy == "a657787cf68d8af7fda45d89fc793d1db3676dd118c78eca8eaa8347ceeea874"
    assert aspects.response_key("fixed-model", prompt) == legacy
    assert aspects.response_key("fixed-model", prompt, guideline="v1") == legacy


@pytest.mark.parametrize("guideline", GUIDELINES)
def test_guideline_routes_requests_response_and_preflight_keys(tmp_path, guideline):
    records = [record(0)]
    fake = FakeClient()
    rows, stats = aspects.annotate({r.record_id: r for r in records}, selection(records),
                                   tmp_path, model="fixed-model", client=fake, guideline=guideline)
    assert rows[0]["status"] == "accepted" and stats["api_calls"] == 2
    assert all(c["config"].system_instruction == get_guideline(guideline) for c in fake.calls)
    prompt = build_aspect_prompt(records)
    expected = aspects.response_key("fixed-model", prompt, guideline=guideline)
    assert (tmp_path / f"response_{expected}.json").exists()
    preflight = json.loads(next(tmp_path.glob("preflight_*.json")).read_text())
    assert preflight["key"] == aspects.digest({
        "model": "fixed-model", "system": get_guideline(guideline), "schema": ASPECT_BATCH_SCHEMA,
        "prompt": preflight["prompt"], "max_tokens": 256, "thinking_level": "low"})
    assert len({aspects.response_key("fixed-model", prompt, guideline=g) for g in GUIDELINES}) == 3
    meta = json.loads((tmp_path / "selection_meta.json").read_text())
    assert meta["annotation"] == {"guideline": guideline, "system_sha256": hashlib.sha256(
        get_guideline(guideline).encode()).hexdigest()}
    replay, replay_stats = aspects.annotate({r.record_id: r for r in records}, selection(records),
                                            tmp_path, model="fixed-model", guideline=guideline)
    assert replay == rows and replay_stats["api_calls"] == 0
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    with pytest.raises(ValueError, match="choose another --output-dir"):
        aspects.annotate({}, [], tmp_path, model="fixed-model",
                         guideline="v2-claim" if guideline != "v2-claim" else "v1")
    assert before == {p.name: p.read_bytes() for p in tmp_path.iterdir()}


@pytest.mark.parametrize("artifact", ["response_legacy.json", "teacher.jsonl"])
def test_legacy_paid_artifacts_refuse_v2(tmp_path, artifact):
    (tmp_path / artifact).write_text('{}' if artifact.startswith("response") else
                                    json.dumps({"status": "accepted", "attempts": 1}) + "\n")
    with pytest.raises(ValueError, match="choose another --output-dir"):
        aspects.bind_annotation(tmp_path, "v2-aspect")


def test_changed_system_string_under_same_name_refuses(tmp_path, monkeypatch):
    aspects.bind_annotation(tmp_path, "v2-aspect")
    monkeypatch.setitem(GUIDELINES, "v2-aspect", get_guideline("v2-aspect") + "changed")
    with pytest.raises(ValueError, match="choose another --output-dir"):
        aspects.bind_annotation(tmp_path, "v2-aspect")


def test_pool_and_test_only_exclusions_and_cap():
    records, detections = pool(40)
    options = {"per_half": 10, "test_per_half": 3}
    original, _ = aspects.select_reviews(records, detections, **options)
    banned = {r["record_id"] for r in original if r["split"] == "test"}
    changed, stats = aspects.select_reviews(records, detections, exclude_test_ids=banned, **options)
    assert {(r["record_id"], r["selection_half"]) for r in changed} == {
        (r["record_id"], r["selection_half"]) for r in original}
    assert not banned & {r["record_id"] for r in changed if r["split"] == "test"}
    assert banned <= {r["record_id"] for r in changed if r["split"] == "train"}
    assert set(stats["strata"].values()) == {3, 7}
    with pytest.raises(ValueError, match="Not enough TEST-eligible"):
        aspects.select_reviews(records, detections, exclude_test_ids={r.record_id for r in records}, **options)
    records += [record(100, "four words then " + "x" * 100)]
    rows, stats = aspects.select_reviews(records, detections, exclude_ids={records[0].record_id},
                                         max_chars=100, **options)
    assert stats["eligible"] == 39
    assert not {records[0].record_id, "r00100"} & {r["record_id"] for r in rows}
    assert aspects.in_selection_pool(record(101, "a b c " + "x" * 94), set(), 100)


@pytest.mark.parametrize("data", [{}, {"record_ids": "abc"}, [None], [1], [""]])
def test_bad_exclusion_files_fail_closed(tmp_path, data):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Exclusions must contain"):
        aspects.load_exclusions([path])


@pytest.mark.parametrize("separator", ["\u2028", "\u0085"])
def test_teacher_jsonl_uses_physical_lines_not_unicode_text_boundaries(tmp_path, separator):
    path = tmp_path / "teacher.jsonl"
    aspects.write_jsonl_atomic(path, [{"record_id": "train", "split": "train", "status": "accepted",
                                      "attempts": 1, "points": [{"span": "raw" + separator + "text"}]},
                                     {"record_id": "test", "split": "test"}])
    excluded, test_excluded, _ = aspects.load_exclusions([], [path])
    assert excluded == set() and test_excluded == {"train"}
    aspects.bind_annotation(tmp_path, "v1")
    with pytest.raises(ValueError, match="choose another --output-dir"):
        aspects.bind_annotation(tmp_path, "v2-aspect")


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    inputs, output = tmp_path / "inputs", tmp_path / "out"
    inputs.mkdir()
    records, _ = pool(40)
    records += [record(100, "four words then " + "x" * 100)]
    aspects.write_jsonl_atomic(inputs / "records.jsonl", records)
    for name in ("themes.jsonl", "labels.jsonl", "block_ids.txt"):
        (inputs / name).write_text("")
    (inputs / "embed_stats.json").write_text('{"model_used": "stub"}')
    np.save(inputs / "block_embeddings.npy", np.zeros((0, 3)))
    monkeypatch.setattr(aspects, "CanonicalPool", lambda *a, **kw: NS(
        model_name="stub", encoding_scheme="stub", close=lambda: None))
    monkeypatch.setattr(aspects, "group_themes", lambda *a, **kw: [])
    monkeypatch.setattr(aspects, "build_group_space", lambda *a: NS(group_ids=("a", "b")))
    scored = []

    @dataclass
    class Detection:
        gain: float = .2
        flagged: bool = True

    def detect(text, *args):
        scored.append(text)
        return Detection()
    monkeypatch.setattr(aspects, "detect_review", detect)
    return inputs, output, records, scored


def test_dry_run_is_output_contained_guideline_independent_and_fingerprinted(prepared, tmp_path):
    inputs, output, records, scored = prepared
    exclude, more, test_only = [tmp_path / name for name in ("exclude.json", "more.json", "train.jsonl")]
    exclude.write_text(json.dumps({"record_ids": [records[0].record_id]}))
    more.write_text(json.dumps([records[1].record_id]))
    aspects.write_jsonl_atomic(test_only, [{"record_id": records[2].record_id, "split": "train"},
                                         {"record_id": records[3].record_id, "split": "test"}])
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    args = ["--dry-run", "--input-dir", str(inputs), "--output-dir", str(output),
            "--per-half", "4", "--test-per-half", "2", "--seed", "4242", "--max-chars", "100",
            "--exclude-ids", str(exclude), "--exclude-ids", str(more), "--exclude-test-ids", str(test_only)]
    assert aspects.main([*args, "--guideline", "v2-aspect"]) == 0
    assert all(p.read_bytes() == blob for p, blob in before.items())
    assert all(p.is_relative_to(output) for p in tmp_path.rglob("*") if p.is_file() and p not in before)
    assert not set(scored) & {records[i].content for i in (0, 1, 40)}
    selection_bytes = (output / "selection.jsonl").read_bytes()
    meta_bytes = (output / "selection_meta.json").read_bytes()
    meta = json.loads(meta_bytes)
    assert "annotation" not in meta
    assert meta["stats"]["excluded_by_max_chars"] == 1
    assert meta["stats"]["excluded_by_ids"] == 2
    assert meta["stats"]["test_excluded_ids"] == 1
    assert meta["stats"]["eligible"] == 38
    assert [f["sha256"] for f in meta["identity"]["exclusions"]] == [
        hashlib.sha256(p.read_bytes()).hexdigest() for p in (exclude, more, test_only)]
    assert aspects.main([*args, "--guideline", "v2-claim"]) == 0
    assert (output / "selection.jsonl").read_bytes() == selection_bytes
    assert (output / "selection_meta.json").read_bytes() == meta_bytes
    for extra in (["--seed", "43"], ["--per-half", "5"], ["--test-per-half", "1"],
                  ["--max-chars", "99"]):
        assert aspects.main([*args, *extra]) == 2
    exclude.write_text(json.dumps([records[4].record_id]))
    assert aspects.main(args) == 2


def test_live_mismatch_refuses_before_env_or_client(prepared):
    inputs, output, _records, _ = prepared
    options = ["--input-dir", str(inputs), "--output-dir", str(output),
               "--per-half", "4", "--test-per-half", "2"]
    assert aspects.main(["--dry-run", *options]) == 0
    aspects.bind_annotation(output, "v2-aspect")
    before = {p.name: p.read_bytes() for p in output.iterdir()}
    assert aspects.main(["--live", "--load-env", "--guideline", "v2-claim", *options]) == 2
    assert before == {p.name: p.read_bytes() for p in output.iterdir()}
