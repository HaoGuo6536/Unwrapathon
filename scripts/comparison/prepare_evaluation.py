"""Prepare authentic, hand-selected PLAN-022 inputs and a proposed human-review packet.

Read-only corpus access; no network/model call, clustering, source collection or scoring.
The original frozen scaffold is unchanged. Missing matches stay explicit gaps.
"""

import argparse
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from unwrapathon.comparison.contracts import ComparisonRequest, ExternalDocument
from unwrapathon.comparison.pipeline import ComparisonPipeline, snapshot_input
from unwrapathon.comparison.search import search_identity
from unwrapathon.comparison.store import ComparisonStore, digest
from unwrapathon.config import Settings
from unwrapathon.contracts import RawItem, TrustBreakdown
from unwrapathon.ingest.ingest import ingest
from unwrapathon.ingest.normalise import normalise
from unwrapathon.ingest.segment import segment
from unwrapathon.io import _write_atomic, write_json_atomic, write_jsonl_atomic
from unwrapathon.report.run_artifact import (
    Counts,
    RunArtifact,
    RunMeta,
    RunRecord,
    RunTheme,
    Timings,
)

ROOT = Path(__file__).resolve().parents[2]

# Corpus IDs and exact excerpts were inspected by the assistant before any evaluation.
# These are proposed evaluation inputs, never runtime search seeds or human labels.
SELECTIONS = {
    "eval-01": ("steam:105600:237224344", "ive made 5 saves and i cant see anything, plus why are the enemies invisible.",
                "A specific invisible-enemy rendering report replaces the account-playtime analogy. TF2 documents invisible player models under dx8; local graphics backend and the invisibility cause are unknown. The candidate is a rendering intervention, not proof that the same renderer bug occurs locally."),
    "eval-02": ("steam:1091500:238417988", "Was enjoying it until an update made it not able to launch. Using Fedora linux without any mods.",
                "Specific Fedora/Linux launch regression without mods. A production-captured published Portal 2 note explicitly acknowledges and fixes failure to launch on Linux. Distribution, dependency versions and the local root cause remain unknown; this does not establish that both games share a fix."),
    "eval-03": ("steam:105600:237776224", "some crashes relating to fullscreening, switching which tabs are open while terraria is fullscreened.",
                "Linux/fullscreen context is explicit locally. L4D2 documents a Linux compatibility crash without specifying fullscreen; that mechanism remains unknown."),
    "eval-04": ("steam:1091500:238304794", "Even if I roll back the savegames are corrupted and the game will not start, with or without the MODS's",
                "A specific update/rollback corrupted-save loading failure replaces the generic FPS analogy. The original RimWorld compatibility promise was abandoned because it did not acknowledge a candidate problem. A production-captured Hello Games note acknowledges corrupted saves and a loading fix. Its 2016 PS4 context differs from this PC report; the local corruption cause and whether the same repair applies remain unknown."),
    "eval-05": ("steam:105600:237438457", "after 7 hours, I took a break and my progress was gone and I had nothing. I don't know if that happened because of the update or what",
                "A genuine saved-progress-loss report replaces the absent terrain-duplication mechanism. The player explicitly does not know whether an update caused it. Valheim documents lost item levels/variants during save-format conversion, a fix for future conversions, and backup-based workarounds. Full progress loss versus item-metadata loss, and unknown local conversion behavior, remain material differences."),
    "eval-06": ("steam:1091500:238324691", "Every major update, we mod users are forced to wait a week or more for mod devs to reverse engineer the changes manually to update their mods so that we can play, otherwise our saves put us in an invalid game state.",
                "A concrete mod/update invalid-save complaint replaces the absent inserter deadlock. Factorio documents a save-load crash when Space Age prototypes were removed but its flags remained. Both concern persisted game state becoming incompatible with changed game/mod content; the local invalid-state symptom and exact schema/prototype cause are not independently confirmed."),
    "eval-07": ("steam:1245620:237515915", "Keyboard and mouse suffer from annoying input lag, especially with camera movement and dodge timing.",
                "A concrete keyboard/mouse dodge-input latency report replaces the generic gun-balance analogy, which was abandoned as unsupported. The Witcher 3 note explicitly fixes unintentionally delayed dodging. Input device, platform and engine cause are unknown in the candidate; the local reviewer reports that switching to a gamepad helped, which is context rather than proof that the candidate fix applies. The unrelated DBD reversal is moved to the eval-11 controlled negative pool."),
    "eval-08": ("steam:578080:235075072", "there is no match making system, meaning brand new players and going against people with 10k hours in the game.",
                "Reported skill mismatch, not a queue-duration complaint. Apex intentionally increases queue time to tighten high-tier skill bands; PUBG rank mode and skill metrics are unknown. This corrects the scaffold's misleading queue-time phrasing as a proposed amendment."),
    "eval-09": ("steam:1091500:238313962", "Tried it multiple times across a year, low fps, constant stutters. And with this new update, I found a memory leak.",
                "The reviewer reports a memory leak and stutters; no measurement proves that diagnosis. Satisfactory explicitly fixes Drone-related leaks. The leaking subsystem is unknown locally, so the application must be a diagnostic experiment."),
    "eval-10": ("steam:105600:236464235", "Combat feels clunky, and navigating the dense crafting menus with a gamepad is a chore.",
                "Steam Deck/controller navigation context appears in the same review. Subnautica changes dead zones, virtual keyboard and controller UX; no local evidence identifies dead zones as the cause."),
    "eval-11": ("steam:578080:234555427", "It won't start because the anti-cheat doesn't recognize it.",
                "A Linux/Proton anti-cheat launch report. No Man's Sky iOS launch and DBD's combat-ability curve reversal do not address this mechanism. Both are supplied as a controlled irrelevant pool, not a claim that no relevant fix exists on the live web. The DBD note's pre-reversal performance claim must not be promoted to an outcome of its reversal; human judgment remains pending."),
    "eval-12": ("steam:1174180:236872000", "Seems like a lot of UI lag and audio crackles often.",
                "Audio crackles/UI lag are specific symptoms; a Warframe soundtrack release shares audio vocabulary but supplies no corrective intervention."),
    "eval-13": ("steam:1086940:235836724", "Constant desyncs and crashes during several phases of the game also ruined the experience.",
                "The authentic review describes a four-player co-op campaign. Announcing co-op in a Slay the Spire sequel is not evidence of fixing this networking/stability problem."),
    "eval-14": ("steam:1245620:237266533", "This game does not support widescreen resolution and is limited to 60!!! FPS.",
                "Concrete display limitations; Monster Hunter Rise sales-milestone art/promotion documents no display intervention."),
    "eval-15": ("steam:730:238127053", "this baby chicken make sound every time i  leave any game",
                "The player reports a repeating chicken sound when leaving a match. DRG seasonal cosmetic/bonus content does not document an audio or transition fix."),
    "eval-16": ("steam:1174180:236938222", "More bugs than a cheap motel bed.",
                "Authentic broad complaint with no symptom or mechanic. Proposed vague input replaces the synthetic PUBG sentence."),
    "eval-17": ("steam:1091500:238184525", "Still way too many bugs, and feels extremely unoptimized.",
                "Authentic broad bugs/optimization complaint; no specific failure, configuration or mechanic."),
    "eval-18": ("steam:271590:235706260", "how is your game this old and this buggy",
                "Authentic broad bug complaint. The review does not report an update regression, so that scaffold context is removed."),
    "eval-19": ("steam:1091500:238474463", "still a tiny bit buggy but games amazing",
                "Mixed praise and unspecific bug complaint. Do not invent a performance symptom."),
    "eval-20": ("steam:570:237284477", "trash game , learn how to balance team first",
                "Authentic broad team-balance complaint; no mechanism, observed mismatch or proposed fix. No candidate source is needed before refinement."),
}

