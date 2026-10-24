---
id: PLAN-004
type: plan
title: Blocks are embedded, near-duplicates marked, and a kNN graph built
status: COMPLETED
created: 2026-10-20
updated: 2026-10-21
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: none
evidence: commits 9bc8308, fe2ffad; docs/records/2026-10-21-eval-e1-dedupe.md
archived: 2026-10-21
---

# PLAN-004 — Blocks are embedded, near-duplicates marked, and a kNN graph built

> Status: COMPLETED 2026-10-21 and archived (LIVE from 2026-10-20, approved by Hao Guo). Implements [SPEC-001](../../specs/SPEC-001-attributable-theme-tracker.md) S3, S1 step 3 and S4, and the embeddings/graph rows of §3.2; evaluation bar E1, paraphrase half, and owns the combined E1 record. Direction linkage n/a. See [../index.md](../../index.md).

## 1. Objective

`python -m unwrapathon.embed --dataset <slug>` gives every block and record a cached,
L2-normalised float32 embedding (a re-run computes none); records whose embedding has cosine
≥ 0.97 with an earlier record get `near_duplicate_of` and are excluded from counts but kept as
evidence; and a kNN (k-nearest-neighbour) graph over blocks (k = 15, cosine, edges < 0.5
dropped) exists as a SciPy CSR (compressed sparse row) matrix on disk and a `networkx.Graph` in
memory.

## 2. Starting point

- `records.jsonl` with nested blocks from PLAN-003; `Settings`, `paths`, `io`, `log` from
  PLAN-001; `scipy` added by PLAN-001.
- `sentence-transformers`, `networkx`, `numpy` are in `pyproject.toml`; `torch` arrives with
  `sentence-transformers` (CPU (central processing unit) wheel on Windows).
- No model is downloaded yet. Hugging Face (HF) caches models under
  `%USERPROFILE%\.cache\huggingface\hub`.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | `Embedder(model_name=settings.embed_model, fallback=settings.embed_fallback, batch_size=64)` `[assumed batch size]`; `.encode(texts) -> np.ndarray` (float32, shape `(n, 384)`, `normalize_embeddings=True`); `.model_name` = the model actually loaded. Falls back to `all-MiniLM-L6-v2` only if loading the default raises, via `log_fallback`; `--embed-model` forces either | `src/unwrapathon/embed/model.py` | PLAN-001 |
