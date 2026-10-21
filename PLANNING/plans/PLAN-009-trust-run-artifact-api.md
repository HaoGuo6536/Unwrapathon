---
id: PLAN-009
type: plan
title: One pipeline run writes run.json and FastAPI serves it offline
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

# PLAN-009 — One pipeline run writes run.json and FastAPI serves it offline

> Status: LIVE since 2026-10-20 (approved by Hao Guo). Implements [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md) S9, D6 and the S10 backend; evaluation bar E6. Direction linkage n/a. See [../index.md](../index.md).

## 1. Objective

`scripts/run_pipeline.py` chains ingest → embed → graph → themes → temporal → label → verify
→ trust into a single `data/processed/<dataset>/run.json`, and a FastAPI app serves
`/themes`, `/themes/{id}`, `/emerging` and `/records/{id}` from that file alone, so the demo
never waits on a model. Cold start from cache to served cards takes ≤ 60 s for 20k blocks on
a laptop CPU (central processing unit).

## 2. Starting point

- Stage outputs from PLAN-003 to PLAN-008 `[assumed]`.
- `fastapi`, `uvicorn` in `pyproject.toml`.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | Trust breakdown: six hand-set formulas and weights `[0.15, 0.15, 0.2, 0.3, 0.1, 0.1]`; formula strings carried for hover text; label "heuristic trust (hand-set weights)". Comment contrasting UT-DOM `src/knowledge/egks/trust_scorer.py:43–50` | `src/unwrapathon/report/trust.py` | PLAN-001, PLAN-007 |
| 2 | `run.json` writer: themes (with labels, both label attempts, verification, temporal state, trust, children), records index, run metadata (commit hash, model ids, timings) | `src/unwrapathon/report/run_artifact.py` | 1 |
| 3 | Pipeline orchestrator with per-stage timing and cache reuse | `scripts/run_pipeline.py` | 2 |
| 4 | FastAPI app reading `run.json` only: `/themes`, `/themes/{id}`, `/emerging`, `/records/{id}`; `/ask` stub returning 501 until PLAN-010 | `src/unwrapathon/report/api.py` | 2 |
| 5 | Tests: trust formulas on fixed inputs; API against a fixture `run.json` | `tests/test_trust.py`, `tests/test_api.py` | 1, 4 |

## 4. Sequence

1. Change 1 + tests; commit.
2. Changes 2–3; run end-to-end on the primary dataset; record per-stage timings in §9; commit.
3. Change 4 + API tests; commit.
4. Measure E6 cold start; optimise the slowest stage only if > 60 s.

GitNexus impact check: not needed — new files only.

## 5. Verification

- E6: cold start from cache ≤ 60 s to cards for 20k blocks.
- With the network disabled, every endpoint except `/ask` answers.
- `citation_quality` equals `passed / checked` from the stored `VerificationResult`.
- Fallback signal: `run.json` metadata names the embedding model, round-0 path and label
  model actually used, so a fallback cannot hide.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| `run.json` too large for the browser | performance | Slow UI | API paginates; records served by id |
| Judges probe the trust score | pitch | Credibility | Hand-set label in UI; citation quality weighted highest (SPEC-001 §4.4) |

## 7. Deferred follow-ups

- Multiple datasets side by side (reviews as a second tab) — depends on SPEC-001 §5 dataset decision.

## 8. Definition of done

- [ ] `run_pipeline.py` produces `run.json` for the primary dataset.
- [ ] API serves the four read endpoints offline; tests pass.
- [ ] E6 measured and recorded in `docs/records/`.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
