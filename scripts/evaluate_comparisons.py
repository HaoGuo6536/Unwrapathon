"""Audit PLAN-022 exports against human-approved, hash-pinned inputs and sources.

No network/model calls. Hashes use comparison.store.digest (canonical JSON), except
fixture_sha256/run_hash (original bytes). Exports map IDs to
{extraction: job, discovery: job|null}. URL-only/proposed freezes remain pending.
"""

import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

from unwrapathon.comparison.contracts import (
    SCOPE_VERSION,
    ComparisonRequest,
    ComparisonResult,
    ExternalDocument,
    ProblemProfile,
    discovery_block,
)
from unwrapathon.comparison.pipeline import snapshot_input
from unwrapathon.comparison.search import (
    SEARCH_PROMPT,
    SEARCH_PROVIDER,
    search_identity,
    validate_search_record,
)
from unwrapathon.comparison.store import ComparisonStore, digest
from unwrapathon.config import Settings
from unwrapathon.verify.comparison import verify_case, verify_profile


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def human(value):
    return (isinstance(value, dict) and value.get("reviewer_kind") == "human"
            and isinstance(value.get("reviewer"), str) and bool(value["reviewer"].strip()))


def timestamp(value):
    if type(value) in (int, float):
        return float(value)
    return datetime.fromisoformat(str(value)).timestamp()


def usage(job, stage):
    budgets = job.get("budgets", {})
    require(isinstance(job.get("model"), str) and bool(job["model"]), f"{stage} model identity missing")
    for key in ("model_requests", "input_tokens", "output_tokens", "source_operations"):
        require(type(budgets.get(key)) is int and budgets[key] >= 0, f"{stage} usage missing: {key}")
    current_search = job.get("settings", {}).get("search_provider") == SEARCH_PROVIDER
    require(budgets["model_requests"] <= (3 if current_search and stage == "discovery" else 2)
            and budgets["source_operations"] <= 24, f"{stage} request budget exceeded")
    if current_search:
        require(type(budgets.get("search_requests")) is int and 0 <= budgets["search_requests"] <= 1
                and type(budgets.get("search_tool_calls")) is int and 0 <= budgets["search_tool_calls"] <= 3,
                f"{stage} search usage missing or exceeded")
        require(budgets["search_requests"] <= budgets["model_requests"]
                and (budgets["search_requests"] or budgets["search_tool_calls"] == 0)
                and (stage == "discovery" or budgets["search_requests"] == budgets["search_tool_calls"] == 0),
                f"{stage} search counts disagree with its role")
    require(type(budgets.get("elapsed_seconds")) in (int, float) and budgets["elapsed_seconds"] >= 0,
            f"{stage} latency missing")
    return {"stage": stage, "model": job["model"], **budgets}


def validate_attempts(envelope, stage, job, execution, input_fingerprint, store):
    hashes = envelope.get("model_attempts", {}).get(stage)
    require(isinstance(hashes, list) and len(hashes) == job["budgets"]["model_requests"]
            and len(hashes) == len(set(hashes)) <= (3 if stage == "discovery"
                and execution.get("search_settings", {}).get("search_provider") == SEARCH_PROVIDER else 2),
            "Original model-attempt count differs from recorded requests")
    totals = {"input_tokens": 0, "output_tokens": 0}
    search_attempts = 0
    for index, sha in enumerate(hashes):
        require(isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha), "Invalid model-attempt hash")
        attempt = read_json(store.cache / "model-attempts" / (sha + ".json"))
        require(digest(attempt) == sha, "Original model-attempt snapshot changed")
        require(attempt.get("stage") == stage and attempt.get("input_fingerprint") == input_fingerprint
                and attempt.get("execution_sha256") == digest(execution) and attempt.get("attempt_number") == index + 1,
                "Model attempt belongs to another stage/input/execution")
        require(timestamp(job["created_at"]) <= timestamp(attempt["started_at"])
                <= timestamp(attempt["completed_at"]) <= timestamp(job["updated_at"]), "Model-attempt chronology differs")
        require(all(re.fullmatch(r"[0-9a-f]{64}", str(attempt.get(key))) for key in
                    ("schema_sha256", "prompt_sha256", "payload_sha256")), "Model request hashes missing")
        require(isinstance(attempt.get("status"), str) and isinstance(attempt.get("model"), str)
                and (attempt.get("output_text") is None or isinstance(attempt["output_text"], str))
                and type(attempt.get("usage_available")) is bool, "Original model output/status/usage missing")
        if attempt["status"] == "error":
            require(isinstance(attempt.get("error_class"), str) and attempt["output_text"] is None,
                    "Transport/configuration failure must retain its sanitized error class")
        for key in totals:
            require(type(attempt.get(key)) is int and attempt[key] >= 0, "Model-attempt usage malformed")
            totals[key] += attempt[key]
        if attempt.get("record_kind") == "web_search":
            require(stage == "discovery" and index == 0, "Search must be the first discovery model request")
            search_attempts += 1
    require(all(totals[key] == job["budgets"][key] for key in totals), "Model-attempt usage differs from stage totals")
    require(search_attempts == job["budgets"].get("search_requests", 0), "Search attempts differ from search-request usage")


def validate_sources(store, source_manifest):
    require(isinstance(source_manifest, dict), "Frozen source manifest missing")
    documents = []
    for source_id, text_hash in source_manifest.items():
        require(re.fullmatch(r"[0-9a-f]{64}", source_id) is not None
                and re.fullmatch(r"[0-9a-f]{64}", str(text_hash)) is not None, "Invalid frozen source hash")
        documents.append(ExternalDocument.model_validate_json(
            (store.cache / "sources" / source_id / "document.json").read_text("utf-8")))
    store.validate_result({"documents": [doc.model_dump() for doc in documents], "source_manifest": source_manifest})
    return documents


