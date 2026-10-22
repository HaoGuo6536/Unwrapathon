---
id: SPEC-001
type: spec
title: Attributable theme tracker prototype
status: LIVE
created: 2026-10-20
updated: 2026-10-21
owner: Hao Guo
supersedes: none
superseded_by: none
source: docs/plans/active/UNWRAPATHON_PROTOTYPE_SPEC.md
archived: none
---

# SPEC-001 — Attributable theme tracker prototype

> Status: LIVE since 2026-10-20. See [../index.md](../index.md).
> Event: Unwrapathon (Unwrap.ai student hackathon), 2026-10-23 to 2026-10-25, 36 hours
> (UCSB / Cal Poly SLO / Westmont). Implementation plans: §6.

Requirement labels used throughout and cited by the plans: **D1–D6** data model (§2.4),
**S1–S10** pipeline stages (§2.5), **E1–E6** evaluation pass bars (§2.6).

Acronyms used here: LLM (large language model), API (application programming interface),
kNN (k-nearest-neighbour), UMAP (Uniform Manifold Approximation and Projection), HDBSCAN
(Hierarchical Density-Based Spatial Clustering of Applications with Noise), EMA (exponential
moving average), UI (user interface), JSONL (JSON Lines), UUID (universally unique
identifier), NFC (Unicode Normalization Form C), FPR (false positive rate), CPU (central
processing unit), GPU (graphics processing unit). From the reference repo: HDRS (the
UT-DOM hierarchical diffusion reasoning spine), SAI (its sparse attention interface), FGDN
(fine-grained gated decay network memory), EGKS (evidence-grounded knowledge store).

---

## 1. Subject and scope

This spec governs a small, demo-able system that takes a large pile of public text
(app-store reviews, YouTube comments, customer-support tweets, subreddit posts), finds the
themes in it, tracks which themes are **emerging** over time, labels each theme with an LLM,
and — the part that matters — makes every label **attributable**: each insight carries the
record IDs it was built from, the verbatim quotes that support it, and a verifier badge that
was computed mechanically, not asserted by the model.

It is the surviving, buildable form of an earlier idea: training a small HDRS diffusion
reasoner (xLSTM/FGDN memory, cross-block SAI) to "denoise" text into themes. That idea was
assessed on 2026-10-20 as infeasible for a 36-hour event (no theme-labelled training data,
launch-bound throughput, cross-block SAI measured worse on 3/3 seeds, graph-SAI has no
forward pass). What maps one-to-one onto conventional components is kept; the mapping is
made explicit in §4.2 so the pitch can still tell that story honestly.

**In scope:** everything needed for a working demo on one laptop plus one LLM API key.

### 1.1 Not covered (non-goals)

- **No HDRS / diffusion model training.** No denoising objective, no byte model, no GPU runs.
- **No import of UT-DOM code.** Not EGKS, not FGDN, not the HDRS spine. Contracts are
  re-implemented by hand (§2.4); the FGDN *idea* is re-derived as a ~40-line module (S6).
  The one exception is S6.4's real FGDN run, which happens only from a separate clone outside
  this repo (approved 2026-10-21).
- **No cross-block SAI / graph-SAI.** The "blocks connected through SAI" idea becomes a plain
  kNN graph over block embeddings (S4).
- **No learned trust scorer.** Trust dimensions are hand-set formulas (S9) and are labelled
  as such in the UI. Do not describe them as learned.
- **No private or company data.** Public sources only (§2.3).
- **No production hardening.** Single process, local files, no auth.
- **Not a schedule.** Sequencing and the 36-hour event timetable live in the plans (§6),
  chiefly PLAN-011.

---

## 2. Intended behaviour

### 2.1 Goal and demo story

**One-sentence goal.** "Point it at a public feedback stream; in under a minute it tells
you what people are talking about, what is *newly* rising, and proves every claim with
verbatim quotes you can click through to the source."

**What the judges see (3-minute demo).**

