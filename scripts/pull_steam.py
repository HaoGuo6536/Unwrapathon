"""Pull Steam user reviews of one app once into the offline raw cache."""

import argparse
from datetime import UTC, date, datetime, timedelta

import httpx

from unwrapathon.config import load_env
from unwrapathon.ingest.adapters.base import load_salt
from unwrapathon.ingest.adapters.steam import SteamAdapter
from unwrapathon.ingest.cache import write_raw_cache
from unwrapathon.log import get_logger
from unwrapathon.paths import raw_path


def main(argv=None, client_factory=None) -> int:
    """client_factory is an httpx.Client-compatible context-manager factory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-id", type=int, required=True, help="Steam app id, e.g. 1091500")
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--date", type=date.fromisoformat,
                        help="Only labels the cache file; the since window is counted back from now")
    parser.add_argument("--allow-partial", action="store_true",
                        help="Cache incomplete Steam pulls with a FALLBACK warning")
    parser.add_argument("--max-items", type=int)
    parser.add_argument("--per-app", action="store_true", help="Cache separately by app id")
    parser.add_argument("--language", default="english")
    parser.add_argument("--profile-links", action="store_true",
                        help="Link each review on its author's profile (stores the public steamid)")
    args = parser.parse_args(argv)

    if args.app_id < 1:
        parser.error("--app-id must be positive")
    if args.days < 0 or (args.max_items is not None and args.max_items < 0):
        parser.error("--days and --max-items must be non-negative")
    load_env()
    now = datetime.now(UTC)
    day = args.date or now.date()
    app = str(args.app_id) if args.per_app else None
    target = raw_path("steam", day, app=app)
    if target.exists():
        get_logger(__name__).info("cache exists, not fetching: %s", target)
        return 0
    salt = load_salt()
    since = (now - timedelta(days=args.days)).timestamp()
    with (client_factory or httpx.Client)(timeout=30.0) as client:
        adapter = SteamAdapter(salt=salt, client=client, allow_partial=args.allow_partial,
                               profile_links=args.profile_links)
        items = adapter.fetch(args.app_id, since=since, until=now.timestamp(),
                              language=args.language, max_items=args.max_items)
        write_raw_cache("steam", items, day, app=app)  # Logs count and oldest/newest timestamps.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
