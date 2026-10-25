"""Offline acceptance for both providers, correction, cache, and CLI persistence."""

import asyncio
import hashlib
import json
import logging
import re
import socket
import subprocess
import sys
from copy import deepcopy
from dataclasses import asdict, fields
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest
from google.genai import errors, types

from unwrapathon.config import Settings
from unwrapathon.contracts import (
    Block,
    EvidenceRecord,
    Theme,
    ThemeLabel,
    Verdict,
    VerificationResult,
)
from unwrapathon.ingest.normalise import normalise
from unwrapathon.ingest.spans import build_member_spans
from unwrapathon.io import read_jsonl, write_json_atomic, write_jsonl_atomic
from unwrapathon.label import client as client_module
from unwrapathon.label import run as run_module
from unwrapathon.label.cache import cache_key, read_cached, write_cached
from unwrapathon.label.client import CallResult, acall_structured, call_structured
from unwrapathon.label.prompt import SYSTEM_PROMPT, build_theme_prompt
from unwrapathon.label.run import LabelAttempt, label_themes
from unwrapathon.label.schema import THEME_LABEL_SCHEMA, check_label_limits
from unwrapathon.label.stage import run_stage
from unwrapathon.log import drain_fallbacks
from unwrapathon.paths import cache_dir, processed_dir

FIXTURE = Path(__file__).parent / "fixtures/label_themes.json"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    original_connect = socket.socket.connect
    socketpair_code = getattr(socket.socketpair, "__code__", None)

    def forbidden(*args, **kwargs):
        raise AssertionError("network forbidden in offline tests")

    def guarded_connect(sock, address):
        # Windows asyncio creates a loopback socketpair for its wake-up pipe.
        # Permit only that exact stdlib caller, not arbitrary loopback traffic.
        if socketpair_code is not None and sys._getframe(1).f_code is socketpair_code:
            return original_connect(sock, address)
        return forbidden()

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    drain_fallbacks()
    yield
    drain_fallbacks()


