"""Post-label purity: frozen candidates, conservative judgements, stable identities."""

import hashlib
import json
import math
import random
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace
from threading import Lock

import numpy as np

from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord, Theme, Verdict
from unwrapathon.ingest.near_dupe import is_countable
from unwrapathon.ingest.spans import build_member_spans
from unwrapathon.io import (
    read_jsonl,
    write_bytes_atomic,
    write_json_atomic,
    write_jsonl_atomic,
)
from unwrapathon.label.models import LabelAttempt
from unwrapathon.log import get_logger, log_fallback
from unwrapathon.paths import processed_dir
from unwrapathon.themes.build import block_records
from unwrapathon.themes.rounds import (
    centroid,
    consolidation_embeddings,
    unit_embeddings,
)
from unwrapathon.verify.verifier import verify

logger = get_logger(__name__)


def parameters(settings):
    if settings.label_concurrency is not None and settings.label_concurrency < 1:
        raise ValueError("label_concurrency must be positive")
    if settings.theme_purity_concurrency is not None and settings.theme_purity_concurrency < 1:
        raise ValueError("theme_purity_concurrency must be positive")
    if settings.theme_purity_rule not in {"off", "llm_judge"}:
        raise ValueError("theme_purity_rule must be off or llm_judge")
    for name in ("theme_purity_percent", "theme_purity_reask_percent"):
        value = getattr(settings, name)
        if not math.isfinite(value) or not 0 <= value <= 100:
            raise ValueError(f"{name} must be in [0, 100]")
    if type(settings.theme_purity_batch_size) is not int or not 1 <= settings.theme_purity_batch_size <= 40:
        raise ValueError("theme_purity_batch_size must be in [1, 40]")
    if not math.isfinite(settings.theme_purity_min_interval) or settings.theme_purity_min_interval < 0:
        raise ValueError("theme_purity_min_interval must be nonnegative")
    return {"percent": settings.theme_purity_percent, "batch_size": settings.theme_purity_batch_size,
            "reask_percent": settings.theme_purity_reask_percent, "seed": settings.theme_purity_seed,
            "space": settings.consolidation_space, "min_records": settings.min_records}


def candidate_context(emb, block_ids, records, settings):
    """The judge-candidate inputs shared by every theme: row index, scoring space and texts."""
    parameters(settings)
    mapping = block_records(records)
    if len(block_ids) != len(emb) or len(set(block_ids)) != len(block_ids) or set(block_ids) != set(mapping):
        raise ValueError("Purity inputs must describe exactly the embedding rows")
    order = np.argsort(block_ids, kind="stable")
    index = {block_ids[i]: n for n, i in enumerate(order)}
    space = consolidation_embeddings(np.asarray(emb)[order], settings.consolidation_space)
    texts = {b.block_id: b.text for r in records for b in r.blocks}
    return index, space, texts


def theme_candidates(theme, context, settings):
    index, space, texts = context
    if (settings.theme_purity_rule == "off" or theme.label is None or theme.verification is None
            or theme.verification.verdict not in {Verdict.VERIFIED, Verdict.PARTIAL}):
        return []
    members = sorted(theme.member_block_ids)
    rows = space[[index[b] for b in members]]
    scores = rows @ centroid(rows) if members else []
    ranked = sorted(zip(scores, members, strict=True))
    count = math.ceil(len(members) * settings.theme_purity_percent / 100)
    return [
        {"theme_id": theme.theme_id, "block_id": bid, "cosine": float(score),
         "id": hashlib.sha256(f"{theme.theme_id}\0{bid}".encode()).hexdigest()[:24],
         "text": texts[bid]}
        for score, bid in ranked[:count]
    ]


def select_candidates(themes, emb, block_ids, records, settings):
    context = candidate_context(emb, block_ids, records, settings)
    return {theme.theme_id: theme_candidates(theme, context, settings)
            for theme in sorted(themes, key=lambda t: t.theme_id)}