| 2 | `EmbeddingCache(model_name)` in `data/cache/embeddings/<model_slug>/` = `vectors.npy` (float32 rows) + `hashes.txt` (one sha256 per row), rewritten atomically; `get_or_encode(texts, embedder) -> np.ndarray` encodes only misses and counts them. Key = `(model_name, sha256 of the exact text embedded)`: a record's key is its `content_hash`; a block's is `sha256(block.text)`, so a single-block record is embedded once | `src/unwrapathon/embed/cache.py` | 1 |
| 3 | Per-dataset arrays keyed by id: `block_embeddings.npy` + `block_ids.txt`, `record_embeddings.npy` + `record_ids.txt` (row-aligned, in `records.jsonl` order) | `src/unwrapathon/embed/stage.py` | 2 |
| 4 | `mark_near_duplicates(records, record_emb, threshold=0.97) -> dict[str, str]`: records ordered by `(timestamp_source, record_id)`; chunked (1,024 rows) cosine against all earlier records; `near_duplicate_of` = the root of the best earlier match: highest cosine ≥ threshold, ties → the earliest by `(timestamp_source, record_id)`, then followed transitively to its root (amended 2026-10-21 to match the reviewed implementation; was "the earliest match's root") `[assumed: "earlier" = by source timestamp]`. `is_countable(record) -> bool` (`near_duplicate_of is None`) is the one helper PLAN-005, PLAN-006 and PLAN-009 use for counts. Stage rewrites `records.jsonl` atomically with the field set | `src/unwrapathon/ingest/near_dupe.py` | 2, 3 |
| 5 | `knn_graph(emb, k=15, min_sim=0.5, mutual=False, chunk=1024) -> csr_matrix`: exact search by chunked `chunk @ emb.T` (about 80 MB per chunk at 20k blocks), self excluded, top k by `argpartition`, weights = cosine, edges < 0.5 dropped, symmetrised by `maximum(W, W.T)` (`minimum` when `mutual=True`, off by default) `[assumed]`, zero diagonal | `src/unwrapathon/graph/knn.py` | PLAN-001 |
| 6 | `save_graph` → `knn.npz` (`scipy.sparse.save_npz`); `load_graph(dataset) -> (csr, block_ids)`; `to_networkx(csr, block_ids) -> nx.Graph` (`nx.from_scipy_sparse_array`, nodes relabelled to block ids) | `src/unwrapathon/graph/export.py` | 5 |
| 7 | Stage + entry point; writes `embed_stats.json`: `model_used`, `dim`, `n_blocks`, `n_records`, `new_vectors`, `cache_hits`, `blocks_per_s`, `near_duplicates`, `knn_edges`, `mean_degree`, `isolated_blocks` | `src/unwrapathon/embed/stage.py`, `src/unwrapathon/embed/__main__.py` | 3–6 |
| 8 | Tests (a deterministic fake embedder, sha256-seeded unit vectors, for fast tests; `@pytest.mark.slow` for the real model) | `tests/test_embed_cache.py`, `tests/test_near_dupe.py`, `tests/test_knn.py` | 1–7 |

## 4. Sequence

1. Before 2026-10-23, pre-download both models:
   `.venv/Scripts/python -c "from sentence_transformers import SentenceTransformer as S; S('BAAI/bge-small-en-v1.5'); S('sentence-transformers/all-MiniLM-L6-v2')"`.
   Then confirm with `HF_HUB_OFFLINE=1` set that both load (Windows symlink warnings are harmless).
2. Changes 1–3 + cache tests; run the stage on the primary dataset; record `blocks_per_s`
   (target > 500 on CPU, SPEC-001 S3) in §9; commit.
3. Change 4 + near-dupe tests; commit.
4. Changes 5–7 + graph tests; commit.
5. Write `docs/records/YYYY-MM-DD-eval-e1-dedupe.md` with PLAN-003's two E1 tests, this plan's
   paraphrase test, and the real-data duplicate and near-duplicate rates.

GitNexus impact check: not needed — new files only. The stage rewrites the `records.jsonl`
data file, not PLAN-003 code.

## 5. Verification

- `.venv/Scripts/python -m pytest tests/test_embed_cache.py tests/test_near_dupe.py tests/test_knn.py` (add `-m slow` runs for the real-model tests):
  - `test_second_run_zero_encodes`: the second stage run reports `new_vectors == 0`.
  - `test_single_block_record_shares_vector`; `test_model_slug_windows_safe` (no `/` or `:` in the cache directory name).
  - `test_real_model_dim_and_norm` (slow): 384 dimensions, row norms 1 ± 1e-5, loaded with `HF_HUB_OFFLINE=1`.
  - `test_paraphrase_marked` (slow, E1): the PLAN-003 fixture's one-word paraphrase gets `near_duplicate_of` = the earlier record.
  - `test_near_duplicate_counted_out`: `is_countable` is False for it, yet it remains in `records.jsonl`.
  - `test_expected_neighbours`, `test_no_edge_below_threshold`, `test_symmetric_zero_diagonal`, `test_mutual_is_subset`, `test_networkx_matches_csr` on a hand-made 6-vector set.
- Fallback signal: `embed_stats.json.model_used` and a `FALLBACK: embedding model` log line;
  PLAN-009 copies `model_used` into `run.json` meta.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Model download blocked on event Wi-Fi | environment | No embeddings | §4 step 1 before 2026-10-23; demo runs with `HF_HUB_OFFLINE=1` |
