"""Run cached-data stages; suffix 2 names the second pass (e.g. --from themes2).

Unsuffixed embed/themes/label/group name pass 1. --from temporal runs the final
temporal/label2/group2/report/unwrapped tail. --no-split uses the original single pass;
suffix-2 names are aliases for their unsuffixed stage in that mode. Split params
are hash-pinned; replacing them requires --split-params and --split-params-sha256.
Purity follows the final label stage and rebuilds temporal + labels before groups.
Use --from purity to resume a quota stop; unchanged label prompts reuse their cache.
"""

import argparse
import importlib
import json
import os
from dataclasses import replace
from datetime import date
from threading import Thread
from time import perf_counter

from unwrapathon import config

SINGLE_STAGES = ("ingest", "embed", "themes", "temporal", "label", "purity", "group", "report", "unwrapped")
STAGES = ("ingest", "embed", "themes", "label", "group", "split", "embed2", "themes2",
          "temporal", "label2", "purity", "group2", "report", "unwrapped")


def stage_range(first: str, last: str, *, no_split: bool = False) -> tuple[str, ...]:
    stages = SINGLE_STAGES if no_split else STAGES
    if no_split:
        first, last = first.removesuffix("2"), last.removesuffix("2")
    start, stop = stages.index(first), stages.index(last)
    if start > stop:
        raise ValueError("--from must not follow --until")
    return stages[start:stop + 1]


def setup_environment(offline: bool) -> None:
    if offline:
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"


def start_rehearsal(args) -> None:
    """Run the caller's in-process rehearsal beside the recap build (PLAN-020 D6)."""
    rehearsal = getattr(args, "rehearsal", None)
    if rehearsal is None or getattr(args, "rehearsal_thread", None) is not None:
        return
    box = {}

    def run():
        started = perf_counter()
        try:
            box["lines"] = rehearsal(args.dataset)
        except Exception as exc:  # noqa: BLE001 -- the dataset is complete; the note card is optional.
            box["lines"] = [f"HINT: the note card was not rehearsed; it stays withheld ({type(exc).__name__})"]
        box["seconds"] = perf_counter() - started

    args.rehearsal_thread = Thread(target=run, name="rehearsal", daemon=True), box
    args.rehearsal_thread[0].start()


def finish_rehearsal(args) -> None:
    """Report after the unwrapped line, so the hub's stage order stays unwrapped -> rehearse."""
    if getattr(args, "rehearsal", None) is None:
        return
    if getattr(args, "rehearsal_thread", None) is None:
        print("HINT: the note card was not rehearsed; it stays withheld (no fragment pool)", flush=True)
        return
    thread, box = args.rehearsal_thread
    thread.join()
    for line in box.get("lines") or []:
        print(line, flush=True)


def run_purity(args, settings):
    """Overlap per-theme relabelling with judging; publish after the normal purity barrier."""
    if settings.theme_purity_rule == "off":
        return {"status": "off"}
    module = importlib.import_module("unwrapathon.themes.purity")
    prefetch = getattr(args, "purity_prefetch", None)
    relabel = None
    if not args.offline:
        from unwrapathon.label.relabel import RelabelPrefetch

        try:
            relabel = RelabelPrefetch(args.dataset, settings, args.label_model,
                                     provider=args.provider, bucket=args.bucket)
        except Exception as exc:  # noqa: BLE001 -- early work is optional; ordinary stages remain available.
            print(f"HINT: relabelling starts after purity ({type(exc).__name__})", flush=True)
    try:
        try:
            kwargs = {"relabel": relabel} if relabel is not None and relabel.enabled else {}
            result = module.run_stage(args.dataset, settings, model=args.purity_model, offline=args.offline,
                                      provider=args.provider, prefetch=prefetch, **kwargs)
        finally:
            if prefetch is not None:
                prefetch.close()
                args.purity_prefetch = None
        if result["status"] == "quota_stop":
            return result
        # The ordinary stages own their contracts: recompute drift and counts, then
        # reselect/reverify citations, using the existing content-addressed cache.
        for name, kwargs in (("temporal", {"bucket": args.bucket}),
                             ("label", {"model": args.label_model, "provider": args.provider,
                                        "offline": args.offline})):
            started = perf_counter()
            if name == "temporal" and result.get("themes") and all(
                    row.get("after") == 0 for row in result["themes"].values()):
                module.empty_temporal(args.dataset, settings, args.bucket)
            else:
                if name == "label" and relabel is not None and relabel.enabled:
                    kwargs["prefetch"] = relabel
                importlib.import_module(f"unwrapathon.{name}.stage").run_stage(args.dataset, settings, **kwargs)
            result.setdefault("downstream_seconds", {})[name] = perf_counter() - started
        return result
    finally:
        if relabel is not None:
            relabel.close()