def purify_themes(themes, emb, block_ids, records, settings, judgements=None, *, context=None):
    """A false removes a block from the theme whose label judged it, and its children.

    Each theme is judged against its own frozen label. A parent's false sends the
    block to noise; a child's false keeps it in the parent, whose broader topic it
    may still discuss. Children intersect their parent's survivors. Founding IDs
    survive, and unmodified themes retain their exact serialized form.
    """
    parameters(settings)
    meta = {"removed_blocks": 0, "themes": {}}
    if settings.theme_purity_rule == "off":
        return themes, meta
    mapping, index, unit = (context if context is not None else
                            (block_records(records), {bid: i for i, bid in enumerate(block_ids)},
                             unit_embeddings(emb)))
    rejected = {tid: {bid for bid, belongs in decisions.items() if belongs is False}
                for tid, decisions in (judgements or {}).items()}
    retained, output = {}, []
    parents = sorted((t for t in themes if t.parent_theme_id is None), key=lambda t: t.theme_id)
    children = sorted((t for t in themes if t.parent_theme_id is not None), key=lambda t: t.theme_id)
    assigned = [bid for t in parents for bid in t.member_block_ids]
    if len(set(assigned)) != len(assigned) or not set(assigned) <= set(index):
        raise ValueError("Top-level themes must have disjoint known block membership")
    for theme in parents + children:
        own = rejected.get(theme.theme_id, set())
        members = set(theme.member_block_ids) - own
        if theme.parent_theme_id is not None:
            members &= retained[theme.parent_theme_id]
        countable = {mapping[b].record_id for b in members if is_countable(mapping[b])}
        weak = len(countable) < settings.min_records
        direct = len(set(theme.member_block_ids) & own)
        if weak:
            members = set()
        retained[theme.theme_id] = members
        removed = len(theme.member_block_ids) - len(members)
        meta["themes"][theme.theme_id] = {
            "before": len(theme.member_block_ids), "after": len(members), "removed": removed,
            "rejected_blocks": direct, "dropped_below_min_records": weak,
            "countable_after_judge": len(countable),
        }
        if theme.parent_theme_id is None:
            meta["removed_blocks"] += removed
        if not members:
            continue
        if not removed:
            output.append(theme)
            continue
        members = sorted(members)
        output.append(theme.model_copy(update={
            "member_block_ids": members,
            "member_record_ids": sorted({mapping[b].record_id for b in members}),
            "centroid": centroid(unit[[index[b] for b in members]]).tolist(),
            "bucket_counts": {}, "state": None, "label": None, "verification": None,
        }))
    by_id = {t.theme_id: t for t in output}
    return [by_id[t.theme_id] for t in themes if t.theme_id in by_id], meta


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def labels_hash(directory):
    """The themes.jsonl hash the label stage labelled; founding IDs alone recur across rebuilds."""
    path = directory / "label_stats.json"
    return json.loads(path.read_text(encoding="utf-8")).get("themes_sha256") if path.exists() else None


def load_inputs(dataset, settings):
    directory = processed_dir(dataset)
    records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    themes = read_jsonl(directory / "themes.jsonl", Theme)
    emb = np.load(directory / "block_embeddings.npy", allow_pickle=False)
    ids = (directory / "block_ids.txt").read_text(encoding="utf-8").splitlines()
    meta_path = directory / "themes_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    settings = replace(settings, consolidation_space=meta.get("consolidation_space", settings.consolidation_space))
    labels_path = directory / "labels.jsonl"
    finals = ({a.theme_id: a for a in read_jsonl(labels_path, LabelAttempt)}
              if labels_path.exists() else {})
    by_record = {r.record_id: r for r in records}
    raw = {r.record_id: r.content_raw for r in records}
    labelled = [labelled_theme(theme, finals.get(theme.theme_id), by_record, raw) for theme in themes]
    return directory, themes, labelled, emb, ids, records, settings, meta


