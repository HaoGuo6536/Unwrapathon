# Fast builds: timing before and after PLAN-020 (CPU stages)

- **Date:** 2026-10-24
- **Plan:** [PLAN-020](../../PLANNING/plans/PLAN-020-fast-builds.md), bar V3
- **Machine:** Intel Core Ultra 7 155H laptop (16 cores, 22 threads), Windows 11, Python 3.13.2,
  torch 2.14.1 (CPU). This is slower than the owner's desktop: the same 90-day Silksong embed
  took 60 s there before PLAN-020 and 266 s here.
- **Data:** Hollow Knight: Silksong, Steam 1030300, English, 90 days: 4,565 raw reviews,
  2,993 records, 5,885 blocks (`data/raw/steam/1030300/2026-10-24.jsonl`, local).
- **Not measured:** the model stages (label, purity, group, rehearsal). They need an
  `OPENAI_API_KEY`; this run was offline, so they made no calls.

## Results

| Measure | Before | After | How |
|---|---:|---:|---|
| Pull, newest 30 days (1,306 reviews) | 17.7 s | 5.9 s | Four parallel date sub-windows (Steam honours `date_range_start/end` with the Recent filter) |
| Pull, 90 days (4,565 reviews) | about 70 s | not re-measured | 1 s sleep per page of 100, one stream |
| Import torch and sentence-transformers | 12.5–13.6 s | 0 s in the build | Warm worker, before the build is requested |
| Import UMAP and HDBSCAN | 8–15 s | 0 s in the build | Warm worker |
| Embed, 6,508 new vectors (empty cache) | 266 s (about 26/s) | 80.7 s (105/s) | Batches of 16 in (length, text) order |
| Themes | 35.3 s | 7.9 s | Imports and UMAP compilation moved to the warm-up |
| Ingest through Unwrapped, after the build starts | about 307 s (ingest to temporal only) | 101 s (all stages, offline) | All of the above |
| Worker warm-up (before any build) | — | 29.3 s | Hidden while the user searches |

## Embedding options measured (960 real blocks, mean 235 characters)

| Setup | Texts/s |
|---|---:|
| One text at a time, 16 threads (before) | 54.8 |
| Batch 8 / 16 / 32, 16 threads | 81.5 / **92.0** / 77.0 |
| Batch 16, 8 threads | 58.1 |
| 4 processes × 4 threads, batch 8 | 111.5 (plus about 13 s to start the workers) |

Thread count alone changes vectors: one text at a time with 1, 2, 4 or 8 threads differed from
16 threads in 43–54 of 600 rows after the 1e-4 rounding. So one-text-at-a-time encoding was only
byte-reproducible on the same machine and thread count; batching (D4) gives that up for new
texts only, and cached rows are reused unchanged.
