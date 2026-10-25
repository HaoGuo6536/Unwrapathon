---
id: PLAN-020
type: plan
title: A new product builds in about a minute without losing accuracy
status: LIVE
created: 2026-10-24
updated: 2026-10-24
owner: Leifeng Chen
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: owner request 2026-10-24 (Leifeng Chen): "make it run as fast as possible as long as it doesn't make the outputs less accurate"; switch to an OpenAI key; fetch reviews in chunks; merge topics above 10
evidence: none yet
---

# PLAN-020 — A new product builds in about a minute without losing accuracy

> Status: LIVE, approved by Leifeng Chen on 2026-10-24 in a Claude Code session. Flagged for
> Hao Guo's review: it amends SPEC-001 S5.4, S7 and S10. Relates to
> [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md). See [../index.md](../index.md).

## 1. Objective

A hub build of a product not built before should take about a minute, with no loss of accuracy.
Speed changes that alter outputs are allowed only where the verifier still sets every badge and
the change is measured. The user's decisions (2026-10-24):

| ID | Decision |
|---|---|
| D1 | Switch the label provider to OpenAI `gpt-6-luna`. Gemini stays selectable and is used when no `OPENAI_API_KEY` is set. E5 must be re-run on Luna before it is relied on. |
| D2 | Topics above 10: merge similar topics only if it is fast (under about 3 s), so merges reuse a member's verified label rather than calling the model; anything still above 10 is set aside under "Other topics" with its counts, never erased. |
| D3 | Fetch the newest 30 days first; if the build has fewer than 5 topics, add the next 30 days and rebuild, up to the requested window. The UI gets an "Add 30 more days" control. |
| D4 | Embed in batches (accepting that new texts' vectors depend on batch composition at the 1e-7 level). |
| D5 | Keep a warm build worker ready from hub start, so even the first build pays no import cost. |
| D6 | Start the note-card rehearsal while Unwrapped is still being built. |

## 2. Starting point

Measured on 2026-10-24 on an Intel Core Ultra 7 155H laptop, Silksong (Steam 1030300, 90 days):
4,565 raw reviews, 2,993 records, 5,885 blocks. Embed 266 s (6,508 new vectors, one text at a
time), themes 35 s, import of torch and sentence-transformers about 13 s, of UMAP and HDBSCAN
8–15 s. The Steam adapter sleeps 1 s between pages of 100, so the full pull is about 70 s.
Steam's `GetAppReviews` honours `date_range_start/end` with the Recent filter (checked with one
request), so windows can be fetched in parallel.

After `5139384` (parallel Gemini requests, no default cap), the Gemini side is about 8 sequential
rounds of requests; the unbounded default sends every purity batch at once (see §6).

## 3. Changes

- **A. Requests.** `label_concurrency` defaults to 32 (bounded: the hub's 400-answer cap
  and rate limits stay meaningful). Purity workers share one SDK client and one request-start
  pacer. The seeded re-ask defaults to 0% (it only measures κ; membership decisions come from
  the first pass); evaluation runs pass `--purity-reask-percent 10`.
- **B. OpenAI provider.** `label_provider` accepts `openai` (Responses API, strict JSON schema,
  `reasoning.effort` low). Labels, topic labels, the purity judge, `/ask` and the note card use
  it. Cache keys include the provider, so Gemini answers stay cached.
- **C. Embedding.** Batches of 16, in a pool of warm encoder processes for large miss sets;
  texts are ordered by length and hash first, so a given miss set always forms the same batches.
  Loaded models are shared within a process (`embed.model` registry).
- **D. Warm worker.** The hub keeps one spare build worker that has imported torch,
  sentence-transformers, UMAP and HDBSCAN, loaded the embedding model, compiled UMAP once and
  started its encoder pool. A build consumes it (cancel and cap still kill the whole tree) and
  the hub starts the next spare at once. The worker runs the pull, the pipeline and the
  rehearsal in-process.
