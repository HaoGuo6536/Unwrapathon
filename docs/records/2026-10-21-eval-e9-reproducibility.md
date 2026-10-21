# E9 — reproducible embeddings and perturbation sensitivity (2026-10-21)

- Starting commit: `28dd793` + uncommitted changes. HEAD advanced externally to `4caefef` (SPEC-001 E3 observed-count eligibility amendment) during execution; this task made no commit. Other agents concurrently changed temporal/config code, report/API code and `web/`; those files were not edited by this task.
- Bar (PLAN-012 §5): embedding-cache cold twice and warm once, label cache present, must produce identical `themes.jsonl` SHA-256 on both `spotify_6w` and `spotify_90d`. For Gaussian embedding noise σ = 3e-7 over ten seeds, each seed must have ARI ≥ 0.95 and ≥ 90% of themes matched at Jaccard ≥ 0.8.
- Verdict: **FAIL overall. Cold/warm reproducibility PASS on both datasets; perturbation robustness FAIL on all ten seeds of each dataset.** No grid, clustering parameter, seed, or evaluation bar was changed after observing results.
- Regression status: targeted tests PASS (115); scoped Ruff PASS. The first post-fix full-suite snapshot had 4 failed, 614 passed, 1 skipped. Later shared-tree snapshots had 7 failed, 637 passed and finally 11 failed, 633 passed, each with 1 skipped: the same four legacy kNN reference failures plus three concurrent temporal/artifact failures and four Streamlit failures in the last run. Latest global Ruff found five errors, all in concurrently edited temporal files; earlier global Ruff passed. None of those foreign files were changed by this task. `tests/test_knn.py` is outside the task's edit allowlist and was left untouched; permission to normalize its reference was requested. This is not an all-green acceptance result.

## Environment and custody

Windows 11 (10.0.26200), AMD Ryzen 9 9950X3D (16 cores / 32 logical CPUs), Python 3.13.7, NumPy 2.5.4, torch 2.14.1, sentence-transformers 6.1.0, umap-learn 0.5.12, hdbscan 0.8.44, scikit-learn 1.9.1. The cached `BAAI/bge-small-en-v1.5` model ran on CPU; torch reported 16 threads during timing.

Timing schemes ran back to back in one process, on the same first 2,000 real `spotify_90d` block texts, after model load and a small warmup. Another agent was training on the machine, so these are shared-CPU measurements, not isolated performance claims. The two full dataset evaluations subsequently ran concurrently; their durations also include contention.

All real-data pipeline writes went under:

`C:/Users/Hao Guo/.claude/delegations/unwrap2-p012s1-sol-1/scratch/`

The script created fresh `cold1/` and `cold2/` data directories per dataset, copied raw files and label/gate caches, and did not copy embedding caches or processed outputs. No symlinks back to the repository were used. The real `data/processed/` and `data/cache/embeddings/` were not modified by this task. The warm run reused the first scratch directory. Each cold run encoded vectors; each warm run encoded zero. Both offline label stages reported zero API calls. Existing labels can miss after theme membership changes; no live relabelling was attempted.

`HF_HUB_OFFLINE=1` was set for model loads, and `PYTHON_DOTENV_DISABLED=1` prevented the runner's environment-loading hook from reading `.env`. No network or reference-repository imports were used.

## Commands

From the repository root, with `PYTHONPATH` cleared in the shell:

```text
HF_HUB_OFFLINE=1 PYTHON_DOTENV_DISABLED=1 .venv/Scripts/python -u scripts/measure_e9.py --dataset spotify_90d --benchmark-only --output C:/Users/Hao\ Guo/.claude/delegations/unwrap2-p012s1-sol-1/scratch/timing
HF_HUB_OFFLINE=1 PYTHON_DOTENV_DISABLED=1 .venv/Scripts/python -u scripts/measure_e9.py --dataset spotify_6w --output C:/Users/Hao\ Guo/.claude/delegations/unwrap2-p012s1-sol-1/scratch/e9-spotify_6w
HF_HUB_OFFLINE=1 PYTHON_DOTENV_DISABLED=1 .venv/Scripts/python -u scripts/measure_e9.py --dataset spotify_90d --output C:/Users/Hao\ Guo/.claude/delegations/unwrap2-p012s1-sol-1/scratch/e9-spotify_90d
HF_HUB_OFFLINE=1 PYTHON_DOTENV_DISABLED=1 .venv/Scripts/python -m pytest -q tests/test_embed_determinism.py tests/test_embed_cache.py tests/test_near_dupe.py tests/test_run_artifact.py -m "slow or not slow"
HF_HUB_OFFLINE=1 PYTHON_DOTENV_DISABLED=1 .venv/Scripts/python -m pytest -q
.venv/Scripts/python -m ruff check src scripts tests
```

