---
id: PLAN-004
type: plan
title: Blocks are embedded, near-duplicates marked, and a kNN graph built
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

# PLAN-004 — Blocks are embedded, near-duplicates marked, and a kNN graph built

> Status: LIVE since 2026-10-20 (approved by Hao Guo). Implements [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md) S3, S1 step 3 and S4; evaluation bar E1 (paraphrase half). Direction linkage n/a. See [../index.md](../index.md).

## 1. Objective

Every block has a cached, L2-normalised embedding; records that are near-duplicates (cosine
≥ 0.97) of an earlier record are marked and excluded from counts; and a kNN
(k-nearest-neighbour) graph over blocks exists as both a `networkx.Graph` and a scipy sparse
matrix for clustering.

## 2. Starting point

- Records and blocks from PLAN-003 `[assumed]`.
- `sentence-transformers`, `networkx`, `numpy` already in `pyproject.toml`; `scipy` added by
  PLAN-001 `[assumed]`.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | Embedder wrapper: `BAAI/bge-small-en-v1.5` default, `all-MiniLM-L6-v2` fallback; batched; L2-normalise | `src/unwrapathon/embed/model.py` | PLAN-001 |
| 2 | Cache keyed by `(model_name, content_hash)` as float32 `.npy` in `data/cache/embeddings/` | `src/unwrapathon/embed/cache.py` | 1 |
| 3 | Record-level near-dupe pass: cosine ≥ 0.97 with an earlier record → `near_duplicate_of` (kept as evidence, excluded from counts) | `src/unwrapathon/ingest/near_dupe.py` | 1, 2 |
| 4 | kNN build: k = 15, cosine, brute-force matrix multiply; drop edges < 0.5; optional mutual-kNN pruning | `src/unwrapathon/graph/knn.py` | 2 |
| 5 | Export to `networkx.Graph` and `scipy.sparse.csr_matrix` | `src/unwrapathon/graph/export.py` | 4 |
| 6 | Tests | `tests/test_embed_cache.py`, `tests/test_near_dupe.py`, `tests/test_knn.py` | 1–5 |

## 4. Sequence

1. Changes 1–2; time embedding on the real cache (target > 500 blocks/s on CPU); commit.
2. Change 3 + test with a planted one-word paraphrase; commit.
3. Changes 4–5 + tests; commit.

GitNexus impact check: not needed — new files only.

## 5. Verification

- A second run reports zero model calls (all cache hits).
- A planted paraphrase with one word changed is marked `near_duplicate_of` (E1).
- Graph test on a tiny hand-made embedding set: expected neighbours, no edge below 0.5,
  symmetric sparse matrix.
- Fallback signal: log which model actually loaded; a log line naming MiniLM means the
  default failed.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Model download blocked on event Wi-Fi | environment | No embeddings | Pre-download both models into the Hugging Face cache before 2026-10-23 |
| Brute-force kNN too slow past ~100k blocks | performance | E6 at risk | Switch to `hnswlib` only if measured |
| 0.97 threshold wrong for short reviews | tuning | Over/under-merging | Inspect 20 flagged pairs by hand |

## 7. Deferred follow-ups

- Approximate nearest-neighbour index (`hnswlib`) — only if measured need.

## 8. Definition of done

- [ ] Embeddings cached for the primary dataset; re-run is cache-only.
- [ ] Near-dupe paraphrase check of E1 passes.
- [ ] kNN graph exported in both forms with tests passing.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
