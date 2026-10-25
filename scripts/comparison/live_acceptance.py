"""Prepare/serve one authentic, hand-selected Steam review for PLAN-022 acceptance.

Preparation is local and model-free. This is a hand-selected evidence scope, not a
clustering result or semantic quality evaluation. No external candidate documents
or model answers are seeded. --serve exposes the real hub comparison worker;
provider calls happen only after an explicit browser/API submission.
"""

import argparse
import hashlib
import json
import os
import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from unwrapathon.comparison.contracts import (
    EXTRACTOR_VERSION,
    PROMPT_VERSION,
    SCOPE_VERSION,
    SOURCE_EXTRACTOR_VERSION,
)
from unwrapathon.comparison.pipeline import ComparisonPipeline
from unwrapathon.config import Settings
from unwrapathon.contracts import RawItem, TrustBreakdown
from unwrapathon.ingest.ingest import ingest
from unwrapathon.ingest.normalise import normalise
from unwrapathon.ingest.segment import segment
from unwrapathon.io import write_json_atomic, write_jsonl_atomic
from unwrapathon.report.run_artifact import (
    Counts,
    RunArtifact,
    RunMeta,
    RunRecord,
    RunTheme,
    Timings,
)

ROOT = Path(__file__).resolve().parents[2]

def load_config(path):
    """One exact local input; no candidate documents, automatic refinement or defaults."""
    config = json.loads(path.read_text("utf-8"))
    if config.get("comparison_scope") != SCOPE_VERSION:
        raise ValueError("Current gameplay comparison scope required")
    versions = {
        "scope": ("comparison_scope", SCOPE_VERSION),
        "prompt": ("expected_prompt_version", PROMPT_VERSION),
        "extractor": ("expected_profile_extractor_version", EXTRACTOR_VERSION),
        "source_extractor": ("expected_source_extractor_version", SOURCE_EXTRACTOR_VERSION),
    }
    pipeline = config.get("pipeline_settings")
    if not isinstance(pipeline, dict):
        raise TypeError("Explicit current pipeline version settings required")
    for field, (expected_key, current) in versions.items():
        if config.get(expected_key) != current or pipeline.get(field) != current:
            raise ValueError(f"Configuration {expected_key} and pipeline_settings.{field} must both match runtime {current}")
    if pipeline != ComparisonPipeline(Settings(), None).identity():
        raise ValueError("Explicit current model, search-provider and budget settings required; historical configurations remain read-only")
    for key in ("dataset", "scope_id"):
        if not re.fullmatch(r"[a-z0-9_]{1,64}", config[key]):
            raise ValueError(f"Invalid {key}")
    if config.get("scope_kind") != "theme" or not config.get("excerpt", {}).get("quote"):
        raise ValueError("One exact hand-selected theme excerpt required")
    if config.get("candidate_sources_seeded") is not False:
        raise ValueError("Live acceptance cannot seed candidate sources")
    return config


