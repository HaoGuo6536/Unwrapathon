# Two-pass pipeline and polarity membership — 2026-10-21

Execution record for PLAN-012 changes 12 and 10. This is prep/learning code, not
permission to reuse pre-written code at the event. No live rebuild, Gemini calls,
real teacher-label access, production-student fitting, or E8 test scoring was
performed. Fitted synthetic students are used only in isolated unit-test fixtures.

## Design and CLI

The default runner order is:

```text
ingest → embed → themes → label → group → split → embed2 → themes2
       → temporal → label2 → group2 → report
```

Unsuffixed embed/themes/label/group name pass 1; suffix `2` names pass 2.
`--from` and `--until` are inclusive, ordered slices. Examples:

- `--from group --until themes2`: group, split, embed2, themes2, on a dataset that is
  not split yet (for example after `--until label`).
- `--from themes2`: reuse a completed split and pass-2 embeddings, then run the tail.
- `--from temporal`: temporal, label2, group2, report.
- `--until group`: stop after pass-1 grouping (no cut yet).
- `--from report --until report`: report only; no model/clustering imports.
- `--from split --until split`: execute only the split stage.
- `--no-split`: original ingest/embed/themes/temporal/label/group/report order.
  Suffix-2 names alias the base name in this mode. Its reason is persisted as
  `FALLBACK: split: --no-split requested; single-pass` in `meta.fallbacks`.

A full restart from ingest/embed removes the prior learned cuts using the existing
segmenter before pass 1, and deletes the superseded `pass1/` snapshot. A completed
split replays its recorded result without cutting again. Once a dataset is split,
pass-1 `themes`, `label` and `group` and any `--no-split` slice are refused unless
the run restarts at ingest or embed; use `themes2`/`label2`/`group2` for the final
pass. Pass-1 labeling/grouping discards a stale final-run `temporal.json` only when
the same run rebuilds pass 1 (it starts at ingest, embed or themes) or re-runs
temporal; otherwise, if `temporal.json` exists, the runner refuses rather than
delete it. A `--from embed2`/`themes2` slice needs an existing `split_stats.json`.
`--from split` with unusable params records the FALLBACK and runs the single-pass
tail (temporal, label, group, report).

`pipeline_timings.json` retains its served seven-field schema, aggregating repeated
stage durations within the invocation. `pipeline_pass_timings.json` records each
executed pass separately, including split. No served schema changed.

## Split stage and provenance

`ingest/split_stage.py` executes the existing students; `split.py`, the annotation
script, and the trainer are unchanged. The default attempt-2 parameter pin is:

```text
5026fc380f565e5d6f4bd8c8260f01d774ff40e77ca44a2f5ed5047f543a3765
```

The artifact is for BAAI/bge-small-en-v1.5, `single_text_v1`, eight candidates and
m = 0.075. `--split-params PATH --split-params-sha256 HEX` permits an operator-pinned
replacement; a different artifact is never silently trusted by hashing itself.
The stage validates the hash, feature/encoding identity, student shapes and finite
parameters. It rebuilds the centred group space with the same `build_group_space`
helper as training, from pass-1 groups, themes and aligned block embeddings. The
groups it receives differ from training's in one respect: the live group stage
verifies labels with change 11's member spans, while `train_splitter.py` rebuilt
its groups with the legacy span-free verifier. The dry run below rebuilt the
trainer's groups itself, so it did not exercise the production group path.
Group/label input hashes and the root-theme partition are checked first.

Only countable records are cut. Each existing block is scanned with contextual
token states, canonical half CLS encodings, the fitted boundary student, the
registered margin, and attempt-2 duplicate-cut suppression. Cut children have
contiguous `record_id:ordinal` IDs and exact offsets into `content`; boundary
whitespace is excluded so raw-span mapping remains compatible with change 11.
Uncut records retain their original blocks. `split_manifest.json` identifies only
children of a cut block as split spans (not every block of a cut record).

Before records are overwritten, `pass1/` receives byte copies and SHA-256s of:
records, ratings, themes, labels, groups, block embeddings/IDs, dataset manifest,
ingest/embed/themes/label/group statistics, and both timing sidecars when present.
The exact parameter bytes are copied there too. A pending/complete publication
marker rejects interrupted generations; an explicit ingest/embed restart recovers.
An input change during scanning aborts before record publication. The post-pass
checks the frozen record, parameter and provenance hashes.

