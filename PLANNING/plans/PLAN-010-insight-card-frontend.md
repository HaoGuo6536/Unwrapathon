---
id: PLAN-010
type: plan
title: Judges browse verified insight cards and ask questions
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

# PLAN-010 — Judges browse verified insight cards and ask questions

> Status: LIVE since 2026-10-20 (approved by Hao Guo). Implements [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md) S10 frontend and `/ask`, the S8 UI rule, and the §2.1 demo story. Direction linkage n/a. See [../index.md](../index.md).

## 1. Objective

A React + TypeScript (Vite) app shows the ranked insight cards, an Emerging tab, drill-down
to child themes, trust breakdown on hover and a question box backed by `/ask`, with every
verification outcome visible (✓ only on VERIFIED quotes, PARTIAL failures listed, REJECTED
cards greyed with the reason). If the frontend eats more than 4 hours at the event, a
Streamlit fallback replaces it, decided by event hour 22.

## 2. Starting point

- FastAPI read endpoints and `run.json` from PLAN-009 `[assumed]`.
- No `web/` directory yet; SPEC-001 §3.3 says it is added at the event.
- Frontend choice is an open question (SPEC-001 §5).

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | Vite React + TypeScript scaffold, typed API client | `web/` | PLAN-009 |
| 2 | Insight card: label, summary, record count, sparkline of `s_{i,t}`, emerging badge, 3–5 quotes with ✓ and source links | `web/src/components/InsightCard.tsx` | 1 |
| 3 | Verification states per the S8 UI rule; nothing silently dropped | `web/src/components/InsightCard.tsx` | 2 |
| 4 | Trust breakdown hover with formula text and "hand-set weights" label | `web/src/components/TrustHover.tsx` | 2 |
| 5 | Ranked list (softmax readout), Emerging tab (sorted by `e`), child-theme drill-down | `web/src/pages/` | 2 |
| 6 | `/ask` backend: embed question, top-k themes by centroid cosine (+ time window if named), LLM over *verified* evidence only with the S7 quoting rules, run the PLAN-007 verifier, return a card | `src/unwrapathon/report/ask.py`, `src/unwrapathon/report/api.py` | PLAN-007, PLAN-008, PLAN-009 |
| 7 | Question box rendering the `/ask` answer as a card | `web/src/components/AskBox.tsx` | 6 |
| 8 | Streamlit fallback app over the same API | `scripts/streamlit_app.py` | PLAN-009 |

## 4. Sequence

1. Changes 1–3; demo one card end-to-end; commit.
2. Changes 4–5; commit.
3. Change 6 with a stubbed-client test, then 7; commit.
4. At event hour 22: if 1–5 are not working, switch to change 8.

GitNexus impact check: `src/unwrapathon/report/api.py` exists after PLAN-009 — check its
callers before replacing the `/ask` stub. All other files are new.

## 5. Verification

- Manual walk-through of the five-step demo in SPEC-001 §2.1, under 3 minutes.
- Fixture `run.json` containing one VERIFIED, one PARTIAL and one REJECTED theme renders all
  three states correctly.
- `/ask` test: answer citations all come from the verified set; an unverifiable answer is
  shown as such, not hidden.
- Fallback signal: page footer shows "React" or "Streamlit" so it is clear which UI is live.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Frontend eats the schedule | schedule | No demo | Streamlit fallback at hour 22 (change 8) |
| `/ask` stalls on a live model call | demo | Dead air | Pre-run 2–3 demo questions into `run.json`; live call is a bonus |
| React vs Streamlit first | open question | SPEC-001 §5 | Decide 2026-10-23 (Hao Guo) |

## 7. Deferred follow-ups

- Matched-span highlighting inside the source record (needs verifier offsets, PLAN-007 §7).

## 8. Definition of done

- [ ] All five demo steps of SPEC-001 §2.1 work offline (except live `/ask`).
- [ ] All three verification states render per the S8 UI rule.
- [ ] `/ask` answers only from verified evidence and is itself verified.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
