# E8 v5 gated student — PLAN-014

Date: 2026-10-22 (Pacific). TRAIN-only development measurement under the approved LIVE PLAN-014. No repository implementation change, registered E8 attempt, promotion, deployment or TEST scoring.

## Verdict: EARLY STOP

The frozen early-stop condition is met. Across the four stored candidates and three fewer-epoch candidates, the highest oracle-gated uncapped boundary F1 is **0.7496463932107497**, from the equal-weight average of eight-epoch MiniLM and bge-base at gap threshold **0.50**. It is strictly below 0.75. The margin (0.00035) is smaller than the frozen grid's resolution; a descriptive 0.0005-step grid gives 0.7511 at t ≈ 0.497. The decision does not rest on that margin: a perfect gate's own paired bootstrap (2,000 resamples, seed 20261022, source × fold strata, model and t reselected) has a 95% lower bound of **0.732**, so the §4 step 5 stop rule could not pass even with a perfect gate (independent review, below).

All **15** new fits completed. No candidate reaches the 0.75 oracle point-estimate prerequisite, so **G1/G2 training on real reviews, combined-grid evaluation and the paired bootstrap were not run**, as PLAN-014 §4 step 3 requires. There is **no bootstrap lower bound** and no PASS claim. The early stop is not a measured bootstrap FAIL.

Recommendation: stop this cheap student investigation (PLAN-014). E8 remains failed under R23; retain the single-pass pipeline and sealed v2 TEST. These development numbers are **not E8 evidence**. Independent review and any plan-status update belong to the orchestrator.

## Frozen protocol and custody

RUN:

`C:/Users/Hao Guo/.claude/delegations/unwrap2-p014-astra-1/`

The complete machine-readable protocol is `RUN/protocol.json`; its receipt is `RUN/protocol.sha256.json`.

**Protocol SHA-256:**

`9220816066e17ea2360337f226f21867b9a03adb40919e7660b9dbe8fb38e32c`

- Synthetic checks passed at **2026-10-23T05:32:27.202639+00:00**.
- Protocol frozen at **2026-10-23T05:32:42.875065+00:00**.
- Both stored-prediction sanity checks ran before any oracle calculation.
- First experimental fit started at **2026-10-23T05:33:22.328434+00:00**.
- Every hashed fitting, gating, analysis and checking file remained unchanged through final verification. No numbered deviation was needed.

The protocol pins ordered outer/inner jobs, the TRAIN snapshot and exclusion-ID hashes, original inputs, stored predictions/results, cached model files, library versions and the scripts below. References from change 22 steps 1 and 2 were read-only. The bge-base revision is `a5beb1e3e68b9ab74eb54cfd186867f64f240e1a`. Cached MiniLM/bge-base files were copied from step 2's private cache into RUN, and cached bge-small files from the local Hugging Face cache; copies were hash-checked, with no download or global-cache write.

### Hashed script/module list

| File | SHA-256 |
|---|---|
| RUN/common.py | e44b36bc3943d528efc471067c73610b2eb4e7894d4142114a50627144e91532 |
| RUN/experiment.py | 1aacf904b67c53437041831cc33358b9a7e69d15b734f99c0c56318470878057 |
| RUN/analyze.py | b1d4b3d3edd38595ab5e0b61b32e3139c96c9ce3e37b3f4d0c31f81394d4b435 |
| RUN/gates.py | 0d2f36d3389b751c67e348949ac39e78210d4582573319253fe7835b1399b407 |
| RUN/checks.py | 7e56de95527c523c216324b9f01ffca1d1c64b512b534220d577c287ced74b7d |
| scripts/train_splitter.py | 0d87216e8de1d4f44ec0e02d42dda72aeaac6271fa766000dc59c63d1e581b63 |
| src/unwrapathon/ingest/split_token.py | c86284a501a6c442256eb44b5fec8d4e9643f9180bc08d71aaca0c7a5ff882b7 |
| src/unwrapathon/ingest/split_token_train.py | 2cde16d1502ff5eb90474db445f56420bbda013dee7e419bef1a63ecc621b4c5 |
| src/unwrapathon/ingest/split.py | dd1fc7d85b79b4a511d998426223edc8ae7de5db9980bbbcb08632aff4df4f02 |
| src/unwrapathon/ingest/normalise.py | 03be7064f1699dd263eb9075a56a26a8234b4a38875ea6300a88fe6defae6787 |
| src/unwrapathon/embed/model.py | 830aae5d0b87f71b259b4e42517aa22db09c1282f45cef5e6ee49bd2643d1f66 |
| src/unwrapathon/ingest/segment.py | 7ce2b16b5a9c3b716b403944db4809311bad79fa70aff2fc9d0a49946908c509 |

