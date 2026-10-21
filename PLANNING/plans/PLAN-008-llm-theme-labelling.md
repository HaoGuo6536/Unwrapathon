---
id: PLAN-008
type: plan
title: Themes get LLM labels that pass verification after one retry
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

# PLAN-008 — Themes get LLM labels that pass verification after one retry

> Status: LIVE since 2026-10-20 (approved by Hao Guo). Implements [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md) S7, D4 and the S8 retry loop; evaluation bar E5. Direction linkage n/a. See [../index.md](../index.md).

## 1. Objective

Every strong theme is labelled by an LLM (large language model) through the Anthropic SDK
with a structured `ThemeLabel` (label, summary, 3–5 verbatim citations), each label is run
through the PLAN-007 verifier, failures trigger exactly one retry with the failure list, both
attempts are stored, and ≥ 80% of 20 real themes end `VERIFIED`.

## 2. Starting point

- Themes from PLAN-005 and the verifier from PLAN-007 `[assumed]`.
- `anthropic` is in `pyproject.toml`; API key from PLAN-002 change 1 `[assumed]`.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | Prompt builder: top-25 member records by centroid proximity (~6k tokens), each prefixed by `record_id`, bucket histogram, parent label; copy-exactly rules (one record, ≥ 25 characters, never paraphrase) | `src/unwrapathon/label/prompt.py` | PLAN-005 |
| 2 | Client: `claude-opus-5-5` default, `claude-haiku-5-5` option; adaptive thinking; explicit `output_config.effort = "medium"`; structured output via `output_config.format` from the D4 schema; `fallbacks: "default"` with the server-side-fallback beta header; no forced `tool_choice` | `src/unwrapathon/label/client.py` | PLAN-001 |
| 3 | Prompt caching: static system prompt + schema first with `cache_control`; theme content after the breakpoint | `src/unwrapathon/label/client.py` | 2 |
| 4 | Concurrency: semaphore of 4–8 over all themes | `src/unwrapathon/label/run.py` | 2 |
| 5 | Verify-retry loop: call PLAN-007 `verify`; on PARTIAL/REJECTED retry once with the failure list appended; store both attempts | `src/unwrapathon/label/run.py` | 4, PLAN-007 |
| 6 | Optional: API `citations` document blocks as a quoting aid (never sets the badge) | `src/unwrapathon/label/client.py` | 2 |
| 7 | Tests with a stubbed client (no network): schema parsing, retry fires once, both attempts stored | `tests/test_label.py` | 1–5 |

## 4. Sequence

1. Read the `claude-api` skill before writing change 2 (model ids, effort, structured
   outputs, fallback header); do not work from memory.
2. Changes 1–3; label 3 themes by hand-run script; inspect; commit.
3. Changes 4–5 + 7; commit.
4. Run on 20 real themes; record the E5 rate per model in §9 (resolves SPEC-001 §5 label-model question).
5. Change 6 only if E5 < 80%.

GitNexus impact check: not needed — new files only.

## 5. Verification

- E5: ≥ 80% of 20 real themes `VERIFIED` after one retry.
- Stub tests prove the retry is called at most once and the badge comes only from `verify`.
- Fallback signal: log when the server-side fallback model answered instead of the requested
  model, and when a theme is REJECTED twice; neither may be silently dropped.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Model paraphrases instead of quoting | model | Low E5 | Explicit copy rule, retry, optional API citations |
| Cost / latency on Opus | budget | Slow runs | Haiku for bulk, Opus for the final 20 (SPEC-001 §5) |
| Refusal on one theme kills batch | API | Missing cards | `fallbacks: "default"`; per-theme error capture |

## 7. Deferred follow-ups

- Message Batches API for overnight multi-dataset runs (half cost) — not needed for the demo.

## 8. Definition of done

- [ ] Every strong theme on the primary dataset has a stored label and `VerificationResult`.
- [ ] E5 measured and ≥ 80%, recorded in `docs/records/`.
- [ ] Stub tests pass with no network access.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
