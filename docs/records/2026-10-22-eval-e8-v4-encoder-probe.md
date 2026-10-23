# E8 v4 encoder probe — PLAN-012 change 22, step 2

Date: 2026-10-22 (Pacific). Owner decision R18. TRAIN-only development
measurement, not a registered E8 attempt. No splitter artifact was registered,
promoted or deployed. V2 TEST remains sealed.

## Answer and recommendation

The larger encoder improves the point estimate of capped F1, but does not meet
the pre-registered evidence rule for a material gain:

- MiniLM → bge capped F1: **0.379154 → 0.536328**, paired change **+0.157174**,
  95% interval **[-0.013921, +0.273883]**. The interval crosses zero.
- Best uncapped F1 on the frozen grid: **0.670863 → 0.697051**, change
  **+0.026188**, interval **[+0.008449, +0.046287]**. This is a positive ranking
  improvement, but below the pre-registered +0.03 materiality threshold.
- Gap AP: **0.630490 → 0.637208**, change **+0.006718**, interval
  **[-0.012385, +0.025869]**.

**Q1: NO MATERIAL GAIN**, by the frozen rule. This does not mean that bge has no
benefit: its observed capped-F1 gain is substantial but uncertain under the
specified bootstrap, and its uncapped gain is positive but smaller than the
fixed materiality requirement. Neither criterion may be changed after scoring.

**Q2: no TEST spend warranted.** Even the optimistic capped F1 is only 0.536328,
not ≥0.70. The frozen-grid uncapped result is also below 0.70. These are
necessarily development numbers, not E8 evidence. No LOSO experiment was run.

Recommendation: do not launch a registered E8 attempt with this encoder/recipe,
and do not infer that another encoder-size increase will solve the problem.
That conclusion holds for this recipe only. The recipe was tuned for MiniLM:
bge's training loss over the last three epochs falls to about 0.041–0.047,
against about 0.10–0.12 for MiniLM, and its single-topic tail at ≥ 0.99 grows
from 25 to 40. Calibration and epoch count were not tested.
Return to the owner with a separately registered TRAIN-only investigation of
substantive topic boundaries versus elaborations, consequences and rhetorical
asides. The hard-negative audit below supports that direction, not wholesale
relabeling to remove false positives. Any changed annotation policy, loss,
training recipe or direct Gemini splitter comparison requires its own decision
and registration; none was performed here. Keep v2 TEST sealed until a candidate
has a credible development margin and passes the required registered gates.

## Frozen protocol, code and encoder custody

Run folder (RUN throughout):

`C:/Users/Hao Guo/.claude/delegations/unwrap2-p012c22-astra-2/`

Step 1 was read-only:

`C:/Users/Hao Guo/.claude/delegations/unwrap2-p012c22-astra-1/`

Protocol frozen: **2026-10-23T00:48:16.163655+00:00**.
First fit-start receipt: **2026-10-23T00:48:33.104512+00:00**.
`RUN/protocol.json` SHA-256, also in `protocol.sha256.json`:

`12c6d64d52144932454b0339d1e29a0da5a4b5efb8c40d8202ca6d5cfeac4301`

Unlike step 1, **all fitting, analysis and synthetic-check/verification scripts
were hashed before the first fit**. The final versions passed their synthetic
checks before freezing and again at final verification. No script was edited
after freezing; there was no post-fit analysis deviation.

