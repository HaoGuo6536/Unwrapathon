# Gemini as the splitter: TRAIN-only pilot (PLAN-015, 2026-10-23)

**Verdict: FAIL.** Gemini split 20 of the 281 random-half single-point reviews (7.1%), and the
pre-registered limit is 14 (5%). Boundary F1 and synthetic-join recall clear their bars, pooled
and in every source.

Under the plan, Gemini as the splitter is closed, and E8 stays failed under owner decision R23.
Nothing ships. This was measured on TRAIN only and is not an E8 result: E8 is defined on the
sealed v2 TEST and on two-pass outputs, and the pilot touched neither.

## Method

- **Specification:** [PLAN-015](../../PLANNING/archive/plans/PLAN-015-gemini-splitter-pilot.md) §1 (GO rule and Amendment 1), §3 and §4.
- **Run folder:** `C:/Users/Hao Guo/.claude/delegations/unwrap2-p015-astra-1/`. GPT 6 Astra (xhigh) built the scripts and froze them offline. The orchestrator made the live calls.
- **Protocol:** SHA-256 `f5ca1de4ddee8892c01ab2147c176ba2353e09b843b0acf81de1876630a26593`, frozen 2026-10-23 07:00:40 UTC. It fixes:
  - every batch's ordered ids and prompt hash;
  - the join pairs;
  - seeds, the model and guideline, and the GO rule word for word;
  - the hashes of `common.py`, `prepare.py`, `pilot.py`, `score.py` and `checks.py`.
- **Order of events (UTC):** the protocol froze at 07:00:40. Amendment 1 was committed (`a2b226b`) at 07:04:00. The first live file was written at 07:05:02, and the first response envelope at 07:05:11.
  - The frozen protocol predates Amendment 1, so `score.py`'s `verdict` field applies the original pooled rule only. The amended per-source check is computed from the per-source values the frozen scorer writes, as the plan allows. Both give FAIL.
- **Teacher path:** `gemini-3.8-flash`, guideline v1, `thinking_level` low, the verbatim-span check with one retry with feedback, and 6-second pacing. Every response is cached in `data/cache/gemini_splitter_pilot/` (local, gitignored), together with the call ledger.
- **Inputs:**
  - **Reviews:** the 1,050 accepted v2 TRAIN reviews (350 per source), with 1,007 mapped teacher boundaries. They were sent in batches of 30, shuffled with seed 20261023, one source per batch: 36 calls.
  - **Synthetic joins:** E8's rule applied to TRAIN. Per source, the first 100 cross-group pairs, each joined with ". " and with " ", give 600 texts. They were sent as 24 calls of 25, and a pair's two versions never shared a call. No case was excluded by the offset mapping.

    | Source | Singles | Eligible | Pairs available |
    |---|---:|---:|---:|
    | `gplay_apps` | 174 | 107 | 9,830 |
    | `spotify_90d` | 142 | 94 | 6,652 |
    | `steam_games` | 145 | 52 | 2,292 |

  - **Named cases:** both rode in the last no-punctuation `gplay_apps` batch.
- **Calls:** 68 of the 80-call cap: 60 first attempts, 6 connectivity preflights and 2 span-check retries. All 1,652 texts were accepted, none failed. The run took 23 minutes, at about 20 seconds per call.
- **Scoring:** the frozen `score.py`, offline from the cache.
  - Cuts come from Gemini's spans through `ingest/split.teacher_boundaries`.
  - A hit is a cut within one word of a teacher boundary, matched one-to-one (`split.boundary_counts`).
  - Intervals come from 2,000 resamples, stratified by source (whole reviews, or join pairs), seed 20261023.
- **TEST sealing:** the scripts asserted, before any call, that every prompt id is a v2 TRAIN id, that none is in the non-TRAIN selection, and that every join has TRAIN parents. All three held.

## Results

| Bar | Pooled | `gplay_apps` | `spotify_90d` | `steam_games` | Bar | Pass |
|---|---:|---:|---:|---:|---|---|
| Boundary F1 | **0.826** (0.804–0.848) | 0.819 | 0.809 | 0.845 | ≥ 0.70, pooled and per source (Amendment 1) | yes |
| False splits | **20 / 281 = 7.1%** (4.3–10.3%) | 10 / 102 (9.8%) | 5 / 94 (5.3%) | 5 / 85 (5.9%) | ≤ 14 of 281, pooled | **no** |
| Synthetic-join recall | **0.967** (0.952–0.980) | 0.985 | 0.920 | 0.995 | ≥ 0.80, pooled and per source (Amendment 1) | yes |

