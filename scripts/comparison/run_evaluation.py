"""Explicit, isolated PLAN-022 evaluation; default is model-free preflight.

Run preflight, then extract once, obtain human selections, then discover once.
Mixed mode collects positive sources live, freezes the actual pool before assessment,
and supplies controlled negative pools. Failed attempts remain recorded; reruns
require a new output directory and are regression evidence, never fresh held-out data.
"""

import argparse
import json
import runpy
import time
from pathlib import Path

from unwrapathon.comparison.contracts import (
    ComparisonRequest,
    ProblemProfile,
    discovery_block,
)
from unwrapathon.comparison.jobs import ComparisonJobs
from unwrapathon.comparison.pipeline import (
    ComparisonFailure,
    ComparisonPipeline,
    OpenAIComparisonModel,
    snapshot_input,
)
from unwrapathon.comparison.search import search_identity
from unwrapathon.comparison.sources import Sources
from unwrapathon.comparison.store import ComparisonStore, digest
from unwrapathon.config import Settings, load_env
from unwrapathon.io import write_json_atomic


def preflight(fixture, manifest_path, cache):
    # Load the adjacent scorer without changing sys.path or its CLI entry point.
    audit = runpy.run_path(str(Path(__file__).parents[1] / "evaluate_comparisons.py"))
    manifest = audit["read_json"](manifest_path)
    report = audit["evaluate"](fixture, manifest_path=manifest_path, cache=cache)
    errors = report["errors"] + report["freeze_errors"]
    runtime = ComparisonPipeline(Settings(), None).identity()
    if manifest.get("pipeline_settings") != runtime:
        errors.append("Current model/prompt/extractor/limits differ from the human-approved pipeline settings")
    store = ComparisonStore(Path(cache).parent / "evaluation-jobs", cache)
    entries = []
    if not errors:
        for ident, entry in manifest["examples"].items():
            try:
                audit["require"](entry.get("preparation_status") == "ready", "Input/evidence chain is not ready")
                run_path = (Path(manifest_path).resolve().parent / entry["run_path"]).resolve()
                audit["require"](run_path.name == "run.json", "Frozen run path must name run.json")
                directory = run_path.parent
                records = (Path(manifest_path).resolve().parent / entry["records_path"]).resolve()
                audit["require"](records == directory / "records.jsonl", "Record path mismatch")
                request = ComparisonRequest(dataset=entry["dataset"], scope_kind=entry["scope_kind"],
                                            scope_id=entry["scope_id"], expected_run_hash=entry["run_hash"])
                snapshot = snapshot_input(directory, request)
                audit["require"](snapshot["input_fingerprint"] == entry["input_fingerprint"], "Frozen input differs")
                if entry.get("records_hash"):
                    audit["require"](snapshot["records_hash"] == entry["records_hash"], "Frozen records differ")
                docs = audit["controlled_pool"](entry, store)
                audit["require"](entry["expected"] == "vague" or bool(docs), "Non-vague pool is empty")
                audit["require"](not set(entry["candidate_app_ids"]) & set(snapshot["app_ids"]), "Pool includes current game")
                execution = audit["execution_binding"](manifest, entry)
                entries.append((ident, entry, directory, request, docs, execution))
            except (ValueError, KeyError, TypeError, OSError) as exc:
                errors.append(f"{ident}: {exc}")
    return audit, manifest, entries, errors


class FrozenSources:
    """Only the approved exact source documents; no queries or fetch methods."""

    def __init__(self, store, budget, documents, execution):
        self.budget, self.documents, self.execution = budget, documents, execution
        store.validate_result({"documents": [doc.model_dump() for doc in documents],
                               "source_manifest": execution["source_manifest"]})

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def collect(self, profile, refinement, current_apps):
        self.budget.check()
        if set(current_apps) & set(self.execution["candidate_app_ids"]):
            raise ValueError("Frozen pool contains the current game")
        return self.documents, {"mode": self.execution["mode"], "pool_sha256": self.execution["pool_sha256"],
            "candidate_app_ids": self.execution["candidate_app_ids"], "queries": [],
            "candidate_games": len(self.execution["candidate_app_ids"]), "document_targets": len(self.documents),
            "fetched_documents": 0, "provided_documents": len(self.documents), "omitted_sections": 0}, []


