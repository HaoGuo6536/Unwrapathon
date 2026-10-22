# E7 real-data grouping — PLAN-012 change 17 (R8)

## Scope and provenance

Offline experiment on the rebuilt, single-pass snapshots; no network or Gemini calls,
no `.env` access, and no writes under `data/`. Base commit and final verification are
recorded below after execution. The output root is
`C:/Users/Hao Guo/.claude/delegations/unwrap2-p012c17-astra-1/`.

Both `data/processed/spotify_6w/dataset.json` and
`data/processed/spotify_90d/dataset.json` name the SAME raw file:
`C:/Users/Hao Guo/Documents/CodingProjects/Unwrapathon/data/raw/app_store/2026-10-21.jsonl`.
The 6w manifest specifies `window_days=42.0`; 90d specifies `null`, not an independent
90-day collection. Record-ID overlap is 17,999 of 18,106 6w records with 38,628 90d
records; 107 6w IDs are absent from 90d. Therefore 90d is an overlapping evaluation,
NOT an independent held-out test. Its labels and pairwise similarities were inspected
for the requested diagnosis before registration; only candidate grouping outcomes
on 6w and the style corpus were used for development.

`diagnose.py` re-verifies final labels against current member spans exactly as the group
stage does. Each real dataset has 19 eligible roots, all VERIFIED. It reproduced all
14 existing group IDs on each dataset with the original algorithm. The style snapshot
has 24 eligible themes and reproduced its eight groups. The embedder is the production
`Embedder(model_name="BAAI/bge-small-en-v1.5", fallback=None)`, CPU, `single_text_v1`.
HF offline and telemetry-disable environment flags plus a socket-connect denial guard
were active. Full raw/centred label cosine matrices and member-centroid comparisons
are in `diagnosis/<dataset>/*.csv`; row order and full label/summary text are in
`diagnosis/<dataset>/diagnosis.json`. Input file hashes are in `input_hashes.json`.

## Diagnosis

The current stage embeds `label + ". " + summary`, subtracts the eligible-label mean,
and cuts average linkage at similarity 0.45. High raw cosines are not directly
comparable to that centred threshold; raw bge embeddings are anisotropic.

| Dataset | Ads/Premium themes | Pair count | Raw label min / median / max | Centred label min / median / max | Centred pairs >= 0.45 |
|---|---:|---:|---|---|---:|
| 6w | 6 / 19 | 15 | .620901 / .790914 / .857638 | -.246289 / .301861 / .500146 | 3 |
| 90d | 8 / 19 | 28 | .669915 / .783263 / .925410 | -.235917 / .215466 / .683790 | 3 |

The 90d surviving pairs are podcast ads × ads/Premium demands (.4595), Premium
requirements × ads/Premium demands (.4917), and the two "good but ads" variants
(.6838). Pairwise threshold crossings alone do not imply a merge: average linkage
uses every cross-member pair. In particular podcast ads remains separate after the
stronger Premium requirements/demands pair forms.

### Controlled centring-reference ablation

Hold every label vector fixed. Write the reference as
`p * mean(ads vectors) + (1-p) * mean(other vectors)`, and change only p.
This is diagnostic, not a proposed production keyword/category rule.

| Dataset | p=0 | p=.1 | Actual topic share | p=.6 | p=.8 |
|---|---:|---:|---:|---:|---:|
| 6w median ads cosine | .524409 | .467199 | .301861 (6/19) | .075251 | -.110139 |
| 90d median ads cosine | .500285 | .442413 | .215466 (8/19) | .077159 | -.058945 |

This supports the hypothesis: a frequent topic contributes more of its shared
component to the reference being removed. It is not proof that all these themes
should merge: free-tier restrictions, paid podcast ads, and general ad annoyance
are different subtopics. The owner must judge the useful topic granularity.

### Member-block comparison

Compute each theme centroid from its normalized `block_embeddings.npy` members,
then normalize the mean. "Centred member" subtracts the all-block corpus mean
from that unit centroid and renormalizes. "Corpus-centred label" subtracts that
same all-block mean from label vectors instead of their own mean.

| Dataset | Space | Ads cosine min / median / max |
|---|---|---|
| 6w | Raw member centroid | .789060 / .856543 / .919928 |
| 6w | Centred member centroid | -.161293 / .241153 / .441943 |
| 6w | Corpus-centred label | .168093 / .542203 / .642566 |
| 90d | Raw member centroid | .791888 / .865761 / .961067 |
| 90d | Centred member centroid | -.206842 / .184014 / .666601 |
| 90d | Corpus-centred label | .224666 / .484798 / .808415 |