Missing/mismatched params cause a logged single-pass fallback before a full run.
Absent/incompatible group inputs cause no record rewrite and skip embed2/themes2;
temporal and final labeling/grouping/reporting still run. `split_stats.json` holds
cut counts, the countable-record denominator, cut share, histogram, per-record
counts, missing-rating information, cache statistics and fallback messages.
`build_run` only adds split fallbacks to its existing union: its embedding-hash
mismatch check is unchanged and still fails report generation.

The split cache is exclusively `data/cache/split/encodings.sqlite`. It stores
text-keyed CLS vectors and reduced contextual gap/token features, not production
embedding-cache rows. Feature keys include model, encoding, candidate limit,
complete group space, and splitter source hash. Batched cache lookup deduplicates
texts; encoding still obeys `single_text_v1`. Completed blocks commit independently
for resumable scans. Pass-2 embed uses the existing production text-keyed cache:
the integration fixture verifies exactly two new vectors for its two new spans.
Neither `embed.stage.run_stage` nor the embed cache needed a change.

## Ratings and polarity membership

Ingest writes `ratings.json`, mapping each retained record ID to its own raw
review's `metadata.score`, joined by `(source_type, external_id)`, not duplicate
text. Only integer stars 1–5 are accepted; missing, invalid, boolean or conflicting
scores become null. Incremental ingestion preserves prior ratings when that raw
review is absent. `EvidenceRecord` is unchanged.

Missing stars use `params.polarity.mean[-1]`: the TRAIN span-weighted rating mean
(3.4438423645320198 for this pin), not a constant selected from test data. Missing
count/share and this fallback value are logged and saved. Ingest also records its
missing-rating share.

After pass-2 consolidation/build, the polarity student consumes each block's
embedding row plus its review's rating. Theme majorities and centred centroids
are frozen before the simultaneous correction. A majority must reach 60%; a
weaker majority imposes no constraint. Only split spans with a differing class
move, to the best same-polarity top-level theme meeting `settings.tau_adopt` in
the fixed corpus-centred consolidation space. Equal scores break by theme ID;
zero residuals/centroids supply no directional evidence. With no eligible target,
the span becomes noise. Unsplit blocks never move.

Departed child memberships are removed; incoming spans are adopted by a parent,
not retroactively assigned to founding children. Empty themes disappear; nonempty
themes are not dropped merely for becoming weak, which would incorrectly move
unsplit blocks. IDs stay stable; raw-space D3 centroids and record membership are
recomputed. Moves (source, destination or noise, polarity, cosine), totals,
threshold and before/after distributions are written to `themes_meta.json`.

The E8 mixed-theme measure is recorded for frozen pass 1 and final pass 2 using
the same student/rating policy: themes having at least 30% opposite-polarity blocks.
“Opposite” is positive versus negative; neutral/mixed classes and unconstrained
themes remain visible in distributions. Both all-theme and top-level counts are
reported so hierarchy cannot silently change the interpretation. Correction uses
any differing class, not only the positive/negative pair.

## Impact checks and scope

GitNexus upstream checks used `-r Unwrapathon` and explicit `-f` disambiguation:

| Symbol | Graph risk | Transitive dependants | Action |
|---|---|---:|---|
| runner `run_one` | LOW | 2 | Add split and pass-2 dispatch |
| runner `main` | LOW | 1 | Add orchestration/fallback/resume handling |
| runner `stage_range` | LOW | 2 | Add inclusive pass naming |
| runner `STAGES` | UNKNOWN | 0 | Graph said LOW; zero is not evidence of safety |
| themes `run_stage` | LOW | 2 | Add opt-in post-pass; default standalone behavior unchanged |
| `build_themes` | LOW | 3 | Unchanged; post-pass is separate |
| embed `run_stage` | LOW | 2 | Unchanged; existing cache is sufficient |
| `segment` | LOW | 3 | Unchanged; reused for explicit restart |
| ingest `run_stage` | LOW | 2 | Add ratings sidecar/stats |
| `build_run` | LOW | 1 | Add split fallback union only |

