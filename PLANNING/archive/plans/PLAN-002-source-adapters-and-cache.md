---
id: PLAN-002
type: plan
title: Public sources pulled once into an offline JSONL cache
status: COMPLETED
created: 2026-10-20
updated: 2026-10-21
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: none
evidence: commit 8d9f513; data/raw/app_store/2026-10-21.jsonl (63,596 lines)
archived: 2026-10-21
---

# PLAN-002 — Public sources pulled once into an offline JSONL cache

> Status: COMPLETED 2026-10-21 and archived (LIVE from 2026-10-20, approved by Hao Guo). Implements [SPEC-001](../../specs/SPEC-001-attributable-theme-tracker.md) §2.3 (sources, ingestion contract, caching) and the §3.4 secrets and salted-author-hash constraints. Direction linkage n/a. See [../index.md](../../index.md).

## 1. Objective

At least one public dataset (primary: Google Play reviews of one well-known app; SPEC-001 §2.3) sits on disk as a JSONL (JSON Lines) file
`data/raw/<source>/<YYYY-MM-DD>.jsonl`, one `RawItem` per line, pulled by a source adapter
that is the only code aware of that API (application programming interface). Usernames are
stored only as salted hashes, secrets live only in `.env`, and a cached pull is never fetched
again, so PLAN-003 onward and the demo run fully offline.

## 2. Starting point