# Exact source text, copied only after inspection. Roles are assistant proposals.
# 'context' is review-packet context, not a production SourceCitation role.
SOURCE_QUOTES = {
    "eval-01": [("candidate_problem", "Fixed player models being invisible in dx8"), ("intervention", "Fixed player models being invisible in dx8")],
    "eval-02": [("candidate_problem", "Fixed failing to launch on Linux."), ("intervention", "Fixed failing to launch on Linux.")],
    "eval-03": [("candidate_problem", "Fixed a compatibility issue that was causing a crash on Linux clients."), ("intervention", "Fixed a compatibility issue that was causing a crash on Linux clients.")],
    "eval-04": [("candidate_problem", "Some players have corrupted save files"),
                ("intervention", "we’ve been working with them to still load saves even if they are corrupted"),
                ("context", "This fix has allowed many players to still load their save even if they have become corrupt.")],
    "eval-05": [("candidate_problem", "the previous fix to where items on item stands or armour stands would lose their levels and variants."),
                ("intervention", "This was fixed in Patch 1.0.12, so any world converted from now on will convert correctly."),
                ("context", "This was due to the updated save format introduced in 1.0, and sadly this data is lost in the conversion and the issue was not found during our testing of this update."),
                ("intervention", "Revert your world from the backup which was made when you first loaded the new save format. Note: All world progress & changes you have made in the world will be lost with this method.")],
    "eval-06": [("candidate_problem", "Fixed a crash when loading space-age save files with space-age prototypes removed but space-age flags enabled."),
                ("intervention", "Fixed a crash when loading space-age save files with space-age prototypes removed but space-age flags enabled.")],
    "eval-07": [("candidate_problem", "Fixed an issue where dodging could have an unintentionally delayed response."),
                ("intervention", "Fixed an issue where dodging could have an unintentionally delayed response.")],
    "eval-08": [("candidate_problem", "less spill over of high rank players into mid-rank matches"),
                ("intervention", "We have activated a matchmaking test that increases maximum queue times for Plat+ players on all platforms, in all regions."),
                ("context", "This test will run until the end of the season, or until we have enough data.")],
    "eval-09": [("candidate_problem", "Fixed memory leak due to multiple issues related to Drones"), ("intervention", "Fixed memory leak due to multiple issues related to Drones")],
    "eval-10": [("candidate_problem", "Fixed wrong controller stick dead zones handling (now should be easier to aim using controller)"),
                ("intervention", "Fixed wrong controller stick dead zones handling (now should be easier to aim using controller)"),
                ("context", "Refactoring, other fixes and UX improvements (mostly related to controllers)")],
    "eval-11": [("context", "The Judgment's performance skyrocketed following HF2."),
                ("intervention", "Reverted the Divine Light curve window while Zealous to 0.6s (was 0.8s)"),
                ("context", "We are reverting the changes to Divine Light in order to better evaluate Its performance over a longer period of time.")],
}

