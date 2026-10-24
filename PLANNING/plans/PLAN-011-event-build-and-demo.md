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

> Status: LIVE since 2026-10-20 (approved by Hao Guo). Implements [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md) as a whole: owns §3.1 (hackathon rules), the §2.1 demo delivery, the offline rehearsal half of §3.4, the closing of the §5 open questions, and sequences PLAN-001 to PLAN-010 across the pre-event days and the 36-hour event. Direction linkage n/a. See [../index.md](../index.md).

## 1. Objective

By the end of the Unwrapathon (2026-10-25) a working, rules-compliant build of the
attributable theme tracker is demoed in under 3 minutes, offline, with evaluation bars E1–E6
re-measured on the event build and recorded in `docs/records/`. This plan owns sequencing,
the rules check, decisions and rehearsal only; the build work and each E-bar record belong to
PLAN-001 to PLAN-010 (E1: PLAN-003/004, E2: 005, E3: 006, E4: 007, E5: 008, E6: 009).

## 2. Starting point

- 2026-10-20: scaffold, SPEC-001 and these plans only; nothing implemented. Last
  scaffold-only commit: `c279885`.
- Pre-written project code may be barred at the event (SPEC-001 §3.1); pre-event code is for
  learning and de-risking. The official rules have not been read yet `[assumed]`.
- Event start time on 2026-10-23 is not known `[assumed]`; "hour N" counts from it.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | Pre-event setup by 2026-10-21: Reddit app requested and other keys in `.env` (PLAN-002 change 1); `.venv` built (PLAN-001 §4); both embedding models pre-downloaded and loading with `HF_HUB_OFFLINE=1` (PLAN-004 §4 step 1); Node.js installed (PLAN-010) | see those plans | — |
| 2 | Throwaway pass 2026-10-21 to 2026-10-22 on a small Reddit pull: PLAN-001, PLAN-002, PLAN-003, PLAN-004, PLAN-005; PLAN-007 test-first; log pain points in §9 | `prep/pre-event` branch | 1 |
| 3 | Quarantine by 2026-10-22: all pre-event code lives only on branch `prep/pre-event`; `main` keeps scaffold, spec and plans `[assumed mechanism]` | git branches | 2 |
| 4 | Hour 0 rules check: read the official rules on pre-written code, API (application programming interface) keys, public data and the optional FGDN (fine-grained gated decay network) run; write `docs/records/2026-10-23-event-rules-check.md` (quotes or links, verdict: reuse `prep/pre-event` or rebuild from `main`) | `docs/records/` | 3 |
| 5 | Decision record for SPEC-001 §5, one row per question with date and outcome: demo dataset (PLAN-002), React vs Streamlit (PLAN-010), bucket size (PLAN-006), optional FGDN run (PLAN-006), label model (PLAN-008); plus the label provider question raised in PLAN-008 §6 (Anthropic per SPEC-001 vs Gemini in the 2026-10-21 working tree) | `docs/records/2026-10-23-spec-001-decisions.md` | 4 |
| 6 | Event hours 0–36: the timetable in §4 | see §4 | 4 |
| 7 | E1–E6 re-run on the event build by the owning plans; this plan checks each record exists with an event date and commit hash (naming per PLAN-001 §3) | `docs/records/*-eval-e*.md` | 6 |
| 8 | Pitch deck, failure-mode screenshots (a `PARTIAL` card, a `REJECTED` card, the `FALLBACK` footer), two timed offline rehearsals | outside repo; rehearsal times in §9 | 6 |
| 9 | Demo-delivered record: dataset, time used, what failed live | `docs/records/2026-10-25-demo-delivered.md` | 8 |

## 4. Sequence

Pre-event: changes 1–3 in order; close the SPEC-001 §5 questions that can be closed early.

Event timetable (hour 0 = event start, 2026-10-23):

| Hours | Work | Plans | Checkpoint |
|---|---|---|---|
| 0–2 | Confirm rules (change 4); pick dataset(s); pull into cache; team split | PLAN-002, PLAN-011 | raw JSONL (JSON Lines) on disk; rules record written |
| 2–6 | Contracts; ingest + dedupe + segment + embed + kNN (k-nearest-neighbour) graph | PLAN-001, 003, 004 | block count and dupe rate in `ingest_stats.json` / `embed_stats.json` |
| 6–10 | Clustering rounds + hierarchy; eyeball clusters | PLAN-005 | ≥ 10 sensible themes |
| 10–14 | Temporal buckets + gated memory + emerging score; synthetic trainer | PLAN-006 | E3 table; emerging list looks right |
| 14–18 | Verifier + labelling + retry loop | PLAN-007, 008 | ≥ 80% `VERIFIED` (E5) |
| 18–24 | FastAPI + `run.json`; React cards; sparklines | PLAN-009, 010 | demo works offline |
| 22 | Frontend go/no-go: React or Streamlit fallback | PLAN-010 | decision record written |
| 24–28 | `/ask` dynamic report; trust hover; drill-down | PLAN-010 | rehearsed questions cached |
| 28–32 | Polish, screenshots, pitch deck, rehearsal (change 8) | — | 3-minute demo under time |
| 32–36 | Buffer; sleep | — | |

If a stage overruns its block, cut in this order: optional FGDN run, reviews tab, live `/ask`
(keep cached answers), drill-down.

GitNexus impact check: per the individual plans.

## 5. Verification

- `ls docs/records/` shows `2026-10-23-event-rules-check.md` dated before any `prep/pre-event`
  code is merged, `2026-10-23-spec-001-decisions.md`, and six `*-eval-e1…e6-*.md` records, each
  with an event date and a commit hash that exists on the event branch (`git cat-file -t <hash>`
  prints `commit`).
- Two timed rehearsals of the SPEC-001 §2.1 demo under 3 minutes with Wi-Fi off and
  `HF_HUB_OFFLINE=1`; times in §9.
- Fallback signals during rehearsal: the UI (user interface) footer (React vs Streamlit, `meta.fallbacks`) and
  `/ask` `source` are read aloud in the rehearsal notes, so a fallback in use is known before
  the judges see it.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Rules forbid pre-written code | rule | Rebuild from scratch | Pre-event code quarantined (change 3); the plans make the rebuild fast |
| A stage overruns its hour block | schedule | Late demo | Cut order in §4 |
| Five open questions in SPEC-001 §5 | open question | Rework | Change 5 record; each has a needed-by date; owner Hao Guo |
| Venue Wi-Fi unreliable | environment | Pulls or API calls fail | Raw, embedding and label caches built before the demo; offline rehearsal |

## 7. Deferred follow-ups

- Anything after 2026-10-25 (productisation, more sources) needs a new spec or plan.

## 8. Definition of done

- [ ] `docs/records/2026-10-23-event-rules-check.md` and `docs/records/2026-10-23-spec-001-decisions.md` exist.
- [ ] E1–E6 records exist with event dates and valid commit hashes.
- [ ] Two offline rehearsals under 3 minutes logged in §9.
- [ ] `docs/records/2026-10-25-demo-delivered.md` exists.
- [ ] PLAN-001 to PLAN-010 each moved to COMPLETED or CANCELLED (with a reason) via `/docs-plans status`.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
