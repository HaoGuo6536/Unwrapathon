"""Pull once from Google Play, or use --csv for an offline reviews export."""

import argparse
from datetime import UTC, date, datetime

from unwrapathon.config import load_env
from unwrapathon.ingest import pull_window
from unwrapathon.ingest.adapters.app_store import GooglePlayAdapter
from unwrapathon.ingest.adapters.base import load_salt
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
    parser.add_argument("--end-date", type=date.fromisoformat,
                        help="Last day (UTC, inclusive) of the window; --days counts back from its end")
    parser.add_argument("--allow-partial", action="store_true",
                        help="Cache incomplete Google Play pulls with a FALLBACK warning")
    parser.add_argument("--max-items", type=int)
    parser.add_argument("--per-app", action="store_true", help="Cache separately by app id")
    parser.add_argument("--lang", default="en")
    parser.add_argument("--country", default="us")
    parser.add_argument("--workers", type=int, choices=range(1, 6), default=5,
                        help="Concurrent star-rating feeds (default 5); 1 uses one unfiltered feed")
    parser.add_argument("--extend", action="store_true",
                        help="Add the older part of --days to today's cache instead of skipping it")
    args = parser.parse_args(argv)

    if args.days < 0 or (args.max_items is not None and args.max_items < 0):
        parser.error("--days and --max-items must be non-negative")
    if args.csv and args.allow_partial:
        parser.error("--allow-partial only applies to live --app-id pulls")
    if args.csv and args.per_app:
        parser.error("--per-app requires --app-id, not --csv")
    if args.csv and args.extend:
        parser.error("--extend only applies to live --app-id pulls")
    load_env()
    now = datetime.now(UTC)
    day = args.date or now.date()
    app = args.app_id if args.per_app else None
    target = raw_path("app_store", day, app=app)
    window_end = pull_window.end_of(args.end_date, now.timestamp())
    window = pull_window.plan(target, args.days, window_end, args.extend, args.max_items)
    if window is None:
        return 0
    since, until, max_items = window
    adapter = (client_factory or GooglePlayAdapter)(salt=load_salt(), allow_partial=args.allow_partial)
    if args.csv:
        items = list(adapter.fetch_csv(args.csv, app_id=args.app_id or "", since=since,
                                       max_items=max_items))
    else:
        # Google Play has no date filter: each rating feed pages newest first past
        # the newer window. Small one-page limits keep the ordinary fetch path.
        concurrent = args.workers > 1 and (max_items is None or max_items > 200)
        fetch = adapter.fetch_concurrent if concurrent else adapter.fetch
        options = {"workers": args.workers} if concurrent else {}
        if until < now.timestamp():
            options["until"] = until
        items = list(fetch(args.app_id, since=since, lang=args.lang, country=args.country,
                           max_items=max_items, **options))
    # Logs count and oldest/newest timestamps.
    pull_window.publish("app_store", items, day, app, target, since, args.days, max_items,
                        until=window_end if window_end < now.timestamp() else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
