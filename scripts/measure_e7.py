"""E7: synthetic recovery and offline real-data before/after grouping reports.

Themes are planted at the theme boundary from tests/fixtures/style_variants.py, so this
measures grouping, not E2 clustering. Writes only under --scratch-root (gitignored by
default). The live path needs GEMINI_API_KEY; --load-env loads it from .env into this
process through config.load_env() without printing anything.

--real-data reads an existing processed directory and only recomputes memberships;
--output-dir must be outside repository data/ and disjoint from that input. It
never labels groups or loads .env. Real-topic judgements belong in the owner record.
"""

import argparse
import importlib.util
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCRATCH = ROOT / "data" / "cache" / "e7"
DATASET = "style_variants"
STYLES_PER_TOPIC = 3


def load_fixtures():
    """Import tests/fixtures as a package via sys.modules (no sys.path edit)."""
    if "fixtures" not in sys.modules:  # pytest may already have imported the package.
        spec = importlib.util.spec_from_file_location(
            "fixtures", ROOT / "tests" / "fixtures" / "__init__.py",
            submodule_search_locations=[str(ROOT / "tests" / "fixtures")])
        package = importlib.util.module_from_spec(spec)
        sys.modules["fixtures"] = package
        spec.loader.exec_module(package)
    from fixtures.style_variants import make_corpus
    from fixtures.synthetic_topics import TOPICS
    return make_corpus, TOPICS


def load_runner():
    spec = importlib.util.spec_from_file_location("e7_pipeline", ROOT / "scripts" / "run_pipeline.py")
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    return runner


def prepare(scratch: Path, settings) -> None:
    from unwrapathon.contracts import EvidenceRecord, RawItem, Theme
    from unwrapathon.ingest.near_dupe import is_countable
    from unwrapathon.io import read_jsonl, write_json_atomic, write_jsonl_atomic
    from unwrapathon.paths import processed_dir
    from unwrapathon.themes.identity import theme_id_for

    make_corpus, topics = load_fixtures()
    directory = processed_dir(DATASET)
    if (directory / "themes.jsonl").exists():
        print("Prepared input already exists; not overwriting it.")
        return
    rows = make_corpus()
    raw = [RawItem(source_type="app_store", source_uri=f"https://example.org/e7/{i}",
                   external_id=f"e7-{i}", author_hash=f"synthetic-{i}", text=row.text,
                   source_timestamp=row.timestamp,
                   metadata={"adapter": "synthetic-e7", "adapter_version": "1", "fetched_at": row.timestamp})
           for i, row in enumerate(rows)]
    raw_path = scratch / "raw" / f"{DATASET}.jsonl"
    write_jsonl_atomic(raw_path, raw)
    runner = load_runner()
    args = argparse.Namespace(dataset=DATASET, raw=[str(raw_path)], window_days=None,
                              embed_model=settings.embed_model, round0="umap_hdbscan", bucket="day",
                              label_model=None, provider="gemini", offline=False)
    timings = {}
    for stage in ("ingest", "embed"):
        started = perf_counter()
        print(stage, json.dumps(runner.run_one(stage, args, settings)), flush=True)
        timings[stage] = perf_counter() - started
    records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    vectors = np.load(directory / "block_embeddings.npy", allow_pickle=False)
    ids = (directory / "block_ids.txt").read_text().splitlines()
    by_block = dict(zip(ids, vectors, strict=True))
    memberships = defaultdict(list)
    for record in records:
        row = rows[int(record.provenance.external_id.removeprefix("e7-"))]
        memberships[(row.topic, row.style)].append(record)
    themes, truth = [], {}
    for (topic, style), members in sorted(memberships.items()):
        block_ids = sorted(block.block_id for record in members for block in record.blocks)
        matrix = np.asarray([by_block[bid] for bid in block_ids], dtype=float)
        matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
        center = matrix.mean(axis=0)
        center /= np.linalg.norm(center)
        theme_id = theme_id_for(block_ids)
        themes.append(Theme(theme_id=theme_id, member_record_ids=sorted(r.record_id for r in members),
                            member_block_ids=block_ids, centroid=center.tolist()))
        truth[theme_id] = {"topic": topic, "topic_name": topics[topic], "style": style,
                           "records": len(members), "countable_records": sum(map(is_countable, members))}
    # Below min_records a theme is not labelled, and E7 would measure the near-dupe rule.
    starved = {tid: row for tid, row in truth.items() if row["countable_records"] < settings.min_records}
    if starved:
        raise SystemExit(f"planted themes below min_records countable: {json.dumps(starved)}")
    embed = json.loads((directory / "embed_stats.json").read_text())
    write_jsonl_atomic(directory / "themes.jsonl", sorted(themes, key=lambda theme: theme.theme_id))
    write_json_atomic(directory / "themes_meta.json", {
        "embedding_sha256": embed["embedding_sha256"], "round0_path": "E7 planted theme boundary (not clustering)",
        "n_blocks": len(vectors), "n_themes": len(themes), "noise_frac": 0,
        "fallbacks": ["E7 fixture: 24 planted topic/style themes; evaluates grouping, not E2 clustering"]})
    write_json_atomic(scratch / "e7_truth.json", truth)
    started = perf_counter()
    runner.run_one("temporal", args, settings)
    timings["temporal"] = perf_counter() - started
    write_json_atomic(directory / "pipeline_timings.json", timings)
    print(json.dumps({"prepared_themes": len(themes), "records": len(records),
                      "min_countable": min(row["countable_records"] for row in truth.values())}), flush=True)


