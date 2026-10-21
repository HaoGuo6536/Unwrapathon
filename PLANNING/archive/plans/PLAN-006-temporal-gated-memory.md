---
id: PLAN-006
type: plan
title: Per-theme gated memory flags emerging and fading themes
status: COMPLETED
created: 2026-10-20
updated: 2026-10-21
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: none
evidence: commits 8eec262, 4caefef; docs/records/2026-10-21-eval-e3-temporal-gate-profiled.md (E3 failed, closed by owner decision R4)
archived: 2026-10-21
source: none
evidence: none
archived: none
---

# PLAN-006 — Per-theme gated memory flags emerging and fading themes

> Status: COMPLETED 2026-10-21 and archived (LIVE from 2026-10-20, approved by Hao Guo); E3 failed and was accepted as failed by owner decision R4. Implements [SPEC-001](../../specs/SPEC-001-attributable-theme-tracker.md) S6 (S6.1–S6.4, the optional real-FGDN run deferred), the temporal-gate row of §3.2, and populates D3 `bucket_counts` and `state`; evaluation bar E3. Direction linkage n/a. See [../index.md](../../index.md).

## 1. Objective

Each theme carries a gated exponential-decay state over fixed time buckets. The gate
`a = sigmoid(w · f + b)` is trained in minutes on a CPU (central processing unit) on synthetic
series, and yields the emerging score, Emerging/Fading flags and the softmax-ranked theme list.
On held-out synthetic series it meets E3 (recall ≥ 0.9 on persistent spikes, FPR (false
positive rate) ≤ 0.1 on blips, delay ≤ 1 bucket) and beats a plain EMA (exponential moving
average, α = 0.12) baseline; a z-score detector is reported alongside. This is the
FGDN-inspired (fine-grained gated decay network) part of the project.

## 2. Starting point

- `themes.jsonl` (PLAN-005), `records.jsonl` with `near_duplicate_of` and `is_countable`
  (PLAN-004), `dataset.json.source_type` (PLAN-003), `TemporalState` and `Settings` (PLAN-001).
- The synthetic half (changes 1–5) needs only `numpy` and `scipy` and can start right after
  PLAN-001.
- Bucket size per source is open (SPEC-001 §5); defaults are 1 week for app reviews (the primary
  source since 2026-10-21; SPEC-001 §2.3), 1 day for YouTube, Reddit and support tweets `[assumed]`. A busy
  app may have enough daily volume for day buckets; step 3 decides from the measured `N_t`.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | `make_series(K=50, T=120, seed) -> SyntheticSet(n, N, labels, events)` `[assumed sizes]`: piecewise-constant base shares; injected step, ramp and one-bucket blip spikes (each ≥ 2× base); traffic swings in `N_t`; Poisson counts `n ~ Poisson(share · N_t)`. `labels[i, t] = 1` where the true rate is ≥ 2× base and stays so ≥ 2 buckets (SPEC-001 S6.4). Train seed 1, held-out seed 2 `[assumed]` | `src/unwrapathon/temporal/synthetic.py` | — |
