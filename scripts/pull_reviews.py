"""Pull once from Google Play, or use --csv for an offline reviews export."""

import argparse
from datetime import UTC, date, datetime, timedelta

from unwrapathon.config import load_env
from unwrapathon.ingest.adapters.app_store import GooglePlayAdapter
from unwrapathon.ingest.adapters.base import load_salt
from unwrapathon.ingest.cache import write_raw_cache
from unwrapathon.log import get_logger
from unwrapathon.paths import raw_path


def main(argv=None, client_factory=None) -> int:
    """client_factory constructs an adapter with salt=bytes and allow_partial=bool."""
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--app-id")
    source.add_argument("--csv")
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--date", type=date.fromisoformat,
                        help="Only labels the cache file; the since window is counted back from now")
    parser.add_argument("--allow-partial", action="store_true",
                        help="Cache incomplete Google Play pulls with a FALLBACK warning")
    parser.add_argument("--max-items", type=int)
    parser.add_argument("--per-app", action="store_true", help="Cache separately by app id")
    parser.add_argument("--lang", default="en")
    parser.add_argument("--country", default="us")
    args = parser.parse_args(argv)

    if args.days < 0 or (args.max_items is not None and args.max_items < 0):
        parser.error("--days and --max-items must be non-negative")
    if args.csv and args.allow_partial:
        parser.error("--allow-partial only applies to live --app-id pulls")
    if args.csv and args.per_app:
        parser.error("--per-app requires --app-id, not --csv")
    load_env()
    now = datetime.now(UTC)
    day = args.date or now.date()
    app = args.app_id if args.per_app else None
    target = raw_path("app_store", day, app=app)
    if target.exists():
        get_logger(__name__).info("cache exists, not fetching: %s", target)
        return 0
    adapter = (client_factory or GooglePlayAdapter)(salt=load_salt(), allow_partial=args.allow_partial)
    since = (now - timedelta(days=args.days)).timestamp()
    if args.csv:
        items = adapter.fetch_csv(args.csv, app_id=args.app_id or "", since=since,
                                  max_items=args.max_items)
    else:
        items = adapter.fetch(args.app_id, since=since, lang=args.lang,
                              country=args.country, max_items=args.max_items)
    write_raw_cache("app_store", items, day, app=app)  # Logs count and oldest/newest timestamps.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
