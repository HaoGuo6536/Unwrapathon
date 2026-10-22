# Multi-app raw corpus — 2026-10-21

PLAN-012 change 18c, owner decision R7. New caches only; no ingestion or splitter training was run.

## Collection and interpretation

- All 18 pulls succeeded on attempt 1, sequentially with a 3-second pause between apps. No failures, partial-pull warnings, retries, or `--allow-partial` use.
- Google Play command: `.venv/Scripts/python scripts/pull_reviews.py --app-id <id> --per-app --days 90 --max-items 2000 --date 2026-10-21 --lang en --country us`.
- Steam command: `.venv/Scripts/python scripts/pull_steam.py --app-id <id> --per-app --days 90 --max-items 2000 --date 2026-10-21 --language english`.
- `UNWRAPATHON_DATA_DIR` was explicitly set to the repository's `data` directory for pulls. The scripts loaded the hashing salt through `load_env()` without printing environment values. Steam profile links were not enabled.
- `--date` labels the filename, not the window end. Each script counted 90 days back from its actual invocation. Sixteen pulls stopped at the requested 2,000-item cap, so these are recent capped samples, not complete 90-day corpora. Todoist and Civilization VI stopped at the since-window boundary with fewer items and no adapter completeness error.
- Google Play names were checked through the scraper's app-details lookup. All ten Steam names and returned numeric IDs were confirmed by read-only GETs to `https://store.steampowered.com/api/appdetails?appids=<id>&filters=basic`; none mismatched or were skipped. Store titles below preserve the returned names.
- English/US locale (Google Play) or English language (Steam) was requested; no independent language classifier was applied.
- Counts and statistics were computed by reading every new cache through the `RawItem` model. Source/app IDs and within-file external-ID uniqueness were checked. Dates below are UTC source timestamps, not fetch dates.
- Character length is Python `len(item.text)` on cached adapter text; Steam's adapter strips BBCode. Words are whitespace-delimited (`item.text.split()`). The final column requires both at least 20 characters and at least 4 words. No normalization, deduplication across apps, or length filtering was applied to these statistics.
- Google Play star coverage means an integer `metadata.score` in 1–5. Steam has no star rating (0% star coverage); its rating signal is Boolean `metadata.voted_up`, present for 100% of cached Steam items, whether positive or negative. The Steam table reports this field's coverage, not the positive-vote share.

## Google Play

| ID | Store name | Raw path (relative to repo root) | Items | Oldest UTC | Newest UTC | Star coverage | Median characters | ≥20 chars and ≥4 words |
|---|---|---|---:|---|---|---:|---:|---:|
| com.google.android.apps.youtube.music | YouTube Music | data/raw/app_store/com.google.android.apps.youtube.music/2026-10-21.jsonl | 2000 | 2026-10-05 12:34:01 | 2026-10-20 23:32:22 | 100.00% | 25 | 53.75% (1075/2000) |
| com.netflix.mediaclient | Netflix | data/raw/app_store/com.netflix.mediaclient/2026-10-21.jsonl | 2000 | 2026-10-14 16:57:45 | 2026-10-20 23:53:44 | 100.00% | 23 | 52.95% (1059/2000) |
| com.duolingo | Duolingo: Learn Languages | data/raw/app_store/com.duolingo/2026-10-21.jsonl | 2000 | 2026-10-19 04:39:52 | 2026-10-20 23:55:54 | 100.00% | 30 | 60.95% (1219/2000) |
| com.ubercab | Uber: Rides, eats, hotels | data/raw/app_store/com.ubercab/2026-10-21.jsonl | 2000 | 2026-10-16 08:10:45 | 2026-10-20 23:53:46 | 100.00% | 17 | 46.55% (931/2000) |
| com.discord | Discord - Talk, Play, Hang Out | data/raw/app_store/com.discord/2026-10-21.jsonl | 2000 | 2026-10-07 08:16:03 | 2026-10-20 23:47:20 | 100.00% | 48 | 69.20% (1384/2000) |
| com.dd.doordash | DoorDash: Food, Grocery, More | data/raw/app_store/com.dd.doordash/2026-10-21.jsonl | 2000 | 2026-10-03 16:02:09 | 2026-10-20 23:46:24 | 100.00% | 58.5 | 74.35% (1487/2000) |
| com.instagram.android | Instagram | data/raw/app_store/com.instagram.android/2026-10-21.jsonl | 2000 | 2026-10-13 05:16:48 | 2026-10-20 21:37:03 | 100.00% | 18 | 45.20% (904/2000) |
| com.todoist | Todoist: To Do List & Calendar | data/raw/app_store/com.todoist/2026-10-21.jsonl | 196 | 2026-07-24 03:12:16 | 2026-10-20 09:55:14 | 100.00% | 59.5 | 71.43% (140/196) |

Total: 14,196 items; 8,199 (57.76%) meet both text-length conditions.

## Steam