Members are not a clean independent safety signal: on 6w crash × shuffle reaches
raw member cosine .932236 / centred .596286, versus raw label .795959 / centred
.461169. On 90d crash × shuffle reaches raw member .928075 / centred .585116;
crash × widget reaches raw member .904332 / centred .573994. Shared app/playback
language and mixed reviews confound these embeddings too.

## Development alternatives (NOT 90d candidate scores)

All development outcomes use existing live-generated labels; no new labels were
requested. `development.py` and `develop_second_pass.py` preserve the probes.

- No centring, average linkage: 6w cuts .70/.72 yield one ads group but merge crash
  and shuffle. .74/.76 yield two ads groups but still that bad merge. .78 yields
  three ads groups and the bad merge. .80 separates the guards but leaves three ads
  groups. .82/.84/.86/.88/.90 leave 4/5/6/6/6 ads groups. The style corpus passes
  8/8 without mixing at every tested raw cut .70–.90.
- Corpus-block reference: 6w at .45 gives two ads groups, one praise group, no guard
  merge; style 8/8. .35/.40 merge crash/shuffle; .50 gives two praise groups;
  .55/.60/.65 leave 3/5/6 ads groups. This is viable, but requires a new reference
  input at each caller (the group stage and teacher detector); those files are
  outside this task's write scope. A corpus can itself be topic-skewed, so this is
  not a general guarantee against domination either.
- Combining labels with member centroids was considered but not fitted: the
  strongest forbidden pair's member similarity is higher than many desired pairs.
  It adds a second calibration without a convincing independent discriminator.
- Second pass: keep the centred groups as seeds, then merge groups by average RAW
  label cosine over ALL cross-member theme pairs. On 6w .70 merges crash/shuffle;
  .72 gives one ads and one praise group; .74 gives two ads and one praise group;
  .75/.76 give two of each; .78/.80 give three ads groups. No guard merge at
  .72–.80. Style stays eight pure triples at every tested cut .70–.80. Keeping the
  centred crash pair together prevents one of its themes being pulled into shuffle
  by a single high raw pair; the average to that existing pair is .704826.

## PRE-REGISTRATION — frozen before candidate scoring on spotify_90d

Registration time: 2026-10-21T23:53:57Z (UTC clock read immediately before this
record was authored). The record's initial bytes will be saved and hashed outside
this repo before any implementation run on 90d. No candidate grouping has yet run
on 90d. This section will not be revised in response to its result.

ONE change: add the raw-label average-linkage second merge pass described above.
Keep the existing mean-centred pass and its 0.45 similarity cut unchanged. Freeze
`TAU_GROUP_RAW = 0.74`. This is the highest tested development cut that retains
both <=2 ads groups AND one general-praise group without a crash × shuffle/widget
merge on 6w, while preserving the eight pure synthetic topics. It is development
selection, not an independently justified universal threshold.

Algorithm: start with the original centred memberships; consider only eligible
VERIFIED/PARTIAL root themes with nonzero finite raw label vectors. At each step,
merge the group pair with the largest mean raw cosine across every cross-member
theme pair iff it is >= .74; recalculate averages from those theme pairs, not from
equally weighted previous groups or normalized group centroids. Sort memberships
by theme ID to break ties deterministically. Invalid zero-direction raw vectors
stay singletons; a zero *centred* vector may merge if its raw direction exists.
Unlabelled, unchecked and REJECTED themes remain singletons; children are excluded.
IDs remain the existing hash of sorted member theme IDs. No lexical rules, manual
category lists, member IDs or dataset-specific branches enter the algorithm.

No new Settings field is needed: both thresholds are fixed constants in groups.py.
The public group_themes call stays compatible with both callers. No second fix,
threshold retry or alternative will be scored on 90d if this fails. Report any
failure honestly. Acceptance: synthetic >=7/8 and no mixed group; 90d ads/Premium
<=2 groups, zero crash × shuffle/widget merges, AND owner sign-off. Numeric success
alone is not full E7 acceptance.