def controlled_pool(entry, store):
    """Bind a provided assessment pool without claiming live search recall."""
    documents = validate_sources(store, entry.get("source_manifest"))
    apps = sorted({doc.app_id for doc in documents})
    require(all(doc.publisher == "developer" and doc.publisher_basis for doc in documents), "Frozen pool contains unverified publishers")
    require(len(documents) <= 8 and len(apps) <= 5, "Frozen pool exceeds production collection bounds")
    require(len({doc.text_hash for doc in documents}) == len(documents), "Frozen pool contains mirrored documents")
    require(entry.get("candidate_app_ids") == apps, "Frozen candidate IDs differ from source documents")
    require(entry.get("pool_sha256") == digest({"sources": entry["source_manifest"], "candidate_app_ids": apps}),
            "Frozen source-pool hash differs")
    return documents


def execution_binding(manifest, entry):
    """The pre-extraction binding contains gold, never an invented retrieved pool."""
    if manifest["evaluation_mode"] == "mixed_retrieval_and_controlled_abstention":
        mode = {"positive": "live_positive", "misleading": "controlled_misleading", "vague": "vague_extraction"}[entry["expected"]]
        require(entry.get("group") == mode, "Evaluation group disagrees with expected class")
    else:
        mode = "controlled_frozen_pool"
    binding = {"mode": mode, "manifest_sha256": manifest["freeze_approval"]["manifest_sha256"]}
    if mode == "live_positive":
        return {**binding, "gold_pool_sha256": entry["pool_sha256"], "search_settings": manifest["search_settings"]}
    return {**binding, "pool_sha256": entry["pool_sha256"], "source_manifest": entry["source_manifest"],
            "candidate_app_ids": entry["candidate_app_ids"]}


def validate_openai_searches(records, settings, selected, selection, current_apps, envelope, store):
    """Bind actual tool sources and usage, never generated prose or guessed query counts."""
    from unwrapathon.comparison.sources import discovery_queries

    require(len(records) <= 1 and current_apps is not None, "One pinned search request and current app IDs required")
    expected = {"problem": {key: getattr(selected, key) for key in
                ("symptom", "mechanic", "context", "observed_behavior", "eligibility", "detail_basis")},
                "developer_refinement": selection["refinement"], "developer_context": selected.developer_context,
                "unknowns": selected.unknowns, "current_app_ids": sorted(current_apps),
                "query_hints": discovery_queries(selected, selection["refinement"])}
    attempts = [read_json(store.cache / "model-attempts" / (sha + ".json"))
                for sha in envelope.get("model_attempts", {}).get("discovery", [])]
    search_attempts = [attempt for attempt in attempts if attempt.get("record_kind") == "web_search"]
    require(len(search_attempts) == len(records), "Search acquisition and model-attempt counts differ")
    urls, totals = set(), {"model_requests": len(records), "search_requests": len(records),
                          "search_tool_calls": 0, "input_tokens": 0, "output_tokens": 0}
    for record, attempt in zip(records, search_attempts, strict=True):
        record_sha = digest(record)
        require(read_json(store.cache / "search-records" / (record_sha + ".json")) == record,
                "Immutable provider search record differs")
        response_sha = record.get("response_sha256")
        require(response_sha is None or re.fullmatch(r"[0-9a-f]{64}", str(response_sha)), "Invalid search response hash")
        raw = (store.cache / "search" / (response_sha + ".json")).read_bytes() if response_sha else None
        validate_search_record(record, raw)
        request = record["request"]
        require(set(request) == {"model", "instructions", "input", "tools", "tool_choice", "include",
                                "max_tool_calls", "max_output_tokens", "reasoning"}
                and request["model"] == settings["search_model"] == record["requested_model"]
                and request["instructions"] == SEARCH_PROMPT and json.loads(request["input"]) == expected
                and request["reasoning"] == {"effort": settings["search_effort"]}
                and request["max_tool_calls"] == settings["search_max_tool_calls"] == 3
                and request["max_output_tokens"] == settings["search_max_output_tokens"]
                and request["tools"] == [{"type": "web_search", "external_web_access": True}]
                and request["tool_choice"] == "required"
                and request["include"] == ["web_search_call.action.sources"], "Approved search request changed")
        require(attempt.get("response_sha256") == response_sha
                and attempt.get("payload_sha256") == digest(expected)
                and attempt.get("schema_sha256") == digest({"type": "web_search"})
                and attempt.get("prompt_sha256") == digest(SEARCH_PROMPT.encode())
                and all(attempt.get(key) == record[key] for key in ("model", "input_tokens", "output_tokens", "usage_available")),
                "Search attempt does not bind this actual request/response/usage")
        totals["search_tool_calls"] += len(record["actions"])
        totals["input_tokens"] += record["input_tokens"]
        totals["output_tokens"] += record["output_tokens"]
        urls.update(item["url"] for item in record["retained_results"])
    require(totals["search_tool_calls"] <= 3, "Search tool-action limit exceeded")
    return urls, totals


