"""One dedicated comparison worker; no shared build/model queue or auto-resume."""

import json
import threading
import time
import uuid

from fastapi import HTTPException

from unwrapathon.comparison.contracts import (
    AUTOMATIC_SELECTION_POLICY,
    AUTOMATIC_WORKFLOW_VERSION,
    EXTRACTOR_VERSION,
    PROPOSAL_VERSION,
    SCOPE_VERSION,
    ProblemProfile,
    discovery_block,
)
from unwrapathon.comparison.pipeline import (
    Budget,
    ComparisonFailure,
    ComparisonPipeline,
    snapshot_input,
)
from unwrapathon.comparison.store import ComparisonStore, digest
from unwrapathon.config import load_env
from unwrapathon.verify.comparison import verify_profile


def _proposal_game_context(directory):
    """Optional local display metadata is exclusion context, never review evidence."""
    path = directory / "display.json"
    try:
        if path.is_symlink() or path.stat().st_size > 65536:
            return {"title": None, "display_sha256": None}
        raw = path.read_bytes()
        value = json.loads(raw)
        title = value.get("title") if isinstance(value, dict) else None
        return {"title": title.strip() if isinstance(title, str) and 0 < len(title.strip()) <= 300 else None,
                "display_sha256": digest(raw)}
    except (OSError, ValueError):
        return {"title": None, "display_sha256": None}


def _historical(job, current):
    settings = job.get("settings", {})
    return (settings.get("scope") != SCOPE_VERSION
            or settings.get("extractor") != EXTRACTOR_VERSION
            or settings.get("prompt") != current.get("prompt")
            or any(profile.get("extractor_version") != EXTRACTOR_VERSION
                   for profile in job.get("profiles", []))
            or ((job.get("kind") == "discovery" or job.get("result") is not None
                 or "discovery" in job.get("stage_budgets", {}))
                and any(settings.get(key) != value for key, value in current.items()
                        if key.startswith("search_") or key == "source_extractor")))


