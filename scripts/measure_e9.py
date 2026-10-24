"""E9: offline scratch-only reproducibility and embedding perturbation measurement."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

# Default scratch root is gitignored; pass --scratch-root to measure somewhere else.
DEFAULT_SCRATCH = Path(__file__).resolve().parents[1] / "data" / "cache" / "e9"
ROOT = Path(__file__).resolve().parents[1]
VARIANTS = ("production", "baseline", "precomputed_knn", "precomputed_knn+size_cap", "labelprop", "consensus5")


def variant_round0(vectors: np.ndarray, settings, variant: str, output: Path) -> np.ndarray:
    """Production round 0 plus explicit, isolated comparison settings."""
    from unwrapathon.config import SEED
    from unwrapathon.graph.knn import knn_graph
    from unwrapathon.themes.round0 import (
        exact_umap_knn,
        min_cluster_size,
        round0,
        round0_labelprop,
    )
    from unwrapathon.themes.rounds import unit_embeddings

    if variant == "production":
        return round0(vectors, settings)
    if variant == "baseline":
        return round0(vectors, replace(settings, round0_exact_knn=False, round0_max_cluster_share=None))
    if variant == "precomputed_knn":
        return round0(vectors, replace(settings, round0_exact_knn=True, round0_max_cluster_share=None))
    if variant == "precomputed_knn+size_cap":
        return round0(vectors, replace(settings, round0_exact_knn=True, round0_max_cluster_share=0.1))
    if variant == "labelprop":
        graph = knn_graph(vectors, settings.knn_k,
                          settings.knn_min_sim, settings.knn_mutual)
        return round0_labelprop(vectors, graph, settings)
    if variant not in VARIANTS:
        raise ValueError(f"Unknown variant: {variant}")
    import umap
    from hdbscan import HDBSCAN
    from numba import get_num_threads, set_num_threads

    emb = unit_embeddings(vectors)
    n = len(emb)
    size = min_cluster_size(n, settings)
    neighbours = min(settings.umap_n_neighbors, n - 1)
    knn = exact_umap_knn(emb, neighbours)
    labels = []
    threads = get_num_threads()
    try:
        set_num_threads(1)
        for seed in range(SEED, SEED + 5):
            reduced = umap.UMAP(
                n_components=min(settings.umap_n_components, n - 2), n_neighbors=neighbours,
                metric=settings.umap_metric, random_state=seed, n_jobs=1,
                # UMAP mutates its neighbour arrays when disconnecting vertices.
                precomputed_knn=(knn[0].copy(), knn[1].copy(), None),
            ).fit_transform(emb)
            labels.append(HDBSCAN(min_cluster_size=size, min_samples=settings.min_samples,
                                  metric="euclidean", core_dist_n_jobs=1).fit_predict(reduced))
    finally:
        set_num_threads(threads)

    # Noise is not a shared cluster. Distance = 1 - fraction co-clustered;
    # use float64 for hdbscan's precomputed-distance implementation.
    path = output / "coassociation.npy"
    distance = np.lib.format.open_memmap(path, mode="w+", dtype=np.float64, shape=(n, n))
    for start in range(0, n, 256):
        stop = min(n, start + 256)
        agreement = np.zeros((stop - start, n), dtype=np.uint8)
        for partition in labels:
            left = partition[start:stop, None]
            agreement += (left == partition[None, :]) & (left >= 0)
        distance[start:stop] = 1 - agreement / 5
    np.fill_diagonal(distance, 0)
    distance.flush()
    started = time.perf_counter()
    print(f"consensus distance ready: n={n}; clustering", flush=True)
    result = HDBSCAN(min_cluster_size=size, min_samples=settings.min_samples,
                     metric="precomputed", core_dist_n_jobs=1).fit_predict(distance)
    print(f"consensus distance clustering seconds: {time.perf_counter() - started:.6f}", flush=True)
    del distance
    path.unlink()
    return result


def benchmark(dataset: str, output: Path) -> list[dict]:
    """Back-to-back schemes on the same 2,000 real blocks, excluding model load."""
    import torch

    from unwrapathon.config import Settings
    from unwrapathon.embed.model import Embedder

    directory = ROOT / "data/processed" / dataset
    texts = [block["text"] for line in (directory / "records.jsonl").read_text(
        encoding="utf-8").splitlines() for block in json.loads(line)["blocks"]][:2000]
    if len(texts) != 2000:
        raise ValueError("Timing comparison requires 2,000 real block texts")
    # Historical CPU batching experiment uses the SentenceTransformer API directly.
    embedder = Embedder(model_name="BAAI/bge-small-en-v1.5", fallback=None, batch_size=1)
    embedder.load()
    model = embedder._model
    options = {"normalize_embeddings": True, "convert_to_numpy": True, "show_progress_bar": False}
    model.encode(texts[:8], batch_size=1, **options)  # Exclude startup/warmup.
    # Use actual unpadded tokenizer lengths, not character lengths.
    lengths = model.tokenizer(texts, padding=False, truncation=True)["input_ids"]
    buckets = {}
    for index, tokens in enumerate(lengths):
        buckets.setdefault(len(tokens), []).append(index)

    def bucketed():
        result = np.empty((len(texts), embedder.dim), dtype=np.float32)
        for indices in buckets.values():
            result[indices] = model.encode([texts[i] for i in indices], batch_size=64, **options)
        return result

    schemes = [
        ("one_text_per_call", lambda: np.concatenate([
            model.encode([text], batch_size=1, **options) for text in texts])),
        ("single_call_batch1", lambda: model.encode(texts, batch_size=1, **options)),
        ("exact_token_length_buckets_batch64", bucketed),
        ("length_sorted_batch64", lambda: model.encode(texts, batch_size=64, **options)),
        ("single_call_batch1_reversed", lambda: model.encode(texts[::-1], batch_size=1, **options)[::-1]),
    ]
    rows = []
    reference = None
    for name, encode in schemes:
        started = time.perf_counter()
        matrix = np.asarray(encode(), dtype=np.float32)
        seconds = time.perf_counter() - started
        if reference is None:
            reference = matrix.copy()
        equal = np.all(matrix.view(np.uint32) == reference.view(np.uint32), axis=1)
        row = {"scheme": name, "seconds": seconds, "bitwise_equal_rows": int(equal.sum()),
               "rows": len(texts), "max_abs_difference": float(np.abs(matrix - reference).max())}
        rows.append(row)
        print(json.dumps(row), flush=True)
    output.mkdir(parents=True, exist_ok=False)
    payload = {"dataset": dataset, "torch_threads": torch.get_num_threads(),
               "conditions": "back-to-back; concurrent model training may contend for CPU", "schemes": rows}
    (output / "benchmark.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return rows


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare_data(dataset: str, target: Path, source: Path) -> tuple[list[str], float | None]:
    """Copy raw/label/gate inputs, never real processed data or embedding caches."""
    manifest = json.loads((source / "processed" / dataset / "dataset.json").read_text(encoding="utf-8"))
    target.mkdir(parents=True, exist_ok=False)
    raw_files = []
    for index, name in enumerate(manifest["raw_files"]):
        raw = Path(name).resolve()
        destination = target / "raw" / str(index) / raw.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(raw, destination)
        raw_files.append(str(destination))
    for name in ("labels", "gate"):
        if (source / "cache" / name).exists():
            shutil.copytree(source / "cache" / name, target / "cache" / name)
    if (target / "cache" / "embeddings").exists():
        raise AssertionError("cold scratch directory contains an embedding cache")
    return raw_files, manifest.get("window_days")


def pipeline(dataset: str, data: Path, raw: list[str], window: float | None,
             log: Path, *, two_pass: bool = False) -> dict:
    env = {**os.environ, "UNWRAPATHON_DATA_DIR": str(data), "HF_HUB_OFFLINE": "1",
           "PYTHON_DOTENV_DISABLED": "1"}
    command = [sys.executable, str(ROOT / "scripts/run_pipeline.py"),
               "--dataset", dataset, "--offline", *([] if two_pass else ["--no-split"])]
    for name in raw:
        command.extend(["--raw", name])
    if window is not None:
        command.extend(["--window-days", str(window)])
    started = time.perf_counter()
    with log.open("w", encoding="utf-8") as stream:
        subprocess.run(command, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT, check=True)
    directory = data / "processed" / dataset
    stats = json.loads((directory / "embed_stats.json").read_text(encoding="utf-8"))
    run = json.loads((directory / "run.json").read_text(encoding="utf-8"))
    themes = json.loads((directory / "themes_meta.json").read_text(encoding="utf-8"))
    if not stats["embedding_sha256"] == themes["embedding_sha256"] == run["meta"]["embedding_sha256"]:
        raise AssertionError("stage embedding hashes disagree")
    labels = json.loads((directory / "label_stats.json").read_text(encoding="utf-8"))
    if labels.get("api_calls", 0):
        raise AssertionError("E9 must not make live label calls")
    return {"themes_sha256": file_sha256(directory / "themes.jsonl"),
            "embedding_sha256": stats["embedding_sha256"], "new_vectors": stats["new_vectors"],
            "round0_settings": {key: themes[key] for key in
                                ("umap_knn", "max_cluster_size", "max_cluster_share")},
            "seconds": time.perf_counter() - started, "log": str(log)}


def theme_assignments(themes, ids: list[str]) -> tuple[np.ndarray, list[set[str]]]:
    parents = sorted((theme for theme in themes if theme.parent_theme_id is None),
                     key=lambda theme: theme.theme_id)
    groups = [set(theme.member_block_ids) for theme in parents]
    membership = {block: index for index, group in enumerate(groups) for block in group}
    return np.array([membership.get(block, -1) for block in ids]), groups


def matched_share(reference: list[set[str]], candidate: list[set[str]]) -> float:
    """One-to-one maximum-Jaccard matching; denominator is all reference parents."""
    from scipy.optimize import linear_sum_assignment

    if not reference:
        raise ValueError("E9 requires a nonempty reference theme set")
    if not candidate:
        return 0.0
    scores = np.array([[len(left & right) / len(left | right) for right in candidate]
                       for left in reference])
    rows, cols = linear_sum_assignment(scores, maximize=True)
    return float(np.count_nonzero(scores[rows, cols] >= 0.8) / len(reference))


def largest_assigned_share(groups: list[set[str]]) -> float:
    """Largest final top-level theme over assigned (non-noise, parent) blocks."""
    assigned = sum(map(len, groups))
    return max(map(len, groups), default=0) / assigned if assigned else 0.0


def input_variant(directory: Path) -> str:
    """Round-0 variant that wrote a reused input's themes.jsonl (pre-R3 meta: baseline)."""
    path = directory / "themes_meta.json"
    meta = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if meta.get("umap_knn") != "precomputed_exact":
        return "baseline"
    return "production" if meta.get("max_cluster_share") is not None else "precomputed_knn"