| ID | Confirmed store name | Raw path (relative to repo root) | Items | Oldest UTC | Newest UTC | voted_up coverage (not stars) | Median characters | ≥20 chars and ≥4 words |
|---|---|---|---:|---|---|---:|---:|---:|
| 730 | Counter-Strike 2 | data/raw/steam/730/2026-10-21.jsonl | 2000 | 2026-10-17 23:08:23 | 2026-10-21 23:49:21 | 100.00% | 18.5 | 47.55% (951/2000) |
| 570 | Dota 2 | data/raw/steam/570/2026-10-21.jsonl | 2000 | 2026-10-03 13:10:52 | 2026-10-21 23:45:18 | 100.00% | 17 | 44.25% (885/2000) |
| 1086940 | Baldur's Gate 3 | data/raw/steam/1086940/2026-10-21.jsonl | 2000 | 2026-09-24 21:33:22 | 2026-10-21 23:44:07 | 100.00% | 43 | 66.70% (1334/2000) |
| 1091500 | Cyberpunk 2077 | data/raw/steam/1091500/2026-10-21.jsonl | 2000 | 2026-10-09 23:44:48 | 2026-10-21 23:44:42 | 100.00% | 39.5 | 65.35% (1307/2000) |
| 1245620 | ELDEN RING | data/raw/steam/1245620/2026-10-21.jsonl | 2000 | 2026-09-23 00:57:02 | 2026-10-21 23:46:12 | 100.00% | 31 | 60.35% (1207/2000) |
| 413150 | Stardew Valley | data/raw/steam/413150/2026-10-21.jsonl | 2000 | 2026-09-24 15:44:48 | 2026-10-21 23:49:03 | 100.00% | 34 | 61.45% (1229/2000) |
| 553850 | HELLDIVERS™ 2 | data/raw/steam/553850/2026-10-21.jsonl | 2000 | 2026-10-20 20:15:18 | 2026-10-21 23:58:59 | 100.00% | 167 | 87.45% (1749/2000) |
| 105600 | Terraria | data/raw/steam/105600/2026-10-21.jsonl | 2000 | 2026-10-04 23:00:36 | 2026-10-21 23:30:22 | 100.00% | 25 | 55.00% (1100/2000) |
| 289070 | Sid Meier’s Civilization® VI | data/raw/steam/289070/2026-10-21.jsonl | 1449 | 2026-07-24 00:13:19 | 2026-10-21 22:21:44 | 100.00% | 38 | 63.35% (918/1449) |
| 1623730 | Palworld | data/raw/steam/1623730/2026-10-21.jsonl | 2000 | 2026-09-22 18:51:15 | 2026-10-21 23:49:52 | 100.00% | 48 | 67.40% (1348/2000) |

Total: 19,449 items; 12,028 (61.84%) meet both text-length conditions. Combined new corpus: 33,645 items.

## Compatibility and validation

- Legacy `data/raw/app_store/2026-10-21.jsonl` was not moved, rewritten, or deleted. Its SHA-256 before and after collection is `fbcf661dc0d9a0ae79f56e76bc2ac4206e27307a656f2f70b753d20ca8f3f4eb`. The legacy Spotify command without `--per-app` was exercised and logged `cache exists, not fetching`.
- Ingestion needs no change: `scripts/run_pipeline.py:73` accepts repeated `--raw` arguments and passes them as `raw_globs` (`:53`); `src/unwrapathon/ingest/stage.py:45` expands them with `glob.glob`. Per-source patterns such as `data/raw/app_store/*/2026-10-21.jsonl` work with this existing code. One dataset still requires one source type (`stage.py:59`); do not combine Google Play and Steam in one ingest dataset. Splitter training does need changes before it can use this data: `scripts/train_splitter.py` reads star ratings from one file and requires one for every review, and Steam has only `voted_up` (Opus review of change 18c).
- GitNexus upstream impact: `raw_path` LOW, one direct dependant (`write_raw_cache`); `write_raw_cache` zero callers, treated as UNKNOWN and confirmed with ast-grep to have callers in pull scripts/tests; each pull-script `main` LOW, one file-level entry-point caller. Ast-grep also confirmed path usages in other scripts/tests, retained through the optional argument.
- Cache/adapter tests: 90 passed, including app separation, legacy paths, invalid slugs, per-app locks/atomic cleanup, and each script's own-cache-only skip. Ruff on the five edited Python files passed.
- Latest full-suite run during the shared checkout's concurrent changes: 1 failed, 1104 passed, 1 skipped. The unrelated failure is `tests/test_measure_e9.py::test_size_cap_variant_matches_production_and_uncapped_stays_isolated`: its `StubHDBSCAN` lacks `.fit()` used by the other child's round-0 change. Earlier full-suite failures were also confined to that in-progress round-0 work. No files outside this task's ownership were changed to address them.
- Full `ruff check src scripts tests` reports unrelated FURB167 at `scripts/compare_teachers.py:99` (`re.S` rather than `re.DOTALL`); left to its owner.
