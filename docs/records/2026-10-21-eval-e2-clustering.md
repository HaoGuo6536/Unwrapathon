# E2 — theme recovery on planted synthetic topics (2026-10-21)

- **Bar (SPEC-001 §2.6 E2):** on 8 planted topics × 200 paraphrased sentences + 20% noise,
  round R recovers ≥ 7 of 8 topics with purity ≥ 0.9; theme ids are stable across two runs.
- **Result: PASS, with a post-hoc threshold.** 8 of 8 topics are recovered with purity 1.0 and
  coverage 0.8–1.0 at centred τ_merge = 0.6. The pre-registered value (1/√2) failed at 3 of 8. The
  passing value was chosen after seeing that failure, so this is not a clean pre-registered pass.
- **Commit:** `149b029` (PLAN-005).
- **Command:** `HF_HUB_OFFLINE=1 .venv/Scripts/python -m pytest -q -m slow tests/test_themes.py -s`
  (`test_e2_synthetic_text`, real `BAAI/bge-small-en-v1.5` from the local cache). The fast suite
  (`-m "not slow"`) has 29 passed, including `test_ids_stable_across_runs` with shuffled input order.
- **Environment:** Python 3.13.7 (`.venv`), umap-learn 0.5.12 (seeded, single-threaded),
  hdbscan 0.8.44, Windows 11, AMD Ryzen 9 9950X3D 16-Core Processor.

## Final result (default settings, `make_corpus(seed=42)`)

| Topic | Round 0 purity / coverage | Final purity / coverage | Recovered |
|---|---|---|---|
| login | 1.0 / 0.1 | 1.0 / 0.8 | yes |
| advertisements | 1.0 / 0.1 | 1.0 / 0.8 | yes |
| offline downloads | 1.0 / 0.2 | 1.0 / 0.8 | yes |
| subscription price | 1.0 / 0.1 | 1.0 / 0.8 | yes |
| shuffle | 1.0 / 0.2 | 1.0 / 1.0 | yes |
| podcasts | 1.0 / 0.1 | 1.0 / 1.0 | yes |
| crashes | 1.0 / 0.2 | 1.0 / 1.0 | yes |
| audio quality | 1.0 / 0.1 | 1.0 / 0.8 | yes |

Round 0 produced 103 clusters, one per paraphrase-template fragment, and recovered 0/8.
Consolidation gave 16 top-level themes (87 merges in round 1, then none), with an unassigned
fraction of 0.25%. 3 of the 16 themes are mostly planted noise. The test prints that count but
does not assert on it.

A topic counts as recovered when one final top-level theme has purity ≥ 0.9 for it and holds
≥ 50% of its sentences. The noise is 400 of 2,000 sentences: 200 from 40 unrelated templates and
200 shuffled-word sequences.

## How the threshold was reached

| Pass | Consolidation rule | E2 | Real `spotify_90d` (42,578 blocks) |
|---|---|---|---|
| 1 | Raw cosine, union-find merges at the SPEC-001 start value τ_merge = 0.85; single-template noise | 8/8 | **Collapsed:** 28 sensible round-0 clusters chained into 1 theme |
| 2, pre-registered | Mean-centred space; greedy highest-first centroid linkage; every merged centroid must stay ≥ τ to each founding centroid; τ_merge = 1/√2; varied noise | **3/8** (under-consolidated, 37 themes) | 22 themes, largest 8.7% of blocks |
| 2, one post-hoc value | Same, with centred τ_merge = τ_adopt = 0.6 | **8/8** | 20 themes, largest 8.7%, 12 children |

- **Why pass 1 collapsed:** bge-small embeddings are anisotropic. The mean block embedding has
  norm 0.78, and round-0 centroids of unrelated Spotify topics have median raw cosine 0.80 (max
  0.96). Union-find over pairs ≥ 0.85 linked every cluster into one component. Raw adoption at 0.6
  was effectively unconditional: 99.9% of random blocks cleared it.
- **Why 0.6:** it was the only alternative tried, and it was declared before running. It applies
  S5.2's own adoption bar ("close enough to belong to a theme") to merges, so the centred space
  uses one similarity standard for both.