The measurement script invokes `scripts/run_pipeline.py --dataset <slug> --offline`, explicitly passes scratch raw paths, and reuses the source manifest's window (42 days for 6w; no extra window restriction for 90d). Full stdout is in `scratch/e9-spotify_6w.log` and `scratch/e9-spotify_90d.log`; stage logs, seed theme snapshots, unrounded matrices and machine-readable `results.json` are retained inside each dataset's output directory. Both scripts exited 1 because E9 failed; neither crashed.

## Canonical encoding selection

| Scheme | Seconds | Rows bitwise equal to one-text-per-call | Maximum absolute difference |
|---|---:|---:|---:|
| One text per encode call | 17.116946 | 2,000 / 2,000 | 0 |
| One encode call, batch size 1 | 13.167061 | 2,000 / 2,000 | 0 |
| Exact-token-length buckets, batch size 64 | 3.683531 | 1,364 / 2,000 | 2.682209e-7 |
| Standard length-sorted batches, batch size 64 | 7.568462 | 173 / 2,000 | 2.682209e-7 |
| One encode call, batch size 1, reversed input then restored | 12.858558 | 2,000 / 2,000 | 0 |

Selected scheme: `single_text_v1` (batch size 1, one text per forward pass). The two batch-size-1 rows exercise the same scheme with different input ordering; their timing difference is not a distinct algorithm. Larger batches were rejected despite higher throughput because they failed bitwise equality. The compatibility `Embedder.batch_size` argument cannot alter canonical vectors. The new cache namespace includes model and encoding-scheme tags plus collision-resistant suffixes; legacy files remain unused and untouched. Offline real-model tests cover both the primary and fallback model, alone, with companions, duplicate texts, and reordered input.

## Source rounding, hashes, and consumer audit

Block and record vectors are rounded to `Settings.embedding_grid = 1e-4` immediately after cache retrieval, without renormalizing or changing unrounded cache rows. Quantisation uses float64 arithmetic followed by float32 storage, and is idempotent on the stored matrix. `embedding_sha256` hashes canonical little-endian float32 matrix bytes with a length-framed shape/ordered-ID header; it does not include timings, cache temperature, or settings that leave those inputs unchanged.

The embed stage records the hash, scheme and grid. The themes stage verifies the actual matrix/IDs against the embed hash before sorting rows for clustering, then copies the hash. The report stage rejects unequal embed/themes hashes (including a missing hash on only one side) and copies the agreed hash to optional `RunMeta.embedding_sha256`. Legacy runs with both hashes absent, and the unchanged committed fixture, remain valid.

| Consumer | Normalisation |
|---|---|
| `graph/knn.py::knn_graph` | Fixed: normalizes a local copy before dot products; no source mutation. |
| `ingest/near_dupe.py::mark_near_duplicates` | Fixed: normalizes a local copy before cosine matching. |
| `themes/round0.py::round0`, `round0_labelprop` | Already call `unit_embeddings`. |
| `themes/rounds.py::consolidate` | Already calls `consolidation_embeddings`, which unit-normalizes; centered mode also normalizes residuals and centroids. |
| `themes/build.py::build_themes` | Already normalizes member vectors and stores normalized centroids. |
| `themes/stage.py::inspect_themes` | Already normalizes block vectors before centroid ranking. |
| `label/run.py` → `label/prompt.py::build_theme_prompt` | Already divides by both vector and centroid norms; no label-code edit needed. |
| `report/ask.py::select_themes` | Already divides by query and run-centroid norms; no edit needed. |
| `report/trust.py::trust_breakdown` | Already divides by block and centroid norms; no edit needed. |

The non-Latin rule computes the proportion over letters only, using whether each Unicode name contains `LATIN`. Either side above 0.5 is excluded before selecting the best candidate; a valid second-best Latin match is still eligible. Exactly 0.5 is allowed, combining marks/nonletters do not count as letters, and no letters gives share zero. `is_countable` was not changed. Tests cover a Hindi pair with supplied cosine 0.99, Latin preservation, both candidate directions, threshold boundaries, accented Latin, mixed scripts, combining marks, and stale-marker clearing.

## Cold/warm results

