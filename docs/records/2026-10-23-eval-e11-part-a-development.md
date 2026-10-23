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

## Attempt 2 (after the profiler fix)

### Outcome and new stop

All 24 frozen combination/dataset rows, six A2 fits and eight reported-only
sensitivity rows completed. The unchanged selection rule mechanically chooses
A1/daily, with 11/12 individual bars, not an all-dataset pass. No deployment or
repository code change was made.

Post-score evidence inspection found another repository defect and triggers the
task's code-change STOP: Hades' sparse rank curve has 22 zero-rate themes out of
29. `temporal/synthetic.py::persistent_labels` marks zero rate against zero base
as high (`0 >= 2*0`), hence positive throughout those rows. The daily deciding
panel contains 1,980 such labels out of 2,047 positives; the weekly panel contains
286 out of 297. No reviews occur in these synthetic cells. The injection event
list also retains events on zero-rate themes. This distorts T4 F1/training and
its blip/recall denominators, rather than measuring genuine persistent spikes.

The numerical tables and literal selection are preserved, but the selection is
NOT endorsed for step 3 pending an authorized generator repair/successor. No
labels, event lists, profiles, thresholds or frozen results were patched,
filtered or rescored after discovery. `post_score_validation.json` records this
semantic-validation STOP; `audit.json` records numerical reproducibility only.

These remain development numbers. E11 is scored only on the confirmatory
datasets and the owner's B1 review. Neither confirmatory dataset was read,
pulled, built or scored. All attempt-1 text/evidence above remains historical;
this section does not overwrite that stopped generation.

### Successor protocol and provenance

Attempt-2 RUN: `C:/Users/Hao Guo/.claude/delegations/unwrap2-p016a-astra-2/`.
Measured HEAD: `6fbeb9ea905b4948dade5dbf426b47eb64810a74`.
Successor protocol SHA-256: `d07d5e774170af60f2415e615e5c4d728667987101de18bdd66b9a9a96f87c96`.
Predecessor SHA-256 verified: `8ec6fa0593d295b5b212d4105feeb26ba32f56c0ce7aa1051e986683bf2ce714`.
Freeze time: `2026-10-23T07:35:40.965673+00:00`.

Every predecessor JSON field/value was copied exactly and asserted equal.
Only `predecessor_sha256`, `code_reference` (b618119) and
`deviation_1_sensitivity` were added. Thus inherited timestamps, environment and
source hashes still identify attempt 1; current execution metadata is separately
pinned in `provenance.json` by `protocol.sha256.json`, not silently substituted.
The only changed measured repository source since attempt 1 is `profile.py`;
its normalized text equals commit `b618119362837348b6423c46912af32772b048db`.
All 13 authorized input hashes are unchanged. The plan's candidate/bucket/bar/
selection text still matches verbatim.

The copied `measure_part_a.py` is byte-for-byte unchanged. `attempt2.py` imports
it by file location and reuses its sanity, fitting, weekly aggregation, row
scoring and selection helpers. Its new orchestration adds exact predecessor
comparisons, separate successor provenance and reported-only sensitivity; it
changes no deciding definition. Six inherited artificial checks and two
successor checks passed before the freeze. The initial lint found one unused
import, removed before checks/freeze; the failed lint log is retained.

| Script | Role | SHA-256 |
|---|---|---|
| attempt2.py | successor driver / verification | d8a0ee99d94869df2e41f9f1fb7c18645af8178a926895b401e62ba729001073 |
| measure_part_a.py | unchanged predecessor helper | e781f41c7825ef91fab02bffca3f533f75dcf1ae90c79db9ba364c0763406f47 |
| scripts/train_gate.py | read-only CLI-method specification | 52448184018f5300b3e9f017f97538478779324c28b3b83329926662ae3561db |
| post_score/report.py | post-score saved-evidence inspection/report only; hashed before execution | d137e1d2fce925d344a68389f1298f91907438a0c8a79d9c7d097602e2b26104 |

The post-score script was authored only for verification/reporting after scoring;
it does not fit, generate new panels or change/re-score candidates. Its hash and
saved-panel hashes are retained in `post_score_validation.json`. Earlier ad-hoc
saved-output inspection is transcribed by this script, not a new candidate run.

### Sanity and profiles — exact parity

A0's entire `sanity.json` equals attempt 1 field by field, including feature
ranges, not just rounded headline percentages. Stored grids/counts/params match;
`x/a/s/e` and stored scalar diagnostics retain the inherited 1e-12 tolerance.
The original rounded targets pass their unchanged tolerances.