def live(scratch: Path, settings) -> int:
    from unwrapathon.group.stage import run_stage as group_stage
    from unwrapathon.io import write_json_atomic
    from unwrapathon.label.client import call_structured, make_sync_client
    from unwrapathon.label.prompt import SYSTEM_PROMPT
    from unwrapathon.label.schema import THEME_LABEL_SCHEMA
    from unwrapathon.label.stage import run_stage as label_stage
    from unwrapathon.paths import processed_dir
    from unwrapathon.report.stage import run_stage as report_stage

    if not os.environ.get("GEMINI_API_KEY"):
        print("BLOCKED: GEMINI_API_KEY is not set (pass --load-env to load it from .env).", flush=True)
        return 2
    client = make_sync_client("gemini", settings)
    try:  # One tiny call: is the key valid and the free-tier quota not exhausted?
        result = call_structured(client, provider="gemini", model=settings.gemini_label_model,
                                 system=SYSTEM_PROMPT,
                                 user="Connectivity check only. Return label Ready, summary Ready, citations [], confidence 0.",
                                 schema=THEME_LABEL_SCHEMA, max_tokens=256, thinking_level="low")
    finally:
        client.close()
    preflight = {"status": "PASS" if result.parsed is not None else "BLOCKED", "error": result.error,
                 "api_calls": result.api_calls, "model_served": result.model_served}
    write_json_atomic(scratch / "e7_preflight.json", preflight)
    print("preflight: " + json.dumps(preflight), flush=True)
    if result.parsed is None:
        return 2  # call_structured already backs off on 429; never start the batch on exhaustion.
    directory = processed_dir(DATASET)
    timings = json.loads((directory / "pipeline_timings.json").read_text())
    for name, stage in [("label", label_stage), ("group", group_stage), ("report", report_stage)]:
        started = perf_counter()
        out = stage(DATASET, settings, **({"timings": timings} if name == "report" else {"provider": "gemini"}))
        timings[name] = perf_counter() - started
        write_json_atomic(directory / "pipeline_timings.json", timings)
        print(name + ": " + json.dumps(out, default=str), flush=True)
        if name == "label":
            attempts = [json.loads(line) for line in (directory / "labels.jsonl").read_text().splitlines()]
            if any("429" in (attempt["error"] or "") for attempt in attempts):
                print("BLOCKED: persistent quota error; group stage not started.", flush=True)
                return 2
    return score(scratch)


def score(scratch: Path) -> int:
    from unwrapathon.io import write_json_atomic
    from unwrapathon.paths import processed_dir
    from unwrapathon.report.run_artifact import RunArtifact

    _, topics = load_fixtures()
    run = RunArtifact.model_validate_json((processed_dir(DATASET) / "run.json").read_text())
    truth = json.loads((scratch / "e7_truth.json").read_text())
    groups, recovered, mixed = [], set(), []
    for group in run.topics:
        counts = Counter(truth[tid]["topic"] for tid in group.theme_ids)
        topic, count = counts.most_common(1)[0]
        purity, coverage = count / len(group.theme_ids), count / STYLES_PER_TOPIC
        if purity >= .9 and coverage >= .8:
            recovered.add(topic)
        if len(counts) > 1:
            mixed.append(group.topic_id)
        groups.append({"group_id": group.topic_id, "themes": group.theme_ids,
                       "planted_topics": [topics[t] for t in sorted(counts)],
                       "label": group.label.label if group.label else None,
                       "verdict": group.verification.verdict.value if group.verification else None,
                       "purity": purity, "coverage": coverage})
    result = {"status": "PASS" if len(recovered) >= 7 and not mixed else "FAIL",
              "recovered": len(recovered), "total_topics": len(topics), "mixed_groups": mixed, "groups": groups}
    write_json_atomic(scratch / "e7_result.json", result)
    print(json.dumps(result, indent=2), flush=True)
    return 0 if result["status"] == "PASS" else 1