def collapse_guard(themes: int, reference_themes: int, largest_assigned_share: float) -> dict:
    """R3: final strong parents, inclusive 20% share and +/-25% count bars."""
    share_passed = bool(0 <= largest_assigned_share <= 0.2 and themes > 0)
    count_passed = bool(reference_themes > 0 and 3 * reference_themes <= 4 * themes <= 5 * reference_themes)
    return {"largest_share_passed": share_passed, "theme_count_passed": count_passed,
            "passed": share_passed and count_passed}


def perturbations(dataset: str, data: Path, output: Path, *, variant: str = "production",
                  unrounded_path: Path | None = None) -> list[dict]:
    from sklearn.metrics import adjusted_rand_score

    from unwrapathon.config import Settings
    from unwrapathon.contracts import EvidenceRecord, Theme
    from unwrapathon.embed.cache import EmbeddingCache, text_key
    from unwrapathon.embed.stage import round_embeddings
    from unwrapathon.io import read_jsonl, write_jsonl_atomic
    from unwrapathon.themes.build import build_themes
    from unwrapathon.themes.rounds import consolidate

    os.environ["UNWRAPATHON_DATA_DIR"] = str(data)
    directory = data / "processed" / dataset
    settings = Settings()
    records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    ids = (directory / "block_ids.txt").read_text(encoding="utf-8").splitlines()
    texts = {block.block_id: block.text for record in records for block in record.blocks}
    stats = json.loads((directory / "embed_stats.json").read_text(encoding="utf-8"))
    order = np.argsort(ids, kind="stable")
    ids = [ids[index] for index in order]
    if unrounded_path is None:
        cache = EmbeddingCache(stats["model_used"], encoding_scheme=stats["encoding_scheme"])
        unrounded = np.stack([cache.rows[text_key(texts[block])] for block in ids])
    else:
        # Prior E9 saves this matrix in canonical sorted-id order, not disk order.
        unrounded = np.load(unrounded_path, allow_pickle=False)
    np.testing.assert_array_equal(round_embeddings(unrounded, settings.embedding_grid),
                                  np.load(directory / "block_embeddings.npy", allow_pickle=False)[order])
    np.save(output / "unrounded_block_embeddings.npy", unrounded)
    # Replays cluster only, so compare with the membership before the post-label purity pass.
    snapshot = directory / "purity_input.json"
    baseline = ([Theme.model_validate(t) for t in json.loads(snapshot.read_text(encoding="utf-8"))["themes"]]
                if snapshot.exists() else read_jsonl(directory / "themes.jsonl", Theme))
    pipeline_labels, pipeline_groups = theme_assignments(baseline, ids)
    reference_labels, reference_groups = None, None
    rows = []
    # Also repeat unperturbed clustering independently of the file stage.
    for seed in [None, *range(10)]:
        started = time.perf_counter()
        vectors = unrounded if seed is None else (
            unrounded.astype(np.float64) + np.random.default_rng(seed).normal(0, 3e-7, unrounded.shape))
        vectors = round_embeddings(vectors, settings.embedding_grid)
        labels0 = variant_round0(vectors, settings, variant, output)
        result = consolidate(vectors, labels0, settings)
        themes = build_themes(vectors, ids, records, labels0, result, settings)
        labels, groups = theme_assignments(themes, ids)
        if seed is None:
            reference_labels, reference_groups = labels, groups
            # Cold/warm mode must reproduce its own production file-stage output;
            # reused inputs must be reproduced by the variant that wrote them.
            same = {"precomputed_knn+size_cap": "production"}.get(variant, variant)
            if ((unrounded_path is None or same == input_variant(directory))
                    and (not np.array_equal(labels, pipeline_labels) or groups != pipeline_groups)):
                raise AssertionError("unperturbed replay disagrees with the pipeline baseline")
        ari = float(adjusted_rand_score(reference_labels, labels))
        share = matched_share(reference_groups, groups) if reference_groups else 0.0
        assigned = sum(map(len, groups))
        largest = largest_assigned_share(groups)
        row = {"seed": seed, "ari": ari, "matched_share": share, "themes": len(groups),
               "largest_theme_share": max(map(len, groups), default=0) / len(ids),
               "assigned_blocks": assigned, "assigned_fraction": assigned / len(ids),
               "largest_assigned_share": largest,
               "round0_themes": len(np.unique(labels0[labels0 >= 0])),
               "round0_largest_share": max((int(np.sum(labels0 == label))
                                            for label in np.unique(labels0) if label >= 0),
                                           default=0) / len(ids),
               "reference_themes": len(reference_groups), "seconds": time.perf_counter() - started,
               **collapse_guard(len(groups), len(reference_groups), largest)}
        write_jsonl_atomic(output / f"themes_seed_{seed}.jsonl", themes)
        rows.append(row)
        print("perturbation: " + json.dumps(row), flush=True)
        if variant == "consensus5" and seed is None and row["seconds"] >= 1800:
            print("not run (cost): control exceeded 30 minutes", flush=True)
            break
    return rows


