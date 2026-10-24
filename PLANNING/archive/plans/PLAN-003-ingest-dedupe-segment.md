---
id: PLAN-003
type: plan
title: Cached raw items become deduplicated, segmented evidence records
status: COMPLETED
created: 2026-10-20
updated: 2026-10-21
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: none
evidence: commits 88d39a4, e2ea228
archived: 2026-10-21
---

# PLAN-003 — Cached raw items become deduplicated, segmented evidence records

> Status: COMPLETED 2026-10-21 and archived (LIVE from 2026-10-20, approved by Hao Guo). Implements [SPEC-001](../../specs/SPEC-001-attributable-theme-tracker.md) S1 steps 1, 2 and 4, S2, and populates D1/D2 (types from PLAN-001); evaluation bar E1, exact-duplicate and re-ingest half (the paraphrase half is PLAN-004). Direction linkage n/a. See [../index.md](../../index.md).

## 1. Objective

`python -m unwrapathon.ingest --dataset <slug> --raw <glob>` turns cached `RawItem`s into
`EvidenceRecord`s with deterministic ids, both `content` (normalised) and `content_raw`
(original), exact duplicates dropped but logged with a `duplicate_of` pointer, records under 20
characters dropped, and every record split into `Block`s whose offsets point back into
`content`. Re-running it on the same cache adds zero records. Near-duplicate detection (S1
step 3) needs embeddings and is in PLAN-004.

## 2. Starting point

- Contracts, `Settings`, `paths`, `io` and `log` from PLAN-001; raw JSONL (JSON Lines) from PLAN-002. Tests
  use a hand-written fixture instead of a real pull.
- NFC is Unicode Normalization Form C.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | `normalise(text: str) -> str`: NFC; strip zero-width characters (U+200B, U+200C, U+200D, U+2060, U+FEFF); `\r\n`/`\r` → `\n`; runs of spaces/tabs → one space; a blank-line run (2+ newlines) → exactly `\n\n`; a single newline → one space; strip both ends; case and punctuation kept `[assumed: paragraph breaks survive so S2 can split on them]` | `src/unwrapathon/ingest/normalise.py` | PLAN-001 |
| 2 | `record_id_for(source_type, external_id) -> str` = `uuid5(NS, f"{source_type}:{external_id}")` with a fixed project namespace `NS` `[assumed: deterministic UUID (universally unique identifier) so re-ingest and theme ids are stable]` | `src/unwrapathon/ingest/ingest.py` | PLAN-001 |
| 3 | `ingest(raw_items, existing: Iterable[EvidenceRecord] = ()) -> IngestResult(records, duplicates, stats)`: process items sorted by `(source_timestamp, external_id)`; `content_hash = sha256(content)` hex; drop `len(content) < 20`; first occurrence of a hash wins, later ones go to `duplicates` as `{external_id, source_uri, content_hash, duplicate_of: record_id}`; an item whose `record_id` already exists is skipped and logged; `provenance` from `metadata.adapter_version`, `metadata.fetched_at`, `external_id`, adapter = `source_type`; `timestamp_ingested = time.time()`. Comment: `# Idea borrowed from UT-DOM src/knowledge/egks/ingestion.py:87–109 (sha256 content hash + duplicate check).` | `src/unwrapathon/ingest/ingest.py` | 1, 2 |
| 4 | `segment(record) -> list[Block]`: `len(content) ≤ 280` → one block over the whole content. Else cut `content` into sentence spans (regex split after `.`, `!`, `?` followed by whitespace; `\n\n` is always a span boundary), then pack spans greedily into blocks of at most 300 characters, starting a new block at a paragraph break only once the current block has ≥ 40 characters; a span over 300 characters is cut at the last space before 300 `[assumed]`. `block_id = f"{record_id}:{ordinal}"` `[assumed]`; `text = content[char_start:char_end]`; `theme_id = None` | `src/unwrapathon/ingest/segment.py` | PLAN-001 |
| 5 | Distribution log: blocks-per-record histogram (1, 2, …, 6, >6) and block-length min/median/max | `src/unwrapathon/ingest/segment.py` | 4 |
| 6 | Stage `run_stage(dataset, settings, raw_globs)`: expands globs in Python (PowerShell does not), reads existing `records.jsonl` if present, writes `dataset.json` (`dataset`, `source_type`, `raw_files`, `created_at`), `records.jsonl` (records with nested blocks, sorted by `(timestamp_source, record_id)`), `duplicates.jsonl`, `ingest_stats.json` (`raw_items`, `too_short`, `exact_duplicates`, `skipped_existing`, `new_records`, `records`, `blocks`, `dupe_rate`, histogram) under `data/processed/<dataset>/` | `src/unwrapathon/ingest/stage.py`, `src/unwrapathon/ingest/__main__.py` | 3–5 |
| 7 | Fixture: about 12 hand-written `RawItem`s — one exact duplicate pair, one whitespace-only variant of a third item (normalises to the same `content`), one 15-character item, one ~1,200-character multi-paragraph post, one item with zero-width characters and curly quotes, and a one-word paraphrase pair reused by PLAN-004 | `tests/fixtures/raw_sample.jsonl` | PLAN-001 |
| 8 | Tests | `tests/test_normalise.py`, `tests/test_ingest.py`, `tests/test_segment.py` | 1–7 |

A dataset holds one `source_type` `[assumed]`; `dataset.json.source_type` is what PLAN-006
(bucket size) and PLAN-009 (source reliability) read.

