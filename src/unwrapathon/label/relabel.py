"""Relabel purified themes as they become ready; publish only after snapshot validation."""

import asyncio
import hashlib
import json
import math
from collections import Counter
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event

from unwrapathon.contracts import EvidenceRecord, Theme
from unwrapathon.ingest.near_dupe import is_countable
from unwrapathon.io import read_jsonl
from unwrapathon.label.run import label_themes
from unwrapathon.paths import processed_dir
from unwrapathon.temporal.buckets import bucketise


class RelabelPrefetch:
    """One bounded async labeller consumes independent readiness futures.

    A child's membership also waits for its parent's survivors, and label_themes
    retains its normal parent-label dependency, cache, retries and verifier.
    Workers never write dataset artifacts. The ordinary label stage publishes
    their attempts only if memberships, evidence and bucket counts still match.
    """

    def __init__(self, dataset, settings, model=None, *, provider=None, bucket=None, client=None):
        import numpy as np

        from unwrapathon.themes.purity import block_records, unit_embeddings

        self.directory = processed_dir(dataset)
        self.enabled = settings.theme_purity_rule != "off" and not (self.directory / "purity_input.json").exists()
        self.executor = None
        self.loop = self.task = None
        self.stopped = Event()
        if not self.enabled:
            return
        self.settings = settings
        self.themes = read_jsonl(self.directory / "themes.jsonl", Theme)
        self.records = {r.record_id: r for r in read_jsonl(self.directory / "records.jsonl", EvidenceRecord)}
        self.embeddings = np.load(self.directory / "block_embeddings.npy", allow_pickle=False)
        self.block_ids = (self.directory / "block_ids.txt").read_text(encoding="utf-8").splitlines()
        source = json.loads((self.directory / "dataset.json").read_text(encoding="utf-8"))["source_type"]
        grid = bucketise([], list(self.records.values()), source, settings, bucket)
        self.record_buckets = {
            rid: str(math.floor((record.timestamp_source - grid.origin) / grid.bucket_seconds))
            for rid, record in self.records.items() if is_countable(record)
        }
        self.pins = {name: self._hash(name) for name in ("records.jsonl", "block_embeddings.npy", "block_ids.txt")}
        self.context = (block_records(list(self.records.values())),
                        {bid: i for i, bid in enumerate(self.block_ids)}, unit_embeddings(self.embeddings))
        self.by_id = {theme.theme_id: theme for theme in self.themes}
        self.ready = {tid: Future() for tid in self.by_id}
        self.decisions, self.resolved, self.counts = {}, {}, {}
        self.children = {}
        for theme in self.themes:
            self.children.setdefault(theme.parent_theme_id, []).append(theme.theme_id)
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="purity-relabel")

        async def run():
            self.loop, self.task = asyncio.get_running_loop(), asyncio.current_task()
            if self.stopped.is_set():
                return []
            return await label_themes(dataset, settings, model, provider=provider, client=client, inputs=self)

        self.future = self.executor.submit(lambda: asyncio.run(run()))

    def _hash(self, name):
        return hashlib.sha256((self.directory / name).read_bytes()).hexdigest()

    def complete(self, theme_id, decisions):
        """Called once all of this theme's first-pass judge batches are available."""
        if not self.enabled or self.stopped.is_set():
            return
        self.decisions[theme_id] = decisions
        theme = self.by_id[theme_id]
        self._release(theme_id)
        if theme.parent_theme_id is None:
            for child_id in self.children.get(theme_id, []):
                self._release(child_id)

    def _release(self, theme_id):
        from unwrapathon.themes.purity import purify_themes

        if self.ready[theme_id].done() or theme_id not in self.decisions:
            return
        theme = self.by_id[theme_id]
        parent_id = theme.parent_theme_id
        if parent_id is not None and parent_id not in self.decisions:
            return
        family = [theme] if parent_id is None else [self.by_id[parent_id], theme]
        output, _ = purify_themes(family, self.embeddings, self.block_ids, list(self.records.values()),
                                 self.settings, self.decisions, context=self.context)
        current = next((item for item in output if item.theme_id == theme_id), None)
        counts = dict(Counter(self.record_buckets[rid] for rid in set(current.member_record_ids)
                              if rid in self.record_buckets)) if current is not None else {}
        self.resolved[theme_id], self.counts[theme_id] = current, counts
        self.ready[theme_id].set_result((current, counts))

    def take(self):
        """Return attempts only for the exact snapshot published by purity and temporal."""
        if not self.enabled or self.stopped.is_set():
            return None
        if not all(future.done() for future in self.ready.values()):
            raise ValueError("Relabel readiness is incomplete")
        if any(self._hash(name) != digest for name, digest in self.pins.items()):
            raise ValueError("Relabel evidence changed")
        themes = read_jsonl(self.directory / "themes.jsonl", Theme)
        expected = {tid: theme.model_dump(mode="json") for tid, theme in self.resolved.items() if theme is not None}
        actual = {theme.theme_id: theme.model_dump(mode="json") for theme in themes}
        if actual != expected:
            changed = {tid: [key for key in expected.get(tid, {})
                             if actual.get(tid, {}).get(key) != expected[tid][key]]
                       for tid in actual.keys() | expected.keys() if actual.get(tid) != expected.get(tid)}
            raise ValueError(f"Relabel membership changed: {changed}")
        temporal = json.loads((self.directory / "temporal.json").read_text(encoding="utf-8"))
        if any(temporal["themes"][tid]["bucket_counts"] != self.counts[tid] for tid in expected):
            raise ValueError("Relabel temporal counts changed")
        return self.future.result()

    def abort(self):
        if self.stopped.is_set():
            return
        self.stopped.set()
        for future in getattr(self, "ready", {}).values():
            if not future.done():
                future.cancel()
        if self.loop is not None and not self.loop.is_closed():
            try:
                self.loop.call_soon_threadsafe(self.task.cancel)
            except RuntimeError:
                pass  # The labeller can finish between the closed check and scheduling.

    def close(self):
        if self.executor is not None:
            if not self.future.done():
                self.abort()
            self.executor.shutdown(wait=True, cancel_futures=True)
            self.executor = None