class AcquiringSources(Sources):
    """Real production collection, with an atomic immutable record before assessment."""

    def __init__(self, store, budget, pipeline):
        super().__init__(store, budget, settings=pipeline.settings, recorder=pipeline.model.recorder)
        self.pipeline = pipeline
        self.source_leads = []

    def retrieve(self, lead, *, official=None):
        document = super().retrieve(lead, official=official)
        self.source_leads.append({"source_id": document.source_id, "lead_url": lead["url"]})
        return document

    def collect(self, profile, refinement, current_apps):
        started = time.time()
        documents, coverage, diagnostics, error = [], {}, [], None
        try:
            documents, coverage, diagnostics = super().collect(profile, refinement, current_apps)
        except ComparisonFailure as exc:
            error = exc.reason
            coverage = exc.details.get("coverage", {})
            diagnostics = exc.details.get("diagnostics", [str(exc)])
            raise
        except Exception as exc:
            error = "collection_failed"
            diagnostics = [f"Collection failed ({type(exc).__name__})"]
            raise
        finally:
            # A fetch/extraction deadline can escape without coverage details after a
            # successful search. Keep the actual search provenance on failed pools too.
            coverage.update(search_provider=search_identity(self.pipeline.settings)["search_provider"],
                            provider_internal_counts_known=False,
                            search_record_sha256=[digest(record) for record in self.search_records])
            source_manifest = {doc.source_id: doc.text_hash for doc in documents}
            apps = sorted({doc.app_id for doc in documents})
            acquisition = {"schema_version": 1, "mode": "live_positive", "started_at": started, "frozen_at": time.time(),
                "manifest_sha256": self.pipeline.execution["manifest_sha256"], "input_fingerprint": profile.input_fingerprint,
                "profile_sha256": digest(profile.model_dump()), "selection_sha256": digest(self.pipeline.selection),
                "refinement": refinement, "source_manifest": source_manifest, "candidate_app_ids": apps,
                "document_order": [doc.source_id for doc in documents],
                "source_leads": [item for item in self.source_leads if item["source_id"] in source_manifest],
                "pool_sha256": digest({"sources": source_manifest, "candidate_app_ids": apps}),
                "search_records": self.search_records, "coverage": coverage.copy(), "diagnostics": diagnostics,
                "budgets": self.budget.report(), "error": error}
            sha = digest(acquisition)
            path = self.store.cache / "acquisitions" / (sha + ".json")
            if path.exists():
                if json.loads(path.read_text("utf-8")) != acquisition:
                    raise ValueError("Immutable acquisition conflict")
            else:
                # Content-addressed destination + exclusive phase marker prevent replacement;
                # atomic rename exposes a complete record before the model can see the pool.
                write_json_atomic(path, acquisition)
            self.pipeline.acquisition = acquisition
            self.pipeline.acquisition_sha256 = sha
        coverage.update(mode="live_positive", acquisition_sha256=sha, pool_sha256=acquisition["pool_sha256"],
                        candidate_app_ids=apps)
        return documents, coverage, diagnostics