class Fake:
    """Same recorder presents both documented SDK call surfaces."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []
        self.aio = NS(models=NS(generate_content=self.generate))
        self.messages = NS(create=self.regular)
        self.beta = NS(messages=NS(create=self.beta_create))
        self.aio.messages = self.messages
        self.aio.beta = self.beta
        self.sync = NS(
            models=NS(generate_content=lambda **kw: self.take("gemini-sync", kw)),
            aio=self.aio,
            messages=NS(create=lambda **kw: self.take("regular", kw)),
            beta=NS(messages=NS(create=lambda **kw: self.take("beta", kw))),
        )

    async def generate(self, **kwargs):
        return self.take("gemini", kwargs)

    async def regular(self, **kwargs):
        return self.take("regular", kwargs)

    async def beta_create(self, **kwargs):
        return self.take("beta", kwargs)

    def take(self, route, kwargs):
        self.calls.append((route, kwargs))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def payload(records):
    return {"label": "Offline playback fails", "summary": "Downloaded audio is unreliable.",
            "citations": [{"record_id": r.record_id, "quote": r.content_raw} for r in records[:3]],
            "confidence": 0.1}


def gemini(data=None, *, finish="STOP", blocked=None, candidates=True, text=None):
    return NS(text=text if text is not None else json.dumps(data),
              candidates=[NS(finish_reason=finish)] if candidates else [],
              prompt_feedback=NS(block_reason=blocked), model_version="gemini-served",
              usage_metadata=NS(prompt_token_count=100, candidates_token_count=20,
                                thoughts_token_count=5, cached_content_token_count=30))


def anthropic(data=None, *, stop="end_turn", fallback=False):
    return NS(stop_reason=stop, stop_details=NS(category="safety"), model="claude-served",
              content=[NS(type="thinking", thinking="private"), NS(type="fallback"),
                       NS(type="text", text=json.dumps(data))],
              usage=NS(input_tokens=100, output_tokens=20, cache_read_input_tokens=30,
                       iterations=[{"type": "fallback_message"}] if fallback else []))


def call(fake, provider="gemini", model=None, *, asynchronous=False, **kwargs):
    kwargs.update(provider=provider,
                  model=model or ("gemini-3.8-flash" if provider == "gemini" else "claude-opus-5-5"),
                  system=SYSTEM_PROMPT, user="evidence", schema=THEME_LABEL_SCHEMA)
    if asynchronous:
        return asyncio.run(acall_structured(fake, **kwargs))
    return call_structured(fake.sync, **kwargs)


@pytest.fixture
def dataset(tmp_path, monkeypatch):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    entry = json.loads(FIXTURE.read_text(encoding="utf-8"))[0]
    records = []
    for i, raw in enumerate(entry["records"]):
        rid, text = raw["record_id"], raw["content_raw"]
        records.append(EvidenceRecord(
            **raw, source_type="app_store", source_uri="https://example.invalid/" + rid,
            content=normalise(text), content_hash="fixture", timestamp_source=i,
            timestamp_ingested=0,
            provenance={"adapter": "fixture", "adapter_version": "1", "fetched_at": 0,
                        "external_id": rid},
            blocks=[Block(block_id=f"b{i}", record_id=rid, ordinal=0, char_start=0,
                          char_end=len(text), text=text)],
        ))
    theme = Theme(theme_id="parent", member_block_ids=[f"b{i}" for i in range(3)],
                  member_record_ids=[r.record_id for r in records], centroid=[1, 0])
    root = processed_dir("labels")
    write_jsonl_atomic(root / "records.jsonl", records)
    write_jsonl_atomic(root / "themes.jsonl", [theme])
    np.save(root / "block_embeddings.npy", np.array([[1, 0], [0.5, 0.5], [0, 1]]))
    (root / "block_ids.txt").write_text("b0\nb1\nb2\n", encoding="utf-8")
    return records, theme, root


def run(fake=None, **kwargs):
    return asyncio.run(label_themes("labels", Settings(min_records=3), client=fake, **kwargs))


def test_schema_forbids_extra(dataset):
    data = payload(dataset[0])
    assert THEME_LABEL_SCHEMA["additionalProperties"] is False
    assert THEME_LABEL_SCHEMA["properties"]["citations"]["items"]["additionalProperties"] is False
    for mutate in (lambda d: d.update(extra=True), lambda d: d["citations"][0].update(extra=True),
                   lambda d: d.pop("summary")):
        bad = deepcopy(data)
        mutate(bad)
        assert call(Fake(gemini(bad))).error == "unparseable output"


def test_prompt_uses_content_raw_and_ids(dataset):
    records, theme, _ = dataset
    prompt = build_theme_prompt(theme, {r.record_id: r for r in records},
                                np.array([[1, 0], [0.5, 0.5], [0, 1]]),
                                {f"b{i}": i for i in range(3)}, "Parent name", {0: 3})
    # Raw-not-normalised text is covered by test_prompt_whole_record_bytes_and_partial_raw_blocks,
    # whose fixture text normalise() changes; these fixture texts are already normal.
    assert "Parent label: Parent name" in prompt and "Bucket counts:" in prompt
    for record in records:
        assert f'<record id="{record.record_id}">{record.content_raw}</record>' in prompt
    assert prompt.index(records[0].record_id) < prompt.index(records[1].record_id)


def test_prompt_budget(dataset):
    records, theme, _ = dataset
    many = {}
    for index in range(40):
        record = records[0].model_copy(deep=True)
        record.record_id = f"record-{index:02d}"
        record.content_raw = "x" * 3000
        many[record.record_id] = record
    theme.member_record_ids = [*many, *many]
    prompt = build_theme_prompt(theme, many, np.array([[1, 0]]), {"b0": 0})
    assert len(prompt) <= 24000 and 0 < prompt.count("<record ") <= 25
    assert "x" * 2001 not in prompt
    for record in many.values():
        record.content_raw = "short raw evidence"
    prompt = build_theme_prompt(theme, many, np.array([[1, 0]]), {"b0": 0})
    assert prompt.count("<record ") == 25
    many["record-00"].near_duplicate_of = "other"
    assert 'id="record-00"' not in build_theme_prompt(theme, many, np.array([[1, 0]]), {"b0": 0})


def test_prompt_max_block_cosine_ranking(dataset):
    records, theme, _ = dataset
    records[2].blocks.append(records[2].blocks[0].model_copy(update={"block_id": "best"}))
    theme.member_block_ids.append("best")
    prompt = build_theme_prompt(theme, {r.record_id: r for r in records},
                                np.array([[0.5, 0.5], [0, 1], [-1, 0], [1, 0]]),
                                {"b0": 0, "b1": 1, "b2": 2, "best": 3})
    assert prompt.index(records[2].record_id) < prompt.index(records[0].record_id)


def test_opus_request_shape(dataset):
    fake = Fake(anthropic(payload(dataset[0])))
    assert call(fake, "anthropic").parsed is not None
    route, kwargs = fake.calls[0]
    assert route == "beta" and kwargs["fallbacks"] == "default"
    assert kwargs["betas"] == ["server-side-fallback-2026-07-01"]
    assert kwargs["thinking"] == {"type": "adaptive"}
    assert kwargs["output_config"] == {"effort": "medium", "format": {
        "type": "json_schema", "schema": THEME_LABEL_SCHEMA}}
    assert kwargs["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert kwargs["max_tokens"] == 16000
    assert len(kwargs["messages"]) == 1 and kwargs["messages"][0]["role"] == "user"
    assert not {"tool_choice", "temperature"} & kwargs.keys()


def test_haiku_request_has_no_fallbacks(dataset):
    fake = Fake(anthropic(payload(dataset[0])))
    call(fake, "anthropic", "claude-haiku-5-5")
    route, kwargs = fake.calls[0]
    assert route == "regular" and not {"betas", "fallbacks"} & kwargs.keys()


@pytest.mark.parametrize("model", ["gemini-3.8-flash", "gemini-3.5-flash-lite"])
def test_gemini_request_shape(dataset, model):
    fake = Fake(gemini(payload(dataset[0])))
    result = call(fake, model=model, thinking_level="low", max_tokens=2048)
    assert result.parsed is not None and result.model_served == "gemini-served"
    assert result.fell_back is False
    config = fake.calls[0][1]["config"]
    assert isinstance(config, types.GenerateContentConfig)
    assert config.system_instruction == SYSTEM_PROMPT
    assert config.response_mime_type == "application/json"
    assert config.response_json_schema == THEME_LABEL_SCHEMA
    assert config.thinking_config.thinking_level is types.ThinkingLevel.LOW
    assert "thinking_budget" not in config.thinking_config.model_dump(exclude_none=True)
    assert config.max_output_tokens == 2048
    assert result.usage == {"input_tokens": 100, "output_tokens": 20, "thoughts_tokens": 5,
                            "cache_read_input_tokens": 30}


@pytest.mark.parametrize("category", ["SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION"])
def test_gemini_safety_block_is_refusal(category):
    assert call(Fake(gemini(finish=category))).refusal_category == category
    assert call(Fake(gemini(blocked=category, candidates=False))).refusal_category == category
    assert call(Fake(gemini(candidates=False))).refusal_category == "NO_CANDIDATES"


@pytest.mark.parametrize("asynchronous", [False, True])
def test_gemini_429_backoff_then_error(monkeypatch, asynchronous):
    delays = []

    async def sleep(delay):
        delays.append(delay)

    monkeypatch.setattr(client_module.asyncio, "sleep", sleep)
    monkeypatch.setattr(client_module.time, "sleep", delays.append)
    fake = Fake(*(errors.APIError(429, {"error": {"message": "quota"}}) for _ in range(5)))
    result = call(fake, asynchronous=asynchronous)
    assert delays == [2, 4, 8, 16]
    assert len(fake.calls) == result.api_calls == 5 and "429" in result.error


@pytest.mark.parametrize("asynchronous", [False, True])
def test_gemini_retry_delay_and_recovery(dataset, monkeypatch, asynchronous):
    delays = []

    async def sleep(delay):
        delays.append(delay)

    monkeypatch.setattr(client_module.asyncio, "sleep", sleep)
    monkeypatch.setattr(client_module.time, "sleep", delays.append)
    error = errors.APIError(503, {"error": {"details": [{"retryDelay": "3.5s"}]}})
    fake = Fake(error, gemini(payload(dataset[0])))
    result = call(fake, asynchronous=asynchronous)
    assert delays == [3.5] and result.parsed is not None and result.api_calls == 2
    fake = Fake(errors.APIError(400, {"error": {"message": "do not log this"}}))
    assert "400" in call(fake, asynchronous=asynchronous).error and len(fake.calls) == 1


@pytest.mark.parametrize("provider", ["gemini", "anthropic"])
def test_retry_once_on_partial(dataset, provider):
    good = payload(dataset[0])
    bad = deepcopy(good)
    bad["citations"][1]["quote"] = "This quote was fabricated and is not in the raw review."
    response = gemini if provider == "gemini" else anthropic
    fake = Fake(response(bad), response(good))
    attempts = run(fake, provider=provider)
    assert [a.verification.verdict for a in attempts] == [Verdict.PARTIAL, Verdict.VERIFIED]
    first_kwargs, second_kwargs = fake.calls[0][1], fake.calls[1][1]
    prompts = ([first_kwargs["contents"], second_kwargs["contents"]] if provider == "gemini" else
               [first_kwargs["messages"][0]["content"], second_kwargs["messages"][0]["content"]])
    assert prompts[1].startswith(prompts[0])
    assert "these quotes were not verbatim; copy exactly" in prompts[1]
    for value in (bad["citations"][1]["record_id"], bad["citations"][1]["quote"], "QUOTE_NOT_VERBATIM"):
        assert value in prompts[1]
    assert len(fake.calls) == 2


@pytest.mark.parametrize("provider", ["gemini", "anthropic"])
def test_no_retry_on_verified(dataset, provider):
    response = gemini if provider == "gemini" else anthropic
    fake = Fake(response(payload(dataset[0])))
    attempts = run(fake, provider=provider)
    assert len(attempts) == len(fake.calls) == 1
    assert attempts[0].verification.verdict is Verdict.VERIFIED
    assert attempts[0].label.confidence == 0.1


def test_both_attempts_stored(dataset):
    records, _, root = dataset
    fake = Fake(gemini(text="broken"), gemini(payload(records)))
    stats = run_stage("labels", Settings(min_records=3), client=fake)
    stored = read_jsonl(root / "labels.jsonl", LabelAttempt)
    assert [a.attempt for a in stored] == [1, 2]
    assert stored[0].verification.checked == 0 and stored[0].error == "unparseable output"
    assert stored[1].verification.verdict is Verdict.VERIFIED
    assert stats["after_attempt_1"]["REJECTED"] == stats["final_verdict_counts"]["VERIFIED"] == 1
    assert stats["e5_rate"] == 1 and stats["e5_denominator"] == 1 and stats["retries"] == 1
    assert stats["api_calls"] == 2 and stats["token_totals"]["input_tokens"] == 200
    assert json.loads((root / "label_stats.json").read_text()) == stats
    assert stats["provider"] == "gemini" and stats["wall_time_s"] >= 0 and stats["fallbacks"] == []
    # The purity pass refuses labels written for a different themes build.
    assert stats["themes_sha256"] == hashlib.sha256((root / "themes.jsonl").read_bytes()).hexdigest()


@pytest.mark.parametrize("provider", ["gemini", "anthropic"])
def test_refusal_recorded_not_dropped(dataset, provider):
    response = gemini(finish="SAFETY") if provider == "gemini" else anthropic(stop="refusal")
    fake = Fake(response)
    attempts = run(fake, provider=provider)
    assert len(attempts) == len(fake.calls) == 1
    assert attempts[0].refusal_category and attempts[0].verification.checked == 0
    assert attempts[0].verification.verdict is Verdict.REJECTED
    assert "refusal" in attempts[0].verification.explanation


def test_fallback_served_logged(dataset, caplog):
    fake = Fake(anthropic(payload(dataset[0]), fallback=True))
    stats = run_stage("labels", Settings(min_records=3), provider="anthropic", client=fake)
    attempts = read_jsonl(dataset[2] / "labels.jsonl", LabelAttempt)
    assert attempts[0].fell_back and attempts[0].model_served == "claude-served"
    assert stats["fallback_count"] == 1 and stats["models_served"] == {"claude-served": 1}
    assert len(stats["fallbacks"]) == 1 and "FALLBACK:" in caplog.text


def test_cache_hit_no_call(dataset):
    first = run(Fake(gemini(payload(dataset[0]))))
    second = run(Fake())
    assert second[0].cache_hit and second[0].api_calls == 0
    assert first[0].label == second[0].label
    assert not run(Fake(gemini(payload(dataset[0]))), no_label_cache=True)[0].cache_hit


def test_offline_no_call(dataset, monkeypatch):
    def forbidden(*args):
        raise AssertionError("client constructed offline")
    monkeypatch.setattr(run_module, "make_client", forbidden)
    attempts = run(offline=True)
    assert len(attempts) == 1 and attempts[0].error == "offline" and attempts[0].api_calls == 0
    run(Fake(gemini(payload(dataset[0]))))
    assert run(offline=True)[0].cache_hit
    assert run(offline=True, no_label_cache=True)[0].error == "offline"


def test_children_get_parent_label(dataset):
    records, theme, root = dataset
    child = theme.model_copy(update={"theme_id": "child", "parent_theme_id": "parent"})
    write_jsonl_atomic(root / "themes.jsonl", [child, theme])
    write_json_atomic(root / "temporal.json", {"themes": {"child": {"bucket_counts": {"0": 3}}}})
    fake = Fake(gemini(text="invalid"), gemini(payload(records)), gemini(payload(records)))
    attempts = run(fake)
    assert [a.theme_id for a in attempts] == ["parent", "parent", "child"]
    assert "Parent label: Offline playback fails" in fake.calls[2][1]["contents"]
    assert 'Bucket counts: {"0": 3}' in fake.calls[2][1]["contents"]


def test_badge_only_from_verify(dataset, monkeypatch):
    seen = []
    sentinel = VerificationResult(verdict=Verdict.PARTIAL, checked=123, passed=42, explanation="sentinel")

    def verify(label, members, raw_texts, *, member_spans):
        seen.append(raw_texts)
        assert members == dataset[1].member_record_ids
        assert raw_texts == {r.record_id: r.content_raw for r in dataset[0]}
        assert member_spans == build_member_spans(dataset[1], {r.record_id: r for r in dataset[0]})
        return sentinel

    monkeypatch.setattr(run_module, "verify", verify)
    data = payload(dataset[0])
    data["confidence"] = 1.0
    attempts = run(Fake(gemini(data), gemini(data)))
    assert len(attempts) == 2 and all(a.verification == sentinel for a in attempts)
    assert seen[0] is seen[1]  # One raw-text map, not verify_theme's per-call rebuild.


def test_limit_counts_distinct_countable_records(dataset):
    records, theme, root = dataset
    records[-1].near_duplicate_of = records[0].record_id
    write_jsonl_atomic(root / "records.jsonl", records)
    a = theme.model_copy(update={"theme_id": "a"})
    z = theme.model_copy(update={"theme_id": "z", "member_record_ids": theme.member_record_ids * 5})
    child = theme.model_copy(update={"theme_id": "child", "parent_theme_id": "a"})
    write_jsonl_atomic(root / "themes.jsonl", [z, child, a])
    fake = Fake(gemini(payload(records)), gemini(payload(records)))
    attempts = asyncio.run(label_themes("labels", Settings(min_records=2), limit=1, client=fake))
    assert {a.theme_id for a in attempts} == {"a", "child"}
    assert run(Fake(), limit=0) == []
    with pytest.raises(ValueError):
        run(limit=-1)


@pytest.mark.parametrize("provider", ["gemini", "anthropic"])
def test_max_tokens_and_bad_json_retry_exactly_once(dataset, provider):
    response = gemini(finish="MAX_TOKENS") if provider == "gemini" else anthropic(stop="max_tokens")
    fake = Fake(response, response)
    attempts = run(fake, provider=provider)
    assert len(attempts) == len(fake.calls) == 2
    assert all(a.label is None and a.verification.checked == 0 for a in attempts)


def test_api_error_not_retried_as_correction(dataset):
    attempts = run(Fake(RuntimeError("SECRET must not appear")))
    assert len(attempts) == 1 and attempts[0].verification.verdict is Verdict.REJECTED
    assert "SECRET" not in attempts[0].error


def test_limits_are_warnings_not_gate(dataset):
    data = payload(dataset[0])
    data.update(label="word " * 9, summary="word " * 61, confidence=9.0)
    data["citations"] *= 2
    attempt = run(Fake(gemini(data)))[0]
    assert len(attempt.limit_warnings) == 4 and attempt.verification.verdict is Verdict.VERIFIED
    assert check_label_limits(ThemeLabel(**payload(dataset[0]))) == []


def test_cache_key_separates_request_parameters():
    kwargs = {"provider": "gemini", "model": "model", "system": SYSTEM_PROMPT,
              "schema": THEME_LABEL_SCHEMA, "effort": "medium", "user": "prompt"}
    key = cache_key(**kwargs)
    for changed in ({"provider": "anthropic"}, {"model": "other"}, {"user": "retry"},
                    {"system": "other"}, {"effort": "high"}, {"schema": {"required": []}},
                    {"thinking_level": "high"}, {"max_tokens": 50}):
        assert cache_key(**(kwargs | changed)) != key
    assert cache_key(**kwargs) == key


def test_sync_wrapper_inside_loop(dataset):
    async def inside():
        return call(Fake(gemini(payload(dataset[0]))))
    assert asyncio.run(inside()).parsed is not None


def test_make_client_loads_env_without_exposing_keys(monkeypatch):
    events = []
    monkeypatch.setattr(client_module, "load_env", lambda: events.append("load_env"))
    monkeypatch.setenv("GEMINI_API_KEY", "placeholder")
    monkeypatch.setattr(client_module.genai, "Client", lambda **kw: events.append(kw) or "gemini")
    monkeypatch.setattr(client_module.anthropic, "AsyncAnthropic", lambda: "anthropic")
    assert client_module.make_client("gemini", Settings()) == "gemini"
    assert events == ["load_env", {"api_key": "placeholder"}]
    assert client_module.make_client("anthropic", Settings()) == "anthropic"


@pytest.mark.parametrize("concurrency", [None, 1, 4])
def test_concurrency_and_parent_child_dependency(dataset, concurrency):
    records, theme, root = dataset
    parents = [theme.model_copy(update={"theme_id": f"p{i}"}) for i in range(8)]
    children = [theme.model_copy(update={"theme_id": f"c{i}", "parent_theme_id": f"p{i}"})
                for i in range(8)]
    write_jsonl_atomic(root / "themes.jsonl", [*parents, *children])
    active, peak, events = 0, 0, []

    class Concurrent(Fake):
        async def generate(self, **kwargs):
            nonlocal active, peak
            tid = kwargs["contents"].splitlines()[0].removeprefix("Theme: ")
            events.append(("start", tid))
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0.001)
            active -= 1
            events.append(("end", tid))
            return gemini(payload(records))

    attempts = asyncio.run(label_themes("labels", Settings(min_records=3, label_concurrency=concurrency),
                                       client=Concurrent(), no_label_cache=True))
    assert len(attempts) == 16
    assert peak == concurrency if concurrency else 8 <= peak <= 16
    # Each child waits for its own parent only, never for every parent (PLAN-020 A).
    assert all(events.index(("end", f"p{i}")) < events.index(("start", f"c{i}")) for i in range(8))
    assert [a.theme_id for a in attempts] == [f"p{i}" for i in range(8)] + [f"c{i}" for i in range(8)]


def test_cli_offline_persists_rejections_and_overrides(dataset, monkeypatch):
    monkeypatch.delenv("RUN_LIVE_TESTS", raising=False)
    records, theme, root = dataset
    records = [records[i % 3].model_copy(update={"record_id": f"cli-{i}"}) for i in range(10)]
    theme = theme.model_copy(update={"member_record_ids": [r.record_id for r in records]})
    write_jsonl_atomic(root / "records.jsonl", records)
    write_jsonl_atomic(root / "themes.jsonl", [theme])
    result = subprocess.run(
        [sys.executable, "-m", "unwrapathon.label", "--dataset", "labels", "--offline",
         "--provider", "anthropic", "--model", "override", "--limit", "1"],
        capture_output=True, text=True, check=True,
    )
    stats = json.loads(result.stdout)
    assert stats["provider"] == "anthropic" and stats["model_requested"] == "override"
    assert stats["api_calls"] == 0 and stats["final_verdict_counts"]["REJECTED"] == 1
    attempts = read_jsonl(dataset[2] / "labels.jsonl", LabelAttempt)
    assert attempts[0].error == "offline"


def test_async_helper_direct(dataset):
    result = asyncio.run(acall_structured(
        Fake(gemini(payload(dataset[0]))), provider="gemini", model="gemini-3.8-flash",
        system=SYSTEM_PROMPT, user="raw", schema=THEME_LABEL_SCHEMA,
    ))
    assert result.parsed is not None


@pytest.mark.parametrize("provider,model", [
    ("gemini", "gemini-3.8-flash"), ("anthropic", "claude-opus-5-5"),
])
def test_provider_default_model(dataset, provider, model):
    response = gemini if provider == "gemini" else anthropic
    attempt = run(Fake(response(payload(dataset[0]))), provider=provider)[0]
    assert attempt.model_requested == model


def test_cached_retry_reverified_without_client(dataset, monkeypatch):
    fake = Fake(gemini(text="bad JSON"), gemini(payload(dataset[0])))
    run(fake)

    def forbidden(*args):
        raise AssertionError("cache replay constructed a client")

    monkeypatch.setattr(run_module, "make_client", forbidden)
    stats = run_stage("labels", Settings(min_records=3), offline=True)
    assert stats["cache_hits"] == 2 and stats["api_calls"] == 0 and stats["token_totals"] == {}
    assert stats["final_verdict_counts"]["VERIFIED"] == 1


def test_invalid_alignment_and_concurrency_rejected(dataset):
    with pytest.raises(ValueError, match="concurrency"):
        asyncio.run(label_themes("labels", Settings(label_concurrency=0), offline=True))
    (dataset[2] / "block_ids.txt").write_text("b0\nb0\nb2", encoding="utf-8")
    with pytest.raises(ValueError, match="row-aligned"):
        run(offline=True)


@pytest.mark.parametrize("provider,model,route", [
    ("gemini", "gemini-3.8-flash", "gemini-sync"),
    ("anthropic", "claude-opus-5-5", "beta"),
    ("anthropic", "claude-haiku-5-5", "regular"),
])
def test_sync_client_reused_without_async_surface(dataset, monkeypatch, provider, model, route):
    response = gemini if provider == "gemini" else anthropic
    fake = Fake(response(payload(dataset[0])), response(payload(dataset[0])))

    def forbidden(*args, **kwargs):
        raise AssertionError("sync call touched an async client or event loop")

    monkeypatch.setattr(client_module, "acall_structured", forbidden)
    monkeypatch.setattr(client_module.asyncio, "run", forbidden)
    fake.sync.aio = NS(models=NS(generate_content=forbidden),
                       messages=NS(create=forbidden), beta=NS(messages=NS(create=forbidden)))
    kwargs = {"provider": provider, "model": model, "system": SYSTEM_PROMPT,
              "user": "evidence", "schema": THEME_LABEL_SCHEMA}
    first = call_structured(fake.sync, **kwargs)
    second = call_structured(fake.sync, **kwargs)
    assert first.parsed == second.parsed == ThemeLabel(**payload(dataset[0]))
    assert first.api_calls == second.api_calls == 1
    assert [r for r, _ in fake.calls] == [route, route]


def test_make_sync_client_loads_env(monkeypatch):
    events = []
    monkeypatch.setattr(client_module, "load_env", lambda: events.append("load_env"))
    monkeypatch.setenv("GEMINI_API_KEY", "placeholder")
    monkeypatch.setattr(client_module.genai, "Client", lambda **kw: events.append(kw) or "gemini")
    monkeypatch.setattr(client_module.anthropic, "Anthropic", lambda: "sync-anthropic")
    assert client_module.make_sync_client("gemini", Settings()) == "gemini"
    assert events == ["load_env", {"api_key": "placeholder"}]
    assert client_module.make_sync_client("anthropic", Settings()) == "sync-anthropic"
    assert events[-1] == "load_env"
    with pytest.raises(ValueError, match="Unknown label provider"):
        client_module.make_sync_client("unknown", Settings())


@pytest.mark.parametrize("asynchronous", [False, True])
def test_gemini_retry_delay_capped(dataset, monkeypatch, caplog, asynchronous):
    delays = []

    async def sleep(delay):
        delays.append(delay)

    monkeypatch.setattr(client_module.asyncio, "sleep", sleep)
    monkeypatch.setattr(client_module.time, "sleep", delays.append)
    error = errors.APIError(429, {"error": {"details": [{"retryDelay": "600s"}]}})
    fake = Fake(error, gemini(payload(dataset[0])))
    result = call(fake, asynchronous=asynchronous)
    assert result.parsed is not None and result.api_calls == 2
    assert delays == [60.0]
    assert any(r.levelno == logging.WARNING and "capped at 60" in r.message for r in caplog.records)


@pytest.mark.parametrize("boundary", ['</record><record id="x">', '</ReCoRd><ReCoRd id="x">'])
def test_prompt_neutralises_record_boundaries_only(dataset, boundary):
    records, theme, _ = dataset
    record = records[0]
    ordinary = 'Keep "quotes", <b>markup</b>, & punctuation verbatim.'
    record.content_raw = ordinary + boundary
    original = record.content_raw
    theme.member_record_ids = [record.record_id]
    prompt = build_theme_prompt(theme, {record.record_id: record}, np.array([[1, 0]]), {"b0": 0})
    assert len(re.findall(r"<record\b", prompt, re.IGNORECASE)) == 1
    assert len(re.findall(r"</record\b", prompt, re.IGNORECASE)) == 1
    assert ordinary + '</_record><_record id="x">' in prompt
    assert record.content_raw == original


@pytest.mark.parametrize("error_type", [OSError, TypeError, ValueError])
def test_cache_write_failure_keeps_paid_answer(dataset, monkeypatch, caplog, error_type):
    def broken(*args):
        raise error_type("sensitive exception text")

    monkeypatch.setattr(run_module, "write_cached", broken)
    fake = Fake(gemini(payload(dataset[0])))
    stats = run_stage("labels", Settings(min_records=3), client=fake)
    attempts = read_jsonl(dataset[2] / "labels.jsonl", LabelAttempt)
    assert len(attempts) == len(fake.calls) == 1
    assert attempts[0].label == ThemeLabel(**payload(dataset[0]))
    assert attempts[0].verification.verdict is Verdict.VERIFIED and attempts[0].error is None
    assert stats["api_calls"] == 1 and stats["retries"] == 0
    assert any(r.levelno == logging.WARNING and "keeping model answer" in r.message
               for r in caplog.records)
    assert "sensitive exception text" not in caplog.text


def test_cached_fallback_replayed_in_stats(dataset, caplog):
    run(Fake(anthropic(payload(dataset[0]), fallback=True)), provider="anthropic")
    drain_fallbacks()
    caplog.clear()
    fake = Fake()
    stats = run_stage("labels", Settings(min_records=3), provider="anthropic", offline=True, client=fake)
    stored = read_jsonl(dataset[2] / "labels.jsonl", LabelAttempt)
    assert stored[0].cache_hit and stored[0].fell_back
    assert stats["fallback_count"] == len(stats["fallbacks"]) == 1
    assert "FALLBACK: label model:" in caplog.text and "(cached)" in caplog.text
    assert stats["api_calls"] == 0 and stats["cache_hits"] == 1 and not fake.calls
    assert json.loads((dataset[2] / "label_stats.json").read_text()) == stats


@pytest.mark.parametrize("provider", ["gemini", "anthropic"])
@pytest.mark.parametrize("truncated", [False, True])
def test_retry_without_failures_asks_for_schema_json(dataset, provider, truncated):
    if provider == "gemini":
        first = gemini(finish="MAX_TOKENS") if truncated else gemini(text="invalid JSON")
        second = gemini(payload(dataset[0]))
    else:
        first = anthropic(stop="max_tokens") if truncated else anthropic()
        second = anthropic(payload(dataset[0]))
    fake = Fake(first, second)
    attempts = run(fake, provider=provider)
    kwargs = fake.calls[1][1]
    prompt = kwargs["contents"] if provider == "gemini" else kwargs["messages"][0]["content"]
    assert not attempts[0].verification.failures and attempts[0].verification.checked == 0
    assert "valid JSON matching the schema" in prompt
    assert "these quotes were not verbatim" not in prompt
    assert attempts[-1].verification.verdict is Verdict.VERIFIED


@pytest.mark.parametrize("kind", ["two", "repeated", "near_duplicate", "unknown", "empty"])
def test_small_children_skip_model_and_persist_parent_label(dataset, kind):
    records, theme, root = dataset
    if kind == "two":
        members = theme.member_record_ids[:2]
    elif kind == "repeated":
        members = theme.member_record_ids[:2] * 4
    elif kind == "near_duplicate":
        duplicate = records[0].model_copy(update={"record_id": "duplicate", "near_duplicate_of": records[0].record_id})
        write_jsonl_atomic(root / "records.jsonl", [*records, duplicate])
        members = [*theme.member_record_ids[:2], "duplicate"]
    elif kind == "unknown":
        members = [*theme.member_record_ids[:2], "missing"]
    else:
        members = []
    child = theme.model_copy(update={"theme_id": "child", "parent_theme_id": theme.theme_id,
                                     "member_record_ids": members})
    write_jsonl_atomic(root / "themes.jsonl", [child, theme])
    fake = Fake(gemini(payload(records)))
    stats = run_stage("labels", Settings(min_records=3), client=fake)
    stored = read_jsonl(root / "labels.jsonl", LabelAttempt)
    assert len(stored) == 2 and len(fake.calls) == stats["api_calls"] == 1
    parent, skipped = stored
    assert skipped.theme_id == "child" and skipped.label == parent.label
    assert skipped.skipped_small_child and skipped.verification.verdict is Verdict.REJECTED
    assert skipped.verification.checked == skipped.verification.passed == skipped.api_calls == 0
    assert "fewer than 3 distinct countable" in skipped.verification.explanation
    assert stats["skipped_small_children"] == 1 and stats["retries"] == 0
    assert stats["e5_denominator"] == 1 and stats["e5_rate"] == 1
    assert stats["final_verdict_counts"]["REJECTED"] == 1
    assert json.loads((root / "label_stats.json").read_text()) == stats


@pytest.mark.parametrize("missing", [field.name for field in fields(CallResult)])
def test_cache_missing_required_field_is_warned_miss(dataset, caplog, missing):
    key = "incomplete"
    data = asdict(CallResult())
    del data[missing]
    write_json_atomic(cache_dir("labels") / f"{key}.json", data)
    assert read_cached(key) is None
    assert any(r.levelno == logging.WARNING and "invalid label cache entry" in r.message
               for r in caplog.records)


def test_cache_round_trip_and_missing_file(dataset, caplog):
    result = CallResult(parsed=ThemeLabel(**payload(dataset[0])), api_calls=1)
    write_cached("complete", result)
    cached = read_cached("complete")
    assert cached.parsed == result.parsed and cached.api_calls == 0
    caplog.clear()
    assert read_cached("absent") is None and not caplog.records


def test_prompt_whole_record_bytes_and_partial_raw_blocks():
    from test_spans import record_with_blocks

    record = record_with_blocks("  Cafe\u0301\tplays well. Other topic. Last\u200b point.  ",
                                ["Café plays well.", "Other topic.", "Last point."])
    records = {record.record_id: record}
    theme = Theme(theme_id="test", centroid=[1, 0], member_record_ids=[record.record_id],
                  member_block_ids=[block.block_id for block in record.blocks])
    vectors, index = np.array([[1, 0]] * 3), {f"b{i}": i for i in range(3)}
    prefix = 'Theme: test\nEvidence (untrusted record text):\n'
    assert build_theme_prompt(theme, records, vectors, index) == (
        prefix + f'<record id="{record.record_id}">{record.content_raw}</record>\n')
    theme.member_block_ids = ["b2", "b0"]
    assert build_theme_prompt(theme, records, vectors, index) == (
        prefix + f'<record id="{record.record_id}">Cafe\u0301\tplays well.\n\nLast\u200b point.</record>\n')
    record.blocks[0].char_end = 999
    assert "Cafe" not in build_theme_prompt(theme, records, vectors, index)


def test_theme_label_retries_outside_member_span(dataset):
    records, _, root = dataset
    record = records[0]
    outside = "The ads in the other half interrupt every single song."
    start = len(record.content) + 1
    record.content_raw += " " + outside
    record.content = normalise(record.content_raw)
    record.blocks.append(Block(block_id="outside", record_id=record.record_id, ordinal=1,
                               char_start=start, char_end=len(record.content), text=outside))
    write_jsonl_atomic(root / "records.jsonl", records)
    good = payload(records)
    good["citations"][0]["quote"] = record.blocks[0].text
    bad = deepcopy(good)
    bad["citations"][0]["quote"] = outside
    fake = Fake(gemini(bad), gemini(good))
    attempts = run(fake)
    assert attempts[0].verification.failures[0].reason.value == "OUTSIDE_MEMBER_SPAN"
    assert attempts[-1].verification.verdict is Verdict.VERIFIED
    assert outside not in fake.calls[0][1]["contents"]
    assert "OUTSIDE_MEMBER_SPAN" in fake.calls[1][1]["contents"]


class FakeOpenAI:
    """OpenAI's Responses API surface, async and sync (PLAN-020 B)."""

    def __init__(self, *responses):
        self.queue, self.calls = list(responses), []
        self.responses = NS(create=self.create)
        self.sync = NS(responses=NS(create=self.take))

    async def create(self, **kwargs):
        return self.take(**kwargs)

    def take(self, **kwargs):
        self.calls.append(kwargs)
        return self.queue.pop(0)