| Hashed script/module | SHA-256 |
|---|---|
| RUN/experiment.py | 599ea2437e380f2cdacdab11f2d883663b40462df489d43ab944b7a7117d64ad |
| RUN/analyze.py | caacc3f05f2af5816ec1791949adce0f0243b5ad55e024acd66a3fd8dc979604 |
| RUN/checks.py (synthetic checks and independent recomputation) | fdd9523eaa961c037a84ad8f3ce9e19e63a4a43afb8ea5dc3c84141231de83ac |
| scripts/train_splitter.py | 0d87216e8de1d4f44ec0e02d42dda72aeaac6271fa766000dc59c63d1e581b63 |
| src/unwrapathon/ingest/split_token.py | c86284a501a6c442256eb44b5fec8d4e9643f9180bc08d71aaca0c7a5ff882b7 |
| src/unwrapathon/ingest/split_token_train.py | 2cde16d1502ff5eb90474db445f56420bbda013dee7e419bef1a63ecc621b4c5 |
| src/unwrapathon/ingest/split.py | dd1fc7d85b79b4a511d998426223edc8ae7de5db9980bbbcb08632aff4df4f02 |
| src/unwrapathon/ingest/normalise.py | 03be7064f1699dd263eb9075a56a26a8234b4a38875ea6300a88fe6defae6787 |

The protocol also pins teacher/selection/record inputs, ordered jobs, the private
TRAIN snapshot, step 1's scripts/protocol/results, its 75%/100%/extra predictions,
and its five 100% weights. Before/after checks found those hashes unchanged.

Encoder: **BAAI/bge-base-en-v1.5**, MIT; approved revision
`a5beb1e3e68b9ab74eb54cfd186867f64f240e1a`.
Provenance: `C:/Users/Hao Guo/.claude/delegations/unwrap2-p012c22-encoder/download.md`.

| Encoder/tokenizer item | SHA-256 |
|---|---|
| Initial model.safetensors | c7c1988aae201f80cf91a5dbbd5866409503b89dcaba877ca6dba7dd0a5167d7 |
| tokenizer.json (file bytes) | d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66 |
| Tokenizer semantic hash (both encoders) | 66854eac0051205f3bc495b01f6e3db009bf68ae4357305b44d34019134e42f7 |

Config, vocabulary, special-token and tokenizer-config files are additionally
hashed in the protocol. Bge is a 12-layer, 768-wide BERT; the fitted encoder plus
gap head has **109,483,777 parameters**. Libraries match step 1:
**torch 2.14.1+cpu, transformers 5.20.2**.

### Pre-fit cache repair, not a recipe change

The first preparation failed because the approved local bge snapshot had no
`refs/main`; the existing name-based offline loader could not find it without
an explicit revision. No fit or protocol existed then. The failure log is
retained as `prepare.log`.

Public cached files were copied into **RUN/hf-cache**, with a private `main`
reference pinned to the approved revision. MiniLM's cached files were likewise
copied for tokenizer checking. Every copy was hash-checked. This leaves the
recipe's literal encoder name unchanged and avoids repository monkeypatches,
global-cache writes or downloads. The final preparation and synthetic checks
were repeated before registration; initial check evidence is retained separately.
`cache-provenance.json` records the original cached source hashes.

All model/tokenizer loads use `local_files_only=True`, with
`HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1`. The MiniLM-specific deployment
`encoder_hash()` and `validate_weights()` were not used for bge. No deployment
schema or pin was bypassed or changed.

## Design, tokenizer equivalence and TEST sealing

The fitting recipe is an exact copy of change 19 / Amendment 1, with **only
`encoder` changed**: 8 epochs, learning rate 3e-5, batch 8 windows, maximum
128 tokens, overlap 32, positive weight 3, dropout 0.1, weight decay 0.01,
gradient clipping 1.0. Seed 42 resets per fit, four torch threads,
deterministic CPU and eager attention. No recipe search, early stopping,
learning-rate adjustment, feature change or inner fitting was performed.

`scripts/train_splitter.py` was imported by file location, without `sys.path`
changes or a populated `PYTHONPATH`. The unchanged loading path was
`load_sources` → `load_teacher` → `source_rows(api, loaded, "train")`.
The original loader performs whole-file structural validation; no TEST outcome
was separately extracted, printed, counted or inspected.

