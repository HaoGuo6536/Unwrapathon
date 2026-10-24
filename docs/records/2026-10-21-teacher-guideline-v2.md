# Teacher guideline v2: independent agreement (PLAN-012 change 18b, R7)

## Pre-registration — before any variant request

Registered 2026-10-22 00:32 UTC (2026-10-21 Pacific). TRAIN development only;
no E8 pass, teacher replacement, splitter training, TEST prompt or TEST score.
No Gemini calls and no `.env` access in this execution. The later Gemini commands
are a handoff, not authorization to run them here.

### Frozen candidates

Two revisions in `src/unwrapathon/label/aspect_guidelines.py`:
- `v2-aspect`: one specific aspect and sentiment per point; adjacent elaborations,
  reasons, examples, consequences and same-issue fix requests stay together.
  General sentiment attaches to an adjacent specific point of the same sentiment.
- `v2-claim`: independent claims are separate even within one broad feature;
  merge explicit elaboration of the same claim. A standalone overall-quality
  judgement is separate unless it concludes an already-stated issue.

Both cut only at sentence/clause boundaries, including aspect/sentiment turns
inside a sentence. Never cut inside a clause or list. Conjunctions start the next
span; sentence-final punctuation stays left. Six human-authored worked examples
per variant preserve original spelling/textual order. A repeated aspect later
in the text cannot be joined across intervening text. Schema, untrusted-evidence,
retry-feedback and no-verification rules are unchanged. `v1` is the original
`ASPECT_SYSTEM_PROMPT` object; prompt.py is not edited.

Frozen system-string SHA-256:
- v1: `755b1706e9df24f966878e743a7e706aaa30fdab9b846ee5f735ac43f6ed77f3`
- v2-aspect: `21f4f0b56d2b07af54329a320064b00f5015b2e832ee80cce0154ed86dc0737b`
- v2-claim: `2acfa1c36b9d543eda750389d9f2a7284178a89b4fa68802653d4ea0396c9117`

The example IDs are constants. Before any variant request, code asserts their
TRAIN provenance, exact text, span coverage/order, and exclusion from BOTH fixed
100-review samples. All 24 TRAIN candidates inspected while choosing the six
examples are also reserved in `guideline_dev_ids.json`; none is in either sample.

### Independent voters and transport

Exactly these three voters, with no coverage-based substitution:
1. `reflection/beam-1.0-501b-a23b:free`
2. `meituan/longcat-2.5-preview:free`
3. `upstage/solar-mini4:free`

They use the existing local proxy `http://127.0.0.1:8645/v1`; no credential is read
by this harness. Run voters concurrently, each voter's batches sequentially.
Keep 20-review batches, existing request options, one validation-feedback retry,
and existing HTTP backoff. Retain every successful raw response and timestamped
API failure. Never delete/overwrite old response caches. v1 keeps its original
response directory and keys; variants use `<guideline>/<annotator>/`. Annotation
views are content-addressed; summaries are timestamped, leaving today's reports
intact. JSON extraction is UNCHANGED; no extraction-based rescoring adjustment.

### Samples, selection and constraints

- Dev: today's 100 accepted TRAIN reviews, seed 42, 50 detector + 50 random.
- Confirmation: 100 accepted TRAIN reviews, seed 43, excluding the entire fixed
  seed-42 sample before sampling 50 from each half. Exactly zero overlap.
- Selection score: unweighted mean of all three pairwise boundary F1 values on
  dev. Each pair uses the reviews both accepted and E8's maximum one-to-one
  matching within one word; report pair denominators and TP/FP/FN.
- Eligibility: each voter's mean points per accepted review is in [1.7, 2.8];
  Beam and Solar each accept at least 90/100 reviews. All three pair F1s must be
  defined. LongCat is never dropped from the score for low validity.
- Choose the eligible revised variant with highest score. Exact ties use higher
  mean pairwise Cohen multi-point kappa (undefined kappa ranks last), then the
  fixed order v2-aspect, v2-claim. If neither qualifies, report no selection,
  rather than relax constraints. Compare the winner to v1; do not call a weaker
  candidate an improvement.
- Run chosen revision AND v1 on confirmation; no reselection or prompt editing
  after seeing dev/confirmation outcomes. Confirmation is TRAIN, not E8 TEST.
- Multi-point kappa means Cohen kappa on whether a review has >1 point, averaged
  over the same three pairwise accepted subsets. No repeated Gemini voter.