class ComparisonJobs:
    def __init__(self, root, settings, *, offline=False, directory=None, building=None,
                 pipeline=None, cache=None):
        if not offline:
            load_env()
        self.store = ComparisonStore(root, cache)
        self.settings, self.offline = settings, offline
        self.directory = directory or (lambda slug: self.store.root / slug)
        self.building = building or (lambda slug: False)
        self._default_pipeline = pipeline is None
        self.pipeline = pipeline or ComparisonPipeline(settings, self.store)
        self.lock = threading.RLock()
        self.jobs = {job["id"]: job for job in self.store.all_jobs()}
        self.worker, self.active, self.cancelled = None, None, None
        self.closed = False
        for job in self.jobs.values():
            if job["state"] == "running":
                job.update(state="interrupted", stage="interrupted", reason="interrupted",
                           error="Server stopped before this comparison finished", updated_at=time.time())
                self.store.save(job)

    def context(self, dataset, scope_kind, scope_id):
        try:
            directory = self.directory(dataset)
            data = (directory / "run.json").read_bytes()
            run = json.loads(data)
            available = run.get("source_type") == "steam" and (directory / "records.jsonl").is_file()
            exists = any(item.get("topic_id" if scope_kind == "topic" else "theme_id") == scope_id
                         for item in run.get("topics" if scope_kind == "topic" else "themes", []))
            available = available and exists and not self.building(dataset)
            return {"available": available, "run_hash": digest(data), "source_type": run.get("source_type"), "scope_version": SCOPE_VERSION,
                    "reason": None if available else "Comparisons require an available Steam scope with original member records"}
        except (OSError, ValueError, HTTPException):
            return {"available": False, "run_hash": None, "source_type": None,
                    "reason": "Dataset snapshot is unavailable"}

    def _stale(self, job):
        try:
            directory = self.directory(job["dataset"])
            if digest((directory / "run.json").read_bytes()) != job["run_hash"]:
                return True
            return digest((directory / "records.jsonl").read_bytes()) != job["records_hash"]
        except (OSError, ValueError, HTTPException):
            return True

    def _view(self, job, cached=False):
        # Copy prevents API serialization racing the worker's next publication.
        value = json.loads(json.dumps(job))
        value.pop("cache_key", None)
        value.pop("replay_key", None)
        value["stale"], value["cached"] = self._stale(job), cached
        value["historical"] = _historical(job, self.pipeline.identity())
        return value

    def get(self, request_id):
        with self.lock:
            job = self.jobs.get(request_id)
            if job is None:
                raise HTTPException(404, "Unknown comparison")
            if job.get("result"):
                try:
                    self.store.validate_result(job["result"])
                except (ValueError, OSError, KeyError):
                    raise HTTPException(409, "Comparison source snapshot integrity check failed") from None
            return self._view(job, job["state"] in {"completed", "needs_selection"})

    def submit(self, request):
        with self.lock:
            if self.closed:
                raise HTTPException(503, "Comparison worker is shutting down")
            if self.building(request.dataset):
                raise HTTPException(409, "Dataset is being rebuilt")
            if request.auto_compare and (request.proposal_only or request.profile_id or request.profile_job_id or request.confirmed
                                         or request.refine_profile or request.refinement):
                raise HTTPException(422, "Automatic comparison accepts one scope without a prior profile or confirmation")
            if request.proposal_only and (request.confirmed or request.refine_profile or request.refinement
                                          or not request.profile_id or not request.profile_job_id):
                raise HTTPException(422, "Proposal generation requires one saved profile without confirmation or new context")
            try:
                snapshot = snapshot_input(self.directory(request.dataset), request)
            except ComparisonFailure as exc:
                raise HTTPException(409 if exc.reason == "dataset_changed" else 422,
                                    {"reason": exc.reason, "message": str(exc)}) from None
            except (OSError, ValueError):
                raise HTTPException(422, "Comparison member evidence is unavailable or invalid") from None
            profile = None
            if request.profile_id or request.profile_job_id or request.confirmed or request.refine_profile:
                previous = self.jobs.get(request.profile_job_id)
                reusable_auto = previous is not None and previous.get("kind") == "automatic" and previous.get("profile_stage_completed") is True
                if previous is None or (not request.proposal_only and (
                    not request.confirmed or (previous["state"] != "needs_selection" and not reusable_auto)
                )):
                    raise HTTPException(422, "Confirm one saved profile before discovery")
                if not request.proposal_only and _historical(previous, self.pipeline.identity()):
                    raise HTTPException(409, {"reason": "historical_scope", "message": "This saved profile belongs to an earlier comparison version; extract current gameplay-design profiles before reuse or refinement."})
                if any(previous.get(key) != snapshot[key] for key in (
                    "dataset", "run_hash", "scope_kind", "scope_id", "input_fingerprint",
                )):
                    raise HTTPException(409, "Saved profile belongs to another or changed dataset scope")
                profile = next((ProblemProfile.model_validate(p) for p in previous["profiles"]
                                if p["profile_id"] == request.profile_id), None)
                if profile is None:
                    raise HTTPException(422, "Unknown saved problem profile")
                blocked = discovery_block(profile)
                if request.proposal_only and verify_profile(profile, snapshot["member_spans"]):
                    raise HTTPException(422, "Saved profile citations do not match the current member evidence")
                if request.refine_profile:
                    if blocked and blocked[0] in {"historical_scope", "technical_defect"}:
                        raise HTTPException(422, {"reason": blocked[0], "message": blocked[1]})
                    if blocked is None:
                        raise HTTPException(422, {"reason": "refinement_not_needed", "message": "Confirm this specific gameplay profile; optional developer context can accompany discovery."})
                    if not request.refinement.strip():
                        raise HTTPException(422, {"reason": "refinement_required", "message": "Describe the gameplay system and player behavior to clarify, as developer context."})
                elif blocked:
                    raise HTTPException(422, {"reason": blocked[0], "message": blocked[1]})
            identity = self.pipeline.identity()
            refinement = request.refinement if request.refine_profile else request.refinement.strip()
            inputs = {"input": snapshot["input_fingerprint"], "profile": profile.model_dump() if profile else None,
                      "refinement": refinement if profile else "", "refine_profile": request.refine_profile}
            game_context = None
            if request.auto_compare or request.proposal_only:
                game_context = _proposal_game_context(self.directory(request.dataset))
                inputs["proposal_game_context"] = game_context
            if request.auto_compare:
                inputs.update(auto_compare=True, selection_policy=AUTOMATIC_SELECTION_POLICY,
                              workflow=AUTOMATIC_WORKFLOW_VERSION, proposal_version=PROPOSAL_VERSION)
            if request.proposal_only:
                inputs.update(proposal_only=True, proposal_version=PROPOSAL_VERSION,
                              source_profile_job_id=request.profile_job_id)
            cache_identity = ({key: identity.get(key) for key in ("model", "effort")}
                              if request.proposal_only else identity)
            key = digest({**inputs, "settings": cache_identity})
            lookup_key = key
            ordered = sorted(self.jobs.values(), key=lambda j: j["created_at"], reverse=True)
            if request.auto_compare and not request.refresh and not any(j.get("cache_key") == key for j in ordered):
                # Exact pre-proposal automatic jobs stay intact; the caller may add a
                # separate proposal. A new browser must not pay to screen them again.
                legacy = {k: v for k, v in inputs.items() if k not in {"workflow", "proposal_version", "proposal_game_context"}}
                prior_proposal_key = digest({**legacy, "workflow": "automatic-complaint-proposal-v2",
                                            "proposal_version": "game-inspired-proposal-v1", "settings": identity})
                lookup_key = (prior_proposal_key if any(j.get("cache_key") == prior_proposal_key for j in ordered)
                              else digest({**legacy, "settings": identity}))
            for previous in ordered:
                # Search-provider configuration is part of exact offline cache identity.
                # Historical jobs remain readable by ID; never relabel them as current.
                if previous.get("cache_key") != lookup_key:
                    continue
                if previous["state"] == "running":
                    return self._view(previous)
                if not request.refresh and (previous["state"] in {"needs_selection", "completed"}
                                            or (request.auto_compare or request.proposal_only) and previous["state"] in {"failed", "cancelled", "interrupted"}):
                    try:
                        if previous.get("result"):
                            self.store.validate_result(previous["result"])
                        return self._view(previous, cached=True)
                    except (ValueError, OSError, KeyError):
                        raise HTTPException(409, "Cached comparison source integrity check failed; refresh explicitly") from None
            if self.offline:
                raise HTTPException(409, {"reason": "offline_cache_miss", "message": "No exact cached comparison for this input"})
            if self.worker and self.worker.is_alive():
                raise HTTPException(409, {"reason": "busy", "message": "Another comparison is running", "id": self.active})
            now = time.time()
            job = {"id": uuid.uuid4().hex, "dataset": request.dataset, "scope_kind": request.scope_kind,
                   "scope_id": request.scope_id, "run_hash": snapshot["run_hash"],
                   "records_hash": snapshot["records_hash"], "input_fingerprint": snapshot["input_fingerprint"],
                   "state": "running", "stage": "queued", "reason": None, "error": None,
                   "profiles": [profile.model_dump()] if profile and not request.refine_profile else [], "result": None,
                   "created_at": now, "updated_at": now, "cache_key": key,
                   "settings": identity,
                   "budgets": {}, "model": self.settings.openai_label_model,
                   "profile_job_id": request.profile_job_id,
                   "kind": "proposal" if request.proposal_only else "automatic" if request.auto_compare else "refinement" if request.refine_profile else "discovery" if profile else "extraction",
                   "developer_context": refinement if request.refine_profile else "",
                   "original_profile": profile.model_dump() if request.refine_profile else None}
            if request.auto_compare:
                job.update(selection_mode="automatic", selection=None, profile_stage_completed=False,
                           selection_policy=AUTOMATIC_SELECTION_POLICY, stage_budgets={},
                           automatic_workflow=AUTOMATIC_WORKFLOW_VERSION)
            if request.auto_compare or request.proposal_only:
                job.update(proposal=None, proposal_version=PROPOSAL_VERSION, proposal_game_context=game_context)
            saved_input = {**snapshot, "confirmed_profile": profile.model_dump() if profile and not request.proposal_only else None,
                           "developer_refinement": refinement}
            if game_context is not None:
                saved_input["proposal_game_context"] = game_context
            if request.proposal_only:
                source_job = self.jobs[request.profile_job_id]
                job.update(selection_mode="automatic", profile_stage_completed=True)
                saved_input.update(proposal_profile=profile.model_dump(), proposal_version=PROPOSAL_VERSION,
                    source_profile_job_id=source_job["id"], source_profile_sha256=digest(profile.model_dump()),
                    source_settings=source_job["settings"], human_confirmed=False)
            self.store.save_input(job, saved_input)
            self.store.save(job)
            self.jobs[job["id"]] = job
            self.active, self.cancelled = job["id"], threading.Event()
            self.worker = threading.Thread(target=self._run, args=(job, snapshot, None if request.refine_profile else profile, refinement, self.cancelled),
                                           daemon=True, name="steam-comparison")
            self.worker.start()
            return self._view(job)

    def _run(self, job, snapshot, profile, refinement, cancelled):
        proposal_only = job.get("kind") == "proposal"
        budget = Budget(cancelled, 60 if proposal_only or profile is None else 180,
                        model_limit=1 if proposal_only else 3 if profile else 2)
        automatic = job.get("kind") == "automatic"
        started = time.monotonic()
        phase = "extraction" if profile is None else "discovery"
        completed_budgets = {}

        def report():
            current = budget.report()
            if not automatic:
                return current
            stages = {**completed_budgets, phase: current}
            job["stage_budgets"] = stages
            return {**{key: sum(stage[key] for stage in stages.values()) for key in budget.counts},
                    "elapsed_seconds": round(time.monotonic() - started, 3)}

        def check_current():
            budget.check()
            if job["state"] != "running":
                raise ComparisonFailure("cancelled", "Comparison cancelled")
            if automatic and time.monotonic() - started >= 240:
                raise ComparisonFailure("budget_exhausted", "Comparison overall deadline reached")
            if self._stale(job) or self.building(job["dataset"]):
                raise ComparisonFailure("dataset_changed", "Dataset changed during comparison; start again")

        def record_attempt(value):
            try:
                with self.lock:
                    sha = self.store.model_attempt(job, value, len(job.get("diagnostic_attempts", [])) + 1)
                    job.setdefault("diagnostic_attempts", []).append(sha)
                    job.update(updated_at=time.time(), budgets=report())
                    self.store.save(job)
            except (OSError, ValueError, TypeError):
                raise ComparisonFailure("diagnostic_unavailable", "Could not persist comparison model diagnostics") from None

        model = self.pipeline.model
        previous_recorder = getattr(model, "recorder", None)
        recording = self._default_pipeline and previous_recorder is None
        if recording:
            model.recorder = record_attempt

        def progress(stage):
            with self.lock:
                check_current()
                job.update(stage=stage, updated_at=time.time(), budgets=report())
                self.store.save(job)

        try:
            if proposal_only:
                progress("proposing_solution")
                proposal = self.pipeline.propose(profile, budget, current_app_ids=snapshot["app_ids"],
                                                current_game_name=job.get("proposal_game_context", {}).get("title") or "")
                with self.lock:
                    check_current()
                    self.store._immutable(self.store.directory(job["dataset"], job["id"]) / "proposal.json",
                                          json.dumps(proposal.model_dump(), ensure_ascii=False).encode())
                output = {"proposal": proposal.model_dump(), "state": "completed", "reason": None}
            elif profile is None:
                progress("extracting_problem")
                proposals = {}
                if job.get("kind") == "refinement":
                    profiles = self.pipeline.extract(snapshot, budget, developer_context=job["developer_context"],
                                                     original_profile=ProblemProfile.model_validate(job["original_profile"]))
                elif automatic:
                    profiles = self.pipeline.extract(snapshot, budget, proposals=proposals,
                        current_game_name=job.get("proposal_game_context", {}).get("title") or "")
                else:
                    profiles = self.pipeline.extract(snapshot, budget)
                reason = None
                if not profiles:
                    reason = "insufficient_detail"
                elif not any(discovery_block(p) is None for p in profiles):
                    reason = ("technical_defect" if all(p.eligibility == "technical_defect" for p in profiles)
                              else "insufficient_detail" if any(p.eligibility == "mechanics_balance" for p in profiles)
                              else "eligibility_unclear")
                output = {"profiles": [p.model_dump() for p in profiles], "state": "needs_selection",
                          "reason": reason}
                if automatic:
                    # Publish exact machine-selected evidence before any discovery call.
                    with self.lock:
                        check_current()
                        eligible = sorted((p for p in profiles if discovery_block(p) is None),
                                          key=lambda p: (-p.support_count, p.profile_id))
                        profile = eligible[0] if eligible else None
                        proposal = proposals.get(profile.profile_id) if profile else None
                        if profile is not None and proposal is None:
                            raise ComparisonFailure("invalid_proposal", "The eligible issue has no game-inspired proposal")
                        selection = None if profile is None else {
                            "mode": "automatic", "profile_id": profile.profile_id,
                            "profile_sha256": digest(profile.model_dump()),
                            "policy": AUTOMATIC_SELECTION_POLICY, "human_confirmed": False,
                        }
                        captured = {"input_fingerprint": snapshot["input_fingerprint"],
                                    "profiles": output["profiles"], "selection": selection,
                                    "proposal": proposal.model_dump() if proposal else None}
                        self.store._immutable(self.store.directory(job["dataset"], job["id"]) / "selection.json",
                                              json.dumps(captured, ensure_ascii=False).encode())
                        job.update(profiles=output["profiles"], selection=selection,
                                   proposal=captured["proposal"],
                                   profile_stage_completed=True, stage="selecting_problem",
                                   updated_at=time.time(), budgets=report())
                        self.store.save(job)
                        completed_budgets["extraction"] = budget.report()
                        if profile is not None:
                            # Independent caps, with a shared total deadline and cancellation event.
                            budget = Budget(cancelled, min(180, 240 - (time.monotonic() - started)), model_limit=3)
                            phase = "discovery"
                            check_current()
                        else:
                            output.update(state="completed", reason=reason if profiles else "no_supported_problem")
            if profile is not None and not proposal_only:
                result = self.pipeline.discover(snapshot, profile, refinement, budget, progress)
                output = {"result": result.model_dump(), "state": "completed",
                          "reason": result.status if result.status != "completed" else None}
            budget.check()
            with self.lock:
                # Check cancellation, deadline, and evidence generation immediately before publication.
                check_current()
                if job["state"] != "running":
                    return
                if self._stale(job) or self.building(job["dataset"]):
                    raise ComparisonFailure("dataset_changed", "Dataset changed during comparison; start again")
                job.update(**output, stage=output["state"], updated_at=time.time(), budgets=report(),
                           model=self.pipeline.model.model)
                self.store.save(job)
        except ComparisonFailure as exc:
            with self.lock:
                if job["state"] == "running":
                    job.update(state="cancelled" if exc.reason == "cancelled" else "failed",
                               stage=exc.reason, reason=exc.reason, error=str(exc), updated_at=time.time(),
                               budgets=report())
                    job.update({key: value for key, value in exc.details.items() if key in {"coverage", "diagnostics"}})
                    self.store.save(job)
        except Exception as exc:  # noqa: BLE001 -- persist worker failure without exposing SDK payloads.
            with self.lock:
                if job["state"] == "running":
                    job.update(state="failed", stage="failed", reason="comparison_failed",
                               error=f"Comparison failed ({type(exc).__name__})", updated_at=time.time(),
                               budgets=report())
                    self.store.save(job)
        finally:
            if automatic or proposal_only:
                # A cancellation may arrive while a paid request is in flight. Keep its
                # eventual usage without changing the already terminal cancellation state.
                with self.lock:
                    job.update(budgets=report())
                    self.store.save(job)
            if recording:
                model.recorder = previous_recorder

    def cancel(self, request_id):
        with self.lock:
            job = self.jobs.get(request_id)
            if job is None:
                raise HTTPException(404, "Unknown comparison")
            if job["state"] == "running":
                if request_id == self.active and self.cancelled:
                    self.cancelled.set()
                job.update(state="cancelled", stage="cancelled", reason="cancelled", updated_at=time.time())
                self.store.save(job)
            return self._view(job)

    def close(self):
        with self.lock:
            self.closed = True
            if self.cancelled:
                self.cancelled.set()
            if self.active and self.jobs[self.active]["state"] == "running":
                job = self.jobs[self.active]
                job.update(state="interrupted", stage="interrupted", reason="interrupted", updated_at=time.time())
                self.store.save(job)
            worker = self.worker
        if worker:
            worker.join(timeout=5)
