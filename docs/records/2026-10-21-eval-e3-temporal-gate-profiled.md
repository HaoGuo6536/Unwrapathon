# E3 — profiled temporal gate (2026-10-21)

## Design (fixed before scoring)

Second attempt, based on 4caefef plus uncommitted changes. This section is written
before generating or scoring any panel in the new held-out split.

- Training panels: seeds 100–163 inclusive. Validation panels: seeds 3–42 inclusive.
  Historical seeds 1/2 and review seeds 3–42 are not held out. No new held-out seed
  is used in unit tests or profile diagnostics.
- Held-out panels: seeds 1000–1063 inclusive, 64 panels, scored once after freezing
  the profile, model parameters and validation-selected probability thresholds.
- Before tuning, print the pooled label-aware guarded ceiling on validation:
  persist(labels AND observed n>=5, 2). Stop if observed-eligible recall <0.95.
- Amended pass rule: pooled observed-eligible timely recall >=0.9, pooled blip FPR
  <=0.1 and pooled bucket F1 strictly above literal EMA (alpha=.12). Eligibility
  requires observed n>=5 at onset AND onset+1. Also report expected-count eligible
  recall and all-event recall. A timely hit is in [onset,onset+1]; the delay check
  is redundant with that window, not an additional no-misses requirement.
- Report the original all-event/e>=2 bar with the SAME fitted models. Learned
  S6.4 heads replace the literal score test, so their validation-selected p
  threshold is unchanged between bars; the event scope changes. z uses z>=1/2.
- Probability threshold rule (independently for each head): grid .01,.02,...,.99;
  maximize pooled validation bucket F1 among thresholds with recall>=.92 and
  blip FPR<=.08. If none qualify, maximize recall among thresholds with FPR<=.08,
  breaking ties by F1 then higher threshold. No held-out threshold selection.
- Model development is restricted to training/validation. Start with causal
  log-share ratio, log-share, log1p(theme count), gap and lagged log-share ratio;
  class-balanced BCE with extra weight at onset/onset+1 and L2. Preserve S6.2's
  sigmoid-linear recurrence; constrain its raw nonnegative-input coefficients
  to be nonpositive and its raw intercept <=logit(.98), guaranteeing retention
  <=.98 without clipping the recurrence. Difference weight is fixed zero to
  remove the redundant x,s,x-s parametrization. EMA+head retains w=0,b=2.
- Profile v2 uses median sorted daily rank shares (not a power-law generator),
  plain residual variance NB2 dispersion and a measured synthetic Poisson floor.
  Coverage is overlapping theme membership: remove the total-share .95 cap for
  v2, retaining a logged per-theme .95 peak-rate safety cap only. No-profile and
  v1 profiles keep their historical generator byte-for-byte.
- Report pooled counts, Wilson 95% intervals for binomial recalls/FPR and bucket
  precision/recall, and per-panel min/p05/median/p95/max (including denominators
  and missing values) for all five methods. F1 is not binomial: no Wilson F1
  interval is claimed. Panels share themes/events; Wilson event intervals are
  descriptive and do not assert independence across buckets.
- Keep first-attempt artifacts intact; save new files with a v2 suffix. Training
  and scoring are separate commands. An exclusive held-out receipt prevents
  accidental repeats. Compute working_tree from git status --porcelain.

## Development ledger (before held-out scoring)

- The first v2 profile calculation normalised count residuals by traffic before
  taking their variance; that suppressed the high-traffic tails again. Rejected
  before detector training. Preserved stdout: ceiling_v2_share_variance_rejected.txt.
  The final fit uses ordinary count-residual variance and reports its measured
  Poisson floor. Its validation ceiling was remeasured before training.
- Profile-only round trips use injections off; separately injected events are
  deliberately nonstationary and change coverage/ranked shares. A full-event
  development check is reported separately, not presented as profile recovery.
- Candidate 1 (feature_version=2): the lagged log ratio let a blip affect the next
  bucket's probability, conflicting with the external two-bucket persistence
  guard. Validation could not meet the joint recall/FPR target. Preserve its
  artifact and stdout with candidate1 suffix. Candidate 2 (feature_version=3)
  uses precisely the four requested features plus a zero padding coordinate for
  the five-dimensional legacy HeadParams container. The v2 lagged schema remains
  loadable; no held-out panels were generated to make this choice.