- **1,050 accepted v2 TRAIN reviews**, 350 per source. No v1 extras in any fit.
- Five exact ordered 100% fit/held lists copied from step 1's `jobs.json`, with
  equality asserted both against that file and regenerated source-stratified
  seed-42 folds. Each fit has **840 reviews** (280 per source); each held set has
  **210** (70 per source). Every TRAIN review is held exactly once.
- Mapped teacher boundaries: Google Play **266**, Spotify **330**, Steam **411**;
  **1,007** pooled. No annotation or mapping was changed.
- **Tokenizer equivalence passed before fitting**: identical per-review ordered
  gaps and identical windows, token IDs, assignments and adjacent token indices.
  **23,531 represented gaps; 2,998 positive gap labels; 0 unrepresented gaps**.
- The false-split population is the **281 random-half single-point TRAIN
  reviews**. All tail/recurrence diagnostics use this same population, not all
  detector-half singles.
- **Every TEST-sealing assertion held** before fitting, in each fit, during
  analysis and at final verification: no non-TRAIN selection-ID hash appears in
  any fit or evaluation set; fitting and held sets are disjoint and TRAIN-only.
  No `source_rows(..., "test")`, `score_test`, TEST prediction, TEST metric or
  TEST receipt access occurred. V1 extra-model predictions were read only to
  identify the required recurring TRAIN cases; no v1 extra training was done.
- The runner refuses network connections, secret/receipt opens and Python file
  writes outside RUN. Temporary files and caches are in RUN. No pipeline,
  server, data pull, paid call or model download was run.

### Metrics and fixed decisions

Gap AP pools all held gap scores with the existing ±1-word labels. Boundary
F1 uses one-to-one matching within one word, float64 probabilities, the same
**127 thresholds**, and qualify-then-suppress within two words. Exact F1 ties
choose the lower threshold.

The primary threshold maximizes pooled boundary F1 subject to ≤5% false splits
(**at most 14 of 281**). It is selected on the **same pooled outer predictions**
used to evaluate it: optimistic calibration, identical to step 1, not nested CV
and not E8 evidence. The paired MiniLM baseline is step 1's stored 100% point,
not change 19's differently calibrated registered CV result of approximately 0.400.

Paired whole-review bootstrap: **2,000 resamples, seed 20261022**, stratified by
source and outer fold, with identical review multiplicities for both encoders.
Reselect capped and uncapped thresholds in every resample; the cap remains 5%
of that resample's random-single population. AP is recomputed using the same
whole-review multiplicities. Intervals are 2.5/97.5 inverse-CDF percentiles,
as in step 1. Uncertainty is conditional on these fixed fits, not a retraining
or seed bootstrap.

- **Q1:** HELPS iff capped-F1 change ≥+0.05 and its paired 95% lower bound >0;
  otherwise RANKING ONLY iff uncapped-F1 change ≥+0.03 and its lower bound >0;
  otherwise NO MATERIAL GAIN.
- **Q2:** a registered E8 attempt is warranted only if optimistic capped F1
  ≥0.70. This is never automatic permission to spend TEST.

## Pilot, budget and execution cost

Fold 1 ran alone before any other fit. Measured worker CPU includes imports,
loading, fitting, inference and serialization; the trainer's optimization-loop
counter is also retained separately.

- Pilot: **4,252.828125 CPU seconds (1.181341 h)**;
  **1,068.204658 wall seconds (17.803411 min)** after worker imports.
- Five-fold projection: **21,264.140625 CPU seconds (5.906706 h)**, below the
  **12-CPU-hour** stop threshold, so the remaining four folds were permitted.
- At most **three simultaneous fits**, each four torch threads. No failed fit,
  fit retry or shortened design. Fold 5 started after fold 4 freed a slot.

| Fold | Worker CPU hours | Worker wall minutes |
|---|---:|---:|
| 1 (pilot) | 1.181341 | 17.803411 |
| 2 | 1.582400 | 23.921345 |
| 3 | 1.593203 | 24.085407 |
| 4 | 1.526862 | 23.085836 |
| 5 | 1.158963 | 17.476547 |

