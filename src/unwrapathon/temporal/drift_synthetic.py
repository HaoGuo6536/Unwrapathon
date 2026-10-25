"""Real-encoded PLAN-005 templates, seeded drift panels and pooled E10 metrics."""

import hashlib
import json
import runpy
from pathlib import Path

import numpy as np
from scipy.special import expit

from unwrapathon.embed.model import Embedder
from unwrapathon.temporal.centroids import BURN_IN, centre_series
from unwrapathon.temporal.train import wilson
from unwrapathon.temporal.vector_gate import shifting_flags

TRAIN_SEEDS = [1, *range(200, 208)]
VALIDATION_SEEDS = list(range(3, 107))
HELDOUT_SEEDS = list(range(8000, 8064))
# PLAN-022: fresh held-out seeds for the OpenAI replication; 8000-8063 are spent on BGE.
OPENAI_HELDOUT_SEEDS = list(range(9000, 9064))
KINDS = ("full", "partial", "within", "blip", "control")
BGE_MODEL = "BAAI/bge-small-en-v1.5"


def encoded_templates(directory: Path, model: str = BGE_MODEL):
    """Explicit fixture path, no sys.path changes; fallback is disabled."""
    fixture = Path(__file__).resolve().parents[3] / "tests/fixtures/synthetic_topics.py"
    templates = runpy.run_path(str(fixture))["TEMPLATES"]
    devices = ("on my phone", "on my tablet", "on my laptop", "on my desktop")
    times = ("today", "this morning", "this evening", "yesterday", "this week",
             "since Monday", "over the weekend", "after lunch", "before work", "at night")
    texts = [template.format(slot=f"{device} {time}") for topic in templates
             for template in topic for device in devices for time in times]
    embedder = Embedder(model, fallback=None, batch_size=1)
    # BGE metadata stays byte-identical, so the frozen v2 bank still validates.
    meta = {"model": model, "encoding_scheme": embedder.encoding_scheme,
            "fixture_sha256": hashlib.sha256(fixture.read_bytes()).hexdigest(),
            "texts_sha256": hashlib.sha256(json.dumps(texts).encode()).hexdigest()}
    target = directory / "template_encodings.npz"
    if target.exists():
        with np.load(target, allow_pickle=False) as cache:
            if json.loads(str(cache["metadata"])) != meta:
                raise ValueError("template cache provenance mismatch; do not overwrite")
            return cache["vectors"].copy(), meta
    vectors = embedder.encode(texts).reshape(8, 5, 40, -1)
    np.savez_compressed(target, vectors=vectors, texts=np.asarray(texts),
                        metadata=np.asarray(json.dumps(meta, sort_keys=True)))
    return vectors, meta


def label_rule(kinds, starts, lengths, T):
    labels = np.zeros((len(kinds), T), bool)
    midpoints = starts + (lengths + 1) // 2 - 1
    ends = starts + lengths - 1
    for i, kind in enumerate(kinds):
        if kind in ("full", "partial", "within"):
            labels[i, midpoints[i]:ends[i] + 3] = True
    return labels, midpoints, ends


