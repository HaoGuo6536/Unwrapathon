---
id: PLAN-007
type: plan
title: A pure-function verifier catches every bad citation
status: COMPLETED
created: 2026-10-20
updated: 2026-10-21
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: none
evidence: commits 60bd037, a7bca2f; docs/records/2026-10-21-eval-e4-verifier.md
archived: 2026-10-21
---

# PLAN-007 — A pure-function verifier catches every bad citation

> Status: COMPLETED 2026-10-21 and archived (LIVE from 2026-10-20, approved by Hao Guo). Implements [SPEC-001](../../specs/SPEC-001-attributable-theme-tracker.md) S8 checks and verdict (the retry loop is PLAN-008, the UI (user interface) rule PLAN-010) and populates D5 (type from PLAN-001); evaluation bar E4. Direction linkage n/a. See [../index.md](../../index.md).

## 1. Objective

`verify(label, member_record_ids, raw_texts) -> VerificationResult` is a model-free, network-free
pure function of about 40 lines. It rejects unparseable or unknown ids, ids outside the theme,
quotes under 25 characters and non-verbatim quotes, returns `VERIFIED` / `PARTIAL` /
`REJECTED`, and passes an adversarial test set at 100% both ways (E4). It is the only code
allowed to decide the ✓ badge, and PLAN-008 (labels) and PLAN-010 (`/ask` answers) both call it.

## 2. Starting point

- `ThemeLabel`, `Citation`, `VerificationResult`, `Verdict`, `FailureReason`,
  `CitationFailure` from PLAN-001. Record ids are UUID (universally unique identifier) strings
  (PLAN-003 makes them deterministic UUID5).
- Depends on nothing else, so it is built right after PLAN-001, in parallel with PLAN-002 to PLAN-006.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | `match_normalise(s: str) -> str`, applied to both quote and record: NFC (Unicode Normalization Form C); curly quotes/apostrophes U+2018, U+2019, U+201A, U+201B → `'` and U+201C, U+201D, U+201E, U+201F → `"` `[assumed exact code-point list]`; every run of whitespace (`re` `\s+`, which includes non-breaking space) → one space. Nothing else: no case folding, stemming, trimming or fuzzy match | `src/unwrapathon/verify/matching.py` | — |
| 2 | `verify(label: ThemeLabel, member_record_ids: Collection[str], raw_texts: Mapping[str, str]) -> VerificationResult` where `raw_texts` maps `record_id → content_raw` for **every** record in the dataset (so an id outside the theme is told apart from an unknown one). Per citation, first failing check wins, in this order: `uuid.UUID(record_id)` parses and `record_id in raw_texts`, else `ID_UNKNOWN`; `record_id in member_record_ids`, else `ID_NOT_IN_THEME`; `len(match_normalise(quote)) ≥ 25`, else `QUOTE_TOO_SHORT` `[assumed: length measured after normalisation]`; `match_normalise(quote) in match_normalise(raw_texts[record_id])`, else `QUOTE_NOT_VERBATIM` | `src/unwrapathon/verify/verifier.py` | 1, PLAN-001 |
| 3 | Verdict: `VERIFIED` if no failures and `passed ≥ 3`; `PARTIAL` if `passed ≥ 1`; else `REJECTED` (also for zero citations). `checked = len(citations)`; `explanation` like `"3/5 passed; ID_NOT_IN_THEME×1, QUOTE_NOT_VERBATIM×1"` | `src/unwrapathon/verify/verifier.py` | 2 |
| 4 | Convenience `verify_theme(label, theme, records: Mapping[str, EvidenceRecord])` building the two arguments from `Theme.member_record_ids` and `content_raw` | `src/unwrapathon/verify/verifier.py` | 2 |
| 5 | Adversarial fixture: theme A (records a1–a3), theme B (record b1), each a few sentences. **Bad:** paraphrase; one word dropped; case changed; `...` elision; quote from b1 cited as b1 under theme A (`ID_NOT_IN_THEME`); quote from b1 cited as a1 (`QUOTE_NOT_VERBATIM`); end of a1 + start of a2 (spans two records); fabricated but valid UUID (`ID_UNKNOWN`); malformed id `rec-123` (`ID_UNKNOWN`); 24-character verbatim quote (`QUOTE_TOO_SHORT`). **Good:** exact; record has a newline where the quote has a space; doubled spaces; curly apostrophe in record vs straight in quote and the reverse; decomposed vs composed `é`; exactly 25 characters | `tests/fixtures/adversarial_citations.py` | PLAN-001 |
| 6 | Tests | `tests/test_verifier.py` | 1–5 |