### Fixed design, including the unexecuted gate stage

- **New fits:** MiniLM at 2 and 4 epochs; bge-base at 4 epochs. Each uses the exact ordered 100% v2 TRAIN jobs copied from step 1: 840 fitting and 210 held reviews per fold, five folds. Equality was asserted against both step 1's jobs and regenerated seed-42 source-stratified folds. No v1 extras entered any new fit.
- **Recipe:** change 19 / Amendment 1 unchanged except the declared encoder/epochs: fully fine-tuned CPU encoder, seed 42 reset per fit, four torch threads, deterministic algorithms, eager attention, max length 128 / overlap 32, batch 8 windows, weighted BCE with positive weight 3, constant-LR AdamW at 3e-5, dropout 0.1, weight decay 0.01, clipping 1.0. Existing `fit`, `predictions`, `gap_labels`, `token_cuts`, `boundary_counts` and `score` are called rather than replaced.
- **Metrics:** float64 probabilities; one-to-one boundary matching within one word; qualification before strongest-first suppression within two full words, earlier offsets breaking probability ties. The unchanged 127-value gap-threshold grid is the sorted union of i/100 (i=5..100), i/1000 (i=981..999), 1−m×10⁻ᵏ (m=5,2,1; k=3..7), plus float64 nextafter(1,+inf). Exact F1 ties choose the lower threshold.
- **False splits:** only original random-half single-point reviews, 281 total. The pooled ≤5% cap permits at most 14 falsely split reviews. AP pools all represented gaps using the existing tolerance labels. Threshold selection and evaluation use the same pooled outer predictions: optimistic development calibration, not nested E8 evaluation.
- **Gate label:** at least one mapped teacher boundary, not merely two teacher points.
- **G1 features:** 384 normalized frozen `BAAI/bge-small-en-v1.5` embedding coordinates using `single_text_v1`; full tokenizer subtoken count without special tokens or truncation; sentence count using `segment._spans(content, max(1,len(content)))`, without sentence packing. The planned offline preload explicitly uses `local_files_only=True`, then reuses the existing `Embedder.encode` implementation; any generated feature cache would be inside RUN. No real review embedding was computed because of the early stop.
- **G2 additions:** largest and second-largest raw gap probability (missing values padded with zero), and count of raw gap probabilities strictly above 0.5. No word lists, source-ID features, ratings or teacher point counts.
- **Gate fitting:** StandardScaler fitted only on the relevant fitting partition, followed by L2 logistic regression, lbfgs, intercept, no class weighting, max_iter=2000, tol=1e-6, seed 42. C grid **[0.01, 0.1, 1, 10, 100]**. Four inner review-level folds stratified jointly by source and mapped gate label, shuffled with seed 42; ordered IDs frozen in `inner-jobs.json`. Choose minimum pooled inner-OOF binary log loss; exact ties choose smaller C. Refit on the outer training reviews only.
- **G2 cross-fitting/leakage:** each review's features use its own outer-held gap predictions. Gate k trains on other folds' held predictions. Those gap models were trained on fold k, and the reused features also introduce second-order dependence inside inner CV. This would make G2 optimistic despite no direct outer-held label fitting by the gate. G1 has no such supervised feature leakage. Neither real gate was executed.
- **Combined rule:** gate p ≥ g AND gap p ≥ t, then the existing suppression. Blocked boundary-positive reviews retain all false negatives. g is **0, 0.05, …, 1.00, nextafter(1,+inf)**: 22 values. Six real-stage gap candidates were frozen: stored MiniLM 8, bge 8, their equal-weight average, and the three new fits. Stored v1-extra predictions are restricted to the oracle comparison table, not real gate fitting/evaluation. Ties use model order, G1 before G2, ascending g, ascending t.
- **Bootstrap, frozen but not run:** 2,000 paired whole-review resamples, seed 20261022, stratified by sorted source and outer fold. Identical review multiplicities across candidates, with model, gate, g and t reselected within every resample. Two-sided 95% inverse-CDF percentile interval (2.5/97.5 percentiles); uncapped lower endpoint ≥0.75 is the PASS condition. Capped results would be reselected using 5% of each resample's single-review population. Conditional on fixed fits, not a retraining/seed bootstrap.

