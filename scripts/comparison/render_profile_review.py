"""Render exact extraction exports for human profile confirmation, without calls.

Writes a new review packet, raw profile/hash index and unapproved selection template.
Never selects a profile, judges faithfulness, approves a freeze or starts discovery.
"""

import argparse
import json
import re
from datetime import UTC, datetime
from html import escape
from pathlib import Path

from pydantic import ValidationError

from unwrapathon.comparison.contracts import ProblemProfile
from unwrapathon.comparison.store import digest
from unwrapathon.io import _write_atomic, write_json_atomic


def block(value):
    """A longer fence keeps any review/model Markdown or HTML inert and exact."""
    text = value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False)
    fence = "`" * max(3, max((len(run) + 1 for run in re.findall(r"`+", text)), default=3))
    return [fence + "text", text, fence, ""]


def cell(value):
    return escape(str(value), quote=False).replace("|", "\\|").replace("\n", " ")


def utc(value):
    if type(value) in (int, float):
        try:
            return datetime.fromtimestamp(value, UTC).isoformat()
        except (ValueError, OverflowError, OSError):
            pass
    return "unknown"


def render(exports_path, manifest_path, output, cache=None, recommendations_path=None):
    names = ("profile_review.md", "profile_options.json", "selection_template.json", "review_receipt.json")
    if any((output / name).exists() for name in names):
        raise FileExistsError("Review artifacts already exist; use a new output directory to preserve human edits")
    raw_exports, raw_manifest = exports_path.read_bytes(), manifest_path.read_bytes()
    exports, manifest = json.loads(raw_exports), json.loads(raw_manifest)
    entries = manifest["examples"]
    recommendations = json.loads(recommendations_path.read_text("utf-8")) if recommendations_path else {}
    if recommendations and (recommendations.get("reviewer_kind") != "assistant"
            or recommendations.get("exports_canonical_sha256") != digest(exports)
            or recommendations.get("input_freeze_sha256") != manifest.get("freeze_approval", {}).get("manifest_sha256")):
        raise ValueError("Assistant recommendation record does not bind these exact exports/freeze")
    receipt = {"schema_version": 1, "status": "human_profile_review_pending", "model_calls": 0,
        "exports_path": str(exports_path.resolve()), "exports_file_sha256": digest(raw_exports),
        "exports_canonical_sha256": digest(exports), "manifest_path": str(manifest_path.resolve()),
        "manifest_file_sha256": digest(raw_manifest),
        "input_freeze_sha256": manifest.get("freeze_approval", {}).get("manifest_sha256"),
        "human_selections_made": 0, "discovery_started": False}
    if recommendations_path:
        receipt["assistant_recommendations_path"] = str(recommendations_path.resolve())
        receipt["assistant_recommendations_sha256"] = digest(recommendations_path.read_bytes())
    index, selections, rows = {}, {}, []
    lines = ["# Extracted profiles — human confirmation required", "",
        "These are exact exported model candidates, not accepted interpretations. Local quotes and unknowns remain visible. No profile was selected, no human approval was inferred, and no discovery was started by this renderer.", "",
        "For each specific row, compare every profile with the approved local member evidence. A human may confirm one faithful profile and supply separately labelled context; do not invent review evidence. Preserve failures. Vague rows stop after extraction and receive no discovery selection template.", "",
        "Edit a copy of `selection_template.json` as `human_selections.json` only after human decisions. Every template has `confirmed: false`, null reviewer/time/profile/hash fields, and an empty refinement. Copy the chosen profile's canonical hash from `profile_options.json`; do not edit profile text.", "",
        "## Export and freeze binding", "", *block(receipt),
        "## Extraction overview", "", "| ID | Group | State / reason | Profiles / specificity | Decision |",
        "|---|---|---|---|---|"]
    identifiers = list(entries) + sorted(set(exports) - set(entries))
    for ident in identifiers:
        entry, envelope = entries.get(ident, {}), exports.get(ident, {})
        job = envelope.get("extraction") if isinstance(envelope, dict) else None
        expected = entry.get("expected")
        row = {"group": entry.get("group", "unknown"), "expected": expected, "extraction": job,
               "envelope_sha256": digest(envelope), "profiles": [], "binding_issues": [], "attempts": []}
        if not isinstance(job, dict):
            row["binding_issues"].append("Extraction export missing")
            job = {}
            row["extraction"] = None
        if not entry:
            row["binding_issues"].append("Export ID is absent from the input manifest")
        for key in ("dataset", "scope_kind", "scope_id", "run_hash", "input_fingerprint", "records_hash"):
            if job and job.get(key) != entry.get(key):
                row["binding_issues"].append(f"Frozen input mismatch: {key}")
        approved_hash = receipt["input_freeze_sha256"]
        if approved_hash and envelope.get("execution", {}).get("manifest_sha256") != approved_hash:
            row["binding_issues"].append("Execution input-freeze hash differs")
        if envelope.get("discovery") is not None:
            row["binding_issues"].append("Discovery already exists; this is no longer a pre-discovery review")
        if job.get("stale"):
            row["binding_issues"].append("Extraction is stale")
        row["extraction_sha256"] = digest(job) if job else None
        for value in job.get("profiles", []):
            option = {"raw_profile": value, "raw_profile_sha256": digest(value), "profile_sha256": None,
                      "schema_error": None}
            try:
                profile = ProblemProfile.model_validate(value)
                option["profile_sha256"] = digest(profile.model_dump())
                if any(getattr(profile, key) != job.get(key) for key in
                       ("dataset", "scope_kind", "scope_id", "run_hash", "input_fingerprint")):
                    option["schema_error"] = "Profile scope/fingerprint differs from its extraction"
            except ValidationError as exc:
                option["schema_error"] = str(exc)
            row["profiles"].append(option)
        for sha in envelope.get("model_attempts", {}).get("extraction", []):
            attempt = {"sha256": sha, "path": None, "integrity": "not checked: --cache not supplied"}
            if cache and re.fullmatch(r"[0-9a-f]{64}", str(sha)):
                path = cache / "model-attempts" / (sha + ".json")
                attempt["path"] = str(path.resolve())
                try:
                    attempt["integrity"] = "passed" if digest(json.loads(path.read_text("utf-8"))) == sha else "FAILED: hash differs"
                except (OSError, ValueError):
                    attempt["integrity"] = "unavailable or malformed"
            row["attempts"].append(attempt)
        available = (expected in {"positive", "misleading"} and job.get("state") == "needs_selection"
                     and row["profiles"] and not row["binding_issues"]
                     and all(option["schema_error"] is None for option in row["profiles"]))
        if available:
            selections[ident] = {"reviewer_kind": "human", "reviewer": None, "confirmed": False,
                "confirmed_at": None, "profile_job_id": job["id"], "profile_id": None,
                "profile_sha256": None, "refinement": ""}
        suggestion = recommendations.get("recommendations", {}).get(ident)
        if suggestion:
            if not available or not any(option["raw_profile"].get("profile_id") == suggestion.get("profile_id")
                    and option["profile_sha256"] == suggestion.get("profile_sha256") for option in row["profiles"]):
                raise ValueError(f"Assistant recommendation is not a selectable exported profile: {ident}")
            row["assistant_recommendation"] = suggestion
        if ident in recommendations.get("notes", {}):
            row["assistant_note"] = recommendations["notes"][ident]
        decision = "Stop after extraction; human judges vague outcome" if expected == "vague" else (
            "Human may choose one faithful profile" if available else "Failure/missing evidence/binding issue; no selection prepared")
        specificities = ", ".join(str(option["raw_profile"].get("specificity", "unknown")) for option in row["profiles"])
        lines.append(f"| {cell(ident)} | {cell(row['group'])} | {cell(job.get('state', 'missing'))} / {cell(job.get('reason'))} | {len(row['profiles'])} / {cell(specificities or 'none')} | {decision} |")
        rows.append((ident, entry, row, decision))
        index[ident] = row
    suggested = [(ident, row["assistant_recommendation"]) for ident, row in index.items() if row.get("assistant_recommendation")]
    if suggested:
        lines.extend(["", "## Assistant suggestions — not human confirmations", "",
            "All returned profiles remain unmodified below. These suggested choices are assistant recommendations only; the human selection template remains unapproved and has no selected profile ID/hash.", "",
            "| ID | Suggested option | Profile ID | Reason / caveat |", "|---|---|---|---|"])
        for ident, suggestion in suggested:
            rationale = suggestion["rationale"] + " " + " ".join(suggestion.get("caveats", []))
            lines.append(f"| {cell(ident)} | {cell(suggestion.get('index_1based'))} | {cell(suggestion['profile_id'])} | {cell(rationale)} |")
    for ident, entry, row, decision in rows:
        job = row["extraction"] or {}
        lines.extend(["", "## " + cell(ident), "", decision + ".", "", "### Job identity, timestamps and usage", ""])
        if row.get("assistant_recommendation"):
            lines.extend(["Assistant suggestion only — human decision pending:", "", *block(row["assistant_recommendation"])])
        if row.get("assistant_note"):
            lines.extend(["Assistant audit note — not a changed model output:", "", *block(row["assistant_note"])])
        metadata = {key: job.get(key) for key in ("id", "dataset", "scope_kind", "scope_id", "state", "stage",
            "reason", "error", "stale", "run_hash", "records_hash", "input_fingerprint", "model", "budgets", "created_at", "updated_at")}
        metadata.update(created_at_utc=utc(job.get("created_at")), updated_at_utc=utc(job.get("updated_at")),
                        extraction_sha256=row["extraction_sha256"], binding_issues=row["binding_issues"])
        lines.extend(block(metadata))
        lines.extend(["### Approved local member evidence", ""])
        for record_id, spans in entry.get("member_spans", {}).items():
            lines.extend(["Record ID: " + cell(record_id), ""])
            for span in spans:
                lines.extend(block(span))
        if not entry.get("member_spans"):
            lines.extend(["No member spans were supplied in this manifest; compare with its pinned input snapshot before judging faithfulness.", ""])
        for ordinal, option in enumerate(row["profiles"], 1):
            lines.extend([f"### Profile {ordinal} — unreviewed model candidate", "", *block({
                "profile_sha256": option["profile_sha256"], "raw_profile_sha256": option["raw_profile_sha256"],
                "schema_error": option["schema_error"]}), *block(option["raw_profile"])])
        if not row["profiles"]:
            lines.extend(["No profile candidates were returned. The state/reason/error above remains part of the record.", ""])
        lines.extend(["### Immutable model-attempt references", "", *block(row["attempts"]),
            "Human profile choice / rejection / vague-outcome judgment: **pending**. No faithfulness score or approval is assigned here.", ""])
    output.mkdir(parents=True, exist_ok=True)
    _write_atomic(output / "profile_review.md", ["\n".join(lines) + "\n"])
    write_json_atomic(output / "profile_options.json", {"receipt": receipt, "examples": index})
    write_json_atomic(output / "selection_template.json", selections)
    receipt.update(rows=len(rows), unapproved_selection_templates=len(selections),
                   assistant_recommendations=len(suggested),
                   packet_sha256=digest((output / "profile_review.md").read_bytes()))
    write_json_atomic(output / "review_receipt.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exports", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--cache", type=Path, help="Optional immutable model-attempt cache for hash-reference validation")
    parser.add_argument("--recommendations", type=Path, help="Optional separately authored assistant suggestions bound to exact exports")
    parser.add_argument("--output", type=Path, required=True, help="New directory; never overwrite human review artifacts")
    args = parser.parse_args()
    receipt = render(args.exports, args.manifest, args.output, args.cache, args.recommendations)
    print(json.dumps({key: receipt[key] for key in ("status", "rows", "unapproved_selection_templates", "model_calls")}))


if __name__ == "__main__":
    main()
