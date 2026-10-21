---
id: PLAN-001
type: plan
title: Data contracts and package skeleton exist and are tested
status: COMPLETED
created: 2026-10-20
updated: 2026-10-21
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: none
evidence: commits 2ff4ed8, 0e30436
archived: 2026-10-21
---

# PLAN-001 — Data contracts and package skeleton exist and are tested

> Status: COMPLETED 2026-10-21 and archived (LIVE from 2026-10-20, approved by Hao Guo). Implements [SPEC-001](../../specs/SPEC-001-attributable-theme-tracker.md) §2.4 (type definitions for D1–D6), §3.2 (language, data and tests rows), §3.3 (module boundaries) and the repo-wide half of §3.5 (UT-DOM read-only check). Direction linkage n/a (no `DOCUMENTATION/direction.md`). See [../index.md](../../index.md).

## 1. Objective

One Python 3.11+ virtual environment installs the package; one module of hand-written data
contracts (`RawItem`, D1–D6, `TemporalState`) is imported by every later plan; the eight
sub-packages from SPEC-001 §3.3 exist; and the shared conventions every stage relies on (all
SPEC-001 numeric parameters in one `Settings` object, data paths, JSONL (JSON Lines; JSON = JavaScript Object Notation) I/O,
logging with a visible fallback marker, seeding, `docs/records/` naming) are fixed here so stage
plans PLAN-002 to PLAN-010 can be built in parallel. This plan owns the *types*; each stage plan
owns *populating* them.

## 2. Starting point

- `src/unwrapathon/__init__.py` and `README.md` only; `tests/` and `scripts/` hold `.gitkeep`.
- `pyproject.toml` lacks `scipy` and `pydantic` (pydantic arrives transitively via `anthropic`,
  but is used directly here) and registers no pytest markers. The working tree on 2026-10-21
  also holds uncommitted additions `google-genai`, `google-play-scraper`, `kaggle` (not made by
  this plan; see PLAN-002 and PLAN-008 §6).