The offline harness will recompute memberships and show every before/after group
with member theme labels. It will not call the group stage, label_groups, or any
provider; multi-member output labels/verdicts will be null and their IDs reported
as needing group labels. It will write only to the external `out/<dataset>/`
directories, never to data/processed. No promotion of artifacts is authorized.

## Results and verification

Numerical bars PASS; full E7 remains PENDING OWNER SIGN-OFF. No claim of general
semantic correctness or production promotion is made.

| Dataset | Groups before -> after | Ads/Premium groups | Praise groups | Crash x shuffle | Crash x widget |
|---|---|---|---|---:|---:|
| spotify_6w (development) | 14 -> 8 | 5 -> 2 | 4 -> 1 | 0 | 0 |
| spotify_90d (overlapping evaluation) | 14 -> 6 | 6 -> 1 | 3 -> 1 | 0 | 0 |
| style_variants (development) | 8 -> 8 | Eight topics recovered, purity/coverage 1.0 | No mixed groups | n/a | n/a |

Every style group ID is unchanged. Neither real dataset has an after-group spanning
two of the manual broad categories below; this is a report judgement, not a classifier.
6w's "Offline Playback and Download Requests" stays separate: its primary issue is
offline functionality even though its summary mentions Premium. Including it in a
broader Premium judgement would give THREE 6w groups, not two. This ambiguity does
not apply to the eight 90d themes named by the owner's six-group complaint. Paid
podcast ads and free-tier restrictions are now under one broad topic, but remain
distinct member themes for drill-down. The owner must approve that granularity.

Execution began 2026-10-21T23:58:28.576204Z and completed 23:58:38.915400Z.
The frozen registration was copied at 23:55:25.168035Z to `preregistration.md`, SHA-256
`f3491bb5af46df4b0894a5e5097083aabb0141b0c40ee5754851fcb5690d6f6c`.
`execution.json` pins the exact code, based on commit
`db12f8efe48202f85f10a765884ac5cdfe2cfd35`:

- groups.py: `e592768ae65cdfcf7ecdc5efda689b9b295acee07a2aa1b477a84ef205b97b0c`
- measure_e7.py: `0680c50e34e34b2d35a4cecce2eef1d2510a02fafb67b7573d6fdd4a1f28f9f7`

`run_once.py` exercised the actual measurement CLI once per dataset with socket
connections AND DNS denied. It compared every file hash in each input dataset
directory before and after: all unchanged. The style labels were reused, not
regenerated. `report_results.py` scores those saved memberships; its manual IDs
are report-only, never imported by production code or tests.

Outputs (relative to the external output root stated above):

| File | SHA-256 |
|---|---|
| out/spotify_6w/groups.jsonl | 19d64c2845b952a21e93371d5543e9da92ffc521de642c505b8fc86fb522bc57 |
| out/spotify_90d/groups.jsonl | 4b0aae6646e1e8da8fcc36bd4467dc843ee953138eb98179f7e741708ee3a75d |

Reproduction interface: `.venv/Scripts/python scripts/measure_e7.py --real-data
data/processed/spotify_90d --output-dir <NEW-EXTERNAL-DIRECTORY>`. Existing evaluation
outputs are refused rather than overwritten. The output is membership-only: empty
bucket counts, null temporal states, no label attempts. It is not a deployable
replacement for a complete group-stage artifact.

### spotify_6w: full before/after lists

Member labels below are existing theme labels, not newly generated group labels.

Before (14 groups):

| Group ID | Member theme labels |
|---|---|
| grp_0ec46c71d5789865 | User Dissatisfaction with Ads and Premium Prompts |
| grp_224fd5863c220807 | Dissatisfaction With the Redesigned Home Screen Widget |
| grp_4a6342342c967758 | Ads During Podcasts Despite Paying Premium |
| grp_4fa6eb838b5d2202 | Requiring Premium Subscription to Select Songs; Excessive and Frequent Advertisements |
| grp_527d951003c6e567 | Requirement of Premium for a Good Experience |
| grp_551335405f7c2c19 | Playlist Playback and Shuffle Glitches |
| grp_5644d8630d9edf72 | Concerns Over AI-Generated Music on Spotify |
| grp_7090d776001768d4 | Best Music Streaming App Feedback; High User Satisfaction and Music Recommendations |
| grp_8b28fe0caa8b8cb8 | Enjoyment of Music and Song Selection; Appreciation for Music Listening Experience |
| grp_af292c2d57a1ad5b | User Praise and Enjoyment of the App; Appreciation and Praise for the App |
| grp_b5ebc0c1e9aae272 | Offline Playback and Download Requests |
| grp_bb8082f8612ece85 | Excessive Ads in the App |
| grp_cdd4beb04c25c4e2 | Great App for Music and Podcasts |
| grp_e533e2ef2224e56c | App Unusable and Login Issues Post-Update; App glitches and 'something went wrong' errors |

