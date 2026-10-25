"""A warm, single-use build worker the hub keeps ready (PLAN-020 D5).

Before any build is requested it imports the pipeline, initializes the selected
embedding provider and primes UMAP/HDBSCAN once, writing nothing to stdout.
The default OpenAI path does not load torch or sentence-transformers. It then
reads one JSON line {"argv": [...]} from stdin, runs
build_dataset.main(argv) in this process (pulls, pipeline and rehearsal included)
and exits with that code. Cancel and the cap still kill its whole process tree,
and the hub starts a fresh spare for the next build, so no state carries over.
"""

import importlib
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
# Every stage module the build imports, so the first build pays no import time.
MODULES = ("unwrapathon.ingest.stage", "unwrapathon.embed.stage", "unwrapathon.themes.stage",
           "unwrapathon.temporal.stage", "unwrapathon.label.stage", "unwrapathon.themes.purity",
           "unwrapathon.label.purity_judge", "unwrapathon.group.stage", "unwrapathon.report.stage",
           "unwrapathon.report.unwrapped_stage", "unwrapathon.report.ransom", "unwrapathon.label.client")


def warm() -> None:
    import numpy as np

    from unwrapathon.config import Settings
    from unwrapathon.embed.model import Embedder
    from unwrapathon.themes.round0 import round0

    settings = Settings()
    for name in MODULES:
        importlib.import_module(name)
    # Prime provider setup; local encoders also enter the process-wide model registry.
    Embedder(settings.embed_model, fallback=settings.embed_fallback).load()
    # Compile UMAP's numba kernels on the same path a build takes (exact kNN, cosine).
    rows = np.random.default_rng(0).normal(size=(300, 384)).astype(np.float32)
    round0(rows, settings)


def load_build():
    spec = importlib.util.spec_from_file_location("_worker_build_dataset", ROOT / "scripts/build_dataset.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    started = time.perf_counter()
    sys.stdout.flush()
    sys.stderr.flush()
    saved = os.dup(1), os.dup(2)
    silent = os.open(os.devnull, os.O_WRONLY)
    # The hub reads stdout only once a build is attached: warm-up output (progress bars,
    # library warnings) must never fill an unread pipe or reach a build log.
    os.dup2(silent, 1)
    os.dup2(silent, 2)
    warmed = True
    try:
        warm()
    except Exception:  # noqa: BLE001 -- a cold build still works; it only loses the head start.
        warmed = False
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        os.dup2(saved[0], 1)
        os.dup2(saved[1], 2)
        os.close(silent)
    warm_seconds = time.perf_counter() - started
    line = sys.stdin.readline()
    if not line.strip():
        return 0  # The hub closed without a build (shutdown).
    argv = json.loads(line)["argv"]
    print(f"Worker: warm-up took {warm_seconds:.1f} s"
          + ("" if warmed else " and failed; this build runs cold"), flush=True)
    return load_build().main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