- Leave-one-out majority is supplementary: for a held-out voter, BOTH other
  independent voters must accept the review and agree on a cut within one word.
  Each annotator supplies at most one vote per candidate; nearby candidates are
  suppressed as in the original harness. The original Gemini teacher and any
  number of Gemini replicates never vote.

Exact cached v1 baseline, recomputed before any variant request:

| Pair | Both valid | TP | FP | FN | Boundary F1 | Multi-point kappa |
|---|---:|---:|---:|---:|---:|---:|
| Beam / LongCat | 78 | 80 | 24 | 16 | 0.8 | 0.7810526315789474 |
| Beam / Solar | 98 | 76 | 21 | 44 | 0.7004608294930875 | 0.6465846414934239 |
| LongCat / Solar | 78 | 54 | 19 | 51 | 0.6067415730337079 | 0.5831663326653306 |

Mean F1 = **0.7024008008422652**; mean kappa = **0.6702678685792339**.
Validity Beam/LongCat/Solar = 99/79/99. Points/review =
2.303030303030303 / 2.367088607594937 / 2.01010101010101. All constraints pass.
The modified harness's `--cached-only` replay reproduces these numbers with zero
calls, identical to the unmodified harness's read-only replay.

### Descriptive sentence diagnostics (never used to select)

For each annotator on its accepted reviews, report:
- mapped boundaries exactly at a sentence-end word gap / all mapped boundaries;
- P(boundary | sentence end) = those exact matches / all sentence-end word gaps.

A sentence-end word gap follows `. ! ? 。 ！ ？`, optionally followed by closing
quotes/brackets. Review-final punctuation is excluded (no following word gap).
This is a surface-punctuation diagnostic, not linguistic sentence segmentation;
abbreviations/ellipses can count. No +/-1 tolerance here. Unmappable boundaries
are separately counted, not snapped. Report each denominator to expose coverage.

### Cross-domain check and future exclusion

At registration both `data/processed/gplay_apps/records.jsonl` and
`data/processed/steam_games/records.jsonl` exist. After dev selection, run v1 and
the chosen guideline on 50 from each, seed 44, sorted eligible IDs before draw.
Use `annotate_aspects.eligible`: countable, >=20 characters, >=4 words. Exclude
all IDs in teacher.jsonl, regardless of split. Domain rows are reserved TRAIN
research data, not a new teacher or held-out TEST set. These are descriptive
transfer checks; do not reselect on them or require the Spotify point-rate range.

Every reviewed/example/evaluation ID is reserved in
`data/cache/teacher_compare/guideline_dev_ids.json` (`record_ids` is the union;
`groups` records purposes). Teacher-v2 selection MUST exclude this entire union.
The original 74 cache files were hashed before new runs; custody audit will check
all remain byte-identical. The hash manifest is
`data/cache/teacher_compare/guideline_original_cache_hashes.json`.

## Impact checks

Before edits, `gitnexus impact <symbol> -r Unwrapathon -f scripts/compare_teachers.py`
returned target-not-found / UNKNOWN for load_inputs, nous_request, gemini_request,
annotate, consensus, describe, main. None was treated as safe. ast-grep confirmed
the definitions and harness callers, including the CLI main entry point.
No index rebuild, planning edit, commit, push, branch operation or delegation.

## Execution results

Pending the frozen runs. Results, failures, exact reproduction/Gemini commands
and verification evidence will be appended below without changing this registration.

### Infrastructure interruption and exact-request resumption

The first execution was interrupted after about 40 minutes, before it published
a summary or started v2-claim. Solar exhausted all ten batch/feedback attempts
with HTTP 500 (four transport attempts each). Beam completed; LongCat cached five
initial responses but its feedback retry stalled. Only this execution's process
was stopped; no orchestrator/proxy process was touched.

Three short non-evidence connectivity probes then established HTTP 200 for v1
(256 and 32,000 max tokens) and v2-aspect (256). An exact failed Solar request,
with the original 20 reviews, system/schema/options and key, succeeded in
69.606 seconds. That real response was preserved under the original response key.
The outage failures and a cached-only partial summary are retained. Connectivity
probes are not annotations or voters and used no record IDs. The exact replay's
IDs were already in the registered dev sample. These probes ran after the
original Solar worker had finished; they did not overlap its annotation calls.

Resume both frozen variants through the unchanged harness/cache. This is an
infrastructure recovery, not a new prompt attempt: no successful response is
replaced, no extraction changes, no change to model/options, samples, voters,
constraints or selection rule. The partial outage result is not silently erased.