1. Pick a dataset (e.g. one well-known app's Google Play reviews, last 90 days).
2. A ranked list of themes appears, each as an **insight card**: label, one-paragraph
   summary, record count, a sparkline of theme strength over time, and 3–5 quotes.
3. Each quote shows a **✓ verified** badge (verbatim substring of a record that belongs to
   this theme) and links to the original post/review. A card whose label failed
   verification is shown greyed with the failure reason — the system never hides failures.
4. An **Emerging** tab shows themes whose current-bucket strength has outrun their decayed
   memory: "complaints about X are 3× their 30-day baseline".
5. A question box ("what changed this week about parking?") returns a filtered report built
   from the same verified evidence (the *dynamic reporting* theme).

### 2.2 Architecture

```
 sources ──► ingest ──► dedupe ──► segment ──► embed ──► kNN graph
 (reviews,  (records   (sha256 +  (blocks)   (bge-small  (k=15,
  YouTube,   with       near-dup)              /MiniLM)    cosine)
  Kaggle,    provenance)                                     │
  Reddit)                                                    ▼
                                                   iterative theme
                                                   consolidation
                                                   (HDBSCAN rounds)
                                                             │
                     ┌───────────────────────────────────────┤
                     ▼                                       ▼
            temporal gated memory                    LLM labelling
            (per-theme decayed state,                (label + summary +
             emerging score, softmax readout)         cited IDs + quotes)
                     │                                       │
                     │                                       ▼
                     │                                   VERIFIER
                     │                          (ID ∈ theme, quote ⊂ record)
                     │                                       │
                     └───────────────► insight cards ◄───────┘
                                       + trust breakdown
                                       + report / Q&A
```

### 2.3 Data sources

All public. **Primary source: Google Play reviews of one well-known app.** It needs no key or
approval, and a test pull on 2026-10-21 returned same-day reviews. Every other source is
optional. Reddit closed self-service API access in November 2025 (new apps need approval under
its Responsible Builder Policy), so it cannot be relied on before the event.

| Source | Role | Access | Unit record | Timestamp | Notes |
|---|---|---|---|---|---|
| Google Play reviews (one well-known app) | **primary** | `google-play-scraper` (no key); Apple's public iTunes RSS reviews feed (no key, ~500 most recent only) or a Kaggle dump as extras | one review | review `at` date | mirrors Unwrap's own homepage demo; fields include `appVersion`, so a release can be lined up against emerging themes |
| Steam user reviews (one game) | optional | Valve's `IUserReviewsService/GetAppReviews` Web API (no key; replaces the deprecated `store.steampowered.com/appreviews`), via `scripts/pull_steam.py` | one review (BBCode stripped to the text the page shows) | `timestamp_created` | a 2026-10-21 test pull of Cyberpunk 2077 gave ~180 English reviews a day, ~120 after the 20-char floor, so pick a busy game; `total_matching` lets the adapter detect a truncated pull; `source_uri` is the game's review list unless `--profile-links`, which links the review itself but stores the author's public steamid; the keyless `ISteamNews/GetNewsForApp` feed gives patch dates to line up against emerging themes |
| YouTube comments (one channel or a few videos) | optional | YouTube Data API v3 `commentThreads.list` | one comment | `publishedAt` | needs API key, generous quota |
| Kaggle "Customer Support on Twitter" | optional | Kaggle CLI download | one tweet (customer side) | tweet timestamp | fits a SupportIQ-style angle; verify availability |
| Reddit (e.g. r/UCSantaBarbara, r/UCLA, r/CalPoly) | optional, only if API access is approved | PRAW with OAuth script app | post or top-level comment | `created_utc` | relatable demo data; last year's winner used this |

**Ingestion contract.** Every source adapter yields `RawItem(source_type, source_uri,
external_id, author_hash, text, source_timestamp, metadata)`. `author_hash` is a salted
hash; raw usernames are never stored. The adapter is the only place that knows the API.

**Caching.** Raw pulls are written once to `data/raw/<source>/<date>.jsonl` and never
re-fetched during a demo. The demo runs fully offline from cache.

### 2.4 Data model (D1–D6)

Re-implemented by hand. Field names are kept close to the EGKS `EvidenceRecord` /
`TrustBreakdown` / `VerificationVerdict` contracts (reference repo
`src/knowledge/egks/contracts.py`, lines 39–135 and 413–430) so the two can be compared, but
nothing is imported.

**D1 `EvidenceRecord`**

| Field | Type | Source | EGKS counterpart |
|---|---|---|---|
| `record_id` | UUID | generated | `record_id` |
| `source_type` | enum {reddit, app_store, youtube, twitter_support, steam} | adapter | `source_type` |
| `source_uri` | str (permalink) | adapter | `source_uri` |
| `content` | str (normalised, see S1) | adapter | `content` |
| `content_raw` | str (original text, for verbatim matching) | adapter | — |
| `content_hash` | sha256 hex of normalised content | ingest | `content_hash` |
| `timestamp_source` | float (unix) | adapter | `timestamp_source` |
| `timestamp_ingested` | float | ingest | `timestamp_ingested` |
| `provenance` | `{adapter, adapter_version, fetched_at, external_id}` | ingest | `provenance` |
| `embedding` | float32[d] (stored separately, keyed by id) | embed | `embedding` |
| `trust` | `TrustBreakdown` | S9 | `trust_breakdown` |
| `blocks` | list[`Block`] | segment | — |

**D2 `Block`** — `block_id`, `record_id`, `ordinal`, `char_start`, `char_end`, `text`,
`embedding`, `theme_id` (nullable; `None` = noise). A short record (one review, one tweet) is
a single block. Blocks are what get embedded, graphed and clustered; records are what get
cited.

**D3 `Theme`**

| Field | Meaning |
|---|---|
| `theme_id` | stable across rounds (hash of sorted founding block ids) |
| `member_block_ids`, `member_record_ids` | membership after the final round |
| `centroid` | mean of member block embeddings, L2-normalised |
| `parent_theme_id` | for the drill-down hierarchy (S5.3) |
| `bucket_counts` | `dict[bucket_index → int]` distinct records per time bucket |
| `state` | `TemporalState` (S6) |
| `label` | `ThemeLabel` or `None` |
| `verification` | `VerificationResult` or `None` |

**D4 `ThemeLabel`** (LLM output, structured) — `label` (≤ 8 words), `summary` (≤ 60 words),
`citations: list[{record_id, quote}]` (3–5 items), `confidence` (model self-report,
displayed but never used as a gate).

**D5 `VerificationResult`** — `verdict ∈ {VERIFIED, PARTIAL, REJECTED}`, `checked: int`,
`passed: int`, `failures: list[{record_id, quote, reason}]` with `reason ∈ {ID_NOT_IN_THEME,
ID_UNKNOWN, QUOTE_NOT_VERBATIM, QUOTE_TOO_SHORT}`, `explanation: str`.

**D6 `TrustBreakdown`** — six floats in [0,1] plus a weighted total, same dimension names as
EGKS (S9).

### 2.5 Pipeline stages (S1–S10)

**S1 Ingest and dedupe**

1. **Normalise** text: NFC, collapse whitespace, strip zero-width chars, keep case and
   punctuation (quotes must stay verbatim-matchable against the *original*, so store both
   `content` (normalised) and `content_raw`).
2. **Exact dedupe**: `content_hash = sha256(content)`; drop records whose hash already
   exists, keep a `duplicate_of` pointer for the count. (Same approach as EGKS
   `ingestion.py:87–109`.)
3. **Near-dupe** (after embedding): records whose embedding cosine ≥ 0.97 with an earlier
   record are marked `near_duplicate_of` and excluded from *counts* but kept as evidence.
   Reposts and copy-pasted reviews otherwise inflate theme sizes. **Non-Latin exception**
   (amended 2026-10-21): when either text is mostly non-Latin (share of letters outside the
   Latin script above 0.5 by default), the pair collapses only on exact duplicates (step 2),
   never on embedding similarity. The English-only embedder (S3) places unrelated non-Latin
   texts above 0.97: they are 0.6% of records but were 2.8% of near-duplicate pairs (E1 record).
4. **Minimum length**: drop records under 20 characters after normalisation.

*Acceptance.* Re-ingesting the same cache produces zero new records. A planted duplicate is
caught by step 2; a planted paraphrase with one word changed is caught by step 3.

**S2 Segmentation into blocks**

- Records ≤ 280 chars → one block.
- Longer records → split on paragraph breaks, then on sentence boundaries, merging adjacent
  sentences until each block is 40–300 chars. Keep `char_start/char_end` into `content` so
  a block can always be shown in context.
- Target: 1–6 blocks per record; log the distribution.

**S3 Embedding**

- Model: `BAAI/bge-small-en-v1.5` (384-d) by default; `all-MiniLM-L6-v2` as the fallback if
  download or speed is a problem. Both run on CPU at > 500 blocks/s batched. Both are
  English-only, so near-duplicate marking skips mostly non-Latin text (S1 step 3).
- L2-normalise; store as float32 `.npy` keyed by block id in `data/cache/embeddings/`.
- Cache by `(model_name, content_hash)` so a re-run never re-embeds.

**S4 Block graph**

- kNN with k = 15, cosine similarity, exact search (brute-force matrix multiply is fine up
  to ~100k blocks; switch to `hnswlib` only if needed).
- Edge weight = cosine similarity; drop edges < 0.5.
- Optional mutual-kNN pruning for cleaner clusters.
- Stored as a `networkx.Graph` and as a scipy sparse matrix (the latter is what clustering
  consumes).

**S5 Iterative theme consolidation ("denoising rounds")**

- **S5.1 Round 0** (amended 2026-10-21, owner decision R3). UMAP (n_components = 10,
  n_neighbors = 15, metric = cosine), fed the **exact** cosine kNN of the unit block vectors
  (S4 neighbours, self first) instead of UMAP's approximate search → HDBSCAN
  (min_cluster_size = max(8, 0.5% of blocks), min_samples = 5, EOM selection) with a
  **size cap of 10% of the blocks** (`max_cluster_size = max(1, ⌊0.1 n⌋)`). The cap is
  skipped when it falls below min_cluster_size, which happens only under 80 blocks, where it
  would forbid every cluster. Noise label −1 stays noise. The cap stops round 0 collapsing
  most blocks into one mega-cluster (the uncapped search did so on 2/10 and 6/10 tiny-noise
  seeds). **Cap guard** (amended 2026-10-21, owner decision R6): a cluster that HDBSCAN
  rejects only because it exceeds the cap, and that has no selected descendant, is kept as a
  cluster. Walking the condensed tree bottom-up, these are exactly the over-cap leaves, so a
  compact topic larger than 10% of the blocks is no longer lost as noise, while a collapse
  node with selectable sub-clusters stays split. Reproducibility is gated on same-machine
  cold/warm sameness; under input noise, a collapse guard holds (every seed: the largest
  final top-level theme ≤ 20% of assigned blocks, and the theme count within ±25% of the
  control), and the perturbation ARI (about 0.7) is reported, not gated.
  Alternative when UMAP is too slow: label propagation on the kNN graph (S4) seeded by
  HDBSCAN on a 20% sample.
- **S5.2 Rounds 1..R** (amended 2026-10-21 to the shipped design). Similarities are computed
  in the **mean-centred, re-normalised** embedding space: subtract the mean block vector, then
  L2-normalise. Raw bge-small vectors are anisotropic, and in raw space merging every pair at
  0.85 chained 28 sensible clusters into one theme (E2 record). Each round: (1) compute cluster
  centroids; (2) merge greedily, highest-similarity pair first, under centroid linkage, and
  accept a merge only if the merged centroid stays ≥ τ_merge to the centroid of **every
  founding cluster** it contains, so themes cannot chain (some pairs ≥ τ_merge are
  deliberately left unmerged); (3) re-assign noise blocks to the nearest centroid if the
  centred cosine ≥ τ_adopt, otherwise they stay noise; (4) stop when no merges and < 1% of
  blocks changed cluster, or after R = 5 rounds. **τ_merge = τ_adopt = 0.6** (centred). This
  value was chosen after the pre-registered 1/√2 failed E2 (3 of 8 topics recovered), so it is
  post-hoc; it was the only alternative tried and was declared before running. Raw mode
  (τ_merge 0.85, τ_adopt 0.6) stays selectable with `Settings(consolidation_space="raw")`.
  "Strong" themes have ≥ `min_records` distinct records (default 10) after near-dupe
  exclusion.
- **S5.3 Hierarchy.** Keep the pre-merge clusters as children of the merged theme so the UI
  can drill from "housing" into "lease scams" / "rent increases". Record `parent_theme_id`.

*Acceptance.* On a synthetic corpus of 8 planted topics × 200 paraphrased sentences + 20%
random noise, round R recovers ≥ 7 of 8 topics with purity ≥ 0.9. Theme ids are stable
across two runs on the same cache.

**S6 Temporal gated memory (the FGDN-inspired part)**

This is where the novelty budget goes. It is deliberately tiny.

- **S6.1 Inputs.** Bucket the records of each theme by `timestamp_source` into fixed buckets
  (default: 1 day for every source; app reviews were 1 week until 2026-10-21, see §5). For theme *i* and bucket *t*, the
  observation is the **share** `x_{i,t} = n_{i,t} / N_t` (distinct records in the theme ÷
  all records in the bucket). Share rather than raw count removes overall traffic swings.
- **S6.2 State update.** One scalar state per theme (optionally a small vector if the
  centroid is tracked too):

  ```
  a_{i,t} = sigmoid( w · f_{i,t} + b )            # gate in (0,1), per theme per bucket
  s_{i,t} = a_{i,t} * s_{i,t-1} + (1 - a_{i,t}) * x_{i,t}
  ```

  `f_{i,t}` = `[x_{i,t}, s_{i,t-1}, x_{i,t} - s_{i,t-1}, log(1 + N_t),
  gap_since_last_nonzero]`. `b` is initialised to **2.0** so `sigmoid(b) ≈ 0.88`: the memory
  is biased toward retention at init, exactly as FGDN's `decay_bias_init = 2.0` (reference
  repo `src/memory/fgdn/fgdn_config.py:137`, `fgdn_core.py:181–196`). A theme that stops
  appearing fades at ~12 % per bucket; a theme that keeps recurring pins. With `w = 0` this
  is a plain EMA with α = 0.12 — the **baseline** the learned gate must beat.

  **Emerging score.** `e_{i,t} = (x_{i,t} - s_{i,t-1}) / (s_{i,t-1} + ε)` — current share
  relative to decayed memory, reported as "(e + 1)× its baseline". Flag **Emerging** when
  `e_{i,t} ≥ 1` (current share at least 2× the decayed memory; `Settings.emerging_threshold`)
  and `n_{i,t} ≥ 5` for two consecutive buckets. Amended 2026-10-21 from `e ≥ 2`, which needs
  about 3× the base share and so missed the 2× events that S6.4 labels (E3 record); **Fading** when
  `s_{i,t} < 0.25 · max_τ≤t s_{i,τ}`.
