---
id: PLAN-007
type: plan
title: A pure-function verifier catches every bad citation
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

# PLAN-007 — A pure-function verifier catches every bad citation

> Status: LIVE since 2026-10-20 (approved by Hao Guo). Implements [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md) S8 and D5; evaluation bar E4. Direction linkage n/a. See [../index.md](../index.md).

## 1. Objective

`verify(label, theme, records) -> VerificationResult` exists as a model-free pure function of
about 40 lines that rejects unknown ids, ids outside the theme, quotes under 25 characters and
non-verbatim quotes, and returns `VERIFIED` / `PARTIAL` / `REJECTED` — passing an adversarial
test set at 100% both ways. It is the only thing allowed to set the ✓ badge.

## 2. Starting point

- `ThemeLabel`, `Theme`, `EvidenceRecord`, `VerificationResult` from PLAN-001 `[assumed]`.
- Depends on nothing else, so it can be built first and in parallel with PLAN-002 to PLAN-006.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | Match normaliser applied to both sides: NFC, collapse whitespace runs to one space, curly quotes/apostrophes → straight. No case folding, stemming or fuzzy match | `src/unwrapathon/verify/normalise.py` | — |
| 2 | Per-citation checks in order: `ID_UNKNOWN`, `ID_NOT_IN_THEME`, `QUOTE_TOO_SHORT`, `QUOTE_NOT_VERBATIM` (against `content_raw`) | `src/unwrapathon/verify/verifier.py` | 1, PLAN-001 |
| 3 | Verdict: VERIFIED if all pass and ≥ 3 passed; PARTIAL if ≥ 1; else REJECTED; `explanation` string | `src/unwrapathon/verify/verifier.py` | 2 |
| 4 | Adversarial fixture set: paraphrase, dropped word, quote from another theme's record, quote spanning two records, fabricated id, too-short quote; plus good quotes with odd whitespace and curly quotes | `tests/fixtures/adversarial_citations.py` | — |
| 5 | Tests | `tests/test_verifier.py` | 1–4 |

## 4. Sequence

1. Change 4 first (test-first); commit.
2. Changes 1–3; make `tests/test_verifier.py` green; commit.

GitNexus impact check: not needed — new files only.

## 5. Verification

- E4: every bad citation in the fixture set gets the expected `FailureReason`; every good one
  passes.
- Grep check: `verify/` imports no model client, network library or `anthropic`.
- Do **not** reproduce UT-DOM `evidence_verifier.py` keyword/negation heuristics (SPEC-001 §4.3).

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Unicode edge cases (non-breaking space, ellipsis character) | technical | Good quotes rejected | Add fixtures as found; only widen normalisation within S8's three rules, else amend SPEC-001 first |
| Quote matches `content_raw` but crosses a block boundary | design | Still valid (record-level citation) | Documented as allowed; spanning two *records* is what is forbidden |

## 7. Deferred follow-ups

- Highlighting the matched span in the UI (needs character offsets returned) — PLAN-010 may want it.

## 8. Definition of done

- [ ] `tests/test_verifier.py` passes the full E4 set at 100%.
- [ ] Verifier has no model or network dependency.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
