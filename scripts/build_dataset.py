"""Pull, build, report and serve a new Steam or Google Play dataset."""

import argparse
import importlib.util
import json
import math
import os
import shutil
import signal
import socket  # noqa: F401 -- retained for callers patching the CLI's socket module.
import subprocess
import sys
import time
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx

from unwrapathon.config import require_openai_key
from unwrapathon.devserver import check_port, start_child, wait_for_ui
from unwrapathon.devserver import stop_children as _stop_children
from unwrapathon.ingest.cache import coverage_until, discard_raw_cache, read_coverage
from unwrapathon.ingest.pull_window import end_of
from unwrapathon.ingest.targets import PROTECTED, dataset_name, valid_steam_id
from unwrapathon.paths import cache_dir, processed_dir, raw_path

ROOT = Path(__file__).resolve().parents[1]

# Mirrors run_pipeline.py's SINGLE_STAGES; tests/test_build_dataset.py keeps the two in step.
STAGES = "ingest -> embed -> themes -> temporal -> label -> purity -> group -> report -> unwrapped"
REHEARSAL_HINT = "HINT: the note card was not rehearsed; it stays withheld"
DEFAULT_DAYS = 90  # The pull scripts' own default window.
_SCRIPTS = {}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--steam", action="append", metavar="APP_ID")
    source.add_argument("--gplay", action="append", metavar="APP_ID")
    parser.add_argument("--dataset", help="Portable lowercase name: letters, digits, underscores")
    parser.add_argument("--days", type=int)
    parser.add_argument("--end-date", type=date.fromisoformat, help=(
        "Last UTC day of the window (YYYY-MM-DD, inclusive; default today). --days counts back "
        "from it, and only reviews from those days are kept."))
    parser.add_argument("--max-items", type=int)
    parser.add_argument("--language", help="Steam only: language name, e.g. english")
    parser.add_argument("--lang", help="Google Play only: language code, e.g. en")
    parser.add_argument("--country", help="Google Play only")
    parser.add_argument("--offline", action="store_true", help="Use cached raw data and labels only")
    parser.add_argument("--rebuild", action="store_true", help=(
        "Re-run the same apps with the selected days and review limit, reusing cached raw "
        "reviews and model answers where available."))
    parser.add_argument("--no-serve", action="store_true")
    parser.add_argument("--no-unwrapped", action="store_true", help="Stop the pipeline at report; skip recap sidecars")
    parser.add_argument("--ui", choices=("react", "streamlit", "none"), default="react")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--chunk-days", type=int, default=0, help=(
        "Pull only the newest N days first and add N more while the build has fewer than "
        "--min-topics topics, up to --days (default 90). 0 pulls the whole window at once."))
    parser.add_argument("--min-topics", type=int, default=5)
    parser.add_argument("--in-process", action="store_true",
                        help="Run pulls and the pipeline in this process (the hub's warm worker)")
    parser.add_argument("--rehearse-question", help="In-process only: rehearse the note card beside Unwrapped")
    parser.add_argument("--call-cap", type=int, help="Answers this build may use; the rehearsal reserves 2")
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("--port must be in [1, 65535]")
    if any(value is not None and value < 0 for value in (args.days, args.max_items)):
        parser.error("--days and --max-items must be non-negative")
    if args.chunk_days < 0 or args.min_topics < 0:
        parser.error("--chunk-days and --min-topics must be non-negative")
    if args.end_date is not None and args.end_date > datetime.now(UTC).date():
        parser.error("--end-date must not be in the future")
    if args.rehearse_question is not None and not args.in_process:
        parser.error("--rehearse-question runs inside --in-process builds only")
    if args.steam and args.country is not None:
        parser.error("--country is only supported for Google Play")
    if args.steam and args.lang is not None:
        parser.error("--lang is Google Play only; use --language french for Steam")
    if args.gplay and args.language is not None:
        parser.error("--language is Steam only; use --lang fr for Google Play")
    return args