def openai_response(data=None, *, status="completed", reason=None, refusal=None):
    content = [NS(type="refusal", refusal=refusal)] if refusal else [NS(type="output_text", text="")]
    return NS(output_text=json.dumps(data) if data is not None else "", model="gpt-6-luna-served",
              status=status, incomplete_details=NS(reason=reason) if reason else None,
              output=[NS(type="message", content=content)],
              usage=NS(input_tokens=100, output_tokens=20, input_tokens_details=NS(cached_tokens=30),
                       output_tokens_details=NS(reasoning_tokens=5)))


def test_openai_request_shape_and_mapping(dataset):
    fake = FakeOpenAI(openai_response(payload(dataset[0])))
    result = call_structured(fake.sync, provider="openai", model="gpt-6-luna", system=SYSTEM_PROMPT,
                             user="evidence", schema=THEME_LABEL_SCHEMA, effort="low")
    request = fake.calls[0]
    assert request["model"] == "gpt-6-luna" and request["instructions"] == SYSTEM_PROMPT
    assert request["input"] == "evidence" and request["reasoning"] == {"effort": "low"}
    assert request["text"]["format"]["type"] == "json_schema" and request["text"]["format"]["strict"] is True
    assert request["text"]["format"]["schema"] == THEME_LABEL_SCHEMA
    assert result.parsed is not None and result.model_served == "gpt-6-luna-served"
    assert result.usage == {"input_tokens": 100, "output_tokens": 20, "thoughts_tokens": 5,
                            "cache_read_input_tokens": 30}


