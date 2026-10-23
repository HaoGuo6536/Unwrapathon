# E11 Part A development — protocol frozen; STOP on sparse daily profiling

## Status and scope

STOP, not a completed candidate comparison or a selection. PLAN-016 Part A cannot
finish with the existing profiler on all three required development datasets.
`fit_profile` raises `ValueError: no themes have enough counts to estimate dispersion`
on `steam_1145360` (Hades). The task expressly requires stopping when measurement
needs a repository code change. No estimator, profile, dataset or threshold was
substituted; no repository code was edited.

These are development numbers only. E11 is scored only on the two confirmatory
datasets, Monster Hunter Wilds and YouTube, and includes the owner's topic review.
Neither confirmatory dataset was read, pulled, built or scored.

Run folder (RUN throughout this record):
`C:/Users/Hao Guo/.claude/delegations/unwrap2-p016a-astra-1/`.

Measured HEAD: `a2b226b45e74e92c07220fb4604448da73144fe0`.
Environment: Windows 11, Python 3.13.7, NumPy 2.5.4, SciPy 1.18.1; existing `.venv`.
One measurement process, numerical-library threads limited to one. No network,
model downloads, paid calls, delegation, commits or pushes.

## Frozen protocol and script hashes

Protocol: `RUN/protocol.json`.
SHA-256: `8ec6fa0593d295b5b212d4105feeb26ba32f56c0ce7aa1051e986683bf2ce714`.
Receipt: `RUN/protocol.sha256.json`.
Freeze time: `2026-10-23T07:10:45.275525+00:00`.

Six artificial-fixture checks passed first, at
`2026-10-23T07:10:33.060973+00:00`, recorded in `synthetic_checks.json`:

1. Exact-alpha EMA recurrence versus the independent `run_ema`, and literal flags.
2. Adaptive bucket boundaries and the use-seven-days-if-neither-qualifies rule.
3. Average-tie Spearman and fail-closed undefined correlation.
4. Weekly count conservation, partial tail, traffic-weighted rates, persistence
   relabelling, and blip handling.
5. Existing E3 timely-event/blip metrics and micro-pooled F1.
6. Existing daily profile/generator contract on artificial dense counts.

The artificial fixtures are not candidate results. No development candidate or
held-out seed-2 panel was scored before the freeze.

| Script | Role | SHA-256 |
|---|---|---|
| `RUN/measure_part_a.py` | Sole executed measurement/training/scoring driver; synthetic checks, freeze, sanity, pilot, stop and audit | `e781f41c7825ef91fab02bffca3f533f75dcf1ae90c79db9ba364c0763406f47` |
| `scripts/train_gate.py` | Read-only training specification; not invoked as a CLI | `52448184018f5300b3e9f017f97538478779324c28b3b83329926662ae3561db` |

`protocol.json` additionally pins the temporal source modules, supporting
config/contracts/I/O/countability modules, the plan/spec, and all 13 authorized
input files: four files per development dataset plus the deployed gate artifact.
The measurement script was not edited after the checks/freeze. The saved pilot's
artifact hash was verified after execution.

The protocol includes verbatim Part A candidate, bucket, bar, reported-measure
and selection-rule text from the approved plan; the selection text was checked
programmatically as an exact substring of the plan. Operational definitions are
frozen alongside it:

- Median top-level share is exactly “the median over top-level themes of distinct
  countable records ÷ all countable records”. `is_countable` excludes near-duplicates;
  membership is deduplicated per theme, and unassigned records remain in the denominator.
- Adaptive expected count is that share times median daily `N` times bucket days.
  Real daily/week grids use `bucketise`, including its Monday weekly alignment and
  partial edge buckets. Seven days is used even if neither grain reaches five.
- A1 uses `w=0`, no head and `b=log((1-alpha)/alpha)`, with
  `alpha=Settings.ema_alpha=0.12`, rather than approximating alpha by `1-sigmoid(2)`.
- A2 uses the current `fit_profile` daily path and current trainer functions, not
  the historical archived optimizer. The CLI's three methods are fitted in order:
  literal gate, EMA+head, gate+head; `maxiter=1500`, train seed 1, fixed head threshold
  0.5, other `train_panels` defaults. The gate+head is the candidate, not a
  held-out-selected control. There is no `--experiment` threshold calibration.
- A3 uses the existing stage's actual diagnostic triggers over all theme rows:
  frozen fraction >0.50 or a nonempty `_range_check(...)["fallback_features"]`.
  It switches the whole dataset rollout to A1 and keeps that decision on synthetic
  data. T2 still reports the any-feature union fraction, as specified.