class EvaluationPipeline(ComparisonPipeline):
    def __init__(self, settings, store, documents, execution, selection=None, attempt_context=None):
        self.execution, self.selection = execution, selection
        self.model_attempts, self.attempt_context = [], attempt_context or {}
        self.acquisition = self.acquisition_sha256 = self.assessment_started_at = None
        if execution["mode"] == "live_positive":
            factory = lambda source_store, budget: AcquiringSources(source_store, budget, self)
        else:
            factory = lambda source_store, budget: FrozenSources(source_store, budget, documents, execution)
        super().__init__(settings, store, sources_factory=factory,
                         model=OpenAIComparisonModel(settings, recorder=self.record_attempt))

    def record_attempt(self, value):
        value = {**value, **self.attempt_context, "execution_sha256": digest(self.execution),
                 "attempt_number": len(self.model_attempts) + 1}
        sha = digest(value)
        path = self.store.cache / "model-attempts" / (sha + ".json")
        if path.exists():
            if json.loads(path.read_text("utf-8")) != value:
                raise ValueError("Immutable model attempt conflict")
        else:
            write_json_atomic(path, value)
        self.model_attempts.append(sha)

    def discover(self, snapshot, profile, refinement, budget, progress):
        def stage(value):
            if value == "assessing":
                if self.execution["mode"] == "live_positive" and (
                    not self.acquisition or self.acquisition_sha256 != digest(self.acquisition)
                ):
                    raise ValueError("Assessment cannot precede its immutable acquisition freeze")
                self.assessment_started_at = time.time()
            progress(value)
        # The same production Budget spans collection, snapshot writing and assessment.
        return super().discover(snapshot, profile, refinement, budget, stage)

    def identity(self):
        live = self.execution["mode"] == "live_positive"
        return {**super().identity(), **(self.execution["search_settings"] if live else {}),
                **{key: self.execution[key] for key in ("mode", "manifest_sha256", "gold_pool_sha256" if live else "pool_sha256")}}


