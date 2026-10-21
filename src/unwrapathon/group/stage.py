"""Persist topic groups, their label attempts, and distinct-record bucket counts."""

import asyncio
import json
from collections import Counter
from time import perf_counter

from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord, Theme
from unwrapathon.embed.model import ENCODING_SCHEME, Embedder
from unwrapathon.io import read_jsonl, write_json_atomic, write_jsonl_atomic
from unwrapathon.label.models import LabelAttempt
from unwrapathon.label.run import label_groups, resolve_model
from unwrapathon.log import drain_fallbacks, get_logger, log_fallback
from unwrapathon.paths import processed_dir
from unwrapathon.temporal.buckets import bucketise
from unwrapathon.themes.groups import (
    TAU_GROUP,
    group_bucket_counts,
    group_inputs,
    group_themes,
    union_theme,
)
from unwrapathon.verify.verifier import verify


def run_stage(dataset: str, settings: Settings | None = None, model: str | None = None, *,
              provider: str | None = None, offline: bool = False, no_label_cache: bool = False,
              client=None, embedder=None) -> dict:
    settings = settings or Settings()
    started = perf_counter()
    directory = processed_dir(dataset)
    inputs = group_inputs(directory)  # The report drops topics when these files change later.
    themes = read_jsonl(directory / "themes.jsonl", Theme)
    records = {r.record_id: r for r in read_jsonl(directory / "records.jsonl", EvidenceRecord)}
    raw = {rid: record.content_raw for rid, record in records.items()}
    label_path = directory / "labels.jsonl"
    finals = {attempt.theme_id: attempt for attempt in read_jsonl(label_path, LabelAttempt)} if label_path.exists() else {}
    for theme in themes:
        final = finals.get(theme.theme_id)
        theme.label = final.label if final else None
        theme.verification = (verify(final.label, theme.member_record_ids, raw)
                              if final and final.label is not None else final.verification if final else None)
    embed_stats = json.loads((directory / "embed_stats.json").read_text(encoding="utf-8"))
    model_name = embed_stats["model_used"]
    embedder = embedder if embedder is not None else Embedder(model_name=model_name, fallback=None)
    if embedder.model_name != model_name or embedder.encoding_scheme != ENCODING_SCHEME:
        raise ValueError("Grouping requires the run's embedding model and single_text_v1 encoding")
    groups = group_themes(themes, embedder)
    if groups and all(len(group.theme_ids) == 1 for group in groups):
        log_fallback(get_logger(__name__), "topic grouping", "singleton-only grouping")
    temporal_path = directory / "temporal.json"
    temporal = json.loads(temporal_path.read_text(encoding="utf-8")) if temporal_path.exists() else {}
    grid = temporal.get("meta", {})
    if grid.get("bucket_seconds") is None or grid.get("origin") is None:
        sources = {record.source_type for record in records.values()}
        manifest = json.loads((directory / "dataset.json").read_text(encoding="utf-8"))
        source = manifest.get("source_type") or (next(iter(sources)) if len(sources) == 1 else None)
        buckets = bucketise(themes, list(records.values()), source, settings)
        grid = {"bucket_seconds": buckets.bucket_seconds, "origin": buckets.origin}
    by_id = {theme.theme_id: theme for theme in themes}
    for group in groups:
        group.bucket_counts = group_bucket_counts(union_theme(group, by_id).member_record_ids, records,
                                                  grid["bucket_seconds"], grid["origin"])
    groups = asyncio.run(label_groups(groups, themes, records, settings, model, provider=provider,
                                     offline=offline, no_label_cache=no_label_cache, client=client))
    attempts = [attempt for group in groups for attempt in group.label_attempts]
    stats = {
        "inputs": inputs, "tau_group": TAU_GROUP, "cut_metric": "cosine_similarity", "linkage": "average",
        "embedding_model": model_name, "encoding_scheme": ENCODING_SCHEME,
        "provider": provider or settings.label_provider,
        "model_requested": resolve_model(settings, provider or settings.label_provider, model),
        "groups": len(groups), "multi_member_groups": sum(len(group.theme_ids) > 1 for group in groups),
        "api_calls": sum(attempt.api_calls for attempt in attempts),
        "cache_hits": sum(attempt.cache_hit for attempt in attempts),
        "retries": sum(attempt.attempt == 2 for attempt in attempts),
        "models_served": dict(Counter(attempt.model_served for attempt in attempts if attempt.model_served)),
        "final_verdict_counts": dict(Counter(group.verification.verdict.value if group.verification else "UNLABELLED"
                                              for group in groups)),
        "bucket_seconds": grid["bucket_seconds"], "origin": grid["origin"],
        # PLAN-012 change 6 will feed these union counts into the gate and attach TemporalState.
        "state_source": None, "wall_time_s": perf_counter() - started, "fallbacks": drain_fallbacks(),
    }
    write_jsonl_atomic(directory / "groups.jsonl", groups)
    write_json_atomic(directory / "group_stats.json", stats)
    return stats