def measure_variant(dataset: str, output: Path, inputs: Path, variant: str,
                    consensus_cost_result: Path | None = None) -> int:
    """Reuse immutable first-attempt inputs, writing only into a fresh scratch run."""
    if variant == "consensus5" and dataset != "spotify_6w":
        if consensus_cost_result is None:
            raise ValueError("consensus5 requires --consensus-cost-result from spotify_6w")
        cost = json.loads(consensus_cost_result.read_text(encoding="utf-8"))
        if (cost["dataset"] != "spotify_6w" or cost["variant"] != "consensus5"
                or cost["perturbations"][0]["seconds"] >= 1800):
            raise ValueError("not run (cost): spotify_6w consensus control did not pass the cost gate")
    output.mkdir(parents=True, exist_ok=False)
    data = output / "inputs"
    directory = data / "processed" / dataset
    directory.mkdir(parents=True)
    source = inputs / "cold1" / "processed" / dataset
    custody = {}
    for name in ("records.jsonl", "block_ids.txt", "block_embeddings.npy", "embed_stats.json", "themes.jsonl",
                 "themes_meta.json"):
        if name == "themes_meta.json" and not (source / name).exists():
            continue  # Pre-R3 inputs: input_variant() reads this as baseline.
        shutil.copyfile(source / name, directory / name)
        custody[name] = file_sha256(directory / name)
    raw = inputs / "unrounded_block_embeddings.npy"
    custody[raw.name] = file_sha256(raw)
    print(f"variant: {variant}; dataset: {dataset}; inputs: {inputs}", flush=True)
    started = time.perf_counter()
    rows = perturbations(dataset, data, output, variant=variant, unrounded_path=raw)
    trials = rows[1:]
    passed = len(trials) == 10 and all(row["passed"] for row in trials)
    summary = {"dataset": dataset, "variant": variant, "input_sha256": custody,
               "sigma": 3e-7, "grid": 1e-4, "ari_includes_noise": True,
               "theme_matching": "one-to-one maximum Jaccard; reference top-level strong themes",
               "consensus_seeds": "SEED through SEED+4; noise is never co-associated",
               "perturbation_bar": "R3: final largest/assigned <=0.2; final count within +/-25% of control",
               "perturbations": rows, "ari_mean": float(np.mean([r["ari"] for r in trials])) if trials else None,
               "ari_min": min((r["ari"] for r in trials), default=None),
               "matched_share_mean": float(np.mean([r["matched_share"] for r in trials])) if trials else None,
               "matched_share_min": min((r["matched_share"] for r in trials), default=None),
               "seconds": time.perf_counter() - started, "verdict": "PASS" if passed else "FAIL"}
    (output / "results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("summary: " + json.dumps({k: v for k, v in summary.items()
                                  if k not in {"perturbations", "input_sha256"}}), flush=True)
    return 0 if passed else 1