| Dataset | Blocks | Run | New unique vectors | Wall seconds | `themes.jsonl` SHA-256 |
|---|---:|---|---:|---:|---|
| spotify_6w | 19,923 | cold1 | 21,606 | 319.042786 | `6dba627646f71548e5b9a333caf15c4cb6bf8ff33cf51c81da9b6781345da319` |
| spotify_6w | 19,923 | cold2 | 21,606 | 264.021478 | `6dba627646f71548e5b9a333caf15c4cb6bf8ff33cf51c81da9b6781345da319` |
| spotify_6w | 19,923 | warm | 0 | 48.026538 | `6dba627646f71548e5b9a333caf15c4cb6bf8ff33cf51c81da9b6781345da319` |
| spotify_90d | 42,578 | cold1 | 46,231 | 572.613921 | `b43046b62bdde0e3c5ece8ef1ea95b0d5037055aef404fe7ad85d8fffd5b2c22` |
| spotify_90d | 42,578 | cold2 | 46,231 | 389.816547 | `b43046b62bdde0e3c5ece8ef1ea95b0d5037055aef404fe7ad85d8fffd5b2c22` |
| spotify_90d | 42,578 | warm | 0 | 53.663024 | `b43046b62bdde0e3c5ece8ef1ea95b0d5037055aef404fe7ad85d8fffd5b2c22` |

All three embedding-stage / themes-stage / run hashes agree in each run:

- 6w: `681ecfb4cf394d2a68675a6a711fb4259d6e21dff8db445530bc8ccdbbdbcb88`
- 90d: `2f55a55fb03aee045ab8da55439bc4f9ad099efa2abc486613aa56cc3820c08b`

## Perturbation results

Noise is added to the new canonical **unrounded** block vectors, independently for seeds 0–9, before rounding. Every trial reruns seeded default UMAP/HDBSCAN round 0, consolidation, and strong-theme construction on canonical sorted block IDs. Record-level near-duplicate flags stay fixed. ARI compares exported top-level strong-theme memberships across every block, including noise label -1. Theme matching is one-to-one maximum-Jaccard assignment; the denominator is all reference top-level themes. The unperturbed replay is independently checked to reproduce the pipeline memberships exactly (17 reference parents on 6w, 19 on 90d).

| Dataset | Seed | ARI | Matched at Jaccard ≥ 0.8 | Candidate themes | Verdict |
|---|---:|---:|---:|---:|---|
| 6w | unperturbed replay | 1.000000 | 17/17 (100%) | 17 | PASS control |
| 6w | 0 | 0.632490 | 11/17 (64.71%) | 18 | FAIL |
| 6w | 1 | 0.725890 | 13/17 (76.47%) | 17 | FAIL |
| 6w | 2 | 0.714985 | 12/17 (70.59%) | 17 | FAIL |
| 6w | 3 | 0.618877 | 12/17 (70.59%) | 19 | FAIL |
| 6w | 4 | 0.237532 | 7/17 (41.18%) | 8 | FAIL |
| 6w | 5 | 0.023629 | 1/17 (5.88%) | 2 | FAIL |
| 6w | 6 | 0.760405 | 14/17 (82.35%) | 16 | FAIL |
| 6w | 7 | 0.024520 | 1/17 (5.88%) | 2 | FAIL |
| 6w | 8 | 0.609389 | 12/17 (70.59%) | 15 | FAIL |
| 6w | 9 | 0.595754 | 9/17 (52.94%) | 20 | FAIL |
| 90d | unperturbed replay | 1.000000 | 19/19 (100%) | 19 | PASS control |
| 90d | 0 | 0.018612 | 2/19 (10.53%) | 3 | FAIL |
| 90d | 1 | 0.019701 | 2/19 (10.53%) | 3 | FAIL |
| 90d | 2 | 0.019142 | 2/19 (10.53%) | 3 | FAIL |
| 90d | 3 | 0.019305 | 2/19 (10.53%) | 3 | FAIL |
| 90d | 4 | 0.684387 | 13/19 (68.42%) | 20 | FAIL |
| 90d | 5 | 0.017811 | 2/19 (10.53%) | 3 | FAIL |
| 90d | 6 | 0.019469 | 2/19 (10.53%) | 3 | FAIL |
| 90d | 7 | 0.687447 | 13/19 (68.42%) | 18 | FAIL |
| 90d | 8 | 0.728309 | 15/19 (78.95%) | 19 | FAIL |
| 90d | 9 | 0.018751 | 2/19 (10.53%) | 3 | FAIL |