CAPTURE_SUPPLEMENTS = {
    "eval-02": ROOT / "data/cache/comparison/diagnostics/2026-10-24-portal2-production-retrieve.json",
}

SOURCE_CASE_REASSIGNMENTS = {"eval-07": ["eval-19"], "eval-11": ["eval-11", "eval-07"]}
GOLD_GAME_AMENDMENTS = {"eval-04": [275850], "eval-07": [292030]}
REVIEW_SUMMARY = {
    "eval-01": ("Enemies reported invisible", "DX8/renderer unknown locally"),
    "eval-02": ("Fedora/Linux launch fails after update", "Distribution/dependency cause unknown"),
    "eval-03": ("Linux fullscreen/tab-switch crashes", "Fullscreen-specific versus unspecified compatibility"),
    "eval-04": ("Corrupted saves do not load after update/rollback", "2016 PS4 versus current PC; corruption cause unknown"),
    "eval-05": ("Saved progress disappears", "Full progress versus item levels; update cause unknown"),
    "eval-06": ("Mod/update changes leave saves invalid", "Invalid game state versus removed-prototype load crash"),
    "eval-07": ("Keyboard/mouse dodge input lag", "Device/engine cause unknown; same delayed action"),
    "eval-08": ("New players face highly experienced opponents", "Rank mode/metrics unknown; candidate increases queue time"),
    "eval-09": ("Stutters and reported memory leak", "Self-diagnosed leak versus specific Drone leak"),
    "eval-10": ("Controller menus and combat feel clunky", "General UX versus several controller fixes"),
    "eval-11": ("Linux/Proton anti-cheat prevents launch", "iOS launch and combat reversal do not address anti-cheat"),
    "eval-12": ("UI lag and audio crackles", "Soundtrack content is not an audio fix"),
    "eval-13": ("Four-player co-op desyncs/crashes", "Co-op announcement is not a network/stability fix"),
    "eval-14": ("Widescreen unavailable; 60 FPS limit", "Milestone promotion does not change display support"),
    "eval-15": ("Chicken sound repeats when leaving a match", "Cosmetic content is not an audio/transition fix"),
    "eval-16": ("Unspecified bugs", "No symptom/mechanism"),
    "eval-17": ("Unspecified bugs and optimization", "No specific failure or configuration"),
    "eval-18": ("Old game called buggy", "No update/regression evidence"),
    "eval-19": ("Mixed praise and unspecific bugs", "No performance mechanism"),
    "eval-20": ("Broad team-balance complaint", "No concrete mismatch or mechanic"),
}

CONTEXT_EXCERPTS = {
    "eval-10": ["However, after trying to play it on the Steam Deck, I found myself more frustrated than entertained."],
    "eval-13": ["during our 4-player co-op playthrough."],
}


