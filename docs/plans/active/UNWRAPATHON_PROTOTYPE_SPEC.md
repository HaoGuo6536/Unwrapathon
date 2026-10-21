# Unwrapathon Prototype Spec — Attributable Theme Tracker

| Field | Value |
|---|---|
| Status | **ACTIVE** — pre-event prep spec, nothing implemented yet |
| Written | 2026-10-20 |
| Event | Unwrapathon, Oct 23–25 2026, 36 hours (UCSB / Cal Poly SLO / Westmont) |
| Owner | Hao Guo |
| Reference repo | `C:\Users\Hao Guo\Documents\CodingProjects\AI Model\UT-DOM_Project` — **read-only**, see §12 |
| Supersedes | nothing |

---

## 0. Purpose and scope

This document specifies a small, demo-able system that takes a large pile of public text
(subreddit posts, app-store reviews, YouTube comments, customer-support tweets), finds the
themes in it, tracks which themes are **emerging** over time, labels each theme with an LLM,
and — the part that matters — makes every label **attributable**: each insight carries the
record IDs it was built from, the verbatim quotes that support it, and a verifier badge that
was computed mechanically, not asserted by the model.

It is the surviving, buildable form of an earlier idea: training a small HDRS diffusion
reasoner (xLSTM/FGDN memory, cross-block SAI) to "denoise" text into themes. That idea was
assessed on 2026-10-20 as infeasible for a 36-hour event (no theme-labelled training data,
launch-bound throughput, cross-block SAI measured worse on 3/3 seeds, graph-SAI has no
forward pass). What maps one-to-one onto conventional components is kept; the mapping is
made explicit in §3 so the pitch can still tell that story honestly.

**In scope:** everything needed for a working demo on one laptop plus one LLM API key.
**Out of scope (§2):** anything that needs GPU training, the UT-DOM codebase at runtime, or
private company data.

**Hackathon-rule caution.** Libraries, API keys and throwaway learning prototypes are normally
allowed; pre-written project code often is not. Everything built from this spec before
Oct 23 is for learning the workflow and de-risking the plumbing. Re-read the official rules
before reusing any of it at the event.

---

## 1. Goal and demo story

**One-sentence goal.** "Point it at a public feedback stream; in under a minute it tells
you what people are talking about, what is *newly* rising, and proves every claim with
verbatim quotes you can click through to the source."

**What the judges see (3-minute demo).**

