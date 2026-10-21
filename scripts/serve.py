"""Serve an existing run.json on loopback only; no model loading."""

import argparse
from pathlib import Path

import uvicorn

from unwrapathon.config import load_env
from unwrapathon.paths import processed_dir
from unwrapathon.report.api import create_app


def main(argv: list[str] | None = None) -> int:
    load_env()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--run", type=Path)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("--port must be in [1, 65535]")
    target = args.run if args.run is not None else processed_dir(args.dataset) / "run.json"
    uvicorn.run(create_app(target), host="127.0.0.1", port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
