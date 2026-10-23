# E8 v4 learning curve — PLAN-012 change 22, step 1

Date: 2026-10-22 (Pacific). TRAIN-only development measurement for owner decisions
R13/R18. No new splitter artifact is registered, promoted or deployed. No E8 or
LOSO gate is claimed to pass; v2 TEST remains sealed.

## Answer and recommendation

More teacher data improves gap ranking in this experiment: pooled gap average
precision rises at every point, from **0.495109 to 0.672685**. It does **not** give
a steadily improving boundary F1 under the frozen threshold grid and 5% false-split
cap. Capped F1 peaks at the 50% point (**0.516045**), falls to **0.379154** at
100%, and recovers to **0.475248** with the free v1 data. None reaches 0.7.

The pre-registered two-metric verdict is **NOT STILL RISING**: 75% → 100% improves
AP but decreases capped F1. The extra-data point improves both relative to 100%,
so this is not evidence that data is useless. Its F1 improvement is uncertain
under the paired-review bootstrap, and the overall capped-F1 curve does not
support a credible finite annotation target for 0.7.

Recommendation: **do not commission a large teacher expansion solely on this
frozen MiniLM recipe's extrapolation. Proceed to the owner's planned larger-encoder
comparison**, with its own approval/download and pre-registration. Retain the free
v1 TRAIN data as a candidate resource. Whether balanced new Google Play/Steam
annotations help more than Spotify-only additions remains unmeasured. No larger
encoder, download, additional annotation or calibration search was run here.

## Frozen protocol and custody

Run folder (RUN throughout):

`C:/Users/Hao Guo/.claude/delegations/unwrap2-p012c22-astra-1/`

`RUN/protocol.json` was frozen at **2026-10-22T23:27:21.742093+00:00**;
the earliest fit-start receipt is **2026-10-22T23:27:37.779949+00:00**.
Protocol SHA-256:

`5257e60ed47b52b5575fe69f03c1722f0a583c8a62f85b8a90930e9d0b642d86`

The protocol contains the exact fitting recipe, all 127 thresholds, code/input
hashes, subsampling algorithm, metrics, decision rule, bootstrap and budget rule.
`jobs.json` freezes every fit/held review ID; `train-inputs.json` contains only
usable TRAIN reviews plus exclusion-ID hashes, not TEST annotations.

- **Existing implementation only:** imported `scripts/train_splitter.py` by file
  location without changing `sys.path` or `PYTHONPATH`; used
  `split_token.fit`, `split_token_train.predictions`, `gap_labels`, `token_cuts`,
  `boundary_counts` and `split_token_train.score`. No repository code was edited.
- **Frozen change-19/Amendment-1 model recipe:** fully fine-tuned cached
  `sentence-transformers/all-MiniLM-L6-v2`, 8 epochs, seed 42 reset per fit,
  4 torch threads, deterministic CPU execution, 128-token windows/32 overlap,
  batch 8, weighted BCE (positive weight 3), AdamW at 3e-5, unchanged dropout,
  weight decay and clipping. Float64 sigmoid/probabilities and the original
  qualify-then-suppress-within-two-words rule are unchanged. Initial encoder,
  tokenizer, torch/transformers versions and feature-source hashes match the
  registered run. No recipe search, early stopping or new feature was introduced.
- **Same five outer folds:** copied the registered ordered fit/held ID lists from
  `development_v3_r9_v3_attempt1.json` and asserted exact equality with
  `source_folds(reviews, 5)`. Held reviews are identical at every point.
- **Nested subsets:** independently within each outer fold/source, permute IDs
  using `default_rng(SeedSequence([42, one-based fold, zero-based sorted source]))`;
  take prefixes at 25%, 50%, 75%, 100%, then restore the registered fitting order.
  The base points have equal source counts. The extra point adds every usable v1
  TRAIN review, sorted with v2 by source and record ID.
- **Metric (a):** sklearn average precision over all represented held-out gap
  scores/labels. Labels use the existing ±1-word teacher-boundary tolerance.
- **Metrics (b/c):** maximize pooled outer boundary F1 over the frozen 127-value
  grid, subject to pooled random-half single-point false splits ≤5%; exact ties
  choose the lower threshold. Report precision, recall and source recall at that
  one threshold. Matching remains one-to-one within one word.
