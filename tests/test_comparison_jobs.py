"""Confirmation, immutable inputs, offline replay and worker publication are new boundaries."""

import json
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from unwrapathon.comparison.contracts import (
    AUTOMATIC_SELECTION_POLICY,
    EXTRACTOR_VERSION,
    SCOPE_VERSION,
    ComparisonRequest,
    ComparisonResult,
    GameInspiredDraft,
    ProblemProfile,
)
from unwrapathon.comparison.jobs import ComparisonJobs
from unwrapathon.comparison.pipeline import (
    ComparisonFailure,
    bind_proposal,
    snapshot_input,
)
from unwrapathon.comparison.search import search_identity
from unwrapathon.comparison.store import digest
from unwrapathon.config import Settings
from unwrapathon.hub.app import create_hub


def mock_openai(monkeypatch, output, *, search_response=None):
    """Exercise the ordinary adapter/recorder without a provider connection."""
    calls = []

    def create(**kwargs):
        payload = json.loads(kwargs["input"])
        text = output(payload, len(calls))
        calls.append(payload)
        return SimpleNamespace(status="completed", model="served-mock", output_text=text,
                               usage=SimpleNamespace(input_tokens=7, output_tokens=3))

    def search(**kwargs):
        assert search_response is not None, "Unexpected web search in this offline scenario"
        payload = json.loads(kwargs["input"])
        value = search_response(payload, len(calls))
        calls.append(payload)
        return SimpleNamespace(content=json.dumps(value).encode(), status_code=200)

    class Client:
        def __init__(self, **kwargs):
            assert kwargs["max_retries"] == 0
            self.responses = SimpleNamespace(create=create, with_raw_response=SimpleNamespace(create=search))
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-credential-never-recorded")
    monkeypatch.setattr("openai.OpenAI", Client)
    return calls


def dataset(root, slug="steam_10"):
    directory = root / slug
    directory.mkdir(parents=True)
    run = json.loads((Path(__file__).parent / "fixtures/run_fixture.json").read_text("utf-8"))
    run.update(dataset=slug, source_type="steam")
    records = []
    for index, (rid, record) in enumerate(run["records"].items()):
        record.update(source_type="steam", source_uri="https://store.steampowered.com/app/10")
        text = f"Repeated dodges spend all my stamina before recovery finishes, so I cannot choose another action. Report {index}."
        record["content_raw"] = text
        records.append({**record, "record_id": rid, "content": text, "content_hash": digest(text.encode()),
            "timestamp_ingested": 1, "provenance": {"adapter": "fixture", "adapter_version": "1",
                "fetched_at": 1, "external_id": str(index)},
            "blocks": [{"block_id": "b" + str(index), "record_id": rid, "ordinal": 0,
                        "char_start": 0, "char_end": len(text), "text": text}],
            "near_duplicate_of": records[0]["record_id"] if index == 3 else None})
    (directory / "run.json").write_text(json.dumps(run), "utf-8")
    (directory / "records.jsonl").write_text("\n".join(json.dumps(r) for r in records), "utf-8")
    return directory, ComparisonRequest(dataset=slug, scope_kind="theme", scope_id="verified",
        expected_run_hash=digest((directory / "run.json").read_bytes()))


def proposal_fields():
    return {"game_name": "Dark Souls", "inspiration": "Tentative stamina-management design reference, not source-checked",
            "mechanic_relation": "direct", "proposed_change": "Test a lower dodge cost to leave stamina for one follow-up action",
            "rationale": "A small reserve may reduce reported action lockout", "tradeoffs": ["May make evasion too safe"],
            "experiment": "Compare two dodge-cost variants in the same encounter", "measurement": "Exhaustion and follow-up-action rates"}


class Pipeline:
    model = SimpleNamespace(model="mock")
    def __init__(self):
        self.calls, self.started, self.release, self.wait = 0, threading.Event(), threading.Event(), False
    def identity(self):
        return {"scope": SCOPE_VERSION, "extractor": EXTRACTOR_VERSION, "model": "mock",
                **search_identity(Settings())}
    def extract(self, snapshot, budget, *, proposals=None, current_game_name=""):
        self.calls += 1
        budget.consume("model_requests")
        self.started.set()
        if self.wait:
            self.release.wait(timeout=3)
        rid, spans = next(iter(snapshot["member_spans"].items()))
        profiles = [ProblemProfile(profile_id="problem", **{k: snapshot[k] for k in (
            "dataset", "scope_kind", "scope_id", "run_hash", "input_fingerprint")}, symptom="Resource cost restricts combat choices",
            mechanic="dodge stamina", observed_behavior="Repeated dodges consume stamina before recovery", eligibility="mechanics_balance",
            eligibility_reason="Reported combat resource interaction", detail_basis="review",
            context="", unknowns=[], citations=[{"record_id": rid, "quote": spans[0]}],
            specificity="specific", support_count=1, single_report=True, sample_coverage=snapshot["coverage"])]
        if proposals is not None:
            proposals.update({p.profile_id: bind_proposal(GameInspiredDraft(**proposal_fields()), p) for p in profiles})
        return profiles
    def discover(self, snapshot, profile, refinement, budget, progress):
        self.calls += 1
        return ComparisonResult(problem=profile, refinement=refinement, cases=[], documents=[], diagnostics=[],
            limitations=["No eligible comparison"], coverage={}, budgets=budget.report(), model="mock",
            status="no_match", input_fingerprint=snapshot["input_fingerprint"], source_manifest={})