After (8 groups):

| Group ID | Member theme labels |
|---|---|
| grp_224fd5863c220807 | Dissatisfaction With the Redesigned Home Screen Widget |
| grp_551335405f7c2c19 | Playlist Playback and Shuffle Glitches |
| grp_5644d8630d9edf72 | Concerns Over AI-Generated Music on Spotify |
| grp_8a1054c91feb80c7 | Enjoyment of Music and Song Selection; Best Music Streaming App Feedback; User Praise and Enjoyment of the App; High User Satisfaction and Music Recommendations; Great App for Music and Podcasts; Appreciation and Praise for the App; Appreciation for Music Listening Experience |
| grp_b5ebc0c1e9aae272 | Offline Playback and Download Requests |
| grp_bb8082f8612ece85 | Excessive Ads in the App |
| grp_e533e2ef2224e56c | App Unusable and Login Issues Post-Update; App glitches and 'something went wrong' errors |
| grp_ee7f44f17147fd9b | User Dissatisfaction with Ads and Premium Prompts; Requiring Premium Subscription to Select Songs; Excessive and Frequent Advertisements; Ads During Podcasts Despite Paying Premium; Requirement of Premium for a Good Experience |

Ads/Premium judgement (manual owner-review proposal, not grouping logic):

| Matrix index | Theme ID | Before group | After group |
|---:|---|---|---|
| 0 | th_0ae51565fc50c433 | grp_0ec46c71d5789865 | grp_ee7f44f17147fd9b |
| 6 | th_383625a9ed3cb2b9 | grp_4fa6eb838b5d2202 | grp_ee7f44f17147fd9b |
| 9 | th_7c632bd5e5700487 | grp_4fa6eb838b5d2202 | grp_ee7f44f17147fd9b |
| 11 | th_9215ad48411a72c9 | grp_4a6342342c967758 | grp_ee7f44f17147fd9b |
| 12 | th_977db01bc90fc940 | grp_bb8082f8612ece85 | grp_bb8082f8612ece85 |
| 16 | th_c424312ba3f5c46c | grp_527d951003c6e567 | grp_ee7f44f17147fd9b |

All ads/Premium pair cosines; * marks centred >= .45:

| Pair (matrix indices) | Raw label | Centred label |
|---|---:|---:|
| 0, 6 | .7909 | .2851 |
| 0, 9 | .8510 | .4648 * |
| 0, 11 | .7684 | .3604 |
| 0, 12 | .7987 | .3248 |
| 0, 16 | .8048 | .3019 |
| 6, 9 | .8576 | .5001 * |
| 6, 11 | .7672 | .3668 |
| 6, 12 | .6209 | -.2463 |
| 6, 16 | .8207 | .3729 |
| 9, 11 | .8110 | .4724 * |
| 9, 12 | .7962 | .2979 |
| 9, 16 | .7792 | .1867 |
| 11, 12 | .6622 | .0877 |
| 11, 16 | .7447 | .2803 |
| 12, 16 | .7366 | .0960 |

### spotify_90d: full before/after lists

Before (14 groups):

| Group ID | Member theme labels |
|---|---|
| grp_50f293256501417e | App is Good Despite Excessive Ads; App Has Too Many Ads |
| grp_71f71a038a1114b8 | Appreciation for Music Listening Experience; Enjoyment of Music and Favorite Songs |
| grp_7a1e6eddf5514f4a | Frustration With Premium Requirements; User Frustration With Frequent Advertisements and Premium Demands |
| grp_89d01b4d4b5be2f0 | User Feedback on AI Features and DJ |
| grp_a80fc7b6249c28a9 | Disapproval of the New App Widget |
| grp_ac9679b37bb92d22 | App Glitches and Song Playback Issues |
| grp_aec0928ea9b775bd | Ads During Podcasts Despite Paying Premium |
| grp_b52a89c01d55d7cd | Excessive Ads Interrupting Music Playback |
| grp_bea119816910bb8d | Excessive Ads and Free Tier Feature Restrictions |
| grp_d01467f3f3aaab52 | Repetitive Shuffle and Smart Shuffle Playlists |
| grp_ee36b90850af1fa6 | Praise for Spotify as Best Music App; Best Music Streaming App |
| grp_f357ead9c9dc5d42 | Excessive Ads and Restrictions for Non-Premium Users |
| grp_f655fd8316834928 | Positive App Appreciation and Enjoyment; General Praise for the App |
| grp_f757dfc228dbf39b | App Unusable After Updates Despite Reinstalling |