**Measured fitting-run total: 25,353.968750 process CPU seconds = 7.042769 CPU
hours; controller elapsed 3,520.757639 seconds = 58.679294 minutes.** Worker
wall sums are not elapsed time. Optimization loops alone total 7.000365 CPU
hours and 105.451120 wall-minutes summed across fits. Analysis separately took
13.200135 wall seconds / 12.984375 CPU seconds. Preparation, final verification
and report-writing are not included in the fitting-run total. A foreground
progress observer timed out once; the controller continued and was not restarted.
The host was shared, so these are observed costs, not isolated benchmarks.

## Primary results and paired comparison

All values pool identical held TRAIN reviews. Source slices below are **not LOSO**.

| Metric | MiniLM 100% | bge-base 100% |
|---|---:|---:|
| Gap AP | 0.630490 | 0.637208 |
| Capped boundary F1 | 0.379154 | 0.536328 |
| Precision | 0.791798 | 0.800789 |
| Recall | 0.249255 | 0.403178 |
| TP / FP / FN | 251 / 66 / 756 | 406 / 101 / 601 |
| Random-single false splits | 10/281 (3.56%) | 11/281 (3.91%) |
| Selected threshold | 0.997 | 0.9998 |
| Capped-F1 95% interval | [0.256289, 0.528562] | [0.423237, 0.572364] |
| Google Play recall | 0.218045 | 0.327068 |
| Spotify recall | 0.245455 | 0.436364 |
| Steam recall | 0.272506 | 0.425791 |
| Best uncapped F1 | 0.670863 | 0.697051 |
| Uncapped threshold | 0.67 | 0.72 |
| Uncapped precision / recall | 0.612983 / 0.740814 | 0.633631 / 0.774578 |
| Uncapped false splits | 62/281 | 60/281 |

| Paired bge minus MiniLM | Change | Bootstrap 95% interval |
|---|---:|---|
| Capped F1 | +0.157174 | [-0.013921, +0.273883] |
| Best uncapped F1 | +0.026188 | [+0.008449, +0.046287] |
| Gap AP | +0.006718 | [-0.012385, +0.025869] |

The baseline's stored all-grid per-review counts and its reported 100% metrics
were reproduced exactly. Its bootstrap capped-F1 interval also matches step 1.

## Secondary diagnostics (pre-registered, descriptive)

### False-split-budget frontier

Each entry is the best F1 on the original grid under the indicated integer
budget. No interpolation or new threshold search. The unused budget at some
points is a grid consequence, not an omitted fit.

| Allowed false splits k | MiniLM F1 / threshold / actual FS | bge F1 / threshold / actual FS |
|---:|---|---|
| 5 | 0.088097 / 0.999 / 2 | 0.297143 / 0.99995 / 4 |
| 6 | 0.088097 / 0.999 / 2 | 0.297143 / 0.99995 / 4 |
| 7 | 0.277732 / 0.998 / 7 | 0.297143 / 0.99995 / 4 |
| 8 | 0.277732 / 0.998 / 7 | 0.453372 / 0.9999 / 8 |
| 9 | 0.277732 / 0.998 / 7 | 0.453372 / 0.9999 / 8 |
| 10 | 0.379154 / 0.997 / 10 | 0.453372 / 0.9999 / 8 |
| 11 | 0.379154 / 0.997 / 10 | 0.536328 / 0.9998 / 11 |
| 12 | 0.379154 / 0.997 / 10 | 0.536328 / 0.9998 / 11 |
| 13 | 0.379154 / 0.997 / 10 | 0.536328 / 0.9998 / 11 |
| 14 | 0.379154 / 0.997 / 10 | 0.536328 / 0.9998 / 11 |
| 15 | 0.379154 / 0.997 / 10 | 0.536328 / 0.9998 / 11 |
| 16 | 0.432665 / 0.996 / 16 | 0.536328 / 0.9998 / 11 |
| 17 | 0.432665 / 0.996 / 16 | 0.536328 / 0.9998 / 11 |
| 18 | 0.467909 / 0.995 / 18 | 0.536328 / 0.9998 / 11 |
| 19 | 0.494970 / 0.994 / 19 | 0.536328 / 0.9998 / 11 |
| 20 | 0.494970 / 0.994 / 19 | 0.536328 / 0.9998 / 11 |
| 21 | 0.508899 / 0.993 / 21 | 0.536328 / 0.9998 / 11 |
| 22 | 0.508899 / 0.993 / 21 | 0.536328 / 0.9998 / 11 |
| 23 | 0.535283 / 0.991 / 23 | 0.587730 / 0.9995 / 23 |
| 24 | 0.535283 / 0.991 / 23 | 0.587730 / 0.9995 / 23 |
| 25 | 0.541562 / 0.99 / 25 | 0.610814 / 0.999 / 25 |
| 26 | 0.547382 / 0.989 / 26 | 0.610814 / 0.999 / 25 |
| 27 | 0.552876 / 0.988 / 27 | 0.610814 / 0.999 / 25 |
| 28 | 0.552876 / 0.988 / 27 | 0.610814 / 0.999 / 25 |
| No cap | 0.670863 / 0.67 / 62 | 0.697051 / 0.72 / 60 |