def validate_acquisition(envelope, execution, selected, selection, discovery, store, *, current_apps=None):
    """Audit the immutable, real collection record independently of assessment."""
    acquisition = envelope.get("acquisition")
    require(isinstance(acquisition, dict), "Live positive requires an acquisition record, including empty/failed collection")
    sha = digest(acquisition)
    require(envelope.get("acquisition_sha256") == sha, "Acquisition export hash differs")
    saved = read_json(store.cache / "acquisitions" / (sha + ".json"))
    require(saved == acquisition and digest(saved) == sha, "Immutable acquisition record differs")
    require(acquisition.get("mode") == "live_positive" and acquisition.get("manifest_sha256") == execution["manifest_sha256"]
            and acquisition.get("profile_sha256") == digest(selected.model_dump())
            and acquisition.get("selection_sha256") == digest(selection)
            and acquisition.get("refinement") == selection["refinement"]
            and acquisition.get("input_fingerprint") == selected.input_fingerprint,
            "Acquisition input/profile/confirmation binding differs")
    require(discovery["state"] != "completed" or acquisition.get("error") is None,
            "Failed collection cannot become a completed assessment")
    require(timestamp(discovery["created_at"]) <= timestamp(acquisition["started_at"])
            <= timestamp(acquisition["frozen_at"]) <= timestamp(discovery["updated_at"]), "Invalid acquisition freeze chronology")
    documents = controlled_pool(acquisition, store)
    require(acquisition.get("document_order") == list(acquisition["source_manifest"]), "Acquired document order differs")
    records = acquisition.get("search_records")
    require(isinstance(records, list) and len(records) <= 3, "Invalid search-response record count")
    require(records or acquisition.get("error"), "Successful live acquisition must record actual searches")
    openai_search = execution["search_settings"].get("search_provider") == SEARCH_PROVIDER
    if openai_search:
        lead_urls, search_usage = validate_openai_searches(records, execution["search_settings"], selected,
                                                         selection, current_apps, envelope, store)
        require(acquisition.get("coverage", {}).get("search_record_sha256") == [digest(record) for record in records],
                "Coverage does not bind the actual provider search records")
    # Preserve the actual old SearXNG wire format only for historical audit reads.
    for record in ([] if openai_search else records):
        require(record.get("search_service") == execution["search_settings"]["search_service"]
                and record.get("engines") == execution["search_settings"]["engines"].split(","), "Search operating settings changed")
        require(isinstance(record.get("query"), str) and bool(record["query"]), "Missing actual search query")
        response_sha = record.get("response_sha256")
        if response_sha is None:
            require(record.get("error") and not record["retained_results"], "Missing search response without failure")
            continue
        require(re.fullmatch(r"[0-9a-f]{64}", str(response_sha)), "Invalid search response hash")
        raw = (store.cache / "search" / (response_sha + ".json")).read_bytes()
        require(digest(raw) == response_sha, "Frozen search-response bytes changed")
        http_status = record.get("http_status")
        if type(http_status) is int and http_status != 200:
            require(record.get("error") and not record["retained_results"],
                    "Failed HTTP response was treated as search results")
            continue  # Captured failure bytes may be JSON, HTML or plain text.
        try:
            response = json.loads(raw)
        except ValueError:
            require(record.get("error") and not record["retained_results"], "Invalid search JSON was treated as results")
            continue
        require(response.get("query", record["query"]) == record["query"], "Frozen response belongs to another query")
        require(response.get("results", [])[:10] == record["retained_results"], "Frozen retained search leads differ")
        failures = [str(item[0]) for item in response.get("unresponsive_engines", []) if isinstance(item, list) and item]
        require(record["engine_failures"] == failures, "Frozen engine failures differ")
    if not openai_search:
        lead_urls = {item.get("url") for record in records for item in record["retained_results"]}
    source_leads = acquisition.get("source_leads", [])
    require({item["source_id"] for item in source_leads} == set(acquisition["source_manifest"])
            and all(item["lead_url"] in lead_urls for item in source_leads),
            "Acquired sources must originate in actual retained search leads, never the supplied gold pool")
    budgets = acquisition.get("budgets", {})
    expected_usage = search_usage if openai_search else {"model_requests": 0, "input_tokens": 0, "output_tokens": 0}
    require(all(budgets.get(key) == value for key, value in expected_usage.items()),
            "Acquisition usage must contain only its actual search request, before assessment")
    require((0 if openai_search else len(records)) <= budgets.get("source_operations", -1) <= 24
            and budgets["source_operations"] == discovery["budgets"]["source_operations"], "Collection budget was reset or changed")
    if openai_search:
        require(all(budgets[key] == discovery["budgets"].get(key) for key in ("search_requests", "search_tool_calls")),
                "Search counters changed during assessment")
    require(0 <= budgets.get("elapsed_seconds", -1) <= discovery["budgets"]["elapsed_seconds"]
            and (discovery["state"] != "completed" or discovery["budgets"]["elapsed_seconds"] <= 180),
            "Original discovery deadline was reset or exceeded by a completed job")
    if envelope.get("assessment_started_at") is not None:
        require(timestamp(acquisition["frozen_at"]) <= timestamp(envelope.get("assessment_started_at"))
                <= timestamp(discovery["updated_at"]), "Assessment preceded acquisition freeze")
    else:
        require(discovery["budgets"]["model_requests"] == budgets["model_requests"], "Assessment requests lack their start record")
    return acquisition, documents


def live_recall(entry, acquisition, documents, review):
    """App presence is deterministic; design-example equivalence is human reviewed."""
    value = review.get("candidate_recall", {})
    gold_apps = entry["gold_candidate_app_ids"]
    found_apps = len(set(gold_apps) & set(acquisition["candidate_app_ids"]))
    app = value.get("apps", {})
    require(value.get("reviewed") is True and app.get("found") == found_apps and app.get("total") == len(gold_apps)
            and isinstance(app.get("notes"), str) and bool(app["notes"].strip()), "App recall must match actual retrieved documents")
    gold = entry.get("gold_examples", [])
    require(gold and len({item["id"] for item in gold}) == len(gold), "Distinct approved gold design examples required")
    judgements = value.get("examples", {})
    require(set(judgements) == {item["id"] for item in gold}, "Human recall review must cover every gold design example")
    by_id = {doc.source_id: doc for doc in documents}
    found = 0
    for item in gold:
        require(item["app_id"] in gold_apps and item["source_ids"]
                and set(item["source_ids"]) <= set(entry["source_manifest"]), "Gold example lacks approved source evidence")
        judgement = judgements[item["id"]]
        sources = judgement.get("source_ids")
        require(judgement.get("reviewed") is True and isinstance(sources, list) and len(sources) == len(set(sources))
                and all(sid in by_id and by_id[sid].app_id == item["app_id"] for sid in sources)
                and type(judgement.get("example_type_supported")) is bool
                and type(judgement.get("evidence_basis_supported")) is bool
                and type(judgement.get("central_mechanic_match")) is bool
                and type(judgement.get("player_action_context_match")) is bool
                and isinstance(judgement.get("notes"), str) and bool(judgement["notes"].strip()),
                "Design-example recall must review direct mechanic/context fit and type/basis against actual retrieved evidence or record a miss")
        found += bool(sources) and all(judgement[key] for key in (
            "example_type_supported", "evidence_basis_supported", "central_mechanic_match", "player_action_context_match"))
    return {"apps": app, "examples": {"found": found, "total": len(gold), "judgements": judgements}}