- T1 uses top-level theme-buckets; the historical sanity/stage frozen statistic
  includes children. T2 uses the stage's all-theme-bucket any-feature fraction.
- T3 uses each root's latest `s`, not rank or displayed normalized strength, against
  distinct-record share in `(latest_countable_timestamp - 28 days, latest_countable_timestamp]`.
  Spearman uses averaged tied ranks. Undefined correlation fails.
- T4 uses seed-2 daily series from the dataset's daily profile. For a seven-day rule,
  it sums daily counts/traffic in consecutive chunks, keeping the last partial chunk,
  computes traffic-weighted base/rate shares, and calls `persistent_labels` at weekly
  grain. Original blips map to their containing week even if diluted below 2x;
  persistent injections are relabelled as weekly high runs, with a one-week high run
  becoming a blip and no high run contributing no weekly event. The exact convention
  and fixture checks are in the frozen script/protocol.
- E3's F1 is the existing `train.event_metrics` `bucket_f1`, a micro bucket F1, despite
  the plan's “event F1” shorthand. Blip FPR and observed-eligible timely recall/delay
  use that same existing function. A1 is evaluated on the identical panel/grain.
- Empty FPR denominators or undefined correlation do not pass. No incomplete table
  may be used to select a candidate. A0 is never selectable.

## A0 daily sanity — PASS on all three datasets

Rebuilt counts in memory from the authorized `records.jsonl`, `themes.jsonl` and
`dataset.json`, then called `detect` and `_range_check` with the deployed artifact.
No `run_stage` or pipeline command was called, even in non-writing mode.

Counts/grid and deployed parameters matched the stored `temporal.json`; saved
`x`, `a`, `s`, `e` and scalar diagnostics matched at absolute tolerance `1e-12`.
Reported percentages use the original stage denominators, not T1's root-only
scope. Every requested rounded target matched the frozen rounding tolerance.

| Dataset | Frozen measured / target | Range measured / target | n ≥ 5 measured / target | Median traffic measured / target | Match |
|---|---|---|---|---|---|
| `spotify_6w` | 45.00314268% / 45% | 9.11376493% / 9.1% | 69.03304774% / 69% | 384 / 384 | PASS |
| `spotify_90d` | 52.02380952% / 52% | 5.95238095% / 6.0% | 72.92397661% / 73% | 409 / 409 | PASS |
| `steam_1145360` | 70.44082126% / 70.4% | 100% / 100% | 0.33733133% / 0.34% | 14 / 14 | PASS |

Absolute tolerances, in percentage points: Spotify frozen/n≥5 ±0.5, Spotify
range ±0.05; Hades frozen ±0.05, range exact, n≥5 ±0.005. Traffic matches exactly.
Stored-input comparison is separate and considerably tighter than rounding.
Full per-feature ranges and checks are in `sanity.json` and `measurement.log`.

Population sizes (top-level / all themes; daily buckets): Spotify 6w 19/37;43,
Spotify 90d 19/28;90, Hades 29/36;92.

Important diagnostic distinction: Spotify 90d has an any-feature union range
fraction of 5.95238095%, but no individual feature exceeds the existing stage's
5% logging cutoff (`fallback_features=[]`). Its existing frozen-memory diagnostic
still exceeds 50%. Thus “range >5%” in T2 and the actual range FALLBACK are not
identical predicates. The protocol exposes this distinction instead of changing
stage behavior silently. A successor should retain or explicitly approve its
interpretation before scoring.

## Adaptive-rule inputs and daily profiles

These are unlabelled prerequisite calculations, not candidate scores.

| Dataset | Countable records | Median top-level share | Expected daily count at median share | Adaptive days |
|---|---:|---:|---:|---:|
| `spotify_6w` | 17,565 | 0.03313407344 | 12.72348420 | 1 |
| `spotify_90d` | 37,125 | 0.04177777778 | 17.08711111 | 1 |
| `steam_1145360` | 1,308 | 0.01376146789 | 0.19266055 | 7 |

Hades still expects only 1.34862385 records per week at its median theme share;
seven days is the specified fallback, not evidence that the Emerging guard is met.

Completed daily profile content hashes:

- Spotify 6w: `2d0a96a2fc38c2f40a183fdf983a5a85d2327aaa9db83cbc95ac5652ac4c17a4`.
- Spotify 90d: `85742556d7cecb38f9170661b5fe348641a6f12b3b24cb21d622a931573d8ddb`.
- Hades: no valid profile produced; no replacement fabricated.

Profiles and their exact bucket-rule inputs are under `RUN/profiles/`.

## A2 pilot, budget and terminal blocker