At bge's next lower grid threshold, **0.9995**, F1 rises to **0.587730** but
false splits jump to **23/281**, so that point is ineligible under the primary
cap. Relaxing the diagnostic budget to 28 still gives only **0.610814**.
Neither the coarse near-one operating region nor its favorable point estimate
is a reason to change the frozen grid after the fact.

### Confidence tail and recurring negatives

| Diagnostic | MiniLM | bge |
|---|---:|---:|
| Random singles with a gap ≥0.99 | 25/281 | 40/281 |
| 15th-largest single-review maximum probability | 0.9964612145273546 | 0.9997295989623126 |
| Overlap with the 13 recurring MiniLM singles at ≥0.99 | 13/13 | 12/13 |
| Of those 13 cut at each model's selected capped threshold | 7/13 | 4/13 |

The confidence tail is not removed: bge has more near-certain single-review
cuts, although it recovers more true boundaries at its own stricter threshold.
Its high scores are not calibrated correctness probabilities. The lone recurring
case below 0.99 for bge is Spotify record
`24c35b5d-bfd2-515a-bf4d-1265ede3d61d` (sound-quality praise); its highest score is
0.0005337719510907005. No selective removal or relabeling of that case occurred.

### Fold and source false splits at the selected capped thresholds

| Held fold | MiniLM | bge |
|---|---:|---:|
| 1 | 1/62 | 1/62 |
| 2 | 0/57 | 3/57 |
| 3 | 1/55 | 4/55 |
| 4 | 3/53 | 1/53 |
| 5 | 5/54 | 2/54 |
| Pooled | 10/281 | 11/281 |

| Source | MiniLM | bge |
|---|---:|---:|
| Google Play | 3/102 | 4/102 |
| Spotify | 3/94 | 1/94 |
| Steam | **4/85 (4.71%)** | **6/85 (7.06%)** |

Bge's pooled cap passes, but its Steam slice exceeds 5%. This is an ordinary
source slice of source-stratified CV, **not a LOSO gate result**. The registered
per-source LOSO requirements remain unchanged and unmeasured for bge.

## Recurring-single audit

Full output: **RUN/recurring-singles.md**. It contains every recurring review's
source/record ID, full raw and normalized text, complete teacher single-point
annotation, and both encoders' three top raw gaps with probability and adjacent
words. Those three gaps are not necessarily three suppression-surviving cuts.
Teacher offsets refer to raw text; model gaps refer to normalized text.