- **S6.3 Readout.** `rank_i = softmax_i( log(1 + s_{i,t}) + λ · max(0, e_{i,t}) )` with
  λ = 0.5 by default; this is the ranked theme list on the main view. The Emerging tab sorts
  by `e_{i,t}` alone.
- **S6.4 Training the gate (CPU, minutes).** Synthetic series: K themes with
  piecewise-constant base rates, injected spikes (step, ramp, one-bucket blip), traffic
  swings in `N_t`, and Poisson sampling. Label each bucket `emerging ∈ {0,1}` by the
  generator's ground truth (a spike ≥ 2× base that persists ≥ 2 buckets). Train `w, b` by
  logistic loss on `e_{i,t} ≥ 1` vs label, or directly on a binary head over `[s, x, e]`.
  Compare against the α = 0.12 EMA baseline and a z-score detector; report precision/recall
  and detection delay. The gated version is expected to win on blips-vs-steps (it should
  learn to ignore one-bucket blips by raising `a` when the gap feature is large).

  *Optional second experiment (approved 2026-10-21, PLAN-013 Part C):* run the real FGDN
  layer (reference repo `src/memory/fgdn/fgdn_core.py`, standalone PyTorch, CPU-capable)
  over the per-bucket sequence of theme-centroid embeddings. This is the only place the
  reference repo's code is executed. It runs from a clean clone pinned at a recorded commit,
  in a runner outside this repo with its own `torch` environment; this repo writes and reads
  `.npz` files only, never imports the clone or the runner, and never vendors its code.