The modified existing runner-test symbols were also checked before editing.
Structural ast-grep searches confirmed STAGES usage in range selection, argparse
and tests, runner dispatch, dynamic stage calls, and the build/segment callers.
No HIGH/CRITICAL graph result was observed. Dynamic dispatch is why graph counts
are not treated as complete. New modules required no pre-existing-symbol impact
check. No planning files, verifier code, contracts, dependencies, production data,
aspect cache or splitter artifacts were edited. No commit or push was made.

## Verification

Final-source commands, with offline model loads, dotenv disabled and fake label
clients only:

```text
HF_HUB_OFFLINE=1 .venv/Scripts/python -m pytest -q tests/test_split.py tests/test_train_splitter.py tests/test_annotate_aspects.py tests/test_themes.py
121 passed, 1 warning in 82.74s (0:01:22)

HF_HUB_OFFLINE=1 .venv/Scripts/python -m pytest -q
1016 passed, 1 skipped, 15 warnings in 185.99s (0:03:05)

.venv/Scripts/python -m ruff check src scripts tests
All checks passed!

ast-grep run -l python -p 'sys.path.$M($$$)' src/ scripts/
[no output; exit 1 = no matches]

cd web && npm run build && npm test
TypeScript/Vite build passed (31 modules).
Test Files 4 passed (4); Tests 70 passed (70).
```

Warnings are the existing UMAP transform/precomputed-index warning and sklearn
HDBSCAN copy-default warning. Full pytest includes Streamlit/report tests. CLI
`--help` and `git diff --check` also passed. Tests cover exact thresholds, movement,
noise, unsplit immutability, child cleanup, fitted synthetic/named splits,
provenance, replay, interruption recovery, input drift, missing params/groups,
ratings, cache reuse, report mismatch, stage slices, and fake-client label-to-report
execution. Raw command logs are under `data/cache/split/*-final.txt`.

## Dry run

The offline dry scan uses a scratch copy, not `data/processed/`. Its group space
reconstructs the trainer's legacy pre-rebuild label verification/grouping and
asserts exact equality with the frozen parameter artifact: 12 groups, identical
group IDs, corpus mean and vectors. This is not the live rebuilt group space.

The scan used split-specific cached encodings. Four worker encoders, plus eight
tail-warming workers, checked bitwise CLS and token-offset/state equality on both
named real cases before writing cache entries. These were local CPU workers, not
agents or API clients. The final-source replay completed in 158.3746500999987s,
with all 41,002 scanned block-feature requests hitting the split cache.
Initial outputs were preserved; final results, named cases and seeded examples
matched the initial run exactly (excluding timing/worker/cache counters).

Artifacts under `data/cache/split/`:

- `scratch/spotify_90d/`: initial dry generation.
- `scratch/spotify_90d_final/`: completed final-source generation with `pass1/`.
- `dry_results.json`, `dry_examples.json`, `dry_validation.json`: final measurements,
  newly cut parent-block parts, and whole-dataset invariant checks.
- `initial-dry_results.json`, `initial-protected-*.json`: preserved initial evidence.
- `dry-check.log`, `warm-tail.log`, `final-dry.log`: execution logs.
- `dry_check.py`, `warm_tail.py`, `verify_dry.py`, `validate_dry.py`: execution-only
  scratch drivers; none read teacher annotations or fit production students.

Results (PRE-REBUILD groups, not E8 test scores):

```text
Total records:                       38,628
Countable records (cut denominator):  37,084
Records cut:                          6,347
Cuts:                                10,497
Cut share:                         17.115198% (0.17115197929025994)
Missing ratings:                    0 / 38,628
Excluded token candidates:          0
Final blocks:                       53,075
New split parts:                    17,000
Fallbacks:                          []

Cuts per countable record -> records
0  -> 30,737
1  ->  3,669
2  ->  1,667
3  ->    699
4  ->    208
5  ->     76
6  ->     16
7  ->      9
8  ->      2
10 ->      1
```

