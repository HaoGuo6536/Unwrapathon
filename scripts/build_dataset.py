"""Pull, build, report and serve a new Steam or Google Play dataset."""

import argparse
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path

import httpx

from unwrapathon.paths import processed_dir, raw_path

ROOT = Path(__file__).resolve().parents[1]
PROTECTED = {"spotify_90d", "spotify_6w", "gplay_apps", "steam_games"}
# Mirrors run_pipeline.py's SINGLE_STAGES; tests/test_build_dataset.py keeps the two in step.
STAGES = "ingest -> embed -> themes -> temporal -> label -> purity -> group -> report -> unwrapped"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--steam", action="append", metavar="APP_ID")
    source.add_argument("--gplay", action="append", metavar="APP_ID")
    parser.add_argument("--dataset", help="Portable lowercase name: letters, digits, underscores")
    parser.add_argument("--days", type=int)
    parser.add_argument("--max-items", type=int)
    parser.add_argument("--language", help="Steam only: language name, e.g. english")
    parser.add_argument("--lang", help="Google Play only: language code, e.g. en")
    parser.add_argument("--country", help="Google Play only")
    parser.add_argument("--offline", action="store_true", help="Use cached raw data and labels only")
    parser.add_argument("--rebuild", action="store_true", help=(
        "Re-run only the same apps: keep existing records, merge new raw files, and reuse "
        "window_days. Other cached artifacts remain; use a new --dataset for a fresh build."))
    parser.add_argument("--no-serve", action="store_true")
    parser.add_argument("--no-unwrapped", action="store_true", help="Stop the pipeline at report; skip recap sidecars")
    parser.add_argument("--ui", choices=("react", "streamlit", "none"), default="react")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("--port must be in [1, 65535]")
    if any(value is not None and value < 0 for value in (args.days, args.max_items)):
        parser.error("--days and --max-items must be non-negative")
    if args.steam and args.country is not None:
        parser.error("--country is only supported for Google Play")
    if args.steam and args.lang is not None:
        parser.error("--lang is Google Play only; use --language french for Steam")
    if args.gplay and args.language is not None:
        parser.error("--language is Steam only; use --lang fr for Google Play")
    return args


def dataset_name(source: str, apps: list[str]) -> str:
    prefix = "steam" if source == "steam" else "gplay"
    first = re.sub(r"[.-]", "_", apps[0].lower())
    suffix = f"_plus{len(apps) - 1}" if len(apps) > 1 else ""
    return f"{prefix}_{first}{suffix}"


def validate_target(args: argparse.Namespace, source: str, apps: list[str],
                    day: date) -> tuple[str, Path]:
    if len({app.lower() for app in apps}) != len(apps):
        raise ValueError("Duplicate app IDs are not supported")
    for app in apps:
        if source == "steam" and re.fullmatch(r"[1-9][0-9]*", app) is None:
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


def pull_command(args: argparse.Namespace, source: str, app: str, day: date) -> list[str]:
    script = "pull_steam.py" if source == "steam" else "pull_reviews.py"
    command = [sys.executable, str(ROOT / "scripts" / script), "--app-id", app,
               "--per-app", "--date", day.isoformat()]
    for flag, value in (("--days", args.days), ("--max-items", args.max_items),
                        ("--language" if source == "steam" else "--lang",
                         args.language if source == "steam" else args.lang),
                        ("--country", args.country)):
        if value is not None:
            command.extend([flag, str(value)])
    return command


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
    print(f"Records: {counts['records']}; themes: {counts['themes']}; topics: {len(run.get('topics', []))}")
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


def start_child(command: list[str], *, cwd: Path, env: dict[str, str]) -> subprocess.Popen:
    # Isolate the owned process tree so Ctrl+C cleanup also reaches npm's Vite child.
    options = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
               else {"start_new_session": True})
    return subprocess.Popen(command, cwd=cwd, env=env, **options)


