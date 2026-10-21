---
id: PLAN-006
type: plan
title: Per-theme gated memory flags emerging and fading themes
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

# PLAN-006 — Per-theme gated memory flags emerging and fading themes

> Status: LIVE since 2026-10-20 (approved by Hao Guo). Implements [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md) S6 (S6.1–S6.4); evaluation bar E3. Direction linkage n/a. See [../index.md](../index.md).

## 1. Objective

Each theme carries a gated exponential-decay state over time buckets whose gate is trained on
synthetic series in minutes on a CPU; it produces the emerging score, Emerging/Fading flags
and the softmax-ranked theme list, and it beats a plain EMA (exponential moving average,
α = 0.12) and a z-score detector on E3. This is the FGDN-inspired (fine-grained gated decay
network) novelty of the project.

## 2. Starting point

- Themes with `bucket_counts` from PLAN-005 `[assumed]`. The synthetic trainer (changes 1–4)
  needs only `numpy` and can start before PLAN-005 lands.
- Bucket size per source is an open question (SPEC-001 §5).

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | Synthetic series generator: piecewise-constant base rates, step / ramp / one-bucket blip spikes, traffic swings in `N_t`, Poisson sampling, ground-truth `emerging` labels | `src/unwrapathon/temporal/synthetic.py` | — |
| 2 | Gate + state update: features `[x, s_prev, x − s_prev, log(1+N_t), gap]`, `a = sigmoid(w·f + b)`, `b` init 2.0; comment citing UT-DOM `src/memory/fgdn/fgdn_config.py:137` and `fgdn_core.py:181–196` (idea only) | `src/unwrapathon/temporal/gate.py` | PLAN-001 |
| 3 | Emerging score `e`, Emerging rule (e ≥ 2 and n ≥ 5 for two consecutive buckets), Fading rule (s < 0.25 · running max) | `src/unwrapathon/temporal/signals.py` | 2 |
| 4 | Trainer: logistic loss for `w, b`; baselines EMA α = 0.12 and z-score; report precision, recall, detection delay | `scripts/train_gate.py`, `src/unwrapathon/temporal/train.py` | 1–3 |
| 5 | Bucketing of real themes by `timestamp_source` (default 1 day Reddit/YouTube, 1 week reviews); share `x = n / N_t` | `src/unwrapathon/temporal/buckets.py` | PLAN-005 |
| 6 | Readout: `softmax(log(1+s) + λ·max(0, e))`, λ = 0.5; Emerging tab sorted by `e` | `src/unwrapathon/temporal/readout.py` | 3, 5 |
| 7 | Tests | `tests/test_temporal.py` | 1–6 |

## 4. Sequence

1. Changes 1–3 with unit tests (w = 0 equals EMA α ≈ 0.12); commit.
2. Change 4; record E3 numbers for gate vs. both baselines in §9; commit.
3. Changes 5–6 on real themes; decide bucket size from volume; commit.
4. Optional real FGDN run (SPEC-001 S6.4) only if the event rules allow it — default no.

GitNexus impact check: not needed — new files only.

## 5. Verification

- E3 on held-out synthetic series: recall ≥ 0.9 on persistent spikes, FPR (false positive
  rate) ≤ 0.1 on blips, delay ≤ 1 bucket, and better than the EMA baseline.
- With `w = 0`, the state equals an EMA with α = 1 − sigmoid(2.0) to 1e-9.
- Real data: top-3 Emerging themes for a known week make sense to a human.
- Fallback signal: if the trained `w` is ~0, the "learned gate" is just the EMA — report it
  as such rather than claiming a learned win.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Detector fires on traffic swings | technical | False emerging alarms | Share-based input, `log N_t` feature, two-bucket rule |
| Gate does not beat EMA | result | Weaker pitch | Report honestly; EMA remains a valid detector |
| Real data too sparse per bucket | data | Noisy `e` | Larger buckets (week) |
| Optional FGDN run | open question | Only path executing reference-repo code | SPEC-001 §5; decide 2026-10-23 |

## 7. Deferred follow-ups

- Vector state tracking centroid drift (mentioned as optional in S6.2).
- The real FGDN layer experiment (S6.4 optional path).

## 8. Definition of done

- [ ] E3 passes and the comparison table (gate, EMA, z-score) is in §9 and `docs/records/`.
- [ ] Real themes carry `TemporalState`, emerging score, flags and rank.
- [ ] `tests/test_temporal.py` passes.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
