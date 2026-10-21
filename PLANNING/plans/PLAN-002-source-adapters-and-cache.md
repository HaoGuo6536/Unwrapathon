---
id: PLAN-002
type: plan
title: Public sources pulled once into an offline JSONL cache
status: LIVE
created: 2026-10-20
updated: 2026-10-20
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: none
evidence: none
archived: none
---

# PLAN-002 — Public sources pulled once into an offline JSONL cache

> Status: LIVE since 2026-10-20 (approved by Hao Guo). Implements [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md) §2.3. Direction linkage n/a. See [../index.md](../index.md).

## 1. Objective

At least one public dataset (primary: a campus subreddit) sits on disk as
`data/raw/<source>/<date>.jsonl` of `RawItem`s, pulled by a source adapter that is the only
code aware of that API, so the rest of the pipeline and the demo run fully offline.

## 2. Starting point

- `RawItem` defined by PLAN-001 `[assumed]`.
- `.env.example` exists; real keys not yet confirmed `[assumed]`.
- `praw` and `httpx` are already in `pyproject.toml`.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | Credentials: Reddit OAuth script app, YouTube Data API v3 key, Anthropic API (application programming interface) key, Kaggle token; placeholders in `.env.example` | `.env` (local), `.env.example` | — |
| 2 | Adapter protocol: `fetch(...) -> Iterator[RawItem]`; salted `author_hash` (salt from `.env`), never raw usernames | `src/unwrapathon/ingest/adapters/base.py` | PLAN-001 |
| 3 | Reddit adapter (posts + top-level comments, `created_utc`) | `src/unwrapathon/ingest/adapters/reddit.py` | 2 |
| 4 | App-store reviews adapter (scraper library or Kaggle dump) | `src/unwrapathon/ingest/adapters/app_store.py` | 2 |
| 5 | YouTube comments adapter (`commentThreads.list`, `publishedAt`) | `src/unwrapathon/ingest/adapters/youtube.py` | 2 |
| 6 | Kaggle "Customer Support on Twitter" loader (customer-side tweets only) | `src/unwrapathon/ingest/adapters/twitter_support.py` | 2 |
| 7 | JSONL cache writer that refuses to overwrite an existing `<date>.jsonl` | `src/unwrapathon/ingest/cache.py` | 2 |
| 8 | Pull scripts | `scripts/pull_reddit.py`, `scripts/pull_reviews.py` | 3–7 |

## 4. Sequence

1. Change 1 **today**: Reddit approval can take days (SPEC-001 §4.5).
2. Changes 2 + 7 with a fake adapter test; commit.
3. Change 3 + `pull_reddit.py`; pull one subreddit, 90 days; commit code (never data).
4. Changes 4–6 in priority order of the open dataset decision (SPEC-001 §5); each is optional
   beyond the primary source.

GitNexus impact check: not needed — new files only.

## 5. Verification

- Unit test with a stub client: adapter yields `RawItem`s with all fields set and a hashed
  author; no raw username string appears in the output file.
- Running a pull script twice on the same date does not re-fetch or overwrite.
- Manual: `wc -l data/raw/reddit/*.jsonl` shows a plausible count; `git status` shows no
  data files (they are gitignored).

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Reddit API approval late | external | No primary dataset | Fall back to public dumps or app-store reviews (Hao Guo) |
| Kaggle dataset unavailable | external | Lose SupportIQ angle | Optional source; skip |
| Primary dataset undecided | open question | Which adapter must be solid | SPEC-001 §5, decide by 2026-10-23 |

## 7. Deferred follow-ups

- Incremental / scheduled pulls — out of scope (offline demo).

## 8. Definition of done

- [ ] Credentials for at least Reddit (or the chosen fallback) and Anthropic are in `.env`.
- [ ] Primary source adapter + pull script work and cached JSONL exists locally.
- [ ] Adapter unit tests pass; no raw usernames stored.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