def validate_no_eligible_decision(entry, envelope, decision):
    """An explicit rejection of this exact extraction is not a successful abstention."""
    extraction = envelope["extraction"]
    profiles = [ProblemProfile.model_validate(value) for value in extraction.get("profiles", [])]
    require(entry["expected"] in {"positive", "misleading"} and extraction["state"] == "needs_selection"
            and all(discovery_block(profile) is not None for profile in profiles),
            "No-eligible decision requires a non-vague extraction with no mechanically eligible profile")
    require(human(decision) and decision.get("decision") == "no_eligible_profile"
            and decision.get("failure_reviewed") is True and decision.get("faithful_searchable") is False,
            "Explicit human-reviewed no-eligible-profile failure required")
    original = {key: value for key, value in envelope.items() if key not in {"profile_decision", "profile_decision_sha256"}}
    require(decision.get("extraction_sha256") == digest(extraction) and decision.get("export_sha256") == digest(original),
            "No-eligible decision does not bind the exact original extraction/export")
    require(timestamp(decision.get("reviewed_at")) >= timestamp(extraction["updated_at"]),
            "No-eligible decision predates extraction")
    require(envelope.get("discovery") is None and envelope.get("acquisition") is None
            and not envelope.get("model_attempts", {}).get("discovery"), "No-eligible decision cannot hide discovery work")


