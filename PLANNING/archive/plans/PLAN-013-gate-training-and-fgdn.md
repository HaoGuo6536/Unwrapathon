---
id: PLAN-013
type: plan
title: The gate is trained at real-data scale and an FGDN-style memory tracks theme drift
status: COMPLETED
created: 2026-10-21
updated: 2026-10-22
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: none
evidence: commits 8eec262, 4caefef (Part A), 2d169ae (Part B gate and benchmark), 0b658c3 (Part C), 82e01a7 (change 14); docs/records/2026-10-21-eval-e10-drift.md and docs/records/2026-10-22-eval-e10-tightening.md (E10 PASS); docs/records/2026-10-22-shifting-after-purity.md (Shifting signed off, R21); E3 failed, closed by owner decision R4
archived: 2026-10-22
---

# PLAN-013 — The gate is trained at real-data scale and an FGDN-style memory tracks theme drift

> Status: COMPLETED 2026-10-22 and archived (LIVE from 2026-10-21, approved by Hao Guo); E3 failed and was accepted as failed by owner decision R4. Implements [SPEC-001](../../specs/SPEC-001-attributable-theme-tracker.md) S6.4: gate training, plus the optional real FGDN run, which the owner allowed on 2026-10-21. Also implements S6.2's optional centroid state (written up as S6.5, the Shifting readout) and the E3 amendment approved on 2026-10-21. Builds on [PLAN-006](PLAN-006-temporal-gated-memory.md), whose E3 item this plan closes. Direction linkage n/a. See [../../index.md](../../index.md).

## 1. Objective

S6.4 has two halves.

**Part A — train the gate.** The gate is trained at real-data scale and meets E3 as amended on
2026-10-21:
- recall and delay are measured on guard-eligible events, with all-event recall alongside;
- Emerging fires at e ≥ 1 (2× baseline), matching the 2× labels.

On `spotify_90d`, the memory stops freezing, the emerging score stays in range, and steady themes
stop raising false Emerging flags.

**Part B — an FGDN-style memory**, re-implemented by hand: a per-channel vector memory over each
theme's per-bucket centroid that flags themes whose content is shifting.

**Part C — the real FGDN (fine-grained gated decay network) layer.** It runs from a separate
clone, under one AGENTS.md exception, and is compared with Part B.

## 2. Starting point

- **Gate:** `temporal/{gate,train,detector,signals,synthetic,stage}.py` (`7db9204`, `875e522`).
  - Synthetic set: K = 50 themes, T = 120 daily buckets, N ≈ 590/day, Poisson counts, Zipf
    shares (exponent 1.15) covering 50% of records.
  - Held-out gate + head: recall 0.19 (0.33 on guard-eligible events), blip FPR 0, F1 0.317.
  - The E3 record traces the shortfall to `e ≥ 2` needing about 3× base against 2× labels, and
    to the `n ≥ 5` two-bucket guard.
- **Real `spotify_90d`** (daily `temporal.json`):
  - median N_t 409; 20 top-level themes (12 children are subsets); 24.7% of blocks unassigned;
  - partial first and last buckets (0.65 and 0.34 days);
  - `e` |z| > 4 in 6.1% of theme-buckets; retention > 0.99 in 56.1%;
  - one steady ads theme flags on 24 days; replaying Oct 16 flags the widget theme (e = 13.1).
- **FGDN reference:** UT-DOM `src/memory/fgdn/fgdn_core.py:199–1046`, `FGDNLayer`, a PyTorch
  `nn.Module` with `write`, `read`, `forward` and state checkpoints, plus `decay_bias_init = 2.0`
  (`fgdn_config.py:137`).
  - **Known only through `gitnexus context FGDNLayer -r UT-DOM`.** Its exact tensor shapes are
    `[assumed]` until the clone is read.
  - **`torch` is not a dependency** of this repo.