def finish(jobs, job):
    jobs.worker.join(timeout=4)
    assert not jobs.worker.is_alive()
    return jobs.get(job["id"])


def test_confirmation_cache_offline_and_run_member_snapshot_boundary(tmp_path, monkeypatch):
    root = tmp_path / "processed"
    directory, request = dataset(root)
    pipeline = Pipeline()
    jobs = ComparisonJobs(root, Settings(), pipeline=pipeline)
    snapshot = snapshot_input(directory, request)
    assert snapshot["coverage"]["sampled_records"] == 3  # fourth member is a near duplicate
    extracted = finish(jobs, jobs.submit(request))
    assert extracted["state"] == "needs_selection" and extracted["profiles"][0]["single_report"]
    assert jobs.submit(request)["id"] == extracted["id"] and pipeline.calls == 1
    selected = request.model_copy(update={"profile_job_id": extracted["id"], "profile_id": "problem"})
    with pytest.raises(HTTPException, match="saved profile"):
        jobs.submit(selected)
    selected.confirmed = True
    completed = finish(jobs, jobs.submit(selected))
    assert completed["state"] == "completed" and completed["reason"] == "no_match"
    assert completed["historical"] is False
    # Search-provider migration does not rewrite an unchanged public extraction.
    old_extraction = jobs.jobs[extracted["id"]]
    old_extraction["settings"]["search_provider"] = "historical_searxng"
    assert jobs.get(extracted["id"])["historical"] is False
    old_result = jobs.jobs[completed["id"]]
    old_result["settings"]["search_provider"] = "historical_searxng"
    assert jobs.get(completed["id"])["historical"] is True
    old_extraction["settings"]["search_provider"] = old_result["settings"]["search_provider"] = "openai_web_search"
    jobs.close()
    monkeypatch.delenv("SEARXNG_BASE_URL", raising=False)
    monkeypatch.delenv("SEARXNG_ENGINES", raising=False)
    monkeypatch.setattr("unwrapathon.comparison.jobs.load_env", lambda: pytest.fail("Offline reads no credentials"))
    offline = ComparisonJobs(root, Settings(), offline=True, pipeline=pipeline)
    assert offline.submit(selected)["id"] == completed["id"] and pipeline.calls == 2
    with pytest.raises(HTTPException) as missing:
        offline.submit(selected.model_copy(update={"refinement": "Different explicit context"}))
    assert missing.value.detail["reason"] == "offline_cache_miss"
    (directory / "records.jsonl").write_text((directory / "records.jsonl").read_text("utf-8") + "\n", "utf-8")
    assert offline.get(completed["id"])["stale"]


@pytest.mark.parametrize("automatic", [False, True])
def test_one_worker_cancellation_rebuild_restart_and_deadline_never_publish_late(tmp_path, automatic):
    root = tmp_path / "processed"
    directory, request = dataset(root)
    request = request.model_copy(update={"auto_compare": automatic})
    _, second = dataset(root, "steam_11")
    pipeline = Pipeline()
    pipeline.wait = True
    jobs = ComparisonJobs(root, Settings(), pipeline=pipeline)
    running = jobs.submit(request)
    assert pipeline.started.wait(timeout=2)
    assert jobs.submit(request)["id"] == running["id"]
    with pytest.raises(HTTPException) as busy:
        jobs.submit(second)
    assert busy.value.detail["reason"] == "busy"
    assert jobs.cancel(running["id"])["state"] == "cancelled"
    pipeline.release.set()
    assert finish(jobs, running)["state"] == "cancelled"
    if automatic:
        assert jobs.submit(request)["id"] == running["id"]  # No paid retry on remount.
        assert pipeline.calls == 1
    pipeline.wait = False
    # A concurrent rebuild mutates the snapshot while extraction is in progress.
    original_records = (directory / "records.jsonl").read_bytes()
    original = pipeline.extract
    def changed(snapshot, budget, **kwargs):
        result = original(snapshot, budget, **kwargs)
        with (directory / "records.jsonl").open("a", encoding="utf-8") as stream:
            stream.write("\n")
        return result
    pipeline.extract = changed
    rebuilt = finish(jobs, jobs.submit(request.model_copy(update={"refresh": True})))
    assert rebuilt["state"] == "failed" and rebuilt["reason"] == "dataset_changed"
    if automatic:
        assert pipeline.calls == 2  # Stale extraction never enters discovery.
        (directory / "records.jsonl").write_bytes(original_records)
        assert jobs.submit(request)["id"] == rebuilt["id"]
    # Persisted unfinished jobs are interrupted, never resumed on restart.
    persisted = jobs.jobs[rebuilt["id"]]
    persisted["state"] = "running"
    jobs.store.save(persisted)
    restarted = ComparisonJobs(root, Settings(), offline=True, pipeline=pipeline)
    assert restarted.get(rebuilt["id"])["state"] == "interrupted"
    from unwrapathon.comparison.pipeline import Budget
    expired = Budget(threading.Event(), seconds=-1)
    with pytest.raises(ComparisonFailure, match="deadline"):
        expired.check()
    jobs.close()


