# E1 — exact and paraphrase deduplication (2026-10-21)

- **Bar (SPEC-001 §2.6 E1):** planted exact and paraphrase duplicates are both caught;
  re-ingest adds 0.
- **Result: PASS.** The planted exact pair and its whitespace variant each leave one record and
  one `duplicates.jsonl` pointer. The planted one-word paraphrase is marked
  `near_duplicate_of` the earlier record and drops out of counts while staying in
  `records.jsonl`. Re-ingest adds 0 records and a second embed run encodes 0 vectors, on the
  fixture and on the real Spotify data.
- **Commits:** `88d39a4` (PLAN-003 ingest and exact dedupe), `9bc8308` (PLAN-004 embeddings and
  near-duplicates).
- **Command:** `HF_HUB_OFFLINE=1 .venv/Scripts/python -m pytest -q -m "slow or not slow" tests/
  -k "exact_duplicate_dropped_with_pointer or reingest_adds_zero or paraphrase_marked or
  near_duplicate_counted_out or second_run_zero_encodes"`: 5 passed.
- **Environment:** Python 3.13.7 (`.venv`), `BAAI/bge-small-en-v1.5` from the local Hugging Face
  cache, Windows 11, AMD Ryzen 9 9950X3D 16-Core Processor.

| Test | Half of E1 | Result |
|---|---|---|
| `tests/test_ingest.py::test_exact_duplicate_dropped_with_pointer` | exact | pass |
| `tests/test_ingest.py::test_reingest_adds_zero` (`records.jsonl` byte-identical) | re-ingest | pass |
| `tests/test_near_dupe.py::test_paraphrase_marked` (slow, real model; cosine 0.9746 ≥ 0.97) | paraphrase | pass |
| `tests/test_near_dupe.py::test_near_duplicate_counted_out` | paraphrase | pass |
| `tests/test_embed_cache.py::test_second_run_zero_encodes` | re-run | pass |

## Real data (Spotify Google Play, `com.spotify.music`)

| Dataset | Raw items | Records | Exact duplicates dropped | Near-duplicates marked | Re-ingest new records | Re-embed new vectors |
|---|---:|---:|---:|---:|---:|---:|
| `spotify_90d` | 63,596 | 38,628 | 308 (0.48%) | 1,544 (4.0%) | 0 | 0 |
| `spotify_6w` (`--window-days 42`) | 63,596 | 18,106 | 86 (0.28%) | 564 (3.1%) | — | 0 |

24,660 raw items in `spotify_90d` were below the minimum length and dropped before dedupe
(PLAN-003). The first `spotify_90d` embed run encoded 46,231 unique texts at 337 blocks/s while
other agents were loading the CPU. That throughput is not a clean measurement; E6 re-measures
it on an idle machine.

## What the near-duplicate pass actually catches

A seeded sample of 12 marked pairs plus 5 long ones from `spotify_90d`:

- **Mostly right:** case and punctuation variants ("this is the best app" / "This is the best
  app"; 97 pairs differ only that way), one-word edits ("plss give me a free premium" / "plss
  give me free premium"), and repeated-word spam in different case.
- **Debatable:** many long, templated praise reviews ("Spotify is a great music streaming app
  with a huge selection…") cross 0.97 against each other. They read as near-identical
  generated text, so dropping them from counts is defensible, but they come from different
  authors.
- **Wrong:** non-Latin text. bge-small is an English model, and unrelated Kannada, Hindi and
  math-alphanumeric reviews can land above 0.97. Non-Latin records are 0.6% of the dataset but
  2.8% of near-duplicate pairs (43 of 1,544). One sampled Hindi pair says "hasn't worked well for
  days" against "too many ads".
- 81% of near-duplicates are under 40 characters, where short generic praise collapses together.

## Open points, not changed here

- The 0.97 threshold sits close to the planted paraphrase (0.9746). A slightly looser
  paraphrase would be missed, and a slightly higher threshold would miss this one.
- Non-Latin false positives inflate the near-duplicate rate a little and undercount those
  reviews. A cheap fix would skip near-duplicate marking when either text is mostly
  non-Latin, or use a multilingual model for those records. Flagged for SPEC-001 S3.
