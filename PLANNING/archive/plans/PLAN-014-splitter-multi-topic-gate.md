---
id: PLAN-014
type: plan
title: A review-level multi-topic gate is tested as the last cheap splitter attempt
status: COMPLETED
created: 2026-10-22
updated: 2026-10-22
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: owner request 2026-10-22 (owner review item 16, option 2)
evidence: docs/records/2026-10-22-eval-e8-v5-gated-student.md (EARLY STOP; Opus review ACCEPT with minors)
archived: 2026-10-22
---

# PLAN-014 — A review-level multi-topic gate is tested as the last cheap splitter attempt

> Status: COMPLETED 2026-10-22 and archived (LIVE from 2026-10-22, approved by Hao Guo). Early stop: even a perfect gate stays below the owner's 0.75; E8 stays failed under R23. Measurement only, on teacher v2 TRAIN. It changes no repository code, promotes no splitter, and leaves the v2 TEST sealed. Relates to [SPEC-001](../../specs/SPEC-001-attributable-theme-tracker.md) S2 and E8. See [../../index.md](../../index.md).

## 1. Objective

Find out cheaply whether a student splitter can still get near E8. Two changes are tried
together:
- a **review-level gate** that predicts whether a review covers more than one topic, so cuts
  are made only in reviews that pass it;
- **fewer training epochs** for the gap classifier, because more updates made its false cuts
  more confident.

**Stop rule (the owner's):** go further only if development boundary F1 with no false-split
limit is **clearly above 0.75**. Otherwise record the result and stop; E8 stays failed (R23).

## 2. Starting point

- **Gap classifier:** change 19's fine-tuned `all-MiniLM-L6-v2` (`ingest/split_token.py`,
  8 epochs). AdamW runs at a constant learning rate, with a seeded shuffle each epoch, so an
  N-epoch fit is exactly the first N epochs of a longer one.
- **Best results so far** (pooled TRAIN-CV over the same five folds; held-out, not TEST):

  | Model | F1 at ≤ 5% false splits | Best F1, no false-split limit |
  |---|---:|---:|
  | MiniLM, 840 reviews per fit | 0.379 | 0.671 |
  | MiniLM + v1 extras (1,819) | 0.475 | 0.675 |
  | `bge-base-en-v1.5` | 0.536 | 0.697 |
  | Average of MiniLM and bge-base | 0.463 | 0.707 |

- **Two limits** (`docs/records/2026-10-22-eval-e8-v4-learning-curve.md`, "Independent review"):
  - **False cuts:** 15–25 single-topic reviews hold cuts ≥ 0.99, which forces the threshold to
    0.996–0.997. A gate targets this.
  - **Ranking ceiling:** about 0.70 even with no limit. A gate helps only if removing cuts in
    single-topic reviews raises precision enough.
- **Stored predictions to reuse, read-only:**
  - 25 MiniLM fits: `C:/Users/Hao Guo/.claude/delegations/unwrap2-p012c22-astra-1/fits/`;
  - 5 bge-base fits: `C:/Users/Hao Guo/.claude/delegations/unwrap2-p012c22-astra-2/fits/`.

  Both use float64 probabilities over the 1,050 v2 TRAIN reviews: 23,531 represented gaps
  (2,998 positive), and 281 random-half single-point reviews for false splits.
- **Teacher:** Gemini with the v1 guideline. Its own re-run agrees at boundary F1 0.84. It cuts
  finer than topic changes: about 45% of random-half reviews have two or more points.
- **Rules kept:** no word lists; TRAIN only; TEST sealed (never `source_rows(..., "test")`,
  never `score_test`).

## 3. Changes

Measurement scripts live in a run folder under `~/.claude/delegations/`. No repository code
changes.