*Acceptance.* On held-out synthetic series: recall ≥ 0.9 and detection delay ≤ 1 bucket after
onset on **guard-eligible** persistent spikes, the ones the `n ≥ 5` two-bucket guard can see:
observed count ≥ `emerging_min_n` = 5 at onset and onset + 1. Recall on events whose *expected*
count meets that floor, and recall over all events, are reported alongside. FPR ≤ 0.1 on
blips. Scoped 2026-10-21: the `n ≥ 5` two-bucket guard caps any detector at 0.54 recall over
all events (E3 record). Eligibility corrected the same day from expected to observed counts:
with expected counts even a label-aware detector that obeys the guard reaches only 0.86–0.89
(pooled over 40 seeds), so the bar could not be met. On real data: the top-3 Emerging themes for a
known week make sense to a human (e.g. finals week → "study spaces", move-in → "parking").

**S7 LLM labelling**

- **Provider switch.** `Settings.label_provider ∈ {gemini, anthropic}`. **Gemini is the
  default** (owner decision, 2026-10-21: the project has a Gemini API key on the Google free
  developer tier and no Anthropic key).
  - **Gemini (default).** `google-genai` SDK; `gemini-3.8-flash` for labelling and
    `gemini-3.5-flash-lite` for bulk relabelling passes. Thinking level `low` by default.
    Structured output via `response_mime_type="application/json"` plus `response_json_schema`
    with the D4 schema, so the response is parsed, not regexed. The system rules go in
    `system_instruction`. Gemini has no server-side fallback chain, so a safety block on one theme
    is recorded as a refusal for that theme and never kills the batch. Prompt caching is implicit
    (no `cache_control`); keep the static system rules first so repeated prefixes can be reused.
    HTTP 429 (quota) is retried with backoff and, if it persists, recorded per theme. Verified on
    2026-10-21 against the project's key: both models return D4-shaped JSON with 3 citations.
  - **Anthropic (selectable).** Anthropic SDK, `claude-opus-5-5` by default; `claude-haiku-5-5`
    for bulk relabelling passes if cost or latency bites. Adaptive thinking (the default) with
    `output_config.effort` set explicitly (`medium` is enough for labelling). Include
    `fallbacks: "default"` with the server-side-fallback beta header so a safety refusal on one
    theme does not kill the batch. No forced `tool_choice`; the 5.5 models reject it.
    **Structured outputs** (`output_config.format`) with the D4 schema so the response is
    parsed, not regexed.
