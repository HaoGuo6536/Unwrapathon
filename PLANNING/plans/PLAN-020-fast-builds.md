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

## 4. Sequence

A → B → C → E → D → F → G, each with its tests. Then the full suite, a timed CPU-stage run on
`steam_1030300`, and a live build once an `OPENAI_API_KEY` is in `.env`.

## 5. Verification and acceptance bars

| ID | Bar |
|---|---|
| V1 | Full pytest suite passes, apart from the known 1-ulp float pins on other CPUs. |
| V2 | New tests: bounded concurrency, shared client/pacer, OpenAI adapter (fake client), batch determinism for a fixed miss set, warm worker protocol, rehearsal overlap order, window pulls and extension, topic cap. |
| V3 | Timed CPU stages on `steam_1030300` before and after on the same laptop. |
| V4 | Live: E5 on `gpt-6-luna` reaches 100% VERIFIED (or the shortfall is reported), and one new product is built from the UI with per-stage times. Needs the user's OpenAI key. |

## 6. Risks and open questions

- **Rate limits on OpenAI** depend on the account's usage tier (requests and tokens per minute).
  A build sends roughly 400k input tokens within a minute; a low tier will see 429s, which the
  SDK retries with `Retry-After`.
- **E9 reproducibility** now holds only for cached embeddings; a cold cache gives new themes
  (already true across machines: thread count alone changes about 8% of rounded vectors).
- **GitNexus and ast-grep are not installed** on the implementing machine; caller checks were
  made with grep and recorded per change in §9.
- **Topic merge floor 0.40** is an assumption, not tuned; PLAN-019 (DRAFT) covers topic
  distinctness properly.

## 7. Deferred follow-ups

- Cutting model rounds further (skip relabel when labels still verify; parent and children in
  one call) changes outputs and needs an E5/E7 measurement first.

## 8. Definition of done

- [x] Parts A–G implemented with tests (V1, V2): 1,926 Python tests pass apart from the 3 known float pins; 149 web tests, tsc and oxlint pass
- [x] CPU timings recorded (V3): [record](../../docs/records/2026-10-24-fast-builds-timing.md)
- [ ] Live OpenAI build and E5 on Luna (V4)

## 9. Execution log

| Date | Step | Result | Evidence |
|---|---|---|---|
| 2026-10-24 | Parts A–G implemented (Claude, in Leifeng Chen's session) | A: concurrency 32, one purity client and pacer, no sends after a quota answer, re-ask 0% by default, each child waits only for its own parent. B: OpenAI Responses adapter for labels, groups, purity, `/ask` and the note card; offline replays keep a dataset's labelled provider. C: canonical batches of 16 and a shared model registry. D: warm spare worker in `hub/jobs.py` (`scripts/hub.py --no-warm-worker` opts out). E: `fragments.json` first and an in-process rehearsal thread. F: windowed pulls, parallel Steam sub-windows, `--extend`, `<date>.window.json`, `build_dataset.py --chunk-days/--min-topics/--in-process`. G: `cap_topics` and `set_aside`/`merged_by_cap` in `groups.jsonl`, `run.json` and the UI. Evaluation and training scripts keep one-text encoding (`batch_size=1`) so their recorded results and memos stay valid | working tree on `backend-speedup`, not yet committed |
| 2026-10-24 | Caller checks (deviation: GitNexus and ast-grep are not installed on this machine) | Callers found with grep for every edited symbol: `Judge`, `request_kwargs`, `run_stage` (purity, label, group, unwrapped), `label_themes`, `label_groups`, `resolve_model`, `make_client`, `make_sync_client`, `Embedder`, `group_themes`, `BuildRequest.argv`, `JobManager._execute/_run`, `pull_command`, `write_raw_cache`, `GooglePlayAdapter.fetch`. Tests that pinned the old behaviour were updated where the plan changes it (argv, config pins, re-ask default, child ordering, Unwrapped write order, embed options) | grep output in the session |
| 2026-10-24 | V3 timing, laptop (Intel Core Ultra 7 155H), Silksong `steam_1030300` | Live 30-day Steam pull: 5.9 s with 4 sub-windows against 17.7 s with 1 (1,306 reviews). Warm worker, offline 90-day build with an empty embedding cache: worker warm-up 29.3 s before the build; then ingest 0.3 s, embed 80.7 s (6,508 vectors at 105/s, against 266 s at about 26/s before), themes 7.9 s (35 s before), everything after the build was sent 101 s. Label, purity and group made no calls (offline) | session measurement, scratch data dir |
| 2026-10-24 | Smoke: real warm worker, offline Silksong rebuild (cached embeddings) | Warm-up 35.8 s before the build; build 40.8 s after it was sent; topic cap 4 ms, 27 → 10 shown, 17 set aside (offline, so unlabelled and unmergeable) | session run |
| 2026-10-24 | V4 | Pending: needs `OPENAI_API_KEY` in `.env` for E5 on `gpt-6-luna` and a live build | — |
