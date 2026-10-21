# PLAN-012 change 9: learned splitter (E8 pending)

## Pre-registration — before development measurement

Execution baseline: main, HEAD 00525860d0f469b9b537f86f47e0b9a217789ec2.
This is change 9b/9c and the cut rule only. The gain feature uses PRE-REBUILD
spotify_90d groups. No test scoring is authorised in this execution. Mixed-theme
membership (change 10), attribution (change 11), and pipeline integration (change
12) are later work. No E8 pass is claimed from development numbers.

### Teacher boundaries and coordinate system

Only accepted annotations are used; failed rows are counted, never repaired.
For each adjacent pair of points, the boundary is the START OF THE NEXT SPAN,
even if unannotated text separates the spans. Thus uncovered text belongs to the
left side. Exactly this rule applies to labels, oracle coverage and scoring.
Use the ingestion normalise function, not the verifier normaliser: normalise the
whole content_raw, its prefix and its suffix at that raw start. Require the whole
to equal stored content and both sides to agree with the corresponding content
slices, allowing only the normaliser's trimming of boundary whitespace. The
mapped offset must be a non-first whitespace-delimited word start. Non-mappable
boundaries are excluded and counted; no nearest-word repair. Offsets are Python
Unicode code points into content (D2), never UTF-8 bytes. Count polarity changes
between adjacent teacher points, including transitions to/from mixed.

### Candidate rule and oracle gate

Start with detector 9a's unchanged top 8: Unicode punctuation prior plus word-count
balance, descending fast score then ascending offset. Before fitting, measure on
TRAIN the fraction R of mapped boundaries within one word of a candidate. Report
both this coverage and maximum one-to-one matching coverage. An optimistic F1
upper bound is 2R/(1+R), assuming perfect precision. Only if this is below 0.7,
try top 16, top 32, then every word gap, in that order; choose the first whose
upper bound reaches 0.7. The exact-matching upper bound must also reach 0.7.
This TRAIN-only decision and its numbers are written before model fitting and
before any test scoring. No vocabulary rules or outcome-driven feature changes.

### Features, fitting and cuts

Each candidate has:
1. The unchanged 9a gain: independently CLS-encode stripped left and right halves
   and the whole with canonical single_text_v1, then centre/normalise against the
   corpus mean and maximise the two-DIFFERENT-group average minus whole best fit.
2. Cosine between the means of whole-review contextual token states on each side
   of the gap; special tokens are excluded using tokenizer offsets.
3. 32 principal components of the first token state overlapping the right-hand
   word. Fit PCA only on training candidates (full SVD, no whitening).

Token states use the same cached model with one text per forward pass, eval-mode
SentenceTransformer.encode(output_value='token_embeddings'); the embedding
wrapper's encode method is unchanged. Tokenizer offsets must align with returned
states; candidates outside token coverage are excluded and counted, not assigned
invented features. Text-vector memo lookups use the detector's exact canonical
JSON digest of [model_name, encoding_scheme, text]. Open detector.sqlite read-only;
write new vectors/features only under data/cache/splitter.

Positive label: candidate word index is within one word of any mapped teacher
boundary. Boundary model: StandardScaler then LogisticRegression(C=1,
class_weight='balanced', solver='lbfgs', max_iter=2000, tol=1e-6, random_state=42).
Polarity model: StandardScaler then the same logistic regression without class
weighting, on independently encoded raw teacher-span CLS vectors plus numeric
review stars (1–5). Join stars in the script by provenance.external_id to raw
metadata.score; missing/conflicting/invalid ratings fail closed. Mixed is a
separate fourth class, not dropped or relabelled. Report the TRAIN class balance.

Cut EVERY candidate iff p_boundary >= 0.5 AND gain >= m. No extra suppression,
word-count floor or best-gap-only rule. Return exact content slices/offsets.
The fixed m grid is i/40 for integer i=-80,...,80 (inclusive -2 to 2, step 0.025).
Choose the smallest m with <=5% false splits on accepted RANDOM/TRAIN single-point
reviews only; a false split is any cut in such a review. If no grid value qualifies,
fail rather than invent a threshold. Report numerator, denominator and the grid
curve. This calibration is resubstitution; it is explicitly not E8.

Development CV: five shuffled KFold splits of sorted TRAIN review IDs, seed 42.
All candidates and spans from one review stay together. Fit PCA, scalers, both
students and m on each fold's fitting reviews only. Report pooled out-of-fold
one-to-one boundary F1 both before and after each fold's m gate, fold results,
polarity accuracy and macro-F1 over the four classes, and OOF false-split rate.
Final models and final m use all TRAIN only. No hyperparameter search.