def stop_children(children: list[tuple[str, subprocess.Popen]]) -> None:
    errors = []
    for _, child in reversed(children):
        # A launcher may have exited while descendants are still alive.
        try:
            try:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"], check=False,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
                else:
                    os.killpg(child.pid, signal.SIGTERM)
                    if child.poll() is None:
                        child.terminate()
                child.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"], check=False,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
                else:
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    child.kill()
                child.wait(timeout=5)
        except BaseException as exc:  # noqa: BLE001 -- finish all cleanup, then re-raise.
            # A second Ctrl+C or a failed fallback must not skip the other tree.
            errors.append(exc)
    if errors:
        raise errors[0]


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


def check_port(port: int) -> None:
    try:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", port))
    except OSError as exc:
        raise OSError(f"Port {port} is unavailable: {exc}") from exc


def check_ports(args: argparse.Namespace) -> None:
    if args.no_serve:
        return
    ui_port = {"react": 5173, "streamlit": 8501}.get(args.ui)
    if args.port == ui_port:
        raise ValueError(f"Port {args.port} is requested for both API and UI; choose another --port")
    for port in (args.port, ui_port):
        if port is not None:
            check_port(port)


def wait_for_ui(child: subprocess.Popen, url: str, timeout: float = 30) -> None:
    deadline = time.monotonic() + timeout
    with httpx.Client(timeout=1, trust_env=False) as client:
        while time.monotonic() < deadline:
            if child.poll() is not None:
                raise RuntimeError(f"UI exited before readiness at {url} (exit {child.returncode})")
            try:
                if client.get(url).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.2)
    raise RuntimeError(f"UI did not become ready at {url} within {timeout}s")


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
    source = "steam" if args.steam else "app_store"
    apps = args.steam or args.gplay
    step = "validation"
    serving = False
    try:
        day = datetime.now(UTC).date()
        dataset, directory = validate_target(args, source, apps, day)
        files = [find_raw(source, app, day, args.offline) for app in apps]
        env = child_environment(args.offline)
        print(f"Source: {source}; apps: {', '.join(apps)}; dataset: {dataset}")
        for app, path in zip(apps, files, strict=True):
            print(f"Raw {app}: {path} ({'cached' if path.is_file() else 'pull planned'})")
        stages = STAGES.removesuffix(" -> unwrapped") if args.no_unwrapped else STAGES
        print(f"Stages: {'cached raw' if args.offline else 'pull/cache'} -> {stages} (--no-split)")
        print("Labelling and purity checks: " + ("offline; no live calls" if args.offline
                                                 else "LIVE (cache misses); Gemini default"))
        print("Serve: " + ("disabled" if args.no_serve else f"API port {args.port}; UI {args.ui}"), flush=True)
        step = "port precheck"
        check_ports(args)
        for app, path in zip(apps, files, strict=True):
            step = f"pull {source} app {app}"
            if path.is_file():
                print(f"{app}: cached ({path}); existing pull settings are unchanged", flush=True)
            else:
                if args.offline:
                    raise FileNotFoundError(f"Offline raw cache disappeared before build: {path}")
                subprocess.run(pull_command(args, source, app, day), check=True, cwd=ROOT, env=env)
                if not path.is_file():
                    raise FileNotFoundError(f"Pull succeeded but expected raw file is missing: {path}")
                print(f"{app}: pulled ({path})", flush=True)
            with path.open(encoding="utf-8") as raw:
                count = sum(1 for line in raw if line.strip())
            print(f"{app}: {count} non-empty raw records", flush=True)
            if count == 0:
                raise ValueError(f"0 reviews in {path}; delete that file to re-pull with different "
                                 "--days/--max-items or source-specific language settings")
        step = "pipeline"
        command = [sys.executable, str(ROOT / "scripts/run_pipeline.py"), "--dataset", dataset]
        for path in files:
            command.extend(["--raw", str(path)])
        command.append("--no-split")
        if args.no_unwrapped:
            command.extend(["--until", "report"])
        if args.offline:
            command.append("--offline")
        subprocess.run(command, check=True, cwd=ROOT, env=env)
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


if __name__ == "__main__":
    raise SystemExit(main())
