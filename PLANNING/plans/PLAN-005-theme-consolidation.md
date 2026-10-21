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

> Status: LIVE since 2026-10-20 (approved by Hao Guo). Implements [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md) S5 (S5.1–S5.3), the clustering row of §3.2, and populates D3 membership, centroid and hierarchy (type from PLAN-001; `bucket_counts` and `state` are PLAN-006's); evaluation bar E2. Direction linkage n/a. See [../index.md](../index.md).

## 1. Objective

`python -m unwrapathon.themes --dataset <slug>` clusters block embeddings with UMAP (Uniform
Manifold Approximation and Projection) + HDBSCAN (Hierarchical Density-Based Spatial Clustering
of Applications with Noise), refines them in up to five merge/adopt rounds, and writes strong
`Theme`s (≥ 10 distinct countable records) with stable ids and a parent/child hierarchy to
`themes.jsonl` — recovering ≥ 7 of 8 planted topics with purity ≥ 0.9 on a synthetic corpus,
with identical ids across two runs.

## 2. Starting point

- `block_embeddings.npy`, `block_ids.txt`, `knn.npz` and `records.jsonl` (with
  `near_duplicate_of`) from PLAN-004; `is_countable` from `src/unwrapathon/ingest/near_dupe.py`.
- `umap-learn`, `hdbscan`, `scikit-learn` in `pyproject.toml`; `hdbscan` may have moved to an
  optional extra on Windows (PLAN-001 §4 step 2).

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | Synthetic corpus: `make_corpus(seed=42) -> (texts, labels)` — 8 topics × 200 sentences built from per-topic templates and slot fillers, plus 400 noise sentences (label −1) from a mixed vocabulary, so noise is 20% of the 2,000 `[assumed]`; `make_blobs(seed=42)` gives the same shape as Gaussian blobs on the 384-d unit sphere for fast tests | `tests/fixtures/synthetic_topics.py` | — |
| 2 | `round0(emb, settings) -> np.ndarray` (labels, −1 = noise): `umap.UMAP(n_components=10, n_neighbors=15, metric="cosine", random_state=SEED)` → HDBSCAN(`min_cluster_size=max(8, ceil(0.005 · n_blocks))`, `min_samples=5`). Uses `hdbscan.HDBSCAN` if importable, else `sklearn.cluster.HDBSCAN` (scikit-learn ≥ 1.3) with `log_fallback` | `src/unwrapathon/themes/round0.py` | PLAN-004 |
| 3 | Fallback `round0_labelprop(emb, csr, settings)`: HDBSCAN on a 20% sample (seeded), then propagate over the kNN (k-nearest-neighbour) graph — each unlabelled block takes the label with the largest summed edge weight among labelled neighbours, repeated until stable or 20 iterations `[assumed]`; unreached blocks stay noise. Runs with `--round0 labelprop` or when `import umap` fails; logs `FALLBACK: round0 label propagation` | `src/unwrapathon/themes/round0.py` | 2 |
| 4 | `consolidate(emb, labels0, settings) -> RoundsResult(labels, groups, history)`: each round (1) L2-normalised centroids; (2) union-find merge of every cluster pair with centroid cosine ≥ τ_merge = 0.85; (3) noise blocks join the nearest centroid if cosine ≥ τ_adopt = 0.6; (4) stop when a round has no merges and < 1% of blocks changed, or after R = 5. Only noise blocks are reassigned. `groups` maps each final cluster to its round-0 clusters | `src/unwrapathon/themes/rounds.py` | 2 |
| 5 | Ids: `theme_id_for(block_ids) = "th_" + sha256("\n".join(sorted(block_ids)))[:16]` `[assumed format]` over **founding** blocks = round-0 members (for a merged theme, the union over its round-0 clusters). Hierarchy, two levels `[assumed]`: each round-0 cluster inside a merged theme becomes a child with its own id, its round-0 members, and `parent_theme_id` = the merged theme | `src/unwrapathon/themes/identity.py` | 4 |
| 6 | `build_themes(...) -> list[Theme]`: `member_block_ids`, `member_record_ids` (all records, near-duplicates included, since they remain citable evidence), `centroid` (L2-normalised mean, stored as a list). Strong filter: ≥ `min_records` = 10 distinct countable records; weak top-level clusters are not written and their blocks count as noise; weak children are dropped `[assumed]`. `bucket_counts = {}`, `state`, `label`, `verification` = `None` | `src/unwrapathon/themes/build.py` | 5 |
| 7 | Stage + entry point: `themes.jsonl` (parents, then children, each sorted by id) and `themes_meta.json` (`round0_path`, `hdbscan_impl`, `seed`, `n_blocks`, `min_cluster_size`, per-round `{n_clusters, merges, adopted, churn}`, `noise_frac`, `n_themes`, `n_children`); `--inspect` prints each theme's 5 blocks nearest its centroid | `src/unwrapathon/themes/stage.py`, `src/unwrapathon/themes/__main__.py` | 6 |
| 8 | Tests | `tests/test_themes.py` | 1–7 |

`Block.theme_id` is derived from `member_block_ids` when needed; `records.jsonl` is not rewritten.

## 4. Sequence

1. Change 1; commit.
2. Change 2 + `test_e2_blobs_fast` on round 0 alone; record the round-0-only E2 numbers in §9; commit.
3. Changes 4–7; re-run E2 (fast and slow); commit.
4. Change 3 only if round 0 takes > 20 s or labels > 50% of blocks noise on real data `[assumed thresholds]`.
5. Run on the primary dataset with `--inspect`; target ≥ 10 sensible strong themes.
6. Write `docs/records/YYYY-MM-DD-eval-e2-clustering.md` (round-0 baseline, final numbers, id-stability result).

GitNexus impact check: not needed — new files only.

## 5. Verification

- `.venv/Scripts/python -m pytest tests/test_themes.py` (and `-m slow`):
  - `test_e2_blobs_fast` and `test_e2_synthetic_text` (slow; real default embedder): ≥ 7 of 8 topics recovered. A topic counts as recovered when one theme has purity ≥ 0.9 for it **and** holds ≥ 50% of its sentences `[assumed]`.
  - `test_ids_stable_across_runs`: two runs on the same inputs give identical theme ids and memberships.
  - `test_merge_union_find`, `test_adopt_threshold`, `test_stop_rule`, `test_only_noise_reassigned`, `test_weak_clusters_not_written`, `test_children_point_to_parent`.
- Real data: `--inspect` output read by a human; ≥ 10 themes judged sensible (count in §9).
- Fallback signal: `themes_meta.json.round0_path` (`umap_hdbscan` or `labelprop`) and
  `hdbscan_impl` (`hdbscan` or `sklearn`), plus the `FALLBACK:` log lines; PLAN-009 copies both
  into `run.json` meta.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Most blocks labelled noise | tuning | Few themes | Lower `min_cluster_size`, raise τ_adopt, or change 3 (SPEC-001 §4.5) |
| Themes unstable between runs | technical | Labels and sparklines jump | Fixed seeds + founding-member ids (change 5) |
| `hdbscan` wheel fails on Windows | environment | No clustering | `sklearn.cluster.HDBSCAN` drop-in (change 2) |
| `random_state` makes UMAP single-threaded; numba compiles on first call | performance | E6 at risk | Measure the round-0 time in §9; label propagation fallback |
| §3.2 names `AgglomerativeClustering` + label propagation as the fallback; S5.1 says label propagation seeded by HDBSCAN on a 20% sample | spec contradiction | Two fallbacks described | Follow S5.1 (more specific) `[assumed]`; flag for SPEC-001 §3.2 |
| S5.2 does not say what happens to clusters below `min_records` | spec gap | Weak clusters' fate guessed | Not written; blocks count as noise `[assumed]` |

## 7. Deferred follow-ups

- Incremental re-clustering for new data — not in SPEC-001.
- Deeper hierarchies (more than two levels).

## 8. Definition of done

- [ ] `tests/test_themes.py` passes, including `test_e2_synthetic_text` and `test_ids_stable_across_runs`.
- [ ] `data/processed/<primary dataset>/themes.jsonl` and `themes_meta.json` exist; ≥ 10 sensible strong themes, with parent links where merges happened (count in §9).
- [ ] `docs/records/YYYY-MM-DD-eval-e2-clustering.md` records E2 with commit hash.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