def measure_real(directory: Path, output: Path, *, embedder=None,
                 owner_overrides: bool = True, truth: Path | None = None) -> dict:
    """Read/reverify cached labels; no stage calls, label clients or input writes."""
    from unwrapathon.contracts import EvidenceRecord, Theme
    from unwrapathon.embed.model import ENCODING_SCHEME, Embedder
    from unwrapathon.ingest.near_dupe import is_countable
    from unwrapathon.ingest.spans import build_member_spans
    from unwrapathon.io import read_jsonl, write_json_atomic, write_jsonl_atomic
    from unwrapathon.label.models import LabelAttempt
    from unwrapathon.themes.groups import (
        ThemeGroup,
        apply_group_overrides,
        group_inputs,
        group_themes,
        grouping_algorithm,
    )
    from unwrapathon.verify.verifier import verify

    directory, output = directory.resolve(), output.resolve()
    if (output.is_relative_to(ROOT / "data") or output.is_relative_to(directory)
            or directory.is_relative_to(output)):
        raise ValueError("output must be outside data/ and disjoint from the input directory")
    if any((output / name).exists() for name in ("groups.jsonl", "e7_real_result.json")):
        raise ValueError("refusing to overwrite an existing grouping evaluation")
    inputs = group_inputs(directory)
    themes = read_jsonl(directory / "themes.jsonl", Theme)
    records = {r.record_id: r for r in read_jsonl(directory / "records.jsonl", EvidenceRecord)}
    raw = {rid: record.content_raw for rid, record in records.items()}
    label_path = directory / "labels.jsonl"
    finals = {a.theme_id: a for a in read_jsonl(label_path, LabelAttempt)} if label_path.exists() else {}
    for theme in themes:
        final = finals.get(theme.theme_id)
        theme.label = final.label if final else None
        theme.verification = (verify(final.label, theme.member_record_ids, raw,
                                     member_spans=build_member_spans(theme, records))
                              if final and final.label is not None else final.verification if final else None)
    stats = json.loads((directory / "embed_stats.json").read_text(encoding="utf-8"))
    embedder = embedder if embedder is not None else Embedder(model_name=stats["model_used"], fallback=None, batch_size=1)
    if embedder.model_name != stats["model_used"] or embedder.encoding_scheme != ENCODING_SCHEME:
        raise ValueError("Grouping requires the run's embedding model and single_text_v1 encoding")
    before = read_jsonl(directory / "groups.jsonl", ThemeGroup)
    corpus = np.load(directory / "block_embeddings.npy", allow_pickle=False)
    after = group_themes(themes, embedder, corpus_embeddings=corpus)
    after, owner_override = apply_group_overrides(after, themes, directory.name, enabled=owner_overrides)
    by_id = {theme.theme_id: theme for theme in themes}

    def counts(theme_ids):
        record_ids = {rid for tid in theme_ids for rid in by_id[tid].member_record_ids}
        return {"records": len(record_ids), "countable_records": sum(is_countable(records[rid]) for rid in record_ids),
                "blocks": len({bid for tid in theme_ids for bid in by_id[tid].member_block_ids})}

    def describe(groups):
        return [{"group_id": group.group_id, "label": group.label.label if group.label else None,
                 "verdict": group.verification.verdict.value if group.verification else None,
                 **counts(group.theme_ids),
                 "members": [{"theme_id": tid, "label": by_id[tid].label.label if by_id[tid].label else None,
                              **counts([tid]),
                              "verdict": by_id[tid].verification.verdict.value if by_id[tid].verification else None}
                             for tid in group.theme_ids]} for group in groups]

    prior_ids = {group.group_id for group in before}
    multi = [group.group_id for group in after if len(group.theme_ids) > 1]
    result = {"status": "OWNER_REVIEW_REQUIRED", "input_directory": str(directory), "inputs": inputs,
              "embedding_model": embedder.model_name, "encoding_scheme": embedder.encoding_scheme,
              "algorithm": grouping_algorithm(),
              "owner_override": owner_override,
              "api_calls": 0, "before": describe(before), "after": describe(after),
              "group_labels_required": multi, "new_group_labels_required": [gid for gid in multi if gid not in prior_ids],
              "note": "Membership-only output: no group labelling, bucket counts or temporal states computed. "
                      "Unchanged multi-member IDs may reuse a valid label cache in a later group-stage run."}
    if truth is not None:
        result["synthetic"] = score_memberships(after, json.loads(truth.read_text(encoding="utf-8")))
    if directory.name == "spotify_90d":
        result["real_checks"] = score_owner_granularity(after)
    if group_inputs(directory) != inputs:
        raise ValueError("grouping inputs changed during evaluation")
    write_jsonl_atomic(output / "groups.jsonl", after)
    write_json_atomic(output / "e7_real_result.json", result)
    print(json.dumps(result, indent=2), flush=True)
    return result