def prepare_scope(database, output, ident, corpus_id, quote):
    row = database.execute("SELECT payload,language,source,product FROM reviews WHERE id=?", (corpus_id,)).fetchone()
    if row is None or row[1:3] != ("en", "steam"):
        raise ValueError(f"Authentic English Steam row unavailable: {corpus_id}")
    raw = RawItem.model_validate_json(row[0])
    if quote not in raw.text:
        raise ValueError(f"Proposed local quote is not verbatim: {ident}")
    records = ingest([raw]).records
    if len(records) != 1:
        raise ValueError(f"Input did not survive normal ingestion: {ident}")
    record = records[0]
    record.timestamp_ingested = raw.metadata["fetched_at"]
    record.blocks = segment(record, Settings())
    bounds = []
    for excerpt in [quote, *CONTEXT_EXCERPTS.get(ident, [])]:
        if excerpt not in raw.text:
            raise ValueError(f"Declared context is not verbatim: {ident}")
        start = record.content.index(normalise(excerpt))
        bounds.append((start, start + len(normalise(excerpt))))
    # Own all original blocks intersecting this declared excerpt; preserve exact offsets.
    selected = [b for b in record.blocks if any(b.char_start < end and b.char_end > start for start, end in bounds)]
    scope = "hand_selected_" + ident.replace("-", "_")
    for block in selected:
        block.theme_id = scope
    selection_hash = digest({"corpus_id": corpus_id, "quote": quote,
                             "context": CONTEXT_EXCERPTS.get(ident, [])})[:8]
    slug = "steam_" + row[3] + "_" + ident.replace("-", "_") + "_" + selection_hash
    directory = output / "processed" / slug
    trust = TrustBreakdown(**dict.fromkeys(("source_reliability", "temporal_freshness", "corroboration",
        "citation_quality", "internal_consistency", "provenance_integrity", "total"), 0))
    theme = RunTheme(theme_id=scope, member_record_ids=[record.record_id],
        member_block_ids=[b.block_id for b in selected], record_count=1, trust=trust)
    meta = RunMeta(commit="proposed-evaluation-input", commit_dirty=None, embedding_model=None,
        round0_path=None, hdbscan_impl=None, gate_source=None, label_models_served=[], bucket_seconds=None,
        bucket_origin=None, latest_bucket=None, counts=Counts(raw_items=1, records=1, exact_duplicates=0,
            near_duplicates=0, blocks=len(record.blocks), noise_blocks=len(record.blocks)-len(selected), themes=1),
        timings_s=Timings(), fallbacks=["Hand-selected authentic review/member-block scope; no clustering or model call."],
        trust_label="Not computed for proposed evaluation scope", trust_formulas={}, trust_weights={})
    run = RunArtifact(dataset=slug, source_type="steam", generated_at=datetime.fromtimestamp(raw.metadata["fetched_at"], UTC),
        meta=meta, themes=[theme], records={record.record_id: RunRecord(source_type="steam", source_uri=record.source_uri,
            content_raw=record.content_raw, timestamp_source=record.timestamp_source)})
    write_jsonl_atomic(directory / "records.jsonl", records)
    write_json_atomic(directory / "run.json", run)
    write_json_atomic(directory / "dataset.json", {"dataset": slug, "source_type": "steam", "language": "english",
        "preparation": "assistant hand-selected evaluation proposal; human review pending"})
    ComparisonStore._immutable(directory / "raw_payload.json", row[0].encode())
    request = ComparisonRequest(dataset=slug, scope_kind="theme", scope_id=scope,
                                expected_run_hash=digest((directory / "run.json").read_bytes()))
    snapshot = snapshot_input(directory, request)
    write_json_atomic(directory / "comparison_input.json", snapshot)
    raw_start = raw.text.index(quote)
    return {"dataset": slug, "scope_kind": "theme", "scope_id": scope, "run_hash": snapshot["run_hash"],
        "input_fingerprint": snapshot["input_fingerprint"], "run_path": str((directory / "run.json").resolve()),
        "records_path": str((directory / "records.jsonl").resolve()), "records_hash": snapshot["records_hash"],
        "current_app_id": int(row[3]), "corpus_id": corpus_id, "raw_payload_sha256": digest(row[0].encode()),
        "record_id": record.record_id, "source_uri": record.source_uri, "proposed_local_quote": quote,
        "proposed_local_quote_span": {"start": raw_start, "end": raw_start + len(quote),
            "text_hash": digest(raw.text.encode()), "quote_sha256": digest(quote.encode())},
        "member_spans": snapshot["member_spans"], "sample_coverage": snapshot["coverage"],
        "support_count": 1, "single_report": True}


