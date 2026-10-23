# PLAN-012 change 21 — owner topic granularity on purified themes

## Result

Implemented the recorded **R15 per-dataset override**, not a general distinctness
classifier. On `spotify_90d`, paid-podcast theme `th_016d03a43a4ab1c0` becomes a
singleton, and `th_790bb2bed1c812ec`, `th_6fb5dd96f24de899`, and
`th_e2234406960bd775` become one appreciation/best-music-app topic. The topic count
stays 11: one split and one merge. Numeric E7 passes; **owner sign-off is pending**.
The worker performed no deployment, live relabelling, commit or push. The orchestrator
committed the change after review (`47ce6a1`) and ran the live relabel; see
"Orchestrator review and live relabel" below.

The bounded general-rule attempt failed all 24 development configurations. High
member separability is mostly a consequence of clustering in those same embedding
features: even explicitly same-topic synthetic styles separate perfectly. The
appreciation text supports merging despite that statistic: the central reviews
say “I love Spotify”, “best music app”, or “best music streaming app”, rather than
expressing different needs. Podcast members discuss a genuinely different content
surface and paying-user ads, though this theme also contains podcast playback and
recommendation complaints. A separate podcast topic is justified; **its current
membership is not exclusively paid-ad complaints**. Changing that membership is
outside this task.

## Scope, custody and reproducibility

Base HEAD: `0ff08cb3816262bcf418ac706b1b0f9dfad014c2`.
All run artifacts live under **RUN**:
`C:/Users/Hao Guo/.claude/delegations/unwrap2-p012c21-astra-1/`.

- Read `AGENTS.md`, SPEC-001, the PLAN-012 registry/requirements, both earlier E7
  records, the purity record, and R15 in the owner decisions/review records.
- Verified every supplied `inputs/input-hashes.txt` entry before copying.
  `input-hashes.json` additionally hashes every frozen input file, including
  records, labels, embeddings and label-cache entries. The entire frozen input
  tree was hashed again after execution and was unchanged.
- Copied `inputs/processed` and `inputs/cache` to `RUN/data`; all stage writes were
  confined there. Set `UNWRAPATHON_DATA_DIR=RUN/data`. No real processed dataset
  was read, no junction was needed, and nothing under repository `data/` was written.
- The style corpus was copied read-only from `data/cache/e7`, including its truth,
  existing real labels and label-cache entries. Its source hashes are in
  `start.json`; copied inputs are in `copied-data-hashes.json`.
- Spotify inputs are purified. **Both Google Play and Steam lists here are
  PRE-PURITY**. Their later purified generation is the orchestrator's rerun,
  not an outcome claimed here.