- Another agent committed web changes while this run was active: HEAD advanced
  from the requested 4caefef base through 8e61a85 to ceabd38. This task made no
  commits. Provenance records both the requested base and actual measured HEAD;
  working_tree is computed rather than asserted.
- Candidate 2 improved validation recall but remained below the bar. Candidate 3
  keeps its four-feature schema and adds equal weighting of the existing
  class/event-weighted bucket BCE and a class-balanced event-window BCE. The
  differentiable hit is the OR of the two permitted adjacent probability pairs,
  with observed count guards. Positive training events are observed-eligible;
  all training blips are negative events. The threshold rule is unchanged. This
  is the last planned model candidate, regardless of its held-out outcome.

## Configuration frozen before held-out scoring

Select candidate 3 on validation recall, not held-out performance. Final training
stdout is train_v2_final_stdout.txt. Gate+head threshold .56; EMA+head threshold
.61. Neither reaches the stricter validation target: observed recalls
323/363=.8898071625 and 320/363=.8815426997, respectively, both with 16/200=.08
blip FPR. The pre-registered fallback threshold rule was used. No further model
or threshold changes will follow held-out scoring, whether it passes or fails.
The learned gate weights are all zero; only retention bias is learned. This is
a fitted constant-retention memory plus a learned head, not adaptive gating.

Frozen model SHA256:
072d336ea19d4b62378b2cb7bd5dd6fe9ff9031f92621f5ae9c85cfcd1761c47.
Final profile SHA256:
95192f25e8c199318334f2c23c98e88cdbd43496a98caa41ac80270144f7bbb8.

## Second-attempt result: FAIL, no post-held-out tuning

Both bars fail. PLAN-006/E3 remains open; this does not close PLAN-013 Part A.
No real-data stage was run or deployed, and no processed data was written.
Paths below are relative to data/cache/gate/. Tables are printed from saved
sufficient statistics by report_summary.py, not by rescoring. Raw scoring stdout
is heldout_v2_stdout.txt:4–18 (amended) and :20–34 (original); it contains pooled
counts, Wilson intervals and panel min/p05/median/p95/max for every method.
heldout_v2.json retains every panel's metrics and distributions of every
metric/count, including missing delay denominators.

| Bar | Method | Observed recall | Expected recall | All recall | Blip FPR | Bucket F1 |
|---|---|---:|---:|---:|---:|---:|
| amended | literal gate | .674138 | .643813 | .610938 | .043750 | .569074 |
| amended | EMA | .565517 | .543478 | .514062 | .034375 | .228577 |
| amended | z-score | .834483 | .806020 | .759375 | .187500 | .291356 |
| amended | EMA+head | .850000 | .816054 | .771875 | .109375 | .529133 |
| amended | gate+head | .862069 | .827759 | .782813 | .128125 | .750033 |
| original | literal gate | .275862 | .264214 | .250000 | .003125 | .173461 |
| original | EMA | .153448 | .147157 | .139063 | .003125 | .032818 |
| original | z-score | .496552 | .479933 | .451562 | .056250 | .129878 |
| original | EMA+head | .850000 | .816054 | .771875 | .109375 | .529133 |
| original | gate+head | .862069 | .827759 | .782813 | .128125 | .750033 |

Gate+head: observed 500/580, expected 495/598, all 501/640; false blips 41/320.
Wilson 95% intervals: observed [.8316147657,.8877586081], expected
[.7954280598,.8559062646], all [.7492307729,.8130194442], blips
[.0958678785,.1692046021]. Timely observed hits have mean delay .688 and max 1;
80 observed-eligible events were missed (heldout_v2_stdout.txt:16–17).

Panel distributions, min/median/max (full quantiles in raw stdout):