| Dataset | Frozen % | Range % | n >= 5 % | Median N/day | Attempt-1 match |
|---|---|---|---|---|---|
| spotify_6w | 45.00314268 | 9.11376493 | 69.03304774 | 384 | EXACT |
| spotify_90d | 52.02380952 | 5.95238095 | 72.92397661 | 409 | EXACT |
| steam_1145360 | 70.44082126 | 100.00000000 | 0.33733133 | 14 | EXACT |

`profile_parity.json` confirms exact equality of every serialized field and
every dataclass field in both completed Spotify profiles, including the
`dispersion_estimated=True` default and unchanged content hashes:

- spotify_6w: `2d0a96a2fc38c2f40a183fdf983a5a85d2327aaa9db83cbc95ac5652ac4c17a4`.
- spotify_90d: `85742556d7cecb38f9170661b5fe348641a6f12b3b24cb21d622a931573d8ddb`.
- Hades now completes: `65059fa039423dd01ebe8947222dc9e94b727f723f5456c30f783639771bb5e3`,
  dispersion=0, dispersion_estimated=False, both Poisson-floor values=0.

Adaptive days remain 1/1/7 for Spotify 6w/90d/Hades. Hades' expected count at
median share is only 0.19266055/day or 1.34862385/week; seven days is the frozen
fallback, not proof that the count guard is usable. Real Hades has 92 daily or
14 Monday-aligned weekly buckets; its profile generates 90 days or 13 chunks.

### Full frozen results: combination x dataset x T1-T4

These are the uncorrected frozen outputs, including the Hades benchmark defect.
T1/T2 are percentages, T3 is Spearman rho. T4 lists blip FPR, bucket F1 (the
existing E3 metric), and same-panel A1 F1. PASS/FAIL use unrounded values.
T2 n/a passes by protocol because A1 has no learned range. T1 uses roots only,
while the A0 sanity frozen statistic includes children, so those values differ.

| Combination | Dataset | Days | T1 frozen % | T2 range % | T3 rho | T4 FPR / F1 / A1 F1 |
|---|---|---|---|---|---|---|
| A0 daily | spotify_6w | 1 | 51.774786 FAIL | 9.113765 FAIL | 0.864912 PASS | 0.200000 / 0.440367 / 0.195652 FAIL |
| A0 daily | spotify_90d | 1 | 58.421053 FAIL | 5.952381 FAIL | 0.703818 FAIL | 0.000000 / 0.780488 / 0.273973 PASS |
| A0 daily | steam_1145360 | 1 | 68.590705 FAIL | 100.000000 FAIL | 0.113092 FAIL | 0.000000 / 0.024096 / 0.000976 PASS |
| A0 adaptive | spotify_6w | 1 | 51.774786 FAIL | 9.113765 FAIL | 0.864912 PASS | 0.200000 / 0.440367 / 0.195652 FAIL |
| A0 adaptive | spotify_90d | 1 | 58.421053 FAIL | 5.952381 FAIL | 0.703818 FAIL | 0.000000 / 0.780488 / 0.273973 PASS |
| A0 adaptive | steam_1145360 | 7 | 63.300493 FAIL | 100.000000 FAIL | 0.265036 FAIL | 0.000000 / 0.039604 / 0.033113 PASS |
| A1 daily | spotify_6w | 1 | 0.000000 PASS | n/a PASS | 0.935088 PASS | 0.000000 / 0.195652 / 0.195652 PASS |
| A1 daily | spotify_90d | 1 | 0.000000 PASS | n/a PASS | 0.908293 PASS | 0.200000 / 0.273973 / 0.273973 FAIL |
| A1 daily | steam_1145360 | 1 | 0.000000 PASS | n/a PASS | 0.817381 PASS | 0.000000 / 0.000976 / 0.000976 PASS |
| A1 adaptive | spotify_6w | 1 | 0.000000 PASS | n/a PASS | 0.935088 PASS | 0.000000 / 0.195652 / 0.195652 PASS |
| A1 adaptive | spotify_90d | 1 | 0.000000 PASS | n/a PASS | 0.908293 PASS | 0.200000 / 0.273973 / 0.273973 FAIL |
| A1 adaptive | steam_1145360 | 7 | 0.000000 PASS | n/a PASS | 0.766155 FAIL | 0.000000 / 0.033113 / 0.033113 PASS |
| A2 daily | spotify_6w | 1 | 0.000000 PASS | 0.062854 PASS | 0.910526 PASS | 0.400000 / 0.451613 / 0.195652 FAIL |
| A2 daily | spotify_90d | 1 | 0.000000 PASS | 1.150794 PASS | 0.888986 PASS | 0.200000 / 0.834008 / 0.273973 FAIL |
| A2 daily | steam_1145360 | 1 | 0.000000 PASS | 0.935990 PASS | 0.914883 PASS | 0.000000 / 0.000000 / 0.000976 FAIL |
| A2 adaptive | spotify_6w | 1 | 0.000000 PASS | 0.062854 PASS | 0.910526 PASS | 0.400000 / 0.451613 / 0.195652 FAIL |
| A2 adaptive | spotify_90d | 1 | 0.000000 PASS | 1.150794 PASS | 0.888986 PASS | 0.200000 / 0.834008 / 0.273973 FAIL |
| A2 adaptive | steam_1145360 | 7 | 0.000000 PASS | 33.333333 FAIL | 0.890878 PASS | 0.000000 / 0.000000 / 0.033113 FAIL |
| A3 daily | spotify_6w | 1 | 0.000000 PASS | n/a PASS | 0.935088 PASS | 0.000000 / 0.195652 / 0.195652 PASS |
| A3 daily | spotify_90d | 1 | 0.000000 PASS | n/a PASS | 0.908293 PASS | 0.200000 / 0.273973 / 0.273973 FAIL |
| A3 daily | steam_1145360 | 1 | 0.000000 PASS | n/a PASS | 0.817381 PASS | 0.000000 / 0.000976 / 0.000976 PASS |
| A3 adaptive | spotify_6w | 1 | 0.000000 PASS | n/a PASS | 0.935088 PASS | 0.000000 / 0.195652 / 0.195652 PASS |
| A3 adaptive | spotify_90d | 1 | 0.000000 PASS | n/a PASS | 0.908293 PASS | 0.200000 / 0.273973 / 0.273973 FAIL |
| A3 adaptive | steam_1145360 | 7 | 0.000000 PASS | n/a PASS | 0.766155 FAIL | 0.000000 / 0.033113 / 0.033113 PASS |

