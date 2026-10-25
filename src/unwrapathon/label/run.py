"""Two-phase bounded labelling with one verifier-driven correction attempt."""

import asyncio
import json

import numpy as np

from unwrapathon.config import Settings
from unwrapathon.contracts import (
    EvidenceRecord,
    Theme,
    ThemeLabel,
    Verdict,
    VerificationResult,
)
from unwrapathon.ingest.near_dupe import is_countable
from unwrapathon.ingest.spans import build_member_spans
from unwrapathon.io import read_jsonl
from unwrapathon.label.cache import cache_key, read_cached_request, write_cached
from unwrapathon.label.client import (
    PROVIDERS,
    CallResult,
    acall_structured,
    make_client,
    request_effort,
    resolve_provider,
)
from unwrapathon.label.models import LabelAttempt
from unwrapathon.label.prompt import (
    SYSTEM_PROMPT,
    build_group_prompt,
    build_theme_prompt,
)
from unwrapathon.label.schema import THEME_LABEL_SCHEMA, check_label_limits
from unwrapathon.log import get_logger, log_fallback
from unwrapathon.paths import processed_dir
from unwrapathon.verify.verifier import verify

logger = get_logger(__name__)


def resolve_model(settings: Settings, provider: str, model: str | None) -> str:
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown label provider: {provider}")
    return model or {"gemini": settings.gemini_label_model, "openai": settings.openai_label_model,
                     "anthropic": settings.label_model}[provider]


