---
id: PLAN-009
type: plan
title: One pipeline run writes run.json and FastAPI serves it offline
status: COMPLETED
created: 2026-10-20
updated: 2026-10-21
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: none
evidence: commits 52dfb0e, ad17421; docs/records/2026-10-21-eval-e6-end-to-end.md
archived: 2026-10-21
---

# PLAN-009 — One pipeline run writes run.json and FastAPI serves it offline

> Status: COMPLETED 2026-10-21 and archived (LIVE from 2026-10-20, approved by Hao Guo). Implements [SPEC-001](../../specs/SPEC-001-attributable-theme-tracker.md) S9, the S10 backend read endpoints (`/ask` is PLAN-010), the API (application programming interface) row of §3.2, the §3.4 offline-API constraint, and populates D6 (type from PLAN-001); evaluation bar E6. Direction linkage n/a. See [../index.md](../../index.md).

## 1. Objective

`scripts/run_pipeline.py` chains the stage entry points (ingest → embed → themes → temporal →
label → report) into one `data/processed/<dataset>/run.json` carrying every theme with its
labels, verification, temporal state and hand-set trust breakdown; a FastAPI app serves
`/themes`, `/themes/{id}`, `/emerging` and `/records/{id}` from that file alone, so the demo
never waits on a model. A cold start to served cards takes ≤ 60 s for 20k blocks on a laptop
CPU (central processing unit) (E6).

## 2. Starting point

- Stage entry points and artifacts from PLAN-003 to PLAN-008 (layout in PLAN-001 §3);
  `verify` results in `labels.jsonl`; each stage's stats file carries a `fallbacks` list
  (PLAN-001 stage convention).
- `fastapi`, `uvicorn` are in `pyproject.toml`; FastAPI's `TestClient` needs `httpx` (present).

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | `trust_breakdown(theme, records, verification, source_type, latest_ts) -> TrustBreakdown`: `source_reliability` = mean per-record constant (twitter_support/Kaggle 0.8, app_store 0.7, reddit 0.6, youtube 0.5); `temporal_freshness = exp(−age_days / 30)` of the median member record, age measured from the dataset's latest `timestamp_source`, not the wall clock `[assumed]`; `corroboration = 1 − exp(−distinct_countable_records / 20)`; `citation_quality = passed / checked` of the final verification (0 when unlabelled or `checked = 0`) `[assumed]`; `internal_consistency` = mean cosine of member blocks to the theme centroid, clipped to [0, 1] `[assumed reading]`; `provenance_integrity` = share of members whose `source_uri` parses as an `https` URL (uniform resource locator) with a host, no network check `[assumed]`; `total` = weighted mean with `(0.15, 0.15, 0.2, 0.3, 0.1, 0.1)` in that order. `TRUST_FORMULAS` (hover strings) and `TRUST_LABEL = "heuristic trust (hand-set weights)"`. Comment: `# Contrast with UT-DOM src/knowledge/egks/trust_scorer.py:43–50 (citation quality weighted 0.1 there, 0.3 here; SPEC-001 §4.4).` | `src/unwrapathon/report/trust.py` | PLAN-001, PLAN-007 |
| 2 | `RunArtifact` pydantic model + `build_run(dataset) -> RunArtifact` + `write_run(run, path)` (atomic). Shape below | `src/unwrapathon/report/run_artifact.py` | 1 |
| 3 | `scripts/run_pipeline.py --dataset SLUG --raw GLOB [--from STAGE] [--until STAGE] [--offline] [--label-model M] [--embed-model M] [--round0 labelprop] [--bucket day\|week]`: calls `config.load_env()`; `--offline` sets `HF_HUB_OFFLINE=1` before any model import and runs labelling cache-only; times each stage; the `report` stage builds and writes `run.json` | `scripts/run_pipeline.py`, `src/unwrapathon/report/stage.py` | 2 |
| 4 | `create_app(run_path: Path) -> FastAPI`: loads and validates `run.json` once at startup, no other I/O. `GET /themes` → `{meta, themes}`: top-level themes sorted by `state.rank_score` desc, without `centroid` and `member_block_ids`; `GET /themes/{id}` → the full theme plus `children` summaries (404 if unknown); `GET /emerging?all=false` → themes with `state.emerging`, sorted by `state.emerging_score` desc (`all=true`: every theme by score); `GET /records/{id}` → `{record_id, source_type, source_uri, content_raw, timestamp_source}` (404 if unknown); `POST /ask` → 501 until PLAN-010. `scripts/serve.py --dataset SLUG [--run PATH] [--port 8000]` runs uvicorn on `127.0.0.1` | `src/unwrapathon/report/api.py`, `scripts/serve.py` | 2 |
| 5 | `scripts/measure_e6.py --dataset SLUG --raw GLOB`: fresh process runs the pipeline with `--offline`, starts the server, polls `GET /themes` until HTTP (Hypertext Transfer Protocol) 200, prints total seconds, block count and per-stage timings | `scripts/measure_e6.py` | 3, 4 |
| 6 | Fixture `run.json`: 3 top-level themes (one `VERIFIED`, one `PARTIAL`, one `REJECTED`), one child, one unlabelled theme, 6 records; reused by PLAN-010 | `tests/fixtures/run_fixture.json` | 2 |
| 7 | Tests | `tests/test_trust.py`, `tests/test_run_artifact.py`, `tests/test_api.py` | 1–6 |