def labelled_theme(theme, final, by_record, raw):
    """The theme as the judge sees it: its final label, re-verified, or none."""
    current = theme.model_copy(deep=True)
    current.label = final.label if final else None
    current.verification = (verify(final.label, theme.member_record_ids, raw,
                                   member_spans=build_member_spans(theme, by_record))
                            if final and final.label and not final.skipped_small_child
                            and final.verification.verdict in {Verdict.VERIFIED, Verdict.PARTIAL} else None)
    return current


class JudgePrefetch:
    """Sends a theme's first-pass judge batches as soon as its final label lands.

    The label stage calls on_final per theme; run_stage then consumes these answers
    by cache key instead of sending again. The requests are built by the same code,
    and the answers go through the same Judge and content-addressed cache, so
    purity.json, the themes and the hub's answer count are unchanged; only the start
    time moves earlier. A key that does not match is simply sent again by the stage.
    """

    def __init__(self, dataset, settings, model=None, *, provider=None, client=None):
        from unwrapathon.label.client import resolve_provider
        from unwrapathon.label.purity_judge import Judge, judge_provider
        from unwrapathon.label.run import resolve_model

        directory = processed_dir(dataset)
        self.futures, self.lock, self.executor = {}, Lock(), None
        # A snapshot means a resumed or stale generation: its requests are not these.
        self.enabled = settings.theme_purity_rule != "off" and not (directory / "purity_input.json").exists()
        if not self.enabled:
            return
        records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
        emb = np.load(directory / "block_embeddings.npy", allow_pickle=False)
        ids = (directory / "block_ids.txt").read_text(encoding="utf-8").splitlines()
        meta_path = directory / "themes_meta.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        self.settings = replace(settings, consolidation_space=meta.get("consolidation_space",
                                                                         settings.consolidation_space))
        self.provider = judge_provider(resolve_provider(self.settings, provider))
        self.model = resolve_model(self.settings, self.provider, model)
        self.context = candidate_context(emb, ids, records, self.settings)
        self.by_record = {r.record_id: r for r in records}
        self.raw = {r.record_id: r.content_raw for r in records}
        self.judge = Judge(self.settings, client=client, provider=self.provider)
        self.executor = ThreadPoolExecutor(max_workers=self.settings.theme_purity_concurrency or 256)

    def on_final(self, theme, final):
        if not self.enabled:
            return
        from unwrapathon.label.cache import cache_key
        from unwrapathon.label.purity_judge import batches, request_kwargs

        current = labelled_theme(theme, final, self.by_record, self.raw)
        rows = theme_candidates(current, self.context, self.settings)
        for batch in batches(rows, self.settings.theme_purity_batch_size):
            kwargs = request_kwargs(current, batch, self.settings, self.model, provider=self.provider)
            with self.lock:
                key = cache_key(**kwargs)
                if key not in self.futures:
                    self.futures[key] = self.executor.submit(self.judge.request, kwargs)

    def take(self, key):
        with self.lock:
            return self.futures.pop(key, None)

    def close(self):
        if self.executor is not None:
            self.executor.shutdown(wait=True, cancel_futures=True)
            self.executor = None


def spotcheck(rows, themes, path, seed):
    """Round-robin themes within each verdict; report shortages instead of inventing rows."""
    rng = random.Random(seed)
    selected, counts = [], {}
    for verdict in (False, True):
        pools = defaultdict(list)
        for row in rows:
            if row["belongs"] is verdict:
                pools[row["theme_id"]].append(row)
        for pool in pools.values():
            rng.shuffle(pool)
        names = sorted(pools)
        rng.shuffle(names)
        chosen = []
        while len(chosen) < 15 and any(pools.values()):
            for name in names:
                if pools[name] and len(chosen) < 15:
                    chosen.append(pools[name].pop())
        counts[str(verdict).lower()] = len(chosen)
        selected.extend(chosen)
    labels = {t.theme_id: t.label.label if t.label else "unlabelled" for t in themes}
    parts = ["# Purity owner spot-check\n", f"Requested 15 false + 15 true; available sample: {counts}.\n"]
    for row in selected:
        parts.append(f"\n## {row['theme_id']} / {labels[row['theme_id']]}\n"
                     f"Block: {row['block_id']} | belongs: {str(row['belongs']).lower()}\n\n"
                     + row["text"] + "\n")
    payload = "".join(parts).encode("utf-8")
    write_bytes_atomic(path, lambda stream: stream.write(payload))
    return counts


