---
id: PLAN-003
type: plan
title: Cached raw items become deduplicated, segmented evidence records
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

# PLAN-003 — Cached raw items become deduplicated, segmented evidence records

> Status: LIVE since 2026-10-20 (approved by Hao Guo). Implements [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md) S1 steps 1, 2, 4 and S2; evaluation bar E1 (exact-duplicate half). Direction linkage n/a. See [../index.md](../index.md).

## 1. Objective

Running ingest over `data/raw/` yields `EvidenceRecord`s with both `content` (normalised)
and `content_raw`, exact duplicates removed with a `duplicate_of` pointer, short records
dropped, and every record split into 1–6 `Block`s whose character offsets point back into
`content`. Near-duplicate detection (S1 step 3) needs embeddings and is in PLAN-004.

## 2. Starting point

- Contracts from PLAN-001 and cached JSONL from PLAN-002 `[assumed]`; tests can use a
  hand-written fixture JSONL instead of a real pull.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | `normalise(text)`: NFC (Unicode Normalization Form C), collapse whitespace, strip zero-width characters, keep case and punctuation | `src/unwrapathon/ingest/normalise.py` | PLAN-001 |
| 2 | `ingest(raw_items) -> records`: sha256 `content_hash`, exact dedupe with `duplicate_of`, drop < 20 characters, `provenance`, `timestamp_ingested`. Comment citing UT-DOM `src/knowledge/egks/ingestion.py:87–109` (idea only) | `src/unwrapathon/ingest/ingest.py` | 1 |
| 3 | `segment(record) -> list[Block]`: ≤ 280 characters → one block; else paragraph, then sentence split, merge to 40–300 characters; keep `char_start/char_end` | `src/unwrapathon/ingest/segment.py` | PLAN-001 |
| 4 | Log blocks-per-record distribution | `src/unwrapathon/ingest/segment.py` | 3 |
| 5 | Persist records + blocks to `data/processed/<dataset>/records.jsonl` | `src/unwrapathon/ingest/ingest.py` | 2, 3 |
| 6 | Tests | `tests/test_normalise.py`, `tests/test_ingest.py`, `tests/test_segment.py` | 1–5 |

## 4. Sequence

1. Changes 1 + tests; commit.
2. Change 2 + tests; commit.
3. Changes 3–4 + tests; commit.
4. Change 5; run on the real cache; note block count and duplicate rate in the §9 log.

GitNexus impact check: not needed — new files only.

## 5. Verification

- Re-ingesting the same cache produces zero new records (E1).
- A planted exact duplicate is dropped and counted via `duplicate_of` (E1).
- `content[b.char_start:b.char_end] == b.text` for every block in a fixture of long posts.
- Normalisation never changes `content_raw`.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Sentence splitter quality on Reddit text | technical | Odd block sizes | Simple regex splitter first; adjust only if the distribution log looks wrong |
| Offsets drift after normalisation | technical | Quotes cannot be shown in context | Offsets are into `content`; the verifier (PLAN-007) matches `content_raw` |

## 7. Deferred follow-ups

- Language detection / non-English filtering — not in SPEC-001.

## 8. Definition of done

- [ ] Ingest + segment run on the cached primary dataset and write `records.jsonl`.
- [ ] Exact-dedupe and re-ingest checks of E1 pass in tests.
- [ ] Block offset invariant tested.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