- **Optimistic calibration:** the threshold is selected and evaluated on the
  **same pooled outer predictions**, identically at every point. These are not
  nested-CV estimates. No inner models were refitted: there are five final outer
  fits per point. Original inner-selected thresholds are reused only for the
  100% replay check; seed-reset outer fitting is independent of the inner fits.
- **Decision fixed before fitting:** “still rising” requires at least **+0.01
  absolute in both AP and capped F1**, in **each** of 75% → 100% and 100% → extra.
- **Extrapolation fixed before fitting:** equal-weight OLS,
  `capped_F1 = a + b * ln(reviews per fit)`, over all five points. Solve for 0.7
  only when `b > 0`; otherwise report no finite forward target. Bootstrap 2,000
  whole-review resamples, seed 20261022, stratified by source and outer fold,
  paired across points. Reselect the capped threshold in every resample, refit
  the line and retain infinite crossings in inverse-CDF percentile intervals.
  This is conditional on the fixed fitted models, not a model/seed bootstrap.
- **Budget:** 25 fits; two concurrent fits, four threads each. A fixed budget rule
  projected remaining CPU after each point and would have stopped rather than
  silently shrinking the design. All points completed below eight CPU hours.

## TRAIN inputs, v1 exclusions and TEST sealing

V2 was loaded through the exact registered path:
`load_sources` → its `load_teacher` validation →
`source_rows(api, loaded, "train")`. Only those TRAIN rows enter this experiment.
The existing loader's whole-file structural validation is not TEST scoring;
no TEST annotation outcome was printed, counted or inspected separately.
Selection IDs/splits alone supply the sealed exclusion set.

V2 accepted **1,050 TRAIN reviews**, 350 per source, with no failed TRAIN
annotations. Mapped boundaries are 266 Google Play, 330 Spotify and 411 Steam:
**1,007** pooled. Mapping is exactly the registered training mapping.
The same **23,531 represented gaps**, **2,998 positive gap labels**, and **zero
unrepresented gaps** are evaluated at every point. AP is a gap-ranking metric,
not boundary F1. Random-half single-point reviews total **281**.

V1 selection metadata identifies **1,000 TRAIN IDs**. **20** overlap some v2
source's frozen selection and are dropped before annotation decoding; **one**
remaining TRAIN annotation failed. **979 accepted v1 TRAIN reviews are used**,
with 981 mapped boundaries and 15 unmappable boundaries excluded by the unchanged
mapping rule. V1 teacher lines are decoded only after matching an allowed TRAIN
ID; retired v1 TEST annotations are not decoded or used. Extra rows are also
checked for duplicate content against v2 TRAIN.

Each extra-data fit contains **1,819 reviews**: 280 Google Play, **1,259 Spotify**
and 280 Steam. The available distinct usable teacher pool is **2,029 reviews**;
v1 extras appear in fitting only, never in the held-out evaluation population.
This changes source mix as well as sample size. Fixed epochs also mean more
optimizer updates with more reviews; this is not a fixed-compute comparison.

**All TEST-sealing assertions held.** Every fit and evaluation set is explicitly
TRAIN-only, unique, disjoint across fitting/held roles, and disjoint from the
hashed non-TRAIN v2 selection IDs. The assertions run before fitting, at analysis
and in the final artifact verifier. No `source_rows(..., "test")`, `score_test`,
TEST prediction, TEST metric or TEST receipt access occurred. An audit hook refuses
receipt/secret opens, network connections and file writes outside RUN. No real
pipeline, server, pull or paid/model-download call was run.

## Measured curve

F1 below is the optimistic capped-F1 development metric defined above. Each point
pools the same held-out TRAIN reviews; the source columns below are not LOSO.

| Point | Reviews per fit | Gap AP | Capped F1 | Precision | Recall | False splits | Threshold | F1 bootstrap 95% |
|---|---:|---:|---:|---:|---:|---|---:|---|
| 25% v2 | 210 | 0.495109 | 0.499363 | 0.696270 | 0.389275 | 12/281 (4.27%) | 0.970 | [0.404, 0.569] |
| 50% v2 | 420 | 0.586361 | 0.516045 | 0.757692 | 0.391261 | 13/281 (4.63%) | 0.984 | [0.326, 0.553] |
| 75% v2 | 630 | 0.609013 | 0.398818 | 0.778098 | 0.268123 | 14/281 (4.98%) | 0.996 | [0.235, 0.520] |
| 100% v2 | 840 | 0.630490 | 0.379154 | 0.791798 | 0.249255 | 10/281 (3.56%) | 0.997 | [0.256, 0.529] |
| 100% + v1 | 1,819 | 0.672685 | 0.475248 | 0.825553 | 0.333664 | 12/281 (4.27%) | 0.996 | [0.377, 0.557] |