def score_memberships(groups, truth: dict) -> dict:
    """Score fresh offline memberships, never a stale copied run.json."""
    totals = Counter(row["topic"] for row in truth.values())
    ids = [tid for group in groups for tid in group.theme_ids]
    if len(ids) != len(set(ids)) or set(ids) != set(truth):
        raise ValueError("Synthetic groups must partition exactly the truth themes")
    recovered, mixed = set(), []
    for group in groups:
        counts = Counter(truth[tid]["topic"] for tid in group.theme_ids)
        if len(counts) > 1:
            mixed.append(group.group_id)
        for topic, count in counts.items():
            if count / len(group.theme_ids) >= .9 and count / totals[topic] >= .8:
                recovered.add(topic)
    return {"status": "PASS" if len(recovered) >= 7 and not mixed else "FAIL",
            "recovered": len(recovered), "total_topics": len(totals), "mixed_groups": mixed}


def score_owner_granularity(groups) -> dict:
    """R15's frozen 90d IDs are evaluation judgements, not algorithm features."""
    by_id = {tid: group.group_id for group in groups for tid in group.theme_ids}
    ads = ["th_0db8307f2c610bba", "th_5fa3b6be5604fc15", "th_7b1c754abe2617c4",
           "th_7c69c1a38619724c", "th_bd67700004b2c723", "th_cdf7b9447d019773", "th_f7afc9c9f59f1185"]
    podcast = "th_016d03a43a4ab1c0"
    praise = ["th_790bb2bed1c812ec", "th_6fb5dd96f24de899", "th_e2234406960bd775"]
    crashes = ["th_7e62a6da3253729c", "th_ead508ca555ba541"]
    guards = ["th_583c3b8997fd8f80", "th_aee8b42572598c0c"]
    required = set(ads + [podcast] + praise + crashes + guards)
    if not required <= by_id.keys():
        raise ValueError(f"R15 evaluation missing theme IDs: {sorted(required - by_id.keys())}")
    ads_count = len({by_id[tid] for tid in ads})
    forbidden = [(a, b) for a in crashes for b in guards if by_id[a] == by_id[b]]
    podcast_alone = next(g.theme_ids for g in groups if podcast in g.theme_ids) == [podcast]
    praise_merged = len({by_id[tid] for tid in praise}) == 1
    return {"numeric_status": "PASS" if ads_count <= 2 and not forbidden else "FAIL",
            "owner_requests_met": podcast_alone and praise_merged, "owner_signoff": "PENDING",
            "ads_premium_groups": ads_count, "podcast_singleton": podcast_alone,
            "appreciation_merged": praise_merged, "forbidden_merges": forbidden,
            "podcast_exclusion": "Owner decision R15: paid-podcast topic is not an ads/Premium variant for E7"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch-root", type=Path, default=DEFAULT_SCRATCH)
    parser.add_argument("--live", action="store_true", help="label, group, report and score (Gemini calls)")
    parser.add_argument("--score", action="store_true", help="re-score an existing run.json only")
    parser.add_argument("--load-env", action="store_true", help="load GEMINI_API_KEY from .env")
    parser.add_argument("--real-data", type=Path, help="offline before/after report from this processed directory")
    parser.add_argument("--output-dir", type=Path, help="new external directory for the offline report and groups.jsonl")
    parser.add_argument("--truth", type=Path, help="score offline memberships against this style-corpus truth JSON")
    parser.add_argument("--no-owner-overrides", action="store_true", help="measure the unchanged base algorithm")
    args = parser.parse_args(argv)
    if (args.truth is not None or args.no_owner_overrides) and args.real_data is None:
        parser.error("--truth and --no-owner-overrides require --real-data")
    if args.real_data is not None or args.output_dir is not None:
        if args.real_data is None or args.output_dir is None or args.live or args.score or args.load_env:
            parser.error("--real-data and --output-dir are required together; incompatible with --live/--score/--load-env")
        # Offline model loading for the CLI only; in-process callers keep their environment.
        for name in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY"):
            os.environ[name] = "1"
        options = {}
        if args.truth is not None:
            options["truth"] = args.truth
        if args.no_owner_overrides:
            options["owner_overrides"] = False
        result = measure_real(args.real_data, args.output_dir, **options)
        return int(isinstance(result, dict) and (result.get("synthetic", {}).get("status") == "FAIL"
                   or result.get("real_checks", {}).get("numeric_status") == "FAIL"))
    scratch = args.scratch_root.resolve()
    os.environ["UNWRAPATHON_DATA_DIR"] = str(scratch)  # paths.data_dir() reads this per call.
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    if args.load_env:
        from unwrapathon.config import load_env
        load_env()
    if args.score:
        return score(scratch)
    from unwrapathon.config import Settings
    settings = Settings(label_concurrency=1)  # Production min_records; serial calls for the free tier.
    prepare(scratch, settings)
    return live(scratch, settings) if args.live else 0


if __name__ == "__main__":
    raise SystemExit(main())