| Bar | Method | Observed recall | Blip FPR | Bucket F1 |
|---|---|---|---|---|
| amended | literal gate | .400000/.683333/.888889 | .000000/.000000/.200000 | .303797/.571970/.756219 |
| amended | EMA | .222222/.555556/.888889 | .000000/.000000/.200000 | .112676/.224942/.389610 |
| amended | z-score | .600000/.837500/1.000000 | .000000/.200000/.600000 | .150000/.291950/.385787 |
| amended | EMA+head | .555556/.881944/1.000000 | .000000/.100000/.400000 | .269939/.531770/.677778 |
| amended | gate+head | .555556/.888889/1.000000 | .000000/.200000/.400000 | .564356/.748813/.875000 |
| original | literal gate | .000000/.275000/.555556 | .000000/.000000/.200000 | .030075/.167749/.360000 |
| original | EMA | .000000/.125000/.444444 | .000000/.000000/.200000 | .000000/.030652/.092593 |
| original | z-score | .111111/.500000/.888889 | .000000/.000000/.400000 | .049080/.125307/.223776 |
| original | EMA+head | .555556/.881944/1.000000 | .000000/.100000/.400000 | .269939/.531770/.677778 |
| original | gate+head | .555556/.888889/1.000000 | .000000/.200000/.400000 | .564356/.748813/.875000 |

## Profile, ceiling and recovery limits

ceiling_v2_stdout.txt:1 prints the complete profile, source hash and rank curve:
K=20, T=88, median N=409, coverage=.8070300344521004, weekly amplitude
.021896809908650984, jitter=.14049008325632384. The descriptive Zipf exponent
1.535649866687323 is not used to generate v2 weights. Median sorted rank shares
start .10338924908236424, .09150635520439712, .07946748591909883. Sorting within
each day differs from ranking the median of each named theme.

Plain count-residual NB2 dispersion is .04394340033555699. The same estimator on
constant-share Poisson panels at the source's actual calendar/N has median floor
.00032446840351280386 and p95 .005435260586414091. The estimator uses ordinary
variance around a leave-centre-out rolling share median multiplied by current N,
a median-estimation correction, then a median of nonnegative per-theme moments.
It intentionally preserves high-N count tails; only traffic shape remains robust
median/MAD. This is an approximate moment estimator, not a tail-likelihood fit.

ceiling_v2_stdout.txt:2–5: validation label-aware guarded ceiling observed 363/363,
expected 358/371, all 363/400, blips 0/200. Observed Wilson interval
[.9895282861,1]. The ceiling gate therefore allowed tuning. This oracle uses
labels, not detector predictions; it is not a deployable detector.

The total-membership cap is removed because overlapping memberships need not
sum to one. Only individual rates retain the safety cap, with warnings and cap
metadata. Cap usage is 0/40 validation, 0/64 training and 0/64 held-out panels
(ceiling/training/scoring stdout). A high-coverage unit fixture forces the cap
and verifies its log, unlike the historical recovery test alone.

The profile-only round trip at real values, seed 700, passes: coverage
.7822455714959251 (relative error .0307107070), top share .11516287456404659
(relative error .1138766901), against tolerances .10 and .20
(ceiling_v2_stdout.txt:6). This test disables event injections explicitly.

IMPORTANT UNRESOLVED LIMIT: a full event-injected round trip does NOT meet those
tolerances. Development seed 100 re-fits coverage .9701329437876524 (relative
error .2021026509), top share .19098906913127173 (relative error .8472817128).
See profile_roundtrip_injected_stdout.txt. Injections raise daily sorted shares,
even though the underlying base curve is preserved. The profile-only test must
not be represented as satisfying a full injected-panel round-trip requirement.
Event allocation/durations were not weakened to hide this. The synthetic
evaluation is reproducible, but the entire injected distribution is not shown
to reproduce the real dataset.

## Second-attempt verification and audit

Offline, PYTHONPATH cleared, numerical-library thread limits each set to one:

    .venv/Scripts/python -u scripts/train_gate.py --experiment ceiling
    .venv/Scripts/python -u scripts/train_gate.py --experiment train --maxiter 500
    .venv/Scripts/python -u scripts/train_gate.py --experiment score
    .venv/Scripts/python -m pytest -q tests/test_temporal.py tests/test_config.py
    .venv/Scripts/python -m ruff check src/unwrapathon/temporal scripts/train_gate.py tests/test_temporal.py src/unwrapathon/config.py
    HF_HUB_OFFLINE=1 .venv/Scripts/python -m pytest -q