The teacher splits finer than topic changes (45.1% random multi-point versus the
plan's 11% praise-then-turn). The gain gate may make F1 >=0.7 hard to reach; neither
that bar nor teacher labels will be changed to make the result pass.

### Test protocol — NOT RUN here

--score-test must atomically create data/cache/splitter/test.started.json with
exclusive creation before scoring or encoding any test example; an existing
receipt refuses a second run, including after interrupted scoring. Params and
all training-input hashes must still match. Pre-rebuild params refuse scoring;
the orchestrator must rebuild and retrain first. Training refuses after a receipt
exists, preserving the evaluated artifact. The receipt is never deleted by code.

Boundary precision/recall/F1 use maximum one-to-one matching of sorted cut word
indices to teacher boundary indices at distance <=1. Extra nearby cuts are false
positives, not multiple hits for one boundary. F1 bar >=0.7. Report unmappable
boundaries and failed rows. Test random-half single-point review false-split rate
bar <=5%. Polarity accuracy/macro-F1 are supplementary, no new acceptance bar.

Synthetic joins: use accepted single-point TEST reviews with exactly one usable
topic-group membership from the pinned theme/group snapshot. Exclude ambiguous,
noise and empty texts and report exclusions. Remove only leading/trailing Unicode
punctuation and whitespace from each component; retain internal text. Enumerate
ordered pairs of distinct reviews from different groups, rank by SHA-256 of the
canonical JSON [42, left_record_id, right_record_id], tie-break by IDs, take the
first 100 (or all if fewer). For each pair make BOTH left + '. ' + right and
left + ' ' + right. A hit is any cut within one word of the right component's
start; report recall overall and for each separator, plus extra cuts. Recall bar
>=0.8. This generator is fixed now, without examining test outcomes.

Named cases (reported even on failure):
- 'thank you to the devs for the help. app is working once again': no cuts.
- 'nice songs but too much adds': should cut (report all offsets and parts).

Mixed themes: fewer themes with >=30% opposite-polarity member blocks (change 10,
PENDING). Attribution: zero final OUTSIDE_MEMBER_SPAN citations (change 11,
PENDING). These are unchanged E8 bars, not implemented or evaluated here.

## Impact and scope

GitNexus repository Unwrapathon: index 108593c, HEAD 0052586 (stale).
impact detect_review and impact build_group_space both returned UNKNOWN / target
not found. ast-grep confirmed definitions, annotation-script imports/calls and
test callers. No existing detector symbol is changed. The narrow write allowlist
excludes .gitnexus, so the index is not refreshed. New token-state code lives in
split.py; embed/model.py and Embedder.encode remain untouched. No verifier,
contracts, annotation script, planning files or input caches are edited.

## Development results (TRAIN only, not E8)

Completed --train offline; all measurements below are development, NOT E8.
Candidate oracle and decision were written before fitting in
data/cache/splitter/candidate_registration.json. Full development statistics,
fold membership, margin curve and input/source fingerprints are retained in
data/cache/splitter/development.json and params.json.

| Measurement | Observed |
|---|---:|
| Selected / accepted / failed excluded, all splits | 1,300 / 1,299 / 1 |
| Teacher boundaries, all accepted rows | 1,307 |
| Polarity-changing boundaries, all accepted rows | 654 / 1,307 (0.5003825554705432) |
| Selected records with content_raw != content, all splits | 4 |
| Accepted TRAIN reviews | 999 |
| TRAIN boundaries / mapped / excluded | 1,031 / 1,016 / 15 |
| TRAIN polarity-changing boundaries | 514 / 1,031 (0.498545101842871) |
| TRAIN point classes | positive 929; negative 971; neutral 109; mixed 21 |
| Top-8 oracle coverage and one-to-one coverage | 862 / 1,016 (0.8484251968503937) |
| Optimistic oracle F1 ceiling | 0.9179978700745475 |
| Candidate decision | retain top 8; no expansion authorised by the oracle rule |
| Chosen m | 0.075 |
| TRAIN random single-point false splits | 11 / 269 (0.040892193308550186) |
| Excluded token-coverage candidates | 0 |
| Detector memo hits / new CLS text encodings | 17,087 / 765 |
| Whole-review token forward passes | 999 |

Every excluded TRAIN boundary starts inside a whitespace-delimited word, for
example after punctuation without a following space or after an opening bracket.
These are not necessarily alphanumeric mid-word edges, so the teacher record's
zero mid-word-edge count is consistent. The registered no-snapping rule excludes
them. A separate mapping-only audit of all accepted annotations found 19 excluded
boundaries in total; it did not encode, predict or score TEST examples.

The immediately lower grid value m=0.05 produces 17/269 false splits
(0.06319702602230483); m=0.075 produces 11/269. Monotonicity of the cut gate and the
saved complete grid curve establish that 0.075 is the smallest qualifying value.
Mixed remains a separate fourth polarity class, with only 21 TRAIN examples.

### Five-fold, review-grouped out-of-fold results

| Metric | Gated boundary student | Before gain gate |
|---|---:|---:|
| TP / FP / FN | 433 / 1,403 / 583 | 651 / 2,372 / 365 |
| Precision | 0.23583877995642702 | 0.21534899106847502 |
| Recall | 0.42618110236220474 | 0.640748031496063 |
| Boundary F1 | 0.30364656381486677 | 0.3223570190641248 |

Polarity accuracy: 0.865024630541872. Four-class macro-F1: 0.5764935690407389.
OOF random-single false-split rate: 11/269 (0.040892193308550186).
Fold m values are all 0.075; fold boundary F1 values, rounded by the CLI, are
0.321192, 0.330373, 0.302829, 0.280374 and 0.280510.

The boundary student is weak under the registered every-qualifying-gap rule:
nearby positives can emit multiple cuts, but one-to-one scoring credits only one
per teacher boundary. The gain gate reduces recall further. About half the
teacher boundaries do not change polarity. F1 >=0.7 is difficult here even though
the candidate oracle does not make it mathematically unreachable. No bar,
hyperparameter, teacher label, candidate count or suppression rule was changed
after observing these results. This is not an E8 pass.

### Verification and execution stop

- Focused command: `73 passed in 24.25s`, including unchanged annotation tests.
- Ruff: `All checks passed!`.
- ast-grep `import re` against split.py: no matches (exit 1).
- A real cached-model probe produced identical repeated token-state arrays and
  identical repeated CLS embeddings; token offsets aligned, shape (7,384), finite.
- Initial focused run had two fixture failures: toy adjacent gaps also exceeded
  the fixture's 0.25 margin. Measured toy gains were 0.2672348678387094 adjacent
  versus 0.2928932188134524 at the join; the toy-only margin became 0.28. Production
  training, grid, cut rule and pre-registration were unchanged.
- Full suite: `1 failed, 978 passed, 1 skipped, 15 warnings in 158.65s (0:02:38)`.
  Failure: tests/test_contracts.py::test_enums_match_spec, unexpected enum member
  OUTSIDE_MEMBER_SPAN introduced by another active session. Warnings were UMAP
  precomputed-kNN transform support and sklearn's future HDBSCAN copy default.

CONCURRENT-WRITER-HARD-STOP: the initial checkout had only the untracked
PLANNING/.obsidian/ directory. During verification, foreign changes appeared in
contracts.py, verify/verifier.py, label/report/group code, frontend code and tests.
Process discovery at 2026-10-21T15:34:06Z found active change-11 Hermes launcher
PID 47956 / Python PID 60100, task span-level attribution, model gpt-6.1-sol,
usage-file delegation unwrap2-p012c11-sol-1. This matches the foreign edit scope;
per-file OS writer attribution was not available. No process was killed, and no
foreign file was edited or reverted. Evidence is saved in
data/cache/splitter/CONCURRENT-WRITER-HARD-STOP.json. Implementation was paused;
only this requested record and stop evidence were finalized afterward.

The task's exclusive-checkout premise was false. Whole-repository verification
is NOT GREEN. Confirm the concurrency arrangement or restore exclusive access,
resolve the enum expectation in its owner's scope, then rerun verification.

params.json SHA-256 at this stop:
cb7b010cf1989f5829f8425b806b54dfcd470b2199a888744aa45fe4304aeda2.

## Test split (scored once, after the rebuild)

PENDING. --score-test has not been run. No real test receipt is created by this
execution. Retrain against rebuilt groups before the orchestrator's single score.

## Orchestrator note on the execution stop

The "exclusive checkout" premise in the brief was the orchestrator's error. PLAN-012 change 11 had been started concurrently on disjoint files (contracts, verifier, label, report, group, web). The stop was correct and harmful to nothing:
- The review confirmed that the cached best gain and gap match `detector.jsonl` exactly on all 999 train reviews, so the group space was the detector's.
- The one full-suite failure was change 11's enum test, which the orchestrator fixed with that change.
- With both changes in the tree, the full suite passed (979 passed, 1 skipped).

## Review notes, attempt 1 (Opus, high effort)

Verdict: **PASS WITH MINORS**: no correctness or leakage bugs. The reviewer confirmed:
- PCA, the scaler, both students and m are fitted inside each fold, and folds are split by review.
- m uses only the fitting folds' random-half single-point reviews.
- Scoring is a correct maximum one-to-one match within ±1 word.
- Labels and scoring use the same next-span-start rule.
- The change-8 detector functions are unchanged.

**The development F1 of 0.304 is a real measurement.** The causes of the 1,403 out-of-fold false positives:

| Cause | Share |
|---|---|
| Extra cuts near a boundary, because there is no suppression | 41% |
| Cuts far from any boundary in multi-point reviews | 41% |
| Single-point reviews in the detector half, which the m gate does not see | 16% |
| Single-point reviews in the random half | 2% |

The candidate-level AUC is 0.707.

Variants the reviewer ran on the same five train folds (m recalibrated in each fold):

| Variant | P | R | F1 | Out-of-fold false-split rate |
|---|---:|---:|---:|---:|
| Attempt 1 (balanced LR, p ≥ 0.5, no suppression) | 0.236 | 0.426 | 0.304 | 4.1% |
| Unweighted LR, p ≥ 0.5 | 0.505 | 0.153 | 0.234 | 0% |
| Balanced + suppression within 2 words | 0.396 | 0.391 | 0.394 | 4.1% |
| Unweighted + suppression within 2 words + threshold by nested CV (0.3) | 0.440 | 0.433 | 0.437 | 4.5% |

**The best train-CV F1 with the plan's features is about 0.44, against E8's `[assumed]` bar of 0.7.** That makes the bar an owner decision: relax it, redefine teacher boundaries (for example polarity or topic changes only), or approve new boundary features. It is item 8 on the owner review page.

Minor findings, addressed in attempt 2:
- the input fingerprint should include `verify/verifier.py`, `themes/groups.py` and `group/`;
- teacher counts should be train-only, or labelled as covering all splits;
- the named no-cut test is vacuous under the stub encoder;
- `token_states` has no offset-alignment or determinism test;
- `test_train_splitter.py:90` has a dead branch.

The 15 unmapped boundaries all start inside a whitespace-delimited token (for example `this...|you`). They are true misses under any word-gap rule.

## Attempt 2: pre-registration

Registered before new measurements. This attempt uses the same pre-rebuild group
snapshot and TRAIN reviews as attempt 1. The test split remains PENDING until
after the rebuild and a retrain; `--score-test` will not be run here.

### The one production rule change: suppression

First qualify gaps with p_boundary >= 0.5 AND gain >= m. Visit qualifying gaps
by descending p, breaking ties by earlier character offset. Keep a gap only if
it is more than **2 words** from every already-kept gap. Distance uses indices
in the full whitespace-delimited word list, not candidate ranks or characters.
Return kept offsets in text order. The window is fixed and will not be tuned.

Everything else remains attempt 1: balanced LR, p >= 0.5, top-8 candidates,
features, PCA, label tolerance, one-to-one scoring, and the i/40 margin grid
(-2 through 2). Apply the <=5% random-TRAIN-single-point false-split rule to
the suppressed cuts at each m. Suppression always retains at least one qualifying
gap, so it cannot change whether a review has any cut, only the cut count.

### Owner-decision diagnostics: not the registered rule

Exploratory TRAIN CV only, on the same five review-grouped outer folds (shuffled
KFold, seed 42). Report pooled OOF precision, recall, F1 and false-split rate:

- (a) Unweighted LR with suppression; threshold from {0.3, 0.4, ..., 0.9}
  chosen by nested four-fold shuffled KFold (seed 42) inside each outer fitting
  fold. Maximise pooled inner-held boundary F1 after suppression and the m gate;
  exact ties choose the lower threshold. Fit PCA/scaler/LR and calibrate m on
  inner fitting reviews only, then refit on the outer fitting reviews and
  recalibrate m at the selected threshold. No outer-held outcomes select it.
- (b) Polarity-change boundaries only: retain only adjacent teacher-point pairs
  whose polarity labels differ (including transitions to/from mixed), with the
  unchanged next-span-start mapping and unmappable exclusions. Use this target
  for BOTH candidate labels and boundary scoring. Keep balanced LR, p >= 0.5,
  features, top 8, suppression and the m rule unchanged.
- (c) Combine (b)'s labels/scoring with (a)'s unweighted LR and nested threshold.

For all variants, m calibration and reported OOF false-split rate use original
random-half single-point reviews, not multi-point reviews relabelled as having
zero polarity changes. Keep all accepted TRAIN reviews in all folds. Diagnostics
do not replace the registered model in params.json. No test row may enter any
fit, calibration, threshold search, or diagnostic score.

### Artifact and regression checks

Preserve attempt-1 development and parameter artifacts before replacement.
Teacher summary counts in the new development.json are TRAIN-only and labelled
as such; historical all-split counts remain explicitly labelled. Extend source
fingerprints to verifier.py, ingest/spans.py, themes/groups.py and every Python
module recursively under group/. No group-building behaviour changes.

Add suppression ordering/window/gate tests, a non-vacuous named no-cut fixture,
and cached canonical-model token-offset/special-token/bitwise-repeatability
coverage. Verify nested fitting isolation, polarity-only target consistency,
fingerprint coverage and existing annotation callers. Run focused/full pytest,
Ruff, the offline trainer, and the split.py structural prohibition check.

## Attempt 2: results

Offline training completed against the same PRE-REBUILD snapshot. These are
TRAIN development figures, not E8 test results. The test section remains PENDING;
no `--score-test` run, real test receipt, or test-results artifact was created.

### Registered rule versus attempt 1

| Pooled five-fold TRAIN CV | Attempt 1 | Attempt 2, registered suppression |
|---|---:|---:|
| TP / FP / FN | 433 / 1,403 / 583 | 397 / 605 / 619 |
| Precision | 0.235839 | 0.396208 |
| Recall | 0.426181 | 0.390748 |
| F1 | 0.303647 | 0.393459 |
| OOF random-single false splits | 11/269 (4.089219%) | 11/269 (4.089219%) |
| Final m / each fold's m | 0.075 | 0.075 |

Attempt-2 fold F1 values: 0.433566, 0.417476, 0.380952, 0.369565,
0.359897. Suppressed predictions before the gain gate have P 0.354081,
R 0.593504, F1 0.443545 (603 TP, 1,100 FP, 413 FN). This ungated number is
informational, not a replacement rule. Polarity accuracy remains
0.865024630541872 and four-class macro-F1 remains 0.5764935690407389.

### Owner-decision diagnostics — not the registered rule

| Exploratory TRAIN CV variant | P | R | F1 | OOF random-single false-split rate |
|---|---:|---:|---:|---:|
| (a) Unweighted LR + suppression + nested threshold | 0.440440 | 0.433071 | 0.436725 | 12/269 (4.460967%) |
| (b) Polarity-change labels AND scoring + balanced LR + suppression | 0.280156 | 0.569170 | 0.375489 | 16/269 (5.947955%) |
| (c) Polarity-change labels AND scoring + unweighted LR + suppression + nested threshold | 0.511568 | 0.393281 | 0.444693 | 2/269 (0.743494%) |

Outer-fold thresholds: (a) [0.3, 0.3, 0.3, 0.3, 0.3]; (b) fixed 0.5;
(c) [0.3, 0.3, 0.3, 0.4, 0.3]. Outer-fold m values:
(a) [-2, 0.025, -2, -2, -2]; (b) [0, -0.05, 0, 0.025, -0.075];
(c) [-2, -2, -2, -2, -2]. All inner folds and threshold curves are saved.
The polarity-only target has 514 TRAIN boundaries, 506 mapped and 8 excluded.
It is a different target, so its F1 is not a like-for-like improvement on E8.

**No variant reaches E8's 0.7 boundary-F1 bar.** Variant (b) also exceeds the
5% OOF false-split bar, despite fitting-fold calibration passing. The best
exploratory F1 is 0.444693; the registered F1 is 0.393459. The owner's boundary
definition/features/bar decision remains open; no diagnostic is promoted.

### Counts, preservation and verification

- New teacher counts are TRAIN-only: 1,000 selected, 999 accepted, 1 failed;
  1,031 boundaries, 1,016 mapped, 15 excluded; 514 polarity changes; one TRAIN
  record differs between raw and normalised content. Historical 1,300/1,299/1,
  1,307 boundaries, 654 polarity changes and four differing records cover ALL
  splits, including TEST. The byte-preserved attempt-1 development artifact's
  `teacher` field is that historical all-split summary, not a TRAIN summary.
- Top 8 retained: 862/1,016 oracle hits, optimistic F1 ceiling
  0.9179978700745475. No candidate expansion or window tuning occurred.
- Audit of saved artifacts: current source/input hashes match params and
  development; every registered fitted model parameter, group-space value,
  candidate limit, m and grid equals attempt 1. All 999 TRAIN feature caches
  are bitwise identical to their attempt-1 counterparts. Outer review folds
  match attempt 1; nested folds are disjoint and contain only outer-fit TRAIN IDs.
- Attempt 1 is preserved byte-for-byte as `params_attempt1.json` and
  `development_attempt1.json`; the latter's SHA-256 is
  `05655add39ff8f35b081c3712840b23baae467b6336165df349daeba254c7c58`.
  The preserved params hash still matches the attempt-1 stop hash above.
- New `params.json` SHA-256:
  `5026fc380f565e5d6f4bd8c8260f01d774ff40e77ca44a2f5ed5047f543a3765`.
  New `development.json` SHA-256:
  `23429c141d8e8a6fbfaf8b503a3ce9b9ba4c441f8d8e0f43c06d930103296239`.
- Focused pytest: `83 passed in 22.06s`, including annotation tests and the
  real cached canonical-model token test. Full pytest:
  `991 passed, 1 skipped, 15 warnings in 156.63s (0:02:36)`.
  The skip is the opt-in live test; warnings are the existing UMAP/HDBSCAN ones.
- Ruff: `All checks passed!`. The initial invocation used invalid
  `RUFF_NO_CACHE=1`; changing this execution-only setting to `true` resolved it.
  ast-grep `import re` in split.py: no matches (exit 1). The AST word-list
  prohibition test passes. No detector function or annotation source changed.
- GitNexus was current at f449b83. It reported HIGH for `fingerprints`,
  `fit_models` and `evaluate` (training/CV/scoring dependants), LOW for `train`
  and `score_test`. Splitter functions and changed tests had zero graph callers:
  treated as UNKNOWN, confirmed with ast-grep, not accepted as LOW. Warnings
  were given before code edits. No index or planning file was written.
- Logs and the read-only artifact audit are under `data/cache/splitter/`:
  `attempt2-train.txt`, `attempt2-focused.txt`, `attempt2-full.txt`,
  `attempt2-audit.txt`, and `attempt2_audit.py`. No commits or pushes.

## Review notes, attempt 2 (Opus, high effort)

Verdict: **PASS WITH MINORS**. The reviewer recomputed every number independently from the cached TRAIN features, and all of them match exactly:

| Variant | Hits / false cuts / misses | P | R | F1 | False splits |
|---|---|---|---|---|---|
| Registered rule | 397 / 605 / 619 | 0.3962 | 0.3907 | 0.3935 | 11/269 |
| Ungated | 603 / 1,100 / 413 | — | — | 0.4435 | 53/269 |
| (a) | 440 / 559 / 576 | — | — | 0.4367 | 12/269 |
| (b) | 288 / 740 / 218 | — | — | 0.3755 | 16/269 |
| (c) | 199 / 190 / 307 | — | — | 0.4447 | 2/269 |

**Checks passed:**
- **Production cuts:** the production `select_offsets` matches an independent implementation on every held-out review.
- **Pre-registration:** it comes before the results and was not tuned in this attempt. The window of 2 came from the attempt-1 reviewer's table on these same folds, so 0.393 is slightly optimistic.
- **Suppression:** it applies only after the gate, as greedy `(-p, offset)` over the same word indices used in scoring. m is recalibrated after it, and stays at 0.075 because suppression never empties a review's cuts.
- **Diagnostics:** no leakage, and kept out of `params.json`.
- **Fingerprint:** now covers the verifier, spans, groups and `group/`. Counts are TRAIN-only and labelled.
- **Real-model `token_states` test:** it ran rather than skipped. It checks against the tokenizer's `special_tokens_mask` and is bitwise repeatable.
- **Attempt-1 artifacts:** preserved (`params_attempt1.json` = `cb7b010c…`).
- **No test scoring:** there is no `test.started.json`.

**Minors, and what was done:**
1. **Suppression-order test.** The test did not pin "qualify first, then suppress". **Fixed:** added the case `([3, 5], [.99, .8], [0, .2]) → [5]`.
2. **The no-cut test** is honest but toy-level; its fixture LR is a stricter gain cut. Accepted as is. The real named-case check is in `--score-test`.
3. **Attempt-1 count lines gained ", all splits".** Brief item 3 asked for that labelling and the values are unchanged, so it is **accepted as sanctioned**.
4. **Leftover test folders.** `data/cache/splitter/pytest-tmp/` and `tmp/` were deleted by the orchestrator.
5. **m calibration.** m is calibrated on in-sample probabilities, which is why (b) overshoots out of fold. This is the inherited rule, not leakage.

**For the owner (review item 8).** The gain gate costs about 0.05 F1 (0.394 against 0.444 ungated) but cuts false splits about 4× (11/269 against 53/269). Variant (a) gets the same false-split control from the model's own probability, at F1 0.437. No variant approaches 0.7; the top-8 candidate ceiling is 0.918, so the shortfall is in discrimination. The options:
1. Relax E8 to about 0.40–0.44, keeping the registered rule or promoting (a) as a new pre-registered rule.
2. Use polarity-change boundaries only, as in (c): F1 0.445 at 0.7% false splits. This is a different target.
3. Approve new boundary features or a stronger model, as a new change with a new train-CV round.
4. Keep the splitter out of the pipeline (`--no-split`) and rely on change 11's span attribution.

Whatever the choice, it is made before the one-time `--score-test` receipt is spent. **This is the second and last attempt for change 9 under the orchestration rules. E8's boundary bar is recorded as blocked on the owner's decision.**

## Change 16, attempt 1: pre-registration

Owner decision R5; registered before any new TRAIN measurement. E8 remains
boundary F1 >= 0.7 and random-half single-point false splits <= 5%. TEST stays
PENDING: no test encoding, prediction, selection, thresholding or receipt here.
The prior rounds informed this design, so outer TRAIN CV is development evidence,
not a new untouched evaluation set. No choices below change after outer results.

### Frozen features and candidate pool

Use ALL whitespace-word gaps, excluding only token-coverage failures by the
existing rule. Keep the teacher mapping, +/-1-word positive labels and maximum
one-to-one scoring unchanged. Report the all-gap candidate ceiling before fitting.
No polarity-only target, vocabulary lists, punctuation literals or lexical tests.
The change-8 detector and attempt-2 feature functions remain available unchanged.

New features, version `16a_multiscale_v1`:
- Attempt-2 different-group gain and whole-review left/right token-mean cosine.
- Four contextual states: the last two left tokens and first two right tokens
  (repeat the edge token if a side has only one). One shared 32-component full-SVD
  PCA fitted on fitting-fold states, applied to each position separately.
- Separately canonical-encoded left/right halves and left/right windows of 3 and
  8 words. One shared 16-component full-SVD PCA fitted on fitting-fold encodings,
  applied to each of the six vectors. No whitening; dimensions capped only for
  small synthetic fixtures. At each scale also include raw-vector cosine, each
  side's maximum centred group score, best different-group average, and the L2
  distance between the sides' group-score vectors.
- Contextual cosines for the nearest 1, 3 and 8 tokens on either side.
- Word-index fraction, character-offset fraction, log1p(total words),
  log1p(left words), log1p(right words).
- For the two words before and two after the gap: log1p(length), first-character
  isupper and isalnum, last-character isalnum, and fractions of isalpha, isdigit,
  isupper and non-isalnum characters. Missing outside words use zeros.

These character properties contain no language-specific words. Multi-position
states capture local syntax; local CLS scales distinguish short transitions from
whole-review similarity. All gaps remove the fixed top-8 recall bottleneck.
Polarity probabilities are deliberately omitted: half the target boundaries do
not change polarity, and a stacked supervised model would need another leakage
control layer. Multiple transformer layers and an MLP are omitted to keep the
CPU recipe bounded and the persisted inference model inspectable.

### Model, nested selection and cuts

HistGradientBoostingClassifier, binary log_loss, learning_rate=0.05, max_iter=200,
min_samples_leaf=20, max_bins=255, early_stopping=False, class_weight=None,
random_state=42, no categorical features. Grid in fixed order: max_leaf_nodes
7, 15, 31 crossed with l2_regularization 1, 10. No new dependencies. Export
numeric trees as JSON, with probabilities checked against sklearn before use.

Outer folds: the same five shuffled KFold splits of sorted accepted TRAIN review
IDs, random_state=42. All candidates/spans of one review stay together. Inner
selection: four shuffled KFold splits, random_state=42, entirely inside each
outer fitting set. Fit both PCAs and boosting only on inner fitting candidates.
For each model configuration collect pooled inner-held probabilities. For each
threshold in {0.2,0.3,0.4,0.5,0.6,0.7,0.8}, choose the smallest m in the unchanged
i/40 grid (-2..2) yielding <=5% false-split reviews on the INNER-OOF original
random-half single-point reviews. Score pooled inner-held one-to-one boundary F1.
Choose maximum F1; exact ties choose lower threshold then earlier model-grid
entry. Refit on all outer fitting reviews, retaining the selected threshold AND
m; do not recalibrate against outer-held rows. Compared with attempt 2, the
population and 5% bound are unchanged, but calibration probabilities are OOF
rather than resubstitution, to avoid boosting overfit loosening the gain gate.

Cut iff p >= selected threshold AND gain >= selected m. Qualify first; visit by
descending p, earlier offset on ties; keep a gap only if more than 2 full-word
indices from all retained gaps. No additional suppression or minimum length.
Polarity student remains the existing TRAIN-span CLS-plus-stars LR, independent
of boundary features. For the final train-fit artifact, repeat exactly the inner
four-fold selection on all TRAIN, then fit on all TRAIN. Outer results do not
select the final configuration or thresholds. Named cases are descriptive only.

Single promotion rule: pooled outer boundary F1 >= 0.7 AND pooled outer random
single-point false-split rate <= 0.05. Otherwise leave params.json and its default
pin untouched; save the fitted research artifact separately. Always preserve
params_attempt2.json and development_attempt2.json byte-for-byte, and retain the
attempt-1 siblings. No alternate feature/model round in this execution.

### Production group space and retraining

Add --space-dir (default data/processed/spotify_90d). Read stored groups.jsonl,
themes.jsonl, block_ids.txt and block_embeddings.npy; check group_stats.inputs
against group_inputs, the root-theme partition and embedding hash. Training and
production share this loader and build_group_space; never re-derive groups with
the span-free verifier. Persist the exact directory, input hashes and group-space
hash. Fingerprint every local source shaping feature extraction or group space.

Discovery found no groups.jsonl/group_stats.json anywhere under data/processed.
Existing dry-split scratch groups are explicitly legacy-verifier reconstructions.
For this measurement, copy the pre-rebuild spotify_90d inputs to a new directory
under data/cache/split/scratch/change16/processed/, and execute the CURRENT
production group stage there with offline=True. It uses member spans; missing
group-label responses remain honestly unavailable. No Gemini or network calls,
no production writes. Pass that stored directory explicitly as --space-dir.
This is a documented input-location deviation, not fabricated production groups.

Reference row: refit/recalibrate attempt 2's unchanged top-8 balanced LR, p=.5,
resubstitution m rule and suppression, on the same outer folds using the new
stored group space. Report beside historical attempt 2 and the registered new
student; this reference does not influence selection or promotion.

After the orchestrator rebuilds, --retrain-recipe points to this attempt's saved
artifact and --space-dir to the rebuilt pass1/. Freeze feature version, pool,
selected model configuration, probability threshold and m: refit PCAs, boundary
model and polarity LR on TRAIN, with NO new selection. Only an already-promoted
recipe can publish deployment params through this route. Validate source/teacher
identity and rebuilt-space provenance before the separate one-time test command.
Do not mistake new group-file fields in the fingerprint for evidence of a rebuild:
compare the original overlapping pre-rebuild input hashes explicitly.

## Change 16, attempt 1: results

Completed offline, TRAIN only. **NOT PROMOTED:** boundary F1 is 0.533788, below
0.7, and random-single false splits are 6.691450%, above 5%. No post-outer-fold
feature, grid, threshold, target or suppression change was made. E8 remains
PENDING, not passed; `--score-test` was never run and the real test receipt is
absent. The improvement over attempt 2 does not waive either acceptance bar.

### Pooled outer-fold results

| TRAIN five-fold rule | TP / FP / FN | Precision | Recall | F1 | Random-single false splits |
|---|---|---:|---:|---:|---:|
| Attempt 2, historical registered rule | 397 / 605 / 619 | 0.396208 | 0.390748 | 0.393459 | 11/269 (4.089219%) |
| Attempt 2, stored production-group-space reference | 397 / 605 / 619 | 0.396208 | 0.390748 | 0.393459 | 11/269 (4.089219%) |
| Change 16, attempt 1, registered nested student | 470 / 275 / 546 | 0.630872 | 0.462598 | 0.533788 | 18/269 (6.691450%) |

**The space change alone does not move attempt 2's numbers.** The current
production group stage checks member spans, unlike the old trainer, but on these
pre-rebuild inputs it produces the same 12 memberships and numerically identical
group space. This was checked against params_attempt2.json, not inferred from the
rounded scores. Training now consumes the stored groups with the production
input checks; it no longer reruns the legacy span-free grouping recipe.

| Outer fold | F1 | False splits | max_leaf_nodes | l2_regularization | p threshold | m |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 0.574468 | 3/54 | 15 | 10 | 0.4 | 0.025 |
| 2 | 0.487654 | 3/54 | 31 | 10 | 0.5 | -0.05 |
| 3 | 0.556098 | 4/44 | 31 | 1 | 0.3 | 0.05 |
| 4 | 0.496732 | 1/53 | 31 | 1 | 0.5 | -0.05 |
| 5 | 0.539130 | 7/64 | 15 | 1 | 0.4 | 0 |

Final all-TRAIN inner selection: max_leaf_nodes=7, l2_regularization=1,
p threshold=0.4, m=0.025. It is selected by the registered inner rule, not by
the outer-fold table. Every inner candidate obeyed the calibration bound;
outer false splits nevertheless exceeded it. Inner calibration is not a guarantee
of outer performance. All inner fold IDs and selection curves are retained.

Candidate ceiling: all gaps cover and one-to-one match **1,016/1,016** mapped
TRAIN boundaries; both optimistic F1 ceilings are **1.0** (top-8 historical:
0.9179978700745475). The same 15/1,031 unmappable teacher boundaries remain
excluded, not snapped. No candidate was lost to token coverage. There are 999
accepted TRAIN reviews, with the original single failed TRAIN annotation excluded.
Extraction performed 999 token forwards and 65,133 new CLS text encodings;
38,189 detector-memo and 32,658 overlay hits. No TEST features were extracted.

### Named cases, train-fit artifact (not TEST)

| Content | Cuts | Exact parts | Intended outcome |
|---|---|---|---|
| thank you to the devs for the help. app is working once again | [] | [0,61): entire unchanged content | PASS, no cut |
| nice songs but too much adds | [] | [0,28): entire unchanged content | FAIL, intended contrast still missed |

The synthetic fixture tests pass with a fitted boosting model, including an
explicit permissive gain gate on the named no-cut case. That is a plumbing test,
not a claim of real-model synthetic E8 recall. TEST synthetic joins were not run.

### Input and artifact custody

Actual --space-dir:
`data/cache/split/scratch/change16/successor/processed/spotify_90d`.
Group-space SHA-256:
`eab15ead5310c5f7a30604c99807f8c272a9cbfaf657d92de653a3eb663029fb`.
The scratch group stage made zero API calls; production inputs are hash-unchanged.
Missing offline group labels remain unavailable, rather than fabricated.

Two execution failures preceded the successful measurement: the initial network
guard also blocked Windows asyncio's loopback self-pipe; its scratch copy was
retained and the successor allows only that local socket connection. The first
trainer invocation then stopped before measurement because the old embed_stats
lacks encoding/hash fields. Training now matches production's legacy policy:
default to single_text_v1 and check embedding_sha256 when present; the actual
embedding bytes and aligned IDs are always fingerprinted. Neither fix changes
the registered learner. The failed trainer log is change16-train.txt; the
successful log is change16-train-successor.txt, both under data/cache/splitter.

- Research artifact: `params_change16_attempt1.json`, SHA-256
  `48651465c6ef95d4342deda91951b08b7468e53e0ef0ccde918d232d50d2d362`.
- Development artifact: `development.json`, SHA-256
  `74c231db7941a68752f037606d45a82c4d3ffd0a1f38f4578b8593bbc8e4d152`.
- Deployment params.json and PARAMS_SHA256 remain attempt 2:
  `5026fc380f565e5d6f4bd8c8260f01d774ff40e77ca44a2f5ed5047f543a3765`.
- params_attempt2.json and development_attempt2.json are byte-preserved; both
  attempt-1 siblings also retain their previously recorded hashes.
- The research artifact records `membership_snapshot: pre-rebuild`. Added group
  files do not incorrectly mark it as a rebuilt generation.
- `change16_audit.py` passed: current source/input fingerprints, historical outer
  fold identity, inner/outer disjointness, pooled-count recomputation, every
  selection argmax and calibration constraint, promotion decision, real JSON
  model loading, unchanged detector AST, unchanged production files, no receipt.
  Logs: change16-audit.txt and change16-space-provenance.json.

### Impact and regression verification

GitNexus checks, all with -r Unwrapathon and explicit source paths, before edits:
boundary_probabilities HIGH (5 dependants); cut_offsets LOW (1); load_params
HIGH (4); SplitCache.features LOW (1); split-stage run_stage zero callers,
therefore UNKNOWN, not safe; fingerprints HIGH (4); load_space LOW (2);
extract HIGH (4); merge_features HIGH (8); train LOW (2); main LOW (1);
score_test LOW (2). HIGH warnings were issued before changes. ast-grep confirmed
direct calls and the runner's dynamic module.run_stage dispatch. New functions
are additive; detector definitions are AST-identical to baseline 869acca.
No index, planning, verifier, polarity, annotation or other child's source file
was edited. No commit, push or delegation occurred.

Final-source command outputs:
- Required focused pytest: `109 passed in 32.20s`.
- New tests/test_split_strong.py: `10 passed in 4.28s`.
- Full pytest after the other child repaired its R3 settings fixture:
  `1061 passed, 1 skipped, 20 warnings in 162.52s (0:02:42)`.
- Earlier full runs: one test_settings_match_spec failure because the concurrent
  R3 config added two fields; reported, not edited here. Those logs are retained.
- Ruff src/scripts/tests: `All checks passed!`.
- ast-grep import re in split.py: no output, exit 1; AST no-word-list test passes.
- ast-grep sys.path mutations in src/scripts: no output, exit 1.
- git diff --check: no whitespace errors (Git emitted CRLF conversion notices).

### Orchestrator handoff

Do not promote this failed recipe or spend the one-time TEST receipt to seek a
better result. No optional full-data dry split was run because promotion failed.
The next quality attempt needs its own registration/owner-orchestrator decision;
do not reinterpret this run as passing E8 or silently lower its bars.

For a promoted recipe, the post-rebuild command is
`HF_HUB_OFFLINE=1 .venv/Scripts/python scripts/train_splitter.py --train --space-dir data/processed/spotify_90d/pass1 --retrain-recipe data/cache/splitter/params_change16_attempt1.json`.
This implementation deliberately refuses the present unpromoted artifact.
The frozen-recipe route refits on TRAIN with the chosen configuration, threshold
and m and does no re-selection. Record the retrained params hash and explicitly
pin it for the split stage (or update the default pin after approval). Only then,
on the approved rebuilt artifact, run the separate one-time
`--score-test --space-dir data/processed/spotify_90d/pass1` command. TEST remains
PENDING here; mixed-theme and final span-attribution evaluations still belong to
the orchestrator's rebuilt pipeline, not this train-only attempt.

## Review notes, change 16 attempt 1 (Opus, high effort)

Verdict: **PASS WITH FIXES** as unpromoted infrastructure, with no blocker, leakage or TEST access. The reviewer verified:

- **Pin.** `params.json` still equals HEAD's attempt-2 pin (`5026fc38…`), and there is no `test.started.json`.
- **No TEST features.** None of the 300 TEST records' feature-cache keys exist.
- **Exact refit.** All 5 outer folds were refit with their saved recipes, giving identical counts (pooled 470 / 275 / 546, false splits 18/269).
- **Tree inference.** The JSON tree inference equals sklearn's `predict_proba` on held-out rows (maximum difference 0.0).
- **Nested CV.** PCA fitting, inner partitions, the m calibration and the selection tie-break all match the pre-registration.
- **Reference row.** Attempt 2 scores 0.393 on both group spaces.

**Fixed by the orchestrator:**
- **M1.** The next run would have overwritten attempt 1's artifacts. Change-16 outputs are now labelled (`--label`; default `attempt1`, or `retrained`). An existing label is refused before training and again before writing. Attempt 1's development record is preserved as `development_change16_attempt1.json`.
- **m1.** The split stage never checked the run-time group space. It now compares the params' `group_space` with the run-time space and falls back to a single pass (FALLBACK "params trained on a different group space; retrain on this pass 1") on a mismatch. **This applies to the attempt-2 pin:** after the rebuild, its gain features no longer match the pass-1 groups, so pass 2 needs a retrain first.
- **m2.** The params identity records the sklearn version that the tree export relies on.
- **m3.** The plumbing-test comment now says what the fixture proves.
- **NIT.** Split FALLBACK messages no longer include exception text (file paths); the detail goes to the log.

**Not fixed, for any later attempt:**
- **M2.** The 5% false-split cap is applied at its edge on about 215 inner reviews, and every top inner cell uses 9–10 of the 10 allowed. The winner's curse pushes the outer rate to 6.69%; averaging the inner models gives 17/269, so refit shift is not the cause. A later attempt should register a stricter inner target, such as ≤ 3.5% or a one-sided 95% bound.
- **M3. Deployment cost.** On `spotify_90d` the all-gap multiscale features mean about 807k gaps, about 6.5M extra CLS passes, about 10 GB of float64 feature blobs and about 10 GB of cached vectors. A promoted recipe would need a cheap first-stage pool and float32 or projected features.

**Diagnosis (TRAIN out-of-fold, post hoc, diagnostic only).**
- **A discrimination limit.** Searching every threshold and m after the fact gives a best F1 of 0.529 at ≤ 13/269 false splits, 0.585 at ≤ 27/269, and 0.616 with no cap. Attempt 1 is on that frontier.
- **The gate.** Of 546 misses, 419 are below the threshold, 114 are blocked by the gain gate and 13 are suppressed.
- **The teacher splits only about half of sentence ends.** Boundaries after sentence-final punctuation: 432, of which 51% are found, and P(boundary | such a gap) = 0.478. Boundaries with no punctuation or capital: 398, of which 40% are found, out of 20,989 such gaps.
- **Polarity.** 55% of polarity-change boundaries are found, against 38% of same-polarity ones.
- **Ceilings.**
  - A sentence-final-punctuation rule alone gives F1 0.487.
  - An oracle that knows which reviews are multi-point gives 0.610.
  - An oracle that knows each review's exact boundary count gives 0.729.
  - The final model scores only 0.609 on its own training data.
  - Halving the data costs about 0.02–0.03 F1.
- **The levers left for a second attempt don't help.** Polarity-shift features move capped F1 from 0.529 to 0.523. Count-aware decoding stays ≤ 0.50 at ≤ 19/269 false splits.

### Orchestrator decision: attempt 2 not run

**E8's boundary bar (F1 ≥ 0.7 with ≤ 5% false splits) is out of reach** with this teacher definition, this TRAIN size and this encoder. Attempt 1 is on its own frontier, and the review's post-hoc tests of the remaining in-rules levers found no gain. A second attempt with the same target would spend an hour of compute on a known result, so it was not run. The blocker goes back to the owner as review item 10, with the reviewer's four options. Change 16's code is committed as unpromoted infrastructure; the deployed splitter is still attempt 2. That splitter needs a retrain on the rebuilt pass-1 groups before it can cut anything. TEST stays PENDING.