def run_one(stage: str, args, settings, *, timings=None):
    # No embed/themes import may precede setup_environment().
    if stage == "unwrapped":
        module = importlib.import_module("unwrapathon.report.unwrapped_stage")
        return module.run_stage(args.dataset, settings, on_fragments=lambda: start_rehearsal(args))
    if stage == "purity":
        return run_purity(args, settings)
    if stage == "split":
        from unwrapathon.ingest.split_stage import run_stage
        return run_stage(args.dataset, settings, params_path=args.split_params,
                         params_sha256=args.split_params_sha256)
    second = stage.endswith("2")
    stage = stage.removesuffix("2")
    module = importlib.import_module(f"unwrapathon.{stage}.stage")
    kwargs = {}
    if stage == "ingest":
        from unwrapathon.paths import processed_dir
        manifest = processed_dir(args.dataset) / "dataset.json"
        previous = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
        raw = args.raw if args.raw is not None else previous.get("raw_files", [])
        window = args.window_days if args.window_days is not None else previous.get("window_days")
        kwargs = {"raw_globs": raw, "window_days": window}
        # A dated build keeps its range on later ingests, like window_days.
        for key in ("start_date", "end_date"):
            if getattr(args, key, None) or previous.get(key):
                kwargs[key] = getattr(args, key, None) or previous[key]
        if getattr(args, "replace_records", False):
            kwargs.update(replace_records=True, selection_end=args.selection_end,
                          max_items=args.max_items)
    elif stage == "embed":
        kwargs = {"embed_model": args.embed_model}
        if args.offline:
            kwargs["offline"] = True
    elif stage == "themes":
        kwargs = {"round0": args.round0}
        if second:
            kwargs["polarity_postpass"] = True
    elif stage == "temporal":
        kwargs = {"bucket": args.bucket}
    elif stage in {"label", "group"}:
        kwargs = {"model": args.label_model, "provider": args.provider, "offline": args.offline}
        if stage == "label" and getattr(args, "purity_prefetch", None) is not None:
            kwargs["on_final"] = args.purity_prefetch.on_final
    elif stage == "report":
        kwargs = {"timings": timings}
    return module.run_stage(args.dataset, settings, **kwargs)