Scoring was invoked once. heldout_v2.started.json exclusively claims that
generation before held-out construction. Tests verify ceiling STOP and repeat
refusal without generating held-out data. audit_v2_stdout.txt verifies the model
hash matches receipt/result, panel IDs match the split, and pooled sufficient
counts reconstruct every aggregate without regenerating/rescoring data.

- Targeted: 85 passed in 3.42s (targeted_v2_final_stdout.txt).
- Ruff: All checks passed! (ruff_v2_stdout.txt).
- Full offline suite: 4 failed, 680 passed, 1 skipped, 1 warning in 65.16s
  (full_v2_stdout.txt). All failures are tests/test_knn.py:112,
  test_random_graph_equals_brute_force_reference parametrizations [37-False],
  [37-True], [1024-False], [1024-True], float32 differences up to 1.7881393e-07.
  Out-of-scope files were neither edited nor suppressed.
- git diff --check found no whitespace errors. ast-grep sys.path and verifier
  anthropic-import checks found no matches (exit 1). Historical artifact pins and
  no-profile digest pass. Stage tests cover old, lagged and final feature schemas.
- GitNexus: head_features CRITICAL, left unchanged (signature and values);
  head_flags HIGH, warned before edit; detect, _load_params, _range_check,
  event_metrics and detectable_events LOW. metrics_table has zero callers,
  treated as UNKNOWN (unchanged). Test symbols with no graph callers/unindexed
  symbols were treated as UNKNOWN and checked structurally/with pytest.
  SyntheticSet LOW; its metadata-field impact check was late, after editing:
  a process deviation. Default metadata fields preserve positional constructors.
  First-attempt-edited symbols were exempt under the task's instructions.
- No commits/pushes, branches, stashes, resets, checkouts, worktrees, delegation,
  network calls, reference-repo imports or torch training. PLANNING untouched.
  The default real-data stage still loads gate_params.json, not this failed model.

Artifacts: profile_v2.json, ceiling_v2.json, gate_params_profiled_v2.json,
heldout_v2.started.json, heldout_v2.json. Candidate1/candidate2 artifacts/logs
are preserved. Final training stdout: train_v2_final_stdout.txt.
Full diff output: diff_report_v2.txt. Historical artifact hashes below are
reverified unchanged in audit_v2_stdout.txt:3–4.
The complete stdout/diff handoff is final_report_v2.txt, including no-index diffs
for the untracked profile module and this record. Another agent advanced HEAD
to 150890c by the final audit; the measured training/scoring HEAD remains ceabd38.
Tests describe the tree at execution time, not a guarantee about concurrent edits
made afterwards in other agents' files.

## First attempt

The historical text/results below are preserved. Its expected-count eligibility,
single held-out panel and profile fit were rejected by review; they are not the
second attempt's evaluation protocol or current spec wording.

### Historical result and authority

**FAIL under the amended bar**, and FAIL under the original reading. This does not close
PLAN-006 or claim completion of PLAN-013 Part A's real-data checks. No bar was relaxed after
held-out scoring. Code base: **28dd793 + uncommitted changes**. No commits or pushes.

SPEC-001 §2.6 E3, amended 2026-10-21:

> on guard-eligible persistent events: recall ≥ 0.9, delay ≤ 1 bucket (all-event recall reported); FPR ≤ 0.1 blips; beats EMA baseline

S6 acceptance defines guard-eligible as:

> expected count ≥ `emerging_min_n` = 5 at onset and onset + 1, pre-registered by the generator

S6.2 uses `e ≥ 1`; display multiple remains `e + 1`. Eligibility comes from true generated
rate × traffic, never observed counts, predictions or a selected subset of successful events.
All-event recall, conditional delays and missed-event denominators remain visible. Amended
delay certification requires at least 0.9 timely eligible recall as well as max delay ≤1;
it cannot pass on one timely hit, nor silently require 100% recall. The original context keeps
the old record's all-event, no-misses delay interpretation. “Beats EMA” remains bucket F1;
EMA+head is reported as an additional control, not an added acceptance condition.