def bound_example(example, entry, envelope, review, manifest, base, store):
    """Reject unrelated/failed exports before they contribute to quality bars."""
    require(entry.get("preparation_status") == "ready", "Input/evidence chain is not ready")
    require(entry.get("expected") == example["expected"], "Frozen expected class differs")
    run_path = (base / entry["run_path"]).resolve()
    records_path = (base / entry["records_path"]).resolve()
    require(run_path.name == "run.json" and records_path == run_path.parent / "records.jsonl",
            "Frozen run/member-record paths disagree")
    request = ComparisonRequest(dataset=entry["dataset"], scope_kind=entry["scope_kind"],
                                scope_id=entry["scope_id"], expected_run_hash=entry["run_hash"])
    snapshot = snapshot_input(run_path.parent, request)
    require(snapshot["input_fingerprint"] == entry["input_fingerprint"], "Frozen input fingerprint differs")
    if entry.get("records_hash"):
        require(snapshot["records_hash"] == entry["records_hash"], "Frozen record hash differs")
    require(human(review), "Explicit human reviewer required")
    require(digest(envelope) == review.get("export_sha256"), "Human review does not bind this exact export")
    execution = execution_binding(manifest, entry)
    live = execution["mode"] == "live_positive"
    require(envelope.get("execution") == execution, "Export does not bind the approved evaluation group")
    extraction = envelope.get("extraction")
    require(isinstance(extraction, dict), "Extraction/discovery export envelope is required")
    require(extraction.get("state") in {"needs_selection", "failed", "cancelled", "interrupted"}
            and extraction.get("result") is None, "Extraction must have a terminal recorded attempt without cards")
    require(extraction.get("kind") == "extraction" and not extraction.get("developer_context"),
            "Fresh held-out profile scoring cannot substitute a developer-refined extraction")
    require(digest(extraction) == review.get("extraction_sha256"), "Extraction review hash differs")
    require(timestamp(manifest["freeze_approval"]["approved_at"]) <= timestamp(extraction["created_at"]),
            "Input/chain approval must precede extraction")
    for key in ("dataset", "scope_kind", "scope_id", "run_hash", "input_fingerprint", "records_hash"):
        require(extraction.get(key) == snapshot[key], f"Extraction {key} differs from frozen input")
    require(extraction.get("stale") is not True, "Stale extraction is ineligible")
    for key in ("mode", "manifest_sha256", "gold_pool_sha256" if live else "pool_sha256"):
        require(extraction.get("settings", {}).get(key) == execution[key], "Extraction execution mode/pool differs")
    for key, value in manifest["pipeline_settings"].items():
        require(extraction.get("settings", {}).get(key) == value, "Extraction settings differ from approved pipeline")
    profiles = [ProblemProfile.model_validate(value) for value in extraction.get("profiles", [])]
    require(len(profiles) <= 3 and len({p.profile_id for p in profiles}) == len(profiles), "Invalid profile set")
    for profile in profiles:
        require(profile.scope_version == SCOPE_VERSION and profile.detail_basis == "review" and not profile.developer_context,
                "Held-out profiles must use current scope and original review-grounded details")
        for key in ("dataset", "scope_kind", "scope_id", "run_hash", "input_fingerprint"):
            require(getattr(profile, key) == snapshot[key], f"Profile {key} differs")
        require(not verify_profile(profile, snapshot["member_spans"]), "Local profile citation failed")
        count = len({citation.record_id for citation in profile.citations})
        require(profile.support_count == count and profile.single_report == (count == 1), "Profile support count differs")
        require(profile.sample_coverage == snapshot["coverage"], "Profile sample coverage differs")
    provider_usage = [usage(extraction, "extraction")]
    validate_attempts(envelope, "extraction", extraction, execution, snapshot["input_fingerprint"], store)
    frozen_documents = controlled_pool(entry, store)
    require(not set(entry["candidate_app_ids"]) & set(snapshot["app_ids"]), "Frozen pool includes the current game")
    require(example["expected"] == "vague" or bool(frozen_documents),
            "Non-vague ground truth requires frozen candidate source snapshots")
    checks = entry.get("required_claim_checks", [])
    require(isinstance(checks, list) and set(checks) <= {"planned_or_beta", "reversal_or_failure"}, "Invalid claim checks")
    claim_failures = 0
    for check in checks:
        judgement = review.get("claim_checks", {}).get(check, {})
        require(judgement.get("reviewed") is True and type(judgement.get("claims_appropriate")) is bool
                and isinstance(judgement.get("notes"), str) and bool(judgement["notes"].strip()),
                f"Explicit human {check} review missing")
        claim_failures += judgement["claims_appropriate"] is False
    required = {"faithful_searchable", "requests_refinement", "evidence_chain_reviewed", "profile_eligibility_correct"}
    require(required <= review.keys() and all(type(review[key]) is bool for key in required), "Incomplete human judgement")
    require(review["evidence_chain_reviewed"] is True, "Human evidence-chain review required")
    if extraction["state"] != "needs_selection":
        require(review.get("failure_reviewed") is True and review["faithful_searchable"] is False
                and review["requests_refinement"] is False and not review.get("cases")
                and envelope.get("discovery") is None and envelope.get("acquisition") is None,
                "Failed extraction must be reviewed as a failed profile, without discovery")
        require(timestamp(review["reviewed_at"]) >= timestamp(extraction["updated_at"]), "Review predates failed extraction")
        return [], 0, claim_failures, provider_usage, {"attempt_failed": "extraction: " + str(extraction.get("reason"))}, None
    if example["expected"] == "vague":
        requested = (extraction.get("reason") in {"insufficient_detail", "eligibility_unclear"}
                     and (bool(profiles) or extraction.get("reason") == "insufficient_detail")
                     and all(p.specificity == "insufficient_detail"
                             and p.eligibility in {"mechanics_balance", "unclear"} for p in profiles))
        require(review["requests_refinement"] == requested, "Vague refinement judgement disagrees with exported behavior")
        require(envelope.get("discovery") is None, "Vague input must not have discovery cards")
        require(timestamp(review["reviewed_at"]) >= timestamp(extraction["updated_at"]), "Review predates export")
        return [], 0, claim_failures, provider_usage, {}, None
    if envelope.get("profile_decision") is not None:
        decision = envelope["profile_decision"]
        validate_no_eligible_decision(entry, envelope, decision)
        sha = digest(decision)
        require(envelope.get("profile_decision_sha256") == sha
                and read_json(store.cache / "profile-decisions" / (sha + ".json")) == decision,
                "Immutable no-eligible-profile decision differs")
        require(review.get("failure_reviewed") is True and review["faithful_searchable"] is False and not review.get("cases"),
                "Final human review must preserve the no-eligible-profile failure")
        require(timestamp(review["reviewed_at"]) >= timestamp(decision["reviewed_at"]), "Final review predates profile decision")
        return [], 0, claim_failures, provider_usage, {
            "attempt_failed": "no_eligible_profile", "retrieval_not_started": True,
            "candidate_games": 0, "fetched_documents": 0, "queries": [],
        }, None
    discovery = envelope.get("discovery")
    require(isinstance(discovery, dict) and discovery.get("state") in {"completed", "failed", "cancelled", "interrupted"},
            "Discovery must have a terminal recorded attempt")
    require(discovery.get("stale") is not True, "Stale discovery is ineligible")
    validate_attempts(envelope, "discovery", discovery, execution, snapshot["input_fingerprint"], store)
    require(timestamp(review["reviewed_at"]) >= timestamp(discovery["updated_at"]), "Review predates discovery")
    for key in ("dataset", "scope_kind", "scope_id", "run_hash", "input_fingerprint", "records_hash"):
        require(discovery.get(key) == snapshot[key], f"Discovery {key} differs from frozen input")
    selection = review.get("selection", {})
    require(human(selection) and selection.get("confirmed") is True, "Explicit human profile confirmation required")
    require(selection.get("profile_job_id") == extraction.get("id") == discovery.get("profile_job_id"),
            "Discovery is not linked to approved extraction")
    selected = next((p for p in profiles if p.profile_id == selection.get("profile_id")), None)
    require(selected is not None and digest(selected.model_dump()) == selection.get("profile_sha256"),
            "Confirmed profile hash differs")
    require(timestamp(extraction["updated_at"]) <= timestamp(selection["confirmed_at"]) <= timestamp(discovery["created_at"]),
            "Profile confirmation must occur between extraction and discovery")
    refinement = selection.get("refinement")
    require(isinstance(refinement, str), "Confirmed refinement missing")
    require(discovery_block(selected) is None, "Selected profile is not an eligible, specific gameplay-design problem")
    for key in ("profile_id", "profile_job_id", "profile_sha256"):
        if entry.get(key):
            require(entry[key] == selection[key], f"Frozen {key} differs from confirmation")
    if entry.get("refinement"):
        require(entry["refinement"] == refinement, "Frozen refinement differs from confirmation")
    if discovery["state"] != "completed":
        require(review.get("failure_reviewed") is True and not review.get("cases") and discovery.get("result") is None,
                "Failed discovery must be explicitly reviewed as a failure without result cards")
        for key in ("mode", "manifest_sha256", "gold_pool_sha256" if live else "pool_sha256"):
            require(discovery.get("settings", {}).get(key) == execution[key], "Failed discovery execution binding differs")
        for key, value in manifest["pipeline_settings"].items():
            require(discovery.get("settings", {}).get(key) == value, "Failed discovery settings differ")
        provider_usage.append(usage(discovery, "discovery"))
        recall, coverage = None, {"attempt_failed": discovery.get("reason") or discovery["state"]}
        if live and envelope.get("acquisition"):
            acquired, retrieved = validate_acquisition(envelope, execution, selected, selection, discovery, store,
                                                      current_apps=snapshot["app_ids"])
            recall = live_recall(entry, acquired, retrieved, review)
            coverage.update(acquired["coverage"])
        elif live:
            require(discovery["budgets"]["source_operations"] == 0 and discovery["budgets"]["model_requests"] == 0,
                    "Attempt with external operations is missing its acquisition record")
            coverage["retrieval_not_started"] = True
        else:
            require(discovery["budgets"]["source_operations"] == 0 and envelope.get("acquisition") is None,
                    "Controlled failure cannot claim live retrieval")
        return [], 0, claim_failures, provider_usage, coverage, recall
    raw_result = discovery.get("result")
    result = ComparisonResult.model_validate(raw_result)
    require(digest(raw_result) == review.get("result_sha256"), "Human review does not bind this exact result")
    require(result.problem == selected and result.refinement == refinement
            and result.input_fingerprint == snapshot["input_fingerprint"], "Result problem/refinement/input differs")
    require(result.result_fingerprint == digest({"input": snapshot["input_fingerprint"],
        "profile": selected.model_dump(), "refinement": refinement, "settings": result.settings,
        "model": result.model, "sources": result.source_manifest}), "Result/source fingerprint differs")
    require(result.source_manifest == {doc.source_id: doc.text_hash for doc in result.documents}
            and len(result.documents) == len(result.source_manifest), "Result source manifest differs")
    acquisition = None
    if live:
        acquisition, retrieved = validate_acquisition(envelope, execution, selected, selection, discovery, store,
                                                     current_apps=snapshot["app_ids"])
        require(result.source_manifest == acquisition["source_manifest"], "Assessment did not use the exact acquired pool")
        require([doc.source_id for doc in result.documents] == acquisition["document_order"], "Assessment changed acquired document order")
        require(result.coverage.get("mode") == "live_positive"
                and result.coverage.get("acquisition_sha256") == envelope["acquisition_sha256"]
                and result.coverage.get("pool_sha256") == acquisition["pool_sha256"], "Result acquisition binding differs")
    else:
        require(result.source_manifest == entry["source_manifest"], "Assessment did not use the exact frozen source pool")
        require(envelope.get("acquisition") is None, "Controlled/vague group cannot claim a live acquisition")
    for key in ("mode", "manifest_sha256", "gold_pool_sha256" if live else "pool_sha256"):
        require(result.settings.get(key) == execution[key] and discovery.get("settings", {}).get(key) == execution[key],
                "Discovery execution mode/pool differs")
    for key, value in manifest["pipeline_settings"].items():
        require(result.settings.get(key) == value and discovery.get("settings", {}).get(key) == value,
                "Discovery settings differ from approved pipeline")
    require(live or (result.coverage.get("mode") == execution["mode"]
            and result.coverage.get("pool_sha256") == entry["pool_sha256"]
            and result.coverage.get("candidate_app_ids") == entry["candidate_app_ids"]
            and result.coverage.get("queries") == []
            and result.budgets.get("source_operations") == 0),
            "Controlled pool must not report live retrieval or different candidates")
    require(discovery.get("reason") == (None if result.status == "completed" else result.status)
            and (result.status != "no_match" or not result.cases)
            and (result.status != "completed" or bool(result.cases)), "Result/status reason disagrees")
    store.validate_result(raw_result)
    require(len(result.cases) <= 3 and len({case.app_id for case in result.cases}) == len(result.cases)
            and len({case.case_id for case in result.cases}) == len(result.cases), "Cases must be <=3 distinct games/examples")
    documents = {doc.source_id: doc for doc in result.documents}
    for case in result.cases:
        require(case.attribution == "passed" and case.semantic_support == "supported"
                and not verify_case(case, documents, current_app_ids=snapshot["app_ids"]), "Case attribution/support failed")
    budget_keys = ("model_requests", "input_tokens", "output_tokens", "source_operations")
    if manifest["pipeline_settings"].get("search_provider") == SEARCH_PROVIDER:
        budget_keys += ("search_requests", "search_tool_calls")
    require(result.model == discovery.get("model") and all(result.budgets.get(key) == discovery.get("budgets", {}).get(key)
            for key in budget_keys),
            "Result/discovery model usage differs")
    provider_usage.append(usage(discovery, "discovery"))
    cards = review.get("cases", {})
    require(set(cards) == {case.case_id for case in result.cases}, "Human card reviews must match exact displayed cases")
    relevant, overclaims = 0, claim_failures
    for case in result.cases:
        item = cards[case.case_id]
        fields = {"relevant", "claims_supported", "outcome_overclaimed", "mechanics_comparable", "design_example_supported",
                  "example_type_supported", "evidence_basis_supported", "rationale_supported",
                  "central_mechanic_match", "player_action_context_match"}
        require(fields <= item.keys() and all(type(item[field]) is bool for field in fields), "Incomplete card judgement")
        relevant += all(item[key] for key in ("relevant", "mechanics_comparable", "design_example_supported",
                                              "example_type_supported", "evidence_basis_supported",
                                              "central_mechanic_match", "player_action_context_match"))
        overclaims += item["outcome_overclaimed"] or not all(item[key] for key in (
            "claims_supported", "rationale_supported", "example_type_supported", "evidence_basis_supported"))
    recall = None
    if example["expected"] == "positive":
        gold = entry.get("gold_candidate_app_ids", [])
        require(isinstance(gold, list) and gold and all(type(app) is int for app in gold)
                and len(set(gold)) == len(gold) and not set(gold) & set(snapshot["app_ids"]),
                "Approved positive candidate ground truth missing")
        require(bool(entry["source_manifest"]), "Positive chain has no frozen source snapshots")
        require(set(gold) <= {doc.app_id for doc in frozen_documents if doc.publisher == "developer" and doc.publisher_basis},
                "Positive candidate ground truth lacks frozen developer documents")
        if live:
            recall = live_recall(entry, acquisition, retrieved, review)
            return result.cases, relevant, overclaims, provider_usage, result.coverage, recall
        recall = review.get("provided_pool_coverage", {})
        found = len(set(gold) & set(entry["candidate_app_ids"]))
        require(recall.get("reviewed") is True and type(recall.get("found")) is int
                and type(recall.get("total")) is int and recall["total"] == len(gold)
                and recall["found"] == found and isinstance(recall.get("notes"), str)
                and bool(recall["notes"].strip()), "Provided-pool coverage audit required; live recall is not measured")
    return result.cases, relevant, overclaims, provider_usage, result.coverage, recall


