"""Persist every attempt and honest run-level accounting."""

import asyncio
import hashlib
from collections import Counter
from time import perf_counter

from unwrapathon.config import Settings
from unwrapathon.contracts import Theme, Verdict
from unwrapathon.io import read_jsonl, write_json_atomic, write_jsonl_atomic
from unwrapathon.label.client import resolve_provider
from unwrapathon.label.run import label_themes, resolve_model
from unwrapathon.log import drain_fallbacks, get_logger
from unwrapathon.paths import processed_dir


def run_stage(dataset: str, settings: Settings | None = None, model: str | None = None, **kwargs) -> dict:
    settings = settings or Settings()
    provider = kwargs["provider"] = resolve_provider(settings, kwargs.get("provider"))
    model = resolve_model(settings, provider, model)
    started = perf_counter()
    # Ties labels to the membership they describe; the purity pass refuses stale labels.
    themes_sha256 = hashlib.sha256((processed_dir(dataset) / "themes.jsonl").read_bytes()).hexdigest()
    prefetch = kwargs.pop("prefetch", None)
    attempts = None
    if prefetch is not None:
        try:
            attempts = prefetch.take()
        except Exception as exc:  # noqa: BLE001 -- early work is optional; never publish stale attempts.
            get_logger(__name__).warning("Relabel overlap unavailable (%s); using ordinary labels", type(exc).__name__)
            prefetch.abort()
    if attempts is None:
        attempts = asyncio.run(label_themes(dataset, settings, model, **kwargs))
    first = {attempt.theme_id: attempt for attempt in attempts if attempt.attempt == 1}
    final = {attempt.theme_id: attempt for attempt in attempts}
    roots = {theme.theme_id for theme in read_jsonl(processed_dir(dataset) / "themes.jsonl", Theme)
             if theme.parent_theme_id is None}
    evaluated = [attempt for theme_id, attempt in final.items() if theme_id in roots]
    tokens = Counter()
    for attempt in attempts:
        if not attempt.cache_hit:
            tokens.update({key: value for key, value in attempt.usage.items()
                           if key.endswith("tokens") and isinstance(value, (int, float))})
    counts = lambda values: {verdict.value: sum(a.verification.verdict is verdict for a in values)
                             for verdict in Verdict}
    stats = {
        "provider": provider, "model_requested": model, "themes_sha256": themes_sha256,
        "after_attempt_1": counts(first.values()), "final_verdict_counts": counts(final.values()),
        "e5_rate": (sum(a.verification.verdict is Verdict.VERIFIED for a in evaluated) / len(evaluated)
                    if evaluated else 0.0),
        "e5_denominator": len(evaluated),
        "retries": sum(a.attempt == 2 for a in attempts),
        "refusals": sum(a.refusal_category is not None for a in attempts),
        "fallback_count": sum(a.fell_back for a in attempts),
        "models_served": dict(Counter(a.model_served for a in attempts if a.model_served)),
        "token_totals": dict(tokens), "api_calls": sum(a.api_calls for a in attempts),
        "cache_hits": sum(a.cache_hit for a in attempts),
        "skipped_small_children": sum(a.skipped_small_child for a in attempts),
        "wall_time_s": perf_counter() - started, "fallbacks": drain_fallbacks(),
    }
    root = processed_dir(dataset)
    write_jsonl_atomic(root / "labels.jsonl", attempts)
    write_json_atomic(root / "label_stats.json", stats)
    return stats