def make_panel(bank, seed, K=50, T=64, *, blocks=None):
    """Original E10 panel; optional block capture consumes no extra RNG draws."""
    if K < 5 or K % 5 or T < 56 or np.ndim(bank) != 4 or bank.shape[:2] != (8, 5):
        raise ValueError("need K multiple of five, T>=56 and eight five-template topics")
    rng = np.random.default_rng(seed)
    kinds = np.asarray(KINDS)[rng.permutation(np.arange(K) % 5)]
    N = np.rint(1000 * (1 + .15 * np.sin(2 * np.pi * np.arange(T) / 7)
                        + rng.uniform(-.05, .05, T))).astype(np.int64)
    means = np.exp(rng.uniform(np.log(8), np.log(60), K))
    n = rng.poisson(means[:, None] * N / 1000)
    starts, lengths = rng.integers(24, 40, K), rng.integers(4, 11, K)
    lengths[kinds == "blip"] = 1
    labels, midpoints, ends = label_rule(kinds, starts, lengths, T)
    mixture = np.zeros((K, T))
    raw = np.full((K, T, bank.shape[-1]), np.nan)
    for i, kind in enumerate(kinds):
        source = int(rng.integers(8))
        target = (source + int(rng.integers(1, 8))) % 8
        order = rng.permutation(5)
        source_bank = bank[source, order[:2] if kind == "within" else np.arange(5)].reshape(-1, bank.shape[-1])
        target_bank = (bank[source, order[2:]] if kind == "within" else bank[target]).reshape(-1, bank.shape[-1])
        if kind == "blip":
            mixture[i, starts[i]] = 1
        elif kind != "control":
            target_fraction = .3 if kind == "partial" else 1.
            mixture[i, starts[i]:ends[i] + 1] = target_fraction * np.arange(1, lengths[i] + 1) / lengths[i]
            mixture[i, ends[i] + 1:] = target_fraction
        for t in range(T):
            size = n[i, t]
            chosen = rng.random(size) < mixture[i, t]
            samples = source_bank[rng.integers(len(source_bank), size=size)].copy()
            samples[chosen] = target_bank[rng.integers(len(target_bank), size=int(chosen.sum()))]
            if blocks is not None:
                blocks[i, t] = samples
            if size >= 5:
                mean = samples.astype(float).mean(axis=0)
                norm = np.linalg.norm(mean)
                if norm > 1e-12:
                    raw[i, t] = mean / norm
    c, defined, centre = centre_series(raw, n)
    return {"c": c.astype(np.float32), "raw": raw.astype(np.float32), "n": n, "N": N,
            "defined": defined, "centre": centre, "labels": labels, "kinds": kinds,
            "starts": starts, "lengths": lengths, "midpoints": midpoints, "ends": ends,
            "mixture": mixture, "seed": np.asarray(seed),
            "timestamps": np.arange(T, dtype=np.int64) * 86400 + 1784592000}


def make_small_n_panel(bank, seed, pairs=50, T=64, *, blocks=None):
    """Matched small-day contamination and coherent shifts, separate from E10.

    Uses real template rows, not invented vectors. One block represents one
    record. Its own RNG and pooled centre cannot perturb the original panels.
    """
    if pairs < 1 or T < 56 or np.ndim(bank) != 4 or bank.shape[:2] != (8, 5):
        raise ValueError("need pairs>=1, T>=56 and eight five-template topics")
    rng = np.random.default_rng(np.random.SeedSequence([seed, 14]))
    dim = bank.shape[-1]
    topics = bank.reshape(8, -1, dim)
    n = np.repeat(rng.integers(5, 10, (pairs, T)), 2, axis=0)
    starts = np.repeat(rng.integers(24, 40, pairs), 2)
    lengths = np.repeat(rng.integers(2, 5, pairs), 2)
    ends = starts + lengths - 1
    kinds = np.tile(["contamination", "small_n_shift"], pairs)
    raw = np.full((2 * pairs, T, dim), np.nan)
    labels = np.zeros(n.shape, bool)
    mixture = np.zeros(n.shape)
    for pair in range(pairs):
        i = 2 * pair
        source = int(rng.integers(8))
        others = np.delete(np.arange(8), source)
        target = int(rng.choice(others))
        labels[i + 1, starts[i]:ends[i] + 3] = True
        for t in range(T):
            size = int(n[i, t])
            base = topics[source, rng.integers(topics.shape[1], size=size)]
            for row in (i, i + 1):
                samples = base.copy()
                if row == i and starts[i] <= t <= ends[i]:
                    count = size // 2
                    off_topics = rng.choice(others, size=count, replace=False)
                    samples[:count] = topics[off_topics, rng.integers(topics.shape[1], size=count)]
                    mixture[row, t] = count / size
                elif row == i + 1 and t >= starts[i]:
                    count = int(np.ceil(.8 * size))
                    samples[:count] = topics[target, rng.integers(topics.shape[1], size=count)]
                    mixture[row, t] = count / size
                if blocks is not None:
                    blocks[row, t] = samples
                mean = samples.astype(float).mean(axis=0)
                norm = np.linalg.norm(mean)
                if norm > 1e-12:
                    raw[row, t] = mean / norm
    c, defined, centre = centre_series(raw, n)
    return {"c": c.astype(np.float32), "raw": raw.astype(np.float32), "n": n,
            "N": np.full(T, 1000), "defined": defined, "centre": centre,
            "labels": labels, "kinds": kinds, "starts": starts, "lengths": lengths,
            "midpoints": starts.copy(), "ends": ends, "mixture": mixture,
            "seed": np.asarray(seed),
            "timestamps": np.arange(T, dtype=np.int64) * 86400 + 1784592000}


