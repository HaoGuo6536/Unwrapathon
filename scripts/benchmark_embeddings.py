"""Compare uncached OpenAI and CPU BGE embeddings on one frozen review sample.

Example: python scripts/benchmark_embeddings.py --raw data/cache/sample/raw.jsonl
Writes isolated datasets/caches and JSON measurements beneath --output-dir.
Model downloads, imports and warm-up are reported separately from encoding.
"""

import argparse
import hashlib
import json
import os
import platform
import statistics
import time
from dataclasses import replace
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    os.environ["UNWRAPATHON_DATA_DIR"] = str(output)
    os.environ.setdefault("HF_HOME", str(output / "hf_cache"))
    os.environ.setdefault("TIKTOKEN_CACHE_DIR", str(output / "tokenizer_cache"))
    from unwrapathon.config import Settings, load_env
    load_env()
    import numpy as np
    from unwrapathon.contracts import EvidenceRecord
    from unwrapathon.embed.model import Embedder
    from unwrapathon.embed.openai_model import OpenAIEncoder
    from unwrapathon.ingest.stage import run_stage as ingest
    from unwrapathon.io import read_jsonl, write_json_atomic
    from unwrapathon.paths import processed_dir

    local_name = "BAAI/bge-small-en-v1.5"
    settings = Settings()
    ingest("benchmark_source", settings, [str(args.raw.resolve())])
    records = read_jsonl(processed_dir("benchmark_source") / "records.jsonl", EvidenceRecord)
    texts = list(dict.fromkeys([b.text for r in records for b in r.blocks] + [r.content for r in records]))
    if not texts:
        raise ValueError("No retained review texts to benchmark")
    report = {
        "raw_file": str(args.raw.resolve()), "raw_sha256": hashlib.sha256(args.raw.read_bytes()).hexdigest(),
        "texts_sha256": hashlib.sha256(json.dumps(texts, ensure_ascii=False).encode()).hexdigest(),
        "records": len(records), "blocks": sum(len(r.blocks) for r in records),
        "unique_texts": len(texts), "mean_characters": statistics.mean(map(len, texts)),
        "python": platform.python_version(), "platform": platform.platform(),
        "logical_cpus": os.cpu_count(), "dimensions": 384, "repeats": args.repeats,
        "models": {}, "scope": "encoding and unlabelled CPU stages; no label/purity API calls",
    }
    def save():
        write_json_atomic(output / "results.json", report)
    encoders = {"bge": Embedder(local_name, fallback=None), "openai": OpenAIEncoder()}
    for name, encoder in encoders.items():
        print(f"Preparing {name} (imports/downloads/client and warm-up)...", flush=True)
        started = time.perf_counter()
        encoder.load()
        encoder.encode(["The game freezes when loading a saved game."])
        report["models"][name] = {"model": encoder.model_name, "encoding_scheme": encoder.encoding_scheme,
                                   "setup_seconds": time.perf_counter() - started,
                                   "batch_size": encoder.batch_size, "encode_seconds": []}
        if name == "bge":
            import torch
            report["torch_threads"] = torch.get_num_threads()
        save()
    # Alternate order to reduce consistent temperature/network-order bias.
    for repeat in range(args.repeats):
        for name in (("bge", "openai") if repeat % 2 == 0 else ("openai", "bge")):
            started = time.perf_counter()
            vectors = encoders[name].encode(texts)
            elapsed = time.perf_counter() - started
            assert vectors.shape == (len(texts), 384) and np.isfinite(vectors).all()
            np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-5)
            report["models"][name]["encode_seconds"].append(elapsed)
            print(f"{name} repeat {repeat + 1}: {elapsed:.3f}s, {len(texts)/elapsed:.1f} texts/s", flush=True)
            save()
    for name, result in report["models"].items():
        result["median_encode_seconds"] = statistics.median(result["encode_seconds"])
        result["texts_per_second"] = len(texts) / result["median_encode_seconds"]
    report["encoding_speedup"] = (report["models"]["bge"]["median_encode_seconds"] /
                                   report["models"]["openai"]["median_encode_seconds"])
    report["openai_direct_requests"] = encoders["openai"].requests
    report["openai_direct_tokens_including_warmup"] = encoders["openai"].input_tokens
    report["openai_truncated_inputs"] = encoders["openai"].truncated_inputs
    save()

    from unwrapathon.embed.stage import run_stage as embed
    from unwrapathon.themes.stage import run_stage as themes
    from unwrapathon.themes.round0 import round0
    started = time.perf_counter()
    round0(np.random.default_rng(0).normal(size=(300, 384)).astype(np.float32), settings)
    report["clustering_warmup_seconds"] = time.perf_counter() - started
    for name, encoder in encoders.items():
        dataset = "benchmark_" + name
        local_settings = replace(settings, embed_model=encoder.model_name)
        ingest(dataset, local_settings, [str(args.raw.resolve())])
        started = time.perf_counter()
        stats = embed(dataset, local_settings, embed_model=encoder.model_name)
        result = report["models"][name]
        result["cold_embed_graph_seconds"] = time.perf_counter() - started
        result["embed_stats"] = stats
        if not stats["new_vectors"]:
            raise ValueError("Benchmark output already contains vectors; use a new --output-dir")
        started = time.perf_counter()
        result["themes_stats"] = themes(dataset, local_settings)
        result["themes_seconds"] = time.perf_counter() - started
        started = time.perf_counter()
        cached = embed(dataset, local_settings, embed_model=encoder.model_name, offline=True)
        result["cached_embed_graph_seconds"] = time.perf_counter() - started
        assert cached["new_vectors"] == 0 and cached["embedding_sha256"] == stats["embedding_sha256"]
        print(f"{name}: embed/graph {result['cold_embed_graph_seconds']:.3f}s; "
              f"themes {result['themes_seconds']:.3f}s; cached embed/graph "
              f"{result['cached_embed_graph_seconds']:.3f}s", flush=True)
        save()
    print(f"Encoding speedup: {report['encoding_speedup']:.2f}x; report: {output / 'results.json'}", flush=True)


if __name__ == "__main__":
    main()