Only `spotify_6w`/daily was trained, as the required first timing pilot. All three
CLI-method fits converged on train seed 1 at `maxiter=1500`; no seed-2 evaluation
followed. The deployed candidate would be its gate+head, not the literal control.

| Fit | Initial loss | Final loss | Iterations | Function evaluations | CPU seconds |
|---|---:|---:|---:|---:|---:|
| literal gate | 0.4390537992223008 | 0.4233936340106077 | 14 | 120 | 0.031250 |
| EMA+head | 0.6931471805599453 | 0.4094807818276036 | 19 | 147 | 0.046875 |
| gate+head | 0.6931471805599453 | 0.32325076757980487 | 37 | 468 | 0.203125 |

Pilot total: 0.281250 CPU seconds, 0.27918010 wall seconds.
Artifact: `RUN/artifacts/spotify_6w/daily.json`.
Artifact SHA-256: `cdb11e707be65b9d108696802631fb9c5564eb1dc0e571f3b9fe1ef0a337bf54`.
Its gate+head has near-zero input weights, as recorded by the trainer; this is
not evidence for an adaptive-gating improvement without held-out scoring.

The frozen conservative shape projection treats all six fits as daily, including
adaptive ones, and adds elapsed CPU plus a 60-second reserve. Projected total:
64.78245347 CPU seconds, below the 7,200-second cap. Full arithmetic and pilot
losses are preserved in `training_budget_projection.json`.

The next prerequisite failed at `2026-10-23T07:10:47.114554+00:00`:

- `measure_part_a.py:452` called `fit_profile` on the read-only Hades directory.
- `src/unwrapathon/temporal/profile.py:173` constructs Poisson-floor panels for
  the fitted daily rank-share curve.
- `_dispersion` at `profile.py:96–99` requires at least one theme whose median
  local expected count is ≥5. The encountered panel has none, and raises
  `ValueError: no themes have enough counts to estimate dispersion`.
- The failure occurs during a Poisson-floor diagnostic, before completing the
  daily profile and before the subsequent real-count dispersion return.

`STOP.json` retains the full traceback, phase, dataset, pilot hashes, CPU time,
zero completed score rows, and `selected: null`. The generation stopped; it was
not resumed or rerun. No held-out seed-2 panel was generated. Fitting a weekly
profile instead would violate the requested daily-profile protocol; forcing
Poisson dispersion zero would introduce an unapproved estimator assumption.

## Full candidate result-status table

N = NOT SCORED after the prerequisite STOP, not FAIL and not PASS. These cells
must not be interpreted as numerical zero. The A0 sanity diagnostics above are
not substituted for root-only T1 or a complete T1–T4 result. There are no completed
candidate rows; the table makes every missing evaluation explicit.

| Combination | Dataset | T1 | T2 | T3 | T4 | Status |
|---|---|---|---|---|---|---|
| A0 daily | spotify_6w | N | N | N | N | STOP |
| A0 daily | spotify_90d | N | N | N | N | STOP |
| A0 daily | steam_1145360 | N | N | N | N | STOP |
| A0 adaptive | spotify_6w | N | N | N | N | STOP |
| A0 adaptive | spotify_90d | N | N | N | N | STOP |
| A0 adaptive | steam_1145360 | N | N | N | N | STOP |
| A1 daily | spotify_6w | N | N | N | N | STOP |
| A1 daily | spotify_90d | N | N | N | N | STOP |
| A1 daily | steam_1145360 | N | N | N | N | STOP |
| A1 adaptive | spotify_6w | N | N | N | N | STOP |
| A1 adaptive | spotify_90d | N | N | N | N | STOP |
| A1 adaptive | steam_1145360 | N | N | N | N | STOP |
| A2 daily | spotify_6w | N | N | N | N | Pilot trained only |
| A2 daily | spotify_90d | N | N | N | N | STOP |
| A2 daily | steam_1145360 | N | N | N | N | Daily profile blocked |
| A2 adaptive | spotify_6w | N | N | N | N | STOP |
| A2 adaptive | spotify_90d | N | N | N | N | STOP |
| A2 adaptive | steam_1145360 | N | N | N | N | Daily profile blocked |
| A3 daily | spotify_6w | N | N | N | N | STOP |
| A3 daily | spotify_90d | N | N | N | N | STOP |
| A3 daily | steam_1145360 | N | N | N | N | STOP |
| A3 adaptive | spotify_6w | N | N | N | N | STOP |
| A3 adaptive | spotify_90d | N | N | N | N | STOP |
| A3 adaptive | steam_1145360 | N | N | N | N | STOP |

T4 on Hades requires its own daily profile for every candidate, not just A2.
Consequently eliminating A2 alone would not make the remaining comparison valid.

## Reported-only measures

