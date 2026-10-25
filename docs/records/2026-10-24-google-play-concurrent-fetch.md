# Concurrent Google Play review fetching — 2026-10-24

Google Classroom's long review windows waited for sequential 200-review pages, each followed
by a 0.5-second pause. The user asked whether concurrency could reduce the difference between
30-day and 365-day fetch times. Implemented under LIVE PLAN-020 Part I.

## Behavior

Google Play's scraper requires the previous response's continuation token for each next page.
Its public request interface has no date-range filter, so parallel date windows would repeat
the newer pages. It supports a star-rating filter, allowing five independent token chains.
Source: the [scraper's review documentation](https://github.com/JoMingyu/google-play-scraper#reviews)
and [implementation](https://github.com/JoMingyu/google-play-scraper/blob/master/google_play_scraper/features/reviews.py).
The installed library was also inspected locally before implementation.

`GooglePlayAdapter.fetch_concurrent` runs the 1–5-star feeds with at most five threads. It
reuses the existing adapter's date bounds, locale, author hashing, page validation and end
confirmation. Each feed can retain up to the global limit; assigning one fifth of the limit
to each rating would omit globally newer reviews when ratings are uneven. After all feeds
succeed, merge by review ID, sort by descending timestamp then ID, and apply the global limit.
Duplicate winners are stable in rating order when ID and timestamp tie, regardless of thread
completion order.

A request failure, empty page, incorrectly filtered rating or failed end confirmation cancels
the other feeds at their next request. Discard the filtered results and run the original
unfiltered fetch, preserving its strict or explicitly requested partial policy. The pull
script collects the result before publishing, so a strict serial failure still writes no raw
cache. Empty filtered feeds cannot independently establish whether that rating is absent or
the scraper swallowed an error; the unfiltered retry resolves that uncertainty.

`scripts/pull_reviews.py` selects concurrency by default, including hub and in-process builds.
`--workers 1` uses the original fetch; values 2–5 bound the worker count over all five feeds.
Limits of 200 or fewer reviews use the original stream directly. CSV and raw-cache hits keep
their existing behavior. Extensions retain their exclusive upper bound and merge only the
older interval. Existing caches are not replaced by this change.

## Live measurement

App: `com.google.android.apps.classroom`; locale: `en/us`; limit: 10,000; fixed cutoff
`2026-10-25T01:07:48.265275+00:00` (October 24 in Pacific time). Timings cover adapter fetches
after Python/library imports, including network, parsing, author hashing and page pauses.
They exclude embeddings, analysis, model calls and hub warm-up.

Two repetitions per mode, ordered serial → parallel → parallel → serial:

| Window | Reviews | Serial seconds | Parallel seconds | Median speedup |
|---|---:|---|---|---:|
| 30 days | 265 | 1.289, 1.200 | 0.310, 0.336 | 3.85× |
| 365 days | 2,997 | 12.929, 12.186 | 5.197, 5.266 | 2.40× |

Every run had identical IDs, timestamps, text, ratings, app version, author hashes and source
URLs for its window. All missing/extra-ID and changed-field counts were zero. The 365-day
rating counts were 1,202 / 160 / 161 / 235 / 1,239, so the two busiest feeds determine most of
the elapsed time. [Machine-readable results](2026-10-24-google-play-fetch-benchmark.json)
contain counts, timing and ID-set hashes, without customer text or raw identities.

An initial prototype also matched all IDs: 365 days took 11.467 s serial vs 5.527 s parallel;
30 days took 1.023 s vs 0.634 s. The year used 15 unfiltered page calls vs 18 total filtered
calls, overlapping the latter rather than reducing total request count.

A fresh live invocation of the actual pull CLI, using default workers and an isolated
gitignored data directory, exited 0, wrote 2,997 reviews with 365-day coverage, and took 5.387 s.
The existing Google Classroom dataset and its raw cache were not changed.

These are measurements on one app and connection, not a universal multiplier. A dominant
rating limits parallelism. Capped pulls can request up to five times the cap before merging;
small apps with an empty rating feed retry serially. Network delays and upstream changes
also affect timing. The rest of a build still takes longer as the review count grows.

## Verification

- Main targeted run: 344 checks passed across `test_gplay_concurrent.py`, `test_adapters.py`,
  `test_raw_cache.py`, `test_build_dataset.py` and `test_hub_jobs.py`.
- After making cross-feed duplicate winners deterministic: all 120 concurrency/adapter/cache
  checks passed again. A subsequently added concurrent-extension integration check also passed.
- Tests cover real overlap through a five-worker barrier, independent token chains, uneven
  rating counts with a global cap, both date boundaries, stable ID deduplication, source
  fields/privacy, failed/empty/incorrect feeds, incomplete end confirmation, cancellation,
  serial fallback, explicit partial policy, no cache publication on strict failure, default
  CLI routing, cache extension and invalid settings.
- Ruff passed on the changed Python files. Pytest used a unique workspace `--basetemp` because
  the host's default `Temp/pytest-of-leife` directory denies access.

Repository: Unwrapathon. GitNexus and ast-grep are unavailable in this shell, so no graph/index
freshness or graph impact result is claimed. Text/Python AST checks found the adapter's script
and test callers; the existing `fetch` and CSV methods were not edited. The hub dynamically
loads the updated pull script in its build worker. No dependency or evidence-contract change.
