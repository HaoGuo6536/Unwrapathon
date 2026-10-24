# E3 — temporal gate on synthetic spikes, blips and ramps (2026-10-21)

- **Bar (SPEC-001 §2.6 E3):** recall ≥ 0.9 on persistent spikes, FPR ≤ 0.1 on blips, delay
  ≤ 1 bucket, and the gate beats the EMA baseline.
- **Result: FAIL.** The best detector (gate + learned head) passes the blip-FPR bar and beats
  both EMA controls on bucket F1. It misses the recall and delay bars by a wide margin, on all
  events and on the guard-eligible subset.
- **Commit:** `7db9204` (PLAN-006 synthetic half). The artifact
  `data/cache/gate/gate_params.json` was regenerated at that commit and records it.
- **Command:** `.venv/Scripts/python scripts/train_gate.py` (defaults: K = 50 themes, T = 120
  daily buckets, train seed 1, held-out seed 2). Training is deterministic; the run takes about
  1 s.
- **Environment:** Python 3.13.7 (`.venv`), numpy + scipy, Windows 11, AMD Ryzen 9 9950X3D
  16-Core Processor.
- **Pinned by:** `tests/test_temporal.py::test_saved_artifact_reproduces_heldout_metrics`
  rebuilds seed 2 and asserts the saved gate + head metrics.

## Held-out results (seed 2: 26 persistent events, 12 blips)

| Method | Recall (all) | Recall (detectable) | Blip FPR | Mean delay | Max delay | Bucket F1 | Missed (all / detectable) |
|---|---:|---:|---:|---:|---:|---:|---:|
| literal S6.2 gate | 0.1154 | 0.1667 | 0.0000 | 1.00 | 1 | 0.1610 | 23 / 10 |
| literal S6.2 EMA (α = 0.12) | 0.1154 | 0.1667 | 0.0000 | 1.00 | 1 | 0.0313 | 23 / 10 |
| literal S6.2 z-score (window 7) | 0.1538 | 0.3333 | 0.0833 | 0.75 | 1 | 0.0558 | 22 / 8 |
| EMA + head (w = 0, b = 2 fixed) | 0.0385 | 0.0833 | 0.0833 | 1.00 | 1 | 0.0413 | 25 / 11 |
| **gate + head** | **0.1923** | **0.3333** | **0.0000** | 1.00 | 1 | **0.3170** | 21 / 8 |

Delays are conditional on a timely hit in the window [onset, onset + 1]. Misses are counted
separately, so the delay bar cannot pass vacuously.

| E3 check (gate + head) | Result |
|---|---|
| recall ≥ 0.9, all persistent events | FAIL (0.19) |
| recall ≥ 0.9, detectable subset | FAIL (0.33) |
| blip FPR ≤ 0.1 | PASS (0.00) |
| max delay ≤ 1 with no misses, all / detectable | FAIL (21 / 8 misses) |
| bucket F1 > literal EMA | PASS (0.317 vs 0.031) |
| bucket F1 > EMA + head | PASS (0.317 vs 0.041, Δ = +0.276) |

One held-out seed is not a significance test.

## What was run

- **Literal S6.2 rule** (the specified detector): Emerging when `e = (x − s)/(s + ε) ≥ 2` and
  `n ≥ 5` in two consecutive buckets. The gate `(w, b)` was fitted by Nelder–Mead on
  `BCE(sigmoid(e − 2), labels)` (PLAN-006 change 5).
- **Learned head** (S6.4 allows "a binary head over [s, x, e]"): `p = sigmoid(v · g + c)` over
  standardised `g = [x_t, s_{t−1}, e_t, log(1 + N_t), gap_t]`. It flags when `p ≥ 0.5` (fixed
  in advance, never tuned) and S6.2's count and persistence guards still hold. Gate and head were
  trained jointly on seed 1 by BCE + L2 (1e-3 on v, w and b − 2) with L-BFGS-B. Scaling
  constants come from seed 1 only. **The head is not the S6.2 rule.**
- **Control for the gate:** the same head trained on fixed EMA memory (w = 0, b = 2).
- **Detectable subset, pre-registered:** persistent events whose expected spiked count
  `rate · N_t ≥ 5` at both onset and onset + 1, so the count guard lets a detector see them.
  The same 12 events are used for every method.

## Why E3 is out of reach as written

Both causes are spec inconsistencies, not tuning problems.

1. **Score threshold vs label definition.** Labels mark "true rate ≥ 2× base for ≥ 2 buckets",
   but `e ≥ 2` needs `x ≥ 3 · s_{t−1} + 2ε`. Six of the 26 held-out events (23%) peak below 3×
   base, so the literal rule cannot fire on them even with perfect memory. Ramps (13 of 26) cross
   3× after their 2× onset, outside the [onset, onset + 1] window.
2. **Count guard.** 14 of 26 events (54%) fall below expected-count eligibility. Any detector
   bound by `n ≥ 5` in two consecutive buckets is capped at recall 0.54 on all events: an
   observed-count oracle that fires whenever the guard allows misses 46%. On the detectable
   subset the same oracle reaches 0.92, so gate + head's 0.33 there is a real shortfall.

The ceiling comes from the assumed count regime (about 3 expected base counts a day for a
median theme), not from the method.

## Notes the numbers need

- **The literal gate's F1 edge is frozen memory.** It keeps retention `a > 0.99` in 98% of
  held-out theme-buckets, so it almost never updates its baseline. Its F1 of 0.161 against
  EMA's 0.031 is not a learned update rule, and its Fading flags mean nothing. The gate + head
  keeps `a > 0.99` in 13% of buckets.
- **The gate does add something over EMA**, under the head: F1 0.317 vs 0.041 with identical
  head features, threshold and guards. The trained `w` is not near zero
  (`w = [0.80, −0.23, 2.00, −0.17, −0.29]`, `b = 3.46`), so this is not an EMA in disguise.
- **Transfer to real data is unproven.** The scaling is fitted to K = 50 synthetic themes at
  about 590 records a day. A reviewer probe on stationary data shaped like weekly real reviews
  (K = 12, N ≈ 80 a week) froze memory in 63% of buckets. The real-data stage must check
  feature z-scores against the artifact's `mu` / `sigma` and log a fallback when they fall out
  of range. Regenerating the benchmark at the measured median `N_t` and K before the event is
  cheap (training takes under a second).

## Recommended SPEC-001 amendment (owner decision)

Scope E3's recall and delay bars to the pre-registered, guard-eligible events (persistent
events with expected count ≥ `emerging_min_n` at onset and onset + 1), and report all-event
recall next to them as context. This keeps `n ≥ 5`, a deliberate guard against alarms on tiny
counts, and holds the detector only to what the guard allows. A secondary alignment would set
the S6.2 threshold to `e ≥ 1` (display multiple ≥ 2×), matching both the 2× label definition
and the spec's "n× its baseline" wording.

Even under the scoped bar, the current gate + head (0.33 on the detectable subset) would fail.