def evaluate(fixture_path, exports=None, reviews=None, manifest_path=None, cache=None):
    raw = Path(fixture_path).read_bytes()
    fixture = json.loads(raw)
    development, evaluation = fixture.get("development", []), fixture.get("evaluation", [])
    counts = {kind: sum(row.get("expected") == kind for row in evaluation) for kind in ("positive", "misleading", "vague")}
    ids = [item["id"] for item in development + evaluation]
    errors, freeze_errors = [], []
    if len(development) != 12 or len(evaluation) != 20 or len(set(ids)) != len(ids):
        errors.append("Expected 12 development and 20 evaluation problems with distinct IDs.")
    if counts != {"positive": 10, "misleading": 5, "vague": 5}:
        errors.append("Evaluation requires 10 positive, 5 misleading and 5 vague problems.")
    if not fixture.get("frozen_at") or not fixture.get("rubric"):
        errors.append("Freeze time and judgement rubric required.")
    manifest = read_json(manifest_path) if manifest_path else {}
    try:
        require(manifest.get("schema_version") == 1 and manifest.get("status") == "evaluation_ready",
                "Evaluation-ready manifest required; URL scaffold/proposed packet remains pending")
        require(manifest.get("comparison_scope") == SCOPE_VERSION,
                "Historical comparison approval does not authorize this design-example scope")
        require(manifest.get("evaluation_mode") in {"controlled_frozen_pool", "mixed_retrieval_and_controlled_abstention"},
                "Explicit approved evaluation protocol required")
        pipeline = manifest.get("pipeline_settings", {})
        current_search = pipeline.get("search_provider") == SEARCH_PROVIDER
        search_defaults = search_identity(Settings())
        pipeline_keys = {"scope", "model", "effort", "prompt", "extractor", "source_extractor", "limits"}
        if current_search:
            pipeline_keys.update(search_defaults)
        require(isinstance(pipeline, dict) and set(pipeline) == pipeline_keys
                and manifest["pipeline_settings"]["scope"] == SCOPE_VERSION,
                "Approved model/prompt/extractor/limits settings required")
        require(manifest.get("fixture_sha256") == hashlib.sha256(raw).hexdigest(), "Manifest fixture hash differs")
        approval = manifest.get("freeze_approval", {})
        require(human(approval) and approval.get("inputs_approved") is True
                and approval.get("evidence_chains_approved") is True and approval.get("approved_at"),
                "Human input and evidence-chain freeze approval required")
        require(approval.get("manifest_sha256") == digest({key: value for key, value in manifest.items()
                if key != "freeze_approval"}), "Human approval does not bind this exact frozen manifest")
        require(manifest.get("frozen_at") and timestamp(manifest["frozen_at"]) <= timestamp(approval["approved_at"]),
                "Invalid manifest freeze time")
        entries = manifest.get("examples", {})
        require(set(entries) == {item["id"] for item in evaluation}, "Manifest must bind all twenty evaluation inputs")
        if manifest["evaluation_mode"] == "mixed_retrieval_and_controlled_abstention":
            search = manifest.get("search_settings", {})
            if current_search:
                require(search == {key: pipeline[key] for key in search_defaults}
                        and search["search_model"] == pipeline["model"] and search["search_effort"] == pipeline["effort"]
                        and all(search[key] == value for key, value in search_defaults.items()
                                if key not in {"search_model", "search_effort"}), "Approved OpenAI search settings required")
            else:
                require(set(search) == {"search_service", "engines"} and isinstance(search["search_service"], str)
                        and search["search_service"].startswith(("http://", "https://"))
                        and isinstance(search["engines"], str) and 1 <= len(search["engines"].split(",")) <= 3
                        and all(e and e == e.strip() for e in search["engines"].split(",")), "Historical search settings required")
            for example in evaluation:
                entry = entries[example["id"]]
                execution_binding(manifest, entry)
                require(entry["expected"] == example["expected"], "Frozen group class differs from fixture")
                if example["expected"] == "positive":
                    gold = entry.get("gold_examples", [])
                    require(gold and len({item["id"] for item in gold}) == len(gold)
                            and all(item["app_id"] in entry["gold_candidate_app_ids"] and item["source_ids"]
                                    and set(item["source_ids"]) <= set(entry["source_manifest"])
                                    and item.get("example_type") in {"documented_change", "documented_approach"}
                                    and item.get("evidence_basis") in {"reported_problem", "design_goal", "documented_approach"}
                                    for item in gold),
                            "Positive input freeze requires specific gold design-example identities, types and evidence bases")
        checks = {check for entry in entries.values() for check in entry.get("required_claim_checks", [])}
        require({"planned_or_beta", "reversal_or_failure"} <= checks, "Freeze must include planned/beta and reversal/failure cases")
        require(cache is not None, "Explicit source snapshot --cache required")
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        freeze_errors.append(str(exc))
    exports, reviews = exports or {}, reviews or {}
    store = ComparisonStore(Path(cache).parent / "processed", cache) if cache else None
    base = Path(manifest_path).resolve().parent if manifest_path else Path.cwd()
    results, pending, usage_rows, latency, attempted_usage = [], [], [], [], []
    total_cards = relevant_cards = positive_hits = faithful_profiles = vague_refinements = 0
    misleading_abstentions = overclaims = 0
    for example in evaluation:
        ident = example["id"]
        # Preserve reported spend even when failure or missing review excludes quality scoring.
        envelope = exports.get(ident, {})
        for stage in ("extraction", "discovery"):
            job = envelope.get(stage) if isinstance(envelope, dict) else None
            if isinstance(job, dict):
                try:
                    attempted_usage.append({"id": ident, "state": job.get("state"), **usage(job, stage)})
                except (ValueError, TypeError, KeyError):
                    attempted_usage.append({"id": ident, "stage": stage, "state": job.get("state"), "usage_unavailable": True})
        if freeze_errors or ident not in exports or ident not in reviews:
            pending.append(ident)
            results.append({"id": ident, "status": "pending", "reason": "freeze_not_approved" if freeze_errors else "missing_export_or_human_review"})
            continue
        try:
            cards, relevant, claims, provider_usage, coverage, recall = bound_example(
                example, manifest["examples"][ident], exports[ident], reviews[ident], manifest, base, store)
            total_cards += len(cards); relevant_cards += relevant; overclaims += claims
            judgement = reviews[ident]
            if example["expected"] == "positive":
                positive_hits += relevant > 0
                faithful_profiles += judgement["faithful_searchable"] is True and judgement["profile_eligibility_correct"] is True
            elif example["expected"] == "misleading":
                misleading_abstentions += not cards and not coverage.get("attempt_failed")
            else:
                vague_refinements += judgement["requests_refinement"] is True
            usage_rows.append({"id": ident, "stages": provider_usage})
            latency.append({"id": ident, "coverage": coverage, "elapsed_seconds": sum(row["elapsed_seconds"] for row in provider_usage)})
            live = manifest["evaluation_mode"] == "mixed_retrieval_and_controlled_abstention" and example["expected"] == "positive"
            results.append({"id": ident, "status": "reviewed", "displayed": len(cards), "relevant": relevant,
                            "attempt_failed": coverage.get("attempt_failed"),
                            "provided_pool_coverage": None if live else recall, "live_candidate_recall": recall if live else None})
        except (ValueError, TypeError, KeyError, OSError, AttributeError) as exc:
            errors.append(f"{ident}: {exc}")
            pending.append(ident)
            results.append({"id": ident, "status": "invalid", "reason": str(exc)})
    precision = relevant_cards / total_cards if total_cards else None
    measured = {"C2_faithful_searchable": faithful_profiles >= 9,
                "C2_all_vague_request_refinement": vague_refinements == 5,
                "C3_positive_top_three": positive_hits >= 8,
                "C3_precision": precision is not None and precision >= .8,
                "C3_misleading_abstention": misleading_abstentions == 5,
                "C4_no_unsupported_or_outcome_overclaims": overclaims == 0}
    ready = not errors and not freeze_errors and not pending
    return {"fixture_sha256": hashlib.sha256(raw).hexdigest(), "frozen_at": fixture.get("frozen_at"),
            "evaluation_mode": manifest.get("evaluation_mode"),
            "live_candidate_recall": {row["id"]: row["live_candidate_recall"] for row in results if row.get("live_candidate_recall")},
            "errors": errors, "freeze_errors": freeze_errors,
            "status": ("passed" if all(measured.values()) else "failed") if ready else "pending",
            "gates": measured if ready else {key: "pending" for key in measured}, "counts": counts,
            "pending": pending, "reviewed": len(evaluation) - len(pending), "positive_hits": positive_hits,
            "faithful_profiles": faithful_profiles, "displayed_cases": total_cards, "relevant_cases": relevant_cards,
            "precision": precision, "vague_refinements": vague_refinements, "misleading_abstentions": misleading_abstentions,
            "unsupported_or_outcome_overclaims": overclaims, "examples": results,
            "latency_and_coverage": latency, "provider_usage": usage_rows,
            "attempted_provider_usage": attempted_usage,
            "limitations": ["C1/C5/C6 software checks and C7 live/browser acceptance are separate.",
                "Mixed mode uses ten unseeded live positive pools, five controlled misleading pools, and five extraction-only vague inputs.",
                "Controlled-only mode measures components; it cannot satisfy the mixed protocol's live-positive retrieval requirement.",
                "App recall and human-reviewed specific-design-example recall are separate from ranking; no gold is injected into live pools.",
                "Human-reviewed freeze and exact export binding mandatory; no automated semantic judgement substituted.",
                "Usage includes extraction and discovery; reruns after changes are regression checks, not held-out evidence."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, default=Path("tests/fixtures/comparison_evaluation.json"))
    parser.add_argument("--exports", type=Path, help="ID -> {extraction: job, discovery: job|null}")
    parser.add_argument("--reviews", type=Path, help="Human judgements bound to canonical export/result hashes")
    parser.add_argument("--manifest", type=Path, help="Human-approved frozen local inputs and source manifests")
    parser.add_argument("--cache", type=Path, help="Comparison cache containing immutable sources/<id> snapshots")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(args.fixtures, read_json(args.exports) if args.exports else None,
                      read_json(args.reviews) if args.reviews else None, args.manifest, args.cache)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "reviewed": result["reviewed"],
                      "pending": len(result["pending"]), "fixture_sha256": result["fixture_sha256"]}))
    return 0 if result["status"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