- **PLAN-012** changes theme ids and rounds embeddings. The synthetic work is independent; the
  real checks re-run after PLAN-012 lands.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | **A — E3 amendment in code.** `Settings.emerging_threshold = 1.0`, replacing the hard-coded 2. The display multiple stays `e + 1`. `e3_verdicts` scores recall and delay on guard-eligible events and reports all-event recall. SPEC-001 E3 and S6.2 text amended, with a history row | `config.py`, `temporal/signals.py`, `temporal/detector.py`, `temporal/train.py`, SPEC-001 | — |
| 2 | **A — Real-data profile.** `fit_profile()` measures, over top-level themes and full-coverage buckets only (≥ 0.9 days of data), using robust statistics (median and median absolute deviation, so an outlier day such as N = 1,441 does not dominate): the N_t median and weekly-cycle amplitude; jitter; K; base-share Zipf exponent and coverage; negative-binomial dispersion of counts around a 7-bucket rolling median `[assumed]`. Saved to `data/cache/gate/profile.json` with the source dataset and a hash | new `temporal/profile.py` | — |
| 3 | **A — Profile-driven series.** `make_series(..., profile=None)`: with a profile, counts are negative-binomial and K, T, N and shares come from it; events and labels are unchanged. With no profile, output equals today's (seed-pinned test) | `temporal/synthetic.py` | 2 |
| 4 | **A — Retrain and re-score.** `scripts/train_gate.py --profile`; train seed 1, held-out seed 2; the artifact records the profile hash. E3 is reported under the amended bar (the pass bar) and as originally written (context) | `scripts/train_gate.py`, `temporal/train.py` | 1, 3 |
| 5 | **A — Real-data checks.** `temporal` stage meta adds the frozen fraction, the out-of-range fraction, and the flag-days of each top-level theme. Bars `[assumed]`:<br>- frozen < 10%;<br>- no e-range fallback;<br>- Oct 16 replay still flags the widget theme (identified by label);<br>- no top-level theme flags on more than 3 days outside Oct 14–18 | `temporal/stage.py` | 4 |
| 6 | **B — Centroid series.** c_{i,t} is the re-normalised mean of a theme's member-block embeddings in bucket t (undefined when n < 5), centred on the mean of the first 14 buckets, so the series is causal after burn-in `[assumed]`. Written to `centroid_series.npz` | new `temporal/centroids.py` | — |
| 7 | **B — Vector gate.**<br>- **Inputs:** f = S6.2's five features, plus δ_t = 1 − cos(c_t, m_{t−1}), 1 − cos(c_t, c_{t−1}) and log n_t.<br>- **Gate:** a = sigmoid(U V f + b), one per channel; rank 2; b starts at 2.0.<br>- **Memory:** m_t = a ⊙ m_{t−1} + (1 − a) ⊙ c_t; undefined buckets carry m forward.<br>- **Score:** p_t = sigmoid(k (δ_t − θ)). **Shifting** when p ≥ 0.5 in two consecutive defined buckets with n ≥ 5.<br>- **Training:** binary cross-entropy (BCE) on bucket labels, L-BFGS-B over about 1,170 parameters.<br>- **Citation comment:** `# Idea borrowed from UT-DOM src/memory/fgdn/fgdn_core.py (FGDNLayer, fine-grained per-channel decay) and fgdn_config.py:137 (decay_bias_init = 2.0); re-implemented, not imported.` | new `temporal/vector_gate.py` | 6 |
| 8 | **B — Drift benchmark.** Timestamped series from PLAN-005's planted-topic templates (`tests/fixtures/synthetic_topics.py`):<br>- **Event types:** full drift to another topic; partial (30%) drift; within-topic drift between template subsets of one topic; one-bucket blips; controls.<br>- **Mixture:** ramps over 4–10 buckets.<br>- **Labels:** positive from the first bucket where the mixture reaches 50% of its target, until 2 buckets after the ramp ends. A hit lands in [ramp midpoint, midpoint + 2].<br>- **Baselines,** each with θ and k fitted by the same loss on seed 1: fixed-decay centroid EMA (a = 0.88); no memory (cosine to the previous bucket).<br>- **Splits:** train seed 1, held-out seed 2 | new `temporal/drift_synthetic.py`, `scripts/train_vector_gate.py` | 7 |
| 9 | **B — Real readout.** `temporal.json` gains `drift: {delta, p, shifting}` per theme, plus, for each shifting theme, verbatim quotes from blocks near c_t and far from m_{t−1}. Since 2026-10-21, quotes come only from the theme's tighter three quarters, and each entry counts that day's loose passages (`docs/records/2026-10-21-shifting-quote-regression.md`). `run.json` and `/themes/{id}` carry them (optional schema fields). The frontend shows a "Shifting" tag (PLAN-010) | `temporal/stage.py`, `report/run_artifact.py`, `report/api.py` | 7, 8 |
| 10 | **C — Rule change.** Add the owner-approved exception to AGENTS.md (wording in `docs/records/2026-10-21-owner-decisions.md`). Extend `tests/test_repo_rules.py`: this repo never imports or path-adds the clone or the runner | `AGENTS.md`, `tests/test_repo_rules.py` | — |
| 11 | **C — Runner, outside both repositories:**<br>- **Clone:** `git clone` the reference repo read-only into `C:/Users/Hao Guo/Documents/CodingProjects/UT-DOM-fgdn-clone/`, record its commit, never edit it.<br>- **Runner:** `C:/Users/Hao Guo/Documents/CodingProjects/fgdn-runner/`, with its own virtual environment and a CPU `torch`. It imports `FGDNLayer` from the clone. Per theme it reads each bucket's centroid before writing it; novelty ν_t = 1 − cos(read(c_t), c_t).<br>- **Training:** a minimal readout (and the layer, if its interface allows) on the exported seed-1 benchmark.<br>- **Output:** scores for seed 2 and `spotify_90d` written to `fgdn_scores.npz`.<br>- **If `FGDNLayer` cannot be used this way,** record "not applicable" with the reason | outside this repo; this repo exports `drift_benchmark.npz` and `centroid_series.npz` | 6, 8, 10 |
| 12 | **C — Comparison.** `temporal/fgdn_compare.py` reads only `fgdn_scores.npz` and scores it with change 8's metrics, next to Part B and the baselines | new `temporal/fgdn_compare.py` | 11 |
| 14 | **B — Tightened Shifting rule** (owner decision R17, 2026-10-22). Real days hold 5–9 reviews, and a few loosely attached ones can move c_t enough to flag (diagnosed in `docs/records/2026-10-21-shifting-quote-regression.md`). Add that failure mode to the drift benchmark, pre-register candidate post-rules on the frozen gate's outputs (a shared-direction test that survives leaving out any one review, a larger minimum n, longer persistence), select on the training seeds, then score held-out seed 2 once. E10's bars must still pass; the gate weights and model SHA are unchanged. The rule is recorded in `temporal.json` | `temporal/drift_readout.py`, `temporal/stage.py`, `temporal/drift_synthetic.py`, `scripts/train_vector_gate.py`, tests | 7–9 |
| 13 | **Tests:**<br>- `test_profile_fit_recovers_generator`;<br>- `test_profile_none_is_unchanged`;<br>- `test_threshold_setting_drives_flags`;<br>- `test_vector_gate_is_causal`;<br>- `test_vector_gate_zero_rank_is_fixed_decay`;<br>- `test_drift_labels_follow_rule`;<br>- `test_no_clone_or_runner_import` | `tests/test_temporal.py`, `tests/test_drift.py`, `tests/test_repo_rules.py` | 1–12 |