def test_hub_comparison_routes_remain_guarded_and_get_is_passive(tmp_path):
    root = tmp_path / "processed"
    _, request = dataset(root)
    hub = create_hub(root, offline=True, builds_root=tmp_path / "builds")
    with TestClient(hub, base_url="http://127.0.0.1:8000") as client:
        context = client.get("/comparisons/context", params={"dataset": request.dataset,
            "scope_kind": "theme", "scope_id": "verified"})
        assert context.status_code == 200 and context.json()["run_hash"] == request.expected_run_hash
        assert client.post("/comparisons", json=request.model_dump()).json()["detail"]["reason"] == "offline_cache_miss"
        assert client.get("/comparisons/missing").status_code == 404
        assert client.post("/comparisons", json=request.model_dump(), headers={"Origin": "https://evil.example"}).status_code == 403


def test_scope_eligibility_and_explicit_context_recheck_require_new_confirmation(tmp_path):
    """New scope/refinement boundary; length alone must never enable source collection."""
    from unwrapathon.comparison.contracts import EXTRACTOR_VERSION
    from unwrapathon.comparison.pipeline import ComparisonPipeline
    from unwrapathon.comparison.store import ComparisonStore

    root = tmp_path / "processed"
    _, request = dataset(root)
    context = "  The dodge stamina cost prevents a follow-up attack; evaluate the resource tradeoff rather than a technical error.\n"
    payloads, collections = [], []

    class Model:
        model = "mock"
        def call(self, schema, system, payload, budget):
            budget.consume("model_requests")
            payloads.append(payload)
            span = payload["supplied_spans"][0]
            clarified = bool(payload.get("developer_context"))
            return schema(profiles=[{
                "symptom": "Combat choices feel restricted", "mechanic": "dodge stamina" if clarified else "",
                "observed_behavior": "Dodge cost prevents a follow-up attack" if clarified else "",
                "context": "", "unknowns": [], "span_ids": [span["span_id"]],
                "eligibility": "mechanics_balance" if clarified else "unclear", "eligibility_reason": "Design detail requires clarification",
                "detail_basis": "developer_context" if clarified else "review",
                "specificity": "specific" if clarified else "insufficient_detail",
            }])

    class EmptySources:
        def __init__(self, *args):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def collect(self, profile, *args):
            collections.append(profile)
            return [], {}, []

    pipeline = ComparisonPipeline(Settings(), ComparisonStore(root), model=Model(), sources_factory=EmptySources)
    jobs = ComparisonJobs(root, Settings(), pipeline=pipeline)
    initial = finish(jobs, jobs.submit(request))
    profile = initial["profiles"][0]
    selected = request.model_copy(update={"profile_job_id": initial["id"], "profile_id": profile["profile_id"],
                                          "confirmed": True, "refinement": context})
    with pytest.raises(HTTPException) as blocked:
        jobs.submit(selected)
    assert blocked.value.detail["reason"] == "eligibility_unclear" and not collections
    recheck = selected.model_copy(update={"refine_profile": True})
    refined = finish(jobs, jobs.submit(recheck))
    assert refined["kind"] == "refinement" and refined["profile_job_id"] == initial["id"]
    assert refined["state"] == "needs_selection" and refined["result"] is None and not collections
    assert refined["profiles"][0]["detail_basis"] == "developer_context"
    assert refined["profiles"][0]["developer_context"] == context
    assert payloads[-1]["original_profile"]["profile_id"] == profile["profile_id"]
    assert payloads[-1]["developer_context"] == context
    assert jobs.submit(recheck)["id"] == refined["id"] and len(payloads) == 2
    next_request = request.model_copy(update={"profile_job_id": refined["id"], "profile_id": refined["profiles"][0]["profile_id"]})
    with pytest.raises(HTTPException):
        jobs.submit(next_request)
    with pytest.raises(HTTPException) as unnecessary:
        jobs.submit(next_request.model_copy(update={"confirmed": True, "refine_profile": True, "refinement": context}))
    assert unnecessary.value.detail["reason"] == "refinement_not_needed"
    result = finish(jobs, jobs.submit(next_request.model_copy(update={"confirmed": True})))
    assert result["state"] == "completed" and len(collections) == 1
    assert refined["profiles"][0]["extractor_version"] == EXTRACTOR_VERSION
    saved = jobs.jobs[refined["id"]]
    assert jobs.get(refined["id"])["historical"] is False
    for location in (saved["settings"], saved["profiles"][0]):
        key = "extractor" if location is saved["settings"] else "extractor_version"
        location[key] = "member-spans-direct-mechanics-v3"
        # A real old snapshot has a different fingerprint even with identical text.
        saved["input_fingerprint"] = "old-snapshot-fingerprint"
        original = json.dumps(saved, sort_keys=True)
        assert jobs.get(refined["id"])["historical"] is True
        assert json.dumps(saved, sort_keys=True) == original  # Reading never upgrades old output.
        for refine in (False, True):
            with pytest.raises(HTTPException) as old_extractor:
                jobs.submit(next_request.model_copy(update={"confirmed": True, "refine_profile": refine,
                                                           "refinement": context}))
            assert old_extractor.value.status_code == 409
            assert old_extractor.value.detail["reason"] == "historical_scope"
            assert "earlier comparison version" in old_extractor.value.detail["message"]
        location[key] = EXTRACTOR_VERSION
    saved["input_fingerprint"] = refined["input_fingerprint"]
    jobs.jobs[initial["id"]]["profiles"][0].update(eligibility="technical_defect", specificity="specific")
    for candidate in (selected, recheck):
        with pytest.raises(HTTPException) as rejected:
            jobs.submit(candidate)
        assert rejected.value.detail["reason"] == "technical_defect"
    assert SCOPE_VERSION != "mechanics-balance-v1"
    jobs.jobs[initial["id"]]["settings"]["scope"] = "mechanics-design-examples-v2"
    assert jobs.get(initial["id"])["historical"] is True
    with pytest.raises(HTTPException) as historical:
        jobs.submit(recheck)
    assert historical.value.detail["reason"] == "historical_scope"
    jobs.jobs[initial["id"]]["settings"].pop("scope")
    assert jobs.get(initial["id"])["historical"] is True
    assert len(payloads) == 2 and len(collections) == 1
    jobs.close()

    # Automatic screening never searches empty praise-only output, vague design
    # evidence or technical defects. These are adapter fixtures, not semantic scores.
    auto_pipeline = Pipeline()
    original_extract = auto_pipeline.extract
    fixture_profiles = []
    def screened(snapshot, budget, *, proposals=None, current_game_name=""):
        base = original_extract(snapshot, budget)[0]
        profiles = [base.model_copy(update=updates) for updates in fixture_profiles]
        if proposals is not None:
            proposals.update({p.profile_id: bind_proposal(GameInspiredDraft(**proposal_fields()), p) for p in profiles})
        return profiles
    auto_pipeline.extract = screened
    auto_jobs = ComparisonJobs(root, Settings(), pipeline=auto_pipeline)
    automatic_request = request.model_copy(update={"auto_compare": True})
    for updates, expected in (
        ([], "no_supported_problem"),
        ([{"eligibility": "unclear", "specificity": "insufficient_detail"}], "eligibility_unclear"),
        ([{"specificity": "insufficient_detail"}], "insufficient_detail"),
        ([{"eligibility": "technical_defect"}], "technical_defect"),
    ):
        fixture_profiles[:] = updates
        before = auto_pipeline.calls
        skipped = finish(auto_jobs, auto_jobs.submit(automatic_request.model_copy(update={"refresh": True})))
        assert skipped["state"] == "completed" and skipped["reason"] == expected
        assert skipped["selection"] is None and skipped["result"] is None and skipped["profile_stage_completed"]
        assert auto_pipeline.calls == before + 1 and skipped["budgets"]["search_requests"] == 0
        assert auto_jobs.submit(automatic_request)["id"] == skipped["id"]
    fixture_profiles[:] = [{"profile_id": "z", "support_count": 2},
                           {"profile_id": "a", "support_count": 2},
                           {"profile_id": "b", "support_count": 1}]
    chosen = finish(auto_jobs, auto_jobs.submit(automatic_request.model_copy(update={"refresh": True})))
    assert chosen["selection"]["profile_id"] == "a" and chosen["selection"]["human_confirmed"] is False
    assert chosen["result"]["problem"]["profile_id"] == "a"
    assert len(chosen["profiles"]) == 3
    auto_jobs.close()