- **Input per theme.** The theme's top-N member records by centroid proximity (N = 25,
  truncated to ~6k tokens), each prefixed by its `record_id`, plus the bucket histogram and
  the parent theme label if any. Instruction: label, summary, 3–5 citations where each quote
  is **copied character-for-character** from one listed record, never paraphrased, never
  spanning two records, ≥ 25 characters.
- **Prompt caching.** The system prompt and output schema are static; they go first (on the
  Anthropic path they are marked with `cache_control`). Theme content varies and goes after them.
- **Batching.** All themes labelled concurrently with a small semaphore (4–8). The Message
  Batches API halves cost for one-shot overnight runs over many datasets; not needed for the
  demo.
- **Auxiliary signal only.** The API's `citations` feature (document blocks with
  `citations: {enabled: true}`, returning `cited_text` + `char_location`) may be enabled to
  make quoting more reliable, but it is **not** the verifier. S8 runs regardless and is the
  only thing that sets the badge.

**S8 Verifier (the one that matters)**

Pure function, no model, ~40 lines, fully unit-tested. For each citation in a `ThemeLabel`:

1. `record_id` must parse and must exist → else `ID_UNKNOWN`.
2. `record_id ∈ theme.member_record_ids` → else `ID_NOT_IN_THEME`.
3. `len(quote) ≥ 25` → else `QUOTE_TOO_SHORT`.
4. `quote` must be a **verbatim substring** of `record.content_raw` after *only* the
   following normalisation on both sides: NFC, collapse runs of whitespace to one space,
   map curly quotes/apostrophes to straight ones. No case folding, no stemming, no fuzzy
   match → else `QUOTE_NOT_VERBATIM`.

Verdict: `VERIFIED` if all pass and ≥ 3 passed; `PARTIAL` if ≥ 1 passed; `REJECTED`
otherwise. On `PARTIAL`/`REJECTED`, the label call is retried once with the failure list
appended ("these quotes were not verbatim; copy exactly"). Both attempts are stored.

**UI rule.** Only `VERIFIED` quotes get the ✓ badge. `PARTIAL` cards show the passing
quotes and list the failures. `REJECTED` cards are shown greyed with the reason. Nothing is
silently dropped.

*Acceptance.* Adversarial test set: paraphrased quotes, quotes with a word dropped, quotes
from a record in a *different* theme, quotes spanning two records, fabricated IDs. All must
be caught. Verbatim quotes with different whitespace/curly quotes must pass.

**S9 Trust breakdown (hand-set, labelled as such)**

Same six dimensions as EGKS `TrustBreakdown`; formulas are explicit and shown on hover.

| Dimension | Formula (theme level) | Note |
|---|---|---|
| `source_reliability` | per-source constant: Kaggle 0.8, app store 0.7, Steam 0.7, Reddit 0.6, YouTube 0.5 | hand-set; Steam equals app store (store reviews from account holders, with ownership and playtime, offset by joke reviews and review bombs) |
| `temporal_freshness` | `exp(-age_days / 30)` of the median record | |
| `corroboration` | `1 - exp(-distinct_records / 20)` | cluster size after near-dupe exclusion |
| `citation_quality` | `passed / checked` from the verifier | the only mechanically grounded one |
| `internal_consistency` | mean pairwise centroid cosine of member blocks | cluster tightness |
| `provenance_integrity` | fraction of members with a resolvable `source_uri` | |

Total = weighted mean with weights `[0.15, 0.15, 0.2, 0.3, 0.1, 0.1]`. The UI labels the
total "heuristic trust (hand-set weights)".

**S10 Report, UI and Q&A**

- **Backend**: FastAPI serving `/themes`, `/themes/{id}`, `/emerging`, `/records/{id}`,
  `/ask`. All computation is pre-run into `data/processed/<dataset>/run.json`; the API only
  reads it, so the demo cannot stall on a model call.
- **Frontend**: React + TypeScript; Streamlit fallback (see §3.2).
- **Insight card**: label, summary, record count, sparkline of `s_{i,t}`, emerging badge,
  3–5 quotes with ✓ badges and source links, trust breakdown on hover, drill-down to child
  themes.
- **`/ask`**: embed the question, pick the top-k themes by centroid cosine (and the
  requested time window if the question names one), hand their *verified* evidence to the
  LLM with the same quoting rules, run the same verifier, render the answer as a card. The
  evidence pool is the records cited by passing citations in the final verification of each
  selected theme **and of its child themes**, each shown with its record date so time-window
  questions can be answered; the window filter applies to those dates (amended 2026-10-21).
  No retrieval outside the verified set.

### 2.6 Evaluation pass bars (E1–E6)

Results are recorded in `docs/records/` with the date and the commit hash.

| ID | Component | Test | Pass bar |
|---|---|---|---|
| E1 | Dedupe | planted exact + paraphrase dupes | both caught; re-ingest adds 0 |
| E2 | Clustering | 8 planted topics + 20% noise | ≥ 7 recovered, purity ≥ 0.9, stable ids |
| E3 | Temporal gate | synthetic spikes/blips/ramps | on guard-eligible persistent events (observed n ≥ 5 at onset and onset + 1): recall ≥ 0.9, delay ≤ 1 bucket (expected-count and all-event recall reported); FPR ≤ 0.1 blips; beats EMA baseline |
| E4 | Verifier | adversarial citation set (S8) | 100% of bad citations caught, 100% of good pass |
| E5 | Labelling | 20 themes on real data | ≥ 80% `VERIFIED` after one retry |
| E6 | End-to-end | cold start from cache | **informational** (since 2026-10-21): report the time to cards for about 20k blocks and the machine used; no pass bar (was ≤ 60 s on a laptop CPU) |

---

## 3. Constraints and non-negotiables

`DOCUMENTATION/` does not exist yet, so there are no `HIGHLEVEL` sections to link.

### 3.1 Hackathon rules

