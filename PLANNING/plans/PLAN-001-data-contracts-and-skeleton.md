---
id: PLAN-001
type: plan
title: Data contracts and package skeleton exist and are tested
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

# PLAN-001 — Data contracts and package skeleton exist and are tested

> Status: LIVE since 2026-10-20 (approved by Hao Guo). Implements [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md) §2.4 (D1–D6) and §3.3. Direction linkage n/a (no `DOCUMENTATION/direction.md`). See [../index.md](../index.md).

## 1. Objective

Every later plan imports one set of hand-written data contracts (`RawItem`, `EvidenceRecord`,
`Block`, `Theme`, `TemporalState`, `ThemeLabel`, `VerificationResult`, `TrustBreakdown`) and
the eight sub-packages from SPEC-001 §3.3 exist, so stage plans (PLAN-002 to PLAN-010) can
run in parallel without arguing about field names.

## 2. Starting point

- `src/unwrapathon/__init__.py` and a `README.md` only; no sub-packages. `tests/`, `scripts/`
  hold `.gitkeep` only.
- `pyproject.toml` lists most runtime dependencies but not `scipy`, `pydantic` or `polars`;
  `pytest` is a dev extra.
- No `DOCUMENTATION/` tier exists to link.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | Create sub-packages with empty `__init__.py` | `src/unwrapathon/{ingest,embed,graph,themes,temporal,label,verify,report}/` | — |
| 2 | Contracts module: dataclasses or pydantic models for D1–D6 plus `RawItem` and `TemporalState`; enums `SourceType`, `Verdict`, `FailureReason` | `src/unwrapathon/contracts.py` | 1 |
| 3 | Comment citing the UT-DOM source path on each borrowed shape (`EvidenceRecord`, `TrustBreakdown`, `VerificationResult`) per `AGENTS.md` | `src/unwrapathon/contracts.py` | 2 |
| 4 | JSON (de)serialisation helpers so records/themes round-trip to JSONL and `run.json` | `src/unwrapathon/contracts.py` | 2 |
| 5 | Add missing dependencies (`scipy`, `pydantic`) | `pyproject.toml` | — |
| 6 | Contract tests | `tests/test_contracts.py` | 2, 4 |

## 4. Sequence

1. Change 5, then `pip install -e .[dev]` in a fresh virtual environment; confirm imports.
2. Changes 1–3; commit.
3. Change 4 + 6; commit.

GitNexus impact check: not needed — every symbol is new; `pyproject.toml` has no code callers.

## 5. Verification

- `pytest tests/test_contracts.py` passes: each model round-trips through JSON unchanged;
  `Verdict` and `FailureReason` contain exactly the SPEC-001 D5 members; `TrustBreakdown`
  has exactly the six S9 dimension names.
- `python -c "import unwrapathon.ingest, unwrapathon.report"` succeeds.
- `grep -rn "UT-DOM" src/unwrapathon/contracts.py` shows a citation comment for each borrowed
  shape; `grep -rn "import.*egks\|sys.path" src/` is empty.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Pre-written code may be barred at the event | rule | Contracts may need rewriting on 2026-10-23 | Keep the module small; re-type from SPEC-001 if needed (Hao Guo) |
| dataclass vs pydantic | choice | Structured-output schema for D4 is easiest from pydantic | Prefer pydantic for D4/D5 at least |

## 7. Deferred follow-ups

- Persistent storage beyond JSONL (SQLite, DuckDB) — not required by SPEC-001.

## 8. Definition of done

- [ ] Eight sub-packages importable.
- [ ] `contracts.py` defines all D1–D6 types plus `RawItem` and `TemporalState`, with UT-DOM citation comments.
- [ ] `tests/test_contracts.py` passes.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