- **E. Rehearsal overlap.** Unwrapped writes `fragments.json` before `unwrapped.json`; the
  rehearsal starts then, in a thread, and its cap reservation is checked by the worker.
- **F. Chunked fetching.** Pulls take a window `[since, until)`; a 30-day Steam window is split
  into parallel sub-windows. Extending a dataset merges the older chunk into the same day's raw
  file. `build_dataset.py --chunk-days 30 --min-topics 5` extends automatically; the hub UI adds
  "Add 30 more days".
- **G. Topic cap.** After topic labelling, if more than 10 topics remain, merge the most similar
  pair (the same centred dual-view label vectors and every-founder guard, at a floor of
  cosine 0.40 [assumed]) until 10 remain or no pair qualifies, reusing the largest member's
  verified label and verifying it against the union; then set the smallest aside.
- **H. Per-theme relabelling overlap (user-authorized 2026-10-24).** As each theme's judge
  batches finish, prepare its surviving membership and start its ordinary label request.
  Children wait for their parent's survivors and updated label. Use the existing prompts,
  cache, retries, concurrency bound and verifier. Compute counts on the same daily/weekly
  grid; keep work in memory until purity publishes and temporal recomputes. Validate the
  final memberships, evidence pins and counts before publishing attempts. Offline/resumed
  runs retain the ordinary stages; quota stops cancel pending relabel work.
- **I. Concurrent Google Play pulls (user-authorized 2026-10-24).** Fetch the five star-rating
  feeds with at most five workers, each retaining its own sequential continuation tokens.
  Merge by review ID, sort newest first and apply one global review limit. Keep the existing
  date bounds, author hashing and strict completion checks. A failed, empty or incorrectly
  filtered feed cancels the other feeds and falls back to the ordinary unfiltered pull before
  publishing anything. `pull_reviews.py --workers 1` retains the ordinary path; limits of at
  most one 200-review page use it directly. Compare IDs and timing on live 30/365-day pulls.

## 4. Sequence

**J — follow-up authorized by the session user on 2026-10-24:** defer unused provider
SDK imports; batch the OpenAI title/full-label embedding views without changing local
encoding; apply independent 4,096-token OpenAI label and purity budgets; retain complete
legacy cached answers but exclude old exhausted-token failures from budget fallback.
Evaluate compiled-kernel caching before adopting it. Preserve grouping, verifier rules,
per-build isolation, cancellation and quota behavior. Compare offline outputs and a fresh
live Silksong build; record measured startup/build results and any rejected experiment.

A → B → C → E → D → F → G, each with its tests. Then the full suite, a timed CPU-stage run on
`steam_1030300`, and a live build once an `OPENAI_API_KEY` is in `.env`.

H: check callers → share snapshot-based label execution → release themes in judge-completion
order → wire into the runner → verify equivalent outputs, dependencies, cancellation and
request counts → measure overlap with controlled model delays.

I: check adapter/script callers → compare live serial and rating-feed pulls → add bounded
fetching and fallback → check concurrency, date bounds, cap and atomic failure → repeat live.

## 5. Verification and acceptance bars

| ID | Bar |
|---|---|
| V1 | Full pytest suite passes, apart from the known 1-ulp float pins on other CPUs. |
| V2 | New tests: bounded concurrency, shared client/pacer, OpenAI adapter (fake client), batch determinism for a fixed miss set, warm worker protocol, rehearsal overlap order, window pulls and extension, topic cap. |
| V3 | Timed CPU stages on `steam_1030300` before and after on the same laptop. |
| V4 | Live: E5 on `gpt-6-luna` reaches 100% VERIFIED (or the shortfall is reported), and one new product is built from the UI with per-stage times. Needs the user's OpenAI key. |

## 6. Risks and open questions