## 4. Sequence

1. **E3 amendment.** Change 1; re-score the existing artifact under the amended bar for the
   record. Commit.
2. **Profile and retrain.** Changes 2–4; write
   `docs/records/YYYY-MM-DD-eval-e3-temporal-gate-profiled.md`. If E3 passes, tick PLAN-006 §8
   item 2 with this record. Commit.
3. **Real checks.** Change 5 on `spotify_90d` and `spotify_6w`. Commit.
4. **Drift benchmark.** Changes 6–8; score the held-out set once (E10). Commit.
5. **Real readout.** Change 9; shifting themes go to the owner's batched sign-off. Commit.
6. **Part C.** Change 10. Then change 11 (CPU `torch` from PyPI into the runner's virtual
   environment only), then change 12. Commit this repo's side only.
7. **Re-run after PLAN-012.** Repeat step 3 and step 5 once PLAN-012's two-pass themes exist.

**GitNexus impact checks** before editing: `make_series`, `train_gate`, `train_detector`,
`evaluate`, `e3_verdicts`, `detect`, `head_features`, `emerging_score` and the flag rules in
`signals.py`, `_range_check`, `temporal.stage.run_stage`, `build_run` and `RunTheme`.

## 5. Verification

- **Tests:** `tests/test_temporal.py` stays green. The saved-artifact test is re-pinned to the
  profiled artifact, and the unprofiled artifact keeps its own pin.