## 4. Sequence

1. Change 7, then change 1 + `tests/test_normalise.py`; commit.
2. Changes 2–3 + `tests/test_ingest.py`; commit.
3. Changes 4–5 + `tests/test_segment.py`; commit.
4. Change 6; run `.venv/Scripts/python -m unwrapathon.ingest --dataset <slug> --raw "data/raw/app_store/*.jsonl"`
   on the real cache; copy `records`, `blocks`, `dupe_rate` and the histogram into §9.

GitNexus impact check: not needed — new files only.

## 5. Verification

- `.venv/Scripts/python -m pytest tests/test_normalise.py tests/test_ingest.py tests/test_segment.py`:
  - `test_nfc`, `test_zero_width_stripped`, `test_paragraph_breaks_kept`, `test_case_and_punctuation_kept`.
  - `test_exact_duplicate_dropped_with_pointer` (E1): the planted pair and the whitespace variant each leave one record and one `duplicates.jsonl` row whose `duplicate_of` is the kept record.
  - `test_reingest_adds_zero` (E1): running the stage twice on the fixture reports `new_records == 0` the second time and leaves `records.jsonl` byte-identical.
  - `test_record_ids_deterministic`, `test_min_length_drop`, `test_content_raw_unchanged` (equals `RawItem.text` exactly).
  - `test_offsets_round_trip`: `record.content[b.char_start:b.char_end] == b.text` for every block of the long post.
  - `test_block_bounds`: records ≤ 280 characters have one block; other blocks are ≤ 300 characters.
  - `test_ingestion_citation_comment`: `ingest.py` contains the `UT-DOM src/knowledge/egks/ingestion.py:87–109` comment.
- Real data: the `ingest_stats.json` histogram (S2 target 1–6 blocks per record) is copied into
  §9; if the `>6` bucket is large, read five such records and adjust the splitter (§6).
- Fallback signal: this stage has no fallback path; every dropped item is counted
  in `ingest_stats.json`, and the stage asserts
  `raw_items == new_records + too_short + exact_duplicates + skipped_existing`, so silent loss cannot hide.
- E1 is recorded jointly with PLAN-004 in `docs/records/YYYY-MM-DD-eval-e1-dedupe.md` (PLAN-001 records convention).

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Sentence splitter quality on review text (missing punctuation, emoji, all caps) | technical | Odd block sizes | Simple regex first; adjust only if the distribution log looks wrong |
| Many Google Play reviews are one-liners ("great app") | data | High `too_short` share, thin themes | `too_short` is logged in `ingest_stats.json`; pull a longer window or a busier app if the share is high |
| Offsets drift after normalisation | technical | Quotes cannot be shown in context | Offsets are into `content`; the verifier (PLAN-007) matches `content_raw` |
| S1 step 1 "collapse whitespace" vs S2 "split on paragraph breaks" | spec ambiguity | Collapsing every newline removes paragraph breaks | Change 1 keeps `\n\n` `[assumed]`; flag for SPEC-001 S1 wording |
| D1 says `record_id` is a generated UUID | spec gap | Random ids break E1 re-ingest and E2 stability | UUID5 from `(source_type, external_id)` `[assumed]` |

## 7. Deferred follow-ups

- Language detection / non-English filtering — not in SPEC-001.

## 8. Definition of done

- [x] The three test files pass, including `test_exact_duplicate_dropped_with_pointer` and `test_reingest_adds_zero`.
- [x] `data/processed/<primary dataset>/records.jsonl`, `duplicates.jsonl`, `dataset.json` and `ingest_stats.json` exist; counts copied into §9.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
| 2026-10-21 | Changes 1–8 | Implemented by gpt-6.1-sol in two passes after an Opus review (CHANGES REQUIRED, then PASS on re-review). Additions beyond §3, `[assumed]`: `--window-days N` (keeps items within N days of the newest raw item, counted as `outside_window`, recorded in `dataset.json`; a different window on an existing dataset raises); repeated `(source_type, external_id)` across overlapping raw files dropped before ingest and counted as `repeated_external_id`; the accounting identity raises `RuntimeError` instead of `assert`; whitespace collapse covers all non-newline whitespace (`[^\S\n]+`); a short last block merges into the previous one when it fits; hard cuts never leave a block shorter than 40 characters at the start (orchestrator fix). One commit for the plan (owner's choice) | commit 88d39a4; 64 tests pass |
| 2026-10-21 | §4 step 4, primary dataset `spotify_90d` | `python -m unwrapathon.ingest --dataset spotify_90d --raw "data/raw/app_store/*.jsonl"` on the 2026-10-21 Spotify pull: raw_items 63,596; too_short 24,660 (38.8%: short reviews); exact_duplicates 308 (dupe_rate 0.48%); records 38,628; blocks 42,578; blocks per record 1: 34,961, 2: 3,384, 3: 283, >3: 0 (inside the S2 1–6 target); block length median 74, max 300. 329 blocks (0.8%) are under 40 characters, all tails of 301–306-character reviews that cannot merge without exceeding 300 | `data/processed/spotify_90d/ingest_stats.json` (2.1 s) |
| 2026-10-21 | Re-ingest (E1 half) | Second identical run: `new_records = 0`, `skipped_existing = 38,628` | same file |
| 2026-10-21 | E6 dataset `spotify_6w` | `--window-days 42`: records 18,106, blocks 19,923 (≈ the 20k-block E6 target); outside_window 33,101 | `data/processed/spotify_6w/ingest_stats.json` |