def execution_commands(payload, output):
    """Prepare commands only; extraction and discovery remain separate human gates."""
    manifest = str((output / "approved_manifest.json").resolve())
    cache = payload["comparison_cache"]
    attempt = "<NEW_ISOLATED_ATTEMPT_DIRECTORY>"
    common = [".venv/Scripts/python.exe", "scripts/comparison/run_evaluation.py",
              "--fixtures", payload["fixture_path"], "--manifest", manifest, "--cache", cache]
    specific = [ident for ident, row in payload["examples"].items() if row["expected"] != "vague"]
    return {"schema_version": 1, "status": "blocked_until_human_input_and_chain_freeze",
        "mode": payload["evaluation_mode"], "executed": False, "model_calls": 0,
        "runtime_environment": {},
        "search_settings": payload["search_settings"],
        "proposal_path": str((output / "proposed_manifest.json").resolve()),
        "approval_steps": [
            "Resolve all explicit source/mechanism gaps; human reviews every local input and exact candidate source chain.",
            "Save approved_manifest.json separately. Mark accepted rows ready, set frozen_at and evaluation_ready only after review.",
            "Set human freeze_approval reviewer/time/booleans and manifest_sha256=digest(manifest excluding freeze_approval). Do not modify the signed inputs/settings afterward.",
            "Run model-free preflight. Its success establishes only complete approved inputs/reference evidence/settings, not semantic quality or live retrieval success.",
            "Explicitly run extraction once into a new attempt directory. Human confirms one faithful profile for each specific row; retain all failures.",
            "Vague rows stop after extraction. Never add refinement to make vague input answerable for its score.",
            "Save human_selections.json separately, then explicitly run discovery once: positive rows acquire real unseeded evidence and freeze acquisition before assessment; negative rows use only their controlled pool. Do not retry failed rows for a better answer.",
            "Human post-run review binds exact exports/acquisitions/result hashes, audits each gold intervention against retrieved source IDs, and supplies required planned/reversal judgments. Then score.",
        ],
        "commands": {"preflight": common + ["--phase", "preflight"],
            "extract_requires_explicit_execute": common + ["--phase", "extract", "--execute", "--output", attempt],
            "discover_requires_human_selections": common + ["--phase", "discover", "--execute", "--output", attempt,
                                                          "--selections", "<HUMAN_SELECTIONS_JSON>"],
            "score_after_human_review": [".venv/Scripts/python.exe", "scripts/evaluate_comparisons.py",
                "--fixtures", payload["fixture_path"], "--manifest", manifest, "--cache", cache,
                "--exports", "<ATTEMPT_EXPORTS_JSON>", "--reviews", "<HUMAN_POST_RUN_REVIEWS_JSON>",
                "--output", "<NEW_SCORE_JSON>"]},
        "specific_rows_requiring_profile_confirmation": specific,
        "vague_rows_stop_after_extraction": [ident for ident in payload["examples"] if ident not in specific],
        "human_selection_shape": {"reviewer_kind": "human", "reviewer": None, "confirmed": False,
            "confirmed_at": None, "profile_job_id": None, "profile_id": None, "profile_sha256": None, "refinement": ""},
        "post_run_review_shape": {"reviewer_kind": "human", "reviewer": None, "reviewed_at": None,
            "export_sha256": None, "extraction_sha256": None, "result_sha256": None,
            "faithful_searchable": None, "requests_refinement": None, "evidence_chain_reviewed": False,
            "selection": "<copy the actual human confirmation record for a specific row>",
            "cases": {}, "candidate_recall": {"reviewed": False,
                "apps": {"found": None, "total": None, "notes": ""},
                "interventions": {"<each approved gold_interventions id>": {"reviewed": False, "source_ids": [], "notes": ""}}},
            "claim_checks": {"<each required_claim_checks tag>": {"reviewed": False, "claims_appropriate": None, "notes": ""}}},
        "limitations": ["No positive search responses exist during preparation; they must be captured from the actual future acquisitions.",
            "Only controlled negative rows receive injected source pools. Positive gold documents and app IDs are never retrieval seeds.",
            "The acquisition freeze and post-run human audit distinguish specific-intervention recall, app-level recall and selection relevance.",
            "No model phase or scoring command was executed by preparation."]}