This worker's descriptive semantic assessment: **12 spurious topic cuts and
1 plausible missed topic change**. This is not independent owner adjudication,
not a relabel, not a metric correction and not part of either decision rule.
The audit notes (`audit-notes.json`, 01:00:07 UTC) were written before bge's
predictions existed (01:06:18 UTC). They judge the review text and MiniLM's
cuts; the bge columns in `recurring-singles.md` were added afterwards.

- Most cuts fragment a claim from an elaboration or consequence: boot crash →
  unplayable; helpful → productive use; best farming sim → no competition.
- Review-writing metacommentary and the personal-life joke → game-praise
  transition are discourse changes, but not clearly additional substantive
  product-feedback points. That distinction underlies their “spurious” classification.
- The plausible ambiguity is Spotify
  `d7bdb9bb-d96a-5be3-b66d-88722418ea7a`: “I like it but u gotta get premium…”
  might be split into praise and a paywall complaint; the teacher instead gives
  one mixed point. That is not established label error.

In 2 of the 13 (`1bd68a23`, `3d979b41`), the cut sits at the edge of the
teacher's only span. It separates non-feedback text (review-writing
metacommentary, a personal-life joke) from the single feedback point. In a third
(`0948392b`), the cut falls inside text outside the span. These count as false
splits under E8 but do no harm downstream; that is a question about the label
policy, not a model error.

Recurrence across encoders therefore does not establish that most teacher
singles are wrong. Any relabeling needs a separate registration and orchestrator
decision, with held-out validation rather than fixing this audited list in place.

## Verification, artifacts and scope

- `RUN/checks.py verify` **passed**. It rehashed frozen scripts, encoder files,
  inputs and step 1 references; verified all fit receipts, weights, recipes,
  eight losses, seed-setting implementation, CPU settings and pilot order;
  rechecked ordered fold equality and TRAIN-only exclusion assertions.
- Independent whitespace-gap/suppression code plus bipartite boundary matching
  reproduced **all per-review counts at all 127 thresholds for both encoders**.
  Independent tie-aware AP matched; all **2,000 paired bootstrap resamples**,
  threshold choices and intervals were recomputed. Counts/threshold choices
  match exactly; independently recomputed bootstrap AP agrees within 1e-13.
- Synthetic fixtures passed before registration and again on the final frozen
  code: cap discreteness, lower-threshold ties, no-cut sentinel, qualification and
  suppression, whole-review multiplicities versus literal duplication,
  tie-aware AP, stratification, exact decision boundaries and guard rejection.
- `ruff check src scripts tests` passed at entry and final verification, with
  its cache directed into RUN. No repository code was edited, so the full pytest
  suite was deliberately not run, as allowed by the task; the orchestrator owns it.
- **GitNexus impact checks: not applicable.** No existing repository symbol was
  edited. All authored code is new and confined to RUN. Structural lookups of
  loading, folding, matching and cutting used ast-grep. No dependency, verifier,
  pipeline code, `sys.path`, UT-DOM import or deployment artifact was changed.
- The checkout was already shared/dirty. The only repository file authored by
  this worker is this record. Existing and concurrent purity/plan/record changes
  were left untouched; a globally empty code diff is not claimed.
- No commit, push, branch, stash/reset/checkout/clean, worktree operation or
  delegation was performed.

Artifacts:

- `protocol.json`, `protocol.sha256.json`, `jobs.json`, `train-inputs.json`,
  `tokenizer-check.json`, `cache-provenance.json`, `synthetic-checks.json`.
- `fits/bge100-fold<k>/`: float64 `predictions.json`, `weights.safetensors`,
  `result.json` (eight losses, timings, model config and hashes), `started.json`.
- `execution.log`, `fit-bge100-<k>.log`, `pilot-budget.json`,
  `execution-complete.json`, `analysis.log`, `verification.log`.
- `threshold-curve-MiniLM.json`, `threshold-curve-bge.json`,
  `review-threshold-counts.npz`, `bootstrap.npz`, `results.json`.