| 2 | `run_gate(n, N, params, settings) -> TemporalSeries(x, s, a, e)`, vectorised over themes: `x = n / N` (0 when `N = 0`); `f = [x_t, s_{t−1}, x_t − s_{t−1}, log(1 + N_t), gap_t]` with `gap_t` = buckets since the theme's last non-zero bucket before t `[assumed]`; `a = sigmoid(w · f + b)`, `s_t = a · s_{t−1} + (1 − a) · x_t`, `s_{−1} = x_0` `[assumed]`; `GateParams(w=zeros(5), b=2.0)` default. Comment: `# Idea borrowed from UT-DOM src/memory/fgdn/fgdn_config.py:137 (decay_bias_init = 2.0) and fgdn_core.py:181–196 (retention-biased sigmoid decay).` | `src/unwrapathon/temporal/gate.py` | PLAN-001 |
| 3 | `emerging_score(x, s) = (x_t − s_{t−1}) / (s_{t−1} + ε)`, ε = 1e-3 `[assumed]`; Emerging at t when `e ≥ 2` and `n ≥ 5` at both t − 1 and t; Fading when `s_t < 0.25 · max_{τ≤t} s_τ`; display multiple = `e + 1` (= x / s) for PLAN-010 | `src/unwrapathon/temporal/signals.py` | 2 |
| 4 | Baselines with the same flag rules: EMA `s_t = 0.88 · s_{t−1} + 0.12 · x_t`; z-score `z_t = (x_t − mean(x_{t−7..t−1})) / (std + ε) ≥ 2` with `n ≥ 5` for two consecutive buckets `[assumed window 7]` | `src/unwrapathon/temporal/baselines.py` | 3 |
| 5 | Trainer: minimise binary cross-entropy of `sigmoid(e_t − 2)` against `labels` over `(w, b)` with `scipy.optimize.minimize(method="Nelder-Mead")` from `w = 0, b = 2.0` `[assumed optimiser; numpy-only, no autograd]`. Held-out metrics per method: event-level recall on persistent spikes (step + ramp), event-level FPR on blips, mean and max detection delay, bucket-level F1 (harmonic mean of precision and recall). "Beats EMA" = higher held-out F1 `[assumed]`. `scripts/train_gate.py` writes `data/cache/gate/gate_params.json` (`w`, `b`, seeds, `trained_at`, commit, metrics for gate/EMA/z-score) and prints the table | `src/unwrapathon/temporal/train.py`, `scripts/train_gate.py` | 1–4 |
| 6 | `bucketise(themes, records, source_type, settings, bucket=None)`: `bucket_seconds` from `Settings.bucket_days` (or `--bucket day\|week`); origin = UTC (Coordinated Universal Time) midnight (day) or Monday 00:00 UTC (week) on or before the earliest countable record `[assumed]`; `n_{i,t}` = distinct countable records of theme i in bucket t; `N_t` = all countable records in bucket t; the current bucket is the one holding the latest record `[assumed]`. Fills `Theme.bucket_counts` | `src/unwrapathon/temporal/buckets.py` | PLAN-005 |
| 7 | Readout over top-level themes: `rank_score = softmax(log(1 + s_T) + 0.5 · max(0, e_T))`; Emerging list = themes with `emerging` set, sorted by `e_T` | `src/unwrapathon/temporal/readout.py` | 3, 6 |
| 8 | Stage + entry point: loads `gate_params.json` — if absent uses `w = 0, b = 2.0` and calls `log_fallback("temporal gate", "untrained, EMA-equivalent")`; computes a `TemporalState` for every theme (children too); writes `temporal.json` = `{meta: {bucket_seconds, origin, n_buckets, latest_bucket, N, gate_source: "trained" \| "untrained_default", gate_params}, themes: {theme_id: {bucket_counts, state}}}`; `--at YYYY-MM-DD` prints the top 3 Emerging themes for that bucket | `src/unwrapathon/temporal/stage.py`, `src/unwrapathon/temporal/__main__.py` | 5–7 |
| 9 | Tests | `tests/test_temporal.py` | 1–8 |

## 4. Sequence

1. Changes 1–4 + unit tests; commit.
2. Change 5; run `.venv/Scripts/python scripts/train_gate.py`; copy the gate/EMA/z-score table
   into §9 and `docs/records/YYYY-MM-DD-eval-e3-temporal-gate.md`; commit (code only).
3. Changes 6–8 on real themes; choose the bucket size from per-bucket volume (median `N_t` and
   share of theme-buckets with `n ≥ 5`), record the choice and why in §9 (closes the SPEC-001 §5
   bucket question); commit.
4. Real-data check: `python -m unwrapathon.temporal --dataset <slug> --at <known week>`.

GitNexus impact check: not needed — new files only.

## 5. Verification