After (6 groups):

| Group ID | Member theme labels |
|---|---|
| grp_49f1f6c128137337 | App Unusable After Updates Despite Reinstalling; App Glitches and Song Playback Issues |
| grp_89d01b4d4b5be2f0 | User Feedback on AI Features and DJ |
| grp_a80fc7b6249c28a9 | Disapproval of the New App Widget |
| grp_c6b028f48b65d95a | Appreciation for Music Listening Experience; Praise for Spotify as Best Music App; Positive App Appreciation and Enjoyment; General Praise for the App; Enjoyment of Music and Favorite Songs; Best Music Streaming App |
| grp_cfdce70adc824b09 | Ads During Podcasts Despite Paying Premium; Frustration With Premium Requirements; Excessive Ads Interrupting Music Playback; App is Good Despite Excessive Ads; App Has Too Many Ads; User Frustration With Frequent Advertisements and Premium Demands; Excessive Ads and Free Tier Feature Restrictions; Excessive Ads and Restrictions for Non-Premium Users |
| grp_d01467f3f3aaab52 | Repetitive Shuffle and Smart Shuffle Playlists |

Ads/Premium judgement (manual owner-review proposal, not grouping logic):

| Matrix index | Theme ID | Before group | After group |
|---:|---|---|---|
| 0 | th_016d03a43a4ab1c0 | grp_aec0928ea9b775bd | grp_cfdce70adc824b09 |
| 1 | th_0db8307f2c610bba | grp_7a1e6eddf5514f4a | grp_cfdce70adc824b09 |
| 4 | th_5fa3b6be5604fc15 | grp_b52a89c01d55d7cd | grp_cfdce70adc824b09 |
| 7 | th_7b1c754abe2617c4 | grp_50f293256501417e | grp_cfdce70adc824b09 |
| 8 | th_7c69c1a38619724c | grp_50f293256501417e | grp_cfdce70adc824b09 |
| 12 | th_bd67700004b2c723 | grp_7a1e6eddf5514f4a | grp_cfdce70adc824b09 |
| 13 | th_cdf7b9447d019773 | grp_bea119816910bb8d | grp_cfdce70adc824b09 |
| 18 | th_f7afc9c9f59f1185 | grp_f357ead9c9dc5d42 | grp_cfdce70adc824b09 |

All ads/Premium pair cosines; * marks centred >= .45:

| Pair (matrix indices) | Raw label | Centred label |
|---|---:|---:|
| 0, 1 | .7190 | .1941 |
| 0, 4 | .7565 | .2222 |
| 0, 7 | .6949 | .0064 |
| 0, 8 | .7041 | .0740 |
| 0, 12 | .8145 | .4595 * |
| 0, 13 | .7611 | .2594 |
| 0, 18 | .8033 | .3784 |
| 1, 4 | .6699 | -.2359 |
| 1, 7 | .7324 | -.0120 |
| 1, 8 | .7333 | .0350 |
| 1, 12 | .8487 | .4917 * |
| 1, 13 | .7803 | .2087 |
| 1, 18 | .8122 | .3006 |
| 4, 7 | .7995 | .1146 |
| 4, 8 | .8172 | .2335 |
| 4, 12 | .8303 | .3487 |
| 4, 13 | .8190 | .2439 |
| 4, 18 | .8281 | .2506 |
| 7, 8 | .9254 | .6838 * |
| 7, 12 | .7469 | .0134 |
| 7, 13 | .7350 | -.1219 |
| 7, 18 | .7687 | -.0223 |
| 8, 12 | .7697 | .1423 |
| 8, 13 | .7605 | .0347 |
| 8, 18 | .7863 | .1027 |
| 12, 13 | .8176 | .3239 |
| 12, 18 | .8503 | .4260 |
| 13, 18 | .8644 | .4334 |

### Guard membership and group-label work still required

