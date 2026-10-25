"""Package explicitly selected gameplay inputs and source chains, without calls.

Required --selected JSON: schema_version=1, comparison_scope, corpus, source_cache,
search_settings, development[12], evaluation[20]. Paths are repository-relative or
absolute. Every row supplies id, record_id, quote, payload_sha256,
expected_eligibility and expected_specificity. Evaluation rows also supply expected
(positive/misleading/vague). Source pools are explicit source_manifest dictionaries.
Each row has review_summary {local_problem,other_game_example,strongest_limitation}
in natural prose, separate from untouched literal quotes. Top-level review_disclosures
records known article/case-family exposure and other preparation limitations.
Positive gold_examples supply id/app_id/source_ids/example_type/evidence_basis,
facts {problem,change,design_goal,approach} and exact SourceCitation-shaped citations.
The output is always an unapproved proposal; this script never selects inputs/gold.
"""

import argparse
import importlib.util
import json
import re
import sqlite3
from collections import Counter
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from unwrapathon.comparison.contracts import (
    SCOPE_VERSION,
    ExternalDocument,
    SourceCitation,
)
from unwrapathon.comparison.pipeline import ComparisonPipeline
from unwrapathon.comparison.search import search_identity
from unwrapathon.comparison.store import ComparisonStore, digest
from unwrapathon.config import Settings
from unwrapathon.ingest.normalise import normalise
from unwrapathon.io import _write_atomic, write_json_atomic

ROOT = Path(__file__).resolve().parents[2]
GROUPS = {"positive": "live_positive", "misleading": "controlled_misleading", "vague": "vague_extraction"}
FACT_ROLES = {"problem": "candidate_problem", "change": "intervention", "design_goal": "design_goal", "approach": "approach", "rationale": "rationale"}


def require(value, message):
    if not value:
        raise ValueError(message)


def resolve(value):
    path = Path(value)
    return (ROOT / path).resolve() if not path.is_absolute() else path.resolve()


def fence(value):
    text = value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False)
    marker = "`" * max(3, max((len(run) + 1 for run in re.findall(r"`+", text)), default=3))
    return f"{marker}text\n{text}\n{marker}\n"


def cell(value):
    return escape(str(value), quote=False).replace("|", "\\|").replace("\n", " ")


def validate_gold(gold, documents, current_app):
    """Check identities, exact spans and declared roles; human judges semantic support."""
    require(gold.get("example_type") in {"documented_change", "documented_approach"}, "Gold example type required")
    require(gold.get("evidence_basis") in {"reported_problem", "design_goal", "documented_approach"}, "Gold evidence basis required")
    require(type(gold.get("app_id")) is int and gold["app_id"] != current_app, "Gold must identify another Steam game")
    require(isinstance(gold.get("id"), str) and gold["id"].strip(), "Stable explicit gold example ID required")
    facts = gold.get("facts", {})
    require(set(FACT_ROLES) - {"rationale"} <= set(facts) <= set(FACT_ROLES), "Gold must explicitly supply four nullable facts; rationale is optional")
    citations = [SourceCitation.model_validate(value) for value in gold.get("citations", [])]
    require(1 <= len(citations) <= 8, "Gold needs one to eight exact role citations")
    roles, sources = set(), set()
    for citation in citations:
        doc = documents.get(citation.source_id)
        require(doc is not None and doc.app_id == citation.app_id == gold["app_id"], "Cross-app or unknown gold source")
        require(citation.text_hash == doc.text_hash and doc.text[citation.start:citation.end] == citation.quote,
                "Gold quotation does not match its exact source span/hash")
        require(0 <= citation.start < citation.end <= len(doc.text), "Gold quotation boundaries invalid")
        require(citation.role in FACT_ROLES.values(), "Gold citations require an explicit problem/change/goal/approach/rationale fact")
        roles.add(citation.role)
        sources.add(citation.source_id)
    require(isinstance(gold.get("source_ids"), list) and len(gold["source_ids"]) == len(set(gold["source_ids"]))
            and set(gold["source_ids"]) == sources, "Gold source IDs must match its actual fact citations")
    for key, role in FACT_ROLES.items():
        value = facts.get(key)
        require(value is None or isinstance(value, str) and bool(value.strip()), "Asserted gold fact must be nonempty text or null")
        require((value is not None) == (role in roles), f"Gold {key} and source role disagree")
    if gold["example_type"] == "documented_change":
        require(facts["change"] is not None, "Documented change lacks intervention evidence")
    else:
        require(facts["approach"] is not None and facts["change"] is None,
                "Standing approach requires approach evidence and cannot invent a change")
        require(gold.get("before_value") is None and gold.get("after_value") is None,
                "Standing approach cannot assert before/after values")
    if gold["evidence_basis"] == "reported_problem":
        require(facts["problem"] is not None, "Reported-problem basis lacks acknowledged problem evidence")
    elif gold["evidence_basis"] == "design_goal":
        require(facts["design_goal"] is not None and facts["problem"] is None,
                "Design-goal basis cannot invent a reported problem")
    else:
        require(facts["approach"] is not None and facts["problem"] is None and facts["design_goal"] is None,
                "Approach-only basis cannot invent a problem or goal")