A3 switches to A1 on every dataset/rule. Spotify 6w trips the per-feature range
check; Spotify 90d trips the all-theme frozen check despite no individual range
feature exceeding 5%; Hades trips both. `branches/` preserves exact diagnostics.
T2 continues to use the any-feature union, not the A3 per-feature trigger.

### Deviation 1 sensitivity — reported only

Only Hades is eligible. Used exactly
`dataclasses.replace(profile, dispersion=0.5, dispersion_estimated=True)`.
Same fitted artifacts, fixed A3 branches, seed 2, weekly aggregation and metric
code; no sensitivity training. A1 comparators use the sensitivity panel itself.
No sensitivity result enters deciding pass counts or selection. Zero-rate labels
remain defective under both dispersions; this check cannot repair that issue.

| Combination (Hades) | Deciding FPR / F1 | Sensitivity FPR / F1 | Sensitivity A1 F1 | Sensitivity T4 |
|---|---|---|---|---|
| A0 daily | 0.000000 / 0.024096 | 0.000000 / 0.012573 | 0.004861 | PASS |
| A0 adaptive | 0.000000 / 0.039604 | 0.000000 / 0.038339 | 0.032680 | PASS |
| A1 daily | 0.000000 / 0.000976 | 0.000000 / 0.004861 | 0.004861 | PASS |
| A1 adaptive | 0.000000 / 0.033113 | 0.000000 / 0.032680 | 0.032680 | PASS |
| A2 daily | 0.000000 / 0.000000 | 0.000000 / 0.000000 | 0.004861 | FAIL |
| A2 adaptive | 0.000000 / 0.000000 | 0.000000 / 0.000000 | 0.032680 | FAIL |
| A3 daily | 0.000000 / 0.000976 | 0.000000 / 0.004861 | 0.004861 | PASS |
| A3 adaptive | 0.000000 / 0.033113 | 0.000000 / 0.032680 | 0.032680 | PASS |

Sensitivity observed-eligible recall is undefined on daily Hades (zero eligible
events), not zero or a vacuous pass. Weekly has four eligible events: A0/A1/A3
hit three (recall .75; conditional mean delay 2/3, max 1 week); A2 hits none
(recall 0; delay undefined). All metrics and denominators are in `sensitivity.json`.

