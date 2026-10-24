"""Serve every built dataset and the build UI on loopback only."""

import argparse
import os
import shutil
import sys
import time
from pathlib import Path

import uvicorn

from unwrapathon.config import Settings, load_env, require_openai_key
from unwrapathon.devserver import check_port, start_child, stop_children, wait_for_ui
from unwrapathon.hub.app import create_hub
from unwrapathon.hub.jobs import contain_hub_process
from unwrapathon.log import get_logger
from unwrapathon.paths import data_dir

ROOT = Path(__file__).resolve().parents[1]
logger = get_logger(__name__)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--default-dataset")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--no-ask-model", action="store_true")
    parser.add_argument("--max-loaded", type=int, default=3)
    parser.add_argument("--call-cap", type=int, default=400)
    parser.add_argument("--ui", choices=("react", "streamlit", "none"), default="react")
    parser.add_argument("--no-warm-worker", action="store_true",
                        help="Start each build cold instead of keeping a warm worker ready")
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535 or args.max_loaded < 1 or args.call_cap < 1:
        parser.error("port must be in [1, 65535]; max-loaded and call-cap must be positive")
    return args


def main(argv=None):
    args = parse_args(argv)
    if not args.offline:
        require_openai_key()  # Before any child starts; offline serving never reads credentials.
    if args.ui == "none":
        try:
            _custody = contain_hub_process()  # Held for the process lifetime; closing it kills builds.
        except OSError as exc:
            _custody = None
            logger.warning("Hub could not join a kill-on-close Job Object (%s); each build is still "
                           "assigned its own, with PID recovery on restart", exc)
        # Offline serving never reads credentials, even indirectly through dotenv.
        if not args.offline:
            load_env()
        settings = Settings()
        client = None
        if not args.offline:
            try:
                from unwrapathon.label.client import make_sync_client, resolve_provider

                client = make_sync_client(resolve_provider(settings), settings)
            except Exception as exc:  # noqa: BLE001 -- cached cards remain available without keys.
                logger.warning("Live questions unavailable (%s)", type(exc).__name__)
        app = create_hub(data_dir() / "processed", client=client, settings=settings,
                         offline=args.offline, max_loaded=args.max_loaded, call_cap=args.call_cap,
                         default_dataset=args.default_dataset, port=args.port, no_ask_model=args.no_ask_model,
                         warm_worker=not args.no_warm_worker)
        uvicorn.run(app, host="127.0.0.1", port=args.port)
        return 0
    children = []
    url = f"http://127.0.0.1:{args.port}"
    ui_port = 5173 if args.ui == "react" else 8501
    try:
        if args.port == ui_port:
            raise ValueError("API and UI need different ports")
        check_port(args.port)
        check_port(ui_port)
        command = [sys.executable, str(ROOT / "scripts/hub.py"), "--ui", "none",
                   "--port", str(args.port), "--max-loaded", str(args.max_loaded),
                   "--call-cap", str(args.call_cap)]
        if args.default_dataset:
            command.extend(["--default-dataset", args.default_dataset])
        for flag in ("offline", "no_ask_model", "no_warm_worker"):
            if getattr(args, flag):
                command.append("--" + flag.replace("_", "-"))
        environment = os.environ.copy()
        children.append(("hub", start_child(command, cwd=ROOT, env=environment)))
        wait_for_ui(children[-1][1], url + "/hub")
        if args.ui == "react":
            npm = shutil.which("npm")
            if npm is None:
                raise RuntimeError("npm not found; use --ui none to serve without React")
            children.append(("react", start_child([npm, "run", "dev"], cwd=ROOT / "web",
                                                  env={**environment, "API_TARGET": url})))
        else:
            command = [sys.executable, "-m", "streamlit", "run", str(ROOT / "scripts/streamlit_app.py"),
                       "--server.address", "127.0.0.1", "--server.port", "8501",
                       "--server.headless", "true", "--", "--api", url]
            children.append(("streamlit", start_child(command, cwd=ROOT, env=environment)))
        wait_for_ui(children[-1][1], f"http://127.0.0.1:{ui_port}")
        print(f"Open http://127.0.0.1:{ui_port}; Ctrl+C stops the hub and UI.", flush=True)
        while True:
            for name, child in children:
                if child.poll() is not None:
                    raise RuntimeError(f"{name} exited unexpectedly ({child.returncode})")
            time.sleep(0.2)
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"FAILED serve hub: {exc}", file=sys.stderr)
        return 1
    finally:
        stop_children(children)


if __name__ == "__main__":
    raise SystemExit(main())