- Model: local `BAAI/bge-small-en-v1.5`, production `single_text_v1`, no fallback.
  `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, telemetry disabled. Socket/DNS
  guards rejected external networking. The stage harness allowed only Windows
  asyncio's loopback socketpair; provider construction/calls were also denied.
- `diagnose.py`, `develop.py`, `evaluate.py`, and `report_tables.py` preserve the
  actual computations. No synthetic API response or invented review was used.

`evaluate.py` exercised the updated `measure_e7.main` offline path on every corpus,
then the pre-task committed group stage, the new stage with overrides off, and the
new stage with overrides on. All API-call counts were zero. The off stage's
`groups.jsonl` bytes matched the pre-task stage on every corpus. Fresh on-stage
memberships matched the measurement outputs exactly. This verifies the off path
against executed old code, not just two invocations of the new helper.

## Diagnosis method and interpretation

Normalize stored block embeddings. For each comparison, take each side's union of
member blocks; exclude overlapping blocks and all records shared across sides.
Use the full remaining arrays for centroids. The centred statistic is the cosine
between normalized `(mean(unit members) - mean(unit all corpus blocks))` vectors.
This definition differs from subtracting a corpus mean from an already normalized
member centroid; it is stated here to make reproduction unambiguous.

CV uses at most 1,000 blocks per side, deterministic sampling seed 42, five-fold
`StratifiedGroupKFold(shuffle=True, random_state=42)` grouped by record ID, and
`LogisticRegression(C=1, class_weight="balanced", max_iter=1000)`. Report mean fold
balanced accuracy, not ordinary accuracy on imbalanced sides. kNN uses equal
samples of at most 300 blocks per side, cosine neighbours, k=10, excluding all
blocks from the query's own record. Its cross-side fraction has chance near 0.5.
Samples are the ten closest blocks from distinct reviews to each member centroid.
All fold scores, exact text, original full reviews, IDs and label cosines are in
`diagnosis/<dataset>/pairs.json`; label vectors are in `label_vectors.npz`.

The podcast-vs-rest comparison excludes 34 shared records. Appreciation-vs-union
excludes 41; appreciation-vs-first and appreciation-vs-second exclude 39 and 2.
The resulting CV scores are almost identical to already-merged calibration pairs;
they **cannot independently establish semantic distinctness**. Root clusters were
constructed using these embeddings before CV, so CV is a descriptive cluster
separability measurement, not an unbiased semantic generalization estimate.

As an additional text diagnostic, case-insensitive substring counts on all member
blocks are below (descriptive only; no lexical features enter production):

| Theme | Blocks | “spotify” | “streaming” | “best” | “podcast” | “premium” |
|---|---:|---:|---:|---:|---:|---:|
| `th_016d03a43a4ab1c0` podcast | 584 | 116 | 3 | 3 | 517 | 153 |
| `th_790bb2bed1c812ec` appreciation | 2644 | 2617 | 161 | 442 | 230 | 47 |
| `th_6fb5dd96f24de899` best music app | 3251 | 26 | 7 | 1181 | 211 | 28 |
| `th_e2234406960bd775` best streaming app | 314 | 4 | 260 | 167 | 18 | 10 |

This supports a wording-based interpretation of the appreciation split. It does
not assert every review is interchangeable; centroid samples are not a random
semantic audit. Evidence: `text-diagnostics.json` and the verbatim samples below.

## Frozen protocol and bounded development result

The complete frozen protocol is `RUN/protocol.json`, SHA-256
`3e940e876366e52f4d0bbbe8a455c35d5854f098867f0697a5f79dcfd9f2297b`.
Receipt time: `2026-10-23T02:13:29.592227+00:00` (October 22 PDT).
Selection receipt: `2026-10-23T02:13:29.708233+00:00`.
Evaluation began `2026-10-23T02:18:44.065276+00:00`, completed
`2026-10-23T02:19:26.641419+00:00`. The receipt hash was checked before evaluation.
90d diagnostics/current groups were visible before registration, as requested;
no candidate grouping on 90d preceded registration. Spotify 6w overlaps 90d and
neither is an independent held-out dataset.

Frozen general-rule specification (`member_separability_guard_and_rescue`, v1):

1. Keep corpus-dual-view representation, title weight .75, base cut .53.
2. Veto a candidate group union if **any** cross-founder pair's CV balanced
   accuracy exceeds the veto threshold.
3. Rescue a label-centroid-near pair at cosine >= .45 but below .53 only if
   **every** cross-founder accuracy is <= the rescue threshold. Ordinary merges
   retain the .53 every-founder guard; rescue merges use a .45 every-founder guard.
4. Greedy highest label-centroid cosine, canonical theme-ID ties, recompute after
   each merge. No dataset names, IDs or keyword rules enter this candidate logic.
5. Registered veto grid: .95, .98, .99, .995, .999, 1.01 (1.01 disables veto).
   Rescue grid: .75, .90, .99, .995. These give 24 candidates, all retained in
   `development.json`; no additional thresholds were tried.
6. Develop only on 6w and style variants. Require synthetic >=7/8, purity >=.9,
   coverage >=.8, no mixed topic; require 6w podcast root
   `th_9215ad48411a72c9` singleton, appreciation `th_58105908a3320958` together
   with `th_d7a519cd0eaea381` and `th_1158f69440b0e2e7`, and zero crash/shuffle
   or crash/widget merges. Among passing candidates choose lowest rescue
   threshold, then highest veto threshold. With no passing candidate, take the
   preregistered R15 fallback without running general candidates on 90d.
7. If a general candidate had passed development, freeze its selection, score it
   once on 90d and inspect all four lists; any failed owner request, E7 bar or
   clearly worse distinct-problem/polarity mixture would reject it, not authorize
   tuning on 90d.
8. Fallback was frozen to the exact split/merge IDs implemented below. Other
   datasets receive no override. Report all lists, changed-label needs, counts,
   zero-call custody, and pending owner sign-off.

| Veto | Synthetic topics recovered (all rescue cuts) | 6w group counts for rescue .75/.90/.99/.995 | 6w appreciation merge | 6w podcast singleton |
|---:|---:|---|---|---|
| .95 | 0/8 | 19/19/19/19 | never | always |
| .98 | 1/8 | 19/19/19/19 | never | always |
| .99 | 1/8 | 18/18/17/17 | never | always |
| .995 | 1/8 | 16/16/16/15 | never | always |
| .999 | 1/8 | 14/14/14/13 | never | always |
| 1.01 (off) | 8/8 | 11/11/11/9 | only rescue .995 | never |

**0/24 pass.** Active vetoes mistake style for topic. Disabling veto permits a
praise rescue but cannot undo the existing podcast/Premium merge. This rules out
this bounded family, not every possible general semantic rule. A broader fitted
search was not substituted for the authorized fallback.

## Implemented fallback and integration

`src/unwrapathon/themes/group_overrides.py` is a small packaged Python data file,
keyed by dataset and stable founding IDs. A Python file avoids needing a new
package-data manifest entry for JSON. It names R15 explicitly:

- dataset: `spotify_90d` only;
- split: `[th_016d03a43a4ab1c0]`;
- merge: `[th_790bb2bed1c812ec, th_6fb5dd96f24de899, th_e2234406960bd775]`.

`themes/groups.py::apply_group_overrides` validates all entries first, rejects
missing/non-root IDs, overlapping/duplicate sets and malformed policies, and
requires groups to partition the roots. It extracts exact named sets from the
base partition and preserves every unnamed residual. It is deterministic and
idempotent. Changed groups use `group_id_for`; changed multi-member groups get
no inherited label, verifier badge, state or counts. Singleton theme labels can
be reused. Unchanged groups retain their objects/derived fields.

The group stage applies it **after** the unchanged v2 algorithm and **before**
counts, temporal states and label generation. `group_stats.json.owner_override`
records name `owner_topic_granularity`, version 1, enabled state, dataset,
decision, split/merge parameters, canonical policy SHA-256 and added/removed group
IDs. (The worker also recorded an override-file SHA-256; the review dropped it, see
below.) The base `algorithm` remains exactly v2 because the
post-processing is separately identified; no Settings fields or report schema
changes are needed. `run_stage(..., owner_overrides=False)` and E7's
`--no-owner-overrides` select the exact base path.

The existing offline label path yields a null label and REJECTED verification
with explanation `offline` on cache miss. It did not emit an aggregate FALLBACK,
so the owned group stage now records one for the missing group IDs. No model or
label/verifier code was changed. The two new multi-member groups require live
labels from the orchestrator:

- `grp_66855cad0a4da1cb`: merged appreciation/best-app trio, 6083 distinct records;
- `grp_a3bfe96e7e9242ea`: six remaining ads/Premium themes, 10248 distinct records.

Podcast singleton `grp_aec0928ea9b775bd` reuses its verified theme label. The other
90d multi-member praise group uses its existing cache (one hit). Changed groups
must not be described as verified merely because their member labels are verified.

Purity's other changes are preserved, not silently overridden:

- Excessive ads between songs, `th_5fa3b6be5604fc15`, stays singleton
  `grp_b52a89c01d55d7cd` (324 records); it does not rejoin the main ads group.
- Mandatory Premium, `th_0db8307f2c610bba`, remains in the main ads/Premium group.
- Playback glitches `th_ead508ca555ba541` and post-update unusability
  `th_7e62a6da3253729c` remain separate. Neither merges with shuffle or widget.

## E7 and execution results

| Corpus | Before -> after topics | Result | API calls | On-stage cache hits |
|---|---:|---|---:|---:|
| spotify_90d, purified | 11 -> 11 | R15 split and merge; E7 numeric PASS | 0 | 1 |
| spotify_6w, purified | 11 -> 11 | Memberships unchanged; no forbidden crash merges | 0 | 5 |
| gplay_apps, PRE-PURITY | 21 -> 21 | Memberships unchanged | 0 | 5 |
| steam_games, PRE-PURITY | 29 -> 29 | Memberships unchanged | 0 | 5 |
| style_variants | 8 -> 8 | 8/8 recovered, purity/coverage 1.0, no mixed group | 0 | 8 |

**Owner R15 changes the real-data interpretation:** the separate paid-podcast
subject does not count as an ads/Premium variant for E7. The seven remaining
90d ads/Premium themes occupy exactly **2 groups**, satisfying <=2. There are zero
crash x shuffle and zero crash x widget merges. Owner sign-off is still required.
The fallback changes no cross-domain memberships, so introduces no worse group on
those frozen inputs; this is not a claim that the original lists are optimal.

`measure_e7.py --real-data <scratch processed directory> --output-dir <new output>`
now applies the same override and lists distinct counts. Add
`--truth RUN/data/e7_truth.json` for synthetic scoring of fresh memberships rather
than the copied, stale `run.json`. Measurement does not relabel or write inputs.
`out/<dataset>/` holds membership-only outputs, original-stage byte controls,
complete on-stage groups and metadata. `execution.json` pins code and output hashes.
The existing report builder accepts the fresh overridden groups in integration
tests; no run-artifact/report edit is required.

## Limitations and remaining work

- This is an explicit owner granularity policy, **not** a generally successful
  separability rule. No general candidate was run on 90d after development failed.
- 6w retains its podcast/Premium merge and split appreciation groups. R15 names
  the 90d dataset; the fallback intentionally does not infer a matching override
  for other datasets or future founding IDs.
- Shared-record exclusion avoids CV leakage across a review but does not remove
  all paraphrase/near-duplicate similarity. Metrics include retained member blocks,
  not only countable reviews. kNN is sampled; no confidence interval is claimed.
- The podcast theme is broader than its label even after purity. A membership
  correction would require separate authorization and a new purity/label pass.
- Google Play/Steam results are pre-purity. Rerun their group stage after purity,
  with their newly verified labels, before treating those topics as current.
- The override file has no live hot reload. Future policy edits require rerunning
  group/report; unchanged v2 metadata alone does not invalidate old snapshots for
  a changed override. The recorded policy hash makes that history auditable.
- `scripts/annotate_aspects.py` directly recomputes the base `group_themes` result;
  it does not consume this stage-level override. It was outside write scope and
  left alone. Any future teacher regeneration must intentionally use the final
  persisted group space or separately integrate the override. No splitter was
  trained, promoted or evaluated here.
- Original datasets and existing `run.json` files were not rewritten. The
  orchestrator still needs live group labels, report regeneration, post-purity
  cross-domain reruns, and owner review. Full E7 acceptance is not claimed.

## Verification and impact

New tests in `tests/test_groups.py` cover explicit split/merge fixtures with
separable and duplicate member geometry, exact residual preservation, missing
and child-only IDs, no inherited badge/state, idempotence/order invariance,
malformed/overlapping entries, byte-identical off behavior, stage metadata,
offline missing-label behavior, and report acceptance. These are override-policy
tests, not evidence that a classifier discovered the semantic decision.
`tests/test_e7_owner_granularity.py` additionally tests fresh synthetic scoring,
truth partition validation, measurement counts/override metadata, required R15
IDs, and CLI mode validation. Targeted grouping/E7 tests: **70 passed**. Final full
suite: **1446 passed, 1 skipped, 20 existing UMAP/sklearn warnings**, 173.75 s
(`pytest-full-final.log`). The earlier full run, collected before the new harness
test file was added, passed 1441 with 1 skipped. Ruff: **All checks passed**.
Required ast-grep searches returned no matches for sys.path mutation in src/scripts
or `import anthropic` in verify. No UT-DOM imports, dependency additions or secret
reads were made.

The first targeted run caught a test expectation that incorrectly expected a null
offline verdict (the existing label path returns REJECTED with explanation
`offline`), plus two Ruff findings in owned code. Those were corrected and the
targeted/full checks rerun. `git diff --check` passed with only LF/CRLF warnings.
AST comparison to starting HEAD confirms `group_themes`, `_centroid_groups`, and
`grouping_algorithm` are unchanged. The report's measured tables/member samples
were compared byte-for-byte with the generated tables before the four complete
review-context passages were added.

GitNexus queries, all before editing and with `-r Unwrapathon` plus file:

| Symbol | Graph result | Interpretation / structural confirmation |
|---|---|---|
| `group_themes`, themes/groups.py | LOW, 1 direct caller, 1 impacted | group.stage.run_stage; ast-grep also finds measure_e7, annotate_aspects and tests. Base function was ultimately left unchanged. |
| `run_stage`, group/stage.py | LOW, 0 callers | UNKNOWN, not safe; ast-grep finds imports/dispatch and group-stage integration tests. |
| `measure_real`, scripts/measure_e7.py | Target not found, UNKNOWN, 0 | ast-grep confirms main and test_measure_e7 callers. |
| `main`, scripts/measure_e7.py | LOW, 1 file-level caller | CLI entrypoint; pytest calls also confirmed. |

Only new helpers, new test functions and the new override file were added; no
existing test symbol or Settings field was modified. There was no HIGH/CRITICAL
impact result. The stale graph misses known script callers, so zero was never
interpreted as safety. No index refresh wrote outside the owned files.

## Orchestrator review and live relabel (2026-10-22)

**Independent review** (Opus, high effort, against PLAN-012 change 21 and this brief):
passed with minors. The orchestrator re-ran the full suite, Ruff and the ast-grep rule
checks on the reviewed diff before committing.

- **M1 (content, for the owner).** The podcast theme's label, "Ads During Podcasts
  Despite Paying Premium", overstates its 543 members. By keyword count, 90% mention
  podcasts, 42% podcasts and ads, and only 33% podcasts, ads and paying or Premium. In
  15 random members (seed 15), about 4 are clearly paid-podcast ads; the rest are
  podcast playback bugs, the video toggle, transcripts and recommendations. So the new
  topic is really "podcast experience", with paid-podcast ads its most cited part. The
  label is still VERIFIED, because its cited quotes support it. Changing the membership
  is a theme-level change outside change 21; it goes to the owner with item 2.
- **m2, fixed.** The missing-id guard had no way out and did not say what to do. Theme
  ids hash founding block ids, so a re-pull, a re-cluster or a two-pass run would fail
  the group stage. The error now names `themes/group_overrides.py` and the decision.
  A runner flag to skip the override was not added: `scripts/run_pipeline.py` is
  outside the change's file set, and the loud failure is what the brief asked for.
- **m3, fixed.** `override_file_sha256` hashed the raw `.py` bytes, which change with
  Git's LF/CRLF conversion. It was removed; the canonical `policy_sha256` stays.
- **m4 (accepted, already under Limitations).** Editing the override does not change
  `group_inputs`, so an older `run.json` is not flagged stale.

**Live relabel on `spotify_90d`.** The 90d group files were backed up to
`data/cache/prechange21-2026-10-22/` (local, gitignored). Then
`scripts/run_pipeline.py --dataset spotify_90d --from group --no-split` ran with the
embedding model offline. It exited 0: group stage 16.1 s, report 2.1 s.

- `group_stats.json`: 11 groups, 3 multi-member. **2 live Gemini calls** (the two new
  multi-member groups) and 1 cache hit (the unchanged praise pair). Served model
  `gemini-3.8-flash` for all 3, no retries, no fallbacks. **All 11 topic labels
  VERIFIED.** `owner_override` records R15, its parameters, `policy_sha256`
  `56dd670a…6433`, and the three removed and three added group ids.
- **New group labels:**
  - `grp_66855cad0a4da1cb`, the merged appreciation trio: "Praise for Best Music
    Streaming App" (VERIFIED);
  - `grp_a3bfe96e7e9242ea`, the six remaining ads/Premium themes: "Excessive Ads and
    Restrictions Without Premium" (VERIFIED);
  - `grp_aec0928ea9b775bd`, the podcast singleton, reuses its theme label "Ads During
    Podcasts Despite Paying Premium" (VERIFIED).

**Served `spotify_90d` topics after change 21** (member themes with record counts):

1. Enjoyment of Music and Song Selection: 1 theme (2,955).
2. **Praise for Best Music Streaming App** (3 themes): Best Music App Praise (2,651);
   Appreciation for Spotify Streaming and Music Discovery (2,295); Best Music
   Streaming App (264).
3. AI DJ and AI-Generated Music Concerns: 1 theme (228).
4. **Excessive Ads and Restrictions Without Premium** (6 themes): Frustration Over
   Mandatory Premium Subscription (1,688); Excessive and Irritating In-App
   Advertisements (1,551); App Has Too Many Ads (350); User Frustration With Ads and
   Premium Prompts (1,474); Excessive Ads and Free Tier Feature Restrictions (1,667);
   Excessive Ads and Restrictions Without Premium (3,621).
5. Frustration with the New Spotify Widget: 1 theme (262).
6. App Playback Stoppage and Glitches: 1 theme (1,367).
7. **Ads During Podcasts Despite Paying Premium**: 1 theme (543).
8. Excessive and Frequent Advertisements Disrupting Music Listening: 1 theme (322).
9. Ineffective shuffle repeatedly playing same songs: 1 theme (281).
10. Positive User Praise and Appreciation (2 themes): Positive User Praise and
    Appreciation (2,308); High User Praise and Recommendations (1,755).
11. App Unusable After Updates Despite Reinstalling: 1 theme (1,811).

E7 on the served list: ads/Premium variants occupy 2 groups (4 and 8), within the bar,
with the podcast topic outside it by R15. There are no crash × shuffle or crash ×
widget merges, and the two crash themes (6 and 11) are apart. Owner sign-off on this
list is pending (owner review item 2).

**Offline serving check.** `report.api.create_app` was loaded on each Spotify `run.json` with
outbound connections denied, through FastAPI's test client. `/topics` returned 200 with 11
topics on both `spotify_90d` and `spotify_6w`, all VERIFIED. The first topic's detail
returned 200, and no rehearsed `/ask` answer was dropped as stale. The rehearsed answers cite
themes and records, which change 21 left unchanged, so `prerun_ask.py` did not need to re-run.

**Owner sign-off:** 2026-10-22, R20 (option a, as listed above).

<!-- Measured tables and complete lists follow. -->

## Diagnosis tables

Balanced accuracy is mean grouped 5-fold CV; kNN mixing is the fraction of 10 neighbours from the other side (balanced sampling, chance approximately 0.5).

| Comparison | Blocks A/B after excluding shared reviews | Raw centroid cosine | Corpus-centred centroid cosine | CV balanced accuracy | kNN mixing | Label cosine |
|---|---:|---:|---:|---:|---:|---:|
| podcast_vs_rest | 550/10727 | 0.920733 | 0.344323 | 0.996591 | 0.045833 | 0.603784 |
| appreciation_vs_best_union | 2603/3524 | 0.931786 | 0.492030 | 0.994500 | 0.021167 | 0.471817 |
| appreciation_vs_best_a | 2605/3212 | 0.929093 | 0.481921 | 0.996000 | 0.028167 | 0.367016 |
| appreciation_vs_best_b | 2642/312 | 0.894460 | 0.381009 | 0.996387 | 0.009167 | 0.485430 |

### Calibration: already-merged, non-requested pairs

| Dataset | Pairs | CV min / median / max | Centroid cosine min / median / max | Mixing min / median / max |
|---|---:|---|---|---|
| spotify_6w | 11 | 0.984658 / 0.996485 / 0.999500 | 0.792721 / 0.888534 / 0.920172 | 0.002857 / 0.013462 / 0.053000 |
| spotify_90d | 17 | 0.987000 / 0.998092 / 1.000000 | 0.770415 / 0.854783 / 0.959860 | 0.000000 / 0.011667 / 0.125833 |
| gplay_apps | 9 | 0.962237 / 0.994203 / 1.000000 | 0.782501 / 0.864150 / 0.914154 | 0.008594 / 0.039167 / 0.079874 |
| steam_games | 7 | 0.968725 / 0.982719 / 1.000000 | 0.865552 / 0.871729 / 0.925674 | 0.012418 / 0.032895 / 0.062048 |
| style_variants | 24 | 0.850000 / 1.000000 / 1.000000 | 0.929170 / 0.947428 / 0.964479 | 0.172500 / 0.316250 / 0.400000 |

All 90d non-requested, already-merged theme pairs (no podcast pairs):

| Theme A | Theme B | CV | Raw centroid cosine | kNN mixing |
|---|---|---:|---:|---:|
| `th_6fb5dd96f24de899` | `th_e2234406960bd775` | 0.991238 | 0.923586 | 0.014833 |
| `th_0db8307f2c610bba` | `th_7b1c754abe2617c4` | 0.996500 | 0.872024 | 0.059833 |
| `th_0db8307f2c610bba` | `th_7c69c1a38619724c` | 0.997092 | 0.846075 | 0.021833 |
| `th_0db8307f2c610bba` | `th_bd67700004b2c723` | 0.998500 | 0.801888 | 0.005500 |
| `th_0db8307f2c610bba` | `th_cdf7b9447d019773` | 0.999500 | 0.859752 | 0.025167 |
| `th_0db8307f2c610bba` | `th_f7afc9c9f59f1185` | 0.996000 | 0.884831 | 0.038500 |
| `th_7b1c754abe2617c4` | `th_7c69c1a38619724c` | 0.999000 | 0.854859 | 0.009167 |
| `th_7b1c754abe2617c4` | `th_bd67700004b2c723` | 0.998500 | 0.781674 | 0.003500 |
| `th_7b1c754abe2617c4` | `th_cdf7b9447d019773` | 0.999500 | 0.854783 | 0.011667 |
| `th_7b1c754abe2617c4` | `th_f7afc9c9f59f1185` | 0.994500 | 0.908719 | 0.047667 |
| `th_7c69c1a38619724c` | `th_bd67700004b2c723` | 0.998092 | 0.806377 | 0.003333 |
| `th_7c69c1a38619724c` | `th_cdf7b9447d019773` | 1.000000 | 0.805144 | 0.000000 |
| `th_7c69c1a38619724c` | `th_f7afc9c9f59f1185` | 1.000000 | 0.847282 | 0.001000 |
| `th_bd67700004b2c723` | `th_cdf7b9447d019773` | 0.998500 | 0.770415 | 0.004333 |
| `th_bd67700004b2c723` | `th_f7afc9c9f59f1185` | 0.998000 | 0.801338 | 0.005000 |
| `th_cdf7b9447d019773` | `th_f7afc9c9f59f1185` | 0.993500 | 0.959860 | 0.125833 |
| `th_89ecfbcf96f01484` | `th_d7eaea71dbff8059` | 0.987000 | 0.881577 | 0.082833 |

## Ten nearest-centroid member reviews per side

Samples are ordered by cosine to that side’s raw unit-member centroid, selecting distinct review IDs. The quoted text is the member block verbatim, not a generated paraphrase. Full original reviews and block IDs are in diagnosis/spotify_90d/pairs.json. Context outside a member block is not counted as membership evidence. Repeated appreciation-side samples are shown once.

Only four distinct sampled reviews differ from their displayed member block;
their complete original text is included here for context. All other displayed
samples are already the complete original review. These surrounding passages are
not attributed to the theme merely because they occur in the same review.

- `ecfe940b-5baa-560e-9e7a-89bb6cf650df`: I still use Spotify primarily, however, I'm starting to have my doubts. I pay for a membership for me and my family and I can't even get unlimited audio books for myself? And when playing podcasts, I'm getting an atrocious amount of ads I need to constantly skip, rendering the podcast stories useless with constant interruptions. The widget updated and now is wonky. There is an old saying, "If it's not broke, don't fix it! " Pay a premium, you should get premium. Fix the widget. Thank you.
- `0f9f1bb4-99e9-5be7-9038-f59cb238fc97`: new update again is terrible (no surprise)I want to be able to click podcasts and see the ones I listen to and where I left off not new garbage and ads WHEN I PAY FOR AD FREE. I also want my podcasts to play in chronological order forwards not backwards like seriously. I will be getting rid of my family plan here and using prime as its ad free and comes with my $10 subscription as a free bonus.
- `04ca3df2-905b-5701-8ce8-0562037d650c`: Enshi**ification strikes again. I use this app a lot. I don't mind the odd ad, bit lately it's getting worse. Why are you thrusting an ad for the new iPhone in my have as soon as I open the app?! it completely blocks you from doing anything until it says so. Completely out of order. The app also randomly skips to another podcast when I'm half way through listening to another. To all app developers, stop making apps worse just to make money!
- `86598550-dc5b-5fdc-b405-acab8c2a8c6f`: since a couple of months this app gets ridiculously slow. It can take up to multiple minutes to start up the app, or to browse in a album/pick a song. Sometimes the app won't start at all and a phone reboot is required after which again, it takes minutes to load the app. It also has a lot of "advertisments" for whatever podcaster is the flavour of the week, eventhough I never used this app to listen to podcasts. I thought I paid to have no more advertisments, clearly I was wrong.. Please fix!!!

### Podcast side

1. `fd6c7962-f251-5ed1-9f60-c502af9e9f64:0` (cosine 0.934479): Not so great for my podcasts! When one episode of a podcast finishes instead of playing the previous episode it app just starts playing anything in my list. Very annoying. I may have to go back to i❤️ if I can't find a setting to fix that.
2. `ffaacf42-8ca8-543c-ad98-730e29e6ee3a:0` (cosine 0.933362): Podcasts keep glitching, it's really annoying. Plus its impossible to listen to songs due to the volume and (poor) quality of ads. I now use it solely for podcasts and soon may delete it altogether. All this app is is an easy way to annoy weak people into paying them so the ads stop.
3. `ecfe940b-5baa-560e-9e7a-89bb6cf650df:1` (cosine 0.932164): And when playing podcasts, I'm getting an atrocious amount of ads I need to constantly skip, rendering the podcast stories useless with constant interruptions. The widget updated and now is wonky. There is an old saying, "If it's not broke, don't fix it! " Pay a premium, you should get premium.
4. `8e5d7cf5-6762-5b10-a451-9428fe4c87dc:0` (cosine 0.931783): throwing ads in random spots during my podcasts when I'm a premium member is ridiculous. For some reason, Spotify is incapable of scrolling through podcasts without lagging horrendously or crashing so good luck findingthe show you wanna listen to!
5. `10353161-0ba1-5485-9734-9cb9b6628004:0` (cosine 0.930993): The app works well lately, but one thing absolutely bugs me. Podcasts should not be on my home page, I came here for music, but I am spammed with podcasts and books I will never read and resent Spotify for even recommending. Ashamed to see this app being ruined by its own greed.
6. `dfb17811-2687-5cae-bb48-5a24b54379bd:0` (cosine 0.927656): Added adverts even for paid premium customers, podcasts often do not continue from where I left them off. The service is getting worse
7. `0f9f1bb4-99e9-5be7-9038-f59cb238fc97:0` (cosine 0.927397): new update again is terrible (no surprise)I want to be able to click podcasts and see the ones I listen to and where I left off not new garbage and ads WHEN I PAY FOR AD FREE. I also want my podcasts to play in chronological order forwards not backwards like seriously.
8. `1188f34e-a352-56c7-8155-912da525e17b:0` (cosine 0.925437): Grand for music but my podcast experience suddenly went off the rails. Pauses, problems loading, and crashes. Never mind the fact I pay a premium and still get ads.... Maybe I'm just not listening to what they want me to🤔🤣🤣
9. `04ca3df2-905b-5701-8ce8-0562037d650c:1` (cosine 0.925152): The app also randomly skips to another podcast when I'm half way through listening to another. To all app developers, stop making apps worse just to make money!
10. `86598550-dc5b-5fdc-b405-acab8c2a8c6f:1` (cosine 0.924959): It also has a lot of "advertisments" for whatever podcaster is the flavour of the week, eventhough I never used this app to listen to podcasts. I thought I paid to have no more advertisments, clearly I was wrong.. Please fix!!!

### Remaining ads side

1. `44672364-9b6c-5f8c-8bf4-3864e4cd9f4c:0` (cosine 0.938614): this app cant get worse than this. 3 continuous ads after every song. its not like there werent ads before but atleast it was more music less ads. it even had 30 minutes of uninterrupted listening but now its 80% ads 20% music. you mean now we cant enjoy music cuz we dont buy premium?
2. `4ac474bd-4917-588f-9ebf-34a00a233cc0:0` (cosine 0.932721): the app is good but, it always remember to get premium. while I'm just listening 2 songs ads kept disturbing me . i did not expect this from Spotify please fix it, and give atleast 2 hours playback and make app ads free I'm so frausted and disappointed.
3. `cff6a0b3-8357-5d2b-84a8-8cb861743094:0` (cosine 0.932289): Too many ads. You're better off just discontinuing further service for free users. I hear they pay pennies to the actual song artists, so don't waste your money on Premium
4. `e5b43b64-f16e-5b6e-a97b-d5b354a248cf:0` (cosine 0.931219): it used to be so good with ads, only one or two every hour or so. But, now I have 6 ads back to back and can only listen to 10 minutes of music between. the constantly change what you can and can't do without premium. you'd probably be better off using YT music
5. `abb8e393-2ce7-5e9f-bf90-c53af52d7ee2:0` (cosine 0.931044): this app is goog for music but it is getting worst after every update because of ads for non premium users. I request developer to sort out our problem.
6. `131b52ab-7d8f-557d-8725-6f47c24d69d5:0` (cosine 0.930699): this is a good music app it is really how greedy it gets almost every 2 songs you get an ad and you can only choose 5 songs to listen to in YOUR playlist until you have to wait till tomorrow unless you have premium
7. `53e5c5a1-5f91-5b03-8b3e-6e177d70f2d5:0` (cosine 0.930430): It is not good, ads are coming in between songs and asking for taking premium membership again and again. Will uninstall it as it's making my song listening experience worst.
8. `c7bf944d-3148-5b51-ad19-530efa220679:0` (cosine 0.929960): LOVE THIS APP I use it 24/7 . But it's just too greedy like you get an ad every second, you need premium for everything 😤 so annoying. AND my Spotify just stopped working 😭
9. `773f101a-48f2-568f-acc6-588485908931:0` (cosine 0.929658): I love ❤️ Spotify but the reason I give it 4 stars 🌟 is only bc of the ridiculous amount of ads and I don't want to pay money by getting the premium,all i want is to listen to my music in piece 😫 😭
10. `7c0adc09-cbe9-5399-a62b-4b34f695d485:0` (cosine 0.927992): this app is great when you have premium, but when you don't, you can't do like anything. there are ads about every 3 songs, you can't pick the order, you can't download songs to play them offline, and when you make a playlist, it adds songs to it that you dont want for "recommendations"

### Appreciation side (topic 2)

1. `e3329f1b-5e8b-5de3-a76a-ca4cebe453cc:0` (cosine 0.973859): I absolutely love Spotify. I am a true music enthusiast and really enjoy this app
2. `d698c165-4dad-5a68-9754-cc1b027db31a:0` (cosine 0.972901): I love Spotify. It's really an amazing app✨🫶🏻
3. `6df8c418-7998-595e-83ef-40d2f749609b:0` (cosine 0.971795): I love Spotify. it's one of the best out there
4. `9b940bc2-7673-54ad-bb9a-7080a230932f:0` (cosine 0.971747): I love Spotify ❤ it's the best
5. `afd91496-d7b7-5e65-a2c9-584eed1d7682:0` (cosine 0.971456): Spotify is a great app for all the music lovers. i really love this app
6. `e5b6bec5-3946-57fa-8f22-c5a6a4ddf088:0` (cosine 0.971419): I like using Spotify its just the best thing ever 😁
7. `6f6b16b3-1d22-51d8-981f-e7556de3efd2:0` (cosine 0.969843): I LOVE Spotify!! it's amazing!
8. `b4c93a99-06cc-551a-a412-c83081a5973a:0` (cosine 0.969323): i love Spotify. its my favorite music app.
9. `b3364eee-bf47-5e46-a030-0dcc658779b7:0` (cosine 0.968142): I really Enjoy Spotify. I love the variety of music and how easy it is to use.
10. `8eeeeafa-ec31-525f-9379-63d28e023fd4:0` (cosine 0.967707): Spotify is one of the best music app in world i love it

### Best-app union side (topic 4)

1. `e0f590c0-b52a-5423-a16b-b6fab2b8f2d0:0` (cosine 0.972353): one of the best music app 🥲
2. `53312297-ab90-512b-bab2-4ffb1aca8520:0` (cosine 0.972019): thiss is a best app for music i love it ❤️
3. `1d838eab-7077-51b5-a633-c70aff07c60d:0` (cosine 0.969031): This is the best app for music 🎵
4. `de8c0fc6-45b0-5945-a87d-52124a8ac456:0` (cosine 0.969031): This is the best app for music lover✨🎶🎵
5. `5e476d3f-086e-560a-b369-58a9d07d3ef6:0` (cosine 0.967222): the best app for music in my opinion 🙆
6. `f1c7e2f6-23af-55bf-82d3-3af256f45a5d:0` (cosine 0.966992): this is the best music app 🎶🎶
7. `53940ad8-0a6b-5346-8f00-a36c3a787abd:0` (cosine 0.966858): very good music app 👈
8. `d315140c-b623-5ee3-82b3-d4e7168a57de:0` (cosine 0.966751): best app for music love it
9. `42b9d235-7c3d-52d4-a474-4a3427a3cc0e:0` (cosine 0.966387): such a good music app
10. `24fad271-7649-5fc8-b619-d052d9e1c503:0` (cosine 0.966365): It of the best music app

### Best-app first theme th_6fb5dd96f24de899

1. `53312297-ab90-512b-bab2-4ffb1aca8520:0` (cosine 0.973497): thiss is a best app for music i love it ❤️
2. `e0f590c0-b52a-5423-a16b-b6fab2b8f2d0:0` (cosine 0.972676): one of the best music app 🥲
3. `1d838eab-7077-51b5-a633-c70aff07c60d:0` (cosine 0.969572): This is the best app for music 🎵
4. `de8c0fc6-45b0-5945-a87d-52124a8ac456:0` (cosine 0.969572): This is the best app for music lover✨🎶🎵
5. `42b9d235-7c3d-52d4-a474-4a3427a3cc0e:0` (cosine 0.967923): such a good music app
6. `f1c7e2f6-23af-55bf-82d3-3af256f45a5d:0` (cosine 0.967880): this is the best music app 🎶🎶
7. `24fad271-7649-5fc8-b619-d052d9e1c503:0` (cosine 0.967242): It of the best music app
8. `5e476d3f-086e-560a-b369-58a9d07d3ef6:0` (cosine 0.967210): the best app for music in my opinion 🙆
9. `53940ad8-0a6b-5346-8f00-a36c3a787abd:0` (cosine 0.967036): very good music app 👈
10. `d315140c-b623-5ee3-82b3-d4e7168a57de:0` (cosine 0.966987): best app for music love it

### Best-streaming-app second theme th_e2234406960bd775

1. `33fc3761-d491-536b-b365-332620410ddc:0` (cosine 0.959939): this is the best music streaming app
2. `0fcae69a-131c-5074-9705-6eeb24d92abb:0` (cosine 0.957974): best music streaming app ever
3. `40e7c4b6-7eca-58b2-8731-5da298b7a538:0` (cosine 0.957763): best streaming music app ever
4. `f44bb6a9-6763-5954-8ef0-a502607e7def:0` (cosine 0.957495): one of the best music streaming app
5. `b33f99af-0912-5b42-9cfb-15c4604eb3fc:0` (cosine 0.956677): Best music streaming App, highly recommend.
6. `5ae71d06-63c0-5186-ba71-2d63e4f96216:0` (cosine 0.956125): best music streaming app.
7. `85245269-3e3e-5f93-9d65-e0ebec15885a:0` (cosine 0.956125): Best music streaming platform. highly recommend. ❤️
8. `e700a985-45f0-52d7-8a17-30f3ed073b32:0` (cosine 0.956090): best music streaming app out there
9. `4978d598-f879-525c-b18b-bccb5e6f5266:0` (cosine 0.955437): honestly the best music streaming app
10. `9265e5ce-3ad4-52fd-8c72-d8736b0ef64b:0` (cosine 0.955088): The best music streaming app so far

## Complete before and after memberships

Each group lists distinct union record/countable-record/block counts (R/C/B). Each member lists the same per-theme counts. Counts are not sums: multi-block reviews and reviews shared across themes count once in a group. Labels next to member IDs are existing verified theme labels. New multi-member labels are deliberately absent until live relabelling.

### spotify_6w (purified)

#### Before (11 topics)

- `grp_224fd5863c220807` [136/136/144]: `th_d23b21d2318ca9b8` — Home screen widget redesign dissatisfaction (136/136/144)
- `grp_30899ca7800c824e` [1764/1515/1770]: `th_1158f69440b0e2e7` — Best Music Streaming App (130/114/130); `th_87ff40743145d36a` — App Praise for Music and Podcasts (142/130/142); `th_d7a519cd0eaea381` — Great Music App for Listening (1492/1271/1498)
- `grp_3da04539a42a0783` [2446/2416/2511]: `th_0ae51565fc50c433` — User Frustration with Frequent Ads and Premium (725/723/763); `th_7c632bd5e5700487` — Excessive and Frequent Advertisements (1546/1522/1573); `th_977db01bc90fc940` — Excessive and Annoying Advertisements (175/171/175)
- `grp_42002ffa130ceba1` [1516/1513/1591]: `th_383625a9ed3cb2b9` — Requiring Premium to Choose and Control Music (582/582/604); `th_9215ad48411a72c9` — Podcast Playback and Ads on Premium (268/268/296); `th_c424312ba3f5c46c` — Requirement to Pay for Premium Subscription (684/681/691)
- `grp_551335405f7c2c19` [456/456/471]: `th_abbf6513a3b8bd07` — Playlist and Shuffle Playback Issues (456/456/471)
- `grp_5644d8630d9edf72` [92/92/97]: `th_7bfca425c12527fc` — Concerns Over AI Music and Platforming (92/92/97)
- `grp_569ade27c4f54cd8` [1341/1240/1387]: `th_58105908a3320958` — Appreciation for Spotify Music Streaming Experience (1341/1240/1387)
- `grp_8189fe5c4df6f9fc` [1510/1493/1510]: `th_0caa7d7ed7033c4b` — Enjoyment of Music Selection and Audio Quality (1510/1493/1510)
- `grp_af292c2d57a1ad5b` [1885/1769/1886]: `th_2a3f989a7678521c` — Positive App and User Experience (893/867/894); `th_af4b995aa5420d78` — Appreciation and Positive Feedback for the App (992/902/992)
- `grp_b5ebc0c1e9aae272` [95/95/95]: `th_aea46a0e662653fc` — Offline Playback and Free Downloads (95/95/95)
- `grp_e533e2ef2224e56c` [1335/1330/1397]: `th_1e0a790c45e85485` — App Unusable and Login Failures Post-Update (989/985/1010); `th_29c278d956e18562` — App Malfunctions and Login Failures (375/374/387)

#### After (11 topics)

- `grp_224fd5863c220807` [136/136/144]: `th_d23b21d2318ca9b8` — Home screen widget redesign dissatisfaction (136/136/144)
- `grp_30899ca7800c824e` [1764/1515/1770]: `th_1158f69440b0e2e7` — Best Music Streaming App (130/114/130); `th_87ff40743145d36a` — App Praise for Music and Podcasts (142/130/142); `th_d7a519cd0eaea381` — Great Music App for Listening (1492/1271/1498)
- `grp_3da04539a42a0783` [2446/2416/2511]: `th_0ae51565fc50c433` — User Frustration with Frequent Ads and Premium (725/723/763); `th_7c632bd5e5700487` — Excessive and Frequent Advertisements (1546/1522/1573); `th_977db01bc90fc940` — Excessive and Annoying Advertisements (175/171/175)
- `grp_42002ffa130ceba1` [1516/1513/1591]: `th_383625a9ed3cb2b9` — Requiring Premium to Choose and Control Music (582/582/604); `th_9215ad48411a72c9` — Podcast Playback and Ads on Premium (268/268/296); `th_c424312ba3f5c46c` — Requirement to Pay for Premium Subscription (684/681/691)
- `grp_551335405f7c2c19` [456/456/471]: `th_abbf6513a3b8bd07` — Playlist and Shuffle Playback Issues (456/456/471)
- `grp_5644d8630d9edf72` [92/92/97]: `th_7bfca425c12527fc` — Concerns Over AI Music and Platforming (92/92/97)
- `grp_569ade27c4f54cd8` [1341/1240/1387]: `th_58105908a3320958` — Appreciation for Spotify Music Streaming Experience (1341/1240/1387)
- `grp_8189fe5c4df6f9fc` [1510/1493/1510]: `th_0caa7d7ed7033c4b` — Enjoyment of Music Selection and Audio Quality (1510/1493/1510)
- `grp_af292c2d57a1ad5b` [1885/1769/1886]: `th_2a3f989a7678521c` — Positive App and User Experience (893/867/894); `th_af4b995aa5420d78` — Appreciation and Positive Feedback for the App (992/902/992)
- `grp_b5ebc0c1e9aae272` [95/95/95]: `th_aea46a0e662653fc` — Offline Playback and Free Downloads (95/95/95)
- `grp_e533e2ef2224e56c` [1335/1330/1397]: `th_1e0a790c45e85485` — App Unusable and Login Failures Post-Update (989/985/1010); `th_29c278d956e18562` — App Malfunctions and Login Failures (375/374/387)

### spotify_90d (purified)

#### Before (11 topics)

- `grp_32806641e02aa3de` [3003/2955/3004]: `th_db7215586f9de7c9` — Enjoyment of Music and Song Selection (3003/2955/3004)
- `grp_60fa0efb7affb291` [2570/2295/2644]: `th_790bb2bed1c812ec` — Appreciation for Spotify Streaming and Music Discovery (2570/2295/2644)
- `grp_89d01b4d4b5be2f0` [228/228/240]: `th_308039fbb6f0fe0a` — AI DJ and AI-Generated Music Concerns (228/228/240)
- `grp_999a12509da6803c` [3554/2915/3565]: `th_6fb5dd96f24de899` — Best Music App Praise (3240/2651/3251); `th_e2234406960bd775` — Best Music Streaming App (314/264/314)
- `grp_a80fc7b6249c28a9` [263/262/287]: `th_aee8b42572598c0c` — Frustration with the New Spotify Widget (263/262/287)
- `grp_ac9679b37bb92d22` [1370/1367/1428]: `th_ead508ca555ba541` — App Playback Stoppage and Glitches (1370/1367/1428)
- `grp_b52a89c01d55d7cd` [324/322/325]: `th_5fa3b6be5604fc15` — Excessive and Frequent Advertisements Disrupting Music Listening (324/322/325)
- `grp_d01467f3f3aaab52` [281/281/303]: `th_583c3b8997fd8f80` — Ineffective shuffle repeatedly playing same songs (281/281/303)
- `grp_deb51cc68062a3e7` [10757/10607/11345]: `th_016d03a43a4ab1c0` — Ads During Podcasts Despite Paying Premium (543/543/584); `th_0db8307f2c610bba` — Frustration Over Mandatory Premium Subscription (1699/1688/1710); `th_7b1c754abe2617c4` — Excessive and Irritating In-App Advertisements (1629/1551/1629); `th_7c69c1a38619724c` — App Has Too Many Ads (358/350/358); `th_bd67700004b2c723` — User Frustration With Ads and Premium Prompts (1500/1474/1571); `th_cdf7b9447d019773` — Excessive Ads and Free Tier Feature Restrictions (1674/1667/1744); `th_f7afc9c9f59f1185` — Excessive Ads and Restrictions Without Premium (3642/3621/3749)
- `grp_f655fd8316834928` [4380/4060/4384]: `th_89ecfbcf96f01484` — Positive User Praise and Appreciation (2380/2308/2381); `th_d7eaea71dbff8059` — High User Praise and Recommendations (2003/1755/2003)
- `grp_f757dfc228dbf39b` [1824/1811/1852]: `th_7e62a6da3253729c` — App Unusable After Updates Despite Reinstalling (1824/1811/1852)

#### After (11 topics)

- `grp_32806641e02aa3de` [3003/2955/3004]: `th_db7215586f9de7c9` — Enjoyment of Music and Song Selection (3003/2955/3004)
- `grp_66855cad0a4da1cb` [6083/5176/6209]: `th_6fb5dd96f24de899` — Best Music App Praise (3240/2651/3251); `th_790bb2bed1c812ec` — Appreciation for Spotify Streaming and Music Discovery (2570/2295/2644); `th_e2234406960bd775` — Best Music Streaming App (314/264/314)
- `grp_89d01b4d4b5be2f0` [228/228/240]: `th_308039fbb6f0fe0a` — AI DJ and AI-Generated Music Concerns (228/228/240)
- `grp_a3bfe96e7e9242ea` [10248/10098/10761]: `th_0db8307f2c610bba` — Frustration Over Mandatory Premium Subscription (1699/1688/1710); `th_7b1c754abe2617c4` — Excessive and Irritating In-App Advertisements (1629/1551/1629); `th_7c69c1a38619724c` — App Has Too Many Ads (358/350/358); `th_bd67700004b2c723` — User Frustration With Ads and Premium Prompts (1500/1474/1571); `th_cdf7b9447d019773` — Excessive Ads and Free Tier Feature Restrictions (1674/1667/1744); `th_f7afc9c9f59f1185` — Excessive Ads and Restrictions Without Premium (3642/3621/3749)
- `grp_a80fc7b6249c28a9` [263/262/287]: `th_aee8b42572598c0c` — Frustration with the New Spotify Widget (263/262/287)
- `grp_ac9679b37bb92d22` [1370/1367/1428]: `th_ead508ca555ba541` — App Playback Stoppage and Glitches (1370/1367/1428)
- `grp_aec0928ea9b775bd` [543/543/584]: `th_016d03a43a4ab1c0` — Ads During Podcasts Despite Paying Premium (543/543/584)
- `grp_b52a89c01d55d7cd` [324/322/325]: `th_5fa3b6be5604fc15` — Excessive and Frequent Advertisements Disrupting Music Listening (324/322/325)
- `grp_d01467f3f3aaab52` [281/281/303]: `th_583c3b8997fd8f80` — Ineffective shuffle repeatedly playing same songs (281/281/303)
- `grp_f655fd8316834928` [4380/4060/4384]: `th_89ecfbcf96f01484` — Positive User Praise and Appreciation (2380/2308/2381); `th_d7eaea71dbff8059` — High User Praise and Recommendations (2003/1755/2003)
- `grp_f757dfc228dbf39b` [1824/1811/1852]: `th_7e62a6da3253729c` — App Unusable After Updates Despite Reinstalling (1824/1811/1852)

### gplay_apps (PRE-PURITY)

#### Before (21 topics)

- `grp_09e38f25022fae4b` [315/315/315]: `th_f8c1822807ff82c6` — Convenient Ordering and Timely, Friendly Delivery Service (315/315/315)
- `grp_2acb6418b8a34bd4` [194/194/195]: `th_57a0bf7f16fe789a` — High Praise for Shows and Season Anticipation (194/194/195)
- `grp_2b2b9f83cc0656fd` [669/656/729]: `th_6c91d5eb7dbe2b4f` — Unexpected account suspensions and requests for reinstatement (165/158/196); `th_8637675dcc3f6b68` — Instagram Account Suspensions and Disabling Issues (506/499/533)
- `grp_3163c509f5232650` [216/216/217]: `th_de2e42401f62ea35` — Appreciation for Netflix's Content and Streaming Quality (216/216/217)
- `grp_3d928c3ed3ba6ff4` [87/87/97]: `th_6c78451271e9640c` — Intrusive Ads and Monetization Push (87/87/97)
- `grp_47c771565ad5280f` [1242/1239/1375]: `th_0703f26a3bb4e958` — App Reliability and Feature Issues Drive Dissatisfaction (764/764/867); `th_32d8d2719e72f439` — App Updates Causing Bugs and Degradation (335/335/345); `th_7831f3857917945c` — Extremely Poor App Quality and Experience (163/160/163)
- `grp_4d0d7e5695559907` [854/839/858]: `th_8fccddbbffed7f30` — General App Praise and Satisfaction (467/454/469); `th_cf81b5476edca5db` — Positive Feedback and Enjoyment of Instagram (56/55/57); `th_d399a01ff046ac6c` — Positive User Feedback and Praise (332/330/332)
- `grp_4d6fe530574a7fe3` [57/57/59]: `th_5a67582b918d15f4` — Customer Frustration With DashPass Charges and Benefits (57/57/59)
- `grp_50c120fa086a1a4d` [55/55/58]: `th_7cdd278d8894e319` — Netflix Household Restrictions and Device Access Issues (55/55/58)
- `grp_5dbeb89f08a591f4` [585/571/598]: `th_2707807977b9f754` — Fun and Effective App for Learning Languages (585/571/598)
- `grp_5e984488685b6b9c` [548/544/586]: `th_0bdda7ba2c1c3422` — Account Registration and Verification Failures (405/401/425); `th_4b47b7d519f93a9f` — Login, Registration, and Account Access Issues (146/146/161)
- `grp_63cb18e10c4d00ce` [65/63/65]: `th_a3a6b10acfbb6446` — Poor Customer Service and Support Experience (65/63/65)
- `grp_6fa9c70047e3083b` [154/154/156]: `th_4c0afe308b95b838` — Connecting With Friends and Communities (154/154/156)
- `grp_7944373bc88be07e` [377/377/460]: `th_0a685e19fdaf09c8` — Drivers Asking Extra Money and Canceling Trips (377/377/460)
- `grp_9f75509cfdac94b5` [93/93/103]: `th_3b48170f630e031b` — Over-Gamification Compromises Actual Language Learning (93/93/103)
- `grp_aaa151a3274c5dd1` [107/107/112]: `th_510c38704b705963` — Limited Movie and Series Selection (107/107/112)
- `grp_ada4db13bf3cea4e` [391/391/452]: `th_8cc1f599095dd788` — Refusal to Provide Customer Order Refunds (391/391/452)
- `grp_bfa0a6408969d7e3` [311/310/314]: `th_763f3bc09091f572` — Friendly Drivers and Excellent Service (223/222/226); `th_8b33a0f759c037f0` — Appreciation for DoorDash Convenience and Drivers (88/88/88)
- `grp_ca079a334f878b69` [81/81/86]: `th_8186c517df6ae3db` — AI Age Verification Inaccuracy and Data Concerns (81/81/86)
- `grp_e054ffa90dea47d3` [143/143/146]: `th_3e03635a6bf3f7f9` — High Fees and Inflated Food Prices (143/143/146)
- `grp_ea13b23069ea695c` [51/51/57]: `th_f567810fa25d4477` — Appreciation for Productivity and Daily Organization Features (51/51/57)

#### After (21 topics)

- `grp_09e38f25022fae4b` [315/315/315]: `th_f8c1822807ff82c6` — Convenient Ordering and Timely, Friendly Delivery Service (315/315/315)
- `grp_2acb6418b8a34bd4` [194/194/195]: `th_57a0bf7f16fe789a` — High Praise for Shows and Season Anticipation (194/194/195)
- `grp_2b2b9f83cc0656fd` [669/656/729]: `th_6c91d5eb7dbe2b4f` — Unexpected account suspensions and requests for reinstatement (165/158/196); `th_8637675dcc3f6b68` — Instagram Account Suspensions and Disabling Issues (506/499/533)
- `grp_3163c509f5232650` [216/216/217]: `th_de2e42401f62ea35` — Appreciation for Netflix's Content and Streaming Quality (216/216/217)
- `grp_3d928c3ed3ba6ff4` [87/87/97]: `th_6c78451271e9640c` — Intrusive Ads and Monetization Push (87/87/97)
- `grp_47c771565ad5280f` [1242/1239/1375]: `th_0703f26a3bb4e958` — App Reliability and Feature Issues Drive Dissatisfaction (764/764/867); `th_32d8d2719e72f439` — App Updates Causing Bugs and Degradation (335/335/345); `th_7831f3857917945c` — Extremely Poor App Quality and Experience (163/160/163)
- `grp_4d0d7e5695559907` [854/839/858]: `th_8fccddbbffed7f30` — General App Praise and Satisfaction (467/454/469); `th_cf81b5476edca5db` — Positive Feedback and Enjoyment of Instagram (56/55/57); `th_d399a01ff046ac6c` — Positive User Feedback and Praise (332/330/332)
- `grp_4d6fe530574a7fe3` [57/57/59]: `th_5a67582b918d15f4` — Customer Frustration With DashPass Charges and Benefits (57/57/59)
- `grp_50c120fa086a1a4d` [55/55/58]: `th_7cdd278d8894e319` — Netflix Household Restrictions and Device Access Issues (55/55/58)
- `grp_5dbeb89f08a591f4` [585/571/598]: `th_2707807977b9f754` — Fun and Effective App for Learning Languages (585/571/598)
- `grp_5e984488685b6b9c` [548/544/586]: `th_0bdda7ba2c1c3422` — Account Registration and Verification Failures (405/401/425); `th_4b47b7d519f93a9f` — Login, Registration, and Account Access Issues (146/146/161)
- `grp_63cb18e10c4d00ce` [65/63/65]: `th_a3a6b10acfbb6446` — Poor Customer Service and Support Experience (65/63/65)
- `grp_6fa9c70047e3083b` [154/154/156]: `th_4c0afe308b95b838` — Connecting With Friends and Communities (154/154/156)
- `grp_7944373bc88be07e` [377/377/460]: `th_0a685e19fdaf09c8` — Drivers Asking Extra Money and Canceling Trips (377/377/460)
- `grp_9f75509cfdac94b5` [93/93/103]: `th_3b48170f630e031b` — Over-Gamification Compromises Actual Language Learning (93/93/103)
- `grp_aaa151a3274c5dd1` [107/107/112]: `th_510c38704b705963` — Limited Movie and Series Selection (107/107/112)
- `grp_ada4db13bf3cea4e` [391/391/452]: `th_8cc1f599095dd788` — Refusal to Provide Customer Order Refunds (391/391/452)
- `grp_bfa0a6408969d7e3` [311/310/314]: `th_763f3bc09091f572` — Friendly Drivers and Excellent Service (223/222/226); `th_8b33a0f759c037f0` — Appreciation for DoorDash Convenience and Drivers (88/88/88)
- `grp_ca079a334f878b69` [81/81/86]: `th_8186c517df6ae3db` — AI Age Verification Inaccuracy and Data Concerns (81/81/86)
- `grp_e054ffa90dea47d3` [143/143/146]: `th_3e03635a6bf3f7f9` — High Fees and Inflated Food Prices (143/143/146)
- `grp_ea13b23069ea695c` [51/51/57]: `th_f567810fa25d4477` — Appreciation for Productivity and Daily Organization Features (51/51/57)

### steam_games (PRE-PURITY)

#### Before (29 topics)

- `grp_02b2ce0f3bde39fa` [245/245/343]: `th_22774324b007cc4e` — Toxicity, Stress, and Mental Strain (245/245/343)
- `grp_04d1a034cd07f9c8` [162/162/167]: `th_96d3f498d2c95662` — Game Enhanced by Available Mods (162/162/167)
- `grp_226de84017be91a6` [109/109/120]: `th_367fc6cb5f6c4776` — Rewarding Open-World Exploration and Discovery (109/109/120)
- `grp_24ee782d9f0493ef` [402/402/410]: `th_46331db18d06bc8b` — High Playtime and Replayability (236/236/240); `th_edff80b25fec49ca` — High Replayability and Abundant Content (170/170/170)
- `grp_27372db745f22432` [475/470/495]: `th_ac9da11dbbd13950` — Addictive Frustration and Life-Ruining Sentiments (475/470/495)
- `grp_2ee409863e2adf2b` [150/150/208]: `th_2c9adeecb14885c8` — Great Game Undermined by Developer Decisions (150/150/208)
- `grp_3035f64b69fff47d` [232/232/378]: `th_41fff9ea8802d962` — Palworld Offers Engaging Creature Collection and Gameplay (232/232/378)
- `grp_478f2558d350a74f` [390/387/405]: `th_124c58a114391c0a` — Comparisons to Minecraft (115/112/115); `th_2b68df3101b5d140` — Comparisons to Pokémon, ARK, and Other Games (276/276/290)
- `grp_4e3bdc7fbc4c0d48` [292/291/564]: `th_652706d40071a549` — Late-Game Progression and Content Flaws (292/291/564)
- `grp_5092337a0f911246` [258/258/378]: `th_16c727b3149b57af` — Acclaimed Entry Point to Souls Games (128/128/147); `th_2c3c0f486bbf306f` — Masterpiece Open-World Soulslike Experience (158/158/231)
- `grp_5edf97e7669fe9a3` [471/466/538]: `th_9c652a88af404e64` — Enjoyment of Cozy Farming Sim Gameplay (173/173/194); `th_9e49a7b112cb9e86` — Relaxing and Cozy Gameplay Experience (184/182/185); `th_f275ec249c615252` — Stardew Valley Is a Relaxing, Cozy Game (136/133/159)
- `grp_60870f940cb48ca5` [268/266/540]: `th_c8ae5c8db70dd6fe` — Selling Desired Features Through Monetized Warbonds (268/266/540)
- `grp_6f39d548974d54bd` [89/87/130]: `th_91cb1d3fe5e5ed6e` — Mixed Reactions Comparing CS2 to CS:GO (89/87/130)
- `grp_96b1fd9ccf5ad6a9` [114/114/114]: `th_5fee63ecd93b0265` — Addictive Gameplay Experience (114/114/114)
- `grp_9de3d84f2c8741fb` [112/111/121]: `th_adc4a73dd41639af` — Challenging Combat and Rewarding Boss Battles (112/111/121)
- `grp_a23b3f39701661e9` [88/85/119]: `th_e135d00247416ecf` — Immersive and Atmospheric Night City Setting (88/85/119)
- `grp_b3f43d98d03e3bc0` [161/161/232]: `th_a6ff1df2fdcb86c0` — Acclaim for Cyberpunk 2077 as Top Game (161/161/232)
- `grp_cc03d3acc6957c39` [106/104/142]: `th_15f28400df29aa36` — Companion Romance Mechanics and Sexual Content Concerns (106/104/142)
- `grp_cd5b2ad35eae7f29` [110/110/137]: `th_00a38beb726c309b` — High Praise for Terraria's Content and Longevity (110/110/137)
- `grp_d1851807109e9957` [265/263/301]: `th_d2ae5cefebfef2ff` — Appealing D&D Experience and RPG Adaptation (265/263/301)
- `grp_d814600f424b8b8c` [311/309/443]: `th_8f4ba0cc2a12167c` — Preference for Civ VI Over Civ VII (311/309/443)
- `grp_dcee27292df0f944` [145/144/185]: `th_64adffa9a0de5f71` — Praise for Baldur's Gate 3 as an RPG (145/144/185)
- `grp_e3243f1750f31a64` [1203/1201/1598]: `th_1bea1a7788e87951` — Backlash Over Anti-Cheat Breaking Game Mods (1203/1201/1598)
- `grp_e6923bc219c9da5e` [957/904/963]: `th_0342e0194874d314` — High Praise and Exceptional Enjoyment (281/278/283); `th_f548ca99e13d3d4a` — Best Game Ever Played Praise (679/629/680)
- `grp_e8213c2e8908b79b` [383/381/486]: `th_996e5601f2620015` — Developers Disregarding Players and Leaving Bugs Unfixed (383/381/486)
- `grp_ebc52cb625a7c5c3` [234/234/259]: `th_7bc50ef97a8070f4` — Hardware Performance and Frame Rates (234/234/259)
- `grp_f95468585d71dce0` [478/477/727]: `th_6a1a4f4b495eb641` — Arrowhead Disdain and Hostility Toward Players (478/477/727)
- `grp_f9b69e7cf2a9bb42` [493/481/621]: `th_a6f0f2320a6d126c` — Humorous Russian player reviews and reactions (493/481/621)
- `grp_ff5ed76b8a79dcd9` [198/194/198]: `th_1893cf0e24ea2a8a` — Great Fun to Play With Friends (198/194/198)

#### After (29 topics)

- `grp_02b2ce0f3bde39fa` [245/245/343]: `th_22774324b007cc4e` — Toxicity, Stress, and Mental Strain (245/245/343)
- `grp_04d1a034cd07f9c8` [162/162/167]: `th_96d3f498d2c95662` — Game Enhanced by Available Mods (162/162/167)
- `grp_226de84017be91a6` [109/109/120]: `th_367fc6cb5f6c4776` — Rewarding Open-World Exploration and Discovery (109/109/120)
- `grp_24ee782d9f0493ef` [402/402/410]: `th_46331db18d06bc8b` — High Playtime and Replayability (236/236/240); `th_edff80b25fec49ca` — High Replayability and Abundant Content (170/170/170)
- `grp_27372db745f22432` [475/470/495]: `th_ac9da11dbbd13950` — Addictive Frustration and Life-Ruining Sentiments (475/470/495)
- `grp_2ee409863e2adf2b` [150/150/208]: `th_2c9adeecb14885c8` — Great Game Undermined by Developer Decisions (150/150/208)
- `grp_3035f64b69fff47d` [232/232/378]: `th_41fff9ea8802d962` — Palworld Offers Engaging Creature Collection and Gameplay (232/232/378)
- `grp_478f2558d350a74f` [390/387/405]: `th_124c58a114391c0a` — Comparisons to Minecraft (115/112/115); `th_2b68df3101b5d140` — Comparisons to Pokémon, ARK, and Other Games (276/276/290)
- `grp_4e3bdc7fbc4c0d48` [292/291/564]: `th_652706d40071a549` — Late-Game Progression and Content Flaws (292/291/564)
- `grp_5092337a0f911246` [258/258/378]: `th_16c727b3149b57af` — Acclaimed Entry Point to Souls Games (128/128/147); `th_2c3c0f486bbf306f` — Masterpiece Open-World Soulslike Experience (158/158/231)
- `grp_5edf97e7669fe9a3` [471/466/538]: `th_9c652a88af404e64` — Enjoyment of Cozy Farming Sim Gameplay (173/173/194); `th_9e49a7b112cb9e86` — Relaxing and Cozy Gameplay Experience (184/182/185); `th_f275ec249c615252` — Stardew Valley Is a Relaxing, Cozy Game (136/133/159)
- `grp_60870f940cb48ca5` [268/266/540]: `th_c8ae5c8db70dd6fe` — Selling Desired Features Through Monetized Warbonds (268/266/540)
- `grp_6f39d548974d54bd` [89/87/130]: `th_91cb1d3fe5e5ed6e` — Mixed Reactions Comparing CS2 to CS:GO (89/87/130)
- `grp_96b1fd9ccf5ad6a9` [114/114/114]: `th_5fee63ecd93b0265` — Addictive Gameplay Experience (114/114/114)
- `grp_9de3d84f2c8741fb` [112/111/121]: `th_adc4a73dd41639af` — Challenging Combat and Rewarding Boss Battles (112/111/121)
- `grp_a23b3f39701661e9` [88/85/119]: `th_e135d00247416ecf` — Immersive and Atmospheric Night City Setting (88/85/119)
- `grp_b3f43d98d03e3bc0` [161/161/232]: `th_a6ff1df2fdcb86c0` — Acclaim for Cyberpunk 2077 as Top Game (161/161/232)
- `grp_cc03d3acc6957c39` [106/104/142]: `th_15f28400df29aa36` — Companion Romance Mechanics and Sexual Content Concerns (106/104/142)
- `grp_cd5b2ad35eae7f29` [110/110/137]: `th_00a38beb726c309b` — High Praise for Terraria's Content and Longevity (110/110/137)
- `grp_d1851807109e9957` [265/263/301]: `th_d2ae5cefebfef2ff` — Appealing D&D Experience and RPG Adaptation (265/263/301)
- `grp_d814600f424b8b8c` [311/309/443]: `th_8f4ba0cc2a12167c` — Preference for Civ VI Over Civ VII (311/309/443)
- `grp_dcee27292df0f944` [145/144/185]: `th_64adffa9a0de5f71` — Praise for Baldur's Gate 3 as an RPG (145/144/185)
- `grp_e3243f1750f31a64` [1203/1201/1598]: `th_1bea1a7788e87951` — Backlash Over Anti-Cheat Breaking Game Mods (1203/1201/1598)
- `grp_e6923bc219c9da5e` [957/904/963]: `th_0342e0194874d314` — High Praise and Exceptional Enjoyment (281/278/283); `th_f548ca99e13d3d4a` — Best Game Ever Played Praise (679/629/680)
- `grp_e8213c2e8908b79b` [383/381/486]: `th_996e5601f2620015` — Developers Disregarding Players and Leaving Bugs Unfixed (383/381/486)
- `grp_ebc52cb625a7c5c3` [234/234/259]: `th_7bc50ef97a8070f4` — Hardware Performance and Frame Rates (234/234/259)
- `grp_f95468585d71dce0` [478/477/727]: `th_6a1a4f4b495eb641` — Arrowhead Disdain and Hostility Toward Players (478/477/727)
- `grp_f9b69e7cf2a9bb42` [493/481/621]: `th_a6f0f2320a6d126c` — Humorous Russian player reviews and reactions (493/481/621)
- `grp_ff5ed76b8a79dcd9` [198/194/198]: `th_1893cf0e24ea2a8a` — Great Fun to Play With Friends (198/194/198)