def inspect_sources(row, source_cache):
    manifest = row.get("source_manifest", {})
    require(isinstance(manifest, dict), "Explicit source_manifest must be a dictionary")
    documents = {}
    for source_id, text_hash in manifest.items():
        require(re.fullmatch(r"[0-9a-f]{64}", source_id) and re.fullmatch(r"[0-9a-f]{64}", str(text_hash)),
                "Invalid source manifest hash")
        path = source_cache / "sources" / source_id / "document.json"
        doc = ExternalDocument.model_validate_json(path.read_text("utf-8"))
        require(doc.source_id == source_id and doc.text_hash == text_hash, "Source snapshot identity differs")
        require(doc.publisher == "developer" and bool(doc.publisher_basis), "Source requires documented developer identity")
        require(urlsplit(doc.url).scheme in {"http", "https"}, "Source URL must be HTTP(S)")
        documents[source_id] = doc
    store = ComparisonStore(source_cache.parent / "unused-preparation-root", source_cache)
    store.validate_result({"documents": [doc.model_dump() for doc in documents.values()], "source_manifest": manifest})
    require(len(documents) <= 8 and len({doc.app_id for doc in documents.values()}) <= 5, "Source pool exceeds production bounds")
    require(len({doc.text_hash for doc in documents.values()}) == len(documents), "Mirrored source texts are not distinct evidence")
    return documents


