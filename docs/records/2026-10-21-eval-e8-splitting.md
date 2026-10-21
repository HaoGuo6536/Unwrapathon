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
| Selected / accepted / failed excluded | 1,300 / 1,299 / 1 |
| Teacher boundaries, all accepted rows | 1,307 |
| Polarity-changing boundaries, all accepted rows | 654 / 1,307 (0.5003825554705432) |
| Selected records with content_raw != content | 4 |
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