The failure is consistent with the earlier overlap probe: source rounding is not a robustness guarantee. As a diagnostic, seed 0 changes rounded bits in 11,976/19,923 rows on 6w and 25,649/42,578 on 90d (18,212 and 38,957 coordinates respectively, including signed-zero differences). Tiny coordinate perturbations still cross grid boundaries, and the seeded UMAP/clustering path amplifies them. Exact repeatability from canonical encodings must not be described as perturbation or cross-machine robustness. Improving that path needs a separately approved experiment, not post-hoc tuning of this evaluation.

## Verification and impact notes

- Targeted command, including real-model slow tests: `115 passed in 25.55s`; final rerun `115 passed in 14.11s` (`scratch/targeted-last-observed.log`).
- Full-suite post-fix snapshot: `4 failed, 614 passed, 1 skipped, 1 warning in 85.70s` (`scratch/full-suite-final.log`). A later shared-tree run returned `7 failed, 637 passed, 1 skipped, 1 warning in 74.94s` (`scratch/full-suite-last-observed.log`) after concurrent changes introduced three temporal failures: `test_saved_artifact_reproduces_heldout_metrics`, `test_e3_amendment_uses_eligible_scope_without_hidden_stricter_bar`, and `test_saved_profiled_artifact_reproduces_heldout_metrics`. These foreign changes were not repaired here.
- Final full-suite rerun used `PYTEST_ADDOPTS='--tb=short'` (display only; unchanged test selection): `11 failed, 633 passed, 1 skipped, 1 warning in 61.47s` (`scratch/full-suite-short.log`). It additionally failed four concurrently developed Streamlit tests: `test_render_walkthrough_and_ask`, `test_topics_members_and_metadata`, `test_stripped_unlabelled_history_and_empty_emerging`, and `test_user_text_stays_literal_and_unsafe_source_is_not_linked`. Those files are outside this task's scope; no attempt was made to alter them.
- Full-suite failures: `tests/test_knn.py::test_random_graph_equals_brute_force_reference` at chunk 37/1024 × mutual false/true. Adjacency and indices still match; weights differ by at most 1.7881393e-7 because the old reference takes a raw dot product of once-normalized float32 rows while production now explicitly normalizes inputs. Do not weaken production normalization or silently bypass the test. The requested next fix is to normalize that test's reference under expanded file scope.
- Scoped Ruff over every Python file created/edited by this task: `All checks passed!`. Earlier global Ruff also passed. The latest global check returned five errors in `temporal/stage.py`, `temporal/synthetic.py`, and `temporal/train.py` (three import-order errors and two unused imports); output is retained in `scratch/ruff-final.log`. The checkout remains actively shared, so global checks are point-in-time evidence, not a claim that other agents' evolving work is green.
- Isolation AST tests: 17 passed; ast-grep found no `sys.path` mutations in `src/` or `scripts/`, and no `import anthropic` in the verifier.
- Additional GitNexus checks: `RunMeta` LOW (3 direct), `label_themes` LOW (1 direct; inspected but unchanged), `EmbeddingCache._use_model` LOW (1 direct), `EmbeddingCache.get_or_encode` LOW (1 direct). `EmbeddingCache.__init__` had zero static callers: UNKNOWN, not safe; ast-grep confirmed constructor uses in the embed stage, fallback path, and tests. Changed existing test functions also had zero static callers and were checked through pytest. The orchestrator's supplied LOW checks covered the other edited production symbols. No HIGH/CRITICAL symbol was modified; `is_countable` is unchanged.
- An initial full-suite attempt also rejected a literal environment-path override in the new measurement script under the repository isolation scanner. That unnecessary override was removed, the shell's already-cleared environment was retained, and the scanner now passes. The failed and final test logs remain in scratch.

No commit or push was made. Real-cache rebuild and live relabelling remain with the orchestrator after review. E9 must remain marked FAIL until a separately authorized robustness change satisfies the unchanged bars.

## Review notes (Opus review, 2026-10-21)

- **Code PASS; measurement sound.** The 6w seed 5 and 7 collapses are real: HDBSCAN's default
  excess-of-mass selection picks one cluster of 18,881 of 19,923 blocks (95%), and consolidation
  leaves 2 themes. On `spotify_90d`, 6 of 10 seeds collapse to 3 themes, so the shipped 19-theme
  result sits on a knife-edge. That is a product risk beyond reproducibility.
- **The noise model is harsher than the drift seen in practice.** σ = 3e-7 on every coordinate
  of every row is more than the 19% of rows, each changed by ≤ 3e-7, observed between batch
  compositions. Canonical encoding removes batch composition as a source; cross-machine BLAS
  differences are the remaining realistic source.