The daily count-based eligibility for a defined Shifting centroid is available
from the sanity check: 69.03304774%, 72.92397661%, 0.33733133%, respectively for
Spotify 6w, Spotify 90d and Hades. This is the `n≥5` share, not verification of
actual centroid vectors or semantic drift; no embedding/drift artifacts were read.

Guard-eligible two-consecutive-bucket shares, synthetic observed-eligible recall,
conditional mean/max delay, and synthetic denominators were not measured after
the STOP. They remain unscored, not zero or a vacuous pass. Adaptive weekly
reported-only measures were likewise not evaluated.

## Selection and required next changes

Selected combination: NONE. The selection rule was not applied to an incomplete
table. Rule 5's “nothing passes everywhere” is not permission to treat an
unexecutable protocol or unscored bars as observed failures.

Step 3's deployment changes cannot be specified from a selection because no
selection exists. Do not change the deployed gate, bucket policy or UI on the
basis of this run.

The prerequisite repair needs separate owner/orchestrator authorization:

1. `src/unwrapathon/temporal/profile.py` (`_dispersion`, `fit_profile`): define a
   general, label-free sparse-count dispersion/Poisson-floor policy, including how
   uncertainty or insufficient support is represented. It must work on a daily
   profile without a Hades-specific constant. Do not silently set dispersion to
   zero or borrow another dataset's fitted profile.
2. `tests/test_temporal.py`: add sparse daily-profile and Poisson-floor cases,
   retaining dense-profile, hash and generator regression checks.
3. Freeze an explicitly approved successor protocol and script hashes before
   restarting the comparison. Preserve this failed generation. Clarify the
   stage's per-feature range trigger versus T2's any-feature union as needed.

Only after a complete development selection should PLAN-016 step 3 consider
`temporal/stage.py`, `scripts/build_dataset.py` if A2 wins, and bucket/UI handling
if adaptive wins, with the prescribed impact checks and shared-checkout sequencing.
Those are conditional plan paths, not implementation instructions justified by
this incomplete experiment.

## CPU time, verification and limitations

Measured scientific compute:

- Artificial checks: 0.015625 CPU seconds.
- Sanity + profiling + pilot + STOP handling: 1.046875 CPU seconds,
  1.119749 wall seconds.
- Combined measured compute: 1.062500 CPU seconds. This excludes interpreter
  imports/startup, protocol serialization/hash I/O, audit, lint and agent/tool time;
  it is not claimed as a host-wide or entire-session CPU measurement.
- Pilot and its projection are within budget. Runtime was not the stop reason.

Verification:

- `measure_part_a.py audit` passed: frozen protocol/script/source hashes and all
  13 authorized input hashes unchanged (`audit.json`, `audit.log`).
- Pilot artifact SHA-256 and exact selection-rule text rechecked successfully.
- `.venv/Scripts/python -m ruff check --no-cache src scripts tests`: all checks
  passed (`ruff_repo.txt`).
- `.venv/Scripts/python -m ruff check --no-cache RUN/measure_part_a.py`: all checks
  passed (`ruff_run.txt`).
- No full pytest/UI build was run: this is a stopped measurement task without
  repository implementation changes, not PLAN-016 step 3 verification.
- Python bytecode writes were disabled and `UNWRAPATHON_DATA_DIR` pointed inside
  RUN as a guard. No `.env`, credentials, Gemini pilot cache or unauthorized
  dataset was read. No `sys.path`/`PYTHONPATH` script modification or UT-DOM import.
- Only this new record was written in the repository. Existing shared-checkout
  changes were left untouched; the final handoff includes complete git status
  and diff-stat output, not a claim that the checkout is otherwise clean.

Deviations/incompleteness:

- The 24-row comparison, remaining A2 fits, reported-only measures and selection
  were not completed because the unchanged profiler cannot execute the required
  Hades daily-profile path. This is the task's mandated code-change STOP.
- The protocol was hashed before measurement but not committed: commits were
  expressly prohibited for this worker. Therefore PLAN-016 §5's commit-before-
  scoring provenance requirement is not fulfilled here. No held-out scoring began.
- This worker froze Part A only. B1's form and confirmatory-title/call-budget
  coordination remain the orchestrator's responsibility, not completed step-1
  work claimed by this record.
- The prospective scoring/selection code paths were not reached. The artificial
  checks validate key helpers, not the entire unexecuted comparison.
- A successor must review weekly relabelling, bucket-preference tie handling and
  range-trigger definitions before use. No result in this stopped generation
  validates those unexercised choices.
- One train seed and one planned held-out seed are development probes, not
  statistical confirmation. No conclusion about candidate superiority is supported.

## Independent review