### Completed dev results — NO revised guideline selected

Completed 2026-10-22 02:23 UTC (2026-10-21 Pacific). This supersedes the initial
pending execution note above. Both variants completed their initial and feedback
passes. **Neither passes the registered point-count constraint.** Keep v1 as the
reference; do not promote either revision. `guideline_selection.json` records
`selected: null`, not a provisional winner.

| Guideline | Mean pairwise F1 | Mean multi-point kappa | Beam/LongCat/Solar valid | Eligibility |
|---|---:|---:|---|---|
| v1, cached baseline | 0.7024008008422652 | 0.6702678685792339 | 99/79/99 | passes |
| v2-aspect | 0.578019504876219 | 0.44336424814872993 | 100/19/98 | FAIL: Beam 1.55 and Solar 1.346938775510204 points/review |
| v2-claim | 0.7403798576485365 | 0.7002364960242273 | 100/19/98 | FAIL: Beam 1.67 points/review |

v2-claim has the higher unconstrained score, but **1.67 is below 1.7**. Rounding
it up or weakening the range after measurement would violate the registration.
The kappa tie-break is not reached. There is no selected revision to confirm.

| Variant | Pair | Both valid | TP | FP | FN | F1 | Multi-point kappa |
|---|---|---:|---:|---:|---:|---:|---:|
| v2-aspect | Beam / LongCat | 19 | 13 | 4 | 1 | 0.838710 | 0.681564 |
| v2-aspect | Beam / Solar | 98 | 17 | 16 | 36 | 0.395349 | 0.323655 |
| v2-aspect | LongCat / Solar | 19 | 6 | 1 | 11 | 0.500000 | 0.324873 |
| v2-claim | Beam / LongCat | 19 | 17 | 5 | 4 | 0.790698 | 0.756410 |
| v2-claim | Beam / Solar | 98 | 43 | 33 | 22 | 0.609929 | 0.567829 |
| v2-claim | LongCat / Solar | 19 | 16 | 1 | 6 | 0.820513 | 0.776471 |

Full-precision pair statistics, ancillary comparisons against the old Gemini
teacher, and leave-one-out majority scores are in the summaries and
`guideline_results.txt`. The majority now uses ONLY the three registered voters,
so its v1 ancillary numbers differ from change 18a's four-voter panel; the
registered pairwise baseline is unchanged.

### Granularity and sentence diagnostics

All ratios below use each annotator's accepted reviews; they are descriptive,
not selection criteria. Columns retain the numerator/denominator and unmapped
counts rather than concealing different coverage.

| Guideline | Voter | Valid / 100 | Mean points | Boundaries at sentence end / mapped boundaries | P(boundary given sentence end) | Unmapped boundaries |
|---|---|---:|---:|---|---|---:|
| v1 | Beam | 99 | 2.303030 | 53/123 (0.430894) | 53/67 (0.791045) | 6 |
| v1 | LongCat | 79 | 2.367089 | 43/106 (0.405660) | 43/54 (0.796296) | 2 |
| v1 | Solar | 99 | 2.010101 | 38/98 (0.387755) | 38/65 (0.584615) | 2 |
| v2-aspect | Beam | 100 | 1.550000 | 14/54 (0.259259) | 14/67 (0.208955) | 1 |
| v2-aspect | LongCat | 19 | 1.894737 | 2/17 (0.117647) | 2/8 (0.250000) | 0 |
| v2-aspect | Solar | 98 | 1.346939 | 14/33 (0.424242) | 14/64 (0.218750) | 1 |
| v2-claim | Beam | 100 | 1.670000 | 24/65 (0.369231) | 24/67 (0.358209) | 2 |
| v2-claim | LongCat | 19 | 2.157895 | 4/22 (0.181818) | 4/8 (0.500000) | 0 |
| v2-claim | Solar | 98 | 1.785714 | 30/76 (0.394737) | 30/65 (0.461538) | 1 |

The revisions cut fewer sentence ends, not more. These figures do not establish
better student learnability; no student was fitted. They also do not prove that
every additional v1 cut is semantically correct. The registered count constraint,
not an unmeasured correctness judgement, blocks selection.

### Failures, coverage sensitivity and costs

- Beam: 100 valid for each revision after six cached successful responses.
- Solar: 98 valid for each revision; two span/order failures remain for each.
  The earlier ten HTTP-500 failure envelopes remain alongside the recovered run.