- **Rounding enlarges each perturbation rather than shrinking it.** A changed row moves a full
  grid step (1e-4) instead of about 6e-6. The exact kNN-15 graph barely moves (about 1% of rows),
  but UMAP's approximate neighbour search changes about 25% of rows. Even with identical
  neighbour graphs, a one-step change in one coordinate of one row gives round-0 ARI 0.946,
  because UMAP's layout optimisation is chaotic. No grid can meet ARI ≥ 0.95 with UMAP in
  round 0. Rounding stays as a hash-stability aid, not a robustness mechanism.

  | Variant (6w) | Rows changed | Exact kNN rows changed | UMAP kNN rows changed | Round-0 ARI: default / leaf / 10% size cap |
  |---|---:|---:|---:|---|
  | σ = 3e-7, seed 5, rounded | 11,926 | 191 | 4,906 | 0.024 (3 clusters) / 0.68 / 0.68 |
  | σ = 3e-7, seed 0, rounded | 11,970 | 184 | 4,909 | 0.59 / 0.66 / 0.64 |
  | 1 row, 1 coordinate, +1e-4 | 1 | 0 | 0 | 0.946 / 0.91 / 0.92 |

- **Options:**
  - **In-plan:**
    - pass S4's exact kNN to UMAP (`precomputed_knn`);
    - measure E9 on the existing label-propagation round 0 as a diagnostic.
  - **Need an owner decision** (S5.1 amendment, then an E2 re-run):
    - an HDBSCAN `max_cluster_size` guard of about 10% of blocks, which removed the 95%
      mega-cluster on seed 5;
    - label-propagation round 0 as the default;
    - consensus over several UMAP seeds;
    - turning the E9 perturbation bar into a reported figure while exact same-machine
      reproducibility stays the gate.
- **Fixed after review (orchestrator):**
  - the kNN test reference now normalises like production;
  - `measure_e9.py` takes `--scratch-root` (default: gitignored `data/cache/e9`) instead of a
    hard-coded path;
  - the embed stage passes the embedder's `encoding_scheme` to the cache.
- **SPEC follow-up (PLAN-012 change 15):** S3 still says the vectors are L2-normalised and
  encoded at > 500 blocks/s batched. Stored rows are now rounded, and encoding runs at about
  150 blocks/s (2,000 texts in 13.2 s).

## Second attempt (in-plan robustness)

> **Orchestrator note (2026-10-21, after review): the default was reverted.** Production
> `round0()` keeps `precomputed_exact=False`, the committed internal-kNN algorithm, and
> `themes_meta` records `umap_knn="internal"`. Exact kNN alone collapsed the unperturbed 90d
> control to 3 themes, with 94.3% of blocks in the largest. Exact kNN stays a measurement option
> (`--variant precomputed_knn`). Where the text below says "default", read "the child's proposed
> default". The size-cap ARI ranges are 0.624–0.750 on 6w and 0.669–0.805 on 90d. The S5.1
> choice is on the owner review page, item 6.

**Verdict: the new `precomputed_knn` default passes E2 but FAILS the unchanged E9
perturbation gate on both datasets.** It remains the default as requested because E2 passes;
this is not a theme-quality or overall E9 acceptance claim. In particular, its unperturbed
90d result is 3 themes, with 94.2952% of blocks in the largest theme. The first attempt's
cold/warm PASS belongs to the previous default; cold/warm pipelines were not remeasured here.

### Implementation, protocol and custody

- `round0(..., precomputed_exact=True)` constructs S4's exact cosine-neighbour view from
  unit-normalized rounded rows, before S4's similarity pruning and symmetrization. The stored
  `knn.npz` cannot supply missing distances or directed neighbour ranks, so it is not reused
  as a distance matrix. Chunked dot products and canonical row-index cutoff ties match S4's
  exact-search rule. No graph-module or config edit was needed.
- Installed `umap-learn` is 0.5.12. Its `umap/umap_.py:1648-1662` documents `(indices,
  distances, search_index)` and self-first neighbours; lines 2044-2054 and 2630-2649 confirm
  that supplied neighbours bypass internal search, including on small inputs. UMAP counts
  self within `n_neighbors=15`, so its arrays contain self at distance zero plus the 14
  highest-ranked non-self neighbours from the exact k=15 candidate view. The other S5.1
  settings remain 10 components, cosine, seed 42, min_samples 5, and the existing cluster
  floor/fraction. Metadata records `umap_knn="precomputed_exact"`.
