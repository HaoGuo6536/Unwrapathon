---
id: PLAN-015
type: plan
title: A TRAIN-only pilot tests Gemini as the splitter against E8's metrics
status: COMPLETED
created: 2026-10-22
updated: 2026-10-23
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: owner request 2026-10-22 (PLAN-014 §7, "Gemini as the splitter")
evidence: docs/records/2026-10-23-eval-e8-gemini-splitter-pilot.md (FAIL on false splits; Opus review ACCEPT)
archived: 2026-10-23
---

# PLAN-015 — A TRAIN-only pilot tests Gemini as the splitter against E8's metrics

> Status: COMPLETED 2026-10-23 and archived (LIVE from 2026-10-22, approved by Hao Guo). **FAIL:** Gemini split 20 of 281 single-point reviews (limit 14); F1 0.826 and join recall 0.967 passed. Gemini as the splitter is closed and E8 stays failed under R23. Measurement only, on teacher v2 TRAIN. It changes no repository code, promotes no splitter, ships nothing and leaves the v2 TEST sealed. Relates to [SPEC-001](../../specs/SPEC-001-attributable-theme-tracker.md) S2 and E8. See [../index.md](../../index.md).

## 1. Objective

Find out whether a fresh Gemini call can split reviews well enough to replace the student
splitter, before any rollout is planned. Gemini splits all 1,050 v2 TRAIN reviews and E8's
synthetic joins. Its cuts are scored with E8's own metrics: boundary F1, false splits and
synthetic-join recall.

