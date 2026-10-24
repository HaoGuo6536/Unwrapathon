# Live runtime: Baldur's Gate 3 and Hollow Knight: Silksong, 30 days

- Date: 2026-10-24.
- Authority: the user requested runtime checks for both games, then clarified that the
  fetch window should be the latest 30 days and the existing timing scripts should be used.
- Code: `bfaf25f` plus the working-tree per-theme relabel overlap documented
  [here](2026-10-24-purity-relabel-overlap.md).
- Machine: AMD64 Family 25 Model 97 Stepping 2, AuthenticAMD; 32 logical CPUs.

## Method

Both runs used the existing `python -u -m unwrapathon.hub.worker` entry point, passing
its normal JSON build arguments through stdin. It warms the worker, then invokes the
existing build and pipeline scripts in-process. No custom benchmark script was used
for these corrected runs. PowerShell's Stopwatch captured process wall time; stage
times came directly from `pipeline_pass_timings.json` and the native console output.

Common build arguments:

```text
--steam <app-id> --days 30 --chunk-days 30 --max-items 10000
--no-serve --ui none --in-process
--rehearse-question <the existing FIXED_QUESTION> --call-cap 400
```

The total window and chunk are both 30 days, so there is no automatic extension to
60 or 90 days. The 10,000-review value is the normal upper bound, not a requested
sample size; neither game reached it. Both strict Steam pulls completed without
`--allow-partial` or a partial-pull fallback.

Each game had its own fresh raw, embedding and model-response caches under
`data/cache/native-runtime-30d-20261024/<game>/data`. Only the existing pinned OpenAI
drift detector weights were copied into each isolated data directory. Caches could
be reused normally within a single build. The games ran sequentially, with live
OpenAI embeddings, labels, purity judgments and the final note-card rehearsal.
Existing user datasets were not rebuilt.

## Results

| Measure | Baldur's Gate 3 | Hollow Knight: Silksong |
|---|---:|---:|
| Steam app ID | 1086940 | 1030300 |
| Requested review window | 30 days | 30 days |
| Reviews fetched | 2,172 | 1,304 |
| Usable evidence records | 1,478 | 844 |
| Text blocks | 2,641 | 1,614 |
| Newly embedded distinct texts | 2,940 | 1,798 |
| Final top-level themes | 31 | 24 |
| Displayed topics | 10 | 10 |
| Theme labels, including children | 36 VERIFIED; 0 PARTIAL/REJECTED | 30 VERIFIED; 0 PARTIAL/REJECTED |
| Worker warm-up, native output | 13.3 s | 13.3 s |
| Process wall time including warm-up | 57.754 s | 55.944 s |
| Approximate build time after warm-up | **44.454 s** | **42.644 s** |
| Exit code | 0 | 0 |

Build time includes review fetching, all pipeline stages, recap and live note-card
generation. It is process wall time minus the worker's reported warm-up; that native
warm-up number has 0.1-second precision. No UI server was launched, so browser loading
and rendering are excluded. These are single-run timings, not a latency distribution
or a before/after measurement of the overlap optimization.

All final theme labels passed mechanical citation checks (E5-style rates 31/31 and
24/24 for top-level themes). This is an attribution result, not a semantic accuracy
measurement. Both note-card rehearsals returned VERIFIED on their first attempt.
Neither run logged a relabel-overlap fallback.

## Native stage timings

| Stage, seconds | Baldur's Gate 3 | Silksong |
|---|---:|---:|
| Ingest | 0.103 | 0.273 |
| Embed and graph | 3.624 | 2.670 |
| Themes | 2.399 | 1.471 |
| Initial temporal | 0.140 | 0.133 |
| Initial labeling | 8.647 | 8.572 |
| Purity, including overlapped relabeling and remaining downstream work | 9.247 | 13.707 |
| Group | 4.432 | 3.988 |
| Report | 0.347 | 0.150 |
| Unwrapped recap | 0.409 | 0.457 |
| Note rehearsal, overlapping recap | 5.044 | 5.084 |

The nested `purity_temporal` / `purity_label` entries are included in purity and must
not be added to it a second time. Their remaining label tail was 3.502 s for BG3 and
8.216 s for Silksong. Review-fetch time is included in the overall build time but is
not independently timed by the native pipeline stage file.

## Local artifacts

Under `data/cache/native-runtime-30d-20261024/` (gitignored), each game's directory has:

- `build.log`: native console output.
- `wall_clock.json`: process wall time, reported warm-up and their difference.
- `data/processed/steam_<app-id>/pipeline_pass_timings.json`: native stage timings.
- The complete run, labels, purity judgments, review snapshot and verified note cache.

## Earlier scope correction

An initial attempt mistakenly selected a 90-day comparison window and used a custom
harness. Its timings are excluded from the results above. BG3's strict pull stopped
at a Steam pagination count mismatch (2,120 returned versus 2,122 reported in one
sub-window), before any AI call. The 90-day Silksong trial had completed before it
was stopped: 4,553 fetched reviews, 2,982 usable records, 66.154 s in the job timer,
and 127 cached model answers. Those logs remain under
`data/cache/runtime-bg3-silksong-20261024/` for transparency; the unnecessary custom
benchmark script was removed. The corrected results use only the native scripts and
the requested 30-day window.