| Point | Google Play recall | Spotify recall | Steam recall | Sum of five fit wall times | Sum of five fit CPU times |
|---|---:|---:|---:|---:|---:|
| 25% | 0.293 | 0.430 | 0.418 | 247.533 s | 0.275 h |
| 50% | 0.308 | 0.421 | 0.421 | 501.926 s | 0.556 h |
| 75% | 0.184 | 0.309 | 0.290 | 767.697 s | 0.851 h |
| 100% | 0.218 | 0.245 | 0.273 | 1,081.029 s | 1.190 h |
| Extra | 0.286 | 0.364 | 0.341 | 2,616.309 s | 2.891 h |

Fit timings are the existing trainer's optimization-loop timers, excluding model
construction, serialization and inference. Wall sums are not concurrent elapsed
time. The entire fitting controller took **52.961 minutes**, with **5.821 CPU
hours** summed across worker timers, including fit/inference/serialization but
excluding worker import startup. Other workers and tests shared the host, so
these are observed costs, not isolated benchmarks. No fit failed or was retried.

Machine-readable curve: `RUN/curve.csv`; figure: `RUN/learning-curve.svg`.
The SVG uses a log training-size axis and paired-bootstrap F1 whiskers.
Every point's complete frozen-grid sweep is in `threshold-curve-<point>.json`.

The cap is discrete: at most **14** of these 281 reviews may be falsely split.
At 100%, threshold 0.996 gives F1 **0.432665** but **16/281** false splits, so
0.997 is selected instead. At the extra point, 0.995 gives **0.506831** but
**15/281**, so 0.996 is selected. These are neighboring points on the original
frozen grid, not a new threshold search. Better global AP does not guarantee
better ranking/calibration in this low-false-split operating region.

At the extra point, Steam alone has **5/85 false splits (5.88%)**, despite the
passing pooled cap. This is an ordinary source slice of stratified outer CV,
not a new LOSO test or a change to the existing Steam LOSO failure.

## 100% deterministic sanity check

**Exact reproduction passed in every fold.** At the five original inner-selected
thresholds (0.996, 0.996, 0.996, 0.997, 0.997), every per-review cut list, every
fold's counts and all eight epoch losses equal the registered output exactly.
The reproduced pooled result is:

- TP/FP/FN **271/78/736**;
- precision **0.7765042979942693**, recall **0.26911618669314796**;
- F1 **0.3997050147492625**;
- false splits **15/281**, exactly the original failed cap.

There is **no sanity-check difference**. Historical raw probabilities were not
stored by the registered run, so this is exact cut/metric/loss reproduction, not
a claim of historical probability-byte identity. New float64 probabilities and
all 25 weight files are retained in RUN.

The learning-curve table's 100% F1 differs deliberately: it uses one pooled
threshold constrained to ≤5%, rather than five original inner-selected
thresholds whose pooled false-split rate exceeds 5%. “Optimistic” describes the
reuse of held-out outcomes for threshold choice, not a guarantee that its score
exceeds a differently constrained, fold-specific operating policy.

## Decision rule and extrapolation

| Transition | AP change | Capped-F1 change | Paired bootstrap F1-change 95% | Rule |
|---|---:|---:|---|---|
| 75% → 100% | +0.021477 | -0.019664 | [-0.145034, +0.157785] | fails F1 increase |
| 100% → extra | +0.042195 | +0.096093 | [-0.028728, +0.214486] | meets both point-estimate increases |

Both transitions must meet both +0.01 requirements; therefore **NOT STILL
RISING**. The largest-data improvement is encouraging for ranking but not a
statistically established capped-F1 improvement under this conditional bootstrap.

The pre-registered all-five-point log-linear fit is:

`capped_F1 = 0.6382670181 - 0.0287694078 * ln(reviews per fit)`