def test_default_job_retains_two_rejected_outputs_and_first_repair_feedback(tmp_path, monkeypatch):
    root = tmp_path / "processed"
    _, request = dataset(root)
    outputs = []

    def response(payload, index):
        text = json.dumps({"profiles": [{"symptom": "Restricted combat choices", "mechanic": "dodge stamina",
            "observed_behavior": "Dodges spend stamina", "context": "", "unknowns": [],
            "eligibility": "mechanics_balance", "eligibility_reason": "Reported resource tradeoff",
            "detail_basis": "review", "specificity": "specific", "span_ids": [] if index == 0 else ["unknown-span-id"]}]})
        outputs.append(text)
        return text

    calls = mock_openai(monkeypatch, response)
    jobs = ComparisonJobs(root, Settings())
    job = finish(jobs, jobs.submit(request))
    assert job["state"] == "failed" and job["reason"] == "invalid_evidence" and not job["profiles"]
    assert "profiles.0.span_ids.0: unknown ID" in job["error"]
    assert len(calls) == job["budgets"]["model_requests"] == len(job["diagnostic_attempts"]) == 2
    directory = jobs.store.directory(request.dataset, job["id"])
    attempts = [json.loads((directory / "diagnostics/model-attempts" / (sha + ".json")).read_text("utf-8"))
                for sha in job["diagnostic_attempts"]]
    for index, attempt in enumerate(attempts):
        assert digest(attempt) == job["diagnostic_attempts"][index]
        assert attempt["job_id"] == job["id"] and attempt["attempt_number"] == index + 1
        assert attempt["input_fingerprint"] == job["input_fingerprint"]
        assert attempt["input_snapshot_sha256"] == digest((directory / "input.json").read_bytes())
        assert attempt["settings_sha256"] == digest(job["settings"])
        assert attempt["output_text"] == outputs[index] and not attempt["output_text_truncated"]
        assert attempt["output_text_sha256"] == digest(outputs[index].encode())
        assert attempt["model"] == "served-mock" and attempt["usage_available"]
        assert "sk-test-credential-never-recorded" not in json.dumps(attempt)
    assert attempts[0]["repair_context"] is None
    # The original malformed selection is retained even when schema validation rejects it first.
    assert "span_ids" in attempts[1]["repair_context"][0] and "at least 1" in attempts[1]["repair_context"][0]
    assert attempts[1]["repair_context"] == calls[1]["repair"]
    assert calls[0]["supplied_spans"] == calls[1]["supplied_spans"]
    assert jobs.pipeline.model.recorder is None
    assert "output_text" not in job  # The public job exposes references, not raw responses.
    jobs.close()