The crash/error roots are 6w `th_1e0a790c45e85485`, `th_29c278d956e18562`;
90d `th_7e62a6da3253729c`, `th_ead508ca555ba541`. Shuffle roots are respectively
`th_abbf6513a3b8bd07` and `th_583c3b8997fd8f80`; widget roots are respectively
`th_d23b21d2318ca9b8` and `th_aee8b42572598c0c`. Their after-groups are disjoint.

All multi-member evaluation outputs have null group labels/verdicts, not invented
or silently reused badges. New memberships require these live group labels:

- 6w: `grp_8a1054c91feb80c7` (praise), `grp_ee7f44f17147fd9b` (ads/Premium).
- 90d: `grp_49f1f6c128137337` (crash/errors), `grp_c6b028f48b65d95a` (praise),
  `grp_cfdce70adc824b09` (ads/Premium).
- 6w's unchanged multi-member `grp_e533e2ef2224e56c` and all eight unchanged style
  groups still need valid labels attached; their prior prompt caches may satisfy
  that without a new live request. No cache lookup or live labelling was attempted.

Wiring traced: `scripts/run_pipeline.py:17-19,45,62-66` dispatches `group`/`group2`
to `group/stage.py`. That stage re-verifies cached theme labels, calls group_themes
at line 55, and label_groups at line 95. `label/run.py:181-266` handles singleton
reuse, passing-citation prompts, cached structured calls and union-span verification.
The offline harness deliberately bypasses that writing/labelling stage.

### Verification and limitations

- Targeted tests: 46 passed. Tests cover the .74 boundary, two-theme antipodes,
  dominant-topic vectors, all-member weighting, canonical ties, zero raw vectors,
  singleton eligibility, stable hashed IDs, read-only outputs and refusal of live
  or secret-loading CLI flags.
- Full `.venv/Scripts/python -m pytest -q`: 1104 passed, 1 skipped, 1 failed.
  The failure is outside this task: `tests/test_measure_e9.py::test_size_cap_variant_matches_production_and_uncapped_stays_isolated`
  supplies a `StubHDBSCAN` with only fit_predict; the concurrent R6 round0.py edit
  now calls fit. The traceback never enters grouping. Neither file was edited here.
- Full Ruff initially found one owned import-layout issue (fixed), plus concurrent
  files' issues. Latest full check has only `scripts/compare_teachers.py:99` FURB167
  (`re.S`); the four owned Python files pass Ruff. The outside file was left alone.
- Structural checks found no sys.path mutation in src/scripts and no anthropic or
  google.genai import in verify/. No UT-DOM imports or dependency additions made.
- GitNexus group_themes: LOW, one direct caller (group.stage.run_stage).
  ast-grep additionally found scripts/annotate_aspects.py:201, missed by the graph.
  main (measure_e7): LOW, one file-level entrypoint caller. TAU_GROUP and the three
  inspected boundary/zero-vector test symbols had zero callers: UNKNOWN, not safe;
  ast-grep confirmed the constant's stage/tests usages and pytest-discovered test
  definitions. Only the zero-centred test required an edit; TAU_GROUP is unchanged.
- No Settings fields, planning files, ingestion code, round0 code, data artifacts,
  commits, branches, stashes or other workers' files were changed by this task.
- The raw second pass cannot undo a bad first-pass merge, and average linkage is
  not an all-pairs separation guarantee. There is no semantic proof for unseen
  topics. The 90d crash-pair-to-widget raw average is .732518, close to .74.
- This remains English bge on model-generated labels. Citation verification proves
  attribution, not label semantics. There was no fresh independent dataset, no
  adversarial multilingual evaluation, and no re-labelling or rebuilt pass 2.
- Existing production groups stay untouched and will not automatically update.
  After owner approval, a separately authorized group-stage run must generate or
  reuse valid group labels and recompute group counts/states. That stage's current
  metadata still reports the first-pass .45 cut; the offline report records BOTH
  cuts. The stage metadata file is outside this task's ownership.
- Recommendation: approve the broad 90d grouping only if podcast-paid ads and
  free-tier restrictions belong together in the main view; retain their member
  themes. Full E7 is NOT signed off by this numerical report.

## Review notes (Opus, high effort)

Verdict: **PASS WITH FIXES.**
- **Code.** Correct, deterministic and tested. The reviewer reproduced both output `groups.jsonl` files exactly, and the pre-registration section is byte-identical to its frozen copy.
- **Evidence.** The weak part. The 90d result is **non-confirmatory**, and E7 is not signed off on it.