**`run.json` shape (`schema_version: 1`)** `[assumed; SPEC-001 S10 names only the file]`:

```text
{ schema_version, dataset, source_type, generated_at (ISO 8601, UTC = Coordinated Universal Time),
  meta: { commit, commit_dirty, embedding_model, round0_path, hdbscan_impl, gate_source,
          label_models_served, bucket_seconds, bucket_origin, latest_bucket,
          counts: {raw_items, records, exact_duplicates, near_duplicates, blocks, noise_blocks, themes},
          timings_s: {ingest, embed, themes, temporal, label, report}, fallbacks: [str],
          trust_label, trust_formulas, trust_weights },
  themes: [ Theme fields (D3) + child_theme_ids, record_count (countable), trust (D6),
            label_attempts: [LabelAttempt] ],
  records: { record_id: {source_type, source_uri, content_raw, timestamp_source} } }
```

`records` holds every record that belongs to at least one theme. `Theme.label` and
`verification` are the final attempt's (PLAN-008).

## 4. Sequence

1. Change 1 + `tests/test_trust.py`; commit.
2. Changes 2–3 + 6 + `tests/test_run_artifact.py`; run end to end on the primary dataset;
   copy `meta.timings_s` into §9; commit.
3. Change 4 + `tests/test_api.py`; commit.
4. Change 5; measure E6 (if the primary dataset has under 20k blocks, use a source that has
   them, e.g. app reviews or the support tweets, and state the block count); optimise only the
   slowest stage, only if > 60 s; write `docs/records/YYYY-MM-DD-eval-e6-end-to-end.md`.

GitNexus impact check: not needed — new files only. Later edits to `api.py` by PLAN-010 need one.

## 5. Verification

- `.venv/Scripts/python -m pytest tests/test_trust.py tests/test_run_artifact.py tests/test_api.py`:
  - `test_formulas_fixed_inputs` (each dimension on hand-computed inputs), `test_weights_sum_to_one`, `test_citation_quality_is_passed_over_checked`, `test_trust_scorer_contrast_comment`.
  - `test_fixture_validates`; `test_meta_names_models_used` (embedding model, round-0 path, gate source and served label models come from stage stats, not from defaults).
  - `test_themes_sorted_by_rank`, `test_theme_detail_and_404`, `test_emerging_filter`, `test_records_by_id_and_404`, `test_ask_is_501`.
  - `test_api_does_no_io_after_start`: with `socket.socket.connect` and `open` patched to raise after `create_app`, every read endpoint still answers.
- E6: `scripts/measure_e6.py` total ≤ 60 s for ≥ 20k blocks, measured as defined in §6.
- Fallback signals: `meta.fallbacks` is the union of the `fallbacks` lists in every stage's
  stats file (`ingest_stats.json`, `embed_stats.json`, `themes_meta.json`, `temporal.json`
  meta, `label_stats.json`), so stages run as separate processes still count; `meta`
  names the embedding model, round-0 path, gate source and label models actually used;
  PLAN-010 shows `meta.fallbacks` in the UI (user interface) footer.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| `run.json` large (tens of MB at 20k records) | performance | Slow load | API holds it in memory; the browser fetches themes and records by id, never the file |