Early-stop and final stop-rule text copied verbatim into the protocol from PLAN-014:

   - **Early stop:** if no model's oracle-gated F1 with no limit reaches 0.75 (point estimate),
     stop here. A real gate cannot be expected to beat a perfect one.

5. **Stop rule.** Pass only if the best real combination's pooled F1 with no limit has a
   **paired-bootstrap 95% lower bound ≥ 0.75**. The bootstrap uses 2,000 whole-review resamples,
   seed 20261022, stratified by source and fold. The combination and both thresholds are
   reselected inside every resample, so the bound accounts for picking the best one.
   F1 at ≤ 5% false splits is reported alongside but does not decide.

The protocol also preserves the plan's budget text verbatim. Its concrete budget projection is five times the sum of the three fold-1 process-CPU measurements, plus measured non-fit CPU and a fixed 1,800-second reserve for remaining analysis/verification. Stop above 28,800 CPU seconds; never shrink the design. Remaining cost is checked again between later batches. At most three simultaneous fits, four threads each.

## TRAIN population, gate-label difference and TEST sealing

The exact registered loading path was used: `load_sources` → its `load_teacher` validation → `source_rows(api, loaded, "train")`. The existing whole-file structural validation is not separate TEST extraction or scoring. No TEST annotation outcome was separately printed, counted or inspected.

- **1,050 accepted v2 TRAIN reviews**, 350 per source; no failed TRAIN annotations.
- **1,007 mapped boundaries:** 266 Google Play, 330 Spotify, 411 Steam.
- **23,531 represented gaps**, **2,998 positive gap labels**, zero unrepresented gaps.
- **281** random-half single-point reviews form the unchanged false-split population.
- Gate positives: **580** by mapped boundaries versus **589** by two-or-more teacher points. Exactly **9** TRAIN reviews are points-multi but mapped-boundary-single; **0** differ in the opposite direction. No annotation or mapping was changed.

**Every TEST-sealing assertion held.** All new fitting and evaluation IDs, and every frozen outer/inner gate partition, are v2 TRAIN and disjoint from the hashed non-TRAIN selection IDs. Fit/held roles are disjoint and ordered outer jobs match step 1 exactly. Actual gate training/evaluation did not occur; no claim is made that an unexecuted gate run was checked. The partition assertions and synthetic isolation checks did run.

No `source_rows(..., "test")`, `score_test`, TEST receipt access, v1 annotation loading, pipeline stage, server, pull, network or paid call occurred. Model loads used offline environment flags and `local_files_only=True`. Python file-open auditing rejects network, secret/receipt opens and writes outside RUN. `scripts/train_splitter.py` was imported by file location; scripts made no `sys.path` or `PYTHONPATH` edit and imported no UT-DOM code.

## Stored-prediction sanity checks

Both passed exactly before oracle scoring, not merely to three decimal places:

| Stored model | Reproduced best uncapped F1 | Threshold | TP / FP / FN | False splits |
|---|---:|---:|---|---:|
| MiniLM 100%, 8 epochs | 0.670863309352518 | 0.67 | 746 / 471 / 261 | 62/281 |
| bge-base, 8 epochs | 0.6970509383378016 | 0.72 | 780 / 451 / 227 | 60/281 |

Existing `split_token_train.score` also reproduced the selected counts and false splits. Evidence: `RUN/sanity.json`.

## Oracle table: stored predictions

The oracle permits cuts only in reviews with at least one mapped teacher boundary. It suppresses all cuts in the 470 reviews with no mapped boundary, which include all 281 random-half singles, so capped and uncapped oracle optima are identical, each with **0/281 false splits**. No teacher information is used to alter within-review gap ranking.