### Reported-only measures

Real measures are top-level theme-bucket shares and independent of candidate.
Guard eligibility requires n>=5 on current and previous buckets, including the
unqualified initial bucket in the denominator. Shifting is count eligibility
only (n>=5); no centroid vectors or drift models were read or asserted valid.

| Dataset | Rule | Guard-eligible % | Shifting-defined eligibility % |
|---|---|---|---|
| spotify_6w | daily | 61.689106 | 69.033048 |
| spotify_90d | daily | 65.672515 | 72.923977 |
| steam_1145360 | daily | 0.000000 | 0.337331 |
| spotify_6w | adaptive | 61.689106 | 69.033048 |
| spotify_90d | adaptive | 65.672515 | 72.923977 |
| steam_1145360 | adaptive | 7.881773 | 14.285714 |

Synthetic recall is timely observed-count eligibility. Delays are conditional
on timely hits, in the selected bucket units; missing delays remain n/a.
Spotify daily/adaptive results are identical and shown once as `both` below.
Expected-count and all-event recalls are retained as hit/denominator fractions.
Hades denominators inherit the zero-rate event-list issue noted above.

| Candidate | Dataset | Rule | Observed hits / eligible (recall) | Mean / max delay | Expected hits / eligible | All hits / events |
|---|---|---|---|---|---|---|
| A0 | spotify_6w | both | 4/7 (0.571429) | 0.750000 / 1 | 4/9 | 4/10 |
| A0 | spotify_90d | both | 8/9 (0.888889) | 0.750000 / 1 | 8/10 | 8/10 |
| A0 | steam_1145360 | daily | 1/1 (1.000000) | 1.000000 / 1 | 1/1 | 1/15 |
| A0 | steam_1145360 | adaptive | 3/4 (0.750000) | 0.666667 / 1 | 3/4 | 3/15 |
| A1 | spotify_6w | both | 3/7 (0.428571) | 1.000000 / 1 | 3/9 | 4/10 |
| A1 | spotify_90d | both | 6/9 (0.666667) | 0.833333 / 1 | 6/10 | 6/10 |
| A1 | steam_1145360 | daily | 1/1 (1.000000) | 1.000000 / 1 | 1/1 | 1/15 |
| A1 | steam_1145360 | adaptive | 3/4 (0.750000) | 0.666667 / 1 | 3/4 | 3/15 |
| A2 | spotify_6w | both | 5/7 (0.714286) | 0.800000 / 1 | 5/9 | 6/10 |
| A2 | spotify_90d | both | 9/9 (1.000000) | 0.555556 / 1 | 9/10 | 9/10 |
| A2 | steam_1145360 | daily | 0/1 (0.000000) | n/a / n/a | 0/1 | 0/15 |
| A2 | steam_1145360 | adaptive | 0/4 (0.000000) | n/a / n/a | 0/4 | 0/15 |
| A3 | spotify_6w | both | 3/7 (0.428571) | 1.000000 / 1 | 3/9 | 4/10 |
| A3 | spotify_90d | both | 6/9 (0.666667) | 0.833333 / 1 | 6/10 | 6/10 |
| A3 | steam_1145360 | daily | 1/1 (1.000000) | 1.000000 / 1 | 1/1 | 1/15 |
| A3 | steam_1145360 | adaptive | 3/4 (0.750000) | 0.666667 / 1 | 3/4 | 3/15 |

### Selection: literal rule outcome, not cleared for implementation

No combination passes all 12 individual bars. Therefore rule 5, not the
learned-gain/pooled-F1 branch, applies: most individual T1-T4 passes, ties to
the simpler candidate, then daily. A0 is baseline-only and never selectable.

| Combination | Passes / 12 | Strict F1 gain on every profile | Pooled F1 |
|---|---|---|---|
| A1 daily | 11/12 | False | 0.026235 |
| A1 adaptive | 10/12 | False | 0.125926 |
| A2 daily | 9/12 | False | 0.108354 |
| A2 adaptive | 8/12 | False | 0.392216 |
| A3 daily | 11/12 | False | 0.026235 |
| A3 adaptive | 10/12 | False | 0.125926 |

A1/daily and A3/daily tie at 11; A1 wins on simplicity. A3 reduces exactly to
A1 in every measured branch and cannot claim a learned gain. Adaptive A1/A3
lose Hades T3 (.766155 < .80), while daily passes (.817381). A2 fails T4 on all
three deciding profiles; weekly Hades additionally fails T2.