## 4. Sequence

1. Change 5 first (test-first) with `tests/test_verifier.py` failing; commit.
2. Changes 1–4; make `tests/test_verifier.py` green; commit.
3. Write `docs/records/YYYY-MM-DD-eval-e4-verifier.md` (cases caught/passed, commit hash).

GitNexus impact check: not needed — new files only.

## 5. Verification

- `.venv/Scripts/python -m pytest tests/test_verifier.py`:
  - `test_e4_bad_caught[<case>]`: each bad case gets exactly its expected `FailureReason` (E4: 100% caught).
  - `test_e4_good_pass[<case>]`: each good case passes (E4: 100% pass).
  - `test_verdict_rules`: 3 good → VERIFIED; 2 good → PARTIAL; 3 good + 1 bad → PARTIAL; all bad → REJECTED; no citations → REJECTED with `checked == 0`.
  - `test_check_order`: a fabricated id with a 10-character quote reports `ID_UNKNOWN`, not `QUOTE_TOO_SHORT`.
  - `test_inputs_not_mutated`.
  - `test_no_model_imports`: an `ast` scan of `src/unwrapathon/verify/` finds no import of `anthropic`, `httpx`, `requests`, `urllib`, `socket`, `sentence_transformers` or `torch`.
- `ast-grep run -l python -p 'import anthropic' src/unwrapathon/verify/` finds nothing (`AGENTS.md` rule).
- UT-DOM `evidence_verifier.py:173–222` keyword/negation heuristics are **not** reproduced (SPEC-001 §4.3).
- Fallback signal: none — there is no fallback path; any change to the three normalisation
  rules is a SPEC-001 change, not a code change.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Unicode edge cases (ellipsis character, zero-width characters inside `content_raw`) | technical | Good quotes rejected | Add fixtures as found; widen only within S8's three rules, else amend SPEC-001 first |
| Quote matches `content_raw` but crosses a block boundary | design | Still valid (record-level citation) | Allowed; spanning two *records* is what is forbidden |
| Identical duplicate citations each count toward `passed ≥ 3` under S8 as written | spec gap | One quote repeated three times would read VERIFIED | Open question for SPEC-001 S8; not changed here (Hao Guo) |

## 7. Deferred follow-ups

- Returning the matched character span so PLAN-010 can highlight it in the source record.

## 8. Definition of done

- [x] `tests/test_verifier.py` passes the full E4 set at 100% both ways.
- [x] `test_no_model_imports` passes and the ast-grep rule finds nothing.
- [x] `docs/records/YYYY-MM-DD-eval-e4-verifier.md` records E4 with commit hash.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
| 2026-10-21 | Changes 1–6 | Implemented by gpt-6.1-sol. Opus review PASS; follow-up fixes: a non-string `record_id` is rejected instead of raising; record A4 added so composed↔decomposed `é` is tested both ways; subprocess import test. One commit for the plan (owner's choice), not test-first and code as two commits | commit 60bd037; 65 tests pass |
| 2026-10-21 | §4 step 3 | E4 PASS: 10/10 bad caught with the exact reason, 11/11 good pass | [docs/records/2026-10-21-eval-e4-verifier.md](../../../docs/records/2026-10-21-eval-e4-verifier.md) |