async def label_themes(
    dataset: str, settings: Settings, model: str | None = None, *,
    provider: str | None = None, limit: int | None = None, offline: bool = False,
    no_label_cache: bool = False, client=None, on_final=None, inputs=None,
) -> list[LabelAttempt]:
    """Label a snapshot; optional inputs release purified themes individually, without file writes."""
    provider = resolve_provider(settings, provider)
    model = resolve_model(settings, provider, model)
    if limit is not None and limit < 0:
        raise ValueError("limit must be nonnegative")
    if settings.label_concurrency is not None and settings.label_concurrency < 1:
        raise ValueError("label_concurrency must be positive")
    root = processed_dir(dataset)
    themes = inputs.themes if inputs is not None else read_jsonl(root / "themes.jsonl", Theme)
    records = (inputs.records if inputs is not None else
               {record.record_id: record for record in read_jsonl(root / "records.jsonl", EvidenceRecord)})
    raw_texts = {record_id: record.content_raw for record_id, record in records.items()}
    block_emb = inputs.embeddings if inputs is not None else np.load(root / "block_embeddings.npy", allow_pickle=False)
    block_ids = (inputs.block_ids if inputs is not None else
                 (root / "block_ids.txt").read_text(encoding="utf-8").splitlines())
    if (block_emb.ndim != 2 or len(block_ids) != len(block_emb)
            or len(set(block_ids)) != len(block_ids) or not np.isfinite(block_emb).all()):
        raise ValueError("block embeddings and IDs must be finite, unique and row-aligned")
    block_index = {block_id: index for index, block_id in enumerate(block_ids)}
    if len({theme.theme_id for theme in themes}) != len(themes):
        raise ValueError("theme IDs must be unique")
    temporal_path = root / "temporal.json"
    temporal = (json.loads(temporal_path.read_text(encoding="utf-8"))
                if inputs is None and temporal_path.exists() else {})

    def size(theme):
        return sum(is_countable(records[rid]) for rid in set(theme.member_record_ids) if rid in records)

    parents = sorted(
        (theme for theme in themes if theme.parent_theme_id is None and size(theme) >= settings.min_records),
        key=lambda theme: (-size(theme), theme.theme_id),
    )
    if limit is not None:
        parents = parents[:limit]
    parent_ids = {theme.theme_id for theme in parents}
    children = sorted((theme for theme in themes if theme.parent_theme_id in parent_ids),
                      key=lambda theme: theme.theme_id)
    semaphore = asyncio.Semaphore(settings.label_concurrency or max(1, len(parents) + len(children)))
    finals: dict[str, ThemeLabel | None] = {}
    resolved = {}
    owned_client = False

    async def request(prompt):
        nonlocal client, owned_client
        kwargs = {"provider": provider, "model": model, "system": SYSTEM_PROMPT, "user": prompt,
                  "schema": THEME_LABEL_SCHEMA, "effort": request_effort(settings, provider),
                  "thinking_level": settings.gemini_thinking_level,
                  "max_tokens": settings.label_max_output_tokens if provider == "openai" else 16000}
        key = cache_key(**kwargs)
        if not no_label_cache and (cached := read_cached_request(kwargs)) is not None:
            if cached.fell_back:
                log_fallback(logger, "label model", f"{model} -> {cached.model_served} (cached)")
            return cached, True
        if offline:
            return CallResult(error="offline"), False
        if client is None:
            client = make_client(provider, settings)
            owned_client = True
        result = await acall_structured(client, **kwargs)
        if not no_label_cache:
            try:
                write_cached(key, result)
            except (OSError, TypeError, ValueError) as exc:
                logger.warning("Could not write label cache (%s); keeping model answer", type(exc).__name__)
        return result, False

    async def one_theme(theme):
        if inputs is not None:
            theme, counts = await asyncio.wrap_future(inputs.ready[theme.theme_id])
            if theme is None:
                return []
            resolved[theme.theme_id] = theme
        else:
            counts = temporal.get("themes", {}).get(theme.theme_id, {}).get("bucket_counts")
        async with semaphore:
            parent_label = finals.get(theme.parent_theme_id)
            if theme.parent_theme_id is not None and size(theme) < 3:
                finals[theme.theme_id] = parent_label
                return [LabelAttempt(
                    theme_id=theme.theme_id, attempt=1, model_requested=model,
                    label=parent_label, skipped_small_child=True,
                    verification=VerificationResult(
                        verdict=Verdict.REJECTED, checked=0, passed=0,
                        explanation="Skipped child with fewer than 3 distinct countable member records; "
                                    "inherited parent label is not verified for this child.",
                    ),
                )]
            original = build_theme_prompt(theme, records, block_emb, block_index, parent_label, counts)
            prompt = original
            attempts = []
            member_spans = build_member_spans(theme, records)
            for number in (1, 2):
                try:
                    result, hit = await request(prompt)
                except Exception as exc:  # noqa: BLE001 -- Record construction/cache failures per theme.
                    # Construction failures (e.g. missing key) are per-theme, too.
                    result, hit = CallResult(error=f"client/cache error: {type(exc).__name__}"), False
                label = result.parsed
                verification = (verify(label, theme.member_record_ids, raw_texts,
                                       member_spans=member_spans) if label is not None
                                else VerificationResult(
                                    verdict=Verdict.REJECTED, checked=0, passed=0,
                                    explanation=(f"refusal: {result.refusal_category}"
                                                 if result.refusal_category else result.error or "unparseable output"),
                                ))
                warnings = check_label_limits(label) if label is not None else []
                for warning in warnings:
                    logger.warning("theme %s attempt %s: %s", theme.theme_id, number, warning)
                attempts.append(LabelAttempt(
                    theme_id=theme.theme_id, attempt=number, model_requested=model,
                    model_served=result.model_served, fell_back=result.fell_back,
                    stop_reason=result.stop_reason, refusal_category=result.refusal_category,
                    label=label, verification=verification, limit_warnings=warnings,
                    usage=result.usage, cache_hit=hit, error=result.error, api_calls=result.api_calls,
                ))
                if (number == 2 or verification.verdict is Verdict.VERIFIED
                        or result.refusal_category or (result.error and result.error != "unparseable output")):
                    break
                failures = [failure.model_dump(mode="json") for failure in verification.failures]
                correction = ("these quotes were not verbatim; copy exactly" if failures else
                              "Return valid JSON matching the schema, with three to five citations "
                              "copied exactly from distinct listed records.")
                prompt = (original + "\nVerification failures:\n" + json.dumps(failures, ensure_ascii=False)
                          + "\n" + verification.explanation
                          + "\n" + correction)
            finals[theme.theme_id] = attempts[-1].label
            if on_final is not None:
                try:
                    on_final(theme, attempts[-1])
                except Exception as exc:  # noqa: BLE001 -- an early start is optional; labels are not.
                    logger.warning("on_final for theme %s failed (%s); purity sends it later",
                                   theme.theme_id, type(exc).__name__)
            return attempts

    by_parent = {}
    for theme in children:
        by_parent.setdefault(theme.parent_theme_id, []).append(theme)

    async def family(parent):
        # A child waits for its own parent's label only, not for every parent (PLAN-020 A).
        first = await one_theme(parent)
        if not first:
            return first, [[] for _ in by_parent.get(parent.theme_id, [])]
        return first, await asyncio.gather(*(one_theme(child) for child in by_parent.get(parent.theme_id, [])))

    output = []
    try:
        families = await asyncio.gather(*(family(parent) for parent in parents))
        done = {child.theme_id: attempts for parent, (_, kids) in zip(parents, families, strict=True)
                for child, attempts in zip(by_parent.get(parent.theme_id, []), kids, strict=True)}
        # Purity can change relative sizes. Persist the ordinary final-membership order,
        # independently of readiness, completion order and the original root sizes.
        ordered = sorted(zip(parents, families, strict=True),
                         key=lambda item: (-size(resolved.get(item[0].theme_id, item[0])), item[0].theme_id))
        for _, (attempts, _) in ordered:
            output.extend(attempts)
        for child in children:  # Same output order as before: parents, then children.
            output.extend(done[child.theme_id])
    finally:
        if owned_client:
            if provider == "gemini":
                await client.aio.aclose()
                client.close()
            else:
                await client.close()
    return output