| # | Change | Detail |
|---|---|---|
| 1 | **Oracle ceilings** (no fits) | From the stored predictions: best F1 with no limit and at ≤ 5% false splits, when cuts are allowed only in reviews the teacher marks multi-topic (≥ 1 mapped boundary). This is a perfect gate, so it bounds what a real gate can add. Reported for MiniLM (840 per fit), MiniLM + v1 extras, bge-base and their average |
| 2 | **Fewer epochs** | MiniLM at 2 and 4 epochs, and bge-base at 4 epochs, on the same five folds; fold 1 first as a pilot. The recipe is otherwise unchanged. Each fit's float64 predictions, losses and timings are stored |
| 3 | **Review-level gates** | Label: the review has ≥ 1 mapped teacher boundary. Two candidates, fixed before fitting:<br>- **G1:** logistic regression on frozen review embeddings (the pipeline's `bge-small-en-v1.5`, `single_text_v1`), plus token and sentence counts;<br>- **G2:** G1's features, plus the gap model's per-review summary (top two gap probabilities, count above 0.5). For outer fold k it is trained on the other folds' held-out predictions (cross-fitting; second-order leakage disclosed).<br>Regularisation is chosen by inner CV on each outer fold's training reviews. No word lists |
| 4 | **Combined cut rule** | Cut a gap only if gate p ≥ g and gap p ≥ t, then the existing qualify-then-suppress-within-two-words rule. The g and t grids are frozen in the protocol; t is the existing 127-value grid |

## 4. Sequence

1. **Freeze the protocol** before any fit, with its SHA-256. It hashes every fitting and analysis
   script and their synthetic checks, following change 22 step 2. It also freezes the folds,
   copied from step 1's `jobs.json` and asserted equal.
2. **Change 1, oracle ceilings.** Minutes of CPU. Reproduce the stored uncapped F1 (0.671,
   0.697) as a sanity check first.
3. **Change 2, fewer epochs.** Run the fold-1 pilot, then project the total; stop and report if
   it exceeds the budget. Then compute each new model's oracle ceiling.
   - **Early stop:** if no model's oracle-gated F1 with no limit reaches 0.75 (point estimate),
     stop here. A real gate cannot be expected to beat a perfect one.
4. **Changes 3–4, real gates.** Evaluate every combination of gap model × gate × (g, t).
5. **Stop rule.** Pass only if the best real combination's pooled F1 with no limit has a
   **paired-bootstrap 95% lower bound ≥ 0.75**. The bootstrap uses 2,000 whole-review resamples,
   seed 20261022, stratified by source and fold. The combination and both thresholds are
   reselected inside every resample, so the bound accounts for picking the best one.
   F1 at ≤ 5% false splits is reported alongside but does not decide.
6. **Record and review.** `docs/records/<date>-eval-e8-v5-gated-student.md`, then an Opus review.
   - **If it fails:** E8 stays failed (R23), and this plan closes.
   - **If it passes:** the next step goes to the owner: a registered attempt with nested CV
     (gate, epochs and thresholds chosen inside the folds; E8's ≤ 5% false-split bar and the
     LOSO gates), and only then the single-use TEST scoring.

**Budget:** at most 8 CPU hours (MiniLM 2 + 4 epochs about 1 h; bge-base 4 epochs about 3.5 h;
gates minutes). At most 3 fits at once, 4 threads each.

**Who:** GPT 6 Astra (xhigh) via `hermes -z`, as for changes 19 and 22, then an Opus review at
high effort. The worker never commits and never touches TEST.

## 5. Verification

- The protocol hash is recorded before the first fit, and no hashed file changes afterwards
  (any deviation is recorded with its reason).
- TEST-sealing assertions: every fit and evaluation ID is v2 TRAIN, and none is in the hashed
  non-TRAIN selection. Report that they held.
- The stored-prediction sanity check reproduces 0.671 and 0.697.
- Synthetic checks for the gate and combined-rule metric code, run before the first fit.
- The independent review recomputes the stop-rule numbers from the stored outputs.

## 6. Risks and open questions

| Risk | Kind | Effect | Handling |
|---|---|---|---|
| A perfect gate may still fall short of 0.75 | result | Change 16's oracle multi-point gate reached only 0.61 | Change 1 measures it first, at no cost; the early stop saves the fits |
| Picking the best of several combinations on the same predictions is optimistic | method | Inflated F1 | The bootstrap reselects the combination; a pass leads to nested CV, not straight to TEST |
| Fewer epochs may also weaken ranking | result | Lower F1 everywhere | Measured; 8-epoch results stay in the comparison |
| "Multi-topic" follows the teacher's finer-than-topic cuts | definition | The gate learns teacher granularity, not topic changes | Stated in the record; E8 is defined against the same teacher |
| G2's cross-fitting uses models trained on the held-out fold | leakage | Slight optimism for G2 | Disclosed; G1 is clean |

## 7. Deferred follow-ups

- **Gemini as the splitter** (the owner's last resort). A TRAIN-only pilot on the 1,050 v2 TRAIN
  reviews would take about 35 calls.
- **Registered attempt and TEST scoring.** Only if the stop rule passes, and only with the
  owner's go-ahead.

## 8. Definition of done

- [x] The protocol is frozen and hashed before any fit (`9220816…e32c`, frozen 05:32:42 UTC, before the sanity checks, the oracle and the first fit).
- [x] The oracle ceilings, fewer-epoch fits and gate results (or the early stop) are recorded
  in `docs/records/`, with the stop-rule verdict, and the Opus review has passed. `docs/records/2026-10-22-eval-e8-v5-gated-student.md`: EARLY STOP; review ACCEPT with minors, applied.
- [x] The outcome is closed: on a fail, E8 stays failed under R23; on a pass, the owner's
  decision on the registered attempt is recorded. The early stop stands in for a fail: E8 stays failed under R23.

## 9. Execution log

| Date | Step | Result | Evidence |
|---|---|---|---|
| 2026-10-22 | Written | DRAFT for the owner's approval, after the owner chose option 2 of review item 16 in-session | this file |
| 2026-10-22 | Approval | DRAFT → LIVE (Hao Guo), as written. Delegated to GPT 6 Astra (xhigh) with an Opus review. The owner is asked again only if the stop rule passes or the budget would be exceeded | in-session |
| 2026-10-22 | Measurement (Astra, xhigh) | **EARLY STOP.** Protocol frozen before any result. Sanity: stored uncapped F1 0.670863 and 0.697051 reproduced exactly. Oracle-gated F1 (no limit, and equal at ≤ 5% because the oracle has 0/281 false splits): MiniLM 8 0.714, MiniLM + extras 0.722, bge-base 8 0.742, average **0.7496**. Fewer epochs: MiniLM 2 / 4 / bge-base 4 reach gate-free capped F1 0.487 / 0.453 / 0.540 and oracle 0.716 / 0.712 / 0.741. The ≥ 0.99 false-cut tail shrank (MiniLM 25 → 0–1) but the ceiling did not rise. No model reaches the 0.75 prerequisite, so the real gates and bootstrap were not run. Determinism: all 50 loss values equal the stored prefixes. TEST sealed. 4.30 of 8 CPU hours | `unwrap2-p014-astra-1`; `docs/records/2026-10-22-eval-e8-v5-gated-student.md` |
| 2026-10-22 | Opus review | **ACCEPT with minors.** Every number recomputed with an independent scorer. The early stop holds. The margin is below the grid's resolution (a finer grid gives 0.7511), but the plan's bootstrap run on a perfect gate gives a 95% lower bound of 0.732, so the stop rule could not pass even then. For the owner: a perfect gate would clear E8's own development bar (0.712–0.750 at 0 false splits); a real gate would need to recover 80–96% of the oracle gap. Fixes applied to the record | `docs/records/2026-10-22-eval-e8-v5-gated-student.md` (Independent review) |
| 2026-10-22 | Closed | Every §8 item checked; archived as COMPLETED. E8 stays failed under R23 | this file |