Libraries, API keys and throwaway learning prototypes are normally allowed; pre-written
project code often is not. Everything built from this spec before 2026-10-23 is for learning
the workflow and de-risking the plumbing. The official rules must be re-read before reusing
any of it at the event.

### 3.2 Tech stack

| Layer | Choice | Fallback |
|---|---|---|
| Language | Python 3.11+ | — |
| Embeddings | `sentence-transformers` with `BAAI/bge-small-en-v1.5` | `all-MiniLM-L6-v2` |
| Clustering | `umap-learn` + `hdbscan` | scikit-learn `AgglomerativeClustering` + label propagation on the kNN graph |
| Graph | `networkx` + `scipy.sparse` | — |
| Temporal gate | `numpy` (+ `torch` only if the S6.4 optional path is used) | — |
| LLM | `google-genai`, `gemini-3.8-flash` (default since 2026-10-21); `anthropic` SDK, `claude-opus-5-5` selectable | `gemini-3.5-flash-lite` / `claude-haiku-5-5` for bulk |
| API | FastAPI + uvicorn | — |
| Frontend | React + TypeScript (Vite) | Streamlit, if the frontend eats more than 4 hours at the event |
| Data | `pandas`/`polars`, JSONL on disk | — |
| Tests | `pytest` | — |

### 3.3 Module boundaries

```
src/unwrapathon/
  ingest/      # source adapters → RawItem; normalise; hash; dedupe
  embed/       # model wrapper + cache
  graph/       # kNN build, pruning, sparse export
  themes/      # HDBSCAN rounds, merge/adopt, hierarchy, stable ids
  temporal/    # bucketing, gated state, emerging score, synthetic trainer
  label/       # Anthropic client, prompt, structured schema, batching
  verify/      # the verifier (pure functions) + failure reasons
  report/      # trust breakdown, run.json writer, FastAPI app
tests/         # unit tests per module; adversarial verifier set; synthetic topics
scripts/       # pull_reviews.py, pull_steam.py / pull_reddit.py (optional), run_pipeline.py, train_gate.py
data/          # raw/ cache/ processed/  (gitignored)
web/           # React app (added at the event)
```

### 3.4 Operational constraints

- The demo runs offline from cached data on one laptop CPU; the API never calls a model at
  request time except `/ask`.
- Secrets live in `.env` (gitignored); `.env.example` holds placeholders only.
- Raw usernames are never stored (salted `author_hash` only).

### 3.5 Read-only reference repository (UT-DOM)