### Historical commands and environment

Windows 11, Python 3.13.7, the existing `.venv`, NumPy/SciPy CPU training. No network, no torch
training, no worker pool. OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=NUMBA_NUM_THREADS=1;
PYTHONPATH cleared; HF_HUB_OFFLINE=1 and RUN_LIVE_TESTS=0. Commands, from the repo root:

```text
.venv/Scripts/python scripts/train_gate.py --rescore data/cache/gate/gate_params.json
.venv/Scripts/python scripts/train_gate.py --profile
.venv/Scripts/python -m pytest -q tests/test_temporal.py tests/test_config.py
HF_HUB_OFFLINE=1 .venv/Scripts/python -m pytest -q
.venv/Scripts/python -m ruff check src/unwrapathon/temporal scripts/train_gate.py tests/test_temporal.py src/unwrapathon/config.py
ast-grep run -l python -p 'sys.path.$M($$$)' src/ scripts/
```

`--profile` fits spotify_90d from read-only inputs, writes profile.json and trains seed 1;
`--profile PATH.json` loads and hash-checks an existing profile. Seed 2 is constructed only after
training. `--rescore PATH.json` loads existing parameters/settings/profile without training.
The legacy `emerging_ratio` settings key maps to `emerging_threshold`; conflicting old/new keys
are rejected. The existing artifact was **not regenerated or overwritten**. The real-data stage
still loads it unchanged; the new profiled artifact is not silently deployed to real data.

Full stdout is retained under `data/cache/gate/`:
`unprofiled_rescore_stdout.txt`, `profiled_train_stdout.txt` (first run),
`profiled_train_final_stdout.txt` (final run), `targeted_pytest_stdout.txt`,
`targeted_pytest_final_stdout.txt`, and `full_pytest_stdout.txt`.

### Historical real-data profile

Inputs: `data/processed/spotify_90d/temporal.json` (`meta.N` and theme `state.n`) and
`themes.jsonl` (parent IDs). Children are excluded. Coverage is ≥0.9 days; first/last partial buckets
are excluded. Interior daily coverage follows temporal meta's
continuous collection window; no per-record text or model scores enter fitting.

| Parameter | Estimate | Definition |
|---|---:|---|
| K | 20 | top-level themes, not the 12 child subsets |
| T | 88 | full daily buckets out of 90 |
| N median | 409 | median across full days, including the outlier robustly |
| Weekly amplitude | 0.0218968099 | first harmonic of seven phase-wise traffic medians / N median |
| Jitter half-width | 0.1404900833 | 2 × MAD of fractional traffic after the weekly harmonic |
| Zipf exponent | 1.5356498667 | Theil–Sen log-rank slope of positive median theme shares |
| Coverage | 0.8070300345 | median daily sum of top-level record shares |
| NB2 dispersion α | 0.001654827836 | variance = μ + αμ² |

Coverage is summed **record-theme membership**, not unique-record coverage or the earlier
24.7% unassigned-block statistic. Multi-topic records can count in multiple top-level themes.
Traffic medians and MAD prevent the N=1,441 day dominating. Dispersion uses residuals around a
leave-centre-out seven-bucket rolling median of shares, multiplied by current traffic; only
windows whose seven days all pass coverage are used. Per-theme variance is (1.4826 MAD)² /
(1+π/12), correcting approximately for the six-neighbour median's estimation noise. Subtract
Poisson variance, divide by μ², floor at zero and median across themes with median μ≥5.
This is an approximate robust moment estimator, especially near Poisson dispersion; it is
not an NB maximum-likelihood estimate. The source's longer traffic trend is absorbed in jitter.

Source-file manifest SHA256 (canonical filename → file SHA256 JSON):
`1cf050e60af23c2de8ff44f388143984e1d0aab28ff3fd292e1f27848742dce2`.
Profile content SHA256 (canonical profile fields, excluding the hash itself):
`81cfaf70e0df609cf9fd6a3b800433ede954b36977e0078004ebc39549fdd5b2`.