async def label_groups(groups, themes, records, settings: Settings, model: str | None = None, *,
                       provider: str | None = None, offline: bool = False,
                       no_label_cache: bool = False, client=None):
    """Label multi-member groups; singleton labels/verdicts are reused without a call.

    LabelAttempt.theme_id holds the group ID in this stage's separate history.
    Requests share the theme-label concurrency limit.
    """
    from unwrapathon.themes.groups import union_theme

    provider = resolve_provider(settings, provider)
    model = resolve_model(settings, provider, model)
    by_id = {theme.theme_id: theme for theme in themes}
    raw = {rid: record.content_raw for rid, record in records.items()}
    if settings.label_concurrency is not None and settings.label_concurrency < 1:
        raise ValueError("label_concurrency must be positive")
    semaphore = asyncio.Semaphore(settings.label_concurrency or max(1, len(groups)))
    owned = False

    async def one_group(group):
        nonlocal client, owned
        async with semaphore:
            group = group.model_copy(deep=True)
            if len(group.theme_ids) == 1:
                member = by_id[group.theme_ids[0]]
                group.label, group.verification = member.label, member.verification
                return group
            union = union_theme(group, by_id)
            member_spans = build_member_spans(union, records)
            original = build_group_prompt(group.group_id, [by_id[tid] for tid in group.theme_ids], records)
            prompt = original
            group.label_attempts = []
            for number in (1, 2):
                kwargs = {"provider": provider, "model": model, "system": SYSTEM_PROMPT,
                          "user": prompt, "schema": THEME_LABEL_SCHEMA,
                          "effort": request_effort(settings, provider),
                          "thinking_level": settings.gemini_thinking_level,
                          "max_tokens": settings.label_max_output_tokens if provider == "openai" else 16000}
                key = cache_key(**kwargs)
                result = read_cached_request(kwargs) if not no_label_cache else None
                hit = result is not None
                if result is None:
                    if offline:
                        result = CallResult(error="offline")
                    else:
                        try:
                            if client is None:
                                client, owned = make_client(provider, settings), True
                            result = await acall_structured(client, **kwargs)
                        except Exception as exc:  # noqa: BLE001 -- Never log SDK bodies or keys.
                            result = CallResult(error=f"client error: {type(exc).__name__}")
                        if not no_label_cache:
                            try:
                                write_cached(key, result)
                            except (OSError, TypeError, ValueError) as exc:
                                logger.warning("Could not write group label cache (%s); keeping model answer",
                                               type(exc).__name__)
                elif result.fell_back:
                    log_fallback(logger, "label model", f"{model} -> {result.model_served} (cached)")
                label = result.parsed
                verification = (verify(label, union.member_record_ids, raw,
                                       member_spans=member_spans) if label is not None
                                else VerificationResult(
                                    verdict=Verdict.REJECTED, checked=0, passed=0,
                                    explanation=(f"refusal: {result.refusal_category}" if result.refusal_category
                                                 else result.error or "unparseable output")))
                group.label_attempts.append(LabelAttempt(
                    theme_id=group.group_id, attempt=number, model_requested=model,
                    model_served=result.model_served, fell_back=result.fell_back,
                    stop_reason=result.stop_reason, refusal_category=result.refusal_category,
                    label=label, verification=verification,
                    limit_warnings=check_label_limits(label) if label is not None else [],
                    usage=result.usage, cache_hit=hit, error=result.error, api_calls=result.api_calls))
                group.label, group.verification = label, verification
                if (number == 2 or verification.verdict is Verdict.VERIFIED
                        or result.refusal_category or (result.error and result.error != "unparseable output")):
                    break
                failures = [failure.model_dump(mode="json") for failure in verification.failures]
                correction = ("these quotes were not verbatim; copy exactly" if failures else
                              "Return valid JSON matching the schema, with three to five citations "
                              "copied exactly from distinct listed records.")
                prompt = (original + "\nVerification failures:\n" + json.dumps(failures, ensure_ascii=False)
                          + "\n" + verification.explanation + "\n" + correction)
            return group

    try:
        return await asyncio.gather(*(one_group(group) for group in groups))
    finally:
        if owned:
            if provider == "gemini":
                await client.aio.aclose()
                client.close()
            else:
                await client.close()