Reference repo: `C:\Users\Hao Guo\Documents\CodingProjects\AI Model\UT-DOM_Project`
(main at `3f286a3`, 2026-10-19). Workspace specs:
`C:\Users\Hao Guo\Documents\CodingProjects\AI Model\docs\specs\`.

**Rules.** Never edit it from this project. Never `import` it or add it to `sys.path` (the
single exception is S6.4, approved 2026-10-21: a runner outside this repo imports a separate
clone, and this repo only exchanges `.npz` files with it). Copy *shapes
and ideas* by hand and cite the path in a comment.

| Reference path | What it is | Borrowed? | How |
|---|---|---|---|
| `src/knowledge/egks/contracts.py:97–135` | `EvidenceRecord` dataclass | **shape** | D1 field names |
| `src/knowledge/egks/contracts.py:59–75` | `TrustBreakdown` six dimensions | **names** | S9 |
| `src/knowledge/egks/contracts.py:39, 413–430` | `VerificationVerdict`, `VerificationResult` | **shape** | D5 |
| `src/knowledge/egks/ingestion.py:87–109` | sha256 content hash + duplicate check | **idea** | S1 step 2 |
| `src/knowledge/egks/trust_scorer.py:43–50` | six literal trust weights | **contrast** | S9 reweights toward citation quality; register row 2a |
| `src/knowledge/egks/evidence_verifier.py:173–222` | keyword/negation heuristic verifier | **not borrowed** | §4.3 explains why |
| `src/knowledge/egks/query_encoder.py:207`, `egks_core.py:68` | `StubQueryEncoder` default (hash-seeded random vectors) | **not borrowed** | register row 2b; this project uses a real encoder from day one |
| `src/control/umo/handlers.py:528–542` | `RetrieveHandler` fabricated-evidence fallback | **not borrowed** | register row 6b; reason not to claim "EGKS blocks hallucination" |
| `src/memory/fgdn/fgdn_config.py:137` | `decay_bias_init = 2.0` | **idea** | S6.2 gate bias init |
| `src/memory/fgdn/fgdn_core.py:1–50, 181–196` | fine-grained sigmoid decay, retention-biased | **idea** | S6.2; optional direct run S6.4 |
| `src/core/spine/hdrs/hdrs_config.py:151` | `cross_block_sai: bool = False` (master flag, default off; screen21 worse 3/3 seeds) | **not borrowed** | replaced by kNN graph S4 |
| `src/memory/graph_sai/` | config, contracts, telemetry only; no forward pass | **not borrowed** | — |
| `docs/specs/HARDWIRED_CONTROL_REGISTER.md` rows 2a, 2b, 6b | hand-set / stub decision points, all 29 rows unticked as of 2026-10-20 | **context** | this project is a dry run for replacing 2b with a real encoder |
| `docs/specs/UT_DOM_V9_ADDENDUM_E_GROUNDING_LOOP.md` §7 step 3 | "Real EGKS backend … replace the hash query encoder" | **context** | same |

---

## 4. Rationale

### 4.1 Why this wins on Unwrap's own rubric

Unwrap sells auto-tagging, trend/issue detection, dashboards and a natural-language
assistant, and its marketing leans on "trustworthy AI". Last year's winner clustered
subreddit posts with MiniLM embeddings and had no evidence trail. This design reproduces the
clustering in an afternoon and spends the novelty budget on (a) the gated temporal memory
and (b) mechanical attribution. React + TypeScript is chosen because it is Unwrap's own
stack and judges will notice.

### 4.2 Mapping from the original HDRS idea to what is built

| Original idea | Built as | Why the mapping is honest |
|---|---|---|
| Segment text into blocks | Sentence/paragraph blocks (S2) | same operation |
| Blocks connected through cross-block / graph SAI | kNN graph over block embeddings (S4) | SAI was a learned sparse attention over committed block history; a kNN graph is its non-learned, inference-only analogue |
| Denoise each block to compress details into a theme, repeat until strong themes remain | Iterative cluster consolidation rounds (S5) | each round replaces members by their centroid and re-clusters; "noise" = unclustered blocks |
| xLSTM / FGDN pin recurring themes, fade stale ones | Per-theme gated exponential-decay state over time buckets (S6) | FGDN's fine-grained decay `a_t = sigmoid(·)` with retention-biased init is exactly a learned gated EMA; here it is one gate per theme |
| Softmax over theme logits | Softmax over theme strengths for the ranked readout (S6.3) | same operation |
| EGKS makes everything attributable | EGKS *contract shape* re-implemented + a real verbatim-span verifier (D1–D6, S8) | EGKS code is stub/heuristic (§3.5); the contract is what carries the attribution |

### 4.3 Why the verifier is mechanical

The reference repo's `evidence_verifier.py:173–222` judges "consistency" by keyword pairs
(`always`/`never`) and "corroboration" by shared four-letter words plus negation words. That
is not attribution and is not reproduced here. The API's own `citations` feature is an aid
to the model, not proof; only S8 sets the badge.

### 4.4 Why trust weights favour citation quality

`citation_quality` is the only mechanically grounded trust dimension, so it gets the highest
weight (0.3), unlike EGKS's `trust_scorer.py:43–50`, which gives it 0.1. Everything else is
labelled hand-set so judges cannot mistake it for a learned score.

### 4.5 Risks the design absorbs

| Risk | Design response |
|---|---|
| Reddit API access not granted in time | Reddit is no longer on the critical path: Google Play reviews are the primary source and need no credentials |
| Google Play scraping breaks or is rate-limited | pull once before the event into the offline cache; fall back to Apple's iTunes RSS feed or a Kaggle app-review dump |
| LLM paraphrases instead of quoting | structured output + explicit copy rule + verifier retry; API citations as an aid |
| HDBSCAN labels most blocks as noise | lower `min_cluster_size`, raise `τ_adopt`, or switch to label propagation |
| Themes unstable between runs | seed UMAP/HDBSCAN; derive ids from founding members |
| Emerging detector fires on traffic swings | share-based `x_{i,t}`, `log N_t` feature, two-bucket persistence rule |
| Frontend eats the schedule | Streamlit fallback, decided by event hour 22 |
| Rules forbid pre-written code | treat pre-event code as disposable; keep the spec, not the code |
| Judges probe the "trust score" | it is labelled hand-set; `citation_quality` is the only mechanical dimension and is weighted highest |

---

## 5. Open questions

| Question | Why it matters | Owner | Needed by |
|----------|----------------|-------|-----------|
| ~~Primary demo dataset: campus subreddit vs. one app's reviews?~~ **Resolved 2026-10-21:** Google Play reviews of one app are primary; Reddit is optional (§2.3). Still open: which app. | Drives which adapters (PLAN-002) must be solid and what the demo story says | Hao Guo | which app: 2026-10-23 (event hour 0) |
| ~~Frontend: React + TypeScript from the start, or Streamlit first?~~ **Resolved 2026-10-21:** both are built (PLAN-010): React + TypeScript (Vite) first, with the Streamlit fallback over the same API; topic groups are the main list, with their themes inside. | Largest schedule risk (PLAN-010) | Hao Guo | done |
| ~~Bucket size per source (day vs. week)?~~ **Resolved 2026-10-21 (PLAN-006 §9):** 1 day for Google Play reviews too. Spotify has a median of 409 countable reviews a day, 75% of theme-days reach n ≥ 5, and daily buckets match the gate's daily training series; weekly gives only 14 buckets and puts traffic far outside the training range | Sets S6.1 inputs and the emerging thresholds | Hao Guo | done |
| ~~Run the optional FGDN layer (S6.4)? Default no.~~ **Resolved 2026-10-21:** yes, from a separate clone and a runner outside this repo, exchanging `.npz` files only (PLAN-013 Part C; AGENTS.md exception). | Only path that executes reference-repo code | Hao Guo | done |
| ~~Label provider: Anthropic vs. Gemini?~~ **Resolved 2026-10-21:** Gemini by default behind a provider switch (S7). Label model measured 2026-10-21 (E5, PLAN-008): Gemini 3.8 Flash and 3.5 Flash-Lite both gave 100% `VERIFIED`; Flash stays the default and Flash-Lite (2.5× faster) is one `--model` flag away. | Cost/latency vs. `VERIFIED` rate (E5) | Hao Guo | done |

---

## 6. Plans implementing this spec

- PLAN-001 — COMPLETED 2026-10-21 — [archive/plans/PLAN-001-data-contracts-and-skeleton.md](../archive/plans/PLAN-001-data-contracts-and-skeleton.md)
- PLAN-002 — COMPLETED 2026-10-21 — [archive/plans/PLAN-002-source-adapters-and-cache.md](../archive/plans/PLAN-002-source-adapters-and-cache.md)
- PLAN-003 — COMPLETED 2026-10-21 — [archive/plans/PLAN-003-ingest-dedupe-segment.md](../archive/plans/PLAN-003-ingest-dedupe-segment.md)
- PLAN-004 — COMPLETED 2026-10-21 — [archive/plans/PLAN-004-embeddings-and-knn-graph.md](../archive/plans/PLAN-004-embeddings-and-knn-graph.md)
- PLAN-005 — COMPLETED 2026-10-21 — [archive/plans/PLAN-005-theme-consolidation.md](../archive/plans/PLAN-005-theme-consolidation.md)
- PLAN-006 — COMPLETED 2026-10-21 (E3 failed, accepted by the owner) — [archive/plans/PLAN-006-temporal-gated-memory.md](../archive/plans/PLAN-006-temporal-gated-memory.md)
- PLAN-007 — COMPLETED 2026-10-21 — [archive/plans/PLAN-007-citation-verifier.md](../archive/plans/PLAN-007-citation-verifier.md)
- PLAN-008 — COMPLETED 2026-10-21 — [archive/plans/PLAN-008-llm-theme-labelling.md](../archive/plans/PLAN-008-llm-theme-labelling.md)
- PLAN-009 — COMPLETED 2026-10-21 — [archive/plans/PLAN-009-trust-run-artifact-api.md](../archive/plans/PLAN-009-trust-run-artifact-api.md)
- PLAN-010 — LIVE — [plans/PLAN-010-insight-card-frontend.md](../plans/PLAN-010-insight-card-frontend.md)
- PLAN-011 — LIVE — [plans/PLAN-011-event-build-and-demo.md](../plans/PLAN-011-event-build-and-demo.md)
- PLAN-012 — LIVE — [plans/PLAN-012-theme-quality.md](../plans/PLAN-012-theme-quality.md)
- PLAN-013 — LIVE — [plans/PLAN-013-gate-training-and-fgdn.md](../plans/PLAN-013-gate-training-and-fgdn.md)

## 7. History

| Date | Change | By |
|------|--------|----|
| 2026-10-20 | Written as `docs/plans/active/UNWRAPATHON_PROTOTYPE_SPEC.md` (status ACTIVE). | Hao Guo |
| 2026-10-20 | Migrated to `PLANNING/specs/` as SPEC-001 by `/docs-plans`. Restructured into the spec template: sections renumbered (old §5 → D1–D6, §6 → S1–S10, §9 → E1–E6, §7/§8/§12 → §3, §11 → §4.5, §13 → §5); `content_raw` added to D1 (it was required by S1/S8 but missing from the table); the 36-hour schedule (old §10) and pre-event tasks moved to PLAN-011; work decomposed into PLAN-001 to PLAN-011. No design decision changed. | Claude (docs-plans) |
| 2026-10-21 | Primary source changed from Reddit to Google Play reviews (§2.1, §2.2, §2.3, §3 layout, §4.5, §5) because Reddit closed self-service API access; Reddit kept as an optional source. Approved by Hao Guo. | Claude |
| 2026-10-21 | S7, §3.2 and §5 amended in place: labelling goes through a provider switch with Gemini (`gemini-3.8-flash`, bulk `gemini-3.5-flash-lite`) as the default and the Anthropic path kept as specified; prompt-caching wording made provider-neutral. Owner decision by Hao Guo. | Claude |
| 2026-10-21 | Steam user reviews added as an optional source (§2.3 row, D1 `source_type` enum, S9 constant 0.7, §3.3 scripts); Google Play stays primary. Adapter `ingest/adapters/steam.py`, daily buckets like every source. Owner decision by Hao Guo. | Claude |
| 2026-10-21 | E3 and S6.2 amended (A1): recall and delay are scored on guard-eligible persistent events with all-event recall reported; Emerging fires at `e ≥ 1` (2× baseline, shown as `(e + 1)×`) to match the 2× labels; S6.4's training target follows. Owner decision by Hao Guo (`docs/records/2026-10-21-owner-decisions.md`). | Claude |
| 2026-10-21 | E6 made informational (A2): the end-to-end time is reported, not a pass bar. Owner decision by Hao Guo. | Claude |
| 2026-10-21 | S5.2 rewritten to the shipped consolidation (A3): mean-centred space, greedy centroid linkage with the every-founder guard, centred τ_merge = τ_adopt = 0.6 marked post-hoc (E2 record); raw mode kept selectable. Owner decision by Hao Guo. | Claude |
| 2026-10-21 | S1 step 3 and S3 amended (A4): mostly non-Latin texts collapse only on exact duplicates, not embedding near-duplicates (E1 record). Owner decision by Hao Guo. | Claude |
| 2026-10-21 | S10 `/ask` amended (A5): the verified evidence pool adds child themes' passing citations, and each record's date goes into the prompt for time windows. Owner decision by Hao Guo. | Claude |
| 2026-10-21 | §5 frontend and FGDN questions closed; §1.1, §3.5 and S6.4 reworded for the approved separate-clone FGDN run (A6). Owner decision by Hao Guo. | Claude |
| 2026-10-21 | E3 guard-eligibility corrected from expected to observed counts (S6 acceptance, §2.6), matching the approved wording "events the n ≥ 5 guard can see". The expected-count reading capped a label-aware guarded detector at 0.86–0.89 pooled recall, below the 0.9 bar (Opus review of PLAN-013 Part A). Expected-count recall stays reported. Orchestrator correction, listed for the owner's batched sign-off. | Claude |
| 2026-10-21 | S5.1 round 0 amended (owner decision R3): exact cosine kNN into UMAP and a 10% HDBSCAN size cap (skipped below the cluster floor), with E9 gated on cold/warm sameness plus a collapse guard and the perturbation ARI reported only. Its compact-topic risk is recorded (E9 record, third attempt). Owner decision by Hao Guo. | Claude |
| 2026-10-21 | S5.1 round 0 amended again (owner decision R6): a cluster rejected only by the 10% cap with no selected descendant (an over-cap condensed-tree leaf) is kept. E2 blobs back to 8/8; no node is rescued on either Spotify dataset or any E9 perturbation seed, so measured results are unchanged. Owner decision by Hao Guo. | Claude |
