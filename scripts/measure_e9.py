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
from pathlib import Path

import numpy as np

# Default scratch root is gitignored; pass --scratch-root to measure somewhere else.
DEFAULT_SCRATCH = Path(__file__).resolve().parents[1] / "data" / "cache" / "e9"
ROOT = Path(__file__).resolve().parents[1]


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
    embedder = Embedder(model_name=Settings().embed_model, fallback=None)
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
             log: Path) -> dict:
    env = {**os.environ, "UNWRAPATHON_DATA_DIR": str(data), "HF_HUB_OFFLINE": "1",
           "PYTHON_DOTENV_DISABLED": "1"}
    command = [sys.executable, str(ROOT / "scripts/run_pipeline.py"),
               "--dataset", dataset, "--offline"]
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


def perturbations(dataset: str, data: Path, output: Path) -> list[dict]:
    from sklearn.metrics import adjusted_rand_score

    from unwrapathon.config import Settings
    from unwrapathon.contracts import EvidenceRecord, Theme
    from unwrapathon.embed.cache import EmbeddingCache, text_key
    from unwrapathon.embed.stage import round_embeddings
    from unwrapathon.io import read_jsonl, write_jsonl_atomic
    from unwrapathon.themes.build import build_themes
    from unwrapathon.themes.round0 import round0
    from unwrapathon.themes.rounds import consolidate

    os.environ["UNWRAPATHON_DATA_DIR"] = str(data)
    directory = data / "processed" / dataset
    settings = Settings()
    records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    ids = (directory / "block_ids.txt").read_text(encoding="utf-8").splitlines()
    texts = {block.block_id: block.text for record in records for block in record.blocks}
    stats = json.loads((directory / "embed_stats.json").read_text(encoding="utf-8"))
    cache = EmbeddingCache(stats["model_used"], encoding_scheme=stats["encoding_scheme"])
    unrounded = np.stack([cache.rows[text_key(texts[block])] for block in ids])
    np.testing.assert_array_equal(round_embeddings(unrounded, settings.embedding_grid),
                                  np.load(directory / "block_embeddings.npy", allow_pickle=False))
    order = np.argsort(ids, kind="stable")
    ids = [ids[index] for index in order]
    unrounded = unrounded[order]
    np.save(output / "unrounded_block_embeddings.npy", unrounded)
    reference_labels, reference_groups = theme_assignments(
        read_jsonl(directory / "themes.jsonl", Theme), ids)
    rows = []
    # Also repeat unperturbed clustering independently of the file stage.
    for seed in [None, *range(10)]:
        started = time.perf_counter()
        vectors = unrounded if seed is None else (
            unrounded.astype(np.float64) + np.random.default_rng(seed).normal(0, 3e-7, unrounded.shape))
        vectors = round_embeddings(vectors, settings.embedding_grid)
        meta = {}
        labels0 = round0(vectors, settings, meta=meta)
        if meta["round0_path"] != "umap_hdbscan":
            raise AssertionError("E9 must exercise the default UMAP/HDBSCAN path")
        result = consolidate(vectors, labels0, settings)
        themes = build_themes(vectors, ids, records, labels0, result, settings)
        labels, groups = theme_assignments(themes, ids)
        ari = float(adjusted_rand_score(reference_labels, labels))
        share = matched_share(reference_groups, groups)
        row = {"seed": seed, "ari": ari, "matched_share": share, "themes": len(groups),
               "reference_themes": len(reference_groups), "seconds": time.perf_counter() - started,
               "passed": ari >= 0.95 and share >= 0.9}
        if seed is None and (ari != 1 or share != 1):
            raise AssertionError("unperturbed replay disagrees with the pipeline baseline")
        write_jsonl_atomic(output / f"themes_seed_{seed}.jsonl", themes)
        rows.append(row)
        print("perturbation: " + json.dumps(row), flush=True)
    return rows


def measure(dataset: str, output: Path, source: Path) -> int:
    output.mkdir(parents=True, exist_ok=False)
    runs = {}
    inputs = {}
    for name in ("cold1", "cold2"):
        data = output / name
        raw, window = prepare_data(dataset, data, source)
        inputs[name] = (raw, window)
        runs[name] = pipeline(dataset, data, raw, window, output / f"{name}.log")
        if runs[name]["new_vectors"] == 0:
            raise AssertionError("cold run did not encode any vectors")
        print(name + ": " + json.dumps(runs[name]), flush=True)
    raw, window = inputs["cold1"]
    runs["warm"] = pipeline(dataset, output / "cold1", raw, window, output / "warm.log")
    if runs["warm"]["new_vectors"] != 0:
        raise AssertionError("warm run encoded vectors")
    print("warm: " + json.dumps(runs["warm"]), flush=True)
    identical = len({run["themes_sha256"] for run in runs.values()}) == 1
    rows = perturbations(dataset, output / "cold1", output)
    passed = identical and all(row["passed"] for row in rows)
    summary = {"dataset": dataset, "runs": runs, "cold_warm_identical": identical,
               "sigma": 3e-7, "grid": 1e-4, "ari_includes_noise": True,
               "theme_matching": "one-to-one maximum Jaccard; reference top-level strong themes",
               "perturbations": rows, "verdict": "PASS" if passed else "FAIL"}
    (output / "results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"dataset: {dataset}; cold_warm_identical: {identical}; E9: {summary['verdict']}", flush=True)
    return 0 if passed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--benchmark-only", action="store_true")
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
    if args.benchmark_only:
        benchmark(args.dataset, args.output)
        return 0
    return measure(args.dataset, args.output.resolve(), args.source_data.resolve())


if __name__ == "__main__":
    raise SystemExit(main())