def execute(args, audit, entries):
    require = audit["require"]
    if any(execution["mode"] == "live_positive" for *_rest, execution in entries):
        load_env()
        current = search_identity(Settings())
        require(all(execution["mode"] != "live_positive" or execution["search_settings"] == current
                    for *_rest, execution in entries), "Operator search settings differ from approved input freeze")
    selections = audit["read_json"](args.selections) if args.selections else {}
    output = args.output.resolve()
    export_path = output / "exports.json"
    exports = audit["read_json"](export_path) if export_path.exists() else {}
    require(not exports if args.phase == "extract" else bool(exports),
            "Extraction must run once into a new output; discovery requires prior extraction exports")
    no_eligible = {}
    if args.phase == "discover":
        # Validate ALL human selections before any assessment can spend tokens.
        for ident, entry, _directory, _request, _docs, execution in entries:
            envelope = exports.get(ident, {})
            require(envelope.get("execution") == execution, f"{ident}: extraction pool changed")
            extraction = envelope.get("extraction", {})
            persisted = audit["read_json"](output / "jobs" / ident / extraction["dataset"] / "comparisons" / extraction["id"] / "status.json")
            require({key: value for key, value in persisted.items() if key not in {"cache_key", "replay_key"}}
                    == {key: value for key, value in extraction.items() if key not in {"stale", "cached", "historical"}},
                    f"{ident}: exported extraction differs from persisted production job")
            require(envelope.get("discovery") is None, f"{ident}: discovery already attempted")
            require(extraction.get("state") in {"needs_selection", "failed", "cancelled", "interrupted"},
                    f"{ident}: extraction is missing/incomplete")
            if entry["expected"] == "vague" or extraction["state"] != "needs_selection":
                continue
            selected = selections.get(ident, {})
            profiles = [ProblemProfile.model_validate(p) for p in extraction.get("profiles", [])]
            if selected.get("decision") == "no_eligible_profile" or not any(discovery_block(p) is None for p in profiles):
                audit["validate_no_eligible_decision"](entry, envelope, selected)
                require(audit["timestamp"](selected["reviewed_at"]) <= time.time(), f"{ident}: decision time is in the future")
                no_eligible[ident] = selected
                continue
            require(audit["human"](selected) and selected.get("confirmed") is True, f"{ident}: explicit human selection required")
            require(selected.get("profile_job_id") == extraction.get("id"), f"{ident}: extraction ID differs")
            profile = next((ProblemProfile.model_validate(p) for p in extraction.get("profiles", [])
                            if p["profile_id"] == selected.get("profile_id")), None)
            require(profile is not None and digest(profile.model_dump()) == selected.get("profile_sha256"),
                    f"{ident}: selected profile hash differs")
            require(audit["timestamp"](extraction["updated_at"]) <= audit["timestamp"](selected.get("confirmed_at")) <= time.time(),
                    f"{ident}: confirmation time differs")
            require(isinstance(selected.get("refinement"), str), f"{ident}: refinement required")
            require(discovery_block(profile) is None, f"{ident}: profile is not eligible and specific for mechanics/balance discovery")
    # Exclusive attempt marker precedes model construction: partial failures never auto-retry.
    marker = output / (args.phase + "-attempt.json")
    marker.parent.mkdir(parents=True, exist_ok=True)
    with marker.open("x", encoding="utf-8") as stream:
        json.dump({"phase": args.phase, "started_at": time.time(), "groups": [item[-1]["mode"] for item in entries]}, stream)
    for ident, entry, directory, request, docs, execution in entries:
        if ident in no_eligible:
            decision = no_eligible[ident]
            sha = digest(decision)
            path = args.cache / "profile-decisions" / (sha + ".json")
            if path.exists():
                require(audit["read_json"](path) == decision, "Immutable profile-decision conflict")
            else:
                write_json_atomic(path, decision)
            exports[ident].update(profile_decision=decision, profile_decision_sha256=sha)
            write_json_atomic(export_path, exports)
            print(json.dumps({"id": ident, "phase": "discovery", "state": "not_started", "reason": "no_eligible_profile"}))
            continue
        if args.phase == "discover" and (entry["expected"] == "vague"
                or exports[ident]["extraction"]["state"] != "needs_selection"):
            continue
        settings = Settings()
        store = ComparisonStore(output / "jobs" / ident, args.cache)
        stage = "extraction" if args.phase == "extract" else "discovery"
        pipeline = EvaluationPipeline(settings, store, docs, execution, selections.get(ident),
                                      {"evaluation_id": ident, "stage": stage, "input_fingerprint": entry["input_fingerprint"]})
        manager = ComparisonJobs(store.root, settings, cache=args.cache, directory=lambda _slug, directory=directory: directory,
                                 pipeline=pipeline)
        try:
            if args.phase == "discover":
                selected = selections[ident]
                request = request.model_copy(update={"profile_job_id": selected["profile_job_id"],
                    "profile_id": selected["profile_id"], "confirmed": True, "refinement": selected["refinement"]})
            job = manager.submit(request)
            deadline = time.monotonic() + (75 if args.phase == "extract" else 195)
            while job["state"] == "running" and time.monotonic() < deadline:
                manager.worker.join(timeout=0.2)
                job = manager.get(job["id"])
            if job["state"] == "running":
                job = manager.cancel(job["id"])
            envelope = exports.setdefault(ident, {"execution": execution, "extraction": None, "discovery": None})
            envelope[stage] = job
            envelope.setdefault("model_attempts", {})[stage] = pipeline.model_attempts
            if args.phase == "discover" and execution["mode"] == "live_positive":
                envelope.update(acquisition=pipeline.acquisition, acquisition_sha256=pipeline.acquisition_sha256,
                                assessment_started_at=pipeline.assessment_started_at)
            write_json_atomic(export_path, exports)
            print(json.dumps({"id": ident, "phase": args.phase, "state": job["state"], "budgets": job["budgets"]}))
            # A failed row remains an export; independent rows continue, never retry this one.
        finally:
            manager.close()
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, default=Path("tests/fixtures/comparison_evaluation.json"))
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--phase", choices=("preflight", "extract", "discover"), default="preflight")
    parser.add_argument("--execute", action="store_true", help="Explicitly allow model calls for the requested phase")
    parser.add_argument("--output", type=Path, help="Isolated attempt directory; required for execution")
    parser.add_argument("--selections", type=Path, help="ID -> human-confirmed profile IDs/hashes/refinement; discovery only")
    args = parser.parse_args()
    audit, manifest, entries, errors = preflight(args.fixtures, args.manifest, args.cache)
    print(json.dumps({"status": "blocked" if errors else "ready", "phase": args.phase, "errors": errors,
                      "mode": manifest.get("evaluation_mode"), "prepared": len(entries), "model_calls": 0,
                      "live_candidate_recall": "human-reviewed after live collection in mixed mode",
                      "frozen_search_responses": "acquired and frozen before assessment for live positives"}))
    if errors:
        return 2
    if args.phase == "preflight":
        return 0
    if not args.execute or args.output is None or (args.phase == "discover" and args.selections is None):
        parser.error("Execution requires --execute --output and discovery requires --selections")
    return execute(args, audit, entries)


if __name__ == "__main__":
    raise SystemExit(main())