def test_diagnostic_output_is_bounded_utf8_and_metadata_is_allowlisted(tmp_path):
    from unwrapathon.comparison.store import (
        MODEL_DIAGNOSTIC_OUTPUT_BYTES,
        ComparisonStore,
    )

    store = ComparisonStore(tmp_path)
    job = {"id": "a" * 32, "dataset": "steam_10", "kind": "extraction",
           "input_fingerprint": "b" * 64, "settings": {"model": "mock"}}
    store.save_input(job, {"member_spans": {"r": ["Original supplied member evidence"]}})
    output = "a" + "é" * (MODEL_DIAGNOSTIC_OUTPUT_BYTES // 2 + 1)
    value = {"output_text": output, "model": "mock", "status": "completed", "error_class": "RuntimeError",
             "headers": {"Authorization": "Bearer private-token"}, "api_key": "private-token",
             "exception_message": "private-token", "repair_context": ["first validation failure"]}
    sha = store.model_attempt(job, value, 1)
    path = store.directory(job["dataset"], job["id"]) / "diagnostics/model-attempts" / (sha + ".json")
    raw = path.read_bytes()
    saved = json.loads(raw)
    assert len(saved["output_text"].encode()) <= MODEL_DIAGNOSTIC_OUTPUT_BYTES
    assert saved["output_text"] == output[:len(saved["output_text"])] and "\ufffd" not in saved["output_text"]
    assert saved["output_text_truncated"] and saved["output_text_bytes"] == len(output.encode())
    assert saved["output_text_sha256"] == digest(output.encode())
    assert "private-token" not in raw.decode() and "headers" not in saved and "api_key" not in saved
    assert store.model_attempt(job, value, 1) == sha and path.read_bytes() == raw


def test_injected_recorder_is_preserved_and_diagnostic_write_failure_stops_default_job(tmp_path, monkeypatch):
    from unwrapathon.comparison.pipeline import (
        ComparisonPipeline,
        OpenAIComparisonModel,
    )
    from unwrapathon.comparison.store import ComparisonStore

    calls = mock_openai(monkeypatch, lambda *_: '{"profiles": []}')
    root = tmp_path / "processed"
    _, request = dataset(root)
    recorded = []
    recorder = recorded.append
    settings = Settings()
    pipeline = ComparisonPipeline(settings, ComparisonStore(root), model=OpenAIComparisonModel(settings, recorder=recorder))
    jobs = ComparisonJobs(root, settings, pipeline=pipeline)
    job = finish(jobs, jobs.submit(request))
    assert job["state"] == "needs_selection" and len(recorded) == len(calls) == 1
    assert pipeline.model.recorder is recorder and "diagnostic_attempts" not in job
    jobs.close()
    # Default hub jobs cannot silently lose the only original evidence of a paid response.
    jobs = ComparisonJobs(root, settings)
    def unavailable(*args):
        raise OSError("private-token must not appear in the public error")
    monkeypatch.setattr(jobs.store, "model_attempt", unavailable)
    failed = finish(jobs, jobs.submit(request.model_copy(update={"refresh": True})))
    assert failed["state"] == "failed" and failed["reason"] == "diagnostic_unavailable"
    assert failed["error"] == "Could not persist comparison model diagnostics"
    assert failed["budgets"]["model_requests"] == 1 and len(calls) == 2
    assert jobs.pipeline.model.recorder is None
    jobs.close()


def test_ordinary_discovery_records_one_search_and_assessment_repair_with_separate_limits(tmp_path, monkeypatch):
    """Offline adapter fixture: three model calls, real shared recorder, no network."""
    from unwrapathon.comparison.contracts import ExternalDocument
    from unwrapathon.comparison.sources import Sources

    malformed_proposal, missing_auto_proposal = [], []
    def output(payload, _index):
        if "supplied_spans" in payload:
            if _index == 4:  # Automatic stage uses its one permitted extraction repair.
                return '{"profiles": [{}]}'
            profile = {"symptom": "Dodges exhaust combat stamina", "mechanic": "dodge stamina",
                "observed_behavior": "Recovery prevents another action", "context": "", "unknowns": [],
                "eligibility": "mechanics_balance", "eligibility_reason": "Combat resource pressure",
                "detail_basis": "review", "specificity": "specific", "span_ids": [payload["supplied_spans"][0]["span_id"]]}
            if payload.get("proposal_request"):
                assert payload["current_game"]["display_title"] == "Current Fixture Game"
                assert payload["current_game"]["title_is_review_evidence"] is False
                profile["proposal"] = None if missing_auto_proposal else proposal_fields()
            return json.dumps({"profiles": [profile]})
        if "problem" in payload and "sources" not in payload:
            assert payload["current_game"]["app_ids"] == [10]
            assert payload["current_game"]["display_title"] == "Current Fixture Game"
            return json.dumps({**proposal_fields(), "mechanic_relation": "broader",
                               **({"attribution": "passed"} if malformed_proposal else {})})
        return json.dumps({"cases": [] if payload.get("repair") else [{}], "limitations": []})

    url = "https://store.steampowered.com/news/app/20/view/123"
    def search_response(_payload, _index):
        return {"status": "completed", "model": "served-search-mock", "usage": {"input_tokens": 11, "output_tokens": 4},
            "output": [{"id": "search-1", "type": "web_search_call", "status": "completed",
                "action": {"type": "search", "queries": ["dodge stamina developer rules"],
                           "sources": [{"type": "url", "url": url}]}},
                {"id": "open-1", "type": "web_search_call", "status": "completed",
                 "action": {"type": "open_page", "url": url}}]}

    calls = mock_openai(monkeypatch, output, search_response=search_response)
    collections = []
    def collect(self, profile, refinement, current_apps):
        batches = self.search_batch(profile, refinement, current_apps)
        assert self.budget.model_limit == 3
        if jobs.jobs[jobs.active].get("kind") == "automatic":
            active = jobs.get(jobs.active)
            assert active["profile_stage_completed"] and active["selection"]["human_confirmed"] is False
            saved = json.loads((jobs.store.directory(active["dataset"], active["id"]) / "selection.json").read_text("utf-8"))
            assert saved["selection"] == active["selection"]
            assert saved["profiles"] == active["profiles"]
            assert saved["selection"]["profile_sha256"] == digest(profile.model_dump())
            assert saved["proposal"] == active["proposal"]
            assert active["proposal"]["evidence_status"] == "unverified_game_inspiration"
        self.budget.consume("source_operations")  # Simulated independent document fetch, not a search operation.
        text = "Offline developer fixture: dodges consume stamina and recovery delays the next action."
        doc = ExternalDocument(source_id="d" * 64, app_id=20, url=url, publisher="developer",
            publisher_basis="Offline test fixture", title="Combat rules", fetched_at=1,
            raw_hash=digest(text.encode()), text_hash=digest(text.encode()), text=text, extractor_version="fixture")
        self.store.source(doc, text.encode())
        collections.append((self.search_records, self.budget))
        return [doc], {"queries": [{"call_id": batch["call_id"], "queries": batch["queries"],
                         "results": len(batch["retained_results"])} for batch in batches],
                      "candidate_games": 1, "document_targets": 1, "fetched_documents": 1, "omitted_sections": 0}, []

    monkeypatch.setattr(Sources, "collect", collect)
    root = tmp_path / "processed"
    dataset_dir, request = dataset(root)
    unchanged_snapshot = snapshot_input(dataset_dir, request)
    display_raw = b'{"title":"Current Fixture Game"}'
    (dataset_dir / "display.json").write_bytes(display_raw)
    assert snapshot_input(dataset_dir, request) == unchanged_snapshot  # Manual/evaluation fingerprint is unaffected.
    jobs = ComparisonJobs(root, Settings())
    extraction = finish(jobs, jobs.submit(request))
    assert extraction["budgets"]["model_requests"] == 1 and extraction["budgets"]["search_requests"] == 0
    selected = request.model_copy(update={"profile_job_id": extraction["id"],
        "profile_id": extraction["profiles"][0]["profile_id"], "confirmed": True})
    job = finish(jobs, jobs.submit(selected))
    assert job["state"] == "completed" and job["reason"] == "no_match"
    assert job["budgets"]["model_requests"] == 3 and len(calls) == 4  # Plus the original extraction.
    assert job["budgets"]["search_requests"] == 1 and job["budgets"]["search_tool_calls"] == 2
    assert job["budgets"]["source_operations"] == 1
    assert job["budgets"]["input_tokens"] == 25 and job["budgets"]["output_tokens"] == 10
    directory = jobs.store.directory(request.dataset, job["id"]) / "diagnostics/model-attempts"
    attempts = [json.loads((directory / (sha + ".json")).read_text()) for sha in job["diagnostic_attempts"]]
    record = collections[0][0][0]
    assert len(attempts) == 3 and attempts[0]["record_kind"] == "web_search"
    assert attempts[0]["response_sha256"] == record["response_sha256"]
    assert digest((jobs.store.cache / "search" / (record["response_sha256"] + ".json")).read_bytes()) == record["response_sha256"]
    assert all("sk-test-credential-never-recorded" not in json.dumps(attempt) for attempt in attempts)
    assert jobs.pipeline.model.recorder is None
    with pytest.raises(ComparisonFailure, match="model_requests limit"):
        collections[0][1].consume("model_requests")
    automatic_request = request.model_copy(update={"auto_compare": True})
    automatic = finish(jobs, jobs.submit(automatic_request))
    assert automatic["kind"] == "automatic" and automatic["state"] == "completed"
    assert automatic["selection_mode"] == "automatic" and automatic["reason"] == "no_match"
    assert automatic["stage_budgets"]["extraction"]["model_requests"] == 2
    assert automatic["stage_budgets"]["discovery"]["model_requests"] == 3
    assert automatic["budgets"]["model_requests"] == len(automatic["diagnostic_attempts"]) == 5
    assert automatic["result"]["budgets"]["model_requests"] == 3
    assert "proposal" not in automatic["result"] and "proposal" not in automatic["profiles"][0]
    assert automatic["budgets"]["source_operations"] == 1 and automatic["budgets"]["search_requests"] == 1
    assert jobs.submit(automatic_request)["id"] == automatic["id"] and len(calls) == 9
    saved_auto = jobs.jobs[automatic["id"]]
    v2_key = saved_auto["cache_key"]
    saved_auto["cache_key"] = digest({"input": automatic["input_fingerprint"], "profile": None,
        "refinement": "", "refine_profile": False, "auto_compare": True,
        "selection_policy": AUTOMATIC_SELECTION_POLICY, "settings": jobs.pipeline.identity()})
    original_legacy = json.dumps(saved_auto, sort_keys=True)
    assert jobs.submit(automatic_request)["id"] == automatic["id"] and len(calls) == 9
    assert json.dumps(saved_auto, sort_keys=True) == original_legacy  # Exact legacy identity remains unchanged.
    saved_auto["cache_key"] = v2_key
    for forbidden in ({"confirmed": True}, {"refinement": "Unconfirmed context"}, {"profile_id": "problem"}):
        with pytest.raises(HTTPException):
            jobs.submit(automatic_request.model_copy(update=forbidden))
    # Manual adjustment uses the saved profile but still requires a real explicit confirmation.
    manual = request.model_copy(update={"profile_job_id": automatic["id"],
        "profile_id": automatic["selection"]["profile_id"], "confirmed": True})
    assert jobs.submit(manual)["id"] == job["id"]  # Same exact manual inputs reuse the earlier result.
    # Existing eligible profiles get an additive proposal, even under an older
    # prompt/search policy; original saved evidence is neither upgraded nor rerun.
    source = jobs.jobs[extraction["id"]]
    source["settings"].update(prompt="earlier-manual-prompt", search_provider="historical-provider")
    jobs.store.save(source)
    source_dir = jobs.store.directory(source["dataset"], source["id"])
    original_bytes = {name: (source_dir / name).read_bytes() for name in ("input.json", "status.json")}
    backfill = request.model_copy(update={"proposal_only": True, "profile_job_id": extraction["id"],
        "profile_id": extraction["profiles"][0]["profile_id"]})
    proposed = finish(jobs, jobs.submit(backfill))
    assert proposed["kind"] == "proposal" and proposed["state"] == "completed" and proposed["result"] is None
    assert proposed["profile_job_id"] == extraction["id"] and proposed["profiles"] == extraction["profiles"]
    assert proposed["budgets"]["model_requests"] == 1 and proposed["budgets"]["source_operations"] == 0
    assert proposed["budgets"]["search_requests"] == 0 and len(calls) == 10
    assert proposed["proposal"]["outcome_status"] == "unknown" and "attribution" not in proposed["proposal"]
    assert proposed["proposal"]["mechanic_relation"] == "broader"
    assert proposed["proposal_game_context"] == {"title": "Current Fixture Game", "display_sha256": digest(display_raw)}
    from unwrapathon.comparison.pipeline import strict_schema
    fields = strict_schema(GameInspiredDraft)["properties"]
    assert "OTHER" in fields["game_name"]["description"] and "not a title" in fields["inspiration"]["description"]
    for name in ("Current Fixture Game", "  Ｃｕｒｒｅｎｔ Fixture Game™  "):
        with pytest.raises(ValueError, match="OTHER inspiration game"):
            bind_proposal(GameInspiredDraft(**{**proposal_fields(), "game_name": name}),
                          ProblemProfile.model_validate(source["profiles"][0]), current_game_name="Current Fixture Game")
    saved = json.loads((jobs.store.directory(proposed["dataset"], proposed["id"]) / "input.json").read_text("utf-8"))
    assert saved["source_profile_job_id"] == source["id"]  # Not the last unrelated cache-scan job.
    assert saved["source_settings"] == source["settings"] and saved["confirmed_profile"] is None
    assert saved["proposal_game_context"] == proposed["proposal_game_context"]
    assert saved["human_confirmed"] is False and saved["source_profile_sha256"] == digest(source["profiles"][0])
    assert jobs.submit(backfill)["id"] == proposed["id"] and len(calls) == 10
    saved_quote = source["profiles"][0]["citations"][0]["quote"]
    source["profiles"][0]["citations"][0]["quote"] = "An invented quotation that is not present in the supplied member evidence."
    with pytest.raises(HTTPException, match="Saved profile citations"):
        jobs.submit(backfill.model_copy(update={"refresh": True}))
    source["profiles"][0]["citations"][0]["quote"] = saved_quote
    source["profiles"][0]["eligibility"] = "technical_defect"
    with pytest.raises(HTTPException) as technical:
        jobs.submit(backfill)
    assert technical.value.detail["reason"] == "technical_defect" and len(calls) == 10
    source["profiles"][0]["eligibility"] = "mechanics_balance"
    malformed_proposal.append(True)
    failed_proposal = finish(jobs, jobs.submit(backfill.model_copy(update={"refresh": True})))
    assert failed_proposal["state"] == "failed" and failed_proposal["reason"] == "invalid_proposal"
    assert failed_proposal["budgets"]["model_requests"] == 1 and len(calls) == 11
    assert jobs.submit(backfill)["id"] == failed_proposal["id"] and len(calls) == 11
    assert {name: (source_dir / name).read_bytes() for name in original_bytes} == original_bytes
    malformed_proposal.clear()
    def unavailable(*_args):
        raise ComparisonFailure("search_unavailable", "Offline unavailable-search fixture")
    monkeypatch.setattr(Sources, "collect", unavailable)
    failed_search = finish(jobs, jobs.submit(automatic_request.model_copy(update={"refresh": True})))
    assert failed_search["state"] == "failed" and failed_search["reason"] == "search_unavailable"
    assert failed_search["proposal"]["profile_id"] == failed_search["selection"]["profile_id"]
    assert failed_search["proposal"]["outcome_status"] == "unknown" and failed_search["result"] is None
    assert jobs.submit(automatic_request)["id"] == failed_search["id"] and len(calls) == 12
    missing_auto_proposal.append(True)
    missing = finish(jobs, jobs.submit(automatic_request.model_copy(update={"refresh": True})))
    assert missing["state"] == "failed" and missing["reason"] == "invalid_evidence"
    assert missing["budgets"]["model_requests"] == 2 and missing["budgets"]["search_requests"] == 0
    assert missing["proposal"] is None and missing["profiles"] == [] and len(calls) == 14
    jobs.close()
    offline = ComparisonJobs(root, Settings(), offline=True)
    assert offline.submit(automatic_request)["id"] == missing["id"] and len(calls) == 14
    assert offline.submit(backfill)["id"] == failed_proposal["id"] and len(calls) == 14
    offline.close()