- **Sensitivity (diagnostic only, nothing retuned):** recovery by centred τ_merge on seeds 42, 7
  and 3. The largest centred similarity between centroids of different topics is 0.429.

  | τ_merge | Topics recovered |
  |---|---|
  | 0.5 | 8/8 |
  | 0.55 | 8/8 |
  | 0.6 | 8/8 |
  | 0.65 | 6/8 |
  | 0.7 | 3/8 |

  0.6 sits at the top of a stable range.
- **A second seed is a repeatability check, not held-out data.** `make_corpus(7)` shares all 1,600
  topic sentences and the 200 template-noise sentences with seed 42; only the shuffled-word noise
  and the row order differ. It also gives 8/8, with 17 themes.

## What E2 can and cannot show

- E2 detects a threshold that is too **high**: under-merging, as with 1/√2. Different planted
  topics never get closer than 0.43, so it cannot detect over-merging anywhere between 0.43 and
  0.6. The only evidence against over-merging is real data. The collapse regression is guarded by
  `test_centered_anisotropy_and_stored_centroid_contract`.
- Stable ids: shuffled `block_ids.txt` order gives byte-identical output
  (`test_ids_stable_across_runs`). On real data, two fresh-process runs on `spotify_90d` gave an
  identical `themes.jsonl` at 1/√2 (SHA-256 `5069e2bc…`). At the 0.6 default, two fresh-process runs in a scratch data directory and the live run all gave SHA-256 `c4b6c9a6…`.

## Real data at the default (sanity check, not part of the bar)

| Dataset | Blocks | Top-level themes | Children | Largest theme | Unassigned | Round 0 / total (s) |
|---|---:|---:|---:|---:|---:|---:|
| `spotify_90d` | 42,578 | 20 | 12 | 8.7% | 24.7% | 35.2 / 36.0 |
| `spotify_6w` | 19,923 | 18 | 17 | 11.9% | 29.5% | 25.1 / 25.5 |

- **The themes are recognisable:** ads (several wordings, one parent with 3 children), Premium
  pressure and paywalled song choice, update-related "won't open / login" failures, the new
  widget regression, shuffle repeats, AI DJ, podcast glitches, "bad app" sentiment, praise
  variants, and two language-led groups (romanised Hindi; Spanish/Portuguese).
- **Unassigned blocks** (about a quarter) are mostly longer reviews that touch several topics:
  median 20 words, against 13 for assigned blocks. Their best centred cosine has a median of 0.42,
  and τ_adopt = 0.6 in the centred space is stricter than the raw 0.6 was. Theme sizes and trust
  corroboration therefore undercount mentions; the demo should show the unassigned share rather
  than lower τ_adopt after the fact. The follow-up is to segment many-topic reviews into separate
  blocks (PLAN-004).

## Proposed SPEC-001 S5.2 amendment (owner decision)

Compute merge and adopt similarities in the mean-centred, re-normalised embedding space, and
merge greedily highest-first under centroid linkage with the every-founder constraint. With that
constraint, some pairs ≥ τ_merge are deliberately left unmerged. Use centred τ_merge = τ_adopt =
0.6, noting that it was chosen after the pre-registered 1/√2 failed. Raw mode (0.85) stays
selectable with `Settings(consolidation_space="raw")`.

## 2026-10-21 — owner decision R3 re-run

Production now uses exact cosine kNN into UMAP plus the fixed 10% HDBSCAN size cap. The
unchanged 2,000-text E2 fixture **passes: 8/8 recovered, minimum topic purity 1.000000,
coverage 0.8–1.0, 15 final top-level themes; full theme payloads and stable ids match across
two runs** (22.162 s for both clustering/build runs, excluding encoding). Original purity,
coverage and recovery bars are unchanged. No network or real processed-data writes.

Evidence: `data/cache/e9/third-attempt/e2-production.log`; implementation, commands and E9
results are in `2026-10-21-eval-e9-reproducibility.md`, "Third attempt: owner decision R3".
The separate Gaussian-blob diagnostic regresses to 6/8 under the fixed cap. Each blob is
exactly the cap, so HDBSCAN rejects it whole once noise attaches. The test keeps its old
assertions on the old settings and pins the production result at ≥ 6/8. E2's own fixture
does not exercise the cap: its largest round-0 cluster is about 40 blocks, against a cap of
200. The cap's risk to compact topics above 10% of the blocks is in the E9 record's third-attempt
Review notes. The `tests/test_config.py` snapshot was updated by the orchestrator.