**Reported, not deciding:**

- **Precision and recall:** 0.834 / 0.818 pooled. κ on "more than one point" is 0.830, with agreement 0.916.
- **Joins by separator:** recall 0.990 with ". " and 0.943 with " ". There were 11 extra cuts across the 600 join cases.
- **Named cases:** both behave as expected. "thank you to the devs for the help. app is working once again" got no cut. "nice songs but too much adds" was cut before "too much adds".
- **Owner-approved spot-check subset** (24 TRAIN reviews, R11): F1 0.789 (15 hits, 4 false cuts, 4 misses) and κ 0.660. None of the 7 single-point reviews was split.
- **Mapping:** 18 pilot boundaries could not be mapped, so they were dropped.
- **Prior:** the plan expected the false-split bar to be the likeliest failure. Change 18a's re-run split 3 of 24 (12.5%).

## What the failure means

- **The test measures how well Gemini reproduces itself.** The teacher is also Gemini, so F1 and false splits measure how closely a fresh Gemini call matches an earlier one. That makes F1 flattering. A "false split" is a review where the two runs disagree, and the earlier run is not necessarily right. The 20 false splits mix Gemini's errors with the teacher's own run-to-run noise, so the FAIL cannot be blamed on Gemini alone.
- **Two checks do not depend on the teacher, and both pass:**
  - the synthetic joins, whose true cut point is known by construction (0.967);
  - the named cases (2 of 2).
- **The failure is about granularity, not topic changes.** The 20 disputed reviews are in `data/cache/gemini_splitter_pilot/false_splits.md` (local, gitignored), verbatim with both readings. That file is for the owner to read and changes no verdict. The reviewer read 10 of the 20 (all from `gplay_apps`). 8 split one topic into sub-points: for example, a headphone bug with the troubleshooting steps cut off, and an account suspension with a promise of five stars if it comes back. 2 are plausibly real topic changes the teacher merged: Uber payment vs customer care, and lyrics vs recommendations. The other ten show the same mix. This matches the known teacher property that it "cuts finer than topic changes".
- **The decision does not move.** The pre-registered rule is a pooled point estimate, and it fails. The interval's lower end (4.3%) is below 5%, so the true rate could be under the bar, but no bar is relaxed after seeing results.
- **The deferred option is not run.** PLAN-015 §7 lists a two-call agreement rule (cut only where two independent Gemini calls agree) for the owner to consider when false splits alone fail. It would double the calls.

## Independent review

An independent Opus review (high effort) re-scored the pilot from the raw cached envelopes, the v2 TRAIN teacher rows and the records. It used its own scorer and matcher and did not import the pilot's scripts. Its code is in `review/` in the run folder. Verdict: **ACCEPT**.

- **Reproduced exactly:**
  - pooled boundary F1 0.826065 (TP 824, FP 164, FN 183);
  - false splits 20 of 281;
  - synthetic-join recall 0.966667 (580/600);
  - per source: F1 0.819 / 0.809 / 0.845, join recall 0.985 / 0.92 / 0.995, false splits 10/102, 5/94, 5/85.

  All 1,050 per-review cut sets match. `boundary_counts` agreed with an augmenting-path matcher on every review and on 8 hand cases. The 18 unmapped pilot cuts are in 13 reviews, none of them random-half singles.
- **Verdict:** FAIL under both the original GO rule and Amendment 1, on the false-split bar (20 > 14). The bootstrap 95% interval for the count is 12–29, so the FAIL is not statistically decisive, but the pre-registered point-estimate rule stands.
- **Sealing held:** every prompt id is TRAIN, a synthetic join or a named case. The 600 joins were rebuilt independently with no differences: same eligible counts and available pairs.
- **Pre-registration held:** all 60 first-attempt prompt hashes equal the frozen ones, and every script, code and input hash is unchanged.
- **Ledger:** 68 calls (60 first attempts, 6 preflights, 2 retries). Every envelope hash matches, and both retries targeted exactly the two span-check failures.
- **Disclosures,** both now in this record:
  - **Low:** the amended verdict is computed outside the frozen scorer.
  - **Medium:** the F1 and false-split caveats, because the teacher is also Gemini.