- `.venv/Scripts/python -m pytest tests/test_temporal.py`:
  - `test_w0_identity`: with `w = 0, b = 2.0`, `s` equals an EMA with α = 1 − sigmoid(2.0) ≈ 0.1192 to 1e-9 (the E3 baseline itself uses SPEC-001's α = 0.12).
  - `test_emerging_needs_two_buckets`, `test_emerging_needs_min_n`, `test_fading_rule`.
  - `test_share_cancels_traffic`: scaling `n` and `N` by 2 leaves `x`, `s` and flags unchanged.
  - `test_readout_sums_to_one`, `test_synthetic_labels_definition`, `test_bucket_origin_utc`, `test_near_duplicates_not_counted`.
  - `test_untrained_fallback_logged`: no params file → `gate_source == "untrained_default"` and a `FALLBACK:` record.
  - `test_fgdn_citation_comment`: `gate.py` cites both FGDN paths.
- E3 on held-out series: gate recall ≥ 0.9 (persistent), blip FPR ≤ 0.1, max delay ≤ 1
  bucket, F1 > EMA F1; numbers in the E3 record.
- Real data: the top-3 Emerging themes for a known week make sense to a human (named in §9).
- Fallback signals: `temporal.json.meta.gate_source`; and if the trained `w` is near zero the
  E3 record must say the gate reduced to the EMA rather than claim a learned win.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Detector fires on traffic swings | technical | False Emerging alarms | Share input, `log N_t` feature, two-bucket rule |
| Gate does not beat EMA | result | Weaker pitch | Report honestly; EMA remains a valid detector |
| The two-bucket rule alone may hold blip FPR near 0 for every method | result | Gate vs EMA not separated on blips | Report F1 and delay too; say so in the E3 record |
| Real data too sparse per bucket | data | Noisy `e` | Week buckets (`--bucket week`) |
| ε, `s` initialisation, `gap` definition and the "beats EMA" metric are not fixed by SPEC-001 | spec gap | Results depend on choices | Values marked `[assumed]` above; flag for SPEC-001 S6 / E3 |
| E3 unattainable under S6.2 as written (threshold ≈ 3× vs 2× labels; `n ≥ 5` guard) | spec gap | E3 FAIL regardless of the memory | Recorded 2026-10-21 in the E3 record; amendment to scope recall/delay to guard-eligible events proposed to the owner. Approved 2026-10-21 with the threshold aligned to `e ≥ 1`; PLAN-013 Part A retrains and re-scores |
| Synthetic scaling may not transfer to real volumes (reviewer probe: memory froze in 63% of buckets at K = 12, N ≈ 80/week) | technical | Stale memory, arbitrary flags on real data | Stage checks feature z-scores against the artifact's `mu`/`sigma` and logs a fallback; retrain at measured N_t and K before the event |
| Optional real FGDN run (S6.4) | open question | Only path executing reference-repo code | SPEC-001 §5; decided 2026-10-23 under PLAN-011 |
| Real-data false alarms from frozen memory: on daily `spotify_90d` the memory is frozen in 56.1% of theme-buckets, so a steady theme ("Excessive and Annoying Advertisements", `th_0fd25c1635a510f4`) keeps a stale low `s` and flags on 24 days | result | Emerging list shows a steady theme as new | Fallback lines in `temporal.json` and `run.json`; retrain the gate at the measured N_t ≈ 409/day and K = 32 before the event (PLAN-011) |

## 7. Deferred follow-ups

- Vector state tracking centroid drift (optional in S6.2). Planned in [PLAN-013](PLAN-013-gate-training-and-fgdn.md) Part B (LIVE, 2026-10-21).
- The real FGDN layer experiment (S6.4): off by default; only if the event rules allow it, run
  from a separate checkout of the reference repo, never vendored here. Planned in
  [PLAN-013](PLAN-013-gate-training-and-fgdn.md) Part C, allowed by the owner on 2026-10-21.
- Retraining the gate at the measured real-data scale (§6): [PLAN-013](PLAN-013-gate-training-and-fgdn.md) Part A.

## 8. Definition of done

- [x] `tests/test_temporal.py` passes.
- [x] `docs/records/YYYY-MM-DD-eval-e3-temporal-gate.md` holds the gate/EMA/z-score table with E3 passed and commit hash. **Closed as failed by owner decision R4 (2026-10-21):** the table and commit hashes are in `docs/records/2026-10-21-eval-e3-temporal-gate-profiled.md`; E3 was not met (recall 0.862 against 0.9, blip FPR 0.128 against 0.1).
- [x] `data/processed/<primary dataset>/temporal.json` exists with `gate_source == "trained"`; bucket size and the known-week top 3 recorded in §9.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
| 2026-10-21 | Changes 1–5, pass 1 (Astra) | Literal S6.2 gate trained by Nelder–Mead; held-out recall 0.115, gate saturated (a > 0.99 in 98% of buckets). E3 FAIL | superseded by pass 2 |
| 2026-10-21 | Changes 1–5, pass 2 (Astra) | Added the S6.4 learned head (gate + head, EMA + head control), a pre-registered detectable subset and `detect()`. Held-out gate + head: recall 0.19 all / 0.33 detectable, blip FPR 0, F1 0.317 vs EMA 0.031 and EMA + head 0.041. E3 FAIL on recall and delay | `scripts/train_gate.py` output |
| 2026-10-21 | Opus review | PASS. Independent recompute matches every row; retraining reproduces the saved parameters bit for bit; recurrence, gaps and head features are causal. Minor fixes applied: shared `persist_flags`, frozen-memory disclosure printed, artifact pin test | commit `7db9204` |
| 2026-10-21 | E3 record | Spec inconsistency diagnosed: `e ≥ 2` needs ≈ 3× base while labels use 2×; the `n ≥ 5` two-bucket guard caps any detector at recall 0.54 on all events (oracle 0.92 on the detectable subset). Amendment to SPEC-001 E3 recommended to the owner | `docs/records/2026-10-21-eval-e3-temporal-gate.md` |
| 2026-10-21 | Changes 6–9 (Sol) | Bucketing, top-level readout, stage and CLI (`--bucket`, `--at`), `temporal.json`, tests | `unwrap-p006-sol-1` |
| 2026-10-21 | Opus review | FAIL on one MAJOR: `--at` crashed on real review text when piped on Windows (cp1252). Bucketing, causality, readout and schema matched the brief. The orchestrator fixed it (UTF-8 stdout) and committed with integer day origins, Monday week alignment, an error on duplicate record ids, the `is_countable` filter in `--at`, and training-bucket and coverage disclosure in `temporal.json` meta | commit `875e522` |
| 2026-10-21 | Bucket size decision | **Day** for Google Play reviews (`Settings.bucket_days["app_store"] = 1`, was 7): median 409 countable records a day, 74.6% of theme-days reach n ≥ 5, and daily buckets match the gate's daily training series. Weekly gives only 14 buckets, with traffic far outside the training range. SPEC-001 S6.1 and §5 updated | commit `157ee02` |
| 2026-10-21 | Real data, `spotify_90d` (daily, 90 buckets, `gate_source = trained`) | Latest bucket (Oct 20, 0.34 days of data): no Emerging theme. Known week (widget redesign, replay `--at 2026-10-16`): top 3 by `e` were "Dissatisfaction With the New App Widget" (`th_309d47d382a1c38d`, n = 27, e = 13.1, **flagged**; e = 8.5 on Oct 15), "Enjoyment of Music and Favorite Songs" (n = 28, e = 1.8) and `th_c9213b46c923a1cc` (n = 15, e = 1.6). Fallbacks: e outside the synthetic training range; memory frozen in 56.1% of theme-buckets (see §6). Stage time under 1 s | `data/processed/spotify_90d/temporal.json` |
| 2026-10-21 | Status | §8 items 1 and 3 done; item 2 open because E3 failed (recall 0.19 on all events / 0.33 on the detectable subset against the 0.9 bar; delay bar also missed). Plan stays LIVE pending the owner's decision on the E3 amendment | — |
| 2026-10-21 | E3 amendment approved | Owner: recall and delay on guard-eligible events, Emerging at `e ≥ 1` (2× baseline) to match the labels; all-event recall reported alongside. §8 item 2 closes when PLAN-013 Part A passes the amended bar | `docs/records/2026-10-21-owner-decisions.md` |
| 2026-10-21 | E3 re-run by PLAN-013 Part A | Still FAIL under the amended bar (guard-eligible = observed n ≥ 5 at onset and onset + 1, `4caefef`): gate+head recall 0.862 [0.832, 0.888], blip FPR 0.128 over 64 pre-registered panels. §8 item 2 stays open pending the owner (review page item 7) | `8eec262`; `docs/records/2026-10-21-eval-e3-temporal-gate-profiled.md` |
| 2026-10-21 | Owner decision R4 | E3 accepted as failed (review item 7, option a). §8 item 2 closed as failed; every §8 item is now checked, so the plan is archived as COMPLETED | `docs/records/2026-10-21-owner-decisions.md` (R4) |
