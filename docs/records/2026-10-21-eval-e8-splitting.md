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