The histogram totals and weighted cut count were programmatically checked. All
38,628 records retain their non-block fields; every block has the expected ID,
ordinal and exact content slice; uncut records' blocks are identical. All pass-1
manifest hashes validate. Hash comparisons across both runs found 2,053 protected
files unchanged (production artifacts, splitter cache, AGENTS and verifier files).

### Named real cases: quality failures remain

- `thank you to the devs for the help. app is working once again`: **one cut at
  content offset 17**, producing `thank you to the ` and
  `devs for the help. app is working once again`. This violates the intended
  no-cut behavior. The stage strips boundary whitespace when publishing blocks.
- `nice songs but too much adds`: **no cut**, still missing the intended contrast.

The fitted no-cut unit fixture passes, but that proves stage behavior with its
fixture, not the production student's quality. The seeded sample also contains
mid-phrase cuts (`Just a little | expensive`, `download | it sooner`,
`black | screen`). These are reported failures of the frozen pre-rebuild student,
not grounds to change its margin, suppress exceptions with words, or inspect the
held-out teacher split. Integration is green; E8/quality acceptance is not claimed.

### Ten seeded examples

`random.Random(42).sample(sorted(cut_record_ids), 10)`. The following are only the
newly cut parent-block parts, not unrelated pre-existing blocks from each record.
` | ` denotes a new cut; text and record IDs are preserved.

1. `d2504b61-ae36-5270-9f84-7573f07b6570` (2 cuts):
   Excellent. | Just a little | expensive for the individual package.
2. `230de181-24cf-52f5-a690-6d83d6a59ff0` (1 cut):
   Spotify is becoming frustrating for free users. We can’t freely skip songs, manually choose music, or change songs without Premium. I understand that ads support the free plan, | but if we already watch advertisements, why are basic controls still restricted?
3. `085a3e20-bcc5-5e64-99bf-59c25452aa54` (1 cut):
   DEFINITELY won't settle for another music/podcast app again. i'm not sayin Spotify is anything "special" | it's jus works exactly how you'd want/expect of one of these apps too work.
4. `f52a8b9f-a4f5-5645-b10e-c9ccc388bc11` (1 cut):
   it's so good | but it's so many ad
5. `5814dddd-14be-530a-87e7-6749e42435d3` (1 cut):
   This app is pure butt now. i used to love it but the free version is unbearable i | cant go ONE SONG in my playlist without it going to a random terrible sounding spanish phonk song. ive given up on spotify.
6. `4ebf219a-cae6-57ca-b47c-9d39a2b24f5e` (1 cut):
   there's no excuse for such a poor app. | barely works, needs full bars 5g to play music? nah we were doing this on 3g 20 years ago. stop spending my data to track me. especially after i paid for premium.
7. `46a42931-6945-5187-8b55-be9c1e601e5a` (1 cut):
   it's very very okay, | and the sound is very nice in the ear
8. `2b6ea961-4e9a-581a-b7ee-765a934a212e` (1 cut):
   oh my goodness I'm mad that I didn't download | it sooner.
9. `f358d392-a7e4-56b3-a13a-fe544cf8e26d` (2 cuts):
   This app is very accessible and great IF you have premium. Without it, | it's very inconvenient. Lots of ads. Just general low quality of life. But if you do get premium, | it's a great music app. no complaints.
10. `1fedb4e7-f3bb-5f66-a9d8-e9b0bb01d894` (1 cut):
    Premium Member ♡ All 15 yrs ⭐️⭐️⭐️⭐️⭐️ JULY 2026 = ZERO STARS 🆘️ App is currently a black | screen. It doesn't launch, doesn't load - it has done nothing for 5 days. *Android *Fire TV App I WANT MY MUSIC🎶NOT THE $

## Orchestrator handoff (not executed here)

Wait for the owner's round-0 decision. Then run the live two-pass rebuild for each
dataset with its existing manifest/raw selection and the approved round0 value:

```text
HF_HUB_OFFLINE=1 .venv/Scripts/python scripts/run_pipeline.py --dataset spotify_90d --round0 <approved-round0>
```

Omit `--offline` for the authorized live label/group calls: that flag deliberately
requests cached labels. `HF_HUB_OFFLINE=1` still keeps embedding model loads local.
Use the analogous command for the other dataset; do not substitute this scratch
dry output for a rebuild. If the owner approves a retrained parameter artifact,
pass both its path and explicit recorded SHA-256. The present default remains the
pre-rebuild attempt-2 pin, not a claim that its known train-CV weakness is resolved.