- `baseline` explicitly disables the new keyword and retains the committed clustering
  algorithm. `precomputed_knn+size_cap` uses `max_cluster_size=n_blocks//10` only in the
  measurement script. `labelprop` rebuilds S4's graph for each perturbed matrix and uses the
  existing sampled-HDBSCAN propagation. `consensus5` uses exact-kNN UMAP seeds 42-46, ordinary
  HDBSCAN per layout, distance `1 - fraction co-clustered`, then HDBSCAN with precomputed
  distances. Noise is never co-associated; the diagonal is zero. Consolidation is unchanged.
- Each variant has its own unperturbed reference and the same Gaussian noise seeds 0-9,
  sigma 3e-7, added to canonical unrounded vectors before the fixed 1e-4 rounding. ARI includes
  noise; matching remains one-to-one maximum-Jaccard assignment over all reference parents.
  Every seed must meet ARI >= 0.95 AND matched share >= 0.90; averages do not substitute.
- All writes are under `data/cache/e9/second-attempt/`. Read-only source inputs are the first
  attempt's `C:/Users/Hao Guo/.claude/delegations/unwrap2-p012s1-sol-1/scratch/e9-<dataset>/`.
  `--perturbation-input` copies records, ids, rounded vectors, stats and reference themes into
  each fresh output and reads the saved sorted unrounded matrix. No real processed output or
  embedding-cache writes, network, `.env` reads, reference-repository imports, or delegation.
  HF offline and dotenv-disabled flags were set; numerical thread limits were 2, UMAP and
  HDBSCAN workers 1, with at most three task Python processes concurrent. Shared CPU timings.
- The 6w consensus control took 59.695 s (complete 11-run evaluation 567.826 s), below the
  30-minute gate, so both datasets were measured. Dense co-association needs quadratic storage;
  its temporary float64 matrix is deleted after each successful clustering.
- Baseline was rerun, not copied from the old table: 6w reproduces all prior metrics exactly;
  90d seeds 1, 2 and 3 differ in the current thread-limited environment (seed 3 now has 18
  themes instead of 3). Both baseline unperturbed controls reproduce the old exported
  memberships exactly. The cause of the three changed trials was not isolated.
- Independent readback of all 110 saved theme snapshots reproduced every ARI, Jaccard share,
  theme count, largest share and per-seed verdict; input hashes agree across variants.
  Evidence: `data/cache/e9/second-attempt/independent-metrics-check.log`.

Commands (from the root, `PYTHONPATH` cleared; all runs also set `HF_HUB_OFFLINE=1` and
`PYTHON_DOTENV_DISABLED=1`):

```text
.venv/Scripts/python -u scripts/measure_e9.py --dataset <dataset> --variant <variant> --perturbation-input C:/Users/Hao\ Guo/.claude/delegations/unwrap2-p012s1-sol-1/scratch/e9-<dataset> --output data/cache/e9/second-attempt/<dataset>-<variant>
# 90d consensus also takes:
--consensus-cost-result data/cache/e9/second-attempt/spotify_6w-consensus5/results.json
.venv/Scripts/python -m pytest -q -s tests/test_measure_e9.py
```

### Variants table

Mean/minimum columns exclude the unperturbed control. Theme counts are control / seed range;
largest shares are control / maximum across control and seeds. Seconds cover control plus
ten trials and input/output, excluding initial copies. Every seed's full metrics and runtime
are in `<dataset>-<variant>.log` and `<dataset>-<variant>/results.json` under the scratch root.
The cap is a round-0 selection cap, not a post-consolidation size invariant.

| Dataset | Variant | ARI mean / min | Jaccard >=0.8 share mean / min | Themes control / range | Largest share control / max | Seconds | Seeds passing both bars |
|---|---|---|---|---|---|---:|---:|
| 6w | baseline | 0.494347 / 0.023629 | 0.541176 / 0.058824 | 17 / 2-20 | 0.120765 / 0.948150 | 110.390 | 0/10 |
| 6w | precomputed_knn | 0.429611 / 0.021368 | 0.410526 / 0.052632 | 19 / 2-19 | 0.083672 / 0.948100 | 107.117 | 0/10 |
| 6w | precomputed_knn+size_cap | 0.682583 / 0.623725 | 0.636842 / 0.578947 | 19 / 17-19 | 0.083672 / 0.114993 | 110.166 | 0/10 |
| 6w | labelprop | 0.999771 / 0.999428 | 1.000000 / 1.000000 | 2 / 2-2 | 0.948753 / 0.948803 | 57.626 | 10/10 |
| 6w | consensus5 | 0.689063 / 0.542831 | 0.727778 / 0.611111 | 18 / 17-21 | 0.080962 / 0.177483 | 567.826 | 0/10 |
| 90d | baseline | 0.287511 / 0.017811 | 0.336842 / 0.105263 | 19 / 3-20 | 0.094368 / 0.942834 | 230.314 | 0/10 |
| 90d | precomputed_knn | 0.692648 / 0.021293 | 0.900000 / 0.666667 | 3 / 3-19 | 0.942952 / 0.942952 | 259.838 | 7/10 |
| 90d | precomputed_knn+size_cap | 0.715545 / 0.668918 | 0.715789 / 0.578947 | 19 / 18-21 | 0.095237 / 0.120743 | 273.576 | 0/10 |
| 90d | labelprop | 0.999085 / 0.998837 | 1.000000 / 1.000000 | 3 / 3-3 | 0.728686 / 0.728827 | 252.424 | 10/10 |
| 90d | consensus5 | 0.505809 / 0.022261 | 0.555556 / 0.111111 | 18 / 3-21 | 0.112899 / 0.940861 | 1779.952 | 0/10 |