def validate_target(args: argparse.Namespace, source: str, apps: list[str],
                    day: date) -> tuple[str, Path]:
    if len({app.lower() for app in apps}) != len(apps):
        raise ValueError("Duplicate app IDs are not supported")
    for app in apps:
        if source == "steam" and not valid_steam_id(app):
            raise ValueError(f"Steam app ID must be a positive decimal integer: {app!r}")
        raw_path(source, day, app=app)  # Use the pull scripts' portable-app contract.
    name = args.dataset if args.dataset is not None else dataset_name(source, apps)
    if name in PROTECTED:
        raise ValueError(f"Protected dataset: {name}; never rebuilt by this command")
    try:
        directory = processed_dir(name)
        raw_path(source, day, app=name)  # Also reject Windows device names and overlong names.
    except ValueError as exc:
        raise ValueError(f"Invalid dataset name: {name!r}") from exc
    if directory.is_symlink() or directory.resolve() != directory.absolute():
        raise ValueError(f"Dataset destination must not traverse a link: {directory}")
    if directory.exists():
        manifest_path = directory / "dataset.json"
        if not manifest_path.is_file():
            raise ValueError(f"Incomplete earlier build: {manifest_path} is missing; "
                             f"delete {directory} manually to start again (regenerable output)")
        if not args.rebuild:
            raise ValueError(f"Dataset already exists: {directory}; use --rebuild explicitly")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("source_type") != source:
            raise ValueError(f"Cannot rebuild {name}: source_type is {manifest.get('source_type')!r}, "
                             f"not {source!r}")
        if manifest_apps(manifest, source) != {app.lower() for app in apps}:
            raise ValueError(f"Cannot rebuild {name}: requested apps differ from dataset.json "
                             "raw_files; --rebuild requires the same app set. Use a new --dataset.")
    return name, directory


def manifest_apps(manifest: dict, source: str) -> set[str]:
    files = manifest.get("raw_files")
    if not isinstance(files, list) or not files:
        raise ValueError("Cannot rebuild: dataset.json raw_files must identify the existing apps")
    apps = set()
    for filename in files:
        path = Path(filename)
        app = path.parent.name
        day = date.fromisoformat(path.stem)
        if path.resolve() != raw_path(source, day, app=app).resolve():
            raise ValueError(f"Cannot rebuild: raw_files entry is not a per-app cache: {path}")
        apps.add(app.lower())
    return apps


def find_raw(source: str, app: str, day: date, offline: bool) -> Path:
    target = raw_path(source, day, app=app)
    if not offline or target.is_file():
        return target
    # Offline builds may use an earlier pull, but never a legacy shared-source cache.
    for candidate in sorted(target.parent.glob("*.jsonl"), reverse=True):
        try:
            cached_day = date.fromisoformat(candidate.stem)
        except ValueError:
            continue
        expected = raw_path(source, cached_day, app=app)
        if cached_day <= day and candidate == expected and expected.is_file():
            return expected
    raise FileNotFoundError(f"Offline raw cache missing for {source} app {app}: {target.parent}")