The generator now takes K/T/traffic/share exponent/coverage from the profile and samples NB2
counts. Event allocation, amplitudes, onsets, persistence labels, background shift and the
original 0.95 peak-total-share rescaling are unchanged. **Important limitation:** the inherited
peak cap can reduce the initial coverage budget substantially when a dominant theme spikes.
The original cap reduced seed 1's initial base-share sum below the requested pre-cap coverage.
Thus this is a profile-parameterised benchmark, not an exact reproduction of real base coverage.
That limitation was disclosed, not “fixed” by changing generation after seeing seed 2.

The historical recovery test used a low-coverage profile whose cap never fired.
Its unprinted recovery estimates are omitted here; the second attempt prints a
real-value recovery check and separately exercises the cap. Separate tests cover
partial buckets, children, an outlier, hashes, flags, the CLI and legacy settings.

The no-profile seed-11 digest of n/N/labels/base/rate bytes plus event identities is unchanged:
`7540734a598e6d804939e82d3fc7f724255941a4928045250d20494e18f240f5`.

### Historical held-out results

All delays below are conditional on a timely hit in [onset,onset+1]; missed events do not get
zero delay. U = unprofiled K50/T120 (26 persistent, 12 eligible, 12 blips).
P = profiled K20/T88 (10 persistent, 6 eligible, 5 blips). Different generated populations mean
the U/P rows are not a paired improvement estimate.

| Set / bar | Method | Recall all / eligible | Mean delay all / eligible | Max delay all / eligible | Blip FPR | Bucket F1 | Missed all / eligible |
|---|---|---:|---:|---:|---:|---:|---:|
| U amended e≥1 | literal gate | .2692 / .3333 | 1 / 1 | 1 / 1 | 0 | .3899 | 19 / 8 |
| U amended e≥1 | EMA | .3462 / .5000 | 1 / 1 | 1 / 1 | 0 | .1287 | 17 / 6 |
| U amended e≥1 | z-score | .4231 / .7500 | .7273 / .6667 | 1 / 1 | .1667 | .1795 | 15 / 3 |
| U amended e≥1 | EMA+head | .0385 / .0833 | 1 / 1 | 1 / 1 | .0833 | .0413 | 25 / 11 |
| U amended e≥1 | gate+head | .1923 / .3333 | 1 / 1 | 1 / 1 | 0 | .3170 | 21 / 8 |
| U original e≥2 | literal gate | .1154 / .1667 | 1 / 1 | 1 / 1 | 0 | .1610 | 23 / 10 |
| U original e≥2 | EMA | .1154 / .1667 | 1 / 1 | 1 / 1 | 0 | .0313 | 23 / 10 |
| U original e≥2 | z-score | .1538 / .3333 | .7500 / .7500 | 1 / 1 | .0833 | .0558 | 22 / 8 |
| U original e≥2 | EMA+head | .0385 / .0833 | 1 / 1 | 1 / 1 | .0833 | .0413 | 25 / 11 |
| U original e≥2 | gate+head | .1923 / .3333 | 1 / 1 | 1 / 1 | 0 | .3170 | 21 / 8 |
| P amended e≥1 | literal gate | 0 / 0 | n/a / n/a | n/a / n/a | 0 | 0 | 10 / 6 |
| P amended e≥1 | EMA | .5000 / .5000 | .6000 / 1 | 1 / 1 | 0 | .1564 | 5 / 3 |
| P amended e≥1 | z-score | .7000 / .8333 | .4286 / .6000 | 1 / 1 | .2000 | .2358 | 3 / 1 |
| P amended e≥1 | EMA+head | 0 / 0 | n/a / n/a | n/a / n/a | 0 | 0 | 10 / 6 |
| P amended e≥1 | gate+head | .3000 / .1667 | .6667 / 1 | 1 / 1 | 0 | .3452 | 7 / 5 |
| P original e≥2 | literal gate | 0 / 0 | n/a / n/a | n/a / n/a | 0 | 0 | 10 / 6 |
| P original e≥2 | EMA | .1000 / 0 | 0 / n/a | 0 / n/a | 0 | .0122 | 9 / 6 |
| P original e≥2 | z-score | .4000 / .5000 | .5000 / .6667 | 1 / 1 | 0 | .0585 | 6 / 3 |
| P original e≥2 | EMA+head | 0 / 0 | n/a / n/a | n/a / n/a | 0 | 0 | 10 / 6 |
| P original e≥2 | gate+head | .3000 / .1667 | .6667 / 1 | 1 / 1 | 0 | .3452 | 7 / 5 |

