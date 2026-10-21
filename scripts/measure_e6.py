"""E6: fresh offline pipeline to first HTTP 200, with existing raw/model/label caches."""

import argparse
import json
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

from unwrapathon.config import load_env
from unwrapathon.paths import processed_dir


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise URLError("Readiness probe must not follow redirects")


def main(argv: list[str] | None = None) -> int:
    load_env()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--raw", required=True, action="append")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("--port must be in [1, 65535]")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind(("127.0.0.1", args.port))
    except OSError as exc:
        parser.exit(1, f"Cannot measure E6: 127.0.0.1:{args.port} is unavailable: {exc}\n")
    root = Path(__file__).resolve().parents[1]
    directory = processed_dir(args.dataset)
    command = [sys.executable, str(root / "scripts/run_pipeline.py"),
               "--dataset", args.dataset, "--offline"]
    for pattern in args.raw:
        command.extend(["--raw", pattern])
    started = time.perf_counter()
    subprocess.run(command, cwd=root, check=True)
    server = subprocess.Popen([sys.executable, str(root / "scripts/serve.py"),
                               "--dataset", args.dataset, "--port", str(args.port)], cwd=root)
    try:
        opener = build_opener(ProxyHandler({}), NoRedirect())  # Loopback only, even on redirect.
        deadline = time.perf_counter() + 120
        while True:
            if server.poll() is not None:
                raise RuntimeError(f"Server exited before readiness (code {server.returncode})")
            try:
                with opener.open(f"http://127.0.0.1:{args.port}/themes", timeout=1) as response:
                    if response.status == 200:
                        elapsed = time.perf_counter() - started
                        break
            except (URLError, TimeoutError, OSError):
                pass
            if time.perf_counter() >= deadline:
                raise TimeoutError("Server did not answer /themes within 120 seconds")
            time.sleep(0.05)
        run = json.loads((directory / "run.json").read_text(encoding="utf-8"))
        print(f"total_wall_s: {elapsed:.3f}")
        print(f"blocks: {run['meta']['counts']['blocks']}")
        print("timings_s: " + json.dumps(run["meta"]["timings_s"], sort_keys=True))
    finally:
        if server.poll() is None:
            server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