def pull_command(args: argparse.Namespace, source: str, app: str, day: date,
                 days: int | None = None, extend: bool = False) -> list[str]:
    """days overrides --days for one chunk; extend adds the older part to today's cache."""
    script = "pull_steam.py" if source == "steam" else "pull_reviews.py"
    command = [sys.executable, str(ROOT / "scripts" / script), "--app-id", app,
               "--per-app", "--date", day.isoformat()]
    for flag, value in (("--days", args.days if days is None else days), ("--max-items", args.max_items),
                        ("--language" if source == "steam" else "--lang",
                         args.language if source == "steam" else args.lang),
                        ("--country", args.country)):
        if value is not None:
            command.extend([flag, str(value)])
    if extend:
        command.append("--extend")
    if args.end_date is not None:
        command.extend(["--end-date", args.end_date.isoformat()])
    if source == "steam":
        # Steam filters by date: fetch sub-windows at once, about one per 30 days (4 to 8).
        window = days if days is not None else args.days if args.days is not None else DEFAULT_DAYS
        # Above --max-items, keep one share of every day rather than only the newest reviews.
        command.extend(["--sample", "--windows", str(min(8, max(4, -(-window // 30))))])
    return command


def covered_days(path: Path) -> float | None:
    """Days back from its end that a windowed pull covers; None for whole-window pulls."""
    coverage = read_coverage(path)
    return None if coverage is None else (coverage_until(path, coverage, time.time()) - coverage["since"]) / 86400


def stale_sample(path: Path, days: int, max_items: int | None, until: float | None) -> str | None:
    """Why a day-sampled raw cache cannot serve this request; None if it is not a sample or
    was drawn for exactly this window and review limit. Any other request needs a different
    share of every day, so reusing or extending the sample would skew it."""
    coverage = read_coverage(path)
    sample = (coverage or {}).get("sample")
    if not sample:
        return None
    if coverage["days"] != days:
        return f"it samples {coverage['days']} days, not {days}"
    if sample["max_items"] != max_items:
        return f"it samples {sample['max_items']} reviews, not {max_items}"
    if coverage.get("until") != until:
        return "it samples a window with a different end date"
    return None


def date_range(args: argparse.Namespace) -> tuple[str, str] | None:
    """The inclusive (start, end) days an --end-date build keeps; None counts back from now."""
    if args.end_date is None:
        return None
    window = args.days if args.days is not None else DEFAULT_DAYS
    return (args.end_date - timedelta(days=max(window, 1) - 1)).isoformat(), args.end_date.isoformat()



def load_script(name: str):
    """In-process steps import the sibling scripts once (never via sys.path)."""
    if name not in _SCRIPTS:
        spec = importlib.util.spec_from_file_location(f"_build_{name}", ROOT / "scripts" / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _SCRIPTS[name] = module
    return _SCRIPTS[name]


def run_step(args: argparse.Namespace, command: list[str], env: dict[str, str], **kwargs) -> None:
    """A child process, or an in-process call with the same exit-code contract."""
    if not args.in_process:
        subprocess.run(command, check=True, cwd=ROOT, env=env)
        return
    try:
        code = load_script(Path(command[1]).stem).main(command[2:], **kwargs)
    except SystemExit as exc:  # argparse errors and explicit exits keep their codes.
        code = exc.code if isinstance(exc.code, int) else 1
    if code:
        raise subprocess.CalledProcessError(code, command)


def make_rehearsal(args: argparse.Namespace, dataset: str):
    """The note-card rehearsal, run beside Unwrapped with the hub's 2-answer reservation."""
    labels = cache_dir("labels")
    baseline = {path.name for path in labels.glob("*.json")}
    audit = processed_dir(dataset) / "ransom_rehearsals.jsonl"
    offset = audit.stat().st_size if audit.exists() else 0

    def answers():
        count = len({path.name for path in labels.glob("*.json")} - baseline)
        if audit.exists():
            with audit.open("rb") as stream:
                stream.seek(offset)
                count += sum(1 for line in stream if line.strip())
        return count

    def rehearse(name: str) -> list[str]:
        if args.call_cap is not None and args.call_cap - answers() < 2:
            return [REHEARSAL_HINT + " (needs room for up to 2 answers)"]
        started = time.perf_counter()
        try:
            code = load_script("prerun_ransom").main(["--dataset", name, "--question", args.rehearse_question])
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 1
        if code:
            return [REHEARSAL_HINT]
        return [f"rehearse: {time.perf_counter() - started:.3f}s"]

    return rehearse


def count_topics(directory: Path) -> int:
    run = json.loads((directory / "run.json").read_text(encoding="utf-8"))
    return sum(not topic.get("set_aside") for topic in run.get("topics", []))


def count_themes(directory: Path) -> int:
    meta = json.loads((directory / "themes_meta.json").read_text(encoding="utf-8"))
    return int(meta.get("n_themes", 0))


def child_environment(offline: bool) -> dict[str, str]:
    env = os.environ.copy()
    if offline:
        env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    return env


def pull_hint() -> None:
    print("HINT: small pulls can give no themes because of the cluster floor; try larger "
          "--max-items/--days. Raw caches are per app per day: delete the named raw file "
          "to re-pull today, or wait for a later day. A new dataset name alone reuses it.",
          file=sys.stderr)


def print_report(directory: Path) -> None:
    run = json.loads((directory / "run.json").read_text(encoding="utf-8"))
    stats = json.loads((directory / "label_stats.json").read_text(encoding="utf-8"))
    counts = run["meta"]["counts"]
    topics = run.get("topics", [])
    shown = [topic for topic in topics if not topic.get("set_aside")]
    print(f"Records: {counts['records']}; themes: {counts['themes']}; topics: {len(shown)}")
    if len(shown) < len(topics):
        print(f"Topics set aside beyond the cap (shown under Other topics): {len(topics) - len(shown)}")
    verdicts = Counter((theme.get("verification") or {}).get("verdict", "UNLABELLED")
                       for theme in run["themes"])
    print("Theme verdicts (including children): " + ", ".join(
        f"{verdict}={verdicts[verdict]}" for verdict in ("VERIFIED", "PARTIAL", "REJECTED", "UNLABELLED")))
    print(f"Labels: API calls={stats['api_calls']}; cache hits={stats['cache_hits']}")
    group_path = directory / "group_stats.json"
    if group_path.is_file():
        groups = json.loads(group_path.read_text(encoding="utf-8"))
        print(f"Group labels: API calls={groups['api_calls']}; cache hits={groups['cache_hits']}")
    for fallback in run["meta"]["fallbacks"]:
        print(fallback)
    if counts["themes"] < 2:
        print("WARNING: fewer than 2 themes. Small pulls may produce few or no clusters "
              "because of the cluster floor.")
        pull_hint()
    sys.stdout.flush()


def stop_children(children: list[tuple[str, subprocess.Popen]]) -> None:
    # Keep the script's existing module-injection seam; implementation lives in devserver.
    _stop_children(children, platform=os, signals=signal)


def wait_for_api(child: subprocess.Popen, url: str, dataset: str, timeout: float = 30) -> None:
    deadline = time.monotonic() + timeout
    with httpx.Client(timeout=1, trust_env=False) as client:
        while time.monotonic() < deadline:
            if child.poll() is not None:
                raise RuntimeError(f"API exited before readiness at {url} (exit {child.returncode})")
            try:
                response = client.get(url + "/themes")
                if response.status_code == 200 and response.json().get("meta", {}).get("dataset") == dataset:
                    return
            except (httpx.HTTPError, ValueError):
                pass
            time.sleep(0.2)
    raise RuntimeError(f"API did not become ready at {url} within {timeout}s")


def check_ports(args: argparse.Namespace) -> None:
    if args.no_serve:
        return
    ui_port = {"react": 5173, "streamlit": 8501}.get(args.ui)
    if args.port == ui_port:
        raise ValueError(f"Port {args.port} is requested for both API and UI; choose another --port")
    for port in (args.port, ui_port):
        if port is not None:
            check_port(port)


def serve(args: argparse.Namespace, dataset: str, env: dict[str, str]) -> int:
    api_url = f"http://127.0.0.1:{args.port}"
    children = []
    step = "serve API"
    try:
        # Do not mistake another agent's already-running server for our child.
        check_ports(args)
        command = [sys.executable, str(ROOT / "scripts/serve.py"), "--dataset", dataset,
                   "--port", str(args.port)]
        if args.offline:
            command.append("--offline")
        children.append((step, start_child(command, cwd=ROOT, env=env)))
        wait_for_api(children[0][1], api_url, dataset)
        print(f"API ready: {api_url}/docs", flush=True)
        if args.ui == "react":
            step = "serve React UI"
            npm = shutil.which("npm")
            if npm is None:
                print("npm not found; continuing with API only. Manual command from web/:")
                print(f"  API_TARGET={api_url} npm run dev")
            else:
                check_port(5173)
                children.append((step, start_child([npm, "run", "dev"], cwd=ROOT / "web",
                                                  env={**env, "API_TARGET": api_url})))
                wait_for_ui(children[-1][1], "http://127.0.0.1:5173")
                print("Open http://127.0.0.1:5173", flush=True)
        elif args.ui == "streamlit":
            step = "serve Streamlit UI"
            check_port(8501)
            command = [sys.executable, "-m", "streamlit", "run", str(ROOT / "scripts/streamlit_app.py"),
                       "--server.address", "127.0.0.1", "--server.port", "8501",
                       "--server.headless", "true", "--", "--api", api_url]
            children.append((step, start_child(command, cwd=ROOT, env=env)))
            wait_for_ui(children[-1][1], "http://127.0.0.1:8501")
            print("Open http://127.0.0.1:8501", flush=True)
        print("Ctrl+C stops the API and UI.", flush=True)
        while True:
            for step, child in children:
                code = child.poll()
                if code is not None:
                    port = args.port if step == "serve API" else (5173 if args.ui == "react" else 8501)
                    raise RuntimeError(f"child exited unexpectedly (exit {code}; port {port})")
            time.sleep(0.2)
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError) as exc:
        print(f"FAILED {step}: {exc}", file=sys.stderr)
        return 1
    finally:
        stop_children(children)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.offline:
        require_openai_key()  # Before any pull: embedding would fail after it.
    source = "steam" if args.steam else "app_store"
    apps = args.steam or args.gplay
    step = "validation"
    serving = False
    try:
        # A window that ends before today is cached under its end day, apart from today's pull.
        day = min(datetime.now(UTC).date(), args.end_date or date.max)
        dataset, directory = validate_target(args, source, apps, day)
        span = date_range(args)
        files = [find_raw(source, app, day, args.offline) for app in apps]
        env = child_environment(args.offline)
        print(f"Source: {source}; apps: {', '.join(apps)}; dataset: {dataset}")
        for app, path in zip(apps, files, strict=True):
            print(f"Raw {app}: {path} ({'cached' if path.is_file() else 'pull planned'})")
        stages = STAGES.removesuffix(" -> unwrapped") if args.no_unwrapped else STAGES
        print(f"Stages: {'cached raw' if args.offline else 'pull/cache'} -> {stages} (--no-split)")
        print("Embeddings: OpenAI text-embedding-3-small" + (" (cached vectors only)" if args.offline else ""))
        print("Labelling and purity checks: " + ("offline; no live calls" if args.offline
                                                 else "LIVE (cache misses); OpenAI"))
        print("Serve: " + ("disabled" if args.no_serve else f"API port {args.port}; UI {args.ui}"), flush=True)
        step = "port precheck"
        check_ports(args)
        window = args.days if args.days is not None else DEFAULT_DAYS
        chunk = args.chunk_days if 0 < args.chunk_days < window and not args.offline else 0
        target = chunk or args.days
        # Selections end at the window's end: now, or the midnight after --end-date.
        selection_end = end_of(args.end_date, time.time())
        # A pull records "until" only for an end date already past, as pull_steam.py does.
        past_end = end_of(args.end_date, math.inf)
        sample_until = past_end if past_end < time.time() else None

        def pull_all(days):
            """Pull or extend each app to `days`; returns the per-app review counts."""
            nonlocal step
            counts = []
            for app, path in zip(apps, files, strict=True):
                step = f"pull {source} app {app}"
                stale = stale_sample(path, window if days is None else days, args.max_items,
                                     sample_until) if path.is_file() else None
                if stale and args.offline:
                    print(f"WARNING: {app}: cached raw is a day sample for another request ({stale}); "
                          "offline, so it is used as it is", flush=True)
                elif stale:
                    print(f"{app}: cached raw is a day sample for another request ({stale}); "
                          "pulling again", flush=True)
                    discard_raw_cache(path)
                covered = covered_days(path) if path.is_file() else None
                extend = (path.is_file() and not args.offline and days is not None
                          and (covered is None or covered < days - 0.01))
                if path.is_file() and not extend:
                    print(f"{app}: cached ({path}); applying requested selection", flush=True)
                else:
                    if args.offline:
                        raise FileNotFoundError(f"Offline raw cache disappeared before build: {path}")
                    run_step(args, pull_command(args, source, app, day, days, extend), env)
                    if not path.is_file():
                        raise FileNotFoundError(f"Pull succeeded but expected raw file is missing: {path}")
                    print(f"{app}: {'extended to ' + str(days) + ' days' if extend else 'pulled'} ({path})",
                          flush=True)
                with path.open(encoding="utf-8") as raw:
                    count = sum(1 for line in raw if line.strip())
                print(f"{app}: {count} non-empty raw records", flush=True)
                counts.append((path, count))
            return counts

        def more_days(reason):
            """Add one chunk while the window allows it (PLAN-020 D3)."""
            nonlocal target
            if not chunk or target >= window:
                return False
            target = min(target + chunk, window)
            print(f"HINT: {reason}; adding the next {chunk} days (now {target} of {window})", flush=True)
            return True

        def pipeline(first=None, last=None, rehearsal=None):
            nonlocal step
            step = "pipeline"
            command = [sys.executable, str(ROOT / "scripts/run_pipeline.py"), "--dataset", dataset]
            for path in files:
                command.extend(["--raw", str(path)])
            command.append("--no-split")
            command.extend(["--replace-records", "--window-days", str(target or window),
                            "--selection-end", str(selection_end)])
            if args.max_items is not None:
                command.extend(["--max-items", str(args.max_items)])
            if first is not None:
                command.extend(["--from", first])
            if last is not None:
                command.extend(["--until", last])
            elif args.no_unwrapped:
                command.extend(["--until", "report"])
            if args.offline:
                command.append("--offline")
            if span is not None:
                command.extend(["--start-date", span[0], "--end-date", span[1]])
            run_step(args, command, env, **({"rehearsal": rehearsal} if args.in_process else {}))

        rehearsal = (make_rehearsal(args, dataset) if args.rehearse_question and not args.offline
                     and not args.no_unwrapped else None)
        while True:
            counts = pull_all(target)
            selection_end = end_of(args.end_date, time.time())
            empty = [path for path, count in counts if count == 0]
            if empty:
                if more_days("no reviews yet in the newest window"):
                    continue
                raise ValueError(f"0 reviews in {empty[0]}; delete that file to re-pull with different "
                                 "--days/--max-items or source-specific language settings")
            if chunk and target < window:
                # Count themes before spending any model calls on a chunk that is too small.
                pipeline(last="themes")
                themes = count_themes(directory)
                if themes < args.min_topics and more_days(f"{themes} themes from the newest {target} days"):
                    continue
                pipeline(first="temporal", rehearsal=rehearsal)
            else:
                pipeline(rehearsal=rehearsal)
            if chunk and target < window:
                step = "report"
                topics = count_topics(directory)
                if topics < args.min_topics and more_days(f"{topics} topics from the newest {target} days"):
                    continue
            break
        step = "report"
        print_report(directory)
        if args.no_serve:
            return 0
        serving = True
        return serve(args, dataset, env)
    except KeyboardInterrupt:
        if not serving:
            print(f"FAILED {step}: interrupted", file=sys.stderr)
            if step.startswith("pull "):
                print("If a .jsonl.lock remains, delete it only when no other pull is running.",
                      file=sys.stderr)
        return 0 if serving else 130
    except subprocess.CalledProcessError as exc:
        # Child stderr is inherited, not swallowed; retain its exit code.
        print(f"FAILED {step}: exit {exc.returncode}", file=sys.stderr)
        if step == "pipeline":
            pull_hint()
        return exc.returncode if exc.returncode > 0 else 1
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"FAILED {step}: {exc}", file=sys.stderr)
        return 1
    except RuntimeError as exc:
        if not step.startswith("pull "):
            raise
        # A store that stops answering (Steam or Google Play down) is a message, not a traceback.
        print(f"FAILED {step}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