def empty_temporal(dataset, settings, bucket=None):
    """The existing detector rejects zero themes; publish an empty, honest grid instead."""
    from unwrapathon.temporal.buckets import bucketise

    directory = processed_dir(dataset)
    records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    source = json.loads((directory / "dataset.json").read_text(encoding="utf-8"))["source_type"]
    grid = bucketise([], records, source, settings, bucket)
    write_json_atomic(directory / "temporal.json", {
        "meta": {"bucket_seconds": grid.bucket_seconds, "origin": grid.origin,
                 "latest_bucket": grid.latest_bucket, "N": grid.N.tolist()},
        "themes": {}, "fallbacks": ["FALLBACK: purity: no themes survived; temporal detector not run"],
    })


def run_stage(dataset: str, settings: Settings, model=None, *, offline=False, client=None, provider=None,
              prefetch: JudgePrefetch | None = None, relabel=None):
    from unwrapathon.label.cache import cache_key
    from unwrapathon.label.client import resolve_provider
    from unwrapathon.label.purity_judge import (
        Judge,
        agreement,
        batches,
        judge_provider,
        parse_answer,
        reask_sample,
        request_kwargs,
    )
    from unwrapathon.label.run import resolve_model

    params = parameters(settings)
    directory = processed_dir(dataset)
    if settings.theme_purity_rule == "off":
        return {"rule": "off", "status": "off", "removed_blocks": 0}
    directory, original, labelled, emb, ids, records, settings, theme_meta = load_inputs(dataset, settings)
    params = parameters(settings)
    provider = judge_provider(resolve_provider(settings, provider))
    model = resolve_model(settings, provider, model)
    pins = {name: file_hash(directory / name) for name in
            ("records.jsonl", "block_embeddings.npy", "block_ids.txt")}
    current_hash = file_hash(directory / "themes.jsonl")
    snapshot_path = directory / "purity_input.json"
    result_path = directory / "purity.json"
    previous = json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else {}
    if snapshot_path.exists():
        snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
        if (snapshot["pins"] != pins or snapshot["parameters"] != params or snapshot["model"] != model
                or current_hash not in {snapshot["themes_sha256"], previous.get("output_sha256")}):
            raise ValueError("Purity generation changed; rebuild themes and labels before a new pass")
        if previous.get("status") == "complete" and previous.get("output_sha256") == current_hash:
            return previous
        original = [Theme.model_validate(t) for t in snapshot["themes"]]
        labelled = [Theme.model_validate(t) for t in snapshot["labelled"]]
    else:
        if labels_hash(directory) != current_hash:
            raise ValueError("labels.jsonl does not describe the current themes.jsonl; re-run the label stage first")
        snapshot = {"pins": pins, "parameters": params, "model": model, "themes_sha256": current_hash,
                    "themes": [t.model_dump(mode="json") for t in original],
                    "labelled": [t.model_dump(mode="json") for t in labelled]}
        write_json_atomic(snapshot_path, snapshot)
    candidates = select_candidates(labelled, emb, ids, records, settings)
    by_id = {t.theme_id: t for t in labelled}
    meta = {"rule": "llm_judge", "version": 2, "parameters": params, "model": model,
            "provider": provider, "id_policy": "stable_founding_ids", "status": "judging",
            "input_sha256": snapshot["themes_sha256"], "themes": {}, "batches": [], "fallbacks": []}
    for theme_id, rows in candidates.items():
        meta["themes"][theme_id] = {
            "candidates": len(rows), "judged": 0, "removed": 0, "missing_id_count": 0,
            "unknown_id_count": 0, "duplicate_id_count": 0, "unparseable_count": 0,
            "judgements": [],
        }
    # One judge shares its SDK client, pacer and counters across a bounded pool (PLAN-020 A).
    batch_count = sum(len(batches(rows, settings.theme_purity_batch_size)) for rows in candidates.values())
    concurrency = min(settings.theme_purity_concurrency or max(1, batch_count), max(1, batch_count))
    prefetched = prefetch is not None and prefetch.enabled and not offline
    # The prefetch's Judge made the early calls, so its counters stay the stage's counters.
    judge = prefetch.judge if prefetched else Judge(settings, offline=offline, client=client, provider=provider)
    executor = ThreadPoolExecutor(max_workers=concurrency)
    first, comparisons, rechecks = [], [], []
    quota = False

    def ask(theme_id, batch, response, reask=False):
        nonlocal quota
        result, key, batch_quota = response
        quota |= batch_quota
        if batch_quota and relabel is not None:
            relabel.abort()
        decisions, diagnostic = parse_answer(result, {r["id"] for r in batch})
        meta["batches"].append({"theme_id": theme_id, "reask": reask, "cache_key": key,
                                 "model_served": result.model_served if result else None,
                                 "error": result.error if result else "offline", **diagnostic})
        if any(diagnostic.values()):
            logger.warning("purity %s reask=%s: %s; unresolved blocks stay", theme_id, reask, diagnostic)
        return decisions, diagnostic

    def ask_batches(grouped, reask=False):
        # The pool keeps `concurrency` requests in flight; results are consumed in
        # submission order, so purity.json is deterministic. After a quota answer the
        # judge sends nothing more, and later batches come back unresolved.
        work = [(tid, batch) for tid, rows in grouped.items()
                for batch in batches(rows, settings.theme_purity_batch_size)]
        pending = []
        for tid, batch in work:
            kwargs = request_kwargs(by_id[tid], batch, settings, model, reask=reask, provider=provider)
            early = prefetch.take(cache_key(**kwargs)) if prefetched and not reask else None
            pending.append(early or executor.submit(judge.request, kwargs))
        if relabel is not None and not reask:
            # Release fast themes immediately, even when an earlier-submitted batch is
            # slow. Keep the canonical processing below for diagnostics and re-asks.
            remaining = {tid: len(batches(rows, settings.theme_purity_batch_size))
                         for tid, rows in grouped.items()}
            decisions_by_theme = defaultdict(dict)
            for tid, count in remaining.items():
                if not count:
                    relabel.complete(tid, {})
            positions = {future: i for i, future in enumerate(pending)}
            for future in as_completed(pending):
                tid, batch = work[positions[future]]
                result, _, batch_quota = future.result()
                if batch_quota:
                    relabel.abort()
                decisions, _ = parse_answer(result, {row["id"] for row in batch})
                decisions_by_theme[tid].update({row["block_id"]: decisions[row["id"]]
                                                for row in batch if row["id"] in decisions})
                remaining[tid] -= 1
                if not remaining[tid]:
                    relabel.complete(tid, decisions_by_theme[tid])
        for (tid, batch), future in zip(work, pending):
            decisions, diagnostic = ask(tid, batch, future.result(), reask=reask)
            yield tid, batch, decisions, diagnostic

    try:
        for theme_id, batch, decisions, diagnostic in ask_batches(candidates):
            summary = meta["themes"][theme_id]
            for key, count in diagnostic.items():
                summary[key] += count
            for row in batch:
                verdict = decisions.get(row["id"])
                summary["judgements"].append({"block_id": row["block_id"], "belongs": verdict,
                                               "effective_belongs": verdict is not False})
                if verdict is not None:
                    first.append({**row, "belongs": verdict})
                    summary["judged"] += 1
        sample = reask_sample(first, settings)
        meta["agreement_sample"] = [{"theme_id": r["theme_id"], "block_id": r["block_id"]} for r in sample]
        grouped = defaultdict(list)
        for row in sample:
            grouped[row["theme_id"]].append(row)
        if not quota:
            for theme_id, batch, decisions, _ in ask_batches(dict(sorted(grouped.items())), reask=True):
                comparisons.extend((r["belongs"], decisions[r["id"]]) for r in batch if r["id"] in decisions)
                rechecks.extend({"theme_id": theme_id, "block_id": r["block_id"],
                                 "first_belongs": r["belongs"], "reask_belongs": decisions.get(r["id"])}
                                for r in batch)
    finally:
        executor.shutdown(wait=True, cancel_futures=True)
        if prefetch is not None:
            prefetch.close()  # Before judge.close(): unconsumed early calls still use its client.
        judge.close()
    offline_misses = judge.offline_misses
    meta.update(api_calls=judge.api_calls, cache_hits=judge.cache_hits, offline_misses=offline_misses,
                agreement=agreement(comparisons), rechecks=rechecks)
    if offline_misses:
        message = f"offline judge cache misses: {offline_misses}; unresolved blocks kept"
        log_fallback(logger, "purity", message)
        meta["fallbacks"].append("FALLBACK: purity: " + message)
    if quota:
        meta["status"] = "quota_stop"
        write_json_atomic(result_path, meta)
        logger.warning("Purity quota stop; membership unchanged. Resume --from purity from cached answers.")
        return meta
    decisions = defaultdict(dict)
    for row in first:
        decisions[row["theme_id"]][row["block_id"]] = row["belongs"]
    output, effect = purify_themes(original, emb, ids, records, settings, decisions)
    for tid, row in effect["themes"].items():
        meta["themes"][tid].update(row)
    meta["removed_blocks"] = effect["removed_blocks"]
    if any(file_hash(directory / name) != pin for name, pin in pins.items()) or file_hash(
            directory / "themes.jsonl") != current_hash:
        raise ValueError("Purity inputs changed while judging; refusing publication")
    meta["spotcheck"] = spotcheck(first, labelled, directory / "purity_spotcheck.md", settings.theme_purity_seed)
    # Record both acceptable hashes before publication, so an interrupted write is resumable.
    output_bytes = "".join(json.dumps(t.model_dump(mode="json"), ensure_ascii=False) + "\n"
                           for t in output).encode("utf-8")
    meta["output_sha256"] = (hashlib.sha256(output_bytes).hexdigest() if output != original
                             else snapshot["themes_sha256"])
    meta["status"] = "publishing"
    write_json_atomic(result_path, meta)
    # Invalidate derived artifacts before changing membership, never publish stale quotes/counts.
    if output != original:
        # ask_cache.json is not tied to a run hash, so its answers could cite removed reviews.
        for name in ("labels.jsonl", "label_stats.json", "temporal.json", "groups.jsonl", "group_stats.json",
                     "run.json", "ask_cache.json"):
            (directory / name).unlink(missing_ok=True)
        write_jsonl_atomic(directory / "themes.jsonl", output)
    meta["output_sha256"] = file_hash(directory / "themes.jsonl")
    meta["status"] = "offline_partial" if offline_misses else "complete"
    failed = sum(b["error"] not in {None, "offline", "unparseable output"} for b in meta["batches"])
    if failed:
        meta["status"] = "retry_pending"
        message = f"{failed} judge batches failed; their blocks were kept"
        log_fallback(logger, "purity", message)
        meta["fallbacks"].append("FALLBACK: purity: " + message)
    parents = [t for t in output if t.parent_theme_id is None]
    assigned = {bid for t in parents for bid in t.member_block_ids}
    theme_meta.update(n_blocks=len(ids), n_themes=len(parents), n_children=len(output) - len(parents),
                      noise_frac=1 - len(assigned) / len(ids) if ids else 0.0,
                      purity={k: v for k, v in meta.items()
                              if k not in {"themes", "batches", "agreement_sample", "rechecks"}})
    theme_meta["fallbacks"] = list(dict.fromkeys(theme_meta.get("fallbacks", []) + meta["fallbacks"]))
    write_json_atomic(directory / "themes_meta.json", theme_meta)
    write_json_atomic(result_path, meta)
    return meta