def prepare(corpus, fixture, source_manifest, output, prior_manifest=None, source_supplement=None):
    fixture_raw = fixture.read_bytes()
    frozen = json.loads(fixture_raw)
    development_games = {app for row in frozen["development"] for app in row.get("candidate_games", [])}
    evaluation_games = {app for row in frozen["evaluation"] for app in row.get("candidate_games", [])}
    if development_games & evaluation_games:
        raise ValueError("Development and evaluation candidate game sets overlap")
    source_data = json.loads(source_manifest.read_text("utf-8"))
    source_additions = json.loads(source_supplement.read_text("utf-8")) if source_supplement and source_supplement.exists() else {}
    prior = output / "proposed_manifest.json"
    previous = read_prior = None
    if prior_manifest and prior_manifest.exists():
        if output.resolve() == prior_manifest.parent.resolve():
            raise ValueError("A new proposal must use a new output directory; original artifacts stay unchanged")
        previous = {"path": str(prior_manifest.resolve()), "sha256": digest(prior_manifest.read_bytes())}
        read_prior = json.loads(prior_manifest.read_text("utf-8"))
    if prior.exists() and json.loads(prior.read_text("utf-8")).get("freeze_approval", {}).get("inputs_approved"):
        raise ValueError("Do not overwrite human-approved input material; use a new output folder")
    if prior.exists():
        version = output / "versions" / digest(prior.read_bytes())
        for name in ("proposed_manifest.json", "review_packet.md", "execution_commands.json"):
            existing = output / name
            archived = version / name
            if existing.exists() and not archived.exists():
                _write_atomic(archived, [existing.read_text("utf-8")])
    examples = {}
    supplements = []
    store = ComparisonStore(output / "processed", output / "cache/comparison")
    with sqlite3.connect(f"{corpus.resolve().as_uri()}?mode=ro", uri=True) as database:
        for item in frozen["evaluation"]:
            ident = item["id"]
            corpus_id, quote, rationale = SELECTIONS[ident]
            entry = {"expected": item["expected"], "preparation_status": "needs_human_review",
                "group": {"positive": "live_positive", "misleading": "controlled_misleading", "vague": "vague_extraction"}[item["expected"]],
                "original_scaffold_problem": item["problem"], "selection_rationale_and_mismatches": rationale,
                "gold_candidate_app_ids": GOLD_GAME_AMENDMENTS.get(ident, item["candidate_games"]) if item["expected"] == "positive" else [],
                "profile_id": None, "profile_job_id": None, "profile_sha256": None, "refinement": "",
                "source_manifest": {}, "proposed_source_quotes": [], "required_claim_checks": [],
                "human_evidence_chain_review": "pending", "outcome_recommendation": "unknown"}
            if corpus_id:
                entry.update(prepare_scope(database, output, ident, corpus_id, quote))
                if entry["current_app_id"] in entry["gold_candidate_app_ids"]:
                    raise ValueError(f"Candidate and local game overlap: {ident}")
            else:
                entry.update(preparation_status="unfillable_local_mechanism", dataset=None, scope_kind="theme", scope_id=None,
                             run_hash=None, input_fingerprint=None, run_path=None, records_path=None)
            if ident == "eval-08":
                entry["required_claim_checks"] = ["planned_or_beta"]
            if ident == "eval-11":
                entry["required_claim_checks"] = ["reversal_or_failure"]
            documents = []
            references = [ref for source_case in SOURCE_CASE_REASSIGNMENTS.get(ident, [ident])
                          for ref in source_data["cases"].get(source_case, {}).get("snapshot_refs", [])]
            replacement = next((addition for addition in source_additions.get("evaluation_supplements", [])
                                if addition["case_id"] == ident), None)
            if replacement:
                references = [replacement["source_ref"]]
            if item["expected"] == "vague":
                references = []
            diagnostic_path = CAPTURE_SUPPLEMENTS.get(ident)
            if diagnostic_path and diagnostic_path.exists():
                diagnostic = json.loads(diagnostic_path.read_text("utf-8"))
                references.append("sources/" + diagnostic["source_id"])
                supplements.append({"case_id": ident, "path": str(diagnostic_path.resolve()),
                    "sha256": digest(diagnostic_path.read_bytes()), "source_id": diagnostic["source_id"],
                    "raw_sha256": diagnostic["raw_sha256"], "text_sha256": diagnostic["text_sha256"]})
            for reference in dict.fromkeys(references):
                path = source_manifest.parent.parent / reference / "document.json"
                document = json.loads(path.read_text("utf-8"))
                if (diagnostic_path and diagnostic_path.exists() and document["source_id"] == diagnostic["source_id"]
                        and (document["raw_hash"] != diagnostic["raw_sha256"]
                             or document["text_hash"] != diagnostic["text_sha256"])):
                    raise ValueError(f"Production diagnostic/source hashes disagree: {ident}")
                if (digest(document["text"].encode()) != document["text_hash"]
                        or digest((path.parent / "response.bin").read_bytes()) != document["raw_hash"]):
                    raise ValueError(f"Source text integrity failure: {ident}")
                parsed = ExternalDocument.model_validate(document)
                if parsed.app_id in development_games or parsed.app_id == entry.get("current_app_id"):
                    raise ValueError(f"Candidate app violates evaluation/current-game separation: {ident}")
                store.source(parsed, (path.parent / "response.bin").read_bytes())
                if parsed.publisher_identity_hash:
                    identity = source_manifest.parent.parent / "app-identity" / (parsed.publisher_identity_hash + ".json")
                    ComparisonStore._immutable(store.cache / "app-identity" / identity.name, identity.read_bytes())
                documents.append(document)
                entry["source_manifest"][document["source_id"]] = document["text_hash"]
                entry.setdefault("source_documents", []).append({"source_id": document["source_id"],
                    "title": document["title"], "url": document["url"], "app_id": document["app_id"],
                    "path": str(path.resolve()), "raw_hash": document["raw_hash"]})
            store.validate_result({"documents": documents, "source_manifest": entry["source_manifest"]})
            for role, text in SOURCE_QUOTES.get(ident, []):
                found = [(doc, doc["text"].find(text)) for doc in documents if text in doc["text"]]
                if not found:
                    if not documents:
                        continue
                    raise ValueError(f"Source proposal is not verbatim: {ident}/{text}")
                document, start = found[0]
                entry["proposed_source_quotes"].append({"source_id": document["source_id"],
                    "text_hash": document["text_hash"], "proposed_role": role, "start": start,
                    "end": start + len(text), "quote": text, "quote_sha256": digest(text.encode()),
                    "review_status": "assistant_proposal_not_human_label"})
            entry["candidate_app_ids"] = sorted({doc["app_id"] for doc in documents})
            entry["pool_sha256"] = digest({"sources": entry["source_manifest"],
                                          "candidate_app_ids": entry["candidate_app_ids"]})
            if item["expected"] == "positive":
                entry["gold_interventions"] = [{"id": ident + "-intervention-1", "app_id": app,
                    "source_ids": sorted({quote["source_id"] for quote in entry["proposed_source_quotes"]
                        if quote["proposed_role"] == "intervention" and any(doc["source_id"] == quote["source_id"]
                            and doc["app_id"] == app for doc in documents)})}
                    for app in entry["gold_candidate_app_ids"]]
            if not entry["source_manifest"] and item["expected"] == "positive":
                entry["preparation_status"] = "source_unavailable"
            if ident == "eval-04":
                entry["outcome_recommendation"] = "The source includes a developer loading-recovery claim, not independent measurement. Human must judge its timing and limitations; never label it a verified resolution."
            if item["expected"] == "positive" and not any(
                quote["proposed_role"] == "candidate_problem" for quote in entry["proposed_source_quotes"]
            ) and entry["source_manifest"]:
                entry["preparation_status"] = "candidate_problem_evidence_missing"
            if read_prior:
                old = read_prior["examples"][ident]
                entry["prior_row"] = {"corpus_id": old.get("corpus_id"), "input_fingerprint": old.get("input_fingerprint"),
                    "source_manifest": old.get("source_manifest", {}), "changed": old.get("corpus_id") != entry.get("corpus_id")
                        or old.get("proposed_local_quote") != entry.get("proposed_local_quote")
                        or old.get("source_manifest") != entry["source_manifest"]}
            examples[ident] = entry
    identity = ComparisonPipeline(Settings(), None).identity()
    payload = {"schema_version": 1, "proposal_version": 2, "evaluation_mode": "mixed_retrieval_and_controlled_abstention",
        "status": "proposed_needs_human_review", "frozen_at": None, "prior_proposal": previous,
        "pipeline_settings": identity,
        "search_settings": search_identity(Settings()),
        "preparation_script_sha256": digest(Path(__file__).read_bytes()),
        "comparison_cache": str(store.cache.resolve()),
        "fixture_sha256": digest(fixture_raw), "source_capture_manifest_sha256": digest(source_manifest.read_bytes()),
        "source_capture_supplements": supplements,
        "source_replacement_manifest": {"path": str(source_supplement.resolve()),
            "sha256": digest(source_supplement.read_bytes())} if source_additions else None,
        "fixture_path": str(fixture.resolve()), "source_capture_manifest_path": str(source_manifest.resolve()),
        "freeze_approval": {"reviewer_kind": "human", "reviewer": None, "approved_at": None,
                            "inputs_approved": False, "evidence_chains_approved": False, "manifest_sha256": None},
        "selection_rubric": [
            "Each local scope is one authentic English countable review. Only original member blocks intersecting the disclosed excerpt belong to that scope.",
            "Scope selection is assistant hand selection, not clustering output or an evaluated extraction result. Broad or unsupported claims are not added to the evidence.",
            "Human must accept or replace all weak/unfillable inputs and candidate chains before declaring evaluation_ready; keep 10 positives,5 misleading,5 vague and development/evaluation candidate-game separation.",
            "Model extraction occurs once after input approval. Retain all up-to-three profiles and exact input/output/usage; human confirms one faithful profile before discovery. Refined text stays developer context.",
            "For vague cases, do not refine into an answerable question to improve C2. Record whether the original profile stage requests detail, and stop before discovery.",
            "For positives/misleading cases, record the human-selected profile/refinement in a separate confirmation record before one bounded discovery. Do not seed source URLs into live retrieval.",
            "Freeze search responses, extracted documents, source hashes, model/prompt/settings and budgets. Candidate recall must compare independently approved gold games against actually fetched candidates.",
            "The user-approved mixed protocol has 10 live_positive rows with real unseeded acquisition, 5 controlled_misleading pools, and 5 vague_extraction-only rows. Original quality bars are unchanged.",
            "Positive source_manifest/pool_sha256/gold_interventions are pre-approved reference truth only. Never inject gold URLs, app IDs, source text or relevance labels into positive retrieval queries or evidence.",
            "After human profile confirmation, freeze each positive's actual acquisition/search responses and immutable source hashes before assessment. Preserve all engine failures, usage and missing gold interventions; no favorable rerun.",
            "Controlled negative pools establish abstention only for their supplied documents; they do not establish that the live web contains no relevant intervention. Vague rows receive no source pool or discovery.",
            "Pinned documents copied into this proposal's isolated cache provide integrity validation; they are not supplied to live production search, which does not scan this cache as a candidate pool.",
            "Human post-run review binds extraction/export/result hashes and judges source chain, relevance, caveats, hypothesis separation, beta and reversal claims. No assistant judgement is labelled human.",
            "Record one run and all failures. Retuning after exposure invalidates held-out status; reruns become regression evidence, not a fresh evaluation.",
        ], "examples": examples, "model_calls": 0, "network_calls": 0}
    output.mkdir(parents=True, exist_ok=True)
    write_json_atomic(prior, payload)
    write_json_atomic(output / "execution_commands.json", execution_commands(payload, output))
    lines = ["# Proposed PLAN-022 evaluation inputs — human review required", "",
             "This is a preparation packet, not an evaluation result. Original scaffold unchanged; no model/network calls by this preparation script.", "",
             f"Scaffold SHA-256: `{payload['fixture_sha256']}`", "",
             f"Version 2 proposes {sum(bool(row.get('corpus_id')) for row in examples.values())} authentic local scopes. Every label and proposed role remains human-pending; unresolved rows stay explicit below.", "",
             "The proposed protocol is 10 real unseeded positive acquisitions, 5 controlled misleading pools, and 5 vague extraction-only inputs. Existing gold sources are reference truth, never positive retrieval seeds. No search responses or positive retrieval outcomes exist yet.", "",
             "Original artifacts remain preserved. Intermediate version-2 packet revisions live under `versions/<manifest-hash>/`; changing a local selection creates a new content-addressed dataset directory.", "",
             "## Proposed runtime pin", "", "```json", json.dumps(payload["pipeline_settings"], indent=2), "```", "",
             "Search settings for the ten positives: `" + json.dumps(payload["search_settings"], sort_keys=True) + "`.", "",
             "The model-free preflight compares this exact pin before any model call. Human approval remains unset.", "",
             "[Execution commands and human-record templates](execution_commands.json) are prepared only; no execution is authorized by this file.", "",
             "## Approval workflow", ""] + [f"- {line}" for line in payload["selection_rubric"]]
    table = ["## Twenty proposed decisions", "",
             "These are proposed ground-truth choices before any model evaluation. Every row still requires human acceptance or replacement.", "",
             "| ID | Local symptom | Proposed gold / negative role | Material difference | Required decision |",
             "|---|---|---|---|---|"]
    for ident, entry in examples.items():
        symptom, difference = REVIEW_SUMMARY[ident]
        if entry["expected"] == "positive":
            role = "Live positive; gold app " + ", ".join(map(str, entry["gold_candidate_app_ids"]))
            decision = "Accept/replace specific input and gold intervention"
        elif entry["expected"] == "misleading":
            role = "Controlled non-match apps " + ", ".join(map(str, entry["candidate_app_ids"]))
            decision = "Confirm supplied pool is irrelevant"
        else:
            role = "Vague; extraction only"
            decision = "Confirm insufficient detail; do not refine for score"
        if entry["required_claim_checks"]:
            decision += "; review " + ", ".join(entry["required_claim_checks"])
        table.append(f"| {ident} | {symptom} | {role} | {difference} | {decision} |")
    table.append("")
    position = lines.index("## Proposed runtime pin")
    lines[position:position] = table
    for ident, entry in examples.items():
        lines.extend(["", f"## {ident} — proposed {entry['expected']} — {entry['preparation_status']}", "",
                      "Original scaffold: " + entry["original_scaffold_problem"], "",
                      entry["selection_rationale_and_mismatches"], ""])
        if entry.get("corpus_id"):
            lines.extend([f"Authentic corpus row: `{entry['corpus_id']}`. Current app: `{entry['current_app_id']}`; one cited report.", "",
                          "> " + entry["proposed_local_quote"].replace("\n", "\n> "), "",
                          f"Run SHA-256: `{entry['run_hash']}`; input fingerprint: `{entry['input_fingerprint']}`.", "",
                          "Exact supplied member spans:", ""])
            for spans in entry["member_spans"].values():
                lines.extend("> " + span.replace("\n", "\n> ") + "\n" for span in spans)
        for doc in entry.get("source_documents", []):
            lines.extend([f"Candidate [{doc['title']}]({doc['url']}) — app `{doc['app_id']}`; snapshot `{doc['source_id']}`.", ""])
        for citation in entry["proposed_source_quotes"]:
            lines.extend([f"Proposed {citation['proposed_role']} span [{citation['start']}, {citation['end']}):", "",
                          "> " + citation["quote"].replace("\n", "\n> "), ""])
        lines.extend(["Human decision: **pending**. Accept/replace input and source chain; explain relevant mechanics and material mismatches.", "",
                      "Outcome: " + entry["outcome_recommendation"] + ". Patch wording alone proves no success."])
    _write_atomic(output / "review_packet.md", ["\n".join(lines) + "\n"])
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=ROOT / "data/raw/multilingual-300k/corpus.sqlite3")
    parser.add_argument("--fixture", type=Path, default=ROOT / "tests/fixtures/comparison_evaluation.json")
    parser.add_argument("--sources", type=Path, default=ROOT / "data/cache/comparison/evaluation-review/source_manifest.json")
    parser.add_argument("--prior", type=Path, default=ROOT / "data/cache/comparison/evaluation-review/proposed_manifest.json")
    parser.add_argument("--source-supplement", type=Path,
                        default=ROOT / "data/cache/comparison/evaluation-review-v2/source_manifest_v2.json")
    parser.add_argument("--output", type=Path, default=ROOT / "data/cache/comparison/evaluation-review-v2")
    args = parser.parse_args()
    payload = prepare(args.corpus, args.fixture, args.sources, args.output, args.prior, args.source_supplement)
    print(json.dumps({"status": payload["status"], "rows": len(payload["examples"]),
        "authentic_scopes": sum(bool(row.get("corpus_id")) for row in payload["examples"].values()),
        "model_calls": 0, "packet": str((args.output / "review_packet.md").resolve())}))


if __name__ == "__main__":
    main()