- `recurring-details.json`, `audit-notes.json`, `recurring-singles.md`,
  `audit-summary.json`, `verified.json`.

Results SHA-256:
`6aaf1092b3c406eecd5fb50531ec9ba38773e0b0a2c34384c09c548fe60dc7b4`.

Recurring-single audit SHA-256:
`aaebc79e5e99ece7043947f3932c658c5dd7719408ca02522477d11868b47417`.

**Status: measurement complete; Q1 NO MATERIAL GAIN under the pre-registered
rule; Q2 no TEST spend warranted; no E8 acceptance or splitter promotion.**

## Independent review (Opus, high effort, 2026-10-22)

**Verdict: ACCEPT with minors.** The reviewer confirmed:

- **The freeze:** the three run scripts were last written at 00:45:21–00:47:57 UTC, the protocol was frozen at 00:48:16 and the first fit started at 00:48:33. Every recorded hash still matches.
- **Only the encoder changed:** `experiment.py:146` builds the recipe as `token.RECIPE | {"encoder": ENCODER}`, and the job lists equal step 1's 100% point.
- **The encoder copy:** the private `hf-cache` holds only snapshot files with the approved hashes and revision. There are no downloads and no global-cache writes.
- **TEST sealing:** held, as in step 1.

Its own script (numpy and sklearn only) reproduced every per-review count at all 127 thresholds for both encoders. The full 2,000-resample bootstrap intervals also reproduce exactly. Q1 (**NO MATERIAL GAIN**) and Q2 (**no TEST spend**) are correct, and the wording does not oversell the +0.157 capped point estimate.

The four minor findings are handled above:

- the recipe confound, in the recommendation;
- the timing of the audit notes, and the span-edge pattern, in the audit section;
- the Steam context, in the diagnostics below.

The reviewer's own reading of all 13 recurring reviews: 9 clearly spurious cuts, 1 plausible missed topic change (`d7bdb9bb`), 1 ambiguous (`0ad2d08a`), and the 2 span-edge cases. No label error is established.

### Post-hoc diagnostics (reviewer-computed; not decision inputs)

| Variant | AP | Capped F1 (≤ 14/281) | Best uncapped F1 | Singles with a gap ≥ 0.99 |
|---|---:|---:|---:|---:|
| MiniLM (step 1, 100%) | 0.6305 | 0.3792 | 0.6709 | 25 |
| bge-base | 0.6372 | 0.5363 | 0.6971 | 40 |
| Equal-weight average of both | 0.6702 | 0.4630 @ 0.996 (13 FS) | 0.7073 @ 0.53 (56 FS) | 22 |

- Paired against bge, the ensemble's capped Δ is [−0.347, +0.041] and its uncapped Δ is [−0.002, +0.021].
- With the cap applied per source (Google Play ≤ 5, Spotify ≤ 4, Steam ≤ 4), bge's capped F1 falls to 0.4534 at 0.9999, with false splits 4 / 1 / 3; the ensemble's falls to 0.202.
- A 31-step scan between 0.9995 and 0.99995 finds bge's best capped F1 within 14 false splits is 0.5496, so the frozen grid hides no large gain.

**Reading.** The binding limit is the uncapped ceiling of about 0.70 in every variant: 0.671, 0.697 and 0.707. That ceiling is an optimistic, pooled-threshold figure, while E8 needs F1 ≥ 0.7 after the 5% cap, measured nested and per-source LOSO. A fix for the saturated single-review tail could lift capped F1 only toward this ceiling. The levers left short of a Gemini splitter are:

- a review-level multi-topic gate (the most promising);
- calibration or fewer epochs (likely helps the capped figure, not the ceiling);
- ensembling (about +0.01 on the ceiling).

The reviewer judged these worth at most one cheap, registered, TRAIN-only attempt. Otherwise, accept E8 as failed for the student splitter, or treat the span-edge asides as a label-policy question. Recompute scripts: the orchestrator's scratchpad `c22probe-review/`.
