"""Pull YouTube top-level comments once into the offline raw cache."""

import argparse
from datetime import UTC, date, datetime

import httpx

from unwrapathon.config import load_env
from unwrapathon.ingest.adapters.base import load_salt
from unwrapathon.ingest.adapters.youtube import YouTubeAdapter
from unwrapathon.ingest.cache import write_raw_cache
from unwrapathon.log import get_logger
from unwrapathon.paths import raw_path


def main(argv=None, client_factory=None) -> int:
    """client_factory is an httpx.Client-compatible context-manager factory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video-id", action="append", required=True)
    parser.add_argument("--max-pages", type=int, default=10)
    parser.add_argument("--date", type=date.fromisoformat)
    args = parser.parse_args(argv)
    if args.max_pages < 1:
        parser.error("--max-pages must be positive")
    load_env()
    day = args.date or datetime.now(UTC).date()
    if raw_path("youtube", day).exists():
        get_logger(__name__).info("cache exists, not fetching")
        return 0
    salt = load_salt()
    with (client_factory or httpx.Client)(timeout=30.0) as client:
        adapter = YouTubeAdapter(salt=salt, client=client)
        write_raw_cache("youtube", adapter.fetch(args.video_id, args.max_pages), day)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