- LongCat: **19 valid, 81 invalid JSON/schema** for EACH revision, after ten
  successful transport responses per revision. Inspection found bare arrays of
  record objects and an `annotations` root rather than the required `reviews`
  object. These were not repaired or accepted. The few-shot examples show
  per-record output objects, which may have encouraged this packaging; that is
  a hypothesis, not a measured causal result. A future round should explicitly
  demonstrate the full batch envelope for non-structured models.
- Successful-response latency medians: Beam 8.53/8.81 s, Solar 60.51/57.38 s,
  LongCat 214.08/241.69 s (v2-aspect/v2-claim). LongCat's slowest successful
  response was 882.63 s. This was substantially slower than change 18a.
- **44 new successful annotation response envelopes, all reporting cost 0.**
  Three non-evidence connectivity probes were additional. No Gemini was called.
  The exact Solar recovery response is included in the 44, not counted twice.
  HTTP failures do not include usage. No paid model or credential file was used.

Post-hoc coverage sensitivity, NOT used to select: within each pair, restrict
both v1 and the variant to records all four corresponding annotations accepted.
This keeps the same pair-specific population rather than comparing 79-valid
LongCat with 19-valid LongCat as though coverage had not changed.

| Revision | Pair cohort sizes (Beam/LongCat, Beam/Solar, LongCat/Solar) | v1 mean F1 on matched cohorts | Revision mean F1 on matched cohorts |
|---|---|---:|---:|
| v2-aspect | 18, 97, 19 | 0.7063286985767606 | 0.5602228244504667 |
| v2-claim | 18, 97, 19 | 0.7052477405065551 | 0.7430694908955778 |

v2-claim's small-sample agreement gain survives this descriptive comparison,
but depends on very few LongCat-valid reviews and does not waive the point-count
gate. Agreement is not correctness; no third, post-result candidate was added.

### Confirmation and cross-domain disposition

**Not run, because there is no eligible chosen variant.** The seed-43 TRAIN
sample is reserved and disjoint but was never sent to a model. Both domain files
exist; this is NOT a missing-data skip. No Google Play/Steam record was drawn or
prompted in the real experiment. Running an ineligible candidate as though it
had won would contradict the registered selection rule. These steps remain
blocked on a newly approved, prospectively registered guideline round.

The harness supports the domain checks and freezes their selected records under
`sample_<dataset>_<size>_<seed>.jsonl` in the comparison cache. Thus a concurrent
pipeline update to near-duplicate marks cannot silently change the cohort between
guidelines. Stub tests exercise this; it is not evidence of a real transfer run.

The exclusion manifest contains **224 unique TRAIN IDs**: dev 100, reserved
confirmation 100, and 24 inspected example candidates (the six chosen examples
are a subset). All are outside the original TEST set. Preserve this manifest and
exclude its `record_ids` union from teacher-v2 selection, even though confirmation
was not run. No original teacher annotation or splitter artifact changed.

### Reproduction and Gemini handoff

From the repo root, these reproduce all registered scores without a network call:

```bash
.venv/Scripts/python scripts/compare_teachers.py --guideline v1 --sample 100 --sample-seed 42 --cached-only --models reflection/beam-1.0-501b-a23b:free meituan/longcat-2.5-preview:free upstage/solar-mini4:free
.venv/Scripts/python scripts/compare_teachers.py --guideline v2-aspect --sample 100 --sample-seed 42 --cached-only --models reflection/beam-1.0-501b-a23b:free meituan/longcat-2.5-preview:free upstage/solar-mini4:free
.venv/Scripts/python scripts/compare_teachers.py --guideline v2-claim --sample 100 --sample-seed 42 --cached-only --models reflection/beam-1.0-501b-a23b:free meituan/longcat-2.5-preview:free upstage/solar-mini4:free
.venv/Scripts/python scripts/guideline_audit.py
```

The original live command was the same without `--cached-only`, run for each
revision. Outage recovery (a one-off artefact kept in the cache, not a reproduction step) used
`.venv/Scripts/python -u data/cache/teacher_compare/resume_dev.py`:
one worker per voter, sequential requests across both guidelines within that
worker, then cached-only scoring. All frozen system hashes still match the
pre-registration. JSON extraction remained unchanged throughout.

**There is no chosen guideline to give Gemini yet.** The following exact Bash
handoff is fail-closed on the recorded decision. It currently exits with NO-GO
before either Gemini client is created. After a future eligible decision, use
that new round's receipt path and preserve this round's null receipt. Distinct
replicate names prevent the second run from reusing the first run's responses.
`--models` with no following model names prevents extra Nous calls. `--load-env`
is for the credential-owning orchestrator only; it was never used here.