The mechanically selected A1/daily fails Spotify 90d T4: one false blip out of
five (FPR .20 > .10). Equal F1 to itself satisfies the comparator but cannot
cancel that FPR failure. No metric or threshold is relaxed. The aggregate FPR
or F1 is not a substitute for the per-dataset bars. The saved `results.json`
selection remains A1/daily; post-score validation puts step-3 endorsement on hold.

### A2 artifacts, losses and budget

Six separate deterministic fits, including separate identical-grain Spotify
fits, used train seed 1 and maxiter 1500. Each artifact contains the literal-gate
and EMA+head controls plus the deployed candidate gate+head; all 18 optimizer
fits report convergence. No seed-2 panel was generated until all fits finished.
Full parameters, iteration/evaluation counts, losses and per-method timings are
in `training.json` and the artifacts. File hashes include timings, so separate
artifacts need not have identical hashes when model parameters are identical.

| Dataset / rule | CPU seconds | Wall seconds | Artifact SHA-256 |
|---|---|---|---|
| spotify_6w / daily | 0.281250 | 0.272119 | 0f0b174f9e7c7c26612c167d404fee9c7c0e83c66e0bee3565887ef8039fedfa |
| spotify_6w / adaptive | 0.281250 | 0.275324 | 0e2b339c3dbd7b33f772f98c7a5bb9d985e179c31b466e2c246a1b921cc6f160 |
| spotify_90d / daily | 0.484375 | 0.480663 | 143a701b1e695a5bd921d695a93e4ef39dba9b186cf04581ceac50dba04fb364 |
| spotify_90d / adaptive | 0.484375 | 0.481368 | adc4dc1cf89f8bba15720893cf403a6839ac5d9990353ee1bb46da53cae20392 |
| steam_1145360 / daily | 0.375000 | 0.375254 | da7312fd58097f2b825b1a3bb7249912523ee912268e54a153f8d2d789caf112 |
| steam_1145360 / adaptive | 0.093750 | 0.094940 | 1a6d4186fec2eceabb6e930674485ed75747489d57390759c398b90da855bbb8 |

| Dataset / rule | Literal loss initial -> final | EMA+head loss initial -> final | Gate+head loss initial -> final |
|---|---|---|---|
| spotify_6w / daily | 0.439053799 -> 0.423393634 | 0.693147181 -> 0.409480782 | 0.693147181 -> 0.323250768 |
| spotify_6w / adaptive | 0.439053799 -> 0.423393634 | 0.693147181 -> 0.409480782 | 0.693147181 -> 0.323250768 |
| spotify_90d / daily | 0.385668122 -> 0.361286007 | 0.693147181 -> 0.364666312 | 0.693147181 -> 0.245529836 |
| spotify_90d / adaptive | 0.385668122 -> 0.361286007 | 0.693147181 -> 0.364666312 | 0.693147181 -> 0.245529836 |
| steam_1145360 / daily | 1.102192540 -> 1.086872940 | 0.693147181 -> 0.075325892 | 0.693147181 -> 0.067555487 |
| steam_1145360 / adaptive | 1.088863780 -> 1.083922719 | 0.693147181 -> 0.066507820 | 0.693147181 -> 0.064045497 |

### Step 3 and prerequisite required changes

STOP before any implementation or corrected benchmark. A separate authorized
repair is needed in `src/unwrapathon/temporal/synthetic.py`:

1. `persistent_labels` must not classify unchanged zero rate/base as a positive
   spike. Define the zero-base/positive-rate case explicitly rather than adding
   a dataset-specific floor or filtering Hades after seeing the scores.
2. `make_series`' event list must agree with actual nonzero spikes; it currently
   constructs injection events even on zero-rate theme rows. The weekly
   aggregation/relabel helper must be reviewed under that corrected contract.
3. Add `tests/test_temporal.py` regressions for sparse rank curves, zero-rate
   controls/injections, daily and weekly event/label consistency, and metric
   denominators. If the empirical profile should preserve rare nonzero themes
   rather than zeroing median ranks, that is a separate label-free policy decision
   in `profile.py`, not an unapproved tweak in this measurement.
4. Preserve this generation and approve/freeze a successor before any corrected
   training or scoring. No corrected scores were computed here.