def prepare(corpus, acceptance_root, config_path):
    config = load_config(config_path)
    slug, scope, corpus_id = config["dataset"], config["scope_id"], config["corpus_id"]
    config_hash = hashlib.sha256(config_path.read_bytes()).hexdigest()
    if acceptance_root != (ROOT / config["acceptance_root"]).resolve():
        raise ValueError("Explicit root must match this input's isolated acceptance_root")
    directory = acceptance_root / "processed" / slug
    if (directory / "run.json").exists():
        run = RunArtifact.model_validate_json((directory / "run.json").read_text("utf-8"))
        provenance = json.loads((acceptance_root / "provenance.json").read_text("utf-8"))
        if (run.dataset != slug or [t.theme_id for t in run.themes] != [scope]
                or provenance["config_file_sha256"] != config_hash
                or hashlib.sha256((directory / "run.json").read_bytes()).hexdigest() != provenance["run_sha256"]
                or hashlib.sha256((directory / "records.jsonl").read_bytes()).hexdigest() != provenance["records_sha256"]):
            raise ValueError("Existing acceptance root has a different scope; use a fresh directory")
        return directory
    if acceptance_root.exists() and any(acceptance_root.iterdir()):
        raise ValueError("Preparation requires an empty isolated root; preserve prior evidence")
    # Read only; never update the ongoing corpus collection's database or sidecars.
    with sqlite3.connect(f"{corpus.resolve().as_uri()}?mode=ro", uri=True) as database:
        database.execute("PRAGMA query_only=ON")
        row = database.execute("SELECT payload,language,source,product FROM reviews WHERE id=?", (corpus_id,)).fetchone()
    if row is None or tuple(row[1:]) != ("en", "steam", str(config["app_id"])):
        raise ValueError("The exact authentic English Steam review is unavailable")
    if hashlib.sha256(row[0].encode()).hexdigest() != config["payload_sha256"]:
        raise ValueError("Corpus payload differs from the proposed input")
    payload = json.loads(row[0])
    raw = RawItem.model_validate(payload)
    if raw.external_id != config["external_id"] or raw.metadata.get("app_id") != config["app_id"]:
        raise ValueError("Unexpected source identity")
    excerpt = config["excerpt"]
    if (raw.text != config["full_raw_review"] or raw.text[excerpt["start"]:excerpt["end"]] != excerpt["quote"]
            or hashlib.sha256(raw.text.encode()).hexdigest() != config["review_text_sha256"]):
        raise ValueError("Raw review or exact excerpt differs from the proposed input")
    settings = Settings()
    records = ingest([raw], settings=settings).records
    if len(records) != 1:
        raise ValueError("Review did not survive normal ingestion")
    record = records[0]
    record.timestamp_ingested = raw.metadata["fetched_at"]
    record.blocks = segment(record, settings)
    start = record.content.index(normalise(excerpt["quote"]))
    end = start + len(normalise(excerpt["quote"]))
    selected = [block for block in record.blocks if block.char_start < end and block.char_end > start]
    if not selected:
        raise ValueError("Excerpt has no original segmented member blocks")
    for block in selected:
        block.theme_id = scope
    trust = TrustBreakdown(source_reliability=0, temporal_freshness=0, corroboration=0,
                           citation_quality=0, internal_consistency=0, provenance_integrity=0, total=0)
    theme = RunTheme(theme_id=scope, member_record_ids=[record.record_id],
                     member_block_ids=[block.block_id for block in selected], record_count=1,
                     trust=trust, label=None, verification=None)
    meta = RunMeta(commit="hand-selected-acceptance", commit_dirty=None, embedding_model=None,
                   round0_path=None, hdbscan_impl=None, gate_source=None, label_models_served=[],
                   bucket_seconds=None, bucket_origin=None, latest_bucket=None,
                   counts=Counts(raw_items=1, records=1, exact_duplicates=0, near_duplicates=0,
                                 blocks=len(record.blocks), noise_blocks=0, themes=1),
                   timings_s=Timings(), fallbacks=["Hand-selected authentic acceptance review; no clustering, embedding or theme labelling was run."],
                   trust_label="Not computed for hand-selected acceptance scope", trust_formulas={}, trust_weights={})
    run = RunArtifact(dataset=slug, source_type="steam", generated_at=datetime.now(UTC), meta=meta,
                      themes=[theme], records={record.record_id: RunRecord(source_type="steam",
                          source_uri=record.source_uri, content_raw=record.content_raw,
                          timestamp_source=record.timestamp_source)})
    write_jsonl_atomic(directory / "records.jsonl", [record])
    write_json_atomic(directory / "run.json", run)
    write_json_atomic(directory / "dataset.json", {"dataset": slug, "source_type": "steam",
        "created_at": raw.metadata["fetched_at"], "window_days": None, "acceptance_scope": "hand-selected authentic review"})
    write_json_atomic(directory / "display.json", {"title": config["title"]})
    write_json_atomic(acceptance_root / "provenance.json", {
        "purpose": "PLAN-022 live collection/browser acceptance only; not a clustering result or held-out quality evaluation",
        "corpus": str(corpus.resolve()), "corpus_id": corpus_id,
        "config_file_sha256": config_hash, "comparison_scope": config["comparison_scope"],
        "dataset": slug, "scope_kind": "theme", "scope_id": scope,
        "raw_payload_sha256": hashlib.sha256(row[0].encode()).hexdigest(),
        "review_text_sha256": hashlib.sha256(raw.text.encode()).hexdigest(),
        "external_id": raw.external_id, "record_id": record.record_id, "source_uri": raw.source_uri,
        "selection": config["selection_reason"], "excerpt": excerpt,
        "member_block_ids": [block.block_id for block in selected],
        "run_sha256": hashlib.sha256((directory / "run.json").read_bytes()).hexdigest(),
        "records_sha256": hashlib.sha256((directory / "records.jsonl").read_bytes()).hexdigest(),
        "candidate_sources_seeded": False, "model_calls_during_preparation": 0,
    })
    return directory


def install_offline_guard(path):
    """Guard used by offline replay and a local no-network smoke check."""
    import httpx

    from unwrapathon.comparison.pipeline import OpenAIComparisonModel
    from unwrapathon.comparison.search import OpenAILeadSearch
    from unwrapathon.comparison.sources import Sources

    audit = {"mode": "offline", "blocked_attempts": 0, "calls": []}
    write_json_atomic(path, audit)

    def forbidden(*_args, **_kwargs):
        audit["blocked_attempts"] += 1
        audit["calls"].append("Forbidden model or external-source operation")
        write_json_atomic(path, audit)
        raise RuntimeError("Offline acceptance forbids model and external-source operations")

    OpenAIComparisonModel.call = forbidden
    OpenAILeadSearch.search = forbidden
    Sources.collect = forbidden
    httpx.Client.send = forbidden
    httpx.AsyncClient.send = forbidden
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=ROOT / "data/raw/multilingual-300k/corpus.sqlite3")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--serve", action="store_true", help="Serve the real hub; makes no calls until a submission")
    parser.add_argument("--offline", action="store_true", help="Serve exact saved replay only; no external calls")
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument("--ui-port", type=int, default=5173)
    args = parser.parse_args()
    if not 1 <= args.ui_port <= 65535:
        parser.error("--ui-port must be an integer from 1 to 65535")
    acceptance_root = args.root.resolve()
    config = load_config(args.config)
    directory = prepare(args.corpus, acceptance_root, args.config)
    print(json.dumps({"directory": str(directory), "scope_kind": "theme", "scope_id": config["scope_id"],
        "api": f"http://127.0.0.1:{args.port}",
        "ui": f"http://127.0.0.1:{args.ui_port}/?dataset={config['dataset']}#/themes/{config['scope_id']}",
        "model_calls": 0, "note": "Hand-selected authentic review; no candidate sources seeded"}), flush=True)
    if args.serve:
        import uvicorn

        from unwrapathon.hub.app import ORIGINS, create_hub

        os.environ["UNWRAPATHON_DATA_DIR"] = str(acceptance_root)
        # Trust this explicitly chosen loopback UI in the isolated acceptance process.
        ORIGINS.add(f"http://127.0.0.1:{args.ui_port}")
        if args.offline:
            install_offline_guard(acceptance_root / "offline_guard.json")
        app = create_hub(acceptance_root / "processed", offline=args.offline, no_ask_model=True,
                         port=args.port, default_dataset=config["dataset"], warm_worker=False,
                         builds_root=acceptance_root / "cache/builds", labels_cache=acceptance_root / "cache/labels")
        uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
