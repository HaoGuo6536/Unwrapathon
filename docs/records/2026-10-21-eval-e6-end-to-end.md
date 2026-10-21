# E6 — offline pipeline to first cards (2026-10-21)

- **Bar (SPEC-001 §2.6 E6):** a cold start from cache reaches cards in ≤ 60 s for 20k blocks
  on a laptop CPU. PLAN-009 §6 reads "from cache" as: a fresh process, with the raw, embedding
  and label caches present and models loaded from disk.
- **Result: PASS.** `spotify_6w` (19,923 blocks, the dataset closest to 20k) reached its first
  `GET /themes` 200 in **36.6–37.4 s** over three runs. `spotify_90d` (42,578 blocks, 2.1× the bar's size)
  took 54.9 s and 55.3 s.
- **Two caveats:**
  - **Hardware.** The machine is a desktop AMD Ryzen 9 9950X3D (16 cores, 32 threads), not a
    laptop. Round 0 dominates (UMAP, single-threaded because it is seeded), so a slower
    single-core laptop could take roughly 1.5–2× as long.
  - **Owner's view.** The owner said on 2026-10-21 that slower is acceptable and the 60 s bar
    is stricter than needed.
- **Command:** `.venv/Scripts/python scripts/measure_e6.py --dataset <slug> --raw
  data/raw/app_store/2026-10-21.jsonl --port <free port>`. The script runs
  `scripts/run_pipeline.py --offline` in a fresh subprocess, then `scripts/serve.py`, and stops
  the clock at the first HTTP 200 from `/themes`.
- **Commit:** `e3921ba`, with only documentation uncommitted. The pipeline code dates from
  `52dfb0e`. `serve.py` is PLAN-010's version, which builds the live client and loads the
  question model in the background. The earlier rows ran on the same code before it was
  committed.
- **Environment:** Python 3.13.7 (`.venv`), umap-learn 0.5.12, hdbscan 0.8.44,
  bge-small-en-v1.5 from the local Hugging Face cache, Windows 11.

## Timings (seconds)

| Dataset | Blocks | Ingest | Embed | Themes | Temporal | Label | Report | Other | **Total** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `spotify_6w` | 19,923 | 1.5 | 2.6 | 26.0 | 0.4 | 2.3 | 0.7 | 3.9 | **37.4** |
| `spotify_6w` | 19,923 | 1.3 | 2.6 | 25.6 | 0.4 | 2.2 | 0.7 | 3.8 | **36.6** |
| `spotify_6w` at `e3921ba` | 19,923 | 1.3 | 2.5 | 26.1 | 0.3 | 2.1 | 0.6 | 3.8 | **36.7** |
| `spotify_90d` | 42,578 | 2.5 | 7.4 | 36.4 | 0.8 | 2.4 | 1.2 | 4.2 | **54.9** |
| `spotify_90d` | 42,578 | 2.5 | 7.3 | 35.9 | 1.1 | 2.8 | 1.4 | 4.3 | **55.3** |

- "Other" is process start-up, imports, server start-up and the polling interval.
- All four runs labelled every card from the response cache: 35/35 and 32/32 `VERIFIED`, with
  0 API calls.
- **Runs not counted:**
  - An earlier `spotify_90d` run took 60.1 s (round 0 alone 40.0 s) while a review agent was
    using the CPU.
  - The first `spotify_6w` run (37.8 s) had no cached labels, so all 35 cards came out
    unlabelled. The 6w themes were then labelled live once with `gemini-3.8-flash`: 35/35
    `VERIFIED` on the first attempt, 0 retries, 50.9 s. This repeats E5 on a second dataset.
- The timer covers ingest re-reading the raw file, so "from cache" here means nothing is
  fetched from the network. Ingest skips every existing record.

## Empty embedding cache (recorded per PLAN-009 §6)

`spotify_6w` in a scratch data directory holding the raw, label and gate caches but no
embedding cache gave a **total of 119.7 s**: embed 85.8 s, themes 25.2 s, everything else
under 5 s.

**This run also produced a different theme set**, so every label cache lookup missed and all 33
cards came out unlabelled:

| | Warm run | Cold run |
|---|---|---|
| Top-level themes | 18 | 19 |
| Children | 17 | 14 |
| Noise | 29.5% | 25.3% |
| `themes.jsonl` hash | `7206b3a3…` | `1795144b…` |

- **Cause:** freshly computed embeddings differ from the cached ones by at most 3 × 10⁻⁷
  (cosine ≥ 0.9999997) in 3,852 of 19,923 rows. This is floating-point noise from different
  batch composition. UMAP and HDBSCAN amplify it into different clusters.
- **What this means:**
  - Themes and theme ids are reproducible only from the same embedding bytes. PLAN-005's
    determinism checks all re-read the same cache.
  - The event demo has to keep its embedding cache. A run on another machine, or after the
    cache is cleared, gets new themes and needs fresh labels, which means live calls.
- **Follow-up:** before clustering, quantise the embeddings (for example, round to 1e-5 or cast
  through float16) so that noise below that scale cannot change round 0, and add a test that
  perturbs the embeddings by 1e-7. This belongs with PLAN-004/005.

## Offline serve check (PLAN-009 §8)

`scripts/serve.py --dataset spotify_90d --offline` (no client and no question model) served
every route on 127.0.0.1:

| Request | Result |
|---|---|
| `GET /themes` | 200: `meta`, plus 20 top-level themes |
| `GET /themes/{id}` | 200: full theme, label `VERIFIED`, one attempt |
| `GET /emerging` | 200: empty list, since no theme is Emerging in the latest bucket |
| `GET /emerging?all=true` | 200: all 20 top-level themes, ranked by score |
| `GET /records/{id}` | 200 |
| `POST /ask` with a rehearsed question | 200, `source = "cache"`, `VERIFIED` |
| `POST /ask` with any other question | 503: "live questions need the network; try a rehearsed question" |

The network was not physically disabled. Request-time file and socket use is forbidden by
`tests/test_api.py::test_api_does_no_io_after_start` and
`tests/test_ask.py::test_ask_cache_hit_needs_no_io`.