ARI by noise seed 0 through 9:

| Dataset / variant | ARI sequence |
|---|---|
| 6w baseline | 0.632490, 0.725890, 0.714985, 0.618877, 0.237532, 0.023629, 0.760405, 0.024520, 0.609389, 0.595754 |
| 6w precomputed_knn | 0.705418, 0.720956, 0.702197, 0.022528, 0.022659, 0.750033, 0.021368, 0.022617, 0.656622, 0.671716 |
| 6w precomputed_knn+size_cap | 0.705418, 0.720956, 0.702197, 0.665574, 0.636785, 0.750033, 0.623725, 0.692810, 0.656622, 0.671716 |
| 6w labelprop | 1.000000, 0.999428, 1.000000, 1.000000, 1.000000, 0.999428, 1.000000, 0.999428, 1.000000, 0.999428 |
| 6w consensus5 | 0.782836, 0.727071, 0.775964, 0.673758, 0.577169, 0.743742, 0.542831, 0.658944, 0.737095, 0.671225 |
| 90d baseline | 0.018612, 0.018642, 0.020264, 0.661418, 0.684387, 0.017811, 0.019469, 0.687447, 0.728309, 0.018751 |
| 90d precomputed_knn | 0.982441, 0.977850, 0.989711, 0.978042, 0.021293, 0.972769, 0.022470, 0.978921, 0.026714, 0.976268 |
| 90d precomputed_knn+size_cap | 0.760642, 0.732714, 0.670443, 0.709858, 0.732413, 0.668918, 0.804613, 0.688512, 0.707903, 0.679434 |
| 90d labelprop | 0.999021, 0.999047, 0.999134, 0.999318, 0.999117, 0.999099, 0.999222, 0.999030, 0.998837, 0.999030 |
| 90d consensus5 | 0.681982, 0.648239, 0.023816, 0.729668, 0.781415, 0.022261, 0.749639, 0.695051, 0.703280, 0.022744 |

### E2 diagnostics and adoption costs

The unchanged 2,000-text fixture and original E2 scoring are used: final top-level themes,
purity >=0.9 and coverage >=0.5. Each variant was clustered twice; complete theme payloads,
including stable ids, matched. The fixture is not a real-data theme-quality endorsement.

| Variant | Recovered | Minimum topic purity | Stable ids |
|---|---:|---:|---|
| baseline | 8/8 | 1.000000 | yes |
| precomputed_knn | 8/8 | 1.000000 | yes |
| precomputed_knn+size_cap | 8/8 | 1.000000 | yes |
| labelprop | 8/8 | 0.990099 | yes |
| consensus5 | 8/8 | 1.000000 | yes |

- baseline: retaining it costs no algorithm change but retains approximate-search and layout
  instability, with no passing perturbation seeds here.
- precomputed_knn: adopting the in-plan default adds exact quadratic neighbour-search work
  and new metadata, but does not eliminate layout chaos or mega-clusters.
- precomputed_knn+size_cap: adoption needs owner approval and an S5.1 amendment for the 10%
  HDBSCAN selection rule; measured extra cost is small, but E9 still fails and later merges
  may exceed the cap.
- labelprop: default adoption needs owner approval and an S5.1 amendment; it removes UMAP
  and passes perturbation bars, but collapses these datasets to 2/3 themes with largest shares
  about 95%/73%, so the stability result alone does not justify adoption.
- consensus5: adoption needs owner approval, an S5.1 amendment, five layouts and quadratic
  co-association storage; it is slower, fails E9, and still collapses on some 90d seeds.

Recommendation: do not treat labelprop or consensus5 as a demonstrated quality fix; the size
cap is a measured collapse mitigation only, not an E9 pass. No optional variant became a
production default, no spec/bar/threshold was changed, and no real caches were rebuilt.