- **E3, amended** (held-out seed 2): recall ≥ 0.9 and delay ≤ 1 bucket on guard-eligible events,
  blip FPR ≤ 0.1, and the gate beats the EMA; all-event recall is reported.
- **E10, drift, proposed** (held-out seed 2, bars `[assumed]`, fixed 2026-10-21):
  - full-drift recall ≥ 0.8;
  - partial-drift recall reported;
  - blip false-alarm rate ≤ 0.1;
  - hits within the window;
  - F1 beats both baselines.
- **Real data:** the change 5 checks pass, and the owner signs off the shifting themes.
- **Fallback signal:** `meta.fallbacks` names an unprofiled gate, or a profile fitted on another
  dataset.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| E3 may still fail at real-data counts | result | PLAN-006 stays open | Report honestly; the owner decides any further amendment |
| The profile is fitted on `spotify_90d` and then checked on it | process | Optimistic real checks | Synthetic held-out scoring stays the E3 test; `spotify_6w` is reported too |
| Themes come from clustering the whole window | design | Content that drifts far forms or joins another theme, so Shifting only sees drift inside a theme | Stated in the E10 record; group-level drift deferred |
| Per-bucket centroids are noisy at small n | data | False Shifting flags | n ≥ 5 guard, two-bucket rule, blips in the benchmark |
| Quotes ranked "near today, far from memory" favour a theme's loosely attached members | evidence | Off-topic Shifting quotes (owner report, 2026-10-21) | Quote floor at the theme's 25th-percentile closeness. `day_blocks` / `loose_blocks` are shown. A real shift still under a quarter of the theme gets no quotes (stated in the UI) |
| Real-data drift has no ground truth | evaluation | Only the owner's judgement | Evidence quotes shown; E10 stays synthetic |
| `FGDNLayer` may not fit a per-bucket read/write use | technical | Part C has no result | Record "not applicable" with the reason |
| `torch` download (about 200 MB) into the runner's environment | environment | Network and disk | Owner allowed Part C; this repo's `.venv` stays torch-free |
| `train_vector_gate.py real` exports to `data/cache/drift/v2/`, which holds E10 attempt 2's frozen real export | technical | A step 7 re-run as written would overwrite E10's export | Step 7 (2026-10-21) redirected `CACHE` in memory to `data/cache/drift/`; any future re-run must do the same or give `real` its own output folder |

## 7. Deferred follow-ups

- Group-level drift over PLAN-012 topics.
- Per-source profiles for Steam and YouTube once those datasets exist.

## 8. Definition of done

