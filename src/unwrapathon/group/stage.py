"""Persist topic groups, their label attempts, and distinct-record bucket counts."""

import asyncio
import json
from collections import Counter
from time import perf_counter

import numpy as np

from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord, Theme
from unwrapathon.embed.cache import EmbeddingCache
from unwrapathon.embed.model import ENCODING_SCHEME, Embedder
from unwrapathon.embed.openai_model import MODEL as OPENAI_MODEL
from unwrapathon.ingest.spans import build_member_spans
from unwrapathon.io import read_jsonl, write_json_atomic, write_jsonl_atomic
from unwrapathon.label.client import resolve_provider
from unwrapathon.label.models import LabelAttempt
from unwrapathon.label.run import label_groups, resolve_model
from unwrapathon.log import drain_fallbacks, get_logger, log_fallback
from unwrapathon.paths import processed_dir
from unwrapathon.temporal.buckets import bucketise
from unwrapathon.temporal.stage import _load_params, group_states
from unwrapathon.themes.groups import (
    TAU_GROUP,
    apply_group_overrides,
    cap_topics,
    group_bucket_counts,
    group_inputs,
    group_themes,
    grouping_algorithm,
    temporal_pin,
    union_theme,
)
from unwrapathon.verify.verifier import verify


class _CachedGroupEmbedder:
    """Batch both label views within the provider's existing request limits."""

    def __init__(self, encoder, cache):
        self.encoder, self.cache = encoder, cache

    def encode(self, texts):
        return self.cache.get_or_encode(texts, self.encoder)

    def encode_views(self, titles, full):
        rows = self.encode(titles + full)
        return rows[:len(titles)], rows[len(titles):]


def run_stage(dataset: str, settings: Settings | None = None, model: str | None = None, *,
              provider: str | None = None, offline: bool = False, no_label_cache: bool = False,
              client=None, embedder=None, owner_overrides: bool = True) -> dict:
    settings = settings or Settings()
    started = perf_counter()
    provider = resolve_provider(settings, provider)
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
        theme.verification = (verify(final.label, theme.member_record_ids, raw,
                                     member_spans=build_member_spans(theme, records))
                              if final and final.label is not None else final.verification if final else None)
    embed_stats = json.loads((directory / "embed_stats.json").read_text(encoding="utf-8"))
    model_name = embed_stats["model_used"]
    embedder = embedder if embedder is not None else Embedder(model_name=model_name, fallback=None)
    scheme = embed_stats.get("encoding_scheme", ENCODING_SCHEME)
    if embedder.model_name != model_name or embedder.encoding_scheme != scheme:
        raise ValueError("Grouping requires the run's embedding model and encoding scheme")
    if model_name == OPENAI_MODEL:
        embedder.offline = offline
        cache = EmbeddingCache(model_name, encoding_scheme=scheme)
        embedder = _CachedGroupEmbedder(embedder, cache)
    corpus_path = directory / "block_embeddings.npy"
    if not corpus_path.exists():
        raise FileNotFoundError(f"Grouping needs {corpus_path.name} as its corpus reference; rerun embed")
    corpus = np.load(corpus_path, allow_pickle=False)
    groups = group_themes(themes, embedder, corpus_embeddings=corpus)
    groups, owner_override = apply_group_overrides(groups, themes, dataset, enabled=owner_overrides)
    if groups and all(len(group.theme_ids) == 1 for group in groups):
        log_fallback(get_logger(__name__), "topic grouping", "singleton-only grouping")
    # Labels first: the topic cap merges on them, then counts and states use the final topics.
    groups = asyncio.run(label_groups(groups, themes, records, settings, model, provider=provider,
                                     offline=offline, no_label_cache=no_label_cache, client=client))
    # The cap can replace groups, but their paid requests still belong to this stage.
    attempts = [attempt for group in groups for attempt in group.label_attempts]
    cap_started = perf_counter()
    groups, topic_cap = cap_topics(groups, themes, records, embedder, corpus_embeddings=corpus,
                                   cap=settings.topic_cap, floor=settings.topic_merge_floor)
    topic_cap["seconds"] = perf_counter() - cap_started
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
    state_source = None
    if temporal and "N" in grid:
        # N includes noise/unassigned records and must not be summed from themes.
        traffic = grid["N"]
        n = np.zeros((len(groups), len(traffic)), dtype=np.int64)
        for i, group in enumerate(groups):
            for t, count in group.bucket_counts.items():
                if t >= len(traffic):
                    raise ValueError("Topic counts exceed the temporal bucket grid; rerun temporal")
                n[i, t] = count
        if "gate_params" not in grid:
            # Older snapshots may lack params, but use the same deployment loader.
            params, state_source, _ = _load_params(settings)
            deployment = {"gate_params": params.to_dict(), "gate_source": state_source}
        else:
            deployment = grid
            state_source = grid["gate_source"]
        states = group_states(n, traffic, grid["bucket_seconds"], grid["origin"], settings,
                              deployment=deployment)
        for group, state in zip(groups, states, strict=True):
            group.state = state
    else:
        log_fallback(get_logger(__name__), "topic state",
                     "temporal.json missing or without N; states unavailable")
    offline_missing = [group.group_id for group in groups
                       if any(attempt.error == "offline" for attempt in group.label_attempts)]
    if offline_missing:
        log_fallback(get_logger(__name__), "topic labels",
                     f"offline cache misses; live relabel required for {', '.join(offline_missing)}")
    stats = {
        "inputs": inputs, "algorithm": grouping_algorithm(), "tau_group": TAU_GROUP,
        "owner_override": owner_override, "topic_cap": topic_cap,
        "cut_metric": "cosine_similarity", "linkage": "centroid",
        "embedding_model": model_name, "encoding_scheme": scheme,
        "provider": provider,
        "model_requested": resolve_model(settings, provider, model),
        "groups": len(groups), "multi_member_groups": sum(len(group.theme_ids) > 1 for group in groups),
        "api_calls": sum(attempt.api_calls for attempt in attempts),
        "cache_hits": sum(attempt.cache_hit for attempt in attempts),
        "retries": sum(attempt.attempt == 2 for attempt in attempts),
        "models_served": dict(Counter(attempt.model_served for attempt in attempts if attempt.model_served)),
        "final_verdict_counts": dict(Counter(group.verification.verdict.value if group.verification else "UNLABELLED"
                                              for group in groups)),
        "bucket_seconds": grid["bucket_seconds"], "origin": grid["origin"],
        "state_source": state_source,
        # The report drops states computed on another temporal grid or gate (temporal-only re-run).
        "temporal_pin": temporal_pin(grid),
        "wall_time_s": perf_counter() - started, "fallbacks": drain_fallbacks(),
    }
    write_jsonl_atomic(directory / "groups.jsonl", groups)
    write_json_atomic(directory / "group_stats.json", stats)
    return stats