Conditional on resolving this blocker and reaffirming A1/daily, the literal
selection would require `temporal/stage.py::_load_params` to choose exact plain
EMA (`w=0`, `b=log((1-alpha)/alpha)`, alpha=`Settings.ema_alpha=.12`, no head),
not the untrained b=2 approximation and not the global learned artifact. Keep
explicit legacy diagnostic loading; record the chosen policy/params in temporal
meta. Both `run_stage` theme states and `group_states` topic-union states must
use the same pinned policy; Emerging remains the literal score/count/persistence
rule, range is inapplicable, and Shifting is unchanged.

No per-dataset training in `scripts/build_dataset.py` and no adaptive bucket/UI
change would be needed for A1/daily. Add deployment/legacy-load, exact-EMA,
root/topic consistency and meta tests in `tests/test_temporal.py`; perform the
step-3 GitNexus impact checks, offline rebuilds and prescribed pytest/ruff/web
build verification only in the later authorized task. Preserve the observed
Spotify 90d T4 failure. Confirmatory settings and owner acceptance are not earned
by this incomplete semantic validation.

### CPU time, verification and limitations

- Artificial checks: 0.015625 CPU seconds;
  successor checks: 0.000000 at Windows timer resolution.
- Sanity + profiles + all training + deciding/sensitivity scoring:
  3.312500 CPU seconds, 3.537554 wall seconds.
- Scientific compute total: 3.328125 CPU seconds, including training's
  2.000000 CPU seconds (not added again).
- First A2 pilot: 0.281250 CPU seconds; frozen shape projection
  64.751203 seconds, below 7,200.
- Numerical saved-output audit: 0.093750 CPU seconds, separate.
  These exclude interpreter startup/imports, freeze I/O, lint and agent/tool time;
  they are not host-wide CPU measurements. One measurement process, one numerical
  thread; no parallel training. CPU budget was not the stop reason.

Verification completed:

- Exact predecessor protocol/copy hashes, unchanged inherited definitions,
  approved profiler source, all 13 input hashes, pre-score freeze order and
  source/script immutability passed. All six artifact hashes were rechecked.
- Saved-array audit reproduced T1, T3 (also SciPy Spearman), reported real shares,
  event metrics from saved flags/labels, sufficient counts, every bar verdict,
  same-panel A1 comparisons, sensitivity metrics and selection. T2 is the
  unchanged `_range_check` output retained with full per-feature values; no
  replacement range estimator was used. Numeric reproducibility is not semantic
  validity of the zero-rate benchmark.
- `ruff check --no-cache src scripts tests` and both frozen RUN scripts passed.
  Post-score report script is linted separately. No full pytest/UI build was run:
  this is stopped measurement/reporting, not step-3 implementation.
- No repository code or data writes, stage runner, .env/credential reads, Gemini
  pilot-cache reads, other dataset scoring, network, downloads, paid calls,
  delegation, commits or pushes. Bytecode writes disabled; data-root guard inside
  RUN. Only this appended record is this worker's repository edit.
- GitNexus `context fit_profile` returned a stale definition and zero callers;
  treated as UNKNOWN, with current source and ast-grep usages authoritative.
  No code symbol was edited and no index was rewritten.

Limits/deviations:

- Authorized Deviation 1 is applied exactly; dispersion .5 is sensitivity only,
  not an estimate. The new zero-rate generator defect is a post-score blocker,
  not a retrospectively authorized second deviation. Its evidence is preserved
  in `post_score_validation.json`; fixing it requires separate approval.
- Inherited interpretation choices remain unchanged: per-feature A3 trigger vs
  any-feature T2, root-only T1 vs all-theme sanity, micro-bucket F1, and synthetic
  week chunks vs Monday-aligned real weeks. No new exclusion or tie-break was added.
- One train seed/held-out seed, overlapping Spotify windows, tiny blip counts
  and Hades' almost unusable daily guard limit generalization. Hades daily has
  zero real guard-eligible theme-buckets; sensitivity has zero eligible events.
- Warm-up and partial buckets remain included. T3 on few sparse themes is noisy.
  Shifting eligibility is not a semantic-drift evaluation. Synthetic injections
  do not prove full real-distribution recovery, especially with zero median ranks.
- Protocol hashed before scoring but not committed, as this task prohibits
  commits. PLAN-016's commit-before-scoring requirement therefore remains unmet.
  B1/confirmatory title-budget coordination belongs to the orchestrator.
- No E11 confirmation, no all-bars pass, no approved step-3 deployment, and no
  independent review are claimed.

## Independent review