```bash
GUIDELINE=$(.venv/Scripts/python -c 'import json,sys; d=json.load(open("data/cache/teacher_compare/guideline_selection.json")); print(d["selected"] or sys.exit("NO-GO: no eligible selected guideline"))') &&
.venv/Scripts/python scripts/compare_teachers.py --guideline "$GUIDELINE" --sample 100 --sample-seed 42 --models --gemini-rerun --load-env --replicate r7-dev-a &&
.venv/Scripts/python scripts/compare_teachers.py --guideline "$GUIDELINE" --sample 100 --sample-seed 42 --models --gemini-rerun --load-env --replicate r7-dev-b
```

Do not substitute v2-claim for the null decision merely because it has the highest
unconstrained score. The two-replicate route was verified with stub clients only.

### Verification and custody

- Focused tests: 16 passed. Network sockets, `.env` loading and real client
  construction are forbidden by the new test module; transports are stubs.
- Last completed full suite: **1146 passed, 1 skipped, 20 warnings in 180.18 s**;
  log `data/cache/teacher_compare/guideline_pytest_handoff.txt`. Earlier green
  runs were 1129 and 1144 passed; another worker added grouping tests meanwhile.
- Full Ruff passed earlier. The last full check caught **15 out-of-scope errors**
  from newer concurrent splitter work: F401 unused imports and I001 import order
  in scripts/train_splitter.py, F821 undefined source_folds at lines 648/688, and
  I001 in ingest/split_stage.py. These files were not edited here. No attempt was
  made to repair or revert the other writer's in-progress changes. Final scoped
  Ruff on this task's three Python files passed; focused tests passed 16/16 again
  in 3.14 s. Therefore the moving shared checkout is NOT claimed globally clean.
- Structural checks: no `sys.path` mutation in src/scripts and no `import
  anthropic` in verify. No UT-DOM import was introduced.
- All **74 original comparison-cache files remain byte-identical**. The original
  `summary.json` and per-model `annotations.jsonl` were not overwritten.
- `prompt.py` and `schema.py` remain byte-identical to HEAD. Another writer changed
  annotate_aspects.py during this task. Initially its grouping call changed;
  during the final handoff it also gained guideline/selection support. check_points,
  validate_batch and make_aspect_client remain AST-identical to HEAD; request_aspects
  now has a guideline parameter. This harness's adapter still routes the selected
  system instruction correctly. No edit to that file was made by this task.
- One final focused test briefly failed (stub generate was not reached) during
  that foreign edit window. A fresh direct stub probe succeeded, the unchanged
  focused suite then passed 16/16, and the full handoff rerun above passed. No
  experimental response was replaced or repaid. The prior full green log is
  `guideline_pytest_verified.txt` (1146 passed in 165.22 s).
- The pre-registration prefix and all three system-string hashes still match
  `guideline_registration.json`. The final result is not a retroactive rewrite.
- Only the four owned source/test/record files and new comparison-cache artifacts
  were authored here. Shared-checkout grouping changes belong to the other worker.
  No commit, push, branch/stash/reset/checkout/clean/worktree operation or delegation.

Artifacts under `data/cache/teacher_compare/`:
- `guideline_selection.json`: immutable null selection and the exact final dev summary names.
- `guideline_results.txt`: full-precision results, sentence diagnostics and custody audit.
- `guideline_matched_coverage.json`: descriptive matched-coverage sensitivity.
- `guideline_dev_ids.json`: future-teacher exclusion union and purpose groups.
- `guideline_registration.json`: preserved original pre-registration and its hash.

**Handoff status:** infrastructure and dev experiment complete; selecting/promoting
a revised guideline, confirmation, transfer checks and Gemini test-retest are
NOT complete. They need an eligible successor, not a relaxed interpretation of
this failed gate. E8's bars and the teacher/student artifacts are unchanged.

## Review notes (Opus, high effort)

Verdict: **PASS WITH FIXES.** The outcome stands: no revised guideline is selected, and v1 stays.
- **Integrity.** The registration was written before the first variant request (about 10 s earlier). The three system-string hashes recompute to the registered values, and v1 is the same object as `ASPECT_SYSTEM_PROMPT`.
- **No leakage.** Every cached prompt holds only dev ids, with no TEST or example id. Seed 43 was never sent. The 224-id manifest is the union of its groups and is all TRAIN.
- **Reproduction.** Every pair's TP/FP/FN, F1, κ, validity, points per review and sentence diagnostic reproduces exactly from cache, with network access forbidden.
- **Undisclosed edit.** `compare_teachers.py` was edited at 01:53 UTC, during the v2-claim run. No harness hash was registered. The scores are unaffected (they reproduce from cache), but later rounds should register the harness and guideline-module hashes.