| Model | Gate-free uncapped F1 | Gate-free ≤5% F1 | Oracle uncapped F1 | Oracle ≤5% F1 | Oracle t |
|---|---:|---:|---:|---:|---:|
| MiniLM 100%, 8 epochs | 0.670863 | 0.379154 | 0.714217 | 0.714217 | 0.67 |
| MiniLM + v1 extras, 8 epochs | 0.675313 | 0.475248 | 0.721763 | 0.721763 | 0.48 |
| bge-base, 8 epochs | 0.697051 | 0.536328 | 0.741797 | 0.741797 | 0.72 |
| Equal-weight MiniLM/bge probability average | 0.707273 | 0.462963 | **0.749646** | **0.749646** | 0.50 |

For the best oracle, TP/FP/FN = **795/319/212**, precision **0.713645**, recall **0.789474**. Per-source recall is Google Play **0.721805**, Spotify **0.775758**, Steam **0.844282**. These are descriptive source slices, not LOSO results. Full curves, source counts and precision/recall for every row are retained in `stored-oracle.json` and `curve-<model>.json`.

**E8's own development bar, for the owner (added from the independent review).** A perfect gate would clear E8's development bar (F1 ≥ 0.70 at ≤ 5% false splits) for every model: 0.712–0.750 at 0/281 false splits. To reach 0.70, a real gate would have to recover this share of the gap between gate-free capped F1 and oracle F1:

| Model | Share of the gap needed |
|---|---:|
| bge-base, 8 epochs | 79.7% |
| bge-base, 4 epochs | 79.6% |
| Equal-weight average | 82.7% |
| MiniLM + v1 extras | 91.2% |
| MiniLM, 2 epochs | 93.1% |
| MiniLM, 4 epochs | 95.4% |
| MiniLM, 8 epochs | 95.8% |

This is a pooled, in-sample development figure, not a reason to override the stop rule.

## Fewer epochs and determinism

All new fits use only the same 100% v2 TRAIN point. The tail column counts random-half single-point reviews containing any raw represented gap probability ≥0.99, before suppression.

| New model | Gap AP | Gate-free ≤5% F1 | Gate-free uncapped F1 | Singles ≥0.99 | Oracle uncapped F1 | Oracle ≤5% F1 | Oracle t |
|---|---:|---:|---:|---:|---:|---:|---:|
| MiniLM, 2 epochs | 0.585749 | 0.487233 | 0.671088 | 0/281 | 0.715835 | 0.715835 | 0.59 |
| MiniLM, 4 epochs | 0.629637 | 0.453447 | 0.671016 | 1/281 | 0.711959 | 0.711959 | 0.77 |
| bge-base, 4 epochs | 0.619925 | 0.539765 | 0.695009 | 19/281 | 0.741097 | 0.741097 | 0.73 |

At the selected capped gate-free operating points:

| Model | t | Precision | Recall | False splits | Google Play recall | Spotify recall | Steam recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| MiniLM 2 | 0.92 | 0.798643 | 0.350546 | 14/281 | 0.255639 | 0.384848 | 0.384428 |
| MiniLM 4 | 0.98 | 0.797500 | 0.316783 | 14/281 | 0.248120 | 0.354545 | 0.330900 |
| bge-base 4 | 0.994 | 0.785579 | 0.411122 | 14/281 | 0.330827 | 0.436364 | 0.442822 |

**Determinism passed exactly in all 15 fits:** every N-epoch loss list equals the first N losses of its stored eight-epoch fit on the same ordered fold, with no tolerance. All **50** new epoch-loss values match. The checks do not claim checkpoint-byte identity with historical intermediate epochs, which were not stored. Float64 predictions, losses, fit/worker timings, weights and start receipts are retained in `RUN/fits/<mini2|mini4|bge4>-fold<k>/`.

Fewer epochs substantially reduce the ≥0.99 tail (stored MiniLM 8: 25; stored bge 8: 40), but do not raise the uncapped or oracle ranking ceiling enough. The best capped new F1 is only 0.539765. Neither the gate-label definition nor any grid or recipe was adjusted after these outcomes.

## Gate results and stop rule

**Not run, by the frozen early-stop rule.** The pooled maximum oracle-gated uncapped point estimate is 0.7496463932107497, below 0.75. No actual G1/G2 review fit, real combination search, or 2,000-resample decision bootstrap was authorized after that result. Only their pre-freeze synthetic unit checks were exercised.

- Verdict: **EARLY STOP**.
- Paired-bootstrap 95% lower bound: **not computed / not applicable**.
- Real best combination, real capped gate F1 and real per-source gate recall: **not measured**.
- E8: **still failed under R23**; no TEST spend or promotion.