**R² = 0.141953.** The slope is negative, so the model gives **no finite forward
training size reaching 0.7**. Its bootstrap slope interval is
**[-0.072430, +0.032696]**. **1,548/2,000 resamples (77.4%)** have no finite
forward crossing. Retaining those unbounded cases, the 95% target-size interval
is **[about 1.56 million reviews per fit, unbounded]**; a mechanical 80%-training
corpus conversion gives **[1,947,872 reviews, unbounded]**.

These extreme bounds are **not an annotation recommendation**. The line fits
poorly, the operating-point curve is non-monotonic, and the hypothetical crossing
is far outside the measured range. There is no defensible finite “collect N more
reviews” estimate from this measurement. In particular, dropping nonpositive
bootstrap slopes would create a misleading finite interval. No alternate curve,
upper-point-only fit, encoder or calibration method was selected after seeing
the results. Review bootstrap intervals omit training-seed/model uncertainty and
cannot remove the extra point's Spotify-only composition confound.

## Independent review (Opus, high effort, 2026-10-22)

**Verdict: ACCEPT with minors.** The reviewer independently recomputed:

- AP twice (sklearn, and its own AP with its own gap labels);
- the capped-threshold choice, F1, precision, recall and false splits at all five points, using its own cut-suppression and one-to-one matching;
- the per-source recalls;
- the regression and bootstrap counts;
- the 100% replay, re-cutting all 1,050 held reviews at the registered fold thresholds (0.996 ×3, 0.997 ×2).

Every value matches `results.json` and this record. The replay totals are TP/FP/FN 271/78/736, F1 0.3997050147 and 15/281 false splits, identical to `development_v3_r9_v3_attempt1.json`.

Sealing was re-checked from `jobs.json` and `train-inputs.json`:

- every row is TRAIN, and no forbidden-ID hash appears;
- fit and held sets are disjoint within each fold;
- held sets are identical at every point and together cover the 1,050 v2 TRAIN reviews;
- the 979 v1 extras are all Spotify and never held out;
- subsets are nested.

The findings and how each is handled:

1. **The analysis script was not hash-frozen (medium).** `protocol.json` `code_hashes` covers `experiment.py` but not `analyze.py`. `analyze.py` was last edited at 17:04:20 PDT, after 20 of the 25 fits had predictions on disk and after the last synthetic check (16:46:35). So the final analyser was never unit-checked against its fixtures, and the statement above that nothing was selected after seeing the results rests on the frozen prose protocol, not on a hash.
   - Mitigating: the reviewer checked `analyze.py` against the frozen prose and found it matches exactly: the ≤5% cap means ≤14 false splits, ties go to the lower threshold, the paired bootstrap is stratified by source and fold, the fit is OLS on ln N, and the transitions are 75→100 and 100→extra.
   - No analysis output existed before 17:20, and outputs are exclusive-create.
   - Later measurements hash their analysis script into the protocol.
2. **One grid step decides the result where the cap binds (low).** At 100%, moving from 0.996 to 0.997 changes the false splits from 16 to 10 and F1 by 0.054. The +0.01 rule sits far inside the roughly ±0.15 paired-bootstrap noise on each transition, so the rule has little power either way. The verdict should be read as "no evidence that more data lifts capped F1", not as "data hurts".
3. **The duplicate-text check covers v2 TRAIN only (low)** (run folder `experiment.py:155`). That is fine for this TRAIN-only measurement. Before any model trained with v1 data touches v2 TEST, a hash-only duplicate-text check against v2 TEST is required.
4. **The diagnostics below were missing (low).** They are added here and labelled post-hoc.

### Post-hoc diagnostics (not pre-registered; computed by the reviewer from stored predictions)

| | 100% v2 | 100% + v1 |
|---|---|---|
| Best F1, no false-split cap | 0.6709 @ 0.67 (62 FS; P 0.613, R 0.741) | 0.6753 @ 0.79 (55 FS; P 0.633, R 0.724) |
| Best F1, 10% cap (≤ 28 of 281) | 0.5529 @ 0.988 (27 FS) | 0.6008 @ 0.984 (26 FS) |
| Single-topic reviews holding a gap ≥ 0.99 | 25 of 281 (2 at ≥ 0.999) | 24 of 281 (2 at ≥ 0.999) |
| 15th-largest single-review maximum probability | 0.9965 | 0.9952 |

Across the five points:

- **Best uncapped F1:** 0.621 → 0.633 → 0.654 → 0.671 → 0.675.
- **Gap AP:** rises almost linearly in ln N (R² 0.95).
- **Single-topic reviews with a cut ≥ 0.99:** 5 → 11 → 24 → 25 → 24.

**13 of those single-topic reviews** are cut at ≥ 0.99 by the 75%, 100% and extra models alike. That points to teacher-label ambiguity or a real topic change rather than random noise.

So there are two separate limits.

- **The cap binds.** A tail of 15–25 single-topic reviews holding near-certain cuts pushes the threshold to 0.996–0.997, and only 13–20% of true-boundary gaps score above it. More updates, from more data at fixed epochs, make that tail more confident.
- **Ranking is the ceiling.** Even with no cap, F1 stays at 0.67–0.675, under the 0.7 bar.

Together these support the recommendation above more strongly than the two-metric rule does. The next step, the larger encoder, is scored against both limits: best uncapped F1 is a necessary condition, because a cap can only lower F1. The 13 recurring single-topic reviews are audited separately (TRAIN only). Any relabel would be its own registered step.

## Verification, artifacts and shared checkout

- Final `.venv/Scripts/python -m pytest -q`, with caches/temp/data root redirected
  into RUN and offline flags: **1,428 passed, 3 skipped, 20 warnings in 258.15 s**
  (`pytest-final.log`). Final Ruff over `src scripts tests`: **All checks passed!**
  (`ruff-final.log`). The skipped tests and existing UMAP/HDBSCAN warnings are
  preserved in the log; no live test was enabled.
- The first suite saw **1 failed, 1,416 passed, 3 skipped**: the concurrent purity
  settings were absent from `test_settings_match_spec`'s expected dictionary.
  Initial/intermediate Ruff checks found concurrent drift/purity lint issues.
  Those files were left untouched; their owners' changes resolved them before
  final verification. Failed logs are retained rather than overwritten.
- One pre-fit preparation failure was caused by the write guard refusing default
  temporary directories. Redirecting temp/torch cache into RUN fixed this before
  the protocol was frozen. No model result existed then; no fit was retried.
  A foreground progress-wait call also timed out; the fit controller continued
  normally and was not restarted.
- Synthetic analysis-unit checks passed: all-grid count aggregation, lower-cut
  tie-breaking, weighted whole-review bootstrap equivalence, log-linear inversion,
  nonpositive slopes, sealed-ID rejection and secret/receipt/write/network guards.
  These fixtures are unit checks, not substituted measurement observations.
- `verify_measurement.py` passed read-back checks of all 25 fits, timestamps,
  recipe settings, partitions, exclusion assertions, selected grid thresholds,
  exact sanity replay, bootstrap intervals, an independent `numpy.polyfit`
  reconstruction, budget and SVG XML. It also rehashed code, frozen inputs and
  both registered JSON artifacts: **unchanged**.
- Final results SHA-256:
  `423688c70cf57f9afbbf350a4fb769f4f6255c3d5e4f84545e12da4a2ea533ee`.
  Read-back receipt: `RUN/verified.json`; primary output: `RUN/results.json`.
  Raw float64 probabilities, safetensors weights, losses, timings and start
  receipts: `RUN/fits/<point>-fold<fold>/`. Fit stdout: `RUN/fit-*.log`.
  Bootstrap arrays: `RUN/bootstrap.npz`; per-review threshold counts:
  `RUN/review-threshold-counts.npz`.
- **GitNexus impact checks: not applicable.** No existing repository symbol was
  edited; only new run-folder scripts and this new record were authored. Structural
  lookups used ast-grep to trace the existing loading/fold/scoring functions.
  No dependency, verifier, deployment pin or production artifact was changed.
- This is a shared checkout, already dirty at entry (`RUN/starting-status.txt`).
  Other workers continued editing and committing unrelated work. A globally
  clean status or globally empty code diff therefore cannot be asserted. This
  worker's only repository addition is this record; all experiment output is
  outside the repo. No commit, push, branch/worktree operation or delegation was
  performed by this worker. Shared HEAD observed after analysis:
  `8cacab1b8033187a474e465c372ca2e75c5ffde5`; the recorded code hashes, not that
  changing shared HEAD, pin this measurement.

**Status:** measurement complete; no splitter promotion, no TEST spend, no E8
acceptance and no larger-encoder attempt in this task.