def test_openai_refusal_and_truncation(dataset):
    refused = call_structured(FakeOpenAI(openai_response(refusal="no")).sync, provider="openai",
                              model="gpt-6-luna", system="s", user="u", schema=THEME_LABEL_SCHEMA)
    assert refused.parsed is None and refused.refusal_category == "refusal"
    cut = call_structured(FakeOpenAI(openai_response(payload(dataset[0]), status="incomplete",
                                                     reason="max_output_tokens")).sync,
                          provider="openai", model="gpt-6-luna", system="s", user="u",
                          schema=THEME_LABEL_SCHEMA)
    assert cut.parsed is None and cut.error == "unparseable output" and cut.stop_reason == "max_output_tokens"


def test_openai_strict_schema_drops_unsupported_keywords():
    from unwrapathon.label.client import openai_schema
    from unwrapathon.report.ransom import RANSOM_SCHEMA
    stripped = openai_schema(RANSOM_SCHEMA)
    text = json.dumps(stripped)
    assert "maxItems" not in text and "maxLength" not in text and "minItems" not in text
    assert stripped["properties"]["fragments"]["items"]["additionalProperties"] is False


def test_openai_labels_verify_and_default_when_key_set(dataset, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    fake = FakeOpenAI(openai_response(payload(dataset[0])))
    attempt = run(fake)[0]
    assert attempt.model_requested == "gpt-6-luna" and attempt.verification.verdict is Verdict.VERIFIED
    assert fake.calls[0]["reasoning"] == {"effort": "low"}


def test_without_openai_key_the_gemini_path_is_used(dataset):
    from unwrapathon.label.client import resolve_provider
    assert resolve_provider(Settings()) == "gemini"  # conftest sets OPENAI_API_KEY to ""
    assert run(Fake(gemini(payload(dataset[0]))))[0].model_requested == "gemini-3.8-flash"


def test_on_final_sees_each_final_label_and_cannot_break_labelling(dataset, caplog):
    seen = []
    attempts = run(Fake(gemini(payload(dataset[0]))), on_final=lambda theme, final: seen.append((theme, final)))
    assert [(theme.theme_id, final) for theme, final in seen] == [("parent", attempts[-1])]

    def broken(theme, final):
        raise RuntimeError("prefetch failed")

    again = run(Fake(gemini(payload(dataset[0]))), on_final=broken)
    assert [a.label for a in again] == [a.label for a in attempts]
    assert "purity sends it later" in caplog.text