## CPU budget and wall time

Fold 1 ran first, sequentially for MiniLM 2, MiniLM 4 and bge 4. Pilot worker process CPU seconds were **201.453125**, **383.953125**, and **2,156.968750** respectively. The frozen whole-task projection, including non-fit CPU and the fixed reserve, was **15,534.546875 seconds = 4.315152 CPU hours**, below eight hours. No fit was retried, shortened or omitted.

| New model, five fits | Worker CPU hours | Sum of worker wall seconds |
|---|---:|---:|
| MiniLM 2 | 0.322335 | 307.470 |
| MiniLM 4 | 0.614232 | 570.854 |
| bge-base 4 | 3.350221 | 3,043.777 |

- **Fitting workers total:** 15,432.437500 process CPU seconds = **4.286788 CPU hours**.
- **Fitting-controller elapsed:** 2,098.572970 seconds = **34.976216 minutes**. Worker wall sums are not concurrent elapsed time.
- **Total instrumented measurement CPU through verification:** 15,482.687500 seconds = **4.300747 CPU hours**, including all workers plus preparation, synthetic checks, controller CPU, oracle/fewer-epoch analysis and verification.
- **Instrumented wall span:** **36.809279 minutes**, from 2026-10-23T05:32:26.063340+00:00 to 2026-10-23T06:09:14.620079+00:00.

Process timers include imports after the initial standard-library setup, loading, fitting, prediction and serialization. These totals exclude agent context gathering, report writing, small display commands and Ruff. They do not include prior steps' training CPU. The host was shared; these are observed costs, not isolated benchmarks. One foreground progress wait timed out; the fitting controller continued normally and was not restarted. Timings are in `timing-*.json`, per-fit `result.json`, `pilot-budget.json` and `execution-complete.json`.

## Verification and artifacts

`RUN/checks.py verify` passed. It independently reconstructs cuts using whitespace-word offsets and suppression, and boundary hits using bipartite matching. **Every per-review count at every one of the 127 thresholds matches for all seven candidates.** Oracle/gate-free choices, AP, source slices, fit recipe/thread settings, loss-prefix checks, pilot ordering, TRAIN exclusions and before/after hashes were checked from saved outputs.

Synthetic checks passed before freezing and again on the frozen final code: combined gate/threshold comparisons, retained FN on blocked positive reviews, float64/no-cut behavior, empty/top-two gap summaries, cap discreteness and tie rules, weighted whole-review resampling versus literal duplication, source/fold stratum preservation, inner selection/train-only scaling, outer-held-label/feature isolation and access-guard rejection. Synthetic fixtures are tests, not substituted real measurements.

- `RUN/verified.json`: passed; frozen hashes unchanged; 15 fits; TEST exclusions held.
- `RUN/results.json` SHA-256: `f50c5a3dcf6422028cecb41a2f288dda49c921338b90f03dbc6626ec4f2ef50f`.
- `RUN/protocol.json`, `protocol.sha256.json`, `jobs.json`, `inner-jobs.json`, `train-inputs.json`, `cache-provenance.json`.
- `RUN/synthetic-checks.json`, `synthetic-final.json`, `sanity.json`, `stored-oracle.json`, `fewer-results.json`.
- `RUN/counts-<model>.npz`, `curve-<model>.json`, per-fit float64 `predictions.json`, `weights.safetensors`, `result.json`, `started.json`.
- `RUN/execution.log`, `fit-*.log`, `verification.log`, `ruff-final.log` and timing receipts.

Final `.venv/Scripts/python -m ruff check src scripts tests` (with cache inside RUN): **All checks passed!** No repository code was changed, so the full pytest suite was not needed or run. Initial Ruff found an unrelated concurrent ISC004 in `tests/test_streamlit_app.py:456`; that owner fixed it, and intermediate/final Ruff passed. This worker did not edit it.

GitNexus impact checks were not applicable: no existing repository symbol was edited. Structural discovery used ast-grep. The shared checkout had `PLANNING/.obsidian/` untracked at entry; other writers subsequently changed UI/API/display files. This worker's only repository addition is this record. No other repository file, planning document, data artifact or earlier run folder was edited. No commit, push, branch operation, stash, reset, checkout, clean, worktree management or delegation was performed.

## Limitations and deviations