- **J impact check (2026-10-24, text/AST only):** `gitnexus impact label_vectors -r
  Unwrapathon` could not run because GitNexus is unavailable; ast-grep is also unavailable.
  Python AST inspection found shared provider/cache callers in label, purity, report/Q&A,
  serving and rehearsal scripts and their tests; `label_vectors` is called by grouping
  and the cap. SDK aliases remain available lazily for compatibility. No graph risk or
  index-freshness result is claimed. The cap was dropping original group-attempt histories
  from request statistics; capture those histories before cap merges for accurate accounting.

- **Rate limits on OpenAI** depend on the account's usage tier (requests and tokens per minute).
  A build sends roughly 400k input tokens within a minute; a low tier will see 429s, which the
  SDK retries with `Retry-After`.
- **E9 reproducibility** now holds only for cached embeddings; a cold cache gives new themes
  (already true across machines: thread count alone changes about 8% of rounded vectors).
- **GitNexus and ast-grep are not installed** on the implementing machine; caller checks were
  made with grep and recorded per change in §9.
- **Topic merge floor 0.40** is an assumption, not tuned; PLAN-019 (DRAFT) covers topic
  distinctness properly.
- **H impact check (2026-10-24):** GitNexus and ast-grep are unavailable in this shell, so
  no graph impact result is claimed. Python AST checks found `label_themes` in its stage
  and label checks, `purify_themes` in purity and its checks, and `run_one` in the runner,
  pipeline checks and the separate E7 script. Preserve their existing call signatures by
  adding optional arguments only. New relabel work must not expose unpublished membership
  or bypass parent dependencies; final snapshot validation guards publication.
- **I impact check (2026-10-24, text/AST only):** GitNexus and ast-grep are unavailable in
  this shell; no graph impact result is claimed. Python AST finds `GooglePlayAdapter` in
  `scripts/pull_reviews.py` and the adapter/cache/build tests. Its existing `fetch` and CSV
  paths stay unchanged; a new method is selected by the pull script. The hub loads that
  script dynamically in its warm worker. Rating imbalance limits speedup; capped pulls can
  fetch up to five times the limit before the global merge. Empty filtered feeds are not
  accepted as proof of completion: retry through the original unfiltered path.

## 7. Deferred follow-ups

- Cutting model rounds further (skip relabel when labels still verify; parent and children in
  one call) changes outputs and needs an E5/E7 measurement first.

## 8. Definition of done

- [x] Parts A–G implemented with tests (V1, V2): 1,926 Python tests pass apart from the 3 known float pins; 149 web tests, tsc and oxlint pass
- [x] CPU timings recorded (V3): [record](../../docs/records/2026-10-24-fast-builds-timing.md)
- [x] H: per-theme relabelling overlaps purity, retaining the existing label engine and final
  publication checks; 173 targeted checks pass, with controlled timing recorded
  [here](../../docs/records/2026-10-24-purity-relabel-overlap.md).
- [x] I: concurrent rating-feed pulls with a global cap and strict serial fallback; live
  30/365-day comparisons preserve IDs and review fields. The 365-day fetch median falls
  from 12.56 s to 5.23 s on Google Classroom; targeted checks and CLI smoke pass
  ([record](../../docs/records/2026-10-24-google-play-concurrent-fetch.md)).
- [ ] Live OpenAI build and E5 on Luna (V4)
- [x] J: deferred provider imports, batched OpenAI grouping views, independent request
  budgets and complete request accounting; 346 targeted checks pass, legacy replay is
  semantically identical, and a fresh live build is measured. Broad-suite baseline
  failures and the rejected kernel-cache experiment are recorded
  [here](../../docs/records/2026-10-24-build-speed-optimization.md).

## 9. Execution log