def measure(dataset: str, output: Path, source: Path, *, two_pass: bool = False) -> int:
    started = time.perf_counter()
    output.mkdir(parents=True, exist_ok=False)
    runs = {}
    inputs = {}
    for name in ("cold1", "cold2"):
        data = output / name
        raw, window = prepare_data(dataset, data, source)
        inputs[name] = (raw, window)
        runs[name] = pipeline(dataset, data, raw, window, output / f"{name}.log", two_pass=two_pass)
        if runs[name]["new_vectors"] == 0:
            raise AssertionError("cold run did not encode any vectors")
        print(name + ": " + json.dumps(runs[name]), flush=True)
    raw, window = inputs["cold1"]
    runs["warm"] = pipeline(dataset, output / "cold1", raw, window, output / "warm.log", two_pass=two_pass)
    if runs["warm"]["new_vectors"] != 0:
        raise AssertionError("warm run encoded vectors")
    print("warm: " + json.dumps(runs["warm"]), flush=True)
    identical = len({run["themes_sha256"] for run in runs.values()}) == 1
    rows = perturbations(dataset, output / "cold1", output)
    trials = rows[1:]
    passed = identical and len(trials) == 10 and all(row["passed"] for row in trials)
    summary = {"dataset": dataset, "variant": "production",
               "pipeline": "two-pass" if two_pass else "single-pass (--no-split)",
               "runs": runs, "cold_warm_identical": identical,
               "sigma": 3e-7, "grid": 1e-4, "ari_includes_noise": True,
               "theme_matching": "one-to-one maximum Jaccard; reference top-level strong themes",
               "perturbation_bar": "R3: final largest/assigned <=0.2; final count within +/-25% of control",
               "perturbations": rows, "seconds": time.perf_counter() - started,
               "verdict": "PASS" if passed else "FAIL"}
    (output / "results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"dataset: {dataset}; pipeline: {summary['pipeline']}; cold_warm_identical: {identical}; "
          f"E9: {summary['verdict']}", flush=True)
    return 0 if passed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--benchmark-only", action="store_true")
    parser.add_argument("--variant", choices=VARIANTS, default="production")
    parser.add_argument("--two-pass", action="store_true",
                        help="cold/warm through the two-pass pipeline (default: single-pass --no-split)")
    parser.add_argument("--perturbation-input", type=Path,
                        help="Prior E9 output with cold1 inputs and sorted unrounded matrix; skip cold/warm")
    parser.add_argument("--consensus-cost-result", type=Path,
                        help="spotify_6w consensus5 results.json required before running consensus5 on 90d")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-data", type=Path, default=ROOT / "data")
    parser.add_argument("--scratch-root", type=Path, default=DEFAULT_SCRATCH,
                        help="Directory that must contain --output (never the real data/processed)")
    args = parser.parse_args()
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    if re.fullmatch(r"[a-z0-9_]+", args.dataset) is None:
        parser.error("invalid dataset slug")
    if not args.output.resolve().is_relative_to(args.scratch_root.resolve()):
        parser.error("--output must be under --scratch-root")
    for protected in (ROOT / "data/processed", ROOT / "data/cache/embeddings"):
        if args.output.resolve().is_relative_to(protected.resolve()):
            parser.error("--output cannot be inside real processed data or embedding caches")
    if args.benchmark_only:
        benchmark(args.dataset, args.output)
        return 0
    if args.perturbation_input:
        return measure_variant(args.dataset, args.output.resolve(), args.perturbation_input.resolve(),
                               args.variant, args.consensus_cost_result)
    if args.variant != "production":
        parser.error("non-default variants require --perturbation-input; cold/warm uses production default")
    return measure(args.dataset, args.output.resolve(), args.source_data.resolve(), two_pass=args.two_pass)


if __name__ == "__main__":
    raise SystemExit(main())