| Brute-force kNN too slow past about 100k blocks | performance | E6 at risk | Switch to `hnswlib` only if measured (SPEC-001 S4) |
| 0.97 threshold wrong for short reviews | tuning | Over/under-merging | Inspect 20 flagged pairs by hand; log the count in §9 |
| S3 keys the cache by `content_hash` (a record hash) but blocks are what get embedded | spec ambiguity | Block vectors need their own key | Key by the embedded text's sha256 `[assumed]`; identical to `content_hash` for records |
| S3 puts block-id-keyed `.npy` in `data/cache/embeddings/` | layout | Location differs | Hash-keyed cache there; id-keyed arrays in `data/processed/<dataset>/` `[assumed]` |
| bge-small is English-only: unrelated non-Latin reviews can exceed the 0.97 near-duplicate cosine | result | Non-Latin reviews slightly undercounted (0.6% of records, 2.8% of near-duplicate pairs) | Recorded in the E1 record 2026-10-21; skip marking for mostly non-Latin text or use a multilingual model — flag for SPEC-001 S3 |

## 7. Deferred follow-ups

- Approximate nearest-neighbour index (`hnswlib`) — only on measured need.

## 8. Definition of done

- [x] Both models load with `HF_HUB_OFFLINE=1` (command and result in §9).
- [x] The three test files pass, slow tests included; `blocks_per_s` for the primary dataset in §9.
- [x] `data/processed/<primary dataset>/{block_embeddings.npy, block_ids.txt, record_embeddings.npy, record_ids.txt, knn.npz, embed_stats.json}` exist; a re-run reports `new_vectors == 0`.
- [x] `docs/records/YYYY-MM-DD-eval-e1-dedupe.md` records E1 as passed with commit hash.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
| 2026-10-21 | Changes 1–6 + tests (Sol) | Embed stage, cache, near-duplicate marking, mutual kNN graph | superseded by the fix passes |
| 2026-10-21 | Review fixes, pass 2 (Sol) | Single `cache.npz` with validation and quarantine, lock, `io.write_bytes_atomic`, no model load on a fully cached run, hashed cache slugs, HF offline fixture, brute-force kNN test | `unwrap-p004-sol-2` |
| 2026-10-21 | Opus re-review → orchestrator fixes | One fallback decision per run so blocks and records share a model (`model_used` was wrong after a mid-cache fallback); `dim` from the arrays; token lock with rename-based stale break; Windows `PermissionError` handling; an unmovable corrupt cache raises a clear error. A mutation check confirms the new regression test fails without the fix. Change 4 text amended to the reviewed behaviour (best earlier match, ties earliest, transitive root) | commit `9bc8308` |
| 2026-10-21 | Offline model load | `HF_HUB_OFFLINE=1 .venv/Scripts/python -m pytest -q -m slow tests/test_embed_cache.py tests/test_near_dupe.py tests/test_knn.py`: 3 passed (`test_real_model_dim_and_norm` for bge-small and MiniLM, `test_paraphrase_marked`); fast suite 68 passed | this session |
| 2026-10-21 | Real data | `spotify_90d`: 42,578 blocks, 38,628 records, 46,231 new vectors, `blocks_per_s` 337 (measured with other agents loading the CPU; E6 re-measures), 1,544 near-duplicates (4.0%), 551,882 kNN edges, mean degree 25.9, 0 isolated, no fallbacks. Re-run: `new_vectors == 0`. `spotify_6w`: 19,923 blocks, all cache hits, 564 near-duplicates | `embed_stats.json` |
| 2026-10-21 | E1 | PASS on the planted cases; real-data notes: 81% of near-duplicates are under 40 characters, and non-Latin records are over-represented (0.6% of records, 2.8% of pairs) because bge-small is English-only | `docs/records/2026-10-21-eval-e1-dedupe.md` |