def prepare(selected_path, output):
    require(not output.exists(), "Use a new output folder; prior packets and freezes cannot be overwritten")
    original = selected_path.read_bytes()
    selected = json.loads(original)
    require(selected.get("schema_version") == 1 and selected.get("comparison_scope") == SCOPE_VERSION,
            "Explicit selected inputs must use the current comparison scope")
    development, evaluation = selected.get("development", []), selected.get("evaluation", [])
    require(len(development) == 12 and len(evaluation) == 20, "Exactly 12 development and 20 evaluation rows required")
    require(Counter(row.get("expected") for row in evaluation) == {"positive": 10, "misleading": 5, "vague": 5},
            "Evaluation requires ten positives, five controlled misleading and five vague rows")
    require(Counter(row.get("expected_eligibility") for row in development)
            == {"mechanics_balance": 8, "technical_defect": 2, "unclear": 2}, "Development requires eight design, two technical and two vague controls")
    rows = development + evaluation
    require(len({row["id"] for row in rows}) == len(rows) == len({row["record_id"] for row in rows}),
            "Development/evaluation IDs and authentic review IDs must be distinct")
    require(not {row["record_id"] for row in rows} & set(selected.get("excluded_record_ids", [])), "Selected record overlaps explicit exclusions")
    require(not {row["record_id"] for row in evaluation} & set(selected.get("evaluation_excluded_record_ids", [])),
            "Evaluation record overlaps explicit prior-evaluation exclusions")
    require(bool(selected.get("rubric")), "Explicit review rubric required; assembler cannot invent semantic labels")
    require(isinstance(selected.get("review_disclosures"), list)
            and all(isinstance(note, str) and note.strip() for note in selected["review_disclosures"]),
            "Explicit review disclosures list required (including known source-family exposure)")
    search = selected.get("search_settings", {})
    require(search == search_identity(Settings()),
            "Explicit current OpenAI search settings required; historical selected packets remain unchanged")
    corpus, source_cache = resolve(selected["corpus"]), resolve(selected["source_cache"])
    require(source_cache != output / "cache/comparison", "Source cache must be existing read-only input")
    validated = []
    with sqlite3.connect(corpus.as_uri() + "?mode=ro", uri=True) as database:
        database.execute("PRAGMA query_only=ON")
        for row in rows:
            summary = row.get("review_summary", {})
            require(set(summary) == {"local_problem", "other_game_example", "strongest_limitation"}
                    and all(isinstance(value, str) and value.strip() for value in summary.values()),
                    "Explicit natural-prose local/example/limitation review summary required")
            require(re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", row["id"]), "Short explicit alphanumeric case ID required")
            raw = database.execute("SELECT payload,language,source,product FROM reviews WHERE id=?", (row["record_id"],)).fetchone()
            require(raw is not None and raw[1:3] == ("en", "steam"), "Exact English Steam corpus row required")
            require(digest(raw[0].encode()) == row.get("payload_sha256"), "Selected payload hash differs from exact SQLite TEXT")
            payload = json.loads(raw[0])
            require(payload.get("corpus_id") == row["record_id"] and payload.get("source_type") == "steam"
                    and payload.get("metadata", {}).get("app_id") == int(raw[3])
                    and row["record_id"] == f"steam:{raw[3]}:{payload.get('external_id')}",
                    "SQLite row/payload Steam app and external review identity disagree")
            quote = row.get("quote")
            require(isinstance(quote, str) and len(normalise(quote)) >= 25 and payload["text"].count(quote) == 1,
                    "Local excerpt must be one unique verbatim span of at least 25 characters")
            eligibility, specificity = row.get("expected_eligibility"), row.get("expected_specificity")
            require(eligibility in {"mechanics_balance", "technical_defect", "unclear"}
                    and specificity in {"specific", "insufficient_detail"}, "Explicit proposed eligibility/specificity required")
            if row in evaluation:
                require((eligibility == "unclear" and specificity == "insufficient_detail") if row["expected"] == "vague"
                        else (eligibility == "mechanics_balance" and specificity == "specific"),
                        "Misleading pools must test eligible design assessment; vague inputs must remain unrefined")
            else:
                require(specificity == ("insufficient_detail" if eligibility == "unclear" else "specific"),
                        "Development requires specific design/technical inputs and insufficient-detail vague controls")
            docs = inspect_sources(row, source_cache)
            require(int(raw[3]) not in {doc.app_id for doc in docs.values()}, "Reference/controlled sources cannot be the current game")
            for span in row.get("source_context_spans", []):
                doc = docs.get(span.get("source_id"))
                require(doc is not None and span.get("text_hash") == doc.text_hash and span.get("app_id") == doc.app_id,
                        "Selected source context identity differs from its pool")
                require(type(span.get("start")) is int and type(span.get("end")) is int
                        and 0 <= span["start"] < span["end"] <= len(doc.text)
                        and doc.text[span["start"]:span["end"]] == span.get("quote"), "Selected source context is not an exact span")
            gold = row.get("gold_examples", [])
            require(isinstance(gold, list) and len({item["id"] for item in gold}) == len(gold), "Distinct explicit gold example IDs required")
            for item in gold:
                validate_gold(item, docs, int(raw[3]))
            if row in evaluation:
                require(bool(gold) if row["expected"] == "positive" else not gold, "Only positives have approved-reference gold examples")
                require(not docs if row["expected"] == "vague" else bool(docs), "Vague pools are empty; non-vague pools require actual source snapshots")
                if row["expected"] == "misleading":
                    require(isinstance(row.get("why_misleading"), str) and bool(row["why_misleading"].strip()),
                            "Controlled pool needs an explicit whole-document mismatch rationale for human review")
            else:
                require(not docs and not gold if eligibility != "mechanics_balance" else True,
                        "Blocked development controls do not receive source pools")
            checks = row.get("required_claim_checks", [])
            require(isinstance(checks, list) and set(checks) <= {"planned_or_beta", "reversal_or_failure"}, "Unknown required claim check")
            validated.append((row, docs, raw[0]))
    require({"planned_or_beta", "reversal_or_failure"} <= {tag for row in evaluation for tag in row.get("required_claim_checks", [])},
            "Explicit planned/beta and reversal/failure review cases required")
    # Importing the old script defines helpers/constants only: its CLI is main-guarded.
    spec = importlib.util.spec_from_file_location("_prior_comparison_preparer", Path(__file__).with_name("prepare_evaluation.py"))
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    # Never inherit the historical preparer's case-ID-specific extra excerpts.
    helper.CONTEXT_EXCERPTS = {}
    output.mkdir(parents=True)
    store = ComparisonStore(output / "processed", output / "cache/comparison")
    examples, dev_entries = {}, {}
    all_documents = {}
    with sqlite3.connect(corpus.as_uri() + "?mode=ro", uri=True) as database:
        database.execute("PRAGMA query_only=ON")
        for row, docs, raw_payload in validated:
            local = helper.prepare_scope(database, output, row["id"], row["record_id"], row["quote"])
            require(any(normalise(row["quote"]) in normalise(span) for spans in local["member_spans"].values() for span in spans),
                    "Full selected excerpt must survive actual extraction sampling")
            for source_id, doc in docs.items():
                all_documents[source_id] = doc
                folder = source_cache / "sources" / source_id
                for name in ("document.json", "response.bin"):
                    ComparisonStore._immutable(store.cache / "sources" / source_id / name, (folder / name).read_bytes())
                if doc.publisher_identity_hash:
                    name = doc.publisher_identity_hash + ".json"
                    ComparisonStore._immutable(store.cache / "app-identity" / name, (source_cache / "app-identity" / name).read_bytes())
            manifest = {source_id: doc.text_hash for source_id, doc in docs.items()}
            store.validate_result({"documents": [doc.model_dump() for doc in docs.values()], "source_manifest": manifest})
            apps = sorted({doc.app_id for doc in docs.values()})
            entry = {**local, "preparation_status": "needs_human_review", "expected_eligibility": row["expected_eligibility"],
                     "expected_specificity": row["expected_specificity"], "source_manifest": manifest, "candidate_app_ids": apps,
                     "pool_sha256": digest({"sources": manifest, "candidate_app_ids": apps}), "gold_examples": row.get("gold_examples", []),
                     "gold_candidate_app_ids": sorted({item["app_id"] for item in row.get("gold_examples", [])}),
                     "required_claim_checks": row.get("required_claim_checks", []), "selected_case": row,
                     "raw_payload_utf8": raw_payload, "profile_id": None, "profile_job_id": None, "profile_sha256": None, "refinement": "",
                     "human_evidence_chain_review": "pending"}
            entry["source_documents"] = [{"source_id": source_id, "app_id": doc.app_id, "title": doc.title, "url": doc.url,
                                          "snapshot_path": str((store.cache / "sources" / source_id / "document.json").resolve())}
                                         for source_id, doc in docs.items()]
            if row in evaluation:
                entry.update(expected=row["expected"], group=GROUPS[row["expected"]])
                if row["expected"] == "misleading":
                    entry["whole_pool_human_review"] = {"reviewed": False, "no_other_relevant_design_examples": None, "notes": None}
                examples[row["id"]] = entry
            else:
                entry["source_evidence_status"] = ("proposed_pair_not_approved" if row.get("gold_examples")
                                                   else "eligible_local_input_source_gap" if row["expected_eligibility"] == "mechanics_balance"
                                                   else "ineligible_or_vague_local_control")
                dev_entries[row["id"]] = entry
    fixture = {"schema_version": 1, "comparison_scope": SCOPE_VERSION, "status": "proposal_pending_human_review", "frozen_at": None,
               "rubric": selected.get("rubric", {}), "development": development, "evaluation": evaluation}
    fixture_path = output / "fixture.json"
    write_json_atomic(fixture_path, fixture)
    identity = ComparisonPipeline(Settings(), None).identity()
    settings = identity
    dev_manifest = {"schema_version": 1, "comparison_scope": SCOPE_VERSION, "status": "proposed_needs_human_review",
                    "pipeline_settings": settings, "examples": dev_entries, "model_calls": 0, "network_calls": 0}
    write_json_atomic(output / "development_manifest.json", dev_manifest)
    payload = {"schema_version": 1, "comparison_scope": SCOPE_VERSION, "status": "proposed_needs_human_review",
               "evaluation_mode": "mixed_retrieval_and_controlled_abstention", "frozen_at": None,
               "created_at": datetime.now(UTC).isoformat(), "fixture_path": str(fixture_path.resolve()),
               "fixture_sha256": digest(fixture_path.read_bytes()), "pipeline_settings": settings, "search_settings": search,
               "comparison_cache": str(store.cache.resolve()), "selected_input_path": str(selected_path.resolve()),
               "selected_input_sha256": digest(original), "preparation_script_sha256": digest(Path(__file__).read_bytes()),
               "development_manifest_path": str((output / "development_manifest.json").resolve()),
               "development_manifest_sha256": digest((output / "development_manifest.json").read_bytes()),
               "freeze_approval": {"reviewer_kind": "human", "reviewer": None, "approved_at": None,
                                   "inputs_approved": False, "evidence_chains_approved": False, "manifest_sha256": None},
               "examples": examples, "model_calls": 0, "network_calls": 0,
               "review_disclosures": selected["review_disclosures"],
               "limitations": ["Assistant-selected source chains and classifications remain human-pending; structural checks do not judge semantic relevance.",
                               "Positive sources are reference gold, never runtime retrieval seeds. No actual acquisitions/search responses exist yet.",
                               "The evaluation runner executes the twenty evaluation entries only; development preparation is not development execution."]}
    fixture["development_manifest_path"] = payload["development_manifest_path"]
    fixture["development_manifest_sha256"] = payload["development_manifest_sha256"]
    write_json_atomic(fixture_path, fixture)
    payload["fixture_sha256"] = digest(fixture_path.read_bytes())
    write_json_atomic(output / "proposed_manifest.json", payload)
    common = [".venv/Scripts/python", "scripts/comparison/run_evaluation.py", "--fixtures", "<HUMAN_FROZEN_FIXTURE_JSON>",
              "--manifest", "<HUMAN_APPROVED_MANIFEST_JSON>", "--cache", str(store.cache.resolve())]
    commands = {"status": "proposed_only_not_executed", "model_calls": 0, "network_calls": 0,
                "approval_steps": ["Human reviews all proposed local scopes, declared example types/bases, source spans, central mechanic and player-action/context match, material mismatches and claim checks.",
                                   "Save a separate frozen fixture with frozen_at; bind its exact bytes/path in a separate approved manifest before signing the manifest.",
                                   "Set evaluation_ready, rows ready, frozen_at and human freeze_approval only after actual review; canonical manifest hash excludes freeze_approval.",
                                   "Run preflight, then one extraction attempt; vague rows stop. Human confirms exact eligible profiles or records no_eligible_profile failure.",
                                   "Run one confirmed discovery; actual positive acquisition is frozen before assessment, reference gold is never injected.",
                                   "Human post-run review binds exact exports/results/acquisitions and actual app/design-example recall before scoring."],
                "commands": {"preflight": common + ["--phase", "preflight"],
                             "extract": common + ["--phase", "extract", "--execute", "--output", "<NEW_ATTEMPT_DIRECTORY>"],
                             "discover": common + ["--phase", "discover", "--execute", "--output", "<SAME_ATTEMPT_DIRECTORY>", "--selections", "<HUMAN_SELECTIONS_JSON>"],
                             "score": [".venv/Scripts/python", "scripts/evaluate_comparisons.py", "--fixtures", "<HUMAN_FROZEN_FIXTURE_JSON>",
                                       "--manifest", "<HUMAN_APPROVED_MANIFEST_JSON>", "--cache", str(store.cache.resolve()),
                                       "--exports", "<ATTEMPT_EXPORTS_JSON>", "--reviews", "<HUMAN_REVIEWS_JSON>", "--output", "<NEW_SCORE_JSON>"]},
                "post_run_review_fields": {"profile": ["faithful_searchable", "requests_refinement", "evidence_chain_reviewed", "profile_eligibility_correct"],
                                           "case": ["relevant", "mechanics_comparable", "design_example_supported", "example_type_supported", "evidence_basis_supported",
                                                    "central_mechanic_match", "player_action_context_match", "claims_supported", "rationale_supported", "outcome_overclaimed"],
                                           "candidate_recall": {"apps": "reviewed actual retrieved app found/total and notes",
                                                                "examples": "Each gold_examples ID: reviewed, actual retrieved source_ids or [], notes, example_type_supported, evidence_basis_supported, central_mechanic_match, player_action_context_match"}},
                "development_execution": "Prepared only; current evaluation runner does not execute the twelve development entries."}
    write_json_atomic(output / "execution_commands.json", commands)
    positive_app_counts = Counter(app for entry in examples.values() if entry["expected"] == "positive"
                                  for app in {item["app_id"] for item in entry["gold_examples"]})
    app_names = {item["app_id"]: item.get("game_name", f"Steam app {item['app_id']}")
                 for entry in examples.values() for item in entry["gold_examples"]}
    concentration = "; ".join(f"{app_names[app]}: {count} positive inputs" for app, count in positive_app_counts.most_common())
    lines = ["# Proposed gameplay development and evaluation packet", "", "Human review pending. No model/network calls, human labels, profile selections or approvals were made.", "",
             "Judge the same concrete central mechanic and player action in its gameplay context. Related genres matter when the loop matters; a cross-genre example still needs the actual shared rule, not generic option diversity or balance.", "",
             "Gold-reference concentration: " + concentration + ". These inputs are correlated examples, not independent game-level replications. A documented change, goal or standing approach is not a demonstrated successful outcome.", "",
             *["Preparation disclosure: " + " ".join(note.split()) for note in selected["review_disclosures"]], "",
             "Inspect complete pool documents, including design goals and standing rules. A selected irrelevant quote does not establish that its full document lacks another relevant design example. Every controlled pool requires an explicit human whole-document check before freeze.", "",
             "| Set | ID | Local design problem | Other game example | Proposed role | Type / evidence basis | Strongest limitation | Decision |", "|---|---|---|---|---|---|---|---|"]
    for name, entries in (("Development", dev_entries), ("Evaluation", examples)):
        for ident, entry in entries.items():
            types = "; ".join(item["example_type"] + " / " + item["evidence_basis"] for item in entry["gold_examples"]) or "No gold supplied"
            summary = {key: " ".join(value.split()) for key, value in entry["selected_case"]["review_summary"].items()}
            lines.append(f"| {name} | {cell(ident)} | {cell(summary['local_problem'])} | {cell(summary['other_game_example'])} | {cell(entry.get('expected', entry['expected_eligibility']))} | {cell(types)} | {cell(summary['strongest_limitation'])} | Pending human review |")
    for name, entries in (("Development", dev_entries), ("Evaluation", examples)):
        for ident, entry in entries.items():
            lines.extend(["", f"## {name}: {ident}", "", fence({key: entry[key] for key in ("corpus_id", "raw_payload_sha256", "run_hash", "input_fingerprint", "expected_eligibility", "expected_specificity")}),
                          "Exact full local review:", fence(json.loads(entry["raw_payload_utf8"])["text"]), "Exact supplied member spans:", fence(entry["member_spans"]),
                          "Proposed sources and design examples (not human labels):", fence(entry["selected_case"]), "Human decision: **pending**."])
            for doc in entry["source_documents"]:
                lines.extend([f"[Full pool document: {cell(doc['title'])}](#source-{doc['source_id']}) — app `{doc['app_id']}`.", ""])
            selected_spans = [citation for gold in entry["gold_examples"] for citation in gold["citations"]]
            selected_spans += entry["selected_case"].get("source_context_spans", [])
            for citation in selected_spans:
                doc = all_documents[citation["source_id"]]
                left, right = max(0, citation["start"] - 250), min(len(doc.text), citation["end"] + 250)
                lines.extend([f"Selected {cell(citation.get('role', 'context'))} quote context [{left}, {right}) in `{doc.source_id}`:",
                              fence(doc.text[left:right])])
            if entry.get("expected") == "misleading":
                lines.extend(["Required human decision: inspect **every complete source in this pool** for any other transferable change, design goal or standing approach. Confirm absence of relevant design examples, or reject this controlled pool. Selected quotes alone are insufficient.",
                              fence(entry["whole_pool_human_review"])])
    for source_id, doc in all_documents.items():
        snapshot_path = (store.cache / "sources" / source_id / "document.json").resolve().as_posix()
        lines.extend(["", f'<a id="source-{source_id}"></a>', f"## Full pool document — {cell(doc.title)}", "",
                      f"[Original immutable snapshot](<{snapshot_path}>)", "",
                      fence({"source_id": source_id, "app_id": doc.app_id, "url": doc.url, "publisher_basis": doc.publisher_basis,
                             "raw_hash": doc.raw_hash, "text_hash": doc.text_hash, "extractor_version": doc.extractor_version}),
                      fence(doc.text)])
    _write_atomic(output / "review_packet.md", "\n".join(lines) + "\n")
    ComparisonStore._immutable(output / "selected_input.json", original)
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selected", type=Path, required=True, help="Explicit selected-case JSON; paths inside it resolve from repository root")
    parser.add_argument("--output", type=Path, required=True, help="New folder only; existing directories are rejected")
    args = parser.parse_args()
    payload = prepare(args.selected.resolve(), args.output.resolve())
    print(json.dumps({"status": payload["status"], "evaluation": len(payload["examples"]), "development": 12,
                      "model_calls": 0, "network_calls": 0, "manifest": str(args.output / "proposed_manifest.json")}))


if __name__ == "__main__":
    main()