- `RawItem` and `SourceType` come from PLAN-001 (`src/unwrapathon/contracts.py`).
- Committed `.env.example` has `ANTHROPIC_API_KEY`, `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`,
  `REDDIT_USER_AGENT`, `YOUTUBE_API_KEY`, `KAGGLE_USERNAME`, `KAGGLE_KEY`. The working tree on
  2026-10-21 adds, uncommitted, `AUTHOR_HASH_SALT=` and `GEMINI_API_KEY=` (the latter conflicts
  with SPEC-001's Anthropic choice; see PLAN-008 §6). `.env` exists locally; which keys are
  filled is unverified `[assumed]`.
- **Credential check, 2026-10-21:** `AUTHOR_HASH_SALT`, `YOUTUBE_API_KEY`, `KAGGLE_USERNAME`/`KAGGLE_KEY`
  and `GEMINI_API_KEY` are filled and each passed a live test call. `REDDIT_CLIENT_ID`/`SECRET` and
  `ANTHROPIC_API_KEY` are empty: Reddit closed self-service API apps in November 2025, which is why
  SPEC-001 §2.3 now makes Google Play reviews the primary source and Reddit optional.
- `praw`, `httpx`, `python-dotenv` are in `pyproject.toml`; the working tree adds, uncommitted,
  `google-play-scraper` and `kaggle` as core dependencies.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | Credentials: an LLM key (Gemini for now, or Anthropic), YouTube Data API v3 key, Kaggle token, and a Reddit OAuth (open authorisation) "script" app only if Reddit approves access, all in `.env`; Google Play needs none; confirm `git check-ignore .env` prints `.env` | `.env` (local only) | — |
| 2 | `.env.example` (placeholders only): keep the working-tree `AUTHOR_HASH_SALT=` entry (required; any fixed random string, e.g. `secrets.token_hex(16)`; never changed between pulls or hashes stop matching); propose adding `HF_HUB_OFFLINE=` (Hugging Face offline switch; empty while downloading models, `1` for the demo) and `UNWRAPATHON_LOG_LEVEL=INFO` | `.env.example` | — |
| 3 | Adapter protocol `SourceAdapter` (`source_type`, `adapter_version`, `fetch(**params) -> Iterator[RawItem]`); `load_salt() -> bytes` raises if `AUTHOR_HASH_SALT` is empty (fail closed); `hash_author(name: str \| None, salt: bytes) -> str` = HMAC-SHA256 (hash-based message authentication code) hex (`""` for deleted/unknown authors) `[assumed: HMAC as the salted hash]`. Every adapter puts `fetched_at` (unix float) and `adapter_version` in `RawItem.metadata` for PLAN-003's `provenance` | `src/unwrapathon/ingest/adapters/base.py` | PLAN-001 |
| 4 | **Optional** (only if Reddit API access is approved). Reddit adapter `RedditAdapter(reddit: praw.Reddit, salt)`, `fetch(subreddits: list[str], since: float)`: posts from `subreddit.new(limit=None)` with `text = title + "\n\n" + selftext` `[assumed]`, plus top-level comments (`submission.comments.replace_more(limit=0)`); skips `[deleted]`/`[removed]` bodies; `external_id` = fullname (`t3_…`/`t1_…`); `source_uri` = `https://www.reddit.com` + permalink; `source_timestamp` = `created_utc`; metadata `subreddit`, `kind`, `score` | `src/unwrapathon/ingest/adapters/reddit.py` | 3 |
| 5 | **Primary.** App-store reviews adapter `GooglePlayAdapter(salt)`, `fetch(app_id: str, since: float, lang="en", country="us")`: page through `google_play_scraper.reviews(app_id, sort=Sort.NEWEST, count=200, continuation_token=…)` until a review's `at` is older than `since`; `text` = `content` (skip empty); `external_id` = `reviewId`; `source_uri` = `https://play.google.com/store/apps/details?id=<app_id>&reviewId=<reviewId>`; `source_timestamp` = `at` read as UTC `[assumed: the library returns naive UTC datetimes]`; `author_hash` from `userName`; metadata `app_id`, `score`, `thumbsUpCount`, `appVersion`. Fallback input: a Kaggle reviews CSV (comma-separated values) file via `--csv`, logged as `FALLBACK:` | `src/unwrapathon/ingest/adapters/app_store.py` | 3 |
| 6 | YouTube adapter: `httpx` GET `https://www.googleapis.com/youtube/v3/commentThreads?part=snippet&videoId=…&maxResults=100&pageToken=…&key=…`; text = `topLevelComment.snippet.textOriginal`, timestamp = `publishedAt`, `source_uri` = `https://www.youtube.com/watch?v=<video>&lc=<comment id>` | `src/unwrapathon/ingest/adapters/youtube.py` | 3 |
| 7 | Kaggle "Customer Support on Twitter" loader: `kaggle datasets download -d thoughtvector/customer-support-on-twitter -p data/raw/twitter_support/_download --unzip` `[assumed slug]`; read `twcs.csv`, keep rows with `inbound == True` (customer side); `source_uri` = `https://twitter.com/i/web/status/<tweet_id>` `[assumed]`; hash `author_id` too | `src/unwrapathon/ingest/adapters/twitter_support.py` | 3 |
| 8 | Cache writer `write_raw_cache(source, items, date) -> int`: path from `paths.raw_path`; raises `FileExistsError` if the file exists; UTF-8 JSONL via `io.write_jsonl_atomic` | `src/unwrapathon/ingest/cache.py` | 3, PLAN-001 |
| 9 | Pull scripts: each calls `config.load_env()`, checks the cache path **before** building any network client, and exits 0 with `cache exists, not fetching` if present. `pull_reviews.py --app-id ID --days 90 [--date YYYY-MM-DD]` or `--csv PATH`; `pull_reddit.py --subreddit NAME [--subreddit NAME …] --days 90 [--date YYYY-MM-DD]` (optional); `pull_youtube.py --video-id ID [--video-id …]`; `pull_twitter_support.py` | `scripts/pull_*.py` | 4–8 |
| 10 | Commit the working-tree `google-play-scraper` and `kaggle` dependencies with change 5/7 (if either fails to install on Windows, move it to an optional extra `sources`) | `pyproject.toml` | — |
| 11 | Tests with stub clients (`types.SimpleNamespace` objects; no network) | `tests/test_adapters.py`, `tests/test_raw_cache.py` | 3–9 |

`<YYYY-MM-DD>` is the UTC (Coordinated Universal Time) pull date. A pull of several subreddits
on one day goes into one file (pass every `--subreddit` in one call); `metadata.subreddit`
tells them apart `[assumed]` (see §6).

## 4. Sequence

1. Changes 1 + 2 (credentials other than Reddit verified on 2026-10-21; see §2).
2. Changes 3 + 8 + `tests/test_raw_cache.py`; commit.
3. Change 5 + `pull_reviews.py` + Google Play tests + change 10; pull one app, 90 days; commit
   code (never data).
4. Optional sources in this order: change 6 (YouTube), change 7 (Kaggle), change 4 (Reddit, only
   if API access was approved).

GitNexus impact check: not needed — new files only; `pyproject.toml` and `.env.example` have no code callers.

## 5. Verification

- `.venv/Scripts/python -m pytest tests/test_adapters.py tests/test_raw_cache.py`:
  - `test_play_review_fields`: two stub review dicts (as returned by `reviews()`) yield two `RawItem`s with every field non-empty, `metadata.fetched_at` set, and paging stops at the first review older than `since`.
  - `test_reddit_fields` (only if change 4 is built): a stub submission + two top-level comments yield three `RawItem`s with every field non-empty.
  - `test_no_raw_username`: the stub author `alice_test_user` does not occur anywhere in the written file's bytes; `author_hash` is 64 hex characters.
  - `test_missing_salt_fails`: `load_salt()` raises when `AUTHOR_HASH_SALT` is empty.
  - `test_cache_refuses_overwrite`: a second `write_raw_cache` for the same source and date raises `FileExistsError`.
  - `test_pull_skips_when_cached`: with the file present, the pull script's client factory is never called.
- Manual: `.venv/Scripts/python scripts/pull_reviews.py --app-id <chosen app> --days 90`
  then `wc -l data/raw/app_store/*.jsonl` (Git Bash) shows a plausible count, recorded in §9;
  `git status` shows no files under `data/`.
- Fallback signal: each script logs `FALLBACK:` when it uses a substitute source (e.g. a
  Kaggle CSV instead of the live scraper), and the PLAN-003 `dataset.json` names the raw files used.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Reddit self-service API access closed (Nov 2025); approval unlikely before the event | external | No Reddit source | Reddit is optional; Google Play reviews are primary (SPEC-001 §2.3) |
| `google-play-scraper` is an unofficial scraper; Google can change the page or rate-limit it | external | Primary pull fails | Pull once before the event into the cache; fall back to a Kaggle app-review CSV (`--csv`) or Apple's iTunes RSS feed |
| Reddit listings return at most about 1,000 items per listing `[assumed]` | external | 90 days of a busy subreddit truncated | Top-level comments add volume; log the oldest timestamp reached; shorten the window |
| Kaggle dataset unavailable or terms must be accepted on the website first | external | Lose the SupportIQ angle | Optional source; skip |
| Which app's reviews to pull | open question | Demo story and volume | Primary source decided 2026-10-21 (Google Play); pick an app with steady daily review volume by 2026-10-23, record per PLAN-011 |
| `data/raw/<source>/<date>.jsonl` allows one file per source per day | spec gap | Second same-day pull refused | One multi-subreddit call per day `[assumed]`; SPEC-001 §2.3 amendment if not enough |
| YouTube quota (about 10,000 units/day by default `[assumed]`) | external | Partial pull | One page = 1 unit; cap pages per video |

## 7. Deferred follow-ups

- Incremental / scheduled pulls — out of scope (offline demo).
- Apple App Store adapter (public iTunes RSS reviews feed, ~500 most recent reviews) — write
  only if Google Play pulls fail or a second store is wanted (SPEC-001 §4.5).

## 8. Definition of done

- [x] `.env` holds an LLM key (Gemini or Anthropic) plus a non-empty `AUTHOR_HASH_SALT` (Reddit credentials only if access was approved); `git check-ignore .env` prints `.env`.
- [x] Committed `.env.example` lists `AUTHOR_HASH_SALT`, `HF_HUB_OFFLINE` and `UNWRAPATHON_LOG_LEVEL` with placeholders only.
- [x] `data/raw/<primary source>/<date>.jsonl` exists locally; its line count is in §9.
- [x] `tests/test_adapters.py` and `tests/test_raw_cache.py` pass with no network.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
| 2026-10-21 | Change 1 (credentials) | Salt, YouTube, Kaggle and Gemini keys set and live-tested; Reddit and Anthropic empty. Primary source switched to Google Play (SPEC-001 §2.3); a 50-review test pull with `google-play-scraper` succeeded. | session test calls; SPEC-001 §7 |
| 2026-10-21 | Changes 3, 5, 8, 10 + tests (Sol, two passes) | Google Play adapter with salted HMAC `author_hash`, write-once raw cache with a lock, `pull_reviews.py` (`--app-id` or `--csv`). Opus review fixes: silent partial pulls now raise unless `--allow-partial`, YouTube key moved to a header and errors sanitised; orchestrator added an end-confirmation re-request for the library's partial last page | commit `8d9f513` |
| 2026-10-21 | Primary pull | `com.spotify.music`, 90 days: 63,596 reviews over 89 days (median 699 a day), 0 duplicate review ids, no usernames stored. `data/raw/app_store/2026-10-21.jsonl` has 63,596 lines | `pull_reviews.py` output; `wc -l` |
| 2026-10-21 | Definition of done | `.env` holds `GEMINI_API_KEY` and `AUTHOR_HASH_SALT` (checked non-empty without printing); `git check-ignore .env` prints `.env`; `.env.example` lists the three variables with placeholders; `tests/test_adapters.py` + `tests/test_raw_cache.py`: 61 passed, no network | this session |
| 2026-10-21 | Optional sources (step 4) | Not pulled: YouTube and Kaggle are optional and not needed for the Spotify demo; Reddit skipped (no API access, §6) | — |