### What 90d information was seen before the pre-registration
The diagnosis step printed 90d raw cosines before the pre-registration was written (diagnosis CSVs at 16:52:35, pre-registration at 16:55:25). These included every ads/Premium pair and the two crash × widget pairs (0.749 and 0.716, average 0.7325). The choice of 0.74 is defensible on `spotify_6w` alone ("the highest cut that keeps one praise group"). Still, 90d data was visible when it was made, and 6w alone allows any cut in (0.7048, 0.7443].

### Threshold sensitivity (reviewer's recomputation)

| τ_raw | 90d groups | 90d ads groups | 90d praise groups | 90d crash × widget | 6w groups | 6w ads groups | 6w praise groups | 6w crash × shuffle |
|---|---|---|---|---|---|---|---|---|
| 0.70 | 5 | 1 | 1 | merged | 6 | 1 | 1 | merged |
| 0.71–0.72 | 5 | 1 | 1 | merged | 7 | 1 | 1 | apart |
| 0.73 | 5 | 1 | 1 | merged | 8 | 2 | 1 | apart |
| **0.74** | **6** | **1** | **1** | apart | **8** | **2** | **1** | apart |
| 0.75 | 6 | 1 | 1 | apart | 9 | 2 | 2 | apart |
| 0.76–0.77 | 9 | 2 | 2 | apart | 9 | 2 | 2 | apart |
| 0.78–0.79 | 10 | 3 | 2 | apart | 10 | 3 | 2 | apart |
| 0.80 | 11 | 4 | 2 | apart | 11 | 3 | 3 | apart |
| off | 14 | 6 | 3 | apart | 14 | 5 | 4 | apart |

- 90d passes the bar only for cuts in (0.7325, 0.7709]. The frozen 0.74 sits 0.0075 above a crash × widget merge.
- On 90d, crash × shuffle never merges.

### Granularity: an owner decision
- **Ads.** `grp_cfdce70adc824b09` holds 8 of 19 90d themes. It joins *paying subscribers hearing podcast ads* (a churn signal, merged at 0.771, only 0.031 above the cut) with free-tier ad load and feature restrictions.
- **Failures.** `grp_49f1f6c128137337` joins *launch/login failure* with *in-app playback glitches* (0.759).
- **Praise.** Praise groups contain no complaints on either dataset, and no theme is mostly non-English.

These belong on the owner review page as part of item 2: one broad ads topic, or paid-user ad complaints kept apart.

### Downstream impact
- **Splitter inputs.** Group membership feeds the splitter's group space (`scripts/annotate_aspects.py`, `ingest/split_stage.py`, `ingest/split.py` `build_group_space`). With 6 groups instead of 14, podcast-ads vs free-tier and crash vs playback are no longer cross-group boundaries for the detector.
- **Fingerprints.** `scripts/train_splitter.py` fingerprints `themes/groups.py`, so this change invalidates the change-16/18 splitter fingerprints.
- **Order.** The granularity question must be settled before teacher v2 (change 18) builds its group spaces and before the retrain.

### Smaller findings
- **Fixed by the orchestrator:**
  - `measure_e7.py` set the HF offline variables at module call time, so they leaked into the pytest session. They are now set only by the CLI.
  - The merge cut is now a parameter of `_merge_raw_groups`.
  - The `TAU_GROUP_RAW` comment now cites this record and the passing range.
- **Still on 6w:** "Excessive Ads in the App" stays its own ads group (0.723), and "Offline Playback and Download Requests" sits at 0.698, 0.042 below merging into praise.
- **Follow-ups (not fixed):**
  - `group/stage.py` records only `tau_group: 0.45`. Neither `split_stage.load_group_inputs` nor `report/run_artifact.py` can tell old `groups.jsonl` files from new ones: write `tau_group_raw` and an algorithm version into `group_stats.json` and check them.
  - `_merge_raw_groups` cost is cubic in the theme count (8.3 s at 200 themes); a Lance–Williams update would remove it.
  - PLAN-012 change 4's text and the two-theme antipodal risk row need amending, and change 15's S5.3 text must describe both passes.
- **Next evidence:** confirm the frozen 0.74 on new data. The multi-app Google Play and Steam datasets (`docs/research/2026-10-21-multiapp-corpus.md`) are independent of Spotify, and should be checked before E7 is signed off.

