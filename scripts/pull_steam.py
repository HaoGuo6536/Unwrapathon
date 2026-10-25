"""Pull Steam user reviews of one app once into the offline raw cache."""

import argparse
import hashlib
import json
from datetime import UTC, date, datetime

import httpx

from unwrapathon.config import load_env
from unwrapathon.ingest import pull_window
from unwrapathon.ingest.adapters.base import load_salt
from unwrapathon.ingest.adapters.steam import SteamAdapter
from unwrapathon.log import get_logger
from unwrapathon.paths import cache_dir, raw_path


def main(argv=None, client_factory=None) -> int:
    """client_factory is an httpx.Client-compatible context-manager factory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-id", type=int, required=True, help="Steam app id, e.g. 1091500")
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--date", type=date.fromisoformat,
                        help="Only labels the cache file; the since window is counted back from now")
    parser.add_argument("--end-date", type=date.fromisoformat,
                        help="Last day (UTC, inclusive) of the window; --days counts back from its end")
    parser.add_argument("--allow-partial", action="store_true",
                        help="Cache incomplete Steam pulls with a FALLBACK warning")
    parser.add_argument("--max-items", type=int)
    parser.add_argument("--per-app", action="store_true", help="Cache separately by app id")
    parser.add_argument("--language", default="english")
    parser.add_argument("--profile-links", action=argparse.BooleanOptionalAction, default=True,
                        help="Link each review directly (default; includes the author's public steamid); "
                             "--no-profile-links uses the game's review list instead")
    parser.add_argument("--extend", action="store_true",
                        help="Add the older part of --days to today's cache instead of skipping it")
    parser.add_argument("--windows", type=int, default=1,
                        help="Fetch this many date sub-windows at once (Steam filters by date)")
    parser.add_argument("--sample", action="store_true",
                        help="When the window holds more than --max-items reviews, keep the same "
                             "share of every day's reviews instead of only the newest ones")
    args = parser.parse_args(argv)

    if args.app_id < 1:
        parser.error("--app-id must be positive")
    if args.days < 0 or (args.max_items is not None and args.max_items < 0):
        parser.error("--days and --max-items must be non-negative")
    if args.windows < 1:
        parser.error("--windows must be positive")
    load_env()
    now = datetime.now(UTC)
    day = args.date or now.date()
    app = str(args.app_id) if args.per_app else None
    target = raw_path("steam", day, app=app)
    window_end = pull_window.end_of(args.end_date, now.timestamp())
    window = pull_window.plan(target, args.days, window_end, args.extend, args.max_items)
    if window is None:
        return 0
    since, until, max_items = window
    salt = load_salt()
    identity = hashlib.sha256(json.dumps([
        args.app_id, args.language, args.profile_links, SteamAdapter.adapter_version,
        hashlib.sha256(salt).hexdigest(),
    ]).encode()).hexdigest()
    checkpoint = cache_dir("steam-pulls") / day.isoformat() / identity
    mode = "newest-first windows, shared review budget" if max_items is not None else "parallel windows"
    print(f"Steam pull: {args.windows} {mode}; "
          f"{max_items if max_items is not None else 'all'} additional reviews requested", flush=True)
    with (client_factory or httpx.Client)(timeout=30.0) as client:
        adapter = SteamAdapter(salt=salt, client=client, allow_partial=args.allow_partial,
                               profile_links=args.profile_links,
                               sleep_s=0.1 if max_items is not None else 1.0)
        # An extension keeps newest-first, so a dataset never mixes two sampling rates.
        if args.sample and max_items and not args.extend:
            total = adapter.count(args.app_id, since, until, language=args.language)
            if total > max_items:
                get_logger(__name__).info(
                    "sampling %d of %d matching reviews (%.1f%% of every day)",
                    max_items, total, 100 * max_items / total)
                items = pull_window.sample_days(
                    lambda start, end, on_total: adapter.fetch(
                        args.app_id, since=start, until=end, language=args.language,
                        on_total=on_total),
                    since, until, max_items / total, args.windows)
                # The sample spans the whole window, so coverage starts at since; the record
                # says it is a sample, which never counts as every review in the window.
                pull_window.publish("steam", items, day, app, target, since, args.days, None,
                                    until=window_end if window_end < now.timestamp() else None,
                                    sample={"rate": max_items / total, "max_items": max_items})
                return 0
        items = pull_window.fetch_windows(
            lambda start, end: adapter.fetch(args.app_id, since=start, until=end,
                                             language=args.language, max_items=max_items),
            since, until, args.windows, max_items,
            checkpoint_dir=None if args.allow_partial else checkpoint,
            fetch_limited=lambda start, end, budget: adapter.fetch(
                args.app_id, since=start, until=end, language=args.language, max_items=budget))
        # Logs count and oldest/newest timestamps.
        pull_window.publish("steam", items, day, app, target, since, args.days, max_items,
                        until=window_end if window_end < now.timestamp() else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