The head is the existing S6.4 alternative, **not the literal S6.2 threshold rule**; it retains
p≥.5 plus n≥5 and two-bucket persistence. Therefore its results are identical across the two
score thresholds; the bar's event scope changes. The historical shared z-score flag path also
uses the configured threshold (z≥1 amended / z≥2 original); z is not an emerging multiple.
Literal EMA α=.12; EMA+head fixes w=0,b=2, α=1−sigmoid(2). Both heads have unchanged five
features/scaling, mean BCE, L2=.001 and one deterministic L-BFGS-B run on seed 1. Literal gate
uses the same Nelder–Mead protocol with BCE(sigmoid(e−1)). No features, weights of the loss,
probability thresholds or optimiser choices were selected on seed 2.

Profiled gate+head passes blip FPR and F1-vs-EMA, fails eligible recall and delay certification.
Conditional max delay 1 cannot conceal five missed eligible events. The count-only oracle
reaches eligible recall 1.0, so this is a detector shortfall, not an observed-count ceiling.
Retention >.99: literal gate 93.6932%, gate+head 25.6818%. No real-data frozen-memory claim is
made. The literal gate has F1=0; an inherited CLI line incorrectly calling this an “F1 edge”
was corrected after the first run, without changing training or scoring.

### Historical seed-2 scoring ledger (first-attempt invocations)

1. Existing unprofiled artifact, `--rescore`: both bars, all five methods, once before profiling.
2. First `--profile` run: one final configuration; evaluate amended, then score_bars repeats
   amended and scores original; diagnosis scores the observed-count oracle. The serialization
   check runs detect twice without computing new metrics. Saved as
   `gate_params_profiled_run1.json`; initial stdout retained.
3. First required targeted pytest: unprofiled saved-artifact pin (gate+head) and profiled pin
   (both bars, all five methods), once each; no fitting on seed 2.
4. Full offline pytest: the same two pins, once each; no parameter changes.
5. Final `--profile` run: identical configuration and evaluator calls to item 2, solely after
   correcting that diagnostic sentence. Programmatic comparison proves both artifact payloads
   identical except `trained_at` (including every weight, optimiser diagnostic and metric).
6. Final targeted pytest: the same two artifact pins, once each.

No validation seed 3 was needed; no head redesign or candidate search was attempted. The early
73-pass smoke test excluded both saved-artifact tests, so it did not score seed 2. CLI unit tests
use seeds 21/22, recurrence tests use their existing fixture seeds, profile recovery uses seed 1.
Reading saved metrics or artifact hashes is not another scoring invocation.

### Historical verification and boundaries

- Final targeted pytest: **76 passed in 5.59s**, including both artifact pins; first required run
  was 76 passed in 3.03s.
- Full offline pytest: **5 failed, 610 passed, 1 skipped, 1 warning in 90.28s**. Four failures:
  `tests/test_knn.py::test_random_graph_equals_brute_force_reference[37-False/37-True/1024-False/1024-True]`
  (float32 differences ≤1.7881393e-07). Fifth: `tests/test_repo_rules.py::test_no_ut_dom_imports`
  reports `scripts/measure_e9.py:103`. These are outside this task's writable files in a shared
  checkout; they were not edited or suppressed. Full failure output is retained in the log.
- Ruff: **All checks passed!**
- ast-grep sys.path rule: **no output, exit 1** (no matches).
- git diff --check: no whitespace errors (Git printed LF→CRLF notices).
- No processed data, PLANNING, AGENTS, embedding, graph, report, or web files edited here.
  No stage changes, no real-data checks from change 5, no torch experiment, no delegation.