def main(argv: list[str] | None = None, *, rehearsal=None) -> int:
    """rehearsal(dataset) -> lines, for in-process callers only (the warm build worker)."""
    config.load_env()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--raw", action="append")
    parser.add_argument("--from", dest="first", choices=STAGES, default="ingest")
    parser.add_argument("--until", choices=STAGES, default="unwrapped")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--no-split", action="store_true", help="original single pass, with a FALLBACK")
    parser.add_argument("--split-params", help="replacement params.json (requires its explicit SHA-256)")
    parser.add_argument("--split-params-sha256")
    parser.add_argument("--window-days", type=float)
    parser.add_argument("--start-date", type=lambda value: date.fromisoformat(value).isoformat(),
                        help="Ingest keeps only reviews from this UTC day on (YYYY-MM-DD)")
    parser.add_argument("--end-date", type=lambda value: date.fromisoformat(value).isoformat(),
                        help="Ingest keeps only reviews up to this UTC day (YYYY-MM-DD, inclusive)")
    parser.add_argument("--selection-end", type=float)
    parser.add_argument("--max-items", type=int)
    parser.add_argument("--replace-records", action="store_true",
                        help="Rebuild records from the selected raw window instead of merging old records")
    parser.add_argument("--label-model")
    parser.add_argument("--purity-model", help="judge model for the label provider (Gemini or OpenAI)")
    parser.add_argument("--purity-reask-percent", type=float, default=None,
                        help="seeded agreement re-ask share (default 0; evaluation runs use 10)")
    parser.add_argument("--theme-purity-rule", choices=("off", "llm_judge"), default="llm_judge")
    parser.add_argument("--embed-model")
    parser.add_argument("--round0", choices=("umap_hdbscan", "labelprop"), default="umap_hdbscan")
    parser.add_argument("--bucket", choices=("day", "week"))
    parser.add_argument("--provider", choices=("openai", "gemini", "anthropic"))
    args = parser.parse_args(argv)
    args.rehearsal, args.rehearsal_thread = rehearsal, None
    try:
        selected = stage_range(args.first, args.until, no_split=args.no_split)
    except ValueError as exc:
        parser.error(str(exc))
    setup_environment(args.offline)
    from unwrapathon.io import write_json_atomic
    from unwrapathon.paths import processed_dir
    from unwrapathon.report.run_artifact import Timings
    directory = processed_dir(args.dataset)
    settings = replace(config.Settings(), theme_purity_rule=args.theme_purity_rule)
    if args.purity_reask_percent is not None:
        settings = replace(settings, theme_purity_reask_percent=args.purity_reask_percent)
    if args.offline and args.provider is None:
        # Offline replays reuse the provider this dataset was labelled with, so its cached
        # answers still hit after the default provider changed (PLAN-020 D1).
        try:
            args.provider = json.loads((directory / "label_stats.json").read_text(encoding="utf-8"))["provider"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    two_pass = not args.no_split
    restart = selected[0] in {"ingest", "embed"}
    # A pending manifest also means records.jsonl may already hold split rows.
    split_rows = (directory / "split_manifest.json").exists()
    if split_rows and not restart:
        if args.no_split:
            parser.error("dataset is split; restart from ingest or embed to run single-pass")
        if any(s in selected for s in ("themes", "label", "group")):
            parser.error("pass-1 stages cannot use split rows; use themes2/label2/group2 "
                         "or restart from ingest or embed")
    if selected[0] in {"embed2", "themes2"} and not (directory / "split_stats.json").exists():
        parser.error("no split generation for pass 2; run split first, or use --no-split")
    # Report-only invocations remain free of embedding/clustering imports.
    record_no_split = args.no_split and (restart or not (directory / "split_stats.json").exists())
    if record_no_split or any(s in selected for s in ("ingest", "embed", "themes", "split")):
        from unwrapathon.ingest.split_stage import load_params, no_split, prepare_pass1
        if restart:
            prepare_pass1(directory, settings)
        reason = "--no-split requested" if record_no_split else None
        if not args.no_split:
            try:
                load_params(args.split_params, args.split_params_sha256)
            except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
                reason = f"params unavailable or mismatched ({type(exc).__name__})"
        if reason:
            two_pass = False
            no_split(directory, reason)
            if args.first == args.until == "split":
                return 0
            # Without cuts, a slice from the split onward is the single-pass tail.
            first = "temporal" if args.first == "split" else args.first
            last = "group" if args.until == "split" else args.until
            try:
                selected = stage_range(first, last, no_split=True)
            except ValueError as exc:
                parser.error(f"split unavailable: {exc}")
    if two_pass and any(s in selected for s in ("label", "group")):
        # Pass 1 has no temporal stage. Old final-run counts must not leak into
        # its prompts or group states just because founding IDs happen to recur.
        # Discard them only when this run rebuilds pass 1 or the temporal stage.
        if (not restart and selected[0] != "themes" and "temporal" not in selected
                and (directory / "temporal.json").exists()):
            parser.error("label/group name pass 1 and would discard this run's temporal.json; "
                         "use label2/group2 for the final pass, or --no-split for a single-pass dataset")
        (directory / "temporal.json").unlink(missing_ok=True)
    try:
        timings = Timings.model_validate_json(
            (directory / "pipeline_timings.json").read_text(encoding="utf-8")).model_dump()
    except (OSError, ValueError):
        timings = dict.fromkeys(Timings.model_fields)
    pass_timings = {}
    split_enabled = True
    # The label stage right before purity starts each theme's judge calls as its label lands.
    position = selected.index("purity") if "purity" in selected else 0
    prefetch_stage = (selected[position - 1] if position and selected[position - 1].removesuffix("2") == "label"
                      and not args.offline and settings.theme_purity_rule != "off" else None)
    for stage in selected:
        if stage == prefetch_stage:
            from unwrapathon.themes.purity import JudgePrefetch
            try:
                args.purity_prefetch = JudgePrefetch(args.dataset, settings, args.purity_model,
                                                     provider=args.provider)
            except Exception as exc:  # noqa: BLE001 -- the early start is optional; purity sends later.
                print(f"HINT: purity calls start after labelling ({type(exc).__name__})", flush=True)
        if stage in {"embed2", "themes2"}:
            if "split" not in selected:
                # Checked before the loop: this slice starts at embed2 or themes2.
                status = json.loads((directory / "split_stats.json").read_text(encoding="utf-8"))
                split_enabled = status["enabled"]
            if not split_enabled:
                continue
        started = perf_counter()
        result = run_one(stage, args, settings, timings=timings.copy())
        if stage == "purity" and result and result.get("status") == "quota_stop":
            print("purity: quota stop; resume --from purity (membership not published)", flush=True)
            return 2
        if stage == "split":
            split_enabled = result["enabled"]
        duration = perf_counter() - started
        pass_timings[stage] = duration
        base = stage.removesuffix("2")
        if base in Timings.model_fields:
            timings[base] = sum(t for s, t in pass_timings.items() if s.removesuffix("2") == base)
        if stage == "purity" and result:
            for name, seconds in result.get("downstream_seconds", {}).items():
                pass_timings[f"purity_{name}"] = seconds
                timings[name] = (timings.get(name) or 0) + seconds
        write_json_atomic(directory / "pipeline_timings.json", timings)
        write_json_atomic(directory / "pipeline_pass_timings.json", pass_timings)
        # Report's single build/write cannot include its own completed duration.
        # Save it here only; the next report includes it (or null on the first run).
        print(f"{stage}: {duration:.3f}s", flush=True)
        if stage == "unwrapped":
            finish_rehearsal(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