**GO rule** (pre-registered, pooled point estimates, as E8's TEST rule uses). All three must
hold:

| Metric | Bar |
|---|---|
| Boundary F1 against teacher v2 (hit = a cut within one word of a teacher boundary, matched one-to-one) | ≥ 0.70 |
| False splits: random-half single-point reviews that get any cut | ≤ 14 of 281 (≤ 5%) |
| Synthetic-join recall, both separators pooled | ≥ 0.80 |

**Amendment 1** (2026-10-23, before any live call; the owner asked for a recommendation and
the orchestrator applied it). GO also requires, **for each of the three sources**:
- boundary F1 ≥ 0.70;
- synthetic-join recall ≥ 0.80.

False splits stay pooled. Each source has only 85–102 single-point reviews, so its 5% limit
is 4–5 reviews. A splitter with a true 4% rate would fail at least one source about 70% of the
time by chance. Per-source false splits are still reported. The amendment can only turn a GO
into a FAIL. It is computed from the per-source values the frozen scorer already writes, so no
hashed script changes.

GO means only that a rollout plan may be written for the owner to approve. It is not an E8
pass. E8 is defined on the frozen v2 TEST and on two-pass outputs, and this pilot touches
neither. On a FAIL, Gemini as the splitter is closed and E8 stays failed under R23.

## 2. Starting point

- **E8 status:** failed and accepted (R23). Every student variant stays at or below F1 0.70 with
  no false-split limit. Even a perfect review-level gate reaches only 0.7496 (PLAN-014).
- **Teacher v2:** `gemini-3.8-flash` with the v1 guideline (`ASPECT_SYSTEM_PROMPT`,
  `label/prompt.build_aspect_prompt`, `ASPECT_BATCH_SCHEMA`, `thinking_level="low"`). It ran in
  batches of 25, with the verbatim-span check (`annotate_aspects.validate_batch`) and one retry
  with feedback. It holds 500 accepted reviews per source; 350 per source are TRAIN.
- **v2 TRAIN population:** 1,050 accepted reviews (Spotify, Google Play apps, Steam games), with
  1,007 mapped teacher boundaries and 281 random-half single-point reviews.
- **Earlier evidence (change 18a, v1 Spotify TRAIN, 100 reviews, 20 per call):**
  - A Gemini re-run matched the teacher at boundary F1 0.843 (P 0.847, R 0.838), with κ 0.836
    on "more than one point".
  - **Prior on false splits:** recomputed from that cache for this plan, the re-run split
    3 of the 24 random-half reviews the teacher had marked single-point (12.5%). The sample is
    small (95% interval about 3–32%), but **the false-split bar is the likeliest to fail**.
- **Synthetic joins:** E8's generator (`scripts/train_splitter.py` `synthetic_joins`) is
  TEST-only and refuses TRAIN rows, so the pilot rebuilds the same rule on TRAIN (§3 change 2).
- **Rules kept:** no word lists; TRAIN only; TEST sealed (never `source_rows(..., "test")`,
  never `score_test` or `score_sources`, never a TEST receipt).

## 3. Changes

The measurement scripts live in a run folder under `~/.claude/delegations/`. There are no
repository code changes. They import `annotate_aspects`, `label/prompt`, `ingest/split` and
`train_splitter` by file location, as PLAN-014's scripts did.

| # | Change | Detail |
|---|---|---|
| 1 | **Gemini splits the TRAIN reviews** | The teacher's exact model, guideline, schema, thinking level, span check and single retry. Each source's 350 reviews are shuffled with seed 20261023 and cut into batches of 30: 12 calls per source, **36 calls**. Batches never mix sources. Fresh batches give fresh prompts, and the cache is a new namespace, so no teacher response can be reused |
| 2 | **TRAIN synthetic joins** | E8's rule, applied to TRAIN. Per source:<br>- candidates are single-point reviews with exactly one theme-group membership, and non-empty after `join_text`;<br>- cross-group pairs are ranked by SHA-256 of `[42, left id, right id]`, and the first 100 are kept;<br>- each pair is joined with ". " and with " ".<br>That gives 600 texts. A pair's two versions never share a call: 4 batches of 25 per separator per source, **24 calls**. The two named cases ride in one of these batches, fixed in the protocol |
| 3 | **Span to cut mapping** | Gemini's points become cuts through `ingest/split.teacher_boundaries`, the function that maps the teacher's own spans. A review whose spans still fail the check after the retry is scored as uncut (the rollout fallback) and counted |
| 4 | **Scoring** (decides) | The three bars in §1, pooled over the three sources. Scored with `ingest/split.boundary_counts`, E8's matcher |
| 5 | **Reported, not deciding** | - per-source values of all three metrics;<br>- precision, recall and κ on "more than one point";<br>- 95% intervals from 2,000 whole-review resamples, stratified by source, seed 20261023;<br>- punctuation and no-punctuation join recall separately;<br>- the named cases ("thank you to the devs for the help. app is working once again" should not cut; "nice songs but too much adds" should);<br>- agreement on the 24 TRAIN reviews in the owner-approved v2 spot-check (R11);<br>- span-check failures, retries, unmapped cuts and seconds per call |
| 6 | **Owner check file** | Every random-half single-point review that Gemini split, verbatim with both readings, in `data/cache/gemini_splitter_pilot/false_splits.md` (local, gitignored). It lets the owner judge whether a "false split" is Gemini's mistake or the teacher's. The file is for reading only and changes no verdict |

## 4. Sequence

1. **Build offline and freeze the protocol** (worker). Write the pilot and scoring scripts with
   a fake client and run them end to end in dry-run mode. Fix in `protocol.json`, with its
   SHA-256, before any live call:
   - every batch's ordered record ids and its prompt hash;
   - the join pairs, with the generator's counts per source;
   - seeds, the model, the guideline and the GO rule word for word;
   - the hashes of every script.

   Synthetic checks run before the freeze:
   - scoring the teacher against itself gives F1 1.0 and 0 false splits;
   - "no cuts" gives recall 0;
   - a cut placed exactly at each join gives join recall 1.0.
2. **Live calls** (orchestrator). Run the Gemini quota preflight first. Then make the 60
   frozen calls with the teacher's 6-second pacing, caching every raw response in
   `data/cache/gemini_splitter_pilot/`. A span-check failure gets one retry with feedback. An
   API error is resent without feedback, at most twice. On a quota error, stop and resume from
   the cache after the reset.
3. **Score** with the frozen script, offline, from the cache only.
4. **Independent review** (Opus, high effort). Recompute all three bars and the false-split
   count from the cached responses with its own scorer.
5. **Record and close.** Write `docs/records/<date>-eval-e8-gemini-splitter-pilot.md`, with the
   protocol hash, every table in §3, the verdict and the review.
   - **FAIL:** close this plan. Gemini as the splitter is not pursued, and E8 stays failed (R23).
   - **GO:** ask the owner whether to write a rollout plan (§7). Nothing ships from this plan.

**Budget:** 60 planned Gemini calls on the free tier; at most 80 including retries. If the cap
would be passed, stop and ask the owner. About 30 minutes of calls; scoring is seconds of CPU.

**Who:** GPT 6 Astra (xhigh) via `hermes -z` builds and freezes the scripts, with no network
and no live calls. The orchestrator runs the live calls. Then comes an Opus review at high
effort. The worker never commits and never touches TEST.

## 5. Verification

- The protocol hash is recorded before the first live call, and no hashed file changes
  afterwards (any deviation is recorded with its reason).
- **TEST sealing:** every record id in every prompt is a v2 TRAIN id, and none is in the hashed
  non-TRAIN selection. The scripts assert this before any call, and the record reports that it
  held.
- The live prompts' hashes equal the frozen ones.
- The cache holds every response, so `score` reproduces the result with no API call.
- The independent review's recomputed bars match the record exactly.

## 6. Risks and open questions

| Risk | Kind | Effect | Handling |
|---|---|---|---|
| The teacher is also Gemini, so F1 and false splits measure how well Gemini **reproduces itself**, not ground truth | method | F1 is flattering; the teacher's own run-to-run noise shows up as "false splits" | Stated in the record. Synthetic joins (truth by construction) and the named cases do not depend on the teacher. The owner check file shows each disputed split |
| False splits are likely above 5% (prior 3 of 24) | result | FAIL on one bar | Pre-registered; reported with its interval. No bar is relaxed after seeing results |
| Batches of 30 differ from the teacher's 25 | method | Slight change in Gemini's behaviour | Fixed in the protocol and disclosed. 20 per call (18a) and 25 (teacher) both worked |
| Joined texts may let Gemini guess the join from the style shift | method | Join recall may run high | Same rule as E8's TEST joins; both separators reported |
| Free-tier quota runs out mid-run | operations | Delay | Every response is cached; resume after the reset |
| Rollout cost at scale | rollout | At 30 reviews per call, `spotify_90d` (38,628 records) needs about 1,290 calls per rebuild | Out of scope here; the rollout plan must settle it |

## 7. Deferred follow-ups

- **Rollout plan**, only on GO and only with the owner's approval. It would cover:
  - a cached Gemini split backend;
  - the call cost per rebuild;
  - the two-pass rebuild, with E8's mixed-themes and attribution bars;
  - the single-use v2 TEST scoring;
  - re-runs of E7, E9 and Shifting, and the owner sign-offs they need.
- **Two-call agreement** (cut only where two independent Gemini calls agree). It might lower
  false splits at the cost of recall and twice the calls. This is for the owner to consider
  only if the false-split bar alone fails; it is not run here.

## 8. Definition of done

- [x] The protocol is frozen and hashed before the first live call (`f5ca1de4…`, 07:00:40 UTC; first envelope 07:05:11 UTC).
- [x] The 60 calls ran and every response is cached; the scored result and the owner check file
  are written. 68 calls of 80; `data/cache/gemini_splitter_pilot/`, including `false_splits.md`.
- [x] The record is in `docs/records/` with the verdict, and the Opus review has passed. `docs/records/2026-10-23-eval-e8-gemini-splitter-pilot.md`: FAIL; review ACCEPT.
- [x] The outcome is closed. On a FAIL, Gemini as the splitter is closed and E8 stays failed
  under R23. On a GO, the owner's decision on a rollout plan is recorded. FAIL: Gemini as the splitter is closed, and E8 stays failed under R23.

## 9. Execution log

| Date | Step | Result | Evidence |
|---|---|---|---|
| 2026-10-22 | Written | DRAFT for the owner's approval, after the owner asked for a TRAIN-only Gemini splitter pilot in-session. The prior on false splits (3 of 24) was recomputed from the change 18a cache | this file |
| 2026-10-22 | Approval | DRAFT → LIVE (Hao Guo), as written. GPT 6 Astra (xhigh) builds and freezes the scripts offline; the orchestrator runs the 60 live calls after a quota preflight; then an Opus review. The owner is asked again only on a GO or if the 80-call cap would be exceeded | in-session |
| 2026-10-23 | Amendment 1 | Per-source F1 ≥ 0.70 and join recall ≥ 0.80 added to the GO rule, before any live call; false splits stay pooled (§1). Owner asked for a recommendation; applied by the orchestrator, so it can be reverted before scoring | in-session |
| 2026-10-23 | Build (Astra, xhigh) | Scripts built and frozen offline (`f5ca1de4…`). 12 synthetic checks passed; the fake dry run gave F1 1.0, 0 false splits and join recall 1.0; the rerun was all cache hits. Join generator: eligible 107 / 94 / 52, 100 pairs per source, no mapping exclusions. 66 planned calls including 6 preflights | `unwrap2-p015-astra-1` |
| 2026-10-23 | Live calls (orchestrator) | Quota preflight ok. 68 calls (60 first attempts, 6 preflights, 2 span-check retries) in 23 minutes; all 1,652 texts accepted | `data/cache/gemini_splitter_pilot/`; `live-pass-1.json` |
| 2026-10-23 | Score | **FAIL.** Pooled F1 0.826 (0.804–0.848); false splits **20/281** (7.1%, limit 14); join recall 0.967. Per source: F1 0.819 / 0.809 / 0.845 and joins 0.985 / 0.920 / 0.995 (Amendment 1 passes); false splits 10/102, 5/94, 5/85. Named cases 2/2 | `live-score-1/results.json` |
| 2026-10-23 | Opus review | **ACCEPT.** Every number reproduced with an independent scorer; FAIL under both rules. Sealing and pre-registration order held. In 10 disputed reviews, 8 were Gemini splitting one topic into sub-points and 2 were plausibly topics the teacher merged | `docs/records/2026-10-23-eval-e8-gemini-splitter-pilot.md` (Independent review) |
| 2026-10-23 | Closed | Every §8 item checked; archived as COMPLETED. Gemini as the splitter is closed; E8 stays failed under R23. The two-call agreement idea (§7) was not run and is left to the owner | this file |
