# Build-speed optimization — October 24, 2026

Authority: the session user requested implementation of the preceding speed-audit
recommendations. Implemented under LIVE PLAN-020 part J, starting at `1195484`.

## Changes retained

- Provider SDKs load only when used. Existing SDK aliases remain available lazily;
  the Gemini and Anthropic factories, request formats and retry behavior are preserved.
- OpenAI topic grouping fills the title and title-plus-summary embedding views in
  one batched encode operation. Existing request-size/token limits, cache keys,
  centering, weights and merge guards remain. Local encoders keep their original
  separate encoding calls.
- OpenAI theme/topic labels and purity have independent 4,096-token ceilings.
  Generic question answering and other providers retain their existing ceilings.
  Budget-specific keys distinguish new calls. Complete, error-free legacy 16k
  answers can replay against the same model/prompt/schema and are checked normally;
  old malformed, truncated or refused responses do not qualify for this fallback.
- Group request statistics capture attempts before cap merges replace groups, so
  paid calls are counted even when their original group no longer appears. The
  earlier saved Silksong stage made three topic-label calls but reported zero.
- No membership rule, quote verifier or data contract changed. Worker isolation,
  cancellation and call-cap behavior remain in place.

## Measurements

The earlier audit's isolated provider-import prototype measured 13.114 → 11.056 s
in fresh processes, with identical round-0 labels on the same 1,615 saved block
vectors. The retained source change agrees with the native live measurement below.

| Fresh native 30-day Silksong build | Before | After |
|---|---:|---:|
| Reviews fetched | 1,303 | 1,303 |
| Usable records | 843 | 843 |
| Worker warm-up | 13.2 s | 11.2 s |
| Build after warm-up | 38.542 s | 60.024 s |
| Total process wall time | 51.742 s | 71.224 s |
| Initial labeling | 8.511 s | 28.338 s |
| Purity, including relabeling | 10.197 s | 11.238 s |
| Grouping | 4.797 s | 4.254 s |
| Final theme labels, including children | 30 VERIFIED | 30 VERIFIED |

Both runs used fresh raw, embedding and response caches, English reviews, the
existing hub worker, a fixed 30-day window and 10,000-review cap, including recap
and fixed-question note generation. Only pinned drift weights were copied.
Neither pull reached the review cap. Warm-up subtraction uses the worker's
0.1-second-precision native value; browser rendering is excluded.

This is not a controlled before/after latency distribution. The live review text,
clusters and model responses differ. One after-run response exhausted 4,096 output
tokens and was unparseable; the normal retry recovered. All 30 final labels and
the final note were VERIFIED. The after-run's 97 cached responses had median
output 362 tokens and maximum 4,096. The earlier slow pre-optimization run had a
176.936-second labeling stage and two 16,000-token failures on one theme.

Warm-up improved. The observed full-build time did not improve consistently;
model-generation variance and retries still dominate. Grouping's two views now
share one encode operation, but a reduction in request rounds does not guarantee
a fixed wall-time saving. The hub already prewarms spare workers, so a startup
reduction chiefly helps builds requested before a spare is ready.

## Verification

- **346 targeted checks passed** across provider/cache/budget tests, labeling,
  grouping, purity, relabel overlap, configuration, API embeddings and hub workers.
- A copied saved Silksong generation replayed offline with **identical themes and
  topics**, including memberships, labels, verification results, bucket counts and
  states. No API calls were made. Group statistics correctly retained three cached
  topic-label attempts instead of reporting zero.
- The new live run's themes, topics, overview and recap endpoints returned 200.
  Its fixed note served from cache as VERIFIED. These checks used a model-free
  TestClient with the benchmark's data-directory override.
- Broad offline run: **1,963 passed, 7 skipped, 15 deselected, 5 failed and 25 setup
  errors**. All five failures reproduced against an unmodified HEAD source snapshot:
  the serving check with the same empty offline flag, the tokenizer-dependent
  training fingerprint check, two Python AST/source pins, and the verifier import
  assertion. A representative tokenizer setup error also reproduced there; those
  25 errors share missing local MiniLM/tokenizer assets. No full-suite pass is claimed.
- Ruff and `git diff --check` pass. No research pins or verifier rules were changed
  to hide baseline failures.

## Main integration

At the user's request, only the backend optimization code, tests and documentation
were committed. The separate local recap-diversity experiment was saved in the
recoverable stash `eb0c71862fbaf84cd0ddbaa90ba119b972f578a5`.
Rebasing onto main at `fb6dd58` retained main's independent recap/UI fixes and
concurrent-fetching changes. Conflicts were limited to PLAN-020's execution-log
table and the docs index; both sets of entries were retained. The optimization
follow-up is part J because main already uses part I for Google Play concurrency.
After integration, **479 targeted checks passed in 18.32 seconds**, including
labeling/cache/budget, grouping, purity/relabeling, config, API embeddings, workers,
recap and ransom behavior. The broad-suite results above describe the original
pre-integration run, not a fresh full-suite claim on main.

## Experiment not adopted

An isolated prototype enabled disk caching for UMAP's existing nonparallel layout
kernel, without editing installed libraries. Its first fresh process took 15.522 s,
and the next 11.099 s, with identical real-data cluster labels. That did not improve
on the approximately 11-second deferred-SDK warm-up and made cache population
slower. No library hooks, kernel-cache changes or persistent-worker lifecycle
changes were retained.

## Tooling and local artifacts

Repository: Unwrapathon. GitNexus and ast-grep are unavailable in this shell.
`gitnexus impact label_vectors -r Unwrapathon` could not run. Python AST caller,
import and reference inspection was used instead; no graph risk or index-freshness
result is claimed. The impact limitation is recorded in PLAN-020 section 6.

Gitignored artifacts inside `data/cache/`:

- `build-speed-audit-20261024-64d9a980/`: import timings, prototype drivers/results,
  grouping replay profile, label-array hashes and kernel-cache experiment.
- `build-speed-controls-702f5b04/`: unchanged HEAD snapshot and baseline controls.
- `build-speed-compat-7ebb7091/`: copied offline replay and semantic comparison.
- `silksong-optimized-20261024-2862edb6/`: fresh live build, source patch, native logs,
  wall-clock JSON, API-check summary and complete isolated data.

Existing user datasets were not rebuilt or overwritten.