1. Pick a dataset (e.g. r/UCSantaBarbara last 90 days, or one app's reviews).
2. A ranked list of themes appears, each as an **insight card**: label, one-paragraph
   summary, record count, a sparkline of theme strength over time, and 3–5 quotes.
3. Each quote shows a **✓ verified** badge (verbatim substring of a record that belongs to
   this theme) and links to the original post/review. A card whose label failed
   verification is shown greyed with the failure reason — the system never hides failures.
4. An **Emerging** tab shows themes whose current-bucket strength has outrun their decayed
   memory: "complaints about X are 3× their 30-day baseline".
5. A question box ("what changed this week about parking?") returns a filtered report built
   from the same verified evidence (the *dynamic reporting* theme).

**Why this wins on Unwrap's own rubric.** Unwrap sells auto-tagging, trend/issue detection,
dashboards and a natural-language assistant, and its marketing leans on "trustworthy AI".
Last year's winner clustered subreddit posts with MiniLM embeddings and had no evidence
trail. This spec reproduces the clustering in an afternoon and spends the novelty budget on
(a) the gated temporal memory and (b) mechanical attribution.

---

## 2. Non-goals

- **No HDRS / diffusion model training.** No denoising objective, no byte model, no GPU runs.
- **No import of UT-DOM code.** Not EGKS, not FGDN, not the HDRS spine. Contracts are
  re-implemented by hand (§5); the FGDN *idea* is re-derived as a ~40-line module (§6.6).
  The one exception is discussed in §6.6.4 and is off by default.
- **No cross-block SAI / graph-SAI.** The "blocks connected through SAI" idea becomes a plain
  kNN graph over block embeddings (§6.4).
- **No learned trust scorer.** Trust dimensions are hand-set formulas (§6.9) and are labelled
  as such in the UI. Do not describe them as learned.
- **No private or company data.** Public sources only (§4).
- **No production hardening.** Single process, local files, no auth.

---

## 3. Architecture overview

```
 sources ──► ingest ──► dedupe ──► segment ──► embed ──► kNN graph
 (Reddit,   (records   (sha256 +  (blocks)   (bge-small  (k=15,
  reviews,   with       near-dup)              /MiniLM)    cosine)
  YouTube,   provenance)                                     │
  Kaggle)                                                    ▼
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

**Mapping from the original HDRS idea to what is built.**

| Original idea | Built as | Why the mapping is honest |
|---|---|---|
| Segment text into blocks | Sentence/paragraph blocks (§6.2) | same operation |
| Blocks connected through cross-block / graph SAI | kNN graph over block embeddings (§6.4) | SAI was a learned sparse attention over committed block history; a kNN graph is its non-learned, inference-only analogue |
| Denoise each block to compress details into a theme, repeat until strong themes remain | Iterative cluster consolidation rounds (§6.5) | each round replaces members by their centroid and re-clusters; "noise" = unclustered blocks |
| xLSTM / FGDN pin recurring themes, fade stale ones | Per-theme gated exponential-decay state over time buckets (§6.6) | FGDN's fine-grained decay `a_t = sigmoid(·)` with retention-biased init is exactly a learned gated EMA; here it is one gate per theme |
| Softmax over theme logits | Softmax over theme strengths for the ranked readout (§6.6.3) | same operation |
| EGKS makes everything attributable | EGKS *contract shape* re-implemented + a real verbatim-span verifier (§5, §6.8) | EGKS code is stub/heuristic (§12); the contract is what carries the attribution |

---

## 4. Data sources

All public. Get credentials **before** the event; Reddit API approval can take days.

| Source | Access | Unit record | Timestamp | Notes |
|---|---|---|---|---|
| Reddit (e.g. r/UCSantaBarbara, r/UCLA, r/CalPoly) | PRAW with OAuth script app | post or top-level comment | `created_utc` | relatable demo data; last year's winner used this |
| App-store reviews (one well-known app) | `app-store-scraper` / `google-play-scraper` style libraries, or a Kaggle dump | one review | review date | mirrors Unwrap's own homepage demo |
| YouTube comments (one channel or a few videos) | YouTube Data API v3 `commentThreads.list` | one comment | `publishedAt` | needs API key, generous quota |
| Kaggle "Customer Support on Twitter" | Kaggle CLI download | one tweet (customer side) | tweet timestamp | fits a SupportIQ-style angle; verify availability |

**Ingestion contract.** Every source adapter yields `RawItem(source_type, source_uri,
external_id, author_hash, text, source_timestamp, metadata)`. `author_hash` is a salted
hash; raw usernames are never stored. The adapter is the only place that knows the API.

**Caching.** Raw pulls are written once to `data/raw/<source>/<date>.jsonl` and never
re-fetched during a demo. The demo runs fully offline from cache.

---

## 5. Data model

Re-implemented by hand. Field names are kept close to the EGKS `EvidenceRecord` /
`TrustBreakdown` / `VerificationVerdict` contracts (reference repo
`src/knowledge/egks/contracts.py`, lines 39–135 and 413–430) so the two can be compared, but
nothing is imported.

### 5.1 `EvidenceRecord`

| Field | Type | Source | EGKS counterpart |
|---|---|---|---|
| `record_id` | UUID | generated | `record_id` |
| `source_type` | enum {reddit, app_store, youtube, twitter_support} | adapter | `source_type` |
| `source_uri` | str (permalink) | adapter | `source_uri` |
| `content` | str (normalised, see §6.1) | adapter | `content` |
| `content_hash` | sha256 hex of normalised content | ingest | `content_hash` |
| `timestamp_source` | float (unix) | adapter | `timestamp_source` |
| `timestamp_ingested` | float | ingest | `timestamp_ingested` |
| `provenance` | `{adapter, adapter_version, fetched_at, external_id}` | ingest | `provenance` |
| `embedding` | float32[d] (stored separately, keyed by id) | embed | `embedding` |
| `trust` | `TrustBreakdown` | §6.9 | `trust_breakdown` |
| `blocks` | list[`Block`] | segment | — |

### 5.2 `Block`

`block_id`, `record_id`, `ordinal`, `char_start`, `char_end`, `text`, `embedding`,
`theme_id` (nullable; `None` = noise). A short record (one review, one tweet) is a single
block. Blocks are what get embedded, graphed and clustered; records are what get cited.

### 5.3 `Theme`

| Field | Meaning |
|---|---|
| `theme_id` | stable across rounds (hash of sorted founding block ids) |
| `member_block_ids`, `member_record_ids` | membership after the final round |
| `centroid` | mean of member block embeddings, L2-normalised |
| `parent_theme_id` | for the drill-down hierarchy (§6.5.3) |
| `bucket_counts` | `dict[bucket_index → int]` distinct records per time bucket |
| `state` | `TemporalState` (§6.6) |
| `label` | `ThemeLabel` or `None` |
| `verification` | `VerificationResult` or `None` |

### 5.4 `ThemeLabel` (LLM output, structured)

`label` (≤ 8 words), `summary` (≤ 60 words), `citations: list[{record_id, quote}]`
(3–5 items), `confidence` (model self-report, displayed but never used as a gate).

### 5.5 `VerificationResult`

`verdict ∈ {VERIFIED, PARTIAL, REJECTED}`, `checked: int`, `passed: int`,
`failures: list[{record_id, quote, reason}]` with `reason ∈ {ID_NOT_IN_THEME,
ID_UNKNOWN, QUOTE_NOT_VERBATIM, QUOTE_TOO_SHORT}`, `explanation: str`.

### 5.6 `TrustBreakdown`

Six floats in [0,1] plus a weighted total, same dimension names as EGKS (§6.9).

---

## 6. Stage specifications

### 6.1 Ingest and dedupe

1. **Normalise** text: NFC, collapse whitespace, strip zero-width chars, keep case and
   punctuation (quotes must stay verbatim-matchable against the *original*, so store both
   `content` (normalised) and `content_raw`).
2. **Exact dedupe**: `content_hash = sha256(content)`; drop records whose hash already
   exists, keep a `duplicate_of` pointer for the count. (Same approach as EGKS
   `ingestion.py:87–109`.)
3. **Near-dupe** (after embedding): records whose embedding cosine ≥ 0.97 with an earlier
   record are marked `near_duplicate_of` and excluded from *counts* but kept as evidence.
   Reposts and copy-pasted reviews otherwise inflate theme sizes.
4. **Minimum length**: drop records under 20 characters after normalisation.

**Acceptance.** Re-ingesting the same cache produces zero new records. A planted duplicate
is caught by step 2; a planted paraphrase with one word changed is caught by step 3.

### 6.2 Segmentation into blocks

- Records ≤ 280 chars → one block.
- Longer records → split on paragraph breaks, then on sentence boundaries, merging
  adjacent sentences until each block is 40–300 chars. Keep `char_start/char_end` into
  `content` so a block can always be shown in context.
- Target: 1–6 blocks per record; log the distribution.

### 6.3 Embedding

- Model: `BAAI/bge-small-en-v1.5` (384-d) by default; `all-MiniLM-L6-v2` as the fallback
  if download or speed is a problem. Both run on CPU at > 500 blocks/s batched.
- L2-normalise; store as float32 `.npy` keyed by block id in `data/cache/embeddings/`.
- Cache by `(model_name, content_hash)` so a re-run never re-embeds.

### 6.4 Block graph

- kNN with k = 15, cosine similarity, exact search (brute-force matrix multiply is fine up
  to ~100k blocks; switch to `hnswlib` only if needed).
- Edge weight = cosine similarity; drop edges < 0.5.
- Optional mutual-kNN pruning for cleaner clusters.
- Stored as a `networkx.Graph` and as a scipy sparse matrix (the latter is what
  clustering consumes).

### 6.5 Iterative theme consolidation ("denoising rounds")

**6.5.1 Round 0.** UMAP (n_components = 10, n_neighbors = 15, metric = cosine) → HDBSCAN
(min_cluster_size = max(8, 0.5% of blocks), min_samples = 5). Noise label −1 stays noise.
Alternative when UMAP is too slow: label propagation on the kNN graph (§6.4) seeded by
HDBSCAN on a 20% sample.

**6.5.2 Rounds 1..R.** Each round:
1. Compute cluster centroids.
2. Merge any pair of clusters whose centroid cosine ≥ τ_merge (start 0.85).
3. Re-assign noise blocks to the nearest centroid if cosine ≥ τ_adopt (start 0.6);
   otherwise they stay noise.
4. Stop when no merges and < 1% of blocks changed cluster, or after R = 5 rounds.

This is the "denoise until strong themes remain" step. "Strong" means: ≥ `min_records`
distinct records (default 10) after near-dupe exclusion.

**6.5.3 Hierarchy.** Keep the pre-merge clusters as children of the merged theme so the UI
can drill from "housing" into "lease scams" / "rent increases". Record `parent_theme_id`.

**Acceptance.** On a synthetic corpus of 8 planted topics × 200 paraphrased sentences +
20% random noise, round R recovers ≥ 7 of 8 topics with purity ≥ 0.9. Theme ids are
stable across two runs on the same cache.

### 6.6 Temporal gated memory (the FGDN-inspired part)

This is where the novelty budget goes. It is deliberately tiny.

**6.6.1 Inputs.** Bucket the records of each theme by `timestamp_source` into fixed
buckets (default: 1 day for Reddit/YouTube, 1 week for reviews). For theme *i* and bucket
*t*, the observation is the **share** `x_{i,t} = n_{i,t} / N_t` (distinct records in the
theme ÷ all records in the bucket). Using share rather than raw count removes the effect
of overall traffic swings.

**6.6.2 State update.** One scalar state per theme (optionally a small vector if the
centroid is tracked too):

```
a_{i,t} = sigmoid( w · f_{i,t} + b )            # gate in (0,1), per theme per bucket
s_{i,t} = a_{i,t} * s_{i,t-1} + (1 - a_{i,t}) * x_{i,t}
```

- `f_{i,t}` = small feature vector: `[x_{i,t}, s_{i,t-1}, x_{i,t} - s_{i,t-1},
  log(1 + N_t), gap_since_last_nonzero]`.
- `b` is initialised to **2.0** so `sigmoid(b) ≈ 0.88`: the memory is biased toward
  retention at init, exactly as FGDN's `decay_bias_init = 2.0` (reference repo
  `src/memory/fgdn/fgdn_config.py:137`, `fgdn_core.py:181–196`). A theme that stops
  appearing fades at ~12 % per bucket; a theme that keeps recurring pins.
- With `w = 0` this is a plain EMA with α = 0.12 — that is the **baseline** the learned
  gate must beat.

**Emerging score.** `e_{i,t} = (x_{i,t} - s_{i,t-1}) / (s_{i,t-1} + ε)` — current share
relative to decayed memory. Report it as "n× its baseline". Flag **Emerging** when
`e_{i,t} ≥ 2` and `n_{i,t} ≥ 5` for two consecutive buckets; **Fading** when
`s_{i,t} < 0.25 · max_τ≤t s_{i,τ}`.

**6.6.3 Readout.** `rank_i = softmax_i( log(1 + s_{i,t}) + λ · max(0, e_{i,t}) )`
with λ = 0.5 by default; this is the ranked theme list on the main view. The Emerging tab
sorts by `e_{i,t}` alone.

**6.6.4 Training the gate (CPU, minutes).** Generate synthetic series: K themes with
piecewise-constant base rates, injected spikes (step, ramp, one-bucket blip), traffic
swings in `N_t`, and Poisson sampling. Label each bucket `emerging ∈ {0,1}` by the
generator's ground truth (a spike ≥ 2× base that persists ≥ 2 buckets). Train `w, b` by
logistic loss on `e_{i,t} ≥ 2` vs label, or directly on a binary head over `[s, x, e]`.
Compare against the α = 0.12 EMA baseline and a z-score detector; report precision/recall
and detection delay. Expect the gated version to win on blips-vs-steps (it should learn to
ignore one-bucket blips by raising `a` when the gap feature is large).

*Optional, off by default:* if hackathon rules allow and time permits, run the real FGDN
layer (reference repo `src/memory/fgdn/fgdn_core.py`, standalone PyTorch, CPU-capable)
over the per-bucket sequence of theme-centroid embeddings as a second experiment. This is
the only place the reference repo's code could be executed, and it would be imported from
a separate checkout, never vendored. Decide at the event.

**Acceptance.** On held-out synthetic series: recall ≥ 0.9 on persistent spikes, false
positive rate ≤ 0.1 on blips, detection delay ≤ 1 bucket after onset. On real data: the
top-3 Emerging themes for a known week make sense to a human (e.g. finals week → "study
spaces", move-in → "parking").

### 6.7 LLM labelling

- **Provider / model.** Anthropic SDK, `claude-opus-5-5` by default (the current default
  model); `claude-haiku-5-5` for bulk relabelling passes if cost or latency bites. Use
  adaptive thinking (the default) and set `output_config.effort` explicitly (`medium` for
  labelling is enough). Include `fallbacks: "default"` with the server-side-fallback beta
  header so a safety refusal on one theme does not kill the batch. Do **not** use forced
  `tool_choice`; the 5.5 models reject it. Use **structured outputs**
  (`output_config.format`) with the §5.4 schema so the response is parsed, not regexed.
- **Input per theme.** The theme's top-N member records by centroid proximity (N = 25,
  truncated to ~6k tokens), each prefixed by its `record_id`, plus the bucket histogram and
  the parent theme label if any. Instruct: label, summary, 3–5 citations where each quote
  is **copied character-for-character** from one listed record, never paraphrased, never
  spanning two records, ≥ 25 characters.
- **Prompt caching.** The system prompt and output schema are static; put them first and
  mark them with `cache_control`. Theme content varies and goes after the breakpoint.
- **Batching.** Label all themes concurrently with a small semaphore (4–8). For a one-shot
  overnight run over many datasets the Message Batches API halves cost; not needed for the
  demo.
- **Auxiliary signal only.** The API's `citations` feature (document blocks with
  `citations: {enabled: true}`, returning `cited_text` + `char_location`) can be enabled to
  make quoting more reliable, but it is **not** the verifier. The verifier in §6.8 runs
  regardless and is the only thing that sets the badge.

### 6.8 Verifier (the one that matters)

Pure function, no model, ~40 lines, fully unit-tested. For each citation in a
`ThemeLabel`:

1. `record_id` must parse and must exist → else `ID_UNKNOWN`.
2. `record_id ∈ theme.member_record_ids` → else `ID_NOT_IN_THEME`.
3. `len(quote) ≥ 25` → else `QUOTE_TOO_SHORT`.
4. `quote` must be a **verbatim substring** of `record.content_raw` after *only* the
   following normalisation on both sides: NFC, collapse runs of whitespace to one space,
   map curly quotes/apostrophes to straight ones. No case folding, no stemming, no fuzzy
   match → else `QUOTE_NOT_VERBATIM`.

Verdict: `VERIFIED` if all pass and ≥ 3 passed; `PARTIAL` if ≥ 1 passed; `REJECTED`
otherwise. On `PARTIAL`/`REJECTED`, retry the label call once with the failure list
appended ("these quotes were not verbatim; copy exactly"). Store both attempts.

**UI rule.** Only `VERIFIED` quotes get the ✓ badge. `PARTIAL` cards show the passing
quotes and list the failures. `REJECTED` cards are shown greyed with the reason. Nothing
is silently dropped.

**What this deliberately is not.** The reference repo's `evidence_verifier.py:173–222`
judges "consistency" by keyword pairs (`always`/`never`) and "corroboration" by shared
four-letter words plus negation words. That is not attribution and is not reproduced here.

**Acceptance.** Adversarial test set: paraphrased quotes, quotes with a word dropped,
quotes from a record in a *different* theme, quotes spanning two records, fabricated IDs.
All must be caught. Verbatim quotes with different whitespace/curly quotes must pass.

### 6.9 Trust breakdown (hand-set, labelled as such)

Same six dimensions as EGKS `TrustBreakdown`; formulas are explicit and shown on hover.

| Dimension | Formula (theme level) | Note |
|---|---|---|
| `source_reliability` | per-source constant: Kaggle 0.8, app store 0.7, Reddit 0.6, YouTube 0.5 | hand-set |
| `temporal_freshness` | `exp(-age_days / 30)` of the median record | |
| `corroboration` | `1 - exp(-distinct_records / 20)` | cluster size after near-dupe exclusion |
| `citation_quality` | `passed / checked` from the verifier | the only mechanically grounded one |
| `internal_consistency` | mean pairwise centroid cosine of member blocks | cluster tightness |
| `provenance_integrity` | fraction of members with a resolvable `source_uri` | |

Total = weighted mean with weights `[0.15, 0.15, 0.2, 0.3, 0.1, 0.1]` — citation quality
weighted highest, unlike EGKS's `trust_scorer.py:43–50` which gives it 0.1. The UI labels
the total "heuristic trust (hand-set weights)".

### 6.10 Report, UI and Q&A

- **Backend**: FastAPI serving `/themes`, `/themes/{id}`, `/emerging`, `/records/{id}`,
  `/ask`. All computation is pre-run into `data/processed/<dataset>/run.json`; the API only
  reads it, so the demo cannot stall on a model call.
- **Frontend**: React + TypeScript (Unwrap's own stack; judges will notice). Fallback:
  Streamlit, if the frontend eats more than 4 hours at the event.
- **Insight card**: label, summary, record count, sparkline of `s_{i,t}`, emerging badge,
  3–5 quotes with ✓ badges and source links, trust breakdown on hover, drill-down to child
  themes.
- **`/ask`**: embed the question, pick the top-k themes by centroid cosine (and the
  requested time window if the question names one), hand their *verified* evidence to the
  LLM with the same quoting rules, run the same verifier, render the answer as a card. No
  retrieval outside the verified set.

---

## 7. Tech stack

| Layer | Choice | Fallback |
|---|---|---|
| Language | Python 3.11+ | — |
| Embeddings | `sentence-transformers` with `BAAI/bge-small-en-v1.5` | `all-MiniLM-L6-v2` |
| Clustering | `umap-learn` + `hdbscan` | scikit-learn `AgglomerativeClustering` + label propagation on the kNN graph |
| Graph | `networkx` + `scipy.sparse` | — |
| Temporal gate | `numpy` (+ `torch` only if §6.6.4 optional path is used) | — |
| LLM | `anthropic` SDK, `claude-opus-5-5` | `claude-haiku-5-5` for bulk |
| API | FastAPI + uvicorn | — |
| Frontend | React + TypeScript (Vite) | Streamlit |
| Data | `pandas`/`polars`, JSONL on disk | — |
| Tests | `pytest` | — |

---

## 8. Repository layout

```
Unwrapathon/
  AGENTS.md  CLAUDE.md  README.md  pyproject.toml  .env.example  .gitignore
  docs/
    README.md
    plans/active/UNWRAPATHON_PROTOTYPE_SPEC.md     ← this file
    plans/superseded/   records/   research/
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
  scripts/       # pull_reddit.py, pull_reviews.py, run_pipeline.py, train_gate.py
  data/          # raw/ cache/ processed/  (gitignored)
  web/           # React app (added at the event)
```

---

## 9. Evaluation

| Component | Test | Pass bar |
|---|---|---|
| Dedupe | planted exact + paraphrase dupes | both caught; re-ingest adds 0 |
| Clustering | 8 planted topics + 20% noise | ≥ 7 recovered, purity ≥ 0.9, stable ids |
| Temporal gate | synthetic spikes/blips/ramps | recall ≥ 0.9 persistent, FPR ≤ 0.1 blips, delay ≤ 1 bucket; beats EMA baseline |
| Verifier | adversarial citation set (§6.8) | 100% of bad citations caught, 100% of good pass |
| Labelling | 20 themes on real data | ≥ 80% `VERIFIED` after one retry |
| End-to-end | cold start from cache | ≤ 60 s to cards for 20k blocks on a laptop CPU |

Record results in `docs/records/` with the date and the commit hash.

---

## 10. 36-hour schedule (event)

| Hours | Work | Checkpoint |
|---|---|---|
| 0–2 | Confirm rules; pick dataset(s); pull into cache; team split | raw JSONL on disk |
| 2–6 | Ingest + dedupe + segment + embed + kNN | block count, dupe rate logged |
| 6–10 | Clustering rounds + hierarchy; eyeball clusters | ≥ 10 sensible themes |
| 10–14 | Temporal buckets + gated memory + emerging score; synthetic trainer | emerging list looks right |
| 14–18 | Labelling + verifier + retry loop | ≥ 80% VERIFIED |
| 18–24 | FastAPI + run.json; React cards; sparklines | demo works offline |
| 24–28 | `/ask` dynamic report; trust hover; drill-down | |
| 28–32 | Polish, failure-mode screenshots, pitch deck, rehearsal | 3-minute demo under time |
| 32–36 | Buffer; sleep | |

Pre-event (this week): API keys, dataset shortlist, one throwaway pass through §6.1–6.5
on a small Reddit pull to learn the libraries. Delete or clearly quarantine that code per
the rules.

---

## 11. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Reddit API approval not granted in time | apply today; fall back to Pushshift-style public dumps or app-store reviews |
| LLM paraphrases instead of quoting | structured output + explicit copy rule + verifier retry; enable API citations as an aid |
| HDBSCAN labels most blocks as noise | lower `min_cluster_size`, raise `τ_adopt`, or switch to label propagation |
| Themes unstable between runs | seed UMAP/HDBSCAN; derive ids from founding members |
| Emerging detector fires on traffic swings | share-based `x_{i,t}`, `log N_t` feature, two-bucket persistence rule |
| Frontend eats the schedule | Streamlit fallback decided by hour 22 |
| Rules forbid pre-written code | treat this week's code as disposable; keep the spec, not the code |
| Judges probe the "trust score" | it is labelled hand-set; `citation_quality` is the only mechanical dimension and is weighted highest |

---

## 12. Read-only reference: what is borrowed from UT-DOM and what is not

Reference repo: `C:\Users\Hao Guo\Documents\CodingProjects\AI Model\UT-DOM_Project`
(main at `3f286a3`, 2026-10-19). Workspace specs:
`C:\Users\Hao Guo\Documents\CodingProjects\AI Model\docs\specs\`.

**Rules.** Never edit it from this project. Never `import` it or add it to `sys.path`
(the single, off-by-default exception is §6.6.4 and would use a separate checkout). Copy
*shapes and ideas* by hand and cite the path in a comment.

| Reference path | What it is | Borrowed? | How |
|---|---|---|---|
| `src/knowledge/egks/contracts.py:97–135` | `EvidenceRecord` dataclass | **shape** | §5.1 field names |
| `src/knowledge/egks/contracts.py:59–75` | `TrustBreakdown` six dimensions | **names** | §6.9 |
| `src/knowledge/egks/contracts.py:39, 413–430` | `VerificationVerdict`, `VerificationResult` | **shape** | §5.5 |
| `src/knowledge/egks/ingestion.py:87–109` | sha256 content hash + duplicate check | **idea** | §6.1 step 2 |
| `src/knowledge/egks/trust_scorer.py:43–50` | six literal trust weights | **contrast** | §6.9 reweights toward citation quality; register row 2a |
| `src/knowledge/egks/evidence_verifier.py:173–222` | keyword/negation heuristic verifier | **not borrowed** | §6.8 explains why |
| `src/knowledge/egks/query_encoder.py:207`, `egks_core.py:68` | `StubQueryEncoder` default (hash-seeded random vectors) | **not borrowed** | register row 2b; this project uses a real encoder from day one |
| `src/control/umo/handlers.py:528–542` | `RetrieveHandler` fabricated-evidence fallback | **not borrowed** | register row 6b; reason not to claim "EGKS blocks hallucination" |
| `src/memory/fgdn/fgdn_config.py:137` | `decay_bias_init = 2.0` | **idea** | §6.6.2 gate bias init |
| `src/memory/fgdn/fgdn_core.py:1–50, 181–196` | fine-grained sigmoid decay, retention-biased | **idea** | §6.6.2; optional direct run §6.6.4 |
| `src/core/spine/hdrs/hdrs_config.py:151` | `cross_block_sai: bool = False` (master flag, default off; screen21 worse 3/3 seeds) | **not borrowed** | replaced by kNN graph §6.4 |
| `src/memory/graph_sai/` | config, contracts, telemetry only; no forward pass | **not borrowed** | — |
| `docs/specs/HARDWIRED_CONTROL_REGISTER.md` rows 2a, 2b, 6b | hand-set / stub decision points, all 29 rows unticked as of 2026-10-20 | **context** | this project is a dry run for replacing 2b with a real encoder |
| `docs/specs/UT_DOM_V9_ADDENDUM_E_GROUNDING_LOOP.md` §7 step 3 | "Real EGKS backend … replace the hash query encoder" | **context** | same |

---

## 13. Open decisions

1. **Primary dataset** for the demo: campus subreddit (relatable, like last year's winner)
   vs. one app's reviews (closer to Unwrap's product). Recommendation: subreddit for the
   main demo, reviews as a second tab if time allows.
2. **Frontend**: React + TS from the start, or Streamlit first and port if time allows.
   Recommendation: React from the start, Streamlit fallback at hour 22.
3. **Bucket size** per source (day vs. week). Decide after seeing volume.
4. **Whether to run the optional FGDN layer** (§6.6.4). Decide after reading the rules on
   pre-existing code; default no.
5. **Label model** per pass: Opus 5.5 throughout vs. Haiku 5.5 for bulk and Opus for the
   final 20. Decide after measuring the `VERIFIED` rate on each.