### LongCat's validity is a parsing artefact (sensitivity, not used to select)

LongCat finished every response normally. Most were bare JSON arrays of per-record objects, the shape the few-shot examples show; some used an `annotations` root instead of `reviews`. `extract_json` cannot parse a top-level array, and v1's 21 LongCat failures in change 18a were the same artefact. A read-only re-score with a tolerant parser (array → `reviews`, a single-list root → `reviews`; caches untouched):

| Guideline | LongCat valid | Mean pairwise F1, tolerant (registered) | Beam / Solar F1 (98 reviews, unaffected) | Eligible |
|---|---:|---:|---:|---|
| v1 | 99 | **0.727** (0.702) | 0.700 | yes |
| v2-aspect | 99 | 0.527 (0.578) | 0.395 | no (Beam 1.55, Solar 1.35) |
| v2-claim | 98 | 0.666 (0.740) | 0.610 | no (Beam 1.67) |

**v2-claim's higher registered score comes only from the 19 LongCat-valid reviews.** At full coverage, v1 agrees best, on the one fully covered pair and on the mean. Beam's 1.67 comes from structured output, so the gate fails either way. A few LongCat feedback retries were never sent, because their originals were rejected; the tolerant re-score counts those reviews as not cached.

### The Gemini teacher on the same dev sample

| Guideline | Annotator | Valid / 100 | Mean points | Boundaries at sentence end / mapped | P(boundary given sentence end) |
|---|---|---:|---:|---|---|
| v1 | Gemini teacher (original) | 100 | 1.99 | 41/99 (0.414) | 41/67 (0.612) |

That is inside the voters' 0.58–0.80 range under v1. Change 16's 0.48 is from the full TRAIN set, a different population.

### Fixed by the orchestrator
- **Leakage guards.** They are explicit `raise AssertionError(...)` again (`compare_teachers.py`, `aspect_guidelines.validate_examples`), so `python -O` cannot strip them.
- **Cached-only replays.** They no longer rewrite `guideline_dev_ids.json`. Each replay still writes a new timestamped summary file, and never overwrites one.
- **Selection rule in the repo.** The registered selection and audit moved from the gitignored cache to `scripts/guideline_audit.py`, with the ranking as its own function and `tests/test_guideline_audit.py` covering eligibility, the F1 order, the κ and registered-order tie-breaks, and the one-time receipt. The reproduction command above now points there. The audit still finds 74 original cache files byte-identical and 44 new successful responses, all at cost 0.

### Not fixed, for any later round
- **Parser.** A tolerant `extract_json` and a full `{"reviews": [...]}` batch example are needed before any round with non-structured voters. They are not changed here, so the registered scores stay reproducible.
- **Envelopes.** New response envelopes should store the guideline name and its hash. `compare_teachers.py` can pass `guideline=` to `request_aspects` once teacher v2's `annotate_aspects.py` change lands, instead of the adapter.
- **Weighting.** An unweighted mean of pair F1s lets a voter that is 19% valid control two of the three pairs. Use pooled F1 or a per-voter validity floor.

### Orchestrator decision: no second guideline round now

Teacher v2 (change 18d) is annotated by Gemini under **v1** across `spotify_90d`, `gplay_apps` and `steam_games`, excluding the 224 manifest ids.
- **Why:** with LongCat parsed, no revision beats v1 on agreement. Both revisions cut coarser and at fewer sentence ends, the opposite of the owner's goal and of what the student learns easily. Gemini under v1 agrees with itself at F1 0.843 (change 18a), so the teacher is not the measured bottleneck.
- **When a second round would be worth it:** only if teacher v2 plus the retrain still misses E8 and the errors point at how cuts are defined. That round would need:
  - a fresh dev sample (seed 45, TRAIN minus the 224 ids), with seed 43 kept sealed;
  - a pre-registered tolerant parser, with v1 re-baselined at about 0.727;
  - a full batch-envelope example;
  - a finer, sentence-aligned rule;
  - pooled F1;
  - adoption only if it beats v1 on both samples and Gemini's own test-retest under it is at least 0.84.