- **No protocol deviations or post-freeze script edits.** The omitted gate/bootstrap stage is the specified early stop, not a reduced experiment.
- All model/threshold numbers are development measurements on the same pooled outer predictions used for selection. They are not E8 evidence, nested evaluation, LOSO evidence, or permission to score TEST.
- The 0.75 early-stop comparison uses the unrounded point estimate. It is a procedural cutoff, not a confidence statement about being below 0.75 in the population. The margin (0.00035) is below the grid's resolution, but a perfect gate's own bootstrap lower bound is 0.732, so the final stop rule could not have passed either.
- The specified teacher-positive oracle measures allowing all mapped-boundary-positive reviews and blocking all negatives. It is not an unconstrained oracle that can selectively discard poorly predicted positive reviews. The plan's early-stop decision is applied as written; it does not prove that every conceivable gate must have lower F1. An outcome-aware oracle that blocks any review whose removal raises F1 reaches 0.771 (average), 0.763 (bge-base 8), 0.759 (bge-base 4) and 0.750 (MiniLM + extras); the rest stay below 0.75. No real gate could know which reviews those are.
- Teacher granularity includes finer distinctions than substantive topic changes; nine points-multi TRAIN reviews have no mapped boundary. Mapping and labels were left unchanged.
- The fixed grid can make capped F1 discontinuous. Fewer epochs reduce confidence saturation but do not establish calibration or a useful ranking improvement. No adaptive refinement, epoch search, new ensemble or relabeling was attempted.
- Stored v1-extra predictions reflect a different sample size and source mixture; no new extra-data fit or real gate using those predictions was performed.
- The frozen G2 design has disclosed second-order leakage; the planned bootstrap would be conditional on fixed fits and would not remove selection optimism or that leakage. Neither produced a real-data result here.
- The independent review follows.

## Independent review

**Opus, high effort, 2026-10-22. Verdict: ACCEPT with minors.** The early stop was applied exactly as written and is the correct decision.

- **Recomputed independently.** The reviewer used its own scorer: TRAIN rows only via `source_rows(api, loaded, "train")`, whitespace word indices, qualify-then-suppress, an augmenting-path one-to-one matcher, and the 127-value grid rebuilt from its definition. Every headline number matched for all seven models: gate-free and oracle F1 (capped and uncapped), thresholds, TP/FP/FN, AP, the ≥ 0.99 tails (25, 24, 40, 22, 0, 1, 19), per-source recall, and the population counts (1,050 reviews, 1,007 mapped boundaries, 580 gate positives, 23,531 gaps, 2,998 positive).
- **Custody.** The order was synthetic checks 05:32:27, protocol frozen 05:32:42, sanity 05:32:58, oracle 05:33:05, first fit 05:33:22 (UTC). All 132 hashed files are unchanged: 12 code files, 5 owned inputs, 57 references, 33 inputs and 25 models. The plan file is unchanged too. Jobs equal step 1's 100% jobs. Each recipe equals step 1's except for epochs. All 50 loss values equal the stored 8-epoch prefixes exactly.
- **TEST sealing.** The worker's TRAIN snapshot is identical to the reviewer's own `source_rows(..., "train")` load, and every fit and held-out ID is TRAIN.
- **Budget.** The projection was 15,534.55 CPU s and the workers used 15,432.44 s, 4.30 of 8 CPU hours in total, with at most 3 fits at once.
- **Biases in the oracle comparison:**
  - *Biased high:* thresholds are picked on the same pooled predictions they are scored on, and the 9 points-multi reviews with no mapped boundary are blocked for free.
  - *Biased low:* the frozen grid (a finer grid gives 0.7511), and the outcome-aware oracle above.

  The plan's own paired bootstrap, run on the perfect gate, gives a 95% lower bound of 0.732, below 0.75.
- **Findings, applied by the orchestrator:**
  - should-fix 1: the margin caveat (Verdict and Limitations);
  - should-fix 2: the E8 development-bar fact (after the oracle table);
  - minors 3–5: "registered" wording, the 470-review oracle wording, the outcome-aware figures.

  Minor 6 is noted here: the record's total CPU (15,482.6875 s) differs from `verified.json` (15,482.28125 s) by 0.4 s. That is the final timing receipt, written after `verified.json`.
- **Reviewer's scratch files:** `C:/Users/Hao Guo/.claude/delegations/unwrap2-p014-review/`.