## Independent check: Google Play and Steam (orchestrator, 2026-10-21)

The frozen rule (centred 0.45, then raw 0.74) was run unchanged on two datasets that share nothing with Spotify. Both were built today from the multi-app pulls (`docs/research/2026-10-21-multiapp-corpus.md`), with pass 1 only and live labels:
- `gplay_apps`: 8 Google Play apps. 47 top-level themes, all VERIFIED (47 label calls).
- `steam_games`: 10 Steam games. 44 themes, all VERIFIED (44 calls).

The production group stage gave 21 groups on each dataset. An offline sweep (same embedder, same label re-verification as the stage, no writes under `data/`) compared the result with the centred pass alone, which gives 24 and 31 groups.

**Merges the raw pass adds at 0.74** (my judgement of each, for the owner):

| Dataset | New group | Judgement |
|---|---|---|
| gplay_apps | App reliability issues + updates causing bugs + extremely poor app quality | duplicate ✓ |
| gplay_apps | Friendly drivers and excellent service + appreciation for DoorDash convenience and drivers | duplicate ✓ (Uber and DoorDash share it, a dataset-mixing effect) |
| steam_games | Elden Ring: acclaimed entry point to Souls games + masterpiece open-world soulslike | duplicate ✓ |
| steam_games | Three cozy farming / relaxing gameplay themes (Stardew Valley) | duplicate ✓ |
| steam_games | Six generic praise themes (high praise, playtime and replayability, addictive gameplay, enhanced by mods, abundant content, best game ever) | duplicate ✓ (the mods theme is borderline) |
| steam_games | Baldur's Gate 3: praise as an RPG + appealing D&D adaptation | duplicate ✓ |
| steam_games | Praise for Terraria + acclaim for Cyberpunk 2077 | judgement call: generic praise for two different games |
| steam_games | Developer disconnect: anti-cheat backlash breaking mods, great game undermined by developer decisions, Arrowhead hostility, developers leaving bugs unfixed, **plus "Addictive frustration and life-ruining sentiments"** | 4 of 5 belong; **1 wrong member** (joke "ruined my life" reviews) |

**Result.** Of 8 merges, 6 join clear duplicates, 1 joins generic praise across two products, and 1 group gains a wrong member. No group joins a complaint with praise.

**Sensitivity.** At 0.76, `gplay_apps` is unchanged. `steam_games` keeps only the cozy-farming and generic-praise merges, losing both the wrong member and four true duplicates. The frozen 0.74 stays; this check is descriptive, not a pre-registered bar.

## Production relabel: attempt 1 fails the guard bar (orchestrator, 2026-10-21)

The single-pass reports for `spotify_90d` and `spotify_6w` were regenerated (`--from temporal --until report --no-split`) to give the UI real topics.

**The themes were re-labelled.** In single-pass mode the label stage runs after `temporal`, so its prompts differ from pass 1's. All 28 + 37 themes were re-labelled live (0 cache hits) and every label is VERIFIED, but the wording changed. With the new labels, change 17's frozen rule gives:

- **`spotify_90d`: 7 topics.**
  - Ads/Premium: 1 group of 8 themes ✓.
  - Praise: 2 groups.
  - **Crash × widget merged** ✗: "App Unusable and Buggy After Recent Updates" + "Discontent with New Widget Update".
- **`spotify_6w`: 6 topics.**
  - **Crash × shuffle merged** ✗: "App Unusable and Broken by Recent Updates" + "App Unusable Due to Errors and Bugs" + "Playlist Playback and Shuffle Repetition Issues", with "Ads and Playback Issues During Podcast Listening" also pulled in.

**No single cut works across the two labelings** (offline sweep, same embedder):

| Cut | 90d ads groups | 90d crash × widget | 6w crash × shuffle |
|---|---|---|---|
| 0.74 | 1 | merged | merged |
| 0.76 | 2 | merged | apart |
| 0.78 | 3 | apart | apart |

**Verdict: E7's real-data bar fails** on the production labels with attempt 1's rule. Label-text cosine moves with Gemini's wording, so a raw-label threshold has no stable margin; the review's fragility finding is confirmed. Change 17 goes to a second attempt with a signal that does not depend on the wording. The current single-pass `run.json` files stay for UI testing, but they are not the topic list for owner sign-off.