def join_panels(panels):
    keys = ("c", "n", "defined", "labels", "kinds", "starts", "lengths", "midpoints", "ends")
    joined = {key: np.concatenate([p[key] for p in panels]) for key in keys}
    joined["N"] = np.concatenate([np.broadcast_to(p["N"], p["n"].shape) for p in panels])
    return joined


def metric_counts(panel, flags):
    flags = np.asarray(flags, bool).copy()
    if flags.shape != panel["labels"].shape:
        raise ValueError("flags must match panel labels")
    flags[:, :BURN_IN] = False
    labels = panel["labels"].copy()
    labels[:, :BURN_IN] = False
    t = np.arange(flags.shape[1])[None]
    window = (t >= panel["midpoints"][:, None]) & (t <= panel["midpoints"][:, None] + 2)
    hits = (flags & window).any(axis=1)
    counts = {"tp": int((flags & labels).sum()), "fp": int((flags & ~labels).sum()),
              "fn": int((~flags & labels).sum())}
    for kind in KINDS:
        mask = panel["kinds"] == kind
        detected = (flags.any(axis=1) if kind == "control" else hits)
        counts[kind + "_total"] = int(mask.sum())
        counts[kind + "_hits"] = int((mask & detected).sum())
    positive = np.isin(panel["kinds"], KINDS[:3]) & hits
    delays = np.argmax(flags & window, axis=1)[positive] - panel["midpoints"][positive]
    counts.update(delay_sum=int(delays.sum()), delay_n=len(delays),
                  delay_max=int(delays.max()) if len(delays) else -1)
    return counts


def summarise(counts):
    tp, fp, fn = (counts[k] for k in ("tp", "fp", "fn"))
    result = {"counts": counts, "bucket_f1": 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0.,
              "mean_delay": counts["delay_sum"] / counts["delay_n"] if counts["delay_n"] else None,
              "max_delay": counts["delay_max"] if counts["delay_n"] else None}
    for name, hits, total in [(kind + ("_fpr" if kind in ("blip", "control") else "_recall"),
                              counts[kind + "_hits"], counts[kind + "_total"]) for kind in KINDS
                             ] + [("bucket_precision", tp, tp + fp), ("bucket_recall", tp, tp + fn)]:
        result[name] = {"value": hits / total if total else None, "hits": hits, "total": total,
                        "wilson95": wilson(hits, total)}
    return result


def pooled(rows):
    counts = {key: (max(row[key] for row in rows) if key == "delay_max"
                    else sum(row[key] for row in rows)) for key in rows[0]}
    return summarise(counts)


def calibrate(panel, delta, params):
    from dataclasses import replace

    candidates = []
    defined = np.isfinite(delta)
    quantiles = np.quantile(delta[defined], np.linspace(0, 1, 401)) if defined.any() else []
    for theta in np.unique(np.r_[np.arange(401) * .005, quantiles, params.theta, 2.01]):
        flags = shifting_flags(expit(np.exp(params.log_k) * (delta - theta)), defined)
        row = summarise(metric_counts(panel, flags))
        candidates.append(dict(theta=float(theta), **row))
    safe = [r for r in candidates if r["blip_fpr"]["value"] <= .06
            and r["blip_fpr"]["wilson95"][1] <= .08]
    feasible = [r for r in safe if r["full_recall"]["value"] >= .85]
    if not safe:
        raise RuntimeError("no validation candidate meets FPR margin")
    selected = max(feasible, key=lambda r: (r["bucket_f1"], r["theta"])) if feasible else max(
        safe, key=lambda r: (r["full_recall"]["value"], r["bucket_f1"], r["theta"]))
    return replace(params, theta=selected["theta"]), {"feasible": bool(feasible), "selected": selected,
                                                     "candidates": candidates}


def export_benchmark(target, splits):
    arrays = {"burn_in": np.asarray(BURN_IN), "schema_version": np.asarray(2)}
    for split, panels in splits.items():
        keys = ["c", "raw", "n", "N", "defined", "centre", "seed", "timestamps"]
        if split != "heldout":
            keys += ["labels", "kinds", "starts", "lengths", "midpoints", "ends", "mixture"]
        for key in keys:
            arrays[f"{split}_{key}"] = np.stack([p[key] for p in panels])
    np.savez_compressed(target, **arrays)
    return {key: list(value.shape) for key, value in arrays.items()}