### Verification and impact

- GitNexus `impact round0 -r Unwrapathon`: LOW, 3 upstream dependants; `_hdbscan`: LOW,
  4 (inspected, not changed). Measurement-script `main`, `perturbations`, and `measure` were
  absent from the index: UNKNOWN, not safe; ast-grep confirmed script call sites. The graph
  omits direct test/script round0 callers, also confirmed with ast-grep. No HIGH/CRITICAL edit.
- Fast tests inspect the actual UMAP constructor arguments, compare exact neighbours and
  distances, check normalization/input preservation/ties, and verify measurement-only cap
  isolation and protected scratch paths.
- Required theme command: `32 passed, 4 warnings in 40.34s`; earlier attempt also passed 32.
- All owned tests: `47 passed, 18 warnings in 92.43s` (`targeted-final.log`). E2 diagnostic
  payloads are in `e2-variants.log`; the warning is expected because a transform search index
  is unnecessary for fit-only clustering.
- Required full suite, final snapshot: `765 passed, 1 skipped, 18 warnings in 127.22s`
  (`full-suite-post-record.log`). Earlier snapshots were 1 failed/714 passed (concurrent ask),
  4 failed/740 passed, and 4 failed/760 passed (Streamlit topic-group/fixture expectations:
  `test_render_walkthrough_and_ask`, `test_stripped_unlabelled_history_and_empty_emerging`,
  and both `test_greyed_quotes_and_records_are_verbatim` parameterizations). Those failures
  were resolved externally; all failed logs remain preserved and foreign files were not
  repaired by this task. The final green suite is a point-in-time shared-checkout result.
- Required Ruff command: `All checks passed!`; owned-file Ruff and `git diff --check` also
  pass. A transient Ruff failure in concurrent `themes/groups.py` was observed and left to
  its writer; the later required check passed.
- Shared checkout/HEAD advanced externally during execution. No commits, pushes, branches,
  stashes, resets, checkouts or worktrees were made by this task; PLANNING and other agents'
  files were not edited.

### Review notes, second attempt (Opus, 2026-10-21)

PASS with minors.

**Code.**
- `exact_umap_knn` matches UMAP 0.5.12's `precomputed_knn` contract: self first at distance 0,
  then 14 non-self neighbours, tie order independent of chunk size, distances 1 − cos in float32.
- The variant code matches this record.
- `themes/stage.py` is unchanged.

**Measurement.**
- All ten variant rows were recomputed from `results.json`.
- Each seed's verdict is ARI ≥ 0.95 AND share ≥ 0.90; averages never substitute for that rule.

**Baseline drift between attempts.** Three 90d baseline seeds changed under the thread-limited
environment:
- Seed 3 went from a collapse (3 themes) to 18 themes.
- Both unperturbed controls still reproduce the old memberships exactly, and every variant ran
  in the same environment, so the comparison stands.
- So the first attempt's cold/warm PASS means "same machine and thread settings".

**Fixed by the orchestrator.**
- The default E9 command broke after the default flip:
  - `perturbations()` and `measure()` still asked for exact kNN;
  - `main()` rejected the new default variant.

  It now runs the baseline cold/warm path, with a CLI test.
- The labelprop variant builds S4's graph with `knn_k` instead of `umap_n_neighbors` (both are
  15).

**S5.1 recommendation for the owner (review page item 6):**
- Exact kNN plus a 10% HDBSCAN size cap. This is the measured combination only; never exact kNN
  without the cap.
- Keep same-machine cold/warm sameness as the E9 gate.
- Report the perturbation ARI as a figure (about 0.7: UMAP's layout is chaotic) and add a
  collapse guard as the perturbation bar: on every seed, largest share ≤ 0.2 and a theme count
  within ±25% of the control.

| Option | Themes (6w / 90d control) | Largest share, worst seed | Runtime vs baseline |
|---|---|---|---|
| exact kNN + size cap | 19 / 19 (seeds 17–21) | 11.5% / 12.1% | about the same |
| label propagation | 2 / 3 | 95% / 73% | faster |
| consensus of 5 | 18 / 18 | collapses on 3 of 10 90d seeds | 5–8× slower; a dense n × n matrix (about 14.5 GB for 90d) |
| keep baseline | 17 / 19 | 95% / 94% | baseline |

Label propagation passes the bars only by producing 2–3 themes. Adopting the size cap changes the
real `themes.jsonl`, so it needs a relabel (about 70 calls) and an S5.1 amendment.