| Date | Step | Result | Evidence |
|---|---|---|---|
| 2026-10-24 | I: concurrent Google Play rating feeds (Codex, direct user request) | Default five-worker pull, independent token chains, stable ID merge, newest-first global limit, cancellation and unfiltered fallback. 344 targeted checks passed; the final adapter/cache checks and an added extension check also pass. Two repetitions per mode: 365-day median 12.56 s serial vs 5.23 s concurrent, identical 2,997 IDs/texts/timestamps/ratings. Default CLI smoke writes 2,997 reviews in 5.39 s in an isolated data directory | [execution record](../../docs/records/2026-10-24-google-play-concurrent-fetch.md) |
| 2026-10-24 | J: startup/request follow-up, direct user authorization | Lazy SDKs reduce live warm-up 13.2 → 11.2 s; grouping fills both OpenAI views together. OpenAI theme/topic and purity requests use independent 4,096-token ceilings, with complete legacy-cache reuse and the existing verifier/retry. Saved-run replay preserves themes/topics/states exactly. 346 targeted tests pass. Fresh Silksong: 1,303 reviews, 30/30 theme labels VERIFIED; 60.0 s after warm-up, 71.2 s total, with one capped response recovered on retry. No end-to-end speedup claim. Full offline run: 1,963 passed, 5 failures and 25 setup errors; failure/asset controls reproduce on unmodified HEAD. Compiled-kernel caching was tested and not adopted | [execution record](../../docs/records/2026-10-24-build-speed-optimization.md) |
| 2026-10-24 | H live timings: BG3 and Silksong, requested 30-day window | Existing warm-worker/build commands, fresh per-game caches, strict complete Steam pulls and live note rehearsal. BG3: 2,172 fetched → 1,478 records; 44.5 s after warm-up (57.8 s including 13.3 s warm-up). Silksong: 1,304 → 844; 42.6 s after warm-up (55.9 s including 13.3 s warm-up). All 36/30 theme labels VERIFIED, no overlap fallback. Single runs; no before/after claim | [live timing record](../../docs/records/2026-10-24-live-runtime-bg3-silksong-30d.md) |
| 2026-10-24 | H: per-theme relabel overlap (Codex, direct user request) | Fresh live runs release themes in judge-completion order, preserve parent survivor/label dependencies, and reuse the ordinary labeller. Membership, evidence hashes and UTC counts must match before early attempts are published; quota/error paths close the worker. 173 targeted checks pass; controlled local tail median 0.8902 → 0.5170 s (41.9%, same outputs and request counts). Broad offline run: 1,928 pass; missing tokenizer assets and baseline source/import/environment failures remain, with separate HEAD controls. No live speed claim | [execution record](../../docs/records/2026-10-24-purity-relabel-overlap.md) |
| 2026-10-24 | Parts A–G implemented (Claude, in Leifeng Chen's session) | A: concurrency 32, one purity client and pacer, no sends after a quota answer, re-ask 0% by default, each child waits only for its own parent. B: OpenAI Responses adapter for labels, groups, purity, `/ask` and the note card; offline replays keep a dataset's labelled provider. C: canonical batches of 16 and a shared model registry. D: warm spare worker in `hub/jobs.py` (`scripts/hub.py --no-warm-worker` opts out). E: `fragments.json` first and an in-process rehearsal thread. F: windowed pulls, parallel Steam sub-windows, `--extend`, `<date>.window.json`, `build_dataset.py --chunk-days/--min-topics/--in-process`. G: `cap_topics` and `set_aside`/`merged_by_cap` in `groups.jsonl`, `run.json` and the UI. Evaluation and training scripts keep one-text encoding (`batch_size=1`) so their recorded results and memos stay valid | working tree on `backend-speedup`, not yet committed |
| 2026-10-24 | Caller checks (deviation: GitNexus and ast-grep are not installed on this machine) | Callers found with grep for every edited symbol: `Judge`, `request_kwargs`, `run_stage` (purity, label, group, unwrapped), `label_themes`, `label_groups`, `resolve_model`, `make_client`, `make_sync_client`, `Embedder`, `group_themes`, `BuildRequest.argv`, `JobManager._execute/_run`, `pull_command`, `write_raw_cache`, `GooglePlayAdapter.fetch`. Tests that pinned the old behaviour were updated where the plan changes it (argv, config pins, re-ask default, child ordering, Unwrapped write order, embed options) | grep output in the session |
| 2026-10-24 | V3 timing, laptop (Intel Core Ultra 7 155H), Silksong `steam_1030300` | Live 30-day Steam pull: 5.9 s with 4 sub-windows against 17.7 s with 1 (1,306 reviews). Warm worker, offline 90-day build with an empty embedding cache: worker warm-up 29.3 s before the build; then ingest 0.3 s, embed 80.7 s (6,508 vectors at 105/s, against 266 s at about 26/s before), themes 7.9 s (35 s before), everything after the build was sent 101 s. Label, purity and group made no calls (offline) | session measurement, scratch data dir |
| 2026-10-24 | Smoke: real warm worker, offline Silksong rebuild (cached embeddings) | Warm-up 35.8 s before the build; build 40.8 s after it was sent; topic cap 4 ms, 27 → 10 shown, 17 set aside (offline, so unlabelled and unmergeable) | session run |
| 2026-10-24 | V4 | Pending: needs `OPENAI_API_KEY` in `.env` for E5 on `gpt-6-luna` and a live build | — |
| 2026-10-24 | First live timing, cold CLI run (`run_pipeline.py --no-split`), Silksong, OpenAI embeddings and `gpt-6-luna`, empty caches | Stage sum 174 s: embed 12.1, themes 46.3 (about 18 s numba compilation and 13 s imports in a cold process), label 25.8, purity 50.1 (about 20 s judge, about 29 s relabel), group 19.5, unwrapped 14.7. An offline replay showed 33.5 s of local work in label→unwrapped, mostly `ingest/spans.py` rebuilding raw-position maps per block lookup (71,724 calls). The earlier 101 s figure was an offline warm-worker build and made no model calls | session measurement, scratch data dir |
| 2026-10-24 | Follow-ups 1–3 (Leifeng Chen) | (1) `ingest/spans.py` computes each record's round-trip check and offset maps once (`lru_cache` on pure string arguments); an oracle test matches the old code for every block of five tricky Unicode strings. (2) Purity has its own bound, `theme_purity_concurrency = 64`, so a typical build's ~50 judge batches go in one round (labels keep `label_concurrency = 32`). (3) OpenAI embedding concurrency 4 → 16. Offline replay of label→unwrapped: 33.5 s → 9.8 s. Cold live rerun: 89 s wall (embed 9.6, themes 22.5, label 18.9, purity 27.9, group 5.7, unwrapped 1.2). Part of the drop is run variance: themes' cold start, and this clustering needed no topic-label calls (0 against 2). Full suite 1,958 passed, 3 known float pins | working tree, not committed |
| 2026-10-24 | Parallel judge start (Leifeng Chen) | Call timeline (every model call timestamped) showed three all-theme barriers adding up: label pass 1 17.5 s (slowest parent → retry → child), judge 13.7 s (slowest of 46, median 7.0 s), re-label 9.5 s. `themes/purity.JudgePrefetch` now starts each theme's first-pass judge batches the moment its final label lands (`label_themes(on_final=...)`, wired by `run_pipeline.py` for the label stage right before purity, live runs only). Requests are built by purity's own code (`labelled_theme`, `candidate_context`, `theme_candidates`, `request_kwargs`) and go through the same `Judge` and answer cache; `run_stage` consumes them by cache key, so outputs, counters and the hub's answer count are unchanged, and a non-matching key is simply sent by the stage. A test checks byte-identical purity outputs and no request sent twice. Cold CLI: 86 s → 78 s, all 46 judge calls started during labelling. Warm-worker equivalent (the worker's real `warm()` then the live pipeline): warm-up 19.6 s before the build, then ingest → Unwrapped 54.1 s (embed 7.4, themes 7.4, label 15.5, purity 16.9, group 4.5); with the ~6 s pull, about 60 s for 90 days. Full suite 1,961 passed, 3 known float pins | working tree, not committed |