- Python is **not on PATH** on the owner's Windows 11 laptop; no `.venv/` exists.
- No `DOCUMENTATION/` tier exists to link. GitNexus has not indexed this repo (per `AGENTS.md`).

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | Python 3.12 install + `.venv` (steps in §4); Python 3.12 chosen because Windows wheels for `numba`/`llvmlite` (pulled by `umap-learn`) and `hdbscan` are most likely to exist for it `[assumed]`; 3.11 is the alternative | `.venv/` (gitignored) | — |
| 2 | Add `scipy`, `pydantic>=2`; register pytest markers `slow` (needs a locally cached embedding model) and `live` (network or paid API (application programming interface); skipped unless `RUN_LIVE_TESTS=1`) | `pyproject.toml` | — |
| 3 | Sub-packages with empty `__init__.py` | `src/unwrapathon/{ingest,embed,graph,themes,temporal,label,verify,report}/` | 1 |
| 4 | Contracts as pydantic v2 models (one style for all, so D4 doubles as the structured-output shape) `[assumed]`: `SourceType` (reddit, app_store, youtube, twitter_support); `RawItem(source_type, source_uri, external_id, author_hash, text, source_timestamp: float, metadata: dict)`; `Provenance(adapter, adapter_version, fetched_at, external_id)`; `Block` (D2); `EvidenceRecord` (D1) plus `near_duplicate_of: str \| None` `[assumed: named by S1 step 3, missing from D1]`; `Theme` (D3; `bucket_counts: dict[int, int]`); `Citation(record_id, quote)`; `ThemeLabel` (D4, `confidence: float`); `Verdict`, `FailureReason`, `CitationFailure`, `VerificationResult` (D5); `TrustBreakdown` (D6: six floats + `total`) | `src/unwrapathon/contracts.py` | 3 |
| 5 | `TemporalState` `[assumed fields]`: `bucket_seconds: int`, `origin: float` (unix start of bucket 0), per-bucket lists `n`, `x`, `s`, `a`, `e`, plus `emerging: bool`, `fading: bool`, `emerging_score: float` (last bucket's `e`), `rank_score: float \| None` | `src/unwrapathon/contracts.py` | 4 |
| 6 | `embedding` fields are `Field(default=None, exclude=True)`: vectors live in `.npy` files (PLAN-004), never in JSONL | `src/unwrapathon/contracts.py` | 4 |
| 7 | Citation comments per `AGENTS.md`, paths and lines from SPEC-001 §3.5: `EvidenceRecord` ← `src/knowledge/egks/contracts.py:97–135`; `TrustBreakdown` ← `:59–75`; `Verdict`/`VerificationResult` ← `:39, 413–430` | `src/unwrapathon/contracts.py` | 4 |
| 8 | `Settings` frozen dataclass holding every SPEC-001 number (see list below), `SEED = 42` `[assumed]`, `load_env()` (python-dotenv) | `src/unwrapathon/config.py` | 3 |
| 9 | Paths via `pathlib.Path` only: `DATA_DIR` (env `UNWRAPATHON_DATA_DIR` overrides it for tests), `raw_path(source, date)`, `cache_dir(name)`, `processed_dir(dataset)`; dataset slugs match `^[a-z0-9_]+$` | `src/unwrapathon/paths.py` | 3 |
| 10 | JSONL/JSON helpers: `read_jsonl(path, model)`, `write_jsonl_atomic(path, items)`, `write_json_atomic(path, obj)`: UTF-8 always (`encoding="utf-8"`, `ensure_ascii=False`; Windows defaults to cp1252), temp file + `os.replace` | `src/unwrapathon/io.py` | 4 |
| 11 | Logging: `get_logger(name)` (level from env `UNWRAPATHON_LOG_LEVEL`, default `INFO`); `log_fallback(logger, what, detail)` logs `WARNING FALLBACK: …` and appends to `FALLBACKS`; `drain_fallbacks() -> list[str]` empties it into the stage's stats file (see stage convention) | `src/unwrapathon/log.py` | 3 |
| 12 | Tests | `tests/test_contracts.py`, `tests/test_config.py`, `tests/test_repo_rules.py` | 4–11 |

**`Settings` values (must equal SPEC-001; `tests/test_config.py` asserts each).** S1/S2:
`min_record_chars=20`, `single_block_max_chars=280`, `block_min_chars=40`, `block_max_chars=300`,
`near_dupe_cosine=0.97`. S3/S4: `embed_model="BAAI/bge-small-en-v1.5"`,
`embed_fallback="sentence-transformers/all-MiniLM-L6-v2"`, `knn_k=15`, `knn_min_sim=0.5`,
`knn_mutual=False`. S5: `umap_n_components=10`, `umap_n_neighbors=15`, `umap_metric="cosine"`,
`min_cluster_floor=8`, `min_cluster_frac=0.005`, `min_samples=5`, `labelprop_sample_frac=0.20`,
`tau_merge=0.85`, `tau_adopt=0.6`, `max_rounds=5`, `churn_stop=0.01`, `min_records=10`. S6:
`bucket_days={reddit:1, youtube:1, app_store:7, twitter_support:1}` (twitter_support not in
SPEC-001 `[assumed]`), `gate_bias_init=2.0`, `ema_alpha=0.12`, `emerging_ratio=2.0`,
`emerging_min_n=5`, `emerging_persist=2`, `fading_frac=0.25`, `readout_lambda=0.5`,
`eps=1e-3` `[assumed]`. S7/S8: `label_model="claude-opus-5-5"`,
`label_bulk_model="claude-haiku-5-5"`, `label_effort="medium"`, `label_top_n=25`,
`label_prompt_tokens=6000`, `label_concurrency=4` (SPEC-001 allows 4–8), `citations_min=3`, `citations_max=5`,
`quote_min_chars=25`, `label_max_words=8`, `summary_max_words=60`. S9:
`source_reliability={twitter_support:0.8, app_store:0.7, reddit:0.6, youtube:0.5}`,
`freshness_days=30`, `corroboration_scale=20`, `trust_weights=(0.15, 0.15, 0.2, 0.3, 0.1, 0.1)`.
E6: `e6_budget_s=60`, `e6_blocks=20000`.

**Stage artifacts** (layout fixed here; each row is written only by the named plan).
`<dataset>` is a slug chosen on the command line; `<model_slug>` replaces `/` with `__`.

| Path | Written by | Read by |
|---|---|---|
| `data/raw/<source>/<YYYY-MM-DD>.jsonl` (`RawItem`) | PLAN-002 | PLAN-003 |
| `data/processed/<dataset>/dataset.json`, `records.jsonl`, `duplicates.jsonl`, `ingest_stats.json` | PLAN-003 | PLAN-004 to PLAN-009 |
| `data/cache/embeddings/<model_slug>/`; `data/processed/<dataset>/block_embeddings.npy` + `block_ids.txt`, `record_embeddings.npy` + `record_ids.txt`, `knn.npz`, `embed_stats.json`; sets `near_duplicate_of` in `records.jsonl` | PLAN-004 | PLAN-005, PLAN-008, PLAN-009 |
| `data/processed/<dataset>/themes.jsonl`, `themes_meta.json` | PLAN-005 | PLAN-006, PLAN-008, PLAN-009 |
| `data/cache/gate/gate_params.json`; `data/processed/<dataset>/temporal.json` | PLAN-006 | PLAN-008, PLAN-009 |
| `data/cache/labels/<sha256>.json`; `data/processed/<dataset>/labels.jsonl`, `label_stats.json` | PLAN-008 | PLAN-009 |
| `data/processed/<dataset>/run.json` | PLAN-009 | PLAN-009 API, PLAN-010 |
| `data/processed/<dataset>/ask_cache.json` | PLAN-010 | PLAN-010 |

**Stage entry convention.** Each stage plan exposes `run_stage(dataset: str, settings: Settings)
-> dict` (ingest also takes `raw_globs`; returns the stats it also writes, including a
`fallbacks` list from `drain_fallbacks()`) in `src/unwrapathon/<pkg>/stage.py` and a
`__main__.py` so `python -m unwrapathon.<pkg> --dataset <slug>` runs it alone; PLAN-009 chains
them and gathers every stage's `fallbacks` into `run.json`. **Records convention:** `docs/records/YYYY-MM-DD-<slug>.md`; evaluation records are
`YYYY-MM-DD-eval-eN-<slug>.md` and state the date, `git rev-parse --short HEAD`, the exact
command, Python version, CPU (central processing unit) model, measured numbers and pass/fail against the SPEC-001 bar.

## 4. Sequence

1. Install Python 3.12 (python.org installer or `winget install -e --id Python.Python.3.12`),
   then from the repo root: `py -3.12 -m venv .venv`, `.venv/Scripts/python -m pip install -U pip`.
   Call `.venv/Scripts/python` directly rather than activating (avoids PowerShell
   execution-policy prompts).
2. Change 2; `.venv/Scripts/python -m pip install -e ".[dev]"`. If `hdbscan` fails to build
   (no wheel, no C++ build tools), move it to an optional extra `hdbscan = ["hdbscan"]` and note
   it in §9; PLAN-005 then uses `sklearn.cluster.HDBSCAN`. Commit.
3. Changes 3–7; commit. 4. Changes 8–11; commit. 5. Change 12; commit.
6. Index the repo for later impact checks: `gitnexus analyze --index-only --name Unwrapathon`
   (never a plain `analyze`, per `AGENTS.md`); every later GitNexus call takes `-r Unwrapathon`.

GitNexus impact check: not needed — every symbol is new; `pyproject.toml` has no code callers.

## 5. Verification

- `.venv/Scripts/python -m pytest tests/test_contracts.py tests/test_config.py tests/test_repo_rules.py`:
  - `test_round_trip[<model>]`: every contract survives `model_dump_json` → `model_validate_json` unchanged, with `embedding` absent from the JSON.
  - `test_enums_match_spec`: `Verdict` = {VERIFIED, PARTIAL, REJECTED}; `FailureReason` = the four D5 reasons; `SourceType` = the four D1 values.
  - `test_trust_dimensions`: `TrustBreakdown` has exactly the six S9 names, in S9 order, plus `total`.
  - `test_settings_match_spec`: each `Settings` value equals the list in §3; `sum(trust_weights) == 1.0`.
  - `test_utf8_round_trip`: `write_jsonl_atomic` then `read_jsonl` preserves curly quotes, emoji and zero-width characters byte-for-byte.
  - `test_no_ut_dom_imports`: an `ast` scan of `src/` and `scripts/` finds no `sys.path` mutation and no import naming `egks`, `fgdn` or `UT-DOM`.
  - `test_contract_citations`: `contracts.py` contains the three `UT-DOM src/knowledge/egks/contracts.py` comments.
- `.venv/Scripts/python -c "import unwrapathon.ingest, unwrapathon.report"` succeeds.
- The `AGENTS.md` ast-grep rule `ast-grep run -l python -p 'sys.path.$M($$$)' src/ scripts/` finds nothing.
- Fallback signal: `log_fallback` output is greppable as `FALLBACK:` in every stage log.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Pre-written code may be barred at the event | rule | Contracts rewritten on 2026-10-23 | Keep the module small; re-type from SPEC-001 and this plan (Hao Guo; PLAN-011) |
| No Windows wheel for `hdbscan`/`numba` on the chosen Python | environment | Install fails | §4 step 2 extra; fall back to Python 3.11 venv |
| D1 omits `near_duplicate_of`; D3 has one `label` slot although S8 stores both attempts | spec gap | Field placement guessed | `near_duplicate_of` added `[assumed]`; both attempts stored by PLAN-008 in `labels.jsonl`, not in `Theme` `[assumed]` |
| `record_id` "UUID (universally unique identifier), generated" | spec gap | Random UUIDs would break E1 re-ingest and E2 stable ids | PLAN-003 derives UUID5 ids deterministically `[assumed]` |

## 7. Deferred follow-ups

- Persistent storage beyond JSONL and NumPy `.npy` files (SQLite, DuckDB) — not required by SPEC-001.
- Generated TypeScript types for the frontend (PLAN-010 hand-writes them).

## 8. Definition of done

- [x] `.venv/Scripts/python -m pip install -e ".[dev]"` exits 0 (or the `hdbscan` extra decision is logged in §9).
- [x] The eight sub-packages import.
- [x] `tests/test_contracts.py`, `tests/test_config.py`, `tests/test_repo_rules.py` pass.
- [x] `src/unwrapathon/{contracts,config,paths,io,log}.py` exist with the symbols named in §3.
- [x] `gitnexus status` (run from the repo root) reports the repo indexed as `Unwrapathon`.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
| 2026-10-21 | §4 step 1 | Used the existing `.venv` on Python 3.13.7 instead of a new 3.12 one; every dependency, `hdbscan` included, installed from wheels, so no optional extra was needed | `.venv/pyvenv.cfg`; `pip install -e ".[dev]"` exit 0 |
| 2026-10-21 | Changes 2–12 | Implemented by gpt-6.1-sol. Fixes after an Opus review: enums are `StrEnum`, because on 3.13 `f"{SourceType.APP_STORE}"` was `SourceType.APP_STORE`, which would make PLAN-003's UUID5 ids depend on the caller; `raw_path` accepts a `datetime`; one handler on the `unwrapathon` package logger, so lines read `WARNING <logger>: FALLBACK: …`; JSON writer handles numpy, models and paths; atomic write does fsync plus a retry on Windows `PermissionError`; the repo-rule scan also covers `tests/`, `from sys import path`, `site.addsitedir` and `UT-DOM_Project` / `PYTHONPATH` strings; `VerificationResult` citation comment added. One commit for the whole plan (owner's choice), not one per §4 step | commit 2ff4ed8; 59 tests pass |
| 2026-10-21 | §4 step 6 | `gitnexus analyze --index-only --name Unwrapathon`: 771 nodes, 1,047 edges, 19 flows | `gitnexus status`: up to date at 2ff4ed8 |
