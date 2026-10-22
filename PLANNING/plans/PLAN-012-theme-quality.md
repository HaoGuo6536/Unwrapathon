---
id: PLAN-012
type: plan
title: Themes are distinct, mixed reviews count for each topic, and runs reproduce
status: LIVE
created: 2026-10-21
updated: 2026-10-21
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: none
evidence: none
archived: none
---

# PLAN-012 — Themes are distinct, mixed reviews count for each topic, and runs reproduce

> Status: LIVE since 2026-10-21 (approved by Hao Guo). Implements [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md) amendments to S2 (segmentation), S3 (non-Latin near-duplicates, approved 2026-10-21), S5.3 (topic groups), S6.1 (group buckets), S8 (span-level attribution), S10 (`topics`) and D2. Proposes evaluation bars E7–E9 for §2.6. Direction linkage n/a. See [../index.md](../index.md).

## 1. Objective

A reader of the cards sees each real topic once. On `spotify_90d` today, about six of the 20
top-level themes are ads/Premium variants and six are praise variants. This plan makes four
things true:
- **Topic groups.** Top-level themes are grouped by their verified label text, and each group gets
  its own verified label. The main UI view shows topics, with themes inside (owner, 2026-10-21).
- **Mixed reviews count for each topic.** A review making two points ("great app, but the ads are
  constant") counts for both. A learned model chooses where to cut; there are no word lists.
- **Quotes match their span.** A quote must come from the part of the review that belongs to the
  theme.
- **Runs reproduce.** The same reviews and label cache give the same themes whether or not the
  embedding cache is warm.

## 2. Starting point

All figures are from `docs/records/2026-10-21-theme-overlap-probe.md` unless noted.
- **Overlap comes from the embedding, not the threshold.** Ads/Premium variants sit at centred
  cosine 0.35–0.57, while crashes × shuffle reaches 0.57. Label-text average linkage gave the
  same 12 groups at cuts 0.4 and 0.5; that was explored on this data, so it is post-hoc.
- **Mixed reviews.**
  - 90.2% of countable records are a single block, and 11.0% open with praise and then turn.
  - A prototype split against the 12 groups at margin 0.15 split 6.2% of reviews.
  - It made one mid-phrase cut: "thank you to the devs for the | help. app is working once again".
  - It kept "nice songs but too much adds" whole.
- **Block offsets index `content`** (D2, `ingest/segment.py:78`). The verifier checks quotes
  against the record's `content_raw` and checks record membership, not block membership.
- **Determinism.**
  - Batch composition changes vectors by up to 1.8e-7; one text per forward pass is bitwise
    repeatable.
  - A cold `spotify_6w` encode differed in 19% of rows (≤ 3e-7) and gave a different theme set
    (E6 record).
  - Rounding to a grid reduces flips but does not make UMAP robust: σ = 1e-6 noise still changes
    95.5% of rows at 1e-4.
  - The kNN graph (`embed/stage.py:84`) and labelling's evidence ranking (`label/run.py:51`) read
    the raw matrix.
- **Non-Latin near-duplicates** (E1 record): non-Latin records are 0.6% of the data but 2.8% of
  near-duplicate pairs, because bge-small is English-only.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | **Canonical encoding.** Each text's vector depends only on the text: one text per forward pass, unless step 1 measures a faster scheme as bitwise equal. The cache key gains an `encoding_scheme` tag so old and new vectors never mix | `embed/model.py`, `embed/cache.py`, `embed/stage.py` | — |
| 2 | **Round once, at the source.** `embed/stage.py` rounds block and record vectors to `Settings.embedding_grid = 1e-4` `[assumed]` before writing `block_embeddings.npy` and building `knn.npz`. It does not re-normalise; every consumer normalises. It records `embedding_sha256` in `embed_stats.json`, which `themes_meta.json` and `run.json` copy. Rounding is a guard against flips, not a guarantee: reproducibility comes from change 1 | `embed/stage.py`, `config.py`, `themes/stage.py`, `report/run_artifact.py` | 1 |
| 3 | **S3 non-Latin rule.** When either text is mostly non-Latin (share of letters outside the Latin script by Unicode name, threshold 0.5 `[assumed]`), the pair collapses only on exact duplicates, never on embedding similarity | `ingest/near_dupe.py`, `embed/stage.py` | — |
| 4 | **Topic groups.** `group_themes()` embeds `label + ". " + summary` for each top-level theme with a `VERIFIED` or `PARTIAL` label, mean-centres the vectors, and runs average linkage on cosine distance, cut at τ_group = 0.45 (fixed 2026-10-21, before E7). Unlabelled and `REJECTED` themes stay singletons. `group_id` = hash of the sorted member theme ids. Writes `groups.jsonl` | new `themes/groups.py`; stage `group` after `label` | PLAN-008 |
| 5 | **Group labels.** One structured call per multi-member group over its members' passing citations, with the member labels as context. Same S7 rules and one retry. Verified against the union of member records. Cached | `label/run.py`, `label/prompt.py` | 4 |
| 6 | **Group time series.** A group's `bucket_counts` = the distinct countable records of its members. It gets a `TemporalState` from the gate in use (PLAN-013's when available) | `temporal/stage.py` | 4 |
| 7 | **`topics` in `run.json`.** `topics: [{topic_id, label, verification, theme_ids, bucket_counts, state, trust}]`, plus `/topics` and `/topics/{id}`. Theme endpoints are unchanged | `report/run_artifact.py`, `report/api.py`, `tests/fixtures/run_fixture.json` | 5, 6 |
| 8 | **Teacher set.** `scripts/annotate_aspects.py` labels 1,300 reviews, split 1,000 train / 300 test:<br>- **Selection:** half random, half flagged by detector 9a at m = 0.15 (fixed now).<br>- **Output:** Gemini returns each review's points as a verbatim span, a polarity and a gist. A check requires every span to be a verbatim, non-overlapping substring of `content`.<br>- **Cost:** about 52 calls, cached in `data/cache/aspects/`.<br>- **Review:** 30 annotations go to the owner's batched sign-off | new `scripts/annotate_aspects.py`, `label/prompt.py` | — |
| 9 | **Learned splitter, no word lists.**<br>(a) **Detector:** the halves fit different groups better than the whole by margin m. Group similarities come from separate CLS encodings of each half, at the top 8 candidate gaps by fast score, so about 16 extra forward passes per flagged review.<br>(b) **Boundary student:** logistic regression per gap, trained on teacher boundaries. Features: the group-similarity gain from (a); within-review similarity of left vs right token states; a 32-dimension PCA of the token state at the gap.<br>(c) **Polarity student:** logistic regression on CLS span embeddings plus the review's star rating, trained on teacher polarity.<br>**Cut rule:** cut iff p_boundary ≥ 0.5 and gain ≥ m. m is the smallest value with a false-split rate ≤ 5% on the **random** train half only. Artifact: `data/cache/splitter/params.json` | new `ingest/split.py`, `scripts/train_splitter.py` | 4, 8 |
| 10 | **Polarity-consistent membership.** After pass-2 consolidation:<br>- A theme's polarity is the student's majority over its member blocks, if ≥ 60%; otherwise the theme has none, and no constraint applies.<br>- A split span whose predicted polarity differs moves to the best polarity-matching theme with centred cosine ≥ τ_adopt; otherwise it becomes noise | `themes/build.py` (post-pass), `ingest/split.py` | 9 |
| 11 | **Span-level attribution.** `verify()` gains an optional `member_spans` argument. When given, a quote must lie inside one of the theme's member block spans of that record, not just anywhere in the record (new reason `OUTSIDE_MEMBER_SPAN`). Still pure and model-free | `verify/verifier.py`, `contracts.py` (`FailureReason`), `label/run.py`, `report/run_artifact.py` | 9 |
| 12 | **Two-pass pipeline.** ingest → embed → themes → label → group → split → embed (new blocks only) → themes → temporal → label → group → report. Split blocks keep `record_id:ordinal` ids with exact offsets into `content`. `--no-split` keeps today's single pass and logs a fallback | `scripts/run_pipeline.py`, `ingest/segment.py`, `embed/stage.py` | 2, 9–11 |
| 13 | **Fixtures and tests:**<br>- **Style variants:** 8 planted topics × 3 phrasings (terse, "good but X", long rant).<br>- **Synthetic joins:** with and without punctuation, plus same-topic and single-sentence negatives.<br>- **Named real cases,** including the no-cut "thank you to the devs…" review | `tests/fixtures/style_variants.py`, `tests/test_groups.py`, `tests/test_split.py`, `tests/test_embed_determinism.py`, `tests/test_verifier.py` | 1–12 |
| 14 | **`scripts/measure_e9.py`:** cold vs warm runs in scratch data directories, plus perturbation seeds | new | 1, 2 |
| 16 | **Stronger boundary student** (owner decision R5, 2026-10-21, after change 9's two attempts). New learned boundary features or a stronger model, still with no word lists, chosen by a pre-registered train-only CV round. E8's 0.7 bar is unchanged. If it passes train CV, the attempt-2 artifact is kept beside the new `params.json`, and the split stage's pin moves to it | `ingest/split.py`, `ingest/split_stage.py`, `scripts/train_splitter.py` | 9 |
| 17 | **Duplicate-theme consolidation** (owner decision R8, 2026-10-21). On the rebuilt `spotify_90d`, ads/Premium variants span about 6 topic groups, against E7's ≤ 2. Diagnose why `group_themes()` keeps them apart, then pre-register one fix before scoring it on `spotify_90d`. The style-variant corpus and `spotify_6w` are the development sets. Crash × shuffle and crash × widget must stay apart | `themes/groups.py`, `scripts/measure_e7.py`, `tests/test_groups.py` | 4 |
| 18 | **Teacher v2 and wider data** (owner decision R7, 2026-10-21). (a) Compare the teacher's cuts with the free Nous Portal models and a fresh Gemini run on 100 TRAIN reviews (`scripts/compare_teachers.py`). (b) A revised guideline that states when to cut, chosen by agreement on TRAIN only. (c) Google Play apps beyond Spotify and a range of Steam games, one raw cache per app. (d) A new frozen TRAIN/TEST teacher set across sources. (e) Retrain with change 16's infrastructure and score TEST once. E8's bars are unchanged | `scripts/compare_teachers.py`, `scripts/annotate_aspects.py`, `label/prompt.py`, `paths.py`, `ingest/cache.py`, `scripts/pull_reviews.py`, `scripts/pull_steam.py`, `scripts/train_splitter.py` | 8, 16 |
| 15 | **SPEC-001 text.** Amend S2, S3, S5.3, S6.1, S8, S10 and D2, and add E7–E9 to §2.6, each with a history row | `PLANNING/specs/SPEC-001-attributable-theme-tracker.md` | 1–14 |

## 4. Sequence

1. **Reproducibility.**
   - Time one-text-per-call encoding against length-bucketed batches on 2,000 texts, and check
     bitwise equality. Pick a scheme.
   - Changes 1–3 and 14; run E9. Commit.
   - Rebuild both embedding caches, then relabel: about 70 Gemini calls.
2. **Groups.** Changes 4–7. Run E7 on the style-variant corpus (about 24 live label calls), then
   on both datasets. Commit; the group list goes to the batched sign-off.
3. **Teacher set.** Change 8. Commit the script and the record; the annotations stay in the
   cache.
4. **Splitter.**
   - Change 9: train, fix m by the rule, then score E8's test split once.
   - Change 10. Commit.
5. **Attribution and two passes.** Changes 11–13; re-run both datasets. Commit.
6. **Regression.** E1, E2 (slow), E4 and E5 must still pass. E6 is a reported timing only (SPEC
   amendment, 2026-10-21).
7. **Records.** Change 15, then `docs/records/YYYY-MM-DD-eval-e7-grouping.md`, `-e8-splitting.md`
   and `-e9-reproducibility.md`.

**GitNexus impact checks** (`-r Unwrapathon`) before editing: `Embedder.encode`,
`EmbeddingCache`, `embed.stage.run_stage`, `knn_graph`, `mark_near_duplicates`, `segment`, `themes.stage.run_stage`, `temporal.stage.run_stage`, `build_theme_prompt`,
`label_themes`, `verify`, `build_run`, `RunArtifact`, `create_app` and the runner's `STAGES`.

## 5. Verification

- **`test_embed_determinism.py`:** a text encodes to the same bytes alone, in any batch and in any
  order; rounding is idempotent; `embedding_sha256` changes only with the inputs.
- **`test_groups.py`:** singletons for unlabelled themes; ids independent of order; style
  variants merge (stub vectors).
- **`test_split.py`:**
  - `content[start:end]` round-trips;
  - no cut for the named no-cut cases;
  - one cut at the join for synthetic pairs;
  - `ingest/split.py` imports no `re` and passes no string literal to `in`, `==`, `.split`,
    `.startswith`, `.find` or `.replace` (AST check);
  - a polarity mismatch moves the span.
- **`test_verifier.py`:** `OUTSIDE_MEMBER_SPAN` fires for a quote from the other half of a split
  record; existing E4 cases unchanged.
- **E7, grouping:**
  - On the style-variant corpus, ≥ 7/8 topics have one group with purity ≥ 0.9 that holds ≥ 80%
    of the topic's themes, and no group spans two planted topics.
  - On `spotify_90d`, ads/Premium variants fall into ≤ 2 groups, there are no crash × shuffle or
    crash × widget merges, and the owner signs off.
- **E8, splitting** (bars `[assumed]`, fixed 2026-10-21):
  - **Test split:** boundary F1 ≥ 0.7, where a hit is a cut within one word of a teacher
    boundary.
  - **False splits:** rate ≤ 5% on the random half's single-point reviews.
  - **Synthetic joins:** recall ≥ 0.8.
  - **Mixed themes:** fewer themes with ≥ 30% of member blocks predicted opposite to the theme's
    polarity.
  - **Attribution:** zero final citations fail `OUTSIDE_MEMBER_SPAN`.
- **E9, reproducibility:**
  - Embedding cache cold, label cache warm: identical `themes.jsonl` SHA-256 on both datasets.
  - Gaussian noise σ = 3e-7 (the measured scale) over 10 seeds: ARI ≥ 0.95 (adjusted Rand index)
    and ≥ 90% of themes matched at Jaccard ≥ 0.8.
- **Fallback signals:** `meta.fallbacks` names `--no-split` and any singleton-only grouping; an
  `embedding_sha256` mismatch between stages fails the report stage.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| τ_group = 0.45 lies in the 0.4–0.5 range explored on `spotify_90d` | process | Post-hoc on the main dataset | Fixed before E7; the synthetic corpus is the independent test; sensitivity reported |
| Teacher labels are noisy | data | Bad cuts are learned | Verbatim check, owner spot-check, test split scored once, disagreement reported |
| Embeddings barely register negation | model | Positive spans join complaint themes | Polarity student plus star rating (changes 9c, 10), measured on the test split |
| Pass-2 themes depend on pass-1 labels | cost | A cold label cache changes the themes; a full cold rebuild costs about 2 × 70 calls | E9 is defined with a warm label cache; cache everything |
| The mostly non-English theme `th_9c51ea59a7f91e91` has an ads label | model | One wrong group member | Report per-theme language share; a multilingual model is deferred |
| Round 0 is chaotic under tiny input changes (E9 record): σ = 3e-7 drops ARI to 0.02–0.76, and 6 of 10 seeds collapse `spotify_90d` to 3 themes through one HDBSCAN mega-cluster | design | Themes may not survive another machine's BLAS; the perturbation half of E9 cannot pass with UMAP in round 0 | Rounding kept as a hash-stability aid only. **Resolved by owner decision R3:** exact kNN + a 10% HDBSCAN size cap (skipped below the cluster floor); E9 is gated on cold/warm sameness plus a collapse guard and passes on both datasets (single-pass). The compact-topic risk (6/8 Gaussian blobs) is closed by owner decision R6: over-cap leaves with no selected descendant are kept (8/8); nothing is rescued on Spotify |
| One-text-per-call encoding is slower | performance | Cold embed perhaps 3–5× 86 s | Owner: slow is fine; step 1 measures it |
| Topics are ranked by their best member's `rank_score` until change 6 attaches topic state | design | Not the softmax readout PLAN-010 change 5 names | Documented; change 6 replaces it with the group's gate readout |
| Mean-centring with exactly two eligible themes makes them antipodal | design | Very small runs lean to singleton topics | Required by change 4; E7 runs 24 themes, real runs have 30+ |
| Span scope across internal block boundaries (change 11) | design | A theme that owns a whole multi-block record sees it unsplit in the prompt, so its quote could cross a block boundary and fail `OUTSIDE_MEMBER_SPAN` | Decided 2026-10-21 (orchestrator, after the Opus review): adjacent member blocks merge into one span; a non-member or unmappable block breaks the run. At the verifier level a quote must still lie inside one given span |
| E8's boundary bar (0.7) is out of reach with the planned features | measurement | Train-CV ceiling about 0.44 (attempt-1 review); E8 cannot pass as written | Owner review item 8. Attempt 2 adds pre-registered suppression and exploratory diagnostics; the test split stays unscored until after the rebuild |

## 7. Deferred follow-ups

- A multilingual mean-pooled embedder (e.g. multilingual-e5-small), with its own E1/E2 re-run.
- Cross-machine reproducibility: rounding reduces flips but cannot guarantee identical themes on
  another BLAS.

## 8. Definition of done

- [x] E9 passes and its record exists. Single-pass, the shipped pipeline (R3 gate after R6; `docs/records/2026-10-21-eval-e9-reproducibility.md`). It is re-measured only if owner item 12 brings a splitter back.
- [ ] E7 passes on the style-variant corpus, and the owner has signed off the `spotify_90d` group list.
- [ ] E8 passes, and its record lists the named no-cut cases and their outcomes.
- [ ] The two-pass `run.json` with `topics` validates, and `/topics` serves offline.
- [ ] E1, E2, E4 and E5 still pass, and SPEC-001 carries the change 15 amendments.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
| 2026-10-21 | Approval | DRAFT → LIVE (Hao Guo); Opus plan review CHANGES REQUIRED, fixed in place the same day | `index.md`; `docs/records/2026-10-21-owner-decisions.md` |
| 2026-10-21 | Step 1, changes 1–3 and 14 (Sol) | `single_text_v1` encoding (batch size 1; bitwise equal to one-text calls, 13.2 s vs 17.1 s for one-text calls on 2,000 texts; length-bucketed batches were not bitwise equal), `encoding_scheme` cache key, source rounding to 1e-4 with `embedding_sha256` through themes and `run.json`, kNN and near-duplicate normalisation of rounded rows, non-Latin near-duplicate rule, `scripts/measure_e9.py`. **E9: cold/warm identical `themes.jsonl` on both datasets (PASS); perturbation FAIL on all 10 seeds of both** | `unwrap2-p012s1-sol-1`; `docs/records/2026-10-21-eval-e9-reproducibility.md` |
| 2026-10-21 | Opus review | Code PASS; measurement sound; collapses are real HDBSCAN mega-clusters. Minor fixes by the orchestrator: kNN test reference normalised like production, `--scratch-root` for `measure_e9.py`, the stage passes `encoding_scheme`. `detect-changes` CRITICAL through the embed stage's downstream flows; full suite 684 passed. Robustness options recorded; S5.1 changes go to the owner (review page item 6). Real caches not rebuilt yet | commit `ec54f7c` |
| 2026-10-21 | Step 2, changes 4, 5, 7 and change 13's groups part (Astra) | `group_themes()` at the fixed 0.45 cut, `group` stage, verified group labels over passing citations, optional `topics` in `run.json`, `/topics` and `/topics/{id}`, style-variant fixture. E7 BLOCKED in the child (no key in its environment; `.env` correctly not read) | `unwrap2-p012grp-astra-1` |
| 2026-10-21 | Opus review | Production code PASS; FAIL on tests/fixture: 4 Streamlit tests assumed no topics; the shared rant filler made rants near-duplicates (4 of 8 rant themes at 1–3 countable records, hidden by `min_records = 1`). Fixed by the orchestrator: rotating rant and praise phrasing, 20 records per theme, production settings, harness refuses below `min_records`; stale-groups fingerprint; 0.45 boundary test; `scripts/measure_e7.py`. Full suite 769 passed; `detect-changes` HIGH via `create_app`/`build_run` (additive) | commit `e46ae6d` |
| 2026-10-21 | E7, synthetic (orchestrator, live) | **PASS 8/8**: every planted topic is one pure 3-theme group, no mixed group; 24/24 theme labels and 8/8 group labels VERIFIED; 34 Gemini calls. Passes for every cut 0.15–0.75 (within-topic cosine ≥ 0.727, cross-topic ≤ 0.205), so the corpus is easy; `spotify_90d` is the real test, pending the rebuild (review page items 2 and 6) | `docs/records/2026-10-21-eval-e7-grouping.md` |
| 2026-10-21 | Round-0 robustness, attempt 2 (Sol) | Exact kNN into UMAP plus four measured variants over 10 noise seeds on both datasets. E2 passes; **E9 perturbation still FAILS for every usable variant**: exact kNN alone collapsed the unperturbed 90d control (3 themes, 94% in one); the 10% size cap stops collapses (19/19 themes, largest ≤ 12%) but ARI is only 0.62–0.81; label propagation passes only with 2–3 themes; consensus of 5 collapses and is 5–8× slower | `unwrap2-p012s1-sol-2`; `docs/records/2026-10-21-eval-e9-reproducibility.md` |
| 2026-10-21 | Opus review | PASS with minors. The orchestrator kept exact kNN opt-in (production default unchanged), repaired the default E9 CLI path, and made labelprop use `knn_k`. **Blocker after two attempts:** E9's perturbation half is open; the S5.1 choice and the recommendation (exact kNN + size cap, perturbation reported as a figure, collapse guard) are on the owner review page, item 6. The `spotify_90d` rebuild and relabel wait on it | commit `fc5b2cd` |
| 2026-10-21 | Change 6 (Sol) | `group_states()` runs the deployed gate (pinned by the temporal snapshot's own params, traffic N and grid) on distinct-record union counts and ranks groups as S6.3 peers; the group stage stores states and `state_source`; `/topics` ranks by the topic's own `rank_score`. Theme output unchanged apart from `meta.seconds` | `unwrap2-p012c6-sol-1` |
| 2026-10-21 | Opus review | PASS with minors, fixed by the orchestrator: a `temporal_pin` so a temporal-only re-run drops stale topic states with a FALLBACK; a `temporal.json` without N gives null states, not a KeyError; tests for both. Web tests now use stateless topics for the counts line and follow the served order (the fixture's REJECTED singleton ranks first, 0.513 vs 0.487, by the S6.3 emerging term). The fixture's hand-made 2-bucket theme states are inconsistent with its 6-bucket topic states; this predates the change (follow-up: build fixture theme states with the real gate) | commit `c9b5bcc` |
| 2026-10-21 | Change 8 (Astra) | Detector 9a in `ingest/split.py`: the top 8 gaps by a punctuation plus balance fast score (no word lists); gain = best two-different-group fit of the halves minus the whole's best fit, over the 12 pre-rebuild topic groups; flagged at gain ≥ 0.15. The scan flagged 3,009 of 36,412 eligible reviews. `scripts/annotate_aspects.py` froze a seeded selection of 1,300 (650 random + 650 flagged, no top-up; 1,000 train / 300 test, stratified by half) and batches Gemini aspect annotation with verbatim, non-overlapping span checks | `docs/records/2026-10-21-teacher-set.md`; commit `4e067ae` |
| 2026-10-21 | Opus review | PASS with minors; detector, selection and cached outputs verified against the cache. Fixed by the orchestrator before any live call: default Gemini 3 temperature; a resume checks only `records.jsonl` and the frozen selection; 6 s pacing; one honoured retryDelay; 300 s timeout; unknown IDs dropped; unreadable paid responses cached; mid-word edges counted (8 new tests) | `docs/records/2026-10-21-teacher-set.md` (Review notes) |
| 2026-10-21 | Live teacher annotation (orchestrator) | 54 calls (1 preflight + 53 batches), no quota stop, 19 min. 1,299 accepted, 1 failed after its retry; a replay makes 0 calls. 1,307 teacher boundaries; multi-point share 75.7% in the detector half against 45.1% in the random half. The teacher splits finer than topic changes, so change 9's gain gate matters. The 30-annotation spot-check is on the owner review page (item 3) | `docs/records/2026-10-21-teacher-set.md` (Live annotation) |
| 2026-10-21 | Change 9, attempt 1 (Astra) | Boundary LR (9a gain, left/right token-state similarity, 32-d PCA of the gap state; balanced weights), polarity LR (span CLS + star rating), cut rule p ≥ 0.5 and gain ≥ m, with m = 0.075 by the random-train-half ≤ 5% rule. Review-grouped 5-fold train CV: boundary F1 **0.304** (P 0.236, R 0.426) against E8's 0.7; train false-split rate 4.1%; polarity accuracy 0.865. The top-8 candidate ceiling is 0.918. `--score-test` NOT run (held until after the rebuild). The child paused on a false "exclusive checkout" premise in its brief (the orchestrator's error); nothing was harmed | `docs/records/2026-10-21-eval-e8-splitting.md`; commit `c08c046` |
| 2026-10-21 | Opus review | PASS with minors: no correctness or leakage bugs. False positives: 41% duplicate cuts near a boundary (no suppression), 41% far from any boundary, 18% in single-point reviews. The best reachable on the same folds is about 0.44 F1, so E8's `[assumed]` bar goes to the owner (review item 8). Attempt 2 adds pre-registered suppression, the fingerprint and test fixes, and diagnostics | `docs/records/2026-10-21-eval-e8-splitting.md` (Review notes, attempt 1) |
| 2026-10-21 | Change 11 (Sol) | `verify(member_spans=…)` and `OUTSIDE_MEMBER_SPAN`; `ingest/spans.py`; spans passed at every theme/topic verification site; the theme prompt shows only member text for partially owned records (whole-record prompts byte-identical). Offline, pre-rebuild: 3 / 5 citations would fail, 3 / 4 verdicts drop VERIFIED → PARTIAL, 18/32 and 22/35 theme prompts change | `docs/records/2026-10-21-span-attribution.md`; commit `ee1629e` |
| 2026-10-21 | Opus review | PASS with minors; numbers recomputed and byte-identity to HEAD without spans confirmed. Fixed by the orchestrator: edge whitespace on member quotes; adjacent member blocks merge into one span (§6); empty prompt records skipped; one vacuous assertion removed; `test_contracts` enum updated. Full suite 981 passed. E8's attribution bar is scored after change 12 | `docs/records/2026-10-21-span-attribution.md` (Review notes) |
| 2026-10-21 | Change 9, attempt 2 (Astra) | Pre-registered duplicate-cut suppression (qualify, then keep the highest p and drop others within 2 words); the fingerprint fix; TRAIN-only counts; real-model `token_states` test. Train CV: F1 **0.393** (P 0.396, R 0.391), false splits 4.1%. Diagnostics: (a) unweighted + nested threshold 0.437 (4.5%); (b) polarity-change boundaries only 0.375 (5.9%); (c) both 0.445 (0.7%). `--score-test` not run | `docs/records/2026-10-21-eval-e8-splitting.md`; commit `a504571` |
| 2026-10-21 | Opus review | PASS with minors; every number recomputed exactly. Fixed: a test pinning qualify-before-suppress; test temp folders removed. **Blocker after 2 attempts:** E8's 0.7 boundary bar is out of reach with the planned features (top-8 ceiling 0.918; best variant 0.445). Recorded as owner review item 8, with four options; the one-time test scoring waits for that decision and the rebuild | `docs/records/2026-10-21-eval-e8-splitting.md` (Review notes, attempt 2) |
| 2026-10-21 | Changes 12 and 10 (Astra) | Two-pass runner (`split`, `embed2`, `themes2`, `label2`, `group2`); hash-pinned `ingest/split_stage.py` with its own cache, `pass1/` snapshot and pending/complete fence; `ratings.json` sidecar; `--no-split` FALLBACK; `themes/polarity.py` split-span-only post-pass and the E8 mixed-themes measure. No Gemini calls. Dry split of `spotify_90d` on pre-rebuild groups: 17.1% of countable reviews cut (10,497 cuts, 42,578 → 53,075 blocks). Both named real cases fail, and several seeded cuts are mid-phrase | `docs/records/2026-10-21-two-pass-pipeline.md`; commit `bdf80f5` |
| 2026-10-21 | Opus review | PASS WITH FIXES. Fixed by the orchestrator: pass-1 stages and `--no-split` are refused on a split dataset unless the run restarts; `temporal.json` is dropped only when pass 1 or temporal is rebuilt; `--from split` without params runs the single-pass tail; clear errors for pass-2 slices without a split; the post-pass reads `consolidation_space`; restarts delete the stale `pass1/`. Six guard tests added. Reported to the owner (item 8): the mixed-themes bar is near-degenerate on pass 1 (1/32 themes, 0 top-level), and an estimated 40% of split parts would move, including 275 neutral or mixed spans sent to noise. E8's mixed-themes, attribution and test scoring wait for the rebuild | `docs/records/2026-10-21-two-pass-pipeline.md` (Review notes); commit `bdf80f5` |
| 2026-10-21 | Owner decisions R2, R3, R5 | The 30 annotations are approved. Round 0 becomes exact kNN + a 10% size cap, with E9 gated on cold/warm sameness plus a collapse guard and the perturbation ARI reported. E8 gets change 16 (stronger boundary student). Next: round-0 code and E2/E9 re-runs (Sol) in parallel with change 16 (Astra); then the rebuild and relabel | `docs/records/2026-10-21-owner-decisions.md` |
| 2026-10-21 | R3 round 0 (Sol) | Exact kNN + 10% cap as the production round 0 (`Settings.round0_exact_knn`, `round0_max_cluster_share`), recorded in `themes_meta.json`; E9 defaults to production with the collapse guard. **E2 PASS** (8/8, purity 1.0). **E9 PASS on both datasets** (single-pass): cold/warm identical; every seed passes the guard (themes 17–19 and 18–21 against 19; worst assigned share 0.156 and 0.165); ARI 0.62–0.80 reported only | `unwrap2-p012r0-sol-1`; `docs/records/2026-10-21-eval-e9-reproducibility.md` (Third attempt); commit `29d4e8f` |
| 2026-10-21 | Opus review | PASS WITH FIXES; production is byte-identical to the measured variant on all 22 snapshots. Fixed by the orchestrator: the cap is skipped below the cluster floor (under 80 blocks it made every block noise); E9's pipeline mode is an option and the verdict says single-pass; the reused-input replay check is restored; the blob test pins the production 6/8; the settings snapshot updated. Recorded: the compact-topic risk (§6, owner page item 9). SPEC-001 S5.1 amended. E9 two-pass re-run and §8 item 1 follow the rebuild | `docs/records/2026-10-21-eval-e9-reproducibility.md` (Review notes, third attempt) |
| 2026-10-21 | Change 16, attempt 1 (Astra) | Pre-registered strong student: all-gap pool (ceiling 1.0), 281 multiscale non-lexical features, nested-CV histogram gradient boosting exported to JSON trees; training reads the stored production group space. TRAIN CV: **F1 0.534** (P 0.631, R 0.463), **false splits 6.7%**. NOT PROMOTED; `params.json` unchanged; TEST not run | `unwrap2-p012c16-astra-1`; `docs/records/2026-10-21-eval-e8-splitting.md` (Change 16); commit `9985a73` |
| 2026-10-21 | Opus review | PASS WITH FIXES; every count reproduced exactly. Fixed: labelled, never-overwritten artifacts; the split stage refuses params trained on another group space (so the attempt-2 pin needs a retrain after the rebuild); sklearn version in identity; test comment. **Blocker:** E8's 0.7 / 5% bar is out of reach with this teacher (the model is on its own frontier, 0.529 at ≤ 5%; oracle ceilings 0.61–0.73; the remaining levers gave no gain), so attempt 2 was not run. Owner review item 10. Pass 1 is rebuilt on both datasets (R3, live labels: 6w 19 themes and 37 labels, 90d 19 and 28, all VERIFIED); pass 2 waits on item 10 | `docs/records/2026-10-21-eval-e8-splitting.md` (Review notes, change 16) |
| 2026-10-21 | Owner decisions R6–R8 | R6: the stronger round-0 guard (a cluster rejected only by the cap, with no selected descendant, is kept), then E2 and E9 re-run. R7: align the teacher, widen the data (more Google Play apps, Steam games), retrain the splitter (change 18). R8: duplicate themes are a priority; ads/Premium span about 6 groups on the rebuilt `spotify_90d`, so change 17 targets E7's real bar | `docs/records/2026-10-21-owner-decisions.md` (second batch) |
| 2026-10-21 | Change 18c, per-app raw caches and pulls (Sol) + Opus review | `raw_path(..., app=)` and `--per-app` on both pull scripts; 33,645 items: 8 Google Play apps (14,196) and 10 Steam games (19,449), all on the first attempt, 16 at the 2,000 cap; the Spotify cache is byte-identical. Review PASS WITH FIXES: portable app names (no leading or trailing dot, no Windows device names, ≤ 128 characters) and the path in the cache-exists message, fixed by the orchestrator. Open for teacher v2: one source per dataset; `train_splitter.py` reads one ratings file; Steam has no stars, only `voted_up` | `unwrap2-p012c18pull-sol-1`; `docs/research/2026-10-21-multiapp-corpus.md` |
| 2026-10-21 | Change 17, duplicate-theme consolidation (Astra) + Opus review | Diagnosis: mean-centring removes the component shared by a dominant topic (only 3/28 90d ads/Premium pairs clear the centred 0.45). Fix, pre-registered on the style corpus and 6w: the centred 0.45 seed groups, then a second average-linkage pass on raw label cosine at 0.74. 90d: 14 → 6 groups, ads/Premium 6 → 1, praise 3 → 1; 6w: ads 5 → 2; style corpus 8/8; no crash × shuffle or crash × widget merges. Review PASS WITH FIXES: 90d is non-confirmatory (90d cosines were seen before the pre-registration, and it passes only for 0.733–0.771); two merges are a granularity question for the owner (paid-user podcast ads; launch/login failure with playback glitches); group membership feeds the splitter's group space, so teacher v2 waits for the sign-off. Fixed: env leak in `measure_e7.py`, cut as a parameter, comment. Production groups are not regenerated yet (5 new group labels needed) | `unwrap2-p012c17-astra-1`; `docs/records/2026-10-21-eval-e7-real-data.md` |
| 2026-10-21 | R6 stronger round-0 guard (Sol) + Opus review | Bottom-up condensed-tree walk keeps an over-cap cluster with no selected descendant (in hdbscan 0.8.44 EOM: exactly the over-cap leaves). **E2 back to 8/8** (blobs, min purity 0.913; slow text 8/8). Nothing rescued and labels identical on both Spotify datasets, and on all 11 E9 perturbation inputs per dataset (cluster counts identical to R3's capped rows, largest share ≤ 10%), so **E9 stands as measured** and pass 1 needs no rebuild. Review PASS WITH FIXES: `RuntimeError` instead of `assert`, docstring, sklearn log only under a cap; SPEC-001 S5.1 amended | `unwrap2-p012r6-sol-1`; `docs/records/2026-10-21-eval-e9-reproducibility.md` |
| 2026-10-21 | Change 18a, teacher comparison (orchestrator, owner request) | 100 TRAIN reviews with the teacher's own prompt: free Nous Portal models via the local Hermes proxy (cost 0) plus one Gemini re-run (5 calls). **Gemini test-retest F1 0.843** (κ 0.836), so the student's 0.53 is not limited by teacher randomness. Other models agree with Gemini at 0.60–0.71 and with each other at 0.52–0.80, disagreeing mostly on granularity (Beam and LongCat cut more finely). Beam 1.0 (99% valid, 6 s per batch) is the most central annotator (0.758 vs the leave-one-out majority, Gemini 0.663). LongCat 2.0 returned 404; Ornith failed every call | `scripts/compare_teachers.py`; `docs/records/2026-10-21-teacher-comparison.md` |
| 2026-10-21 | Pass 1 on `gplay_apps` and `steam_games` (orchestrator, live) | Built from the multi-app caches with R6 and change 17: 8,397 and 12,240 records; 47 and 44 top-level themes, all VERIFIED (91 label calls); 21 groups each. Independent change-17 check: of 8 raw-pass merges, 6 join clear duplicates, 1 joins generic praise for two games, and 1 group gains a wrong member. Owner item 2 updated | `docs/records/2026-10-21-eval-e7-real-data.md` (Independent check) |
| 2026-10-21 | Spotify single-pass reports regenerated (orchestrator, live) | `--from temporal --until report --no-split` on both datasets so the UI has real topics (90d 7 topics, 6w 6), then `prerun_ask.py --rehearsal` (4/4 VERIFIED). The label stage re-labelled every theme (65 calls, 0 cache hits: single-pass prompts include temporal context), plus 8 group labels. With the new wording, **change 17 attempt 1 fails E7's guard bar**: crash × widget merged on 90d and crash × shuffle on 6w; no single raw cut works across both labelings (0.74 / 0.76 / 0.78). Attempt 2 delegated | `docs/records/2026-10-21-eval-e7-real-data.md` (Production relabel) |
| 2026-10-21 | Change 17 attempt 2 (Astra) + Opus review | `corpus_dual_view_guarded_centroid` v2: label vectors centred on the corpus mean of all block embeddings (title 0.75 / full label 0.25), centroid linkage with an every-founder guard, cut 0.53, threaded through the group stage, `annotate_aspects.py` and `measure_e7.py`; `group_stats.json` records the algorithm; the split and report stages refuse other versions. Development (all in-sample, 7 labelings): `spotify_90d` 2 ads/Premium groups on both labelings and no guard merge anywhere in 0.49–0.57; pass window (0.5075, 0.5571). Review PASS WITH FIXES: trades recall for safety (6w pass 1 is about the baseline; Steam loses the Baldur's Gate 3 and developer-complaint merges). Fixed: report-stage version check, error messages, test name, record tables. Confirmatory: the final two-pass relabel | `unwrap2-p012c17-astra-2`; `docs/records/2026-10-21-eval-e7-real-data.md` (Attempt 2, Review notes) |
| 2026-10-21 | Regrouped with attempt 2 (orchestrator, live) | Group stage on all four datasets (10 new group labels, all VERIFIED); Spotify single-pass reports rebuilt, so the UI now serves attempt-2 topics. `spotify_90d` 10 topics: one 7-theme ads group plus "Requirement to Purchase Premium" (2 ads/Premium groups), crash themes merged with each other but not with shuffle or widget, praise in 2 multi-member groups plus singletons; `spotify_6w` 11 topics, no guard merge; `gplay_apps` 21 groups and `steam_games` 29 groups, matching the review's sweep | `data/processed/*/group_stats.json` (algorithm v2) |
| 2026-10-21 | Change 18b, teacher guideline v2 (Astra) + Opus review | Two frozen revisions (`v2-aspect`, `v2-claim`), pre-registered selection by the three independent Nous voters' mean pairwise boundary F1 on 100 TRAIN reviews, with a points-per-review gate of [1.7, 2.8]. **No revision qualified**: v2-claim 0.740 vs v1 0.702, but Beam 1.67 points per review; v2-aspect 0.578. Review PASS WITH FIXES: LongCat's 19/100 validity is a parsing artefact; parsed tolerantly, v1 agrees best (0.727 vs 0.666 and 0.527). Both revisions cut coarser and at fewer sentence ends. Decision: teacher v2 is annotated by Gemini under v1, excluding the 224 manifest ids; no second round unless the retrain still misses E8 for definitional reasons. Fixed: explicit raises, cached-only writes, the selection rule moved to `scripts/guideline_audit.py` with tests, the 18a record's majority note | `unwrap2-p012c18b-astra-1`; `docs/records/2026-10-21-teacher-guideline-v2.md`; commit `f203f67` |
| 2026-10-21 | Change 18d, teacher v2 selection (Sol) + Opus review | `annotate_aspects.py` gains `--guideline`, pool and TEST-only exclusions, sizes and a length cap; v1 keys and selections are byte-identical to HEAD. The child's cap of 100 characters (sized for a revised guideline) was superseded before any paid call; the orchestrator re-froze under v1 at 1,000 characters: 500 reviews per source (350 TRAIN / 150 TEST) from `spotify_90d`, `gplay_apps` and `steam_games` (Steam loses 5.1% to the cap), with no development ids, no Spotify v1 TRAIN in v2 TEST, and no shared ids or texts. Review PASS WITH FIXES (record only). Live v1 annotation: Spotify and Google Play 500/500 accepted in 21 calls each | `unwrap2-p012c18d-sol-1`; commit `6980616`; `docs/records/2026-10-21-eval-e8-splitting.md` (Teacher v2 selection) |
| 2026-10-21 | Change 18e attempt 1, multi-source retraining infrastructure (Astra) + Opus review | Per-source spaces and fingerprints, source-stratified nested CV, LOSO transfer gates, inner false-split cap 3.5%, Steam as unrated, seen/unseen space logging, labelled v2 artifacts and a separate v2 receipt (v1 TEST retired). Review PASS WITH FIXES as unpromoted code; no regression for the deployed pin or change 16. Its registered six-gap contextual pool reaches an F1 ceiling of only 0.694 on v1 TRAIN, so its pre-registration is superseded before any v2 data; change 9's fast score with k = 8 spaced reaches 0.963 at about 4 h for `spotify_90d`. Attempt 2 (last try) re-registers with that pool and the review's fixes | `unwrap2-p012c18e-astra-1`; commit `6dd7a7b`; `docs/records/2026-10-21-eval-e8-v2.md` |
| 2026-10-21 | Change 18e attempt 2, fast-score pool and fixes (Astra) + Opus review | Successor pre-registration: change 9's fast score over represented gaps, more than two words apart, k = 8, with the ceiling (≥ 0.7) computed on v2 TRAIN before any features, and the run stops early if it fails. Named cases are reported, not gated; `load_params` is strict per version; the receipt is checked at the production root; LOSO reports recall and cut share; the fingerprint is widened. Review PASS WITH FIXES: the pool and both v1 ceilings (0.963, 0.952) reproduce exactly, and the deployed pin and change 16 are byte-identical. Fixed: one test isolated from the production receipt; m2 and m3 clarifications registered before training | `unwrap2-p012c18e-astra-2`; commits `82b41a4`, `bc2dc13`; `docs/records/2026-10-21-eval-e8-v2.md` |
| 2026-10-21 | Change 18e registered v2 training (orchestrator) | **NOT PROMOTED.** Ceiling 0.961 (931/1,007) passes. Source-stratified CV: boundary **F1 0.493** (P 0.674, R 0.388) against 0.7, false splits 14/281 = 5.0%. LOSO: `gplay_apps` 0.401 / 1.0% and `spotify_90d` 0.450 / 4.3% pass; **`steam_games` false splits 6/85 = 7.1% fail**. No TEST and no deployment; the deployed pin is untouched. **Blocker after change 18's two attempts:** E8's boundary bar is unmet (change 9 0.39, change 16 0.53, change 18 0.49), and the limit is the student's recall, not the pool or the teacher. Spotify stays single-pass (`--no-split` FALLBACK). The E8 decision is owner review item 12 | `data/cache/splitter/development_v2_r7_v2_attempt2.json`; `docs/records/2026-10-21-eval-e8-v2.md` (registered v2 training); `docs/records/2026-10-21-owner-review.md` item 12 |
| 2026-10-21 | Final single-pass runs and step 6 regression (orchestrator) | Both Spotify runs were regenerated offline with `--from temporal --until report --no-split --offline` from the rebuilt pass 1, with every label from the cache. Content equals the earlier single-pass backup; only timings, the commit and cache-hit flags differ. Regression at `2076661`: **E1** 5/5 (the recorded `-k` selection, slow included); **E2** synthetic text 8/8 (purity 1.0, coverage ≥ 0.8) and the blob test passes; **E4** 21/21 (10 bad caught with their reasons, 11 good pass); **E5** 28/28 and 37/37 VERIFIED on the first attempt (`e5_rate` 1.0 on both). `test_near_dupe.py`, `test_verifier.py` and `test_themes.py` with slow tests: 146 passed. **§8 item 1 ticked** (E9, single-pass). Item 5 waits for change 15's SPEC text | `data/processed/spotify_*/label_stats.json`; the eval records E1, E2, E4 and E5 |
