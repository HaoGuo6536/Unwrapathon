"""Run a contiguous range of cached-data pipeline stages in-process."""

import argparse
import importlib
import json
import os
from time import perf_counter

from unwrapathon import config

STAGES = ("ingest", "embed", "themes", "temporal", "label", "group", "report")


def stage_range(first: str, last: str) -> tuple[str, ...]:
    start, stop = STAGES.index(first), STAGES.index(last)
    if start > stop:
        raise ValueError("--from must not follow --until")
    return STAGES[start:stop + 1]


def setup_environment(offline: bool) -> None:
    if offline:
        os.environ["HF_HUB_OFFLINE"] = "1"


def run_one(stage: str, args, settings, *, timings=None):
    # No embed/themes import may precede setup_environment().
    module = importlib.import_module(f"unwrapathon.{stage}.stage")
    kwargs = {}
    if stage == "ingest":
        from unwrapathon.paths import processed_dir
        manifest = processed_dir(args.dataset) / "dataset.json"
        previous = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
        raw = args.raw if args.raw is not None else previous.get("raw_files", [])
        window = args.window_days if args.window_days is not None else previous.get("window_days")
        kwargs = {"raw_globs": raw, "window_days": window}
    elif stage == "embed":
        kwargs = {"embed_model": args.embed_model}
    elif stage == "themes":
        kwargs = {"round0": args.round0}
    elif stage == "temporal":
        kwargs = {"bucket": args.bucket}
    elif stage in {"label", "group"}:
        kwargs = {"model": args.label_model, "provider": args.provider, "offline": args.offline}
    elif stage == "report":
        kwargs = {"timings": timings}
    return module.run_stage(args.dataset, settings, **kwargs)


def main(argv: list[str] | None = None) -> int:
    config.load_env()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--raw", action="append")
    parser.add_argument("--from", dest="first", choices=STAGES, default="ingest")
    parser.add_argument("--until", choices=STAGES, default="report")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--window-days", type=float)
    parser.add_argument("--label-model")
    parser.add_argument("--embed-model")
    parser.add_argument("--round0", choices=("umap_hdbscan", "labelprop"), default="umap_hdbscan")
    parser.add_argument("--bucket", choices=("day", "week"))
    parser.add_argument("--provider", choices=("gemini", "anthropic"))
    args = parser.parse_args(argv)
    try:
        selected = stage_range(args.first, args.until)
    except ValueError as exc:
        parser.error(str(exc))
    setup_environment(args.offline)
    from unwrapathon.io import write_json_atomic
    from unwrapathon.paths import processed_dir
    from unwrapathon.report.run_artifact import Timings
    directory = processed_dir(args.dataset)
    try:
        timings = Timings.model_validate_json(
            (directory / "pipeline_timings.json").read_text(encoding="utf-8")).model_dump()
    except (OSError, ValueError):
        timings = dict.fromkeys(STAGES)
    settings = config.Settings()
    for stage in selected:
        started = perf_counter()
        run_one(stage, args, settings, timings=timings.copy())
        timings[stage] = perf_counter() - started
        write_json_atomic(directory / "pipeline_timings.json", timings)
        # Report's single build/write cannot include its own completed duration.
        # Save it here only; the next report includes it (or null on the first run).
        print(f"{stage}: {timings[stage]:.3f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