- [x] The profiled gate artifact exists, E3 passes under the amended bar, and its record has both readings. **Closed as failed by owner decision R4 (2026-10-21):** the artifact and both readings exist; E3 was not met.
- [x] The change 5 real-data checks are recorded on `spotify_90d` and `spotify_6w`.
- [x] The E10 record has held-out numbers against both baselines, and the owner has signed off the shifting themes. E10 attempt 2 held-out (seeds 8000–8063): full recall 638/640, blip FPR 17/640, bucket F1 0.552 against EMA 0.503 and no memory 0 (`docs/records/2026-10-21-eval-e10-drift.md`); still PASS under change 14's rule (`docs/records/2026-10-22-eval-e10-tightening.md`). The owner signed off the Shifting list after the purity pass (R21, 2026-10-22; `docs/records/2026-10-22-shifting-after-purity.md`). The one remaining flag per dataset reads as a false flag (reworded praise), and neither of the two cases judged real on 2026-10-21 still fires.
- [x] The Part C record holds the comparison table, or "not applicable" with the reason.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
| 2026-10-21 | Approval | DRAFT → LIVE (Hao Guo); Part C allowed from a separate checkout; E3 amendment (guard-eligible scope, e ≥ 1) approved; Opus plan review CHANGES REQUIRED, fixed in place | `index.md`; `docs/records/2026-10-21-owner-decisions.md` |
| 2026-10-21 | Part A, attempt 1 (Astra) | Threshold rename to `emerging_threshold = 1.0`, `fit_profile()`, profile-driven NB series, profiled retrain. E3 FAIL: profiled gate+head recall 0.17 on guard-eligible events (one held-out seed, 6 eligible events) | `unwrap2-p013a-astra-1` |
| 2026-10-21 | Opus review | Code PASS; evaluation unsound. Expected-count eligibility capped a label-aware detector at 0.86–0.89 pooled recall (bar unreachable); one seed had no power; a power-law share fit put 38% on the top theme (real 9.7%) and tripped the generator's peak cap; dispersion fit below its noise floor. SPEC-001 E3 corrected to observed-count eligibility (`4caefef`, owner review item 1) | review scripts `unwrap2-p013a-review-1` |
| 2026-10-21 | Part A, attempt 2 (Astra) | Observed eligibility; empirical rank-share profile; count-tail dispersion with a measured Poisson floor; versioned scale-free head features; onset-weighted loss; validation-chosen threshold (0.56); bounded L2 gate fit; 64 pre-registered held-out panels scored once. **E3 FAIL:** gate+head recall 500/580 = 0.862 [0.832, 0.888], blip FPR 41/320 = 0.128, F1 0.750 vs EMA 0.229 | `unwrap2-p013a-astra-2`; `docs/records/2026-10-21-eval-e3-temporal-gate-profiled.md` |
| 2026-10-21 | Opus review | Code PASS; evaluation sound (one-shot scoring confirmed from the session log; every headline number recomputed). Caveats added to the record: FPR threshold calibrated on only 200 blips; gate bounds exclude spike retention; validation ceiling is 1.0 by construction; weak provenance. The stage still deploys the legacy artifact (real output unchanged). `detect-changes` CRITICAL through `head_features`' flows (signature unchanged). **Blocker after two attempts:** E3 is open; the owner decides (review page item 7) | commit `8eec262` |
| 2026-10-21 | Change 5 and Part B, attempt 1 (Astra) | Stage diagnostics (out-of-range fraction, flag days per top-level theme, write-guarded alternate artifact). Real checks: all four dataset × artifact rows FAIL (legacy frozen 56% / 43%; v3 0% frozen but the ads theme flags 11 and 6 days outside Oct 14–18); the widget still flags on Oct 16. Part B: centroid series, rank-2 vector gate, drift benchmark. **E10 FAIL:** held-out full-drift recall 1/640, control FPR 0.92 | `unwrap2-p013b-astra-1`; `docs/records/2026-10-21-temporal-real-checks.md`, `-eval-e10-drift.md` |
| 2026-10-21 | Opus review | Change 5 PASS with minors (the ads flags are Poisson noise on a flat theme, not a bug; the replay wrote `meta.at` into the deployed output). Part B: gradient, gate and benchmark sound, but centring each theme on its own burn-in mean reverses the drift signal (validation: control δ median 0.82, full-drift 0.10). Pooled panel centring gives full recall 1.0 and control FPR 0.05 on validation, but F1 only ties the EMA. Held-out seeds 7000–7063 were spent after a validation failure. Change 5 committed; Part B re-delegated once (attempt 2: pooled centring, a validation stop rule, fresh seeds 8000–8063) | commit `7899dc5` |
| 2026-10-21 | §8 item 2 | Ticked: the change 5 checks are recorded for both datasets (`docs/records/2026-10-21-temporal-real-checks.md`, all four rows FAIL, pre-rebuild). They are re-run after PLAN-012's rebuild | `f48b799` |
| 2026-10-21 | Change 10 (orchestrator) | AGENTS.md exception added word for word from the decisions record; `tests/test_repo_rules.py` rejects clone/runner imports and paths, allows this repo's own `unwrapathon.*` fgdn modules, and checks `pyproject.toml` never declares `torch` (`test_no_clone_or_runner_import`) | commit `3bea898` |
| 2026-10-21 | Change 11, clone | `git clone --no-hardlinks` of the reference repo into `C:/Users/Hao Guo/Documents/CodingProjects/UT-DOM-fgdn-clone`, pinned at `3f286a35efc2f678367994f84a00bdce1676558e` (2026-10-19, its committed HEAD; the original's uncommitted work is not in the clone). The original was not edited | — |
| 2026-10-21 | Part B, attempt 2 (Astra) | Pooled burn-in centring (all themes' defined raw centroids; real data top-level only), explicit raw arrays, 4 pre-registered candidates chosen on validation F1, quantile thresholds, validation stop rule (GO: vector F1 0.558 vs EMA 0.512), fresh held-out seeds 8000–8063 scored once. **E10 PASS:** full recall 638/640, partial 127/640 (reported), blip FPR 17/640, control FPR 45/640, F1 0.552 vs EMA 0.503 and no-memory 0 (its FPR-safe no-alarm endpoint). `v2/drift_benchmark.npz` and `centroid_series.npz` exported for Part C | `unwrap2-p013b-astra-2`; `docs/records/2026-10-21-eval-e10-drift.md` |
| 2026-10-21 | Opus review | PASS with minors. Pre-registration integrity confirmed from timestamps and hashes. Vector − EMA F1 +0.049 [0.045, 0.053], winning 64/64 panels; partial recall slightly worse than the EMA (−7 hits [−14, −1]). No-memory's unconstrained best is F1 0.202. **The synthetic θ flags 20–31% of real theme-buckets, so it is not a real-data threshold** (change 9 caveat). Provenance wording corrected in the record | commit `2d169ae` |
| 2026-10-21 | Change 11, runner (Sol) | `C:/Users/Hao Guo/Documents/CodingProjects/fgdn-runner/`: Python 3.13.7, CPU torch 2.14.1, `FGDNLayer` imported from the pinned clone (runner-local import root; the clone stays clean). Layer projections and readout trained jointly on the training panels only (40 Adam steps, class-balanced BCE). `fgdn_scores.npz` for validation, held-out, `spotify_90d` and `spotify_6w` from both v1 and v2 exports. Clone status empty; nothing written in this repo | `unwrap2-p013c-sol-1`; runner `README.md` |
| 2026-10-21 | Change 12 (Sol) | `temporal/fgdn_compare.py` scores the runner's exported FGDN novelty with E10's metrics, calibration rule and grid; held-out labels regenerated with the same generator, scored once under a new receipt. **Both FGDN rows FAIL E10:** calibrated ν (θ = 0.99, the FPR-safe fallback) full recall 185/640, F1 0.107; the runner's own p at 0.5 full recall 564/640 but blip FPR 300/640, F1 0.248; against the vector gate's 0.552 and the EMA's 0.503. On real series FGDN flags more theme-buckets than the vector gate (35–44% vs 20–31% after burn-in) | `unwrap2-p013c12-sol-1`; `docs/records/2026-10-21-eval-fgdn-compare.md` |
| 2026-10-21 | Opus review | PASS with minors for changes 11 and 12: the real `FGDNLayer` via its public read/write, read-before-write, training on training panels only, the clone clean at `3f286a35`, the copied scores byte-identical; held-out rows recomputed. The 40-step readout measures FGDN as configured, not FGDN's ceiling. The exit 1 after scoring came from a guard treating HEAD as an input; inputs and sources are byte-identical, so the results stand. **§8 item 4 ticked** | commit `0b658c3` |
| 2026-10-21 | Change 9 (Astra) | `temporal/drift_readout.py` runs the frozen E10 vector model (SHA-256 `3359e2e4…`, never trained in the stage) on the top-level pooled centroid series. `temporal.json` gains per-theme `drift` (delta, p, shifting, history, readout bucket, model hash, `threshold_source: synthetic_e10`, up to 3 verbatim quotes) and a `meta.drift` block. Existing fields are byte-identical. `RunTheme.drift` is optional; React and Streamlit show "Why Shifting" as text. Real pre-rebuild runs: `spotify_90d` 5 themes Shifting, 229 / 1,129 theme-buckets flagged (20.3%); `spotify_6w` 6 themes, 116 / 377 (30.8%). All 33 quotes verify | `docs/records/2026-10-21-temporal-shifting-readout.md`; commit `022e210` |
| 2026-10-21 | Opus review | PASS with minors. The reviewer re-ran the gate on E10's own series (0 mismatches), checked all 33 quotes, and recomputed the counts and hashes. Ad-theme generic-praise quotes are correct (loose membership), not a sign error. Fixed by the orchestrator: a theme is read at its own latest scored bucket (up to 17 days stale), so the tag now reads "Shifting · as of <date>"; a non-daily grid now gives a null drift with a FALLBACK; UTF-8 test reads. Documented: drift ignores `--at`. §8 item 3 still waits on the owner's shifting-themes sign-off (review page item 4), after the step 7 re-run on rebuilt themes | `docs/records/2026-10-21-temporal-shifting-readout.md` (Review notes) |
| 2026-10-21 | Owner decisions R1, R4 | Observed-count eligibility approved. E3 accepted as failed: §8 item 1 closed as failed. Item 3 still waits on the shifting-themes sign-off after the step 7 re-run | `docs/records/2026-10-21-owner-decisions.md` |
| 2026-10-21 | Step 7 on the final single-pass themes (Sol) + Opus review | PLAN-012's splitter was not promoted, so steps 3 and 5 re-ran on the final single-pass themes. Step 3: all four real-check comparisons still **FAIL** (legacy frozen 58.7% / 47.5%; 90d e-range fallback; outside-window flags 17 / 12 / 8 / 7 days); the Oct 16 widget replay passes on both datasets and artifacts. Step 5: 11 Shifting themes (5 on 90d, 6 on 6w), flagging 18% and 29% of scored theme-buckets; all 33 quotes verbatim. Inputs and `run.json` unchanged; `temporal.json` differs only in `seconds`. Review PASS WITH FIXES (wording only): every number, date and quote recomputed. Item 3 waits on the owner's sign-off (review page item 4, final list); the `real` export hazard is in §6 | `unwrap2-p013s7-sol-1`; `docs/records/2026-10-21-temporal-real-checks.md` and `-temporal-shifting-readout.md` (Step 7 sections) |
| 2026-10-21 | Owner question on item 3 | The owner asked for examples before signing off the Shifting list: `docs/records/2026-10-21-shifting-examples.md` puts each flagged theme's readout quotes beside its typical quotes from a week or more earlier. Asked again after PLAN-012 change 19 (R9), which may bring two-pass themes and a step 7 re-run | `docs/records/2026-10-21-owner-decisions.md` (R12) |
| 2026-10-21 | Owner report: off-topic Shifting quotes; quote floor | The owner found a lyrics insult quoted for an ads theme and DJ-artist requests for the AI DJ theme. Diagnosis: the quote rule picks a day's loosest members, because each pulls today's centre toward itself. A secondary cause is the round-0 borders moving under R3/R6: embeddings are identical and overall purity is 0.551 → 0.545. Fix: quotes only from members at or above the theme's 25th-percentile closeness, in the consolidation space, plus `day_blocks` / `loose_blocks` in the readout, API and both UIs. Flags, labels, groups and themes are byte-identical after an offline re-run of both Spotify datasets. All 11 flags still have quotes. The examples page was regenerated. Opus review: PASS with minors. The minors were fixed: a caution line when half or more of the day is loose, neutral wording, the space read from `themes_meta.json`, flags kept on a space failure, a `ThemeDrift` validator, and tests. GitNexus impact: `_quotes` and `build_readout` HIGH (temporal stage path; the only callers are `load_readout` → `run_stage`); `load_readout` and `ThemeDrift` LOW | `docs/records/2026-10-21-shifting-quote-regression.md`; `docs/records/2026-10-21-shifting-examples.md` |
| 2026-10-22 | Change 14, tightened Shifting rule (Astra) + Opus review | `loo_support_n5_p2_s0.5`: a p ≥ 0.5 bucket counts only if at least half its blocks keep positive leave-one-out support (n ≥ 5, two consecutive qualifying buckets). Gate weights, θ, k and model SHA unchanged; `LEGACY_RULE` reproduces the old flags. Benchmark gains small-n contamination and small-n shift types; 24 candidates frozen before scoring, selected on validation seeds. **Held-out seed 2: E10 PASS** (full recall 10/10, blip FPR 0/10, F1 0.458 vs EMA 0.446; contamination 0/50, small-n shift 50/50), but partial-drift recall 0/10 and the validation margin over EMA is thin (0.0019). Real diagnostic on pre-purity themes: flagged theme-buckets 201 → 16 (90d) and 117 → 10 (6w); none of the 11 latest flags survive, including the two read as plausibly real, which are minority sub-issues. Review PASS with minors (duplicate default removed, deployed-default test added, limitations disclosed). Isolated suite 1400 passed | `docs/records/2026-10-22-eval-e10-tightening.md`; `unwrap2-p013c14-astra-1`; code `82e01a7` |
| 2026-10-22 | Shifting readout after purity and change 14 (orchestrator) | The temporal stage re-ran inside the purity pass with `loo_support_n5_p2_s0.5`. Flagged theme-days: `spotify_90d` 201/1,100 → 9/1,050, `spotify_6w` 117/408 → 15/380; Shifting themes 5 → 1 and 6 → 1. The one remaining flag per dataset is the same praise theme on 2026-10-13, and reads as a false flag. The two flags judged real on 2026-10-21 no longer fire: the AI complaint was a 3-of-7 minority (the disclosed limit), and the podcast theme's p fell to 0.44. Owner item 4 is asked again with options (a) sign off, (b) a minority-cohesion change, (c) revert | `docs/records/2026-10-22-shifting-after-purity.md` |
| 2026-10-22 | Owner decision R21; closed | The owner signed off the Shifting themes after the purity pass and change 14 (option a): one Shifting theme per dataset, which reads as a false flag (reworded praise), and neither of the two cases judged real on 2026-10-21 still fires; the minority-shift limit is recorded. §8 item 3 ticked. **Every §8 item is checked, so the plan is archived as COMPLETED.** Left open, as recorded: minority shifts and partial drift are not flagged; real data has no drift ground truth | `docs/records/2026-10-21-owner-decisions.md` (fifth batch) |