| Judges probe the trust score | pitch | Credibility | Hand-set label in the UI; citation quality weighted highest (SPEC-001 §4.4) |
| S9 wording of `internal_consistency`, freshness reference time and "resolvable" `source_uri` | spec ambiguity | Formula choices | `[assumed]` readings in change 1; flag for SPEC-001 S9 |
| E6 "cold start from cache" does not say which caches | spec ambiguity | Pass/fail depends on it | `[assumed]`: fresh process, raw + embedding + label caches present, models loaded from disk; the embedding-cache-empty time is recorded too |
| A fresh embedding encode differs from the cache by ≤ 3e-7 in ~19% of rows, and UMAP/HDBSCAN turn that into a different theme set (`spotify_6w`: 18/17 → 19/14 themes/children), so every label cache lookup misses | result | Themes are reproducible only from the same embedding bytes; a cleared cache or another machine needs fresh labels (live calls) | Keep the embedding cache for the demo; follow-up: quantise embeddings before clustering and test a 1e-7 perturbation (PLAN-004/005) — see the E6 record |
| E6 was measured on a 16-core desktop CPU, not a laptop | result | A slower laptop could take ~1.5–2× (round 0 is single-threaded UMAP) | Owner (2026-10-21): slower is acceptable; the 60 s bar is stricter than needed |

## 7. Deferred follow-ups

- Several datasets side by side (reviews as a second tab, dataset picker) — depends on the SPEC-001 §5 dataset decision.

## 8. Definition of done

- [x] `run_pipeline.py --dataset <primary> --offline` writes a `run.json` that validates as `RunArtifact`.
- [x] The three test files pass.
- [x] `scripts/serve.py` answers the four read endpoints with the network disabled (checked once by hand, noted in §9).
- [x] `docs/records/YYYY-MM-DD-eval-e6-end-to-end.md` records E6 ≤ 60 s with block count and commit hash.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
| 2026-10-21 | Changes 1–7 (Sol) | Trust breakdown, `run.json` builder, pipeline runner, offline FastAPI, E6 script, fixture and tests | `unwrap-p009-sol-1` |
| 2026-10-21 | Opus review → fixes (Sol) | FAIL (MAJOR: a re-clustered theme kept its id and could ship a stale `VERIFIED` badge). Fixes: re-verify final labels against current members with a FALLBACK on change, merge partial-run timings, build and write `run.json` once, refuse a busy E6 port, SDK-free `label/models.py`, top-level-only `/emerging`, lighter list payloads, a real offline-runner subprocess test. The orchestrator kept stored verification for small skipped children (no false FALLBACK) | `unwrap-p009-sol-2`; commit `52dfb0e` |
| 2026-10-21 | Real pipeline | `run_pipeline.py --offline` on `spotify_90d` and `spotify_6w` wrote `run.json` files that validate as `RunArtifact` (90d: 20 top-level + 12 children, all `VERIFIED`; 6w: 18 + 17, all `VERIFIED` after labelling 6w live once: 35/35 first attempt, 50.9 s) | `data/processed/*/run.json` |
| 2026-10-21 | Serve check by hand | `serve.py --dataset spotify_90d --offline`: `/themes`, `/themes/{id}`, `/emerging`, `/emerging?all=true`, `/records/{id}` all 200; `/ask` rehearsed 200 from cache, other questions 503 | E6 record |
| 2026-10-21 | E6 | **PASS:** `spotify_6w` (19,923 blocks) 36.6–37.4 s over three runs (36.7 s at `e3921ba`) to the first `/themes` 200; `spotify_90d` (42,578 blocks) 54.9 s and 55.3 s. Empty embedding cache: 119.7 s (embed 85.8 s) and a different theme set (see §6). Desktop CPU; owner says slower is fine | `docs/records/2026-10-21-eval-e6-end-to-end.md`; commit `e3921ba` |
