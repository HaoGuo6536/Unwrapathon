---
id: PLAN-011
type: plan
title: Prototype is rebuilt within event rules and demoed in 3 minutes
status: LIVE
created: 2026-10-20
updated: 2026-10-20
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: docs/plans/active/UNWRAPATHON_PROTOTYPE_SPEC.md §10 (36-hour schedule)
evidence: none
archived: none
---

# PLAN-011 — Prototype is rebuilt within event rules and demoed in 3 minutes

> Status: LIVE since 2026-10-20 (approved by Hao Guo). Implements [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md) as a whole: sequences PLAN-001 to PLAN-010 across the pre-event week and the 36-hour event, and records E1–E6. Direction linkage n/a. See [../index.md](../index.md).

## 1. Objective

By the end of the Unwrapathon (2026-10-25) a working, rules-compliant build of the
attributable theme tracker is demoed in under 3 minutes, with every evaluation bar E1–E6
measured and recorded in `docs/records/`. This plan owns sequencing only; the work itself is
in PLAN-001 to PLAN-010.

## 2. Starting point

- 2026-10-20: scaffold and SPEC-001 only; nothing implemented.
- Pre-written project code may be barred at the event (SPEC-001 §3.1); pre-event code is for
  learning and de-risking.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | Pre-event (2026-10-20 to 2026-10-22): API keys, dataset shortlist, model pre-download, one throwaway pass through PLAN-001 to PLAN-005 on a small Reddit pull | see those plans | — |
| 2 | Pre-event: quarantine or delete the throwaway code per the rules; keep the spec | `src/`, `tests/`, `scripts/` | 1 |
| 3 | Event hours 0–36: the timetable in §4 | see §4 | 2 |
| 4 | Evaluation record per bar E1–E6 with date and commit hash | `docs/records/YYYY-MM-DD-eval-<bar>.md` | 3 |
| 5 | Pitch deck, failure-mode screenshots, rehearsal | outside repo | 3 |

## 4. Sequence

Pre-event:

1. Apply for Reddit API access and confirm Anthropic, YouTube and Kaggle credentials (PLAN-002).
2. Throwaway pass: PLAN-001, PLAN-003, PLAN-004, PLAN-005 on a small pull; PLAN-007 test-first.
3. Close the open questions in SPEC-001 §5 that can be closed early.

Event timetable (hour 0 = event start, 2026-10-23):

| Hours | Work | Plans | Checkpoint |
|---|---|---|---|
| 0–2 | Confirm rules; pick dataset(s); pull into cache; team split | PLAN-002 | raw JSONL on disk |
| 2–6 | Ingest + dedupe + segment + embed + kNN (k-nearest-neighbour) graph | PLAN-001, 003, 004 | block count, dupe rate logged |
| 6–10 | Clustering rounds + hierarchy; eyeball clusters | PLAN-005 | ≥ 10 sensible themes |
| 10–14 | Temporal buckets + gated memory + emerging score; synthetic trainer | PLAN-006 | emerging list looks right |
| 14–18 | Labelling + verifier + retry loop | PLAN-007, 008 | ≥ 80% VERIFIED |
| 18–24 | FastAPI + run.json; React cards; sparklines | PLAN-009, 010 | demo works offline |
| 22 | Frontend go/no-go: React or Streamlit fallback | PLAN-010 | decision logged in §9 |
| 24–28 | `/ask` dynamic report; trust hover; drill-down | PLAN-010 | |
| 28–32 | Polish, failure-mode screenshots, pitch deck, rehearsal | — | 3-minute demo under time |
| 32–36 | Buffer; sleep | — | |

GitNexus impact check: per the individual plans.

## 5. Verification

- E1–E6 each have a record in `docs/records/` with date and commit hash.
- Two timed rehearsals of the SPEC-001 §2.1 demo under 3 minutes, run offline.
- Rules check logged in §9 before any pre-event code is reused.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Rules forbid pre-written code | rule | Rebuild from scratch | Treat pre-event code as disposable; the plans make the rebuild fast |
| A stage overruns its hour block | schedule | Late demo | Cut order: optional FGDN run, reviews tab, `/ask`, drill-down |
| Five open questions in SPEC-001 §5 | open question | Rework | Each has a needed-by date; owner Hao Guo |

## 7. Deferred follow-ups

- Anything after 2026-10-25 (productisation, more sources) needs a new spec or plan.

## 8. Definition of done

- [ ] Demo delivered at the event.
- [ ] E1–E6 recorded in `docs/records/` with commit hashes.
- [ ] PLAN-001 to PLAN-010 each COMPLETED or CANCELLED with a reason.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
