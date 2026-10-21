---
id: PLAN-005
type: plan
title: Blocks consolidate into stable, hierarchical themes
status: LIVE
created: 2026-10-20
updated: 2026-10-20
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: none
evidence: none
archived: none
---

# PLAN-005 — Blocks consolidate into stable, hierarchical themes

> Status: LIVE since 2026-10-20 (approved by Hao Guo). Implements [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md) S5 (S5.1–S5.3) and D3; evaluation bar E2. Direction linkage n/a. See [../index.md](../index.md).

## 1. Objective

The embedded blocks are clustered by UMAP (Uniform Manifold Approximation and Projection) +
HDBSCAN (Hierarchical Density-Based Spatial Clustering of Applications with Noise), then
refined by up to five merge/adopt rounds into `Theme`s with stable ids, a parent/child
hierarchy, and per-bucket record counts — recovering ≥ 7 of 8 planted topics on a synthetic
corpus.

## 2. Starting point

- Block embeddings and the sparse kNN graph from PLAN-004 `[assumed]`.
- `umap-learn`, `hdbscan`, `scikit-learn` already in `pyproject.toml`.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | Synthetic topic corpus generator: 8 topics × 200 paraphrased sentences + 20% noise, with ground-truth labels | `tests/fixtures/synthetic_topics.py` | — |
| 2 | Round 0: UMAP (n_components 10, n_neighbors 15, cosine) → HDBSCAN (min_cluster_size max(8, 0.5% of blocks), min_samples 5); fixed seeds | `src/unwrapathon/themes/round0.py` | PLAN-004 |
| 3 | Fallback round 0: label propagation on the kNN graph seeded by HDBSCAN on a 20% sample | `src/unwrapathon/themes/round0.py` | 2 |
| 4 | Rounds 1..R: centroids, merge at τ_merge 0.85, adopt noise at τ_adopt 0.6, stop on no merges and < 1% churn or R = 5 | `src/unwrapathon/themes/rounds.py` | 2 |
| 5 | Stable `theme_id` = hash of sorted founding block ids; `parent_theme_id` from pre-merge clusters | `src/unwrapathon/themes/identity.py` | 4 |
| 6 | Strong-theme filter (≥ `min_records` = 10 distinct records after near-dupe exclusion); `member_record_ids`, `bucket_counts` | `src/unwrapathon/themes/build.py` | 5 |
| 7 | Tests: E2 purity/recovery, id stability across two runs | `tests/test_themes.py` | 1–6 |

## 4. Sequence

1. Change 1; commit.
2. Change 2 + E2 test on round 0 alone (baseline number in §9); commit.
3. Changes 4–6; re-run E2; commit.
4. Change 3 only if round 0 is too slow or noise-heavy on real data.
5. Eyeball themes on the real dataset; target ≥ 10 sensible themes.

GitNexus impact check: not needed — new files only.

## 5. Verification

- E2: ≥ 7 of 8 synthetic topics recovered with purity ≥ 0.9; identical theme ids across two
  runs on the same cache.
- Real data: print each theme's 5 nearest blocks to its centroid; a human calls ≥ 10 sensible.
- Fallback signal: log which round-0 path ran; the label-propagation log line means UMAP was
  bypassed.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Most blocks labelled noise | tuning | Few themes | Lower `min_cluster_size`, raise τ_adopt, or use change 3 |
| Themes unstable between runs | technical | Labels and sparklines jump | Seeds + founding-member ids (change 5) |
| `hdbscan` wheel fails on Windows | environment | No clustering | scikit-learn `HDBSCAN` (1.3+) as drop-in |

## 7. Deferred follow-ups

- Incremental re-clustering for new data — not in SPEC-001.

## 8. Definition of done

- [ ] E2 passes in `tests/test_themes.py`.
- [ ] Real-data run yields ≥ 10 sensible strong themes with parent links.
- [ ] Themes persisted for PLAN-006/PLAN-008 to consume.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