GitNexus impact: Settings **HIGH** (35 impacted; warning given before its one-field edit);
emerging_flags and scripts/train_gate.py main **LOW**. Orchestrator-supplied LOW results were
used for make_series, train_gate, evaluate and e3_verdicts. Modified test symbols returned no
callers: treated as **UNKNOWN**, confirmed structurally and exercised by pytest. head_features
is **CRITICAL but unchanged**, as are detector.py, gate.py and temporal/stage.py. New profile
symbols need no pre-existing-symbol impact check. AST identifier search/rename preview found
four files; the equivalent edits were applied with the required patch tool, and string keys
were handled separately. Planning risk notes are recorded here because PLANNING is read-only.

Artifacts (gitignored, intentionally local):
- `data/cache/gate/profile.json`
- `data/cache/gate/gate_params_profiled.json` (final; profile and its hash embedded)
- `data/cache/gate/gate_params_profiled_run1.json` (preserved first run)
- `data/cache/gate/gate_params_rescore.json` (unprofiled results under both bars)

Unprofiled artifact SHA256, verified unchanged:
`485c73448c42d04111a8eadbfba9b1caad7c3861ab1f5ac0f952083a46a6a581`.
Final profiled artifact SHA256:
`91a84edd9382ac0bd72594038a3a5b774d6eee888498dc52d51fe44d813be6ae`.
Final training timestamp: `2026-10-21T10:57:25.707877+00:00`.

## Review notes (Opus review of the second attempt, 2026-10-21)

- **Verdicts.** Code PASS; evaluation sound. The reviewer confirmed from the session log that the
  design section was written before any training (04:15), development used only the training and
  validation seeds, and the configuration was frozen at 04:30:28. Seeds 1000–1063 were scored
  exactly once, at 04:30:35, into an exclusive-create receipt. Every headline number was
  recomputed independently. The temporal stage still loads the legacy `gate_params.json` by
  default: its `spotify_90d` output is unchanged, and the v2 and v3 artifacts load as well.
- **Threshold calibration had little margin.** 200 validation blips put the chosen threshold at FPR
  16/200 = 0.080 (Wilson [0.050, 0.126]). On fresh diagnostic seeds 2000–2127 (not held out) the
  same threshold gives 0.084–0.100 per 64-panel block, so with a true FPR near 0.1 the held-out FPR
  test was close to a coin flip. Next time, calibrate on more than 1,000 blips and leave margin
  below the bar.
- **Gate bounds rule out the useful direction.** The bounds force the coefficients on `x` and on
  the previous `s` to be ≤ 0. That excludes "keep memory during a spike", which is what S6.2's gate
  is for. So the learned "zero input weights" come from the constraint and are not evidence that
  adaptive gating fails. At the learned constant retention of 0.966, the possible gain is small.
- **The validation ceiling is 1.0 by construction.** Under observed eligibility, a label-aware
  guarded oracle always fires at onset + 1, so the ceiling check could never have stopped tuning.
- **Provenance is weak.**
  - `working_tree` reports "uncommitted changes" even when only other agents' files are dirty.
  - `evaluation_base_commit` is hard-coded to `4caefef`.
  - No hash of the `temporal/` sources is recorded.
  - The EMA+head control artifact is labelled `detector: "gate+head"` (cosmetic).
- **The event-injected round-trip error is milder over more seeds.** Over 16 seeds the median
  errors are about 10% for coverage and 36% for top share, against 0.20 and 0.85 on the single
  seed above. The generator adds dense events on top of a profile that already contains real
  events, so synthetic panels are noisier and more event-dense than the real feed.
- **No threshold on the frozen detector meets both bars.** On the diagnostic seeds:

  | Threshold | Recall | FPR |
  |---|---|---|
  | 0.50 | 0.901 | 0.116 |
  | 0.56 | 0.878 | 0.092 |
  | 0.60 | 0.857 | 0.083 |

  Ramps are the bottleneck: ramp recall is 0.85 at threshold 0.5, against 0.95 for steps.
- **Status.** E3 stays FAIL after the two attempts PLAN-013 allows. The owner decides whether to
  accept the failure, approve a third attempt, or amend the bar. A third attempt would use:
  - a ramp-sensitive causal feature;
  - more than 1,000 validation blips;
  - sign-free gate bounds;
  - new held-out seeds such as 5000–5063, since 2000–2127 are now spent on diagnostics.