After the rebuild, evaluate E8's mixed-themes reduction and zero-final-citation
`OUTSIDE_MEMBER_SPAN` attribution bar from the saved pass1/final generations.
E8 test scoring also remains PENDING until after that rebuild and the orchestrator's
approved retrain/single-score protocol. This implementation/dry scan does not
waive the boundary-F1 blocker, tune a test threshold, or claim those bars passed.

## Review notes (Opus, high effort)

Verdict: **PASS WITH FIXES.** The reviewer confirmed:
- the stage order, the `--no-split` single pass with its FALLBACK, and the params fallback;
- the parameter pin (`5026fc38…`) and validation;
- that whitespace trimming can never produce an empty block;
- the `record_id:ordinal` ids, the pending/complete fence and the input-drift check;
- that the polarity features match training (normalised bge CLS rows plus stars through the same scaler);
- the ≥ 60% majority and the frozen centroids;
- that `build_run` tolerates a missing `split_stats.json`, and that the `embedding_sha256` mismatch still fails;
- that `verify/`, `split.py` and `pyproject.toml` are unchanged and `data/processed/` was untouched;
- every dry-run number in this record, recomputed from `data/cache/split/dry_results.json`.

Fixed by the orchestrator:

- **M1.** Pass-1 `label`/`group` could run on a split dataset (relabelling the pass-2 themes) and deleted the final run's `temporal.json`. Now:
  - a split dataset refuses pass-1 stages unless the run restarts at ingest or embed;
  - `temporal.json` is dropped only when the run rebuilds pass 1 or temporal;
  - otherwise the runner refuses.
- **M2.** `--no-split` on a split dataset overwrote the real `split_stats.json` and mislabelled the run. It is now refused unless the run restarts. On a single-pass dataset, the FALLBACK is written on a restart or when no `split_stats.json` exists.
- **Minor 2.** The post-pass now uses `settings.consolidation_space` instead of a hard-coded `"centered"`. That is the same value today.
- **Minor 4.** `--from split` with unusable params now runs the single-pass tail instead of exiting with an error.
- **Minor 5.** `--from embed2`/`themes2` without `split_stats.json` is now a clear error rather than a raw `FileNotFoundError`.
- **Minor 6.** `prepare_pass1` now deletes the superseded `pass1/` snapshot.

Tests were added for each guard (`tests/test_pipeline.py`). The old `--from label --until group` test asserted the behaviour M1 flagged, so it now asserts the refusal.

For the owner and the post-rebuild evaluation (not code fixes):

- **M3. The E8 mixed-themes bar may be degenerate.**
  - Scored on the dry scratch's pass 1 with the pinned student: 1 of 32 themes is mixed, and **0 of the top-level themes**.
  - The theme polarities are 19 negative, 9 positive and 4 with none.
  - "Fewer mixed themes in pass 2" therefore cannot improve on the top-level count, and needs 1 → 0 on the all-themes count. These are pre-rebuild numbers.
  - Added to owner review item 8.
- **Minor 1. Many split spans may go to noise.**
  - The reviewer's approximation (`polarity_probe.py`) scored cached CLS vectors of 1-cut parts against their parent theme's pass-1 polarity. 1,555 of 3,890 (40%) differ from it.
  - 275 of those are predicted neutral or mixed, and no theme has a neutral or mixed majority, so they must go to noise.
  - This follows change 10's text ("differs"), but works against PLAN-012 §1's "mixed reviews count for each topic". It is reported after the rebuild.
- **Minor 3.** The production group space differs from training's in its verifier (see "Split stage and provenance").
- **Minor 7. Rating conflict policy.** Conflicting scores become null and then the training mean, even though ingest kept one specific item. It never fired here (0/38,628 missing), so it is unchanged.
- **Nits.** `tests/test_split.py` imports the `split_data` fixture from `test_pipeline`, as `test_groups` and `test_measure_e9` already do. The feature-cache key does not hash `embed/model.py`, so an encoder change needs a new `ENCODING_SCHEME`.
