---
id: SPEC-001
type: spec
title: Attributable theme tracker prototype
status: LIVE
created: 2026-10-20
updated: 2026-10-24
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
**S1–S10** pipeline stages (§2.5), **E1–E9** evaluation pass bars (§2.6).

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
- **No learned trust scorer.** Trust dimensions are hand-set formulas (S9). Any UI that shows
  them labels them as such; the React UI does not show them (2026-10-24). Do not describe them
  as learned.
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

**D2 `Block` and pipeline artifacts** (amended 2026-10-21 and 2026-10-22, PLAN-012) — `block_id`,
`record_id`, `ordinal`, `char_start`, `char_end`, `text`, `embedding`, `theme_id`
(nullable; `None` = noise). `block_id = record_id:ordinal`; offsets are Python Unicode
code points into `content`, with `content[char_start:char_end] == text`. A short record
starts as one block (S2). Blocks are embedded, graphed and clustered; records are cited
and counted once per theme/topic even when several blocks belong to it.

PLAN-012 adds sidecars and optional report fields, not split/span fields on `Block` or
`EvidenceRecord` (`src/unwrapathon/contracts.py`):

| Artifact / argument | Fields and meaning |
|---|---|
| `embed_stats.json`, `themes_meta.json`, `run.json` | `embedding_sha256` pins the rounded block matrix and ordered block IDs; optional `run.json` `meta.embedding_sha256` is null for legacy runs (S3). |
| `groups.jsonl` | `group_id`, `theme_ids`, optional `label`, `verification`, `state`, plus `bucket_counts` and `label_attempts` (`themes/groups.py::ThemeGroup`). `group_stats.json` pins inputs, algorithm/version/parameters, `state_source` and `temporal_pin`, and records any `owner_override` (S5.3). |
| `run.json` | Optional `topics` (defaults to `[]`): `{topic_id, label, verification, theme_ids, bucket_counts, state, trust}` (`report/run_artifact.py::RunTopic`). Labels, verification and state may be null; nonempty topics partition the top-level themes. Theme fields/endpoints remain compatible. |
| `ratings.json` | Sidecar mapping retained record IDs to integer review stars 1–5 or null, joined by source and external ID, not text. Missing ratings use the student's TRAIN-derived fallback; the unpromoted v2 policy treats Steam as unrated, not `voted_up` converted to stars. |
| `split_stats.json` | `enabled`, cut counts/share and `fallbacks`; enabled runs also record `params_sha256`, `group_space`, ratings/cache diagnostics and per-record cuts. |
| `split_manifest.json`, `pass1/` | Optional learned-split generation: pending/complete `status`, `params_sha256`; complete manifests add `records_sha256`, `split_blocks` (block ID → record ID, content offsets, `text_sha256`) and `pass1` file hashes. `pass1/` holds the upstream snapshot and exact `split_params.json`. |
| `purity.json`, `purity_input.json`, `purity_spotcheck.md` | S5.4's rule, parameters, model, per-theme judgements and removals, batches, re-ask agreement and fallbacks; the frozen pre-purity themes and labels the pass reads; 30 verbatim judgements for the owner's spot-check. |
| `centroid_series.npz` | PLAN-013's per-bucket theme centroids (`raw`, centred `c`, `defined`, `centre`, `n`, `N`, theme IDs and grid) for S6.5. |
| `pipeline_pass_timings.json` | Per-pass stage durations, including `split`; `pipeline_timings.json` retains aggregate stage timings. |
| `verify(member_spans=…)` | Optional in-memory map of record ID → raw member-span strings, derived from block offsets by `ingest/spans.py`, not a new persisted record field (S8). |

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
ID_UNKNOWN, QUOTE_NOT_VERBATIM, QUOTE_TOO_SHORT, OUTSIDE_MEMBER_SPAN, FRAGMENT_TOO_SHORT,
NOT_WORD_ALIGNED}`, `explanation: str`. The last two come only from S8's fragment verifier
(amended 2026-10-23, PLAN-017).

**D6 `TrustBreakdown`** — six floats in [0,1] plus a weighted total, same dimension names as
EGKS (S9).

**Comparison evidence extension (PLAN-025, approved 2026-10-24).** D1–D5 remain the
local-review contracts. Separate `ProblemProfile`, `ExternalDocument`, `InterventionCase`
and `ComparisonResult` objects connect a selected Steam problem to developer-documented
responses in up to three other games. The user clarified on 2026-10-24 that this feature
targets higher-level gameplay mechanics and balancing systems: transferable design choices
about incentives, progression, economy, difficulty, fairness or strategic diversity.
Ordinary technical defects (for example corrupted saves, invisible characters or launch
crashes) are outside comparison scope. Eligibility for a verified comparison case requires the same concrete central
mechanic and comparable player actions, governing rules and material play-loop constraints.
Prefer related genres when their loops matter. Crop-economy complaints should first seek
farming-game crop systems; time-slowing complaints should seek games where time manipulation
is central to combat. Generic option diversity, economy balance or reduced grind alone is
too abstract. Other genres may qualify when the concrete central mechanic fits; matching
genre alone is insufficient. Abstain from verified comparison cases when close evidence is unavailable, without padding
those cases from conveniently documented games. Broad complaints still require detail, and no mechanic or cause may be
invented from vague feedback. Profiles carry dataset/run fingerprints and exact
quotes from countable member records. Internally, extraction selects input-bound IDs of
the existing supplied member spans; deterministic lookup produces the public record ID and
unchanged quotation before the ordinary strict verifier runs. Unknown, stale or foreign IDs
fail extraction; spans are not joined, guessed or corrected. This avoids model transcription
errors without asserting semantic support. Sample at most 60 distinct records across child
themes/dates and expose coverage, omissions and single-report support. Developer refinement
is context, never review evidence. Profiles explicitly distinguish eligible mechanics/balance
problems, technical defects and unclear eligibility, with a grounded reason and reported
behavior/systemic effect. Search requires a specific eligible profile selected by the developer
or by the explicitly authorized automatic Compare workflow. Automatic selection must identify
a cited negative gameplay experience in the underlying member evidence; praise, neutral
descriptions, unclear issues and technical defects do not trigger discovery. A negative
overall game rating or a theme-title keyword is not sufficient. The automatic workflow is
limited to the current Steam dataset: opening Compare processes its finite snapshot of
top-level themes sequentially and displays only clear supported gameplay complaints. There
is no in-tab game, topic or issue selection step, and no cross-dataset sweep. Save the exact identified profile and automatic selection basis before discovery,
and label it as automatically identified, never human-confirmed. The developer can inspect
or adjust the issue afterward. Frozen evaluations retain their separate human-review rules.
Refinement length alone cannot bypass eligibility. Scope/prompt/cache identities separate these profiles
from historical generic-bug results. An explicit refinement of an insufficient/unclear
non-technical profile may request bounded re-extraction with separately labelled developer
context, returning for confirmation before search. Persist that exact context and distinguish
review-backed design details from developer-provided details; never attribute the latter to
review quotations. Technical defects cannot bypass eligibility through this refinement path.
Documents retain app identity, canonical source,
publisher classification/basis, known dates/version/branch, original response hash,
immutable extracted text and extractor/text hashes; missing metadata stays unknown.
The user additionally approved documented design approaches without evidence that the
other developer reported the same problem. Cases distinguish `documented_change` from
`documented_approach`, and their evidence basis is `reported_problem`, `design_goal` or
`documented_approach`. Cite every asserted problem, goal, change and approach using its
matching evidence role. Problem/goal remain absent when not documented; standing approaches
cannot claim an intervention or before/after values. A single substantive approach citation
can suffice without fabricated additional roles. This explicit scope extension replaces the
universal candidate-problem requirement; attribution, semantic relevance and unknown-outcome
rules remain. Cases explain fit and mismatches, and label application advice as a hypothesis
with a proposed measurement.
Cases declare `mechanic_fit=central_mechanic|abstract_only|unclear`; only a source-supported
central-mechanic fit can be displayed as a verified comparison case. This is a model judgment, not a mechanical proof.
Human evaluation separately checks central-mechanic and player-action/context fit.
Shared-mechanism mapping and inferred design trade-offs are labelled model interpretation.
A claimed developer rationale requires its own supporting citation; otherwise it stays unknown.
Results pin inputs, sources, versions, model usage, coverage and consumed budgets.
External evidence never enters `run.json`, local review membership or review counts.

**Proposal-first product amendment (owner, 2026-10-24):** every successfully identified
eligible issue should have a proposed solution drawing from a named game. Direct mechanic
similarity is preferred, not required for a design proposal. Generate a separate
`GameInspiredProposal` alongside automatic issue extraction and save it before search;
search failure or absent verified cases must not remove that proposal. It contains the
named inspiration, direct/broader relation, proposed change, rationale, tradeoffs, experiment
and measurement. Model-knowledge inspiration is explicitly unverified, with unknown outcomes;
it cannot claim developer-source attribution, verified facts or proven resolution. Preferred
verified cases may supply the displayed proposal when available. This amendment changes the
product abstention behavior, not the verified-case contract or historical evaluation scores.
For existing saved eligible profiles, allow a separately cached proposal-only job with one
model request within 60 seconds, no search or re-extraction. Bind and recheck its exact
profile/member evidence; retain the original job and provenance unchanged. Proposal failures
remain failures and never fabricate success. Reads stay model-free; terminal proposal-only
jobs do not automatically retry. Automatic proposals share the existing extraction caps;
proposal/version cache identity is independent of manual and frozen-evaluation identities.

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
- **Learned review splitting** (PLAN-012, implemented but not promoted):
  `ingest/split.py` scores word gaps without word lists, using separate half encodings,
  group-fit gain and contextual token features. The legacy student is logistic regression;
  changes 16/18 add multiscale features and JSON-exported histogram-boosted trees. Qualify
  by the artifact's boundary-probability threshold and gain margin, then keep stronger cuts
  first, suppressing others within two words. Several cuts per review are allowed.
- `ingest/split_stage.py` validates hash-pinned params; replacements require both
  `--split-params` and `--split-params-sha256`. The legacy pin refuses another training
  group space with a single-pass FALLBACK. V2's explicit compatible-space transfer policy
  requires promotion and passing source-held-out gates; the trained v2 artifact failed
  those gates and cannot deploy. Split children retain exact D2 offsets and IDs.
- `scripts/run_pipeline.py` supports ingest → embed → themes → label → group → `split`
  → `embed2` (new texts only) → `themes2` → temporal → `label2` → purity → `group2` → report.
  Pass 2 includes `themes/polarity.py`: freeze theme majorities (≥ 60%) and centroids,
  move only split spans of a differing polarity to the best matching-polarity theme at
  τ_adopt in the consolidation space, otherwise to noise. Unsplit blocks never move.
- **Deployment status, 2026-10-21:** no splitter is promoted. Shipped Spotify runs use
  `--no-split`: ingest → embed → themes → temporal → label → group → report, with
  `FALLBACK: split: --no-split requested; single-pass` in `meta.fallbacks`. E8's 0.7 F1
  bar is unmet: registered TRAIN-CV F1 was 0.393 (change 9, 4.1% false splits), 0.534
  (change 16, R5, 6.7%) and 0.493 (change 18, R7, 5.0%); change 18 also failed its Steam
  leave-one-source-out false-split gate (7.1% > 5%). Two-pass infrastructure is tested, not
  deployed (`docs/records/2026-10-21-eval-e8-v2.md`, registered v2 training).
- **Closed 2026-10-22 (owner decision R23).** Change 19's fine-tuned token classifier
  reached TRAIN-CV F1 0.400 with 5.3% false splits. In change 22, more teacher data
  improved gap ranking but not capped F1 (peak 0.52), and the larger
  `BAAI/bge-base-en-v1.5` encoder gave no material gain. Even with no false-split limit,
  the best F1 is about 0.70 in every variant (`docs/records/2026-10-22-eval-e8-v4-learning-curve.md`;
  `docs/records/2026-10-22-eval-e8-v4-encoder-probe.md`). The owner accepted E8 as failed.
  The shipped pipeline is single-pass: ingest → embed → themes → temporal → label → purity
  (S5.4) → group → report. The splitter and the two-pass runner stay as tested, unpromoted
  infrastructure, and the v2 TEST was never scored.
  PLAN-014 then tested a review-level multi-topic gate with fewer epochs. Even a perfect
  gate reached only F1 0.7496 with no false-split limit (0 false splits), below the owner's
  0.75 stop rule, so it stopped early and E8 stays failed
  (`docs/records/2026-10-22-eval-e8-v5-gated-student.md`).
  PLAN-015 then piloted Gemini itself as the splitter on v2 TRAIN. Boundary F1 (0.826) and
  synthetic-join recall (0.967) cleared their bars, but it split 20 of 281 single-point reviews
  (limit 14), so Gemini as the splitter is closed and E8 stays failed
  (`docs/records/2026-10-23-eval-e8-gemini-splitter-pilot.md`).

**S3 Embedding**

- Model (PLAN-021, user request 2026-10-24): OpenAI `text-embedding-3-small`, 384-d,
  is the default for new runs. Up to sixteen requests of 256 inputs run concurrently,
  each bounded to 64,000 tokens; inputs use cl100k_base, truncated at 8,191 tokens
  with a visible fallback log. API errors propagate without changing vector spaces.
  `openai_v1_d384_cl100k_truncate8191` pins provider preprocessing and dimensions in
  the exact-text cache. Cached vectors and group-label vectors replay locally;
  offline cache misses fail before any API request. Live queries use the run's model.
  `BAAI/bge-small-en-v1.5` remains explicitly selectable, with the existing local-only
  MiniLM load fallback. There is no local fallback for a missing `OPENAI_API_KEY`: the live
  hub, `serve.py` and `build_dataset.py` exit with an error at start without it, and the
  encoder raises one; `--offline` runs and cached OpenAI replays need no key. The
  conservative non-Latin near-dupe rule and all similarity
  thresholds are retained; their quality on OpenAI is not yet established.
- **Local canonical encoding:** `single_text_v1` names the local cache namespace. Since PLAN-020 D4
  (2026-10-24) new texts are encoded in batches of 16, formed in (length, text) order so a given
  set of texts always forms the same batches; their vectors differ from one-text passes by at
  most a few 1e-7, and existing cached rows are reused unchanged (`Embedder(batch_size=1)` keeps
  the one-text pass). Measured on a 16-thread laptop: 105 texts/s against about 26. Before, one
  text per forward pass (`batch_size=1`),
  independent of companions or order. Cache unrounded L2-normalised float32 rows by model,
  encoding scheme and exact-text SHA-256 in `data/cache/embeddings/`; old namespaces do
  not mix. Measured 2,000 texts in 13.2 s, not the former > 500 blocks/s batched claim
  (`docs/records/2026-10-21-eval-e9-reproducibility.md`, canonical encoding selection).
- **Round once at source:** `embed/stage.py` rounds block and record rows to
  `Settings.embedding_grid = 1e-4` `[assumed]`, without re-normalising or changing cache
  rows. Write processed `block_embeddings.npy` / `block_ids.txt` and the corresponding
  record files; cosine consumers normalise their inputs.
- `embedding_sha256` hashes the rounded little-endian float32 block matrix, shape and
  ordered IDs. `embed_stats.json` records it; the themes stage checks the actual inputs
  and copies it into `themes_meta.json`; report rejects an embed/themes hash mismatch
  and copies it to `run.json` `meta.embedding_sha256`. Legacy runs with both hashes
  absent remain valid. Canonical encoding provides same-machine reproducibility;
  rounding alone is not perturbation or cross-machine robustness (E9).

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
- **S5.3 Hierarchy and topic groups** (amended 2026-10-21, PLAN-012 change 17, R8).
  Keep pre-merge clusters as children, with `parent_theme_id`. Above the top-level themes,
  `themes/groups.py::group_themes` ships `corpus_dual_view_guarded_centroid` v2, not the
  original label-mean average-linkage rule or attempt 1's raw second pass:
  - Eligible roots have a reverified `VERIFIED` or `PARTIAL` label. Unlabelled, unchecked,
    `REJECTED` and zero-direction roots stay singletons; children do not participate.
  - Encode the title and `title + ". " + summary` separately with the run's model and
    its recorded encoding scheme. Normalise each, subtract the mean of **all unit block embeddings**
    (including noise; do not normalise the mean), and re-normalise. Concatenate the
    centred views weighted by √0.75 (title) and √0.25 (full label).
    PLAN-020 J: the OpenAI cache fills both views in one batched encode operation;
    the two views, weights, exact-text keys and legacy local-encoding path stay the same.
  - Start with singleton themes. Greedily merge by highest centroid cosine at
    **τ_group = 0.53**, only if the proposed union centroid also has cosine ≥ 0.53 to
    **every founding theme vector**. Give each founder one vote, recompute after a merge,
    and try other admissible pairs after a veto. Theme-ID order fixes ties.
  - `group_id` hashes sorted member theme IDs. `group/stage.py` writes `groups.jsonl`
    and versioned/fingerprinted `group_stats.json`; singleton-only grouping logs a FALLBACK.
    Multi-member labels use only members' passing citations, with their labels as context,
    follow S7's cached structured call and one retry, and are verified against union member
    records/spans. They never inherit members' badges; singletons reuse their theme result.
  - **Topic cap** (PLAN-020 D2, 2026-10-24). After topic labels, while more than
    `topic_cap` (10) topics remain, the most similar pair of labelled topics merges on the
    same centred dual-view label vectors, at `topic_merge_floor` (cosine 0.40 [assumed]) with
    the every-founder guard. No model call: the merged topic keeps a member's label (VERIFIED
    first, then the larger topic's) that S8 verifies against the union, or the pair is skipped.
    Topics still beyond the cap are set aside (`set_aside`, unverified first, then the
    smallest): they stay in `run.json` and the UI shows them under "Other topics".
    `group_stats.json` records `topic_cap` with its merges, set-asides and seconds.
  - **Owner granularity override** (amended 2026-10-22, PLAN-012 change 21, R15).
    `themes/group_overrides.py` holds per-dataset `split` and `merge` sets of founding
    theme IDs, each naming its owner decision. `group/stage.py` applies them after the
    algorithm above and before counts, states and labels. Changed multi-member groups get
    new labels; a missing or child theme ID fails the stage, naming the file and decision.
    `group_stats.json` records `owner_override` (decision, parameters, `policy_sha256`,
    added and removed group IDs). The only entry is `spotify_90d` (R15): the paid-podcast
    theme is its own topic, and the three appreciation themes are one topic. A general
    member-separability rule failed every pre-registered configuration: theme pairs the
    algorithm had already merged were 99.6–99.8% separable too (median cross-validated
    balanced accuracy).
  The cut and representation were selected in-sample; they are not a semantic guarantee.
  The style corpus recovers 8/8. On purified `spotify_90d` with the override, ads/Premium
  variants occupy 2 groups (the podcast topic apart by R15), with no forbidden merges, and the
  owner signed off the 11-topic list (R20). The registered two-pass confirmatory relabel
  never ran, because no splitter was promoted (R23)
  (`docs/records/2026-10-22-eval-e7-owner-granularity.md`;
  `docs/records/2026-10-21-owner-review.md`, item 2).

*Acceptance.* On a synthetic corpus of 8 planted topics × 200 paraphrased sentences + 20%
random noise, round R recovers ≥ 7 of 8 topics with purity ≥ 0.9. Theme ids are stable
across two runs on the same cache.

- **S5.4 Membership purity pass** (amended 2026-10-22, PLAN-012 change 20, R14 and R19).
  After labelling and before grouping, `themes/purity.py` takes each `VERIFIED` or
  `PARTIAL` theme's least typical 25% of members by cosine to the theme centroid in the
  consolidation space. Gemini judges each candidate against the theme's verified label in
  cached batches of at most 40 (`label/purity_judge.py`). Mixed reviews that discuss the
  topic belong, and the prompt says to answer true when unsure. Missing or duplicate IDs
  keep their block; an unknown ID or a malformed answer keeps the whole batch. A block
  judged off-topic for a top-level theme goes to noise; one judged off-topic for a child
  stays in its parent. A theme left with fewer than `min_records` countable records
  dissolves (a top-level theme's blocks go to noise). Theme IDs keep their founding
  identity. Temporal and labels then re-run on the purified membership. The stage refuses
  labels written for another `themes.jsonl` (`label_stats.json` `themes_sha256`). It writes
  `purity.json`, a frozen `purity_input.json` and a 30-judgement `purity_spotcheck.md`, and
  a seeded re-ask measures agreement (κ): 10% in evaluation runs (`--purity-reask-percent 10`),
  0% by default since PLAN-020 A, because it never changes membership. The verifier stays model-free. On Spotify,
  1,342 (`spotify_6w`) and 3,095 (`spotify_90d`) blocks went to noise, with κ 0.79 and
  0.74. E9 passed again on both, and the owner approved the spot-check (R22). Google Play
  and Steam are not purified yet (`docs/records/2026-10-22-theme-purity.md`).

**S6 Temporal gated memory (the FGDN-inspired part)**

This is where the novelty budget goes. It is deliberately tiny.

- **S6.1 Inputs.** Bucket the records of each theme by `timestamp_source` into fixed buckets
  (default: 1 day for every source; app reviews were 1 week until 2026-10-21, see §5). For theme *i* and bucket *t*, the
  observation is the **share** `x_{i,t} = n_{i,t} / N_t` (distinct records in the theme ÷
  all records in the bucket). Share rather than raw count removes overall traffic swings.
  Topics use the **distinct countable-record union** of their member themes, never the sum
  of theme counts. `temporal/stage.py::group_states` runs the deployed gate pinned by the
  temporal snapshot's `gate_params`, traffic `N` and bucket grid; topics share their own
  S6.3 peer softmax, not their best member's score. `group_stats.json` records `state_source`
  and `temporal_pin` (hash of grid, `N` and params). Missing temporal traffic yields null
  topic states with a FALLBACK; report drops stale states with a FALLBACK after a pin
  mismatch. `/topics` uses each topic's rank, falling back to its best member only when
  the topic has no state (`group/stage.py`, `themes/groups.py`, `report/api.py`).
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

  **Deployed default (amended 2026-10-23, PLAN-016 Part A).** The pipeline deploys this
  baseline: `w = 0`, a = 0.88 exactly (`temporal/stage.py::detect_default`, using
  `baselines.run_ema`), with the Emerging and Fading rules below unchanged. PLAN-016's frozen
  rule chose it (rule 5: 11 of 12 development bars; `spotify_90d` fails T4 on one false blip of
  five). No learned candidate passed everywhere, and the legacy global gate froze (a > 0.99) or
  left its training range on every development dataset. The learned gate of S6.4 stays a
  research path, run only as a non-writing diagnostic (`run_stage(artifact=…, write=False)`).
  `temporal.json` and `run.json` record the policy and a `settings_sha256` over every setting
  and the policy, so later runs can show they used the same settings.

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

- **S6.5 Shifting readout** (PLAN-013 Part B; amended 2026-10-22 by change 14, R17).
  PLAN-021/PLAN-022: one frozen detector per embedding space, chosen from the run's
  recorded `model_used` and `encoding_scheme`: BGE → `data/cache/drift/v2`, and OpenAI
  `text-embedding-3-small` with `openai_v1_d384_cl100k_truncate8191` →
  `data/cache/drift/openai_v1`. The OpenAI detector repeats attempt 2's procedure and
  passed E10 (`docs/records/2026-10-24-eval-e10-openai.md`; partial-shift recall is lower
  than on BGE). Each detector is pinned by its own SHA-256; any other space, or a missing
  or mismatched file, withholds drift with a visible fallback.
  For each top-level theme, `c_t` is the re-normalised mean of the bucket's countable
  member-block embeddings (undefined when n < 5), minus one panel-wide centre: the mean of
  all themes' defined centroids over the first 14 buckets (`temporal/centroids.py`,
  `centroid_series.npz`). A trained vector gate keeps a memory
  `m_t = a ⊙ m_{t−1} + (1 − a) ⊙ c_t` and scores a drift probability `p`. At each top-level
  theme's latest defined bucket, `temporal.json` writes `drift` (`delta`, `p`, `shifting`,
  the rule, quotes, and that day's `day_blocks` / `loose_blocks`); child themes have none.
  **Shifting** needs `p ≥ 0.5` on two consecutive defined buckets with n ≥ 5, where at least
  half of each bucket's blocks keep positive leave-one-out support for the move (rule
  `loo_support_n5_p2_s0.5`). Quotes come from blocks near `c_t` and far from `m_{t−1}`, from
  the theme's tighter three quarters only. E10 (PLAN-013 §5's synthetic drift bar, not a
  §2.6 bar) passed on held-out seeds, and again under change 14. Real data has no drift
  ground truth, so the owner judged the list and signed it off (R21). It holds one Shifting
  theme per Spotify dataset, which reads as a false flag (reworded praise), and neither of
  the two cases judged real on 2026-10-21 still fires. The rule cannot flag a shift carried
  by fewer than half of a day's reviews, and it flagged no partial drift on change 14's
  held-out seeds (`docs/records/2026-10-21-eval-e10-drift.md`;
  `docs/records/2026-10-22-eval-e10-tightening.md`;
  `docs/records/2026-10-22-shifting-after-purity.md`).

**S7 LLM labelling**

- **Provider switch.** `Settings.label_provider ∈ {openai, gemini, anthropic}`. **OpenAI
  `gpt-6-luna` is the default** (PLAN-020 D1, Leifeng Chen, 2026-10-24: less expensive), with
  `reasoning.effort` low, strict JSON-schema structured output over the Responses API, and the
  SDK's retries on 429/5xx. Without `OPENAI_API_KEY` the Gemini path below is used, and
  offline replays use the provider a dataset was labelled with, so its cached answers still
  hit. E5 has not yet been re-run on Luna. (Earlier, owner decision 2026-10-21: Gemini was the
  default because the project had a Gemini key on the Google free developer tier and no
  Anthropic key.)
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
- **Batching.** Independent theme labels and topic labels run concurrently, at most
  `label_concurrency` (default 32; `None` removes the bound) in flight, so the hub's answer
  cap and provider rate limits stay meaningful (PLAN-020 A, 2026-10-24; the unbounded default
  of 2026-10-23 sent every purity batch at once). Purity batches have their own bound,
  `theme_purity_concurrency` (default 64), so a typical build's batches go in one round
  instead of two (PLAN-020 follow-up, 2026-10-24). Each theme's first-pass judge batches start
  as soon as its final label lands, built by purity's own code and consumed by cache key, so
  the judgements and outputs are unchanged. Each child label waits for its own
  parent's label only, and purity rechecks wait for the first pass. Purity workers share one SDK
  client and one request-start pacer, and send nothing more after a quota answer. There is no
  default request-start delay or serial prefix warmup (owner request, 2026-10-23). The Message
  Batches API halves cost for one-shot overnight runs over many datasets; not needed for the
  demo.
- **Auxiliary signal only.** The API's `citations` feature (document blocks with
  `citations: {enabled: true}`, returning `cited_text` + `char_location`) may be enabled to
  make quoting more reliable, but it is **not** the verifier. S8 runs regardless and is the
  only thing that sets the badge.

- **Startup and request ceilings** (PLAN-020 J, user-authorized 2026-10-24).
  Provider SDKs load on demand. OpenAI theme/topic labels use
  `label_max_output_tokens` (4,096), and purity uses its independent
  `theme_purity_max_output_tokens` (4,096). Other providers and generic Q&A retain
  their existing ceilings. New requests have budget-specific cache keys; a complete,
  error-free legacy 16k response to the same request can still replay and is checked
  normally. Truncated, malformed or refused legacy responses do not qualify for this
  compatibility fallback. Parsing, citation verification and the existing retry remain.

**S8 Verifier (the one that matters)**

Pure function, no model, fully unit-tested (`verify/verifier.py`). For each citation in a `ThemeLabel`:

1. `record_id` must parse and must exist → else `ID_UNKNOWN`.
2. `record_id ∈ theme.member_record_ids` → else `ID_NOT_IN_THEME`.
3. `len(quote) ≥ 25` → else `QUOTE_TOO_SHORT`.
4. `quote` must be a **verbatim substring** of `record.content_raw` after *only* the
   following normalisation on both sides: NFC, collapse runs of whitespace to one space,
   map curly quotes/apostrophes to straight ones. No case folding, no stemming, no fuzzy
   match → else `QUOTE_NOT_VERBATIM`.
5. When `verify(..., member_spans=…)` is supplied, the quote (ignoring edge whitespace)
   must lie inside **one** normalised raw member span for that record → else
   `OUTSIDE_MEMBER_SPAN`. Missing/empty spans fail closed; `None` keeps record-only checks
   (`verify_theme` uses it only for block-less legacy inputs), and production label, group
   and report sites always pass a map. `ingest/spans.py` maps exact D2 offsets back to
   `content_raw`, never searches for another occurrence, and merges adjacent member blocks;
   a non-member or unmappable block breaks the run. Theme/topic labelling and report
   re-verification pass these spans; partial-record prompts expose only member text.

The learned-split attribution path is dormant in the shipped single-pass runs (S2):
there are no learned review cuts. This does **not** disable member-span verification of
the original long-record blocks. Wholly owned records retain whole-record prompts and
may be quoted across adjacent member blocks; partially owned records remain restricted
(`docs/records/2026-10-21-span-attribution.md`, review notes). E8's two-pass attribution
bar is still unmeasured, not a pass inferred from single-pass operation.

Verdict: `VERIFIED` if all pass and ≥ 3 passed; `PARTIAL` if ≥ 1 passed; `REJECTED`
otherwise. On `PARTIAL`/`REJECTED`, the label call is retried once with the failure list
appended ("these quotes were not verbatim; copy exactly"). Both attempts are stored.

**UI rule.** Only `VERIFIED` quotes get the ✓ badge. `PARTIAL` cards show the passing
quotes and list the failures. `REJECTED` cards are shown greyed with the reason. Nothing is
silently dropped.

*Acceptance.* Adversarial test set: paraphrased quotes, quotes with a word dropped, quotes
from a record in a *different* theme, quotes spanning two records, fabricated IDs. All must
be caught. Verbatim quotes with different whitespace/curly quotes must pass.

**S8.1 Fragment verifier** (amended 2026-10-23, PLAN-017 B1). `verify/fragments.py::verify_fragments`
is a pure, model-free sibling of `verify`, used only by `/ransom`; `verify` itself is unchanged.
Per fragment, in order:
1. the ID is known → else `ID_UNKNOWN`;
2. the record is in the question's pool → else `ID_NOT_IN_THEME`;
3. the fragment has at least 3 words, each containing a letter → else `FRAGMENT_TOO_SHORT`.
   S8's 25-character floor does not apply;
4. it is verbatim after S8's normalisation (`match_normalise`) → else `QUOTE_NOT_VERBATIM`;
5. it lies inside one member span → else `OUTSIDE_MEMBER_SPAN`;
6. at least one occurrence starts and ends on a word boundary → else `NOT_WORD_ALIGNED`.

Verdicts use S8's counts. A fragment is a real, attributed span. A stitched note's
**meaning** is not verified, and the UI says so on every note. `verify/` still imports no
model or provider code.

**S8.2 Comparison verification** (PLAN-025). A separate pure, model-free verifier checks
source identity, app/scope, immutable snapshot hashes, permitted evidence roles, exact
span boundaries and quotation using S8's normalization helper. It does not require three
citations for one change or relax local membership rules. Failed evidence is withheld with
its reason. Attribution (`passed|failed`) is separate from model-assessed semantic support
(`supported|uncertain|unsupported`). A displayed case requires source-supported fit to the
same concrete central mechanic and a comparable player decision or failure pressure.
Prefer comparable genre/play loops where those affect the mechanism. Generic abstractions
such as economy balance or option diversity do not qualify; a different genre needs the
same concrete mechanic and compatible constraints. Abstain when no close example is
supported rather than stretching an available source. Evidence may be a documented change
or standing approach, with reported problem, stated design goal and documented rule kept
distinct through matching citation roles and absent unsupported fields. A developer
acknowledgment can establish the reported problem, but is not required for a properly
labelled approach or goal. Outcome defaults to
`unknown`; only explicit subsequent outcome evidence already in the fetched material
permits `developer_reported`, with a citation and limitations. “Fixed” wording alone
never establishes success. No resolved/verified-solution badge or causal claim is permitted.

**S9 Trust breakdown (hand-set, labelled as such)**


Same six dimensions as EGKS `TrustBreakdown`; formulas are explicit and served in `run.json`
`meta.trust_formulas`. Since the 2026-10-24 UI redesign the React UI does not display trust
(secondary detail is removed, not hidden); a UI that displays it must use the label below.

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

- **Backend**: FastAPI adds `/topics` and `/topics/{id}`; `/themes`, `/themes/{id}`,
  `/emerging`, `/records/{id}` and `/ask` remain unchanged. Precomputed topics are the
  optional D2 `topics` field in `data/processed/<dataset>/run.json`; legacy runs validate
  without it. Read endpoints serve the snapshot without model calls (`report/api.py`).
  `/topics` returns ranked topics with metadata; an unknown topic is 404, and absent topics
  with existing themes return 404 so clients can fall back to `/themes`. Report drops
  stale group inputs or another grouping algorithm/version with a `meta.fallbacks` entry.
- **Frontend**: React + TypeScript; Streamlit fallback (see §3.2).
- **Insight card**: label, summary, record count, sparkline of `s_{i,t}`, emerging badge,
  3–5 quotes with ✓ badges and source links, drill-down to child themes. Since the 2026-10-24
  redesign it shows no trust breakdown, model confidence or verifier explanation; failed quotes
  keep their failure code, and unlabelled cards keep the reason they have no label.
- **`/ask`**: embed the question, pick the top-k themes by centroid cosine (and the
  requested time window if the question names one), hand their *verified* evidence to the
  LLM with the same quoting rules, run the same verifier, render the answer as a card. The
  evidence pool is the records cited by passing citations in the final verification of each
  selected theme **and of its child themes**, each shown with its record date so time-window
  questions can be answered; the window filter applies to those dates (amended 2026-10-21).
  No retrieval outside the verified set.
- **`/unwrapped`** (amended 2026-10-23, PLAN-017 Part A). It serves `unwrapped.json`, a
  Wrapped-style recap built by a model-free stage after `report`, with no model calls. It
  returns 404 when the artifact is absent or its input pin is stale, so clients fall back to
  Topics. Card numbers are counted from stored records and the review-metadata sidecar, and
  card quotes pass `verify` against each card's own scope and member spans. Card titles name
  the data's real window. The one exception is C8, "A note from your users". When the API
  starts, C8 is filled from the validated `/ransom` rehearsal cache: it shows the fixed
  question's note only if that rehearsal is VERIFIED under S8.1, and otherwise it is withheld
  with its reason. `unwrapped.json` itself stays a deterministic build output.
- **`/ransom`** (amended 2026-10-23, PLAN-017 Part B). This is the ransom-note variant of
  `/ask`. It answers only with verbatim fragments that S8.1 verifies. The response schema has
  no free-text field, and when nothing fits the bot says so in plain interface text.
  - **Its pool is wider than `/ask`'s:** the member spans of the selected VERIFIED or
    PARTIAL themes (and their children), ranked by similarity to the question. So for
    `/ransom` only, "no retrieval outside the verified set" reads as "no retrieval outside
    verified themes' member spans".
  - **`/ask` and its pool are unchanged.**
- **Hub** (amended 2026-10-23, PLAN-018). `scripts/hub.py` serves every built dataset from one
  loopback process: `/d/<dataset>/…` reaches that dataset's own unchanged API (the endpoints
  above, loaded lazily), and bare paths reach a default dataset. `GET /hub` and `GET /datasets`
  describe the hub and its datasets. `POST /builds` runs the unchanged `build_dataset.py` (and,
  optionally, the C8 rehearsal) as a subprocess, one build at a time, under a per-build cap on
  Gemini answers, with `GET /builds/<id>` for progress and `DELETE` to cancel. `GET /search`
  looks up Steam and Google Play products by name, link or ID. Read endpoints stay model-free;
  builds change no pipeline rule. State-changing requests need JSON and a loopback Host and
  Origin. Protected datasets, including the E11–E13 evaluation sets, cannot be rebuilt.
  - **Fast builds** (amended 2026-10-24, PLAN-020 D3, D5, D6). The hub keeps one spare build
    worker (`unwrapathon.hub.worker`) that has imported the pipeline, initialized the
    selected embedding provider and primed UMAP/HDBSCAN; the default OpenAI path does
    not load torch or sentence-transformers. A build runs
    `build_dataset.py --in-process` inside it (cancel and the cap still kill its tree), and the
    hub starts the next spare when the build ends. A build pulls the newest 30 days first
    (Steam in four parallel date sub-windows), counts themes before any model call, and adds
    30 more days while there are fewer than 5 topics, up to the requested window. A raw day
    file's `<date>.window.json` records how far back it covers; "Add 30 more days" rebuilds
    with the window extended, pulling only the older part. The note card is rehearsed in a
    thread once `fragments.json` exists, beside the Unwrapped recap, with the same two-answer
    reservation against the cap. `POST /builds` takes `chunk_days` (default 30; 0 pulls the
    whole window) and `min_topics` (default 5).
    **Concurrent Google Play pulls** (PLAN-020 I, user request 2026-10-24):
    `pull_reviews.py` fetches the five star-rating feeds with at most five workers,
    keeping continuation-token pagination sequential within each feed. It merges by review
    ID, orders newest first and applies one global limit. Failed, empty or incorrectly
    filtered feeds fall back to the original unfiltered fetch before any raw cache is
    published. `--workers 1` and limits of at most 200 reviews use the original path.
    The date bounds, locale, author hashing and strict/explicit-partial policy are retained.

- **Steam comparisons** (PLAN-025). Hub-only `POST /comparisons` supports manual extraction,
  which stops at `needs_selection`, and automatic Compare requests for each theme in the current dataset feed. Automatic requests extract grounded complaints, save a deterministic eligible
  profile selection, and continue to discovery without another confirmation click. No eligible
  complaint means no search, with an explanation and optional manual refinement. Automatic
  selection provenance remains distinct from human confirmation. A read-only context route exposes the current
  fingerprint. `GET /comparisons/{id}` reads persisted state/results and `DELETE` cancels.
  Preserve Host/Origin/body guards; single-dataset mode reports unavailable. Use one
  dedicated bounded worker, independent of dataset builds, with atomic persisted status,
  input snapshots, stale detection, restart-to-interrupted and no automatic resumption.
  States are running, needs_selection, completed, failed, cancelled and interrupted.
  Distinguish insufficient detail, no match, partial coverage, offline miss and provider
  failure. Cancellation/deadlines prevent late publication. Idempotent completed replay
  pins the confirmed input, dataset, model/prompt/extractor/settings and source manifest;
  explicit refresh bypasses reuse. Offline viewing/replay makes zero external calls.
  Steam topic/theme details offer selection, refinement, cancellable progress, quoted
  source evidence, unknown outcomes, fit/mismatches and a local test hypothesis. Cached,
  stale and incomplete states remain visible, with keyboard and narrow-screen support.

### 2.6 Evaluation pass bars (E1–E9)

Results are recorded in `docs/records/` with the date and the commit hash.

| ID | Component | Test | Pass bar |
|---|---|---|---|
| E1 | Dedupe | planted exact + paraphrase dupes | both caught; re-ingest adds 0 |
| E2 | Clustering | 8 planted topics + 20% noise | ≥ 7 recovered, purity ≥ 0.9, stable ids |
| E3 | Temporal gate | synthetic spikes/blips/ramps | on guard-eligible persistent events (observed n ≥ 5 at onset and onset + 1): recall ≥ 0.9, delay ≤ 1 bucket (expected-count and all-event recall reported); FPR ≤ 0.1 blips; beats EMA baseline (applies to S6.4's learned gate; the deployed detector is the EMA itself, S6.2 amended 2026-10-23) |
| E4 | Verifier | adversarial citation set (S8) | 100% of bad citations caught, 100% of good pass |
| E5 | Labelling | 20 themes on real data | ≥ 80% `VERIFIED` after one retry |
| E6 | End-to-end | cold start from cache | **informational** (since 2026-10-21): report the time to cards for about 20k blocks and the machine used; no pass bar (was ≤ 60 s on a laptop CPU) |
| E7 | Topic grouping | style variants and `spotify_90d` | On the style-variant corpus, ≥ 7/8 topics have one group with purity ≥ 0.9 holding ≥ 80% of that topic's themes, and no group spans two planted topics. On `spotify_90d`, ads/Premium variants fall into ≤ 2 groups, no crash × shuffle or crash × widget merges, and owner sign-off. |
| E8 | Learned splitting | frozen TEST, synthetic joins and two-pass outputs | Bars `[assumed]`, fixed 2026-10-21; unchanged by R5/R7: TEST boundary F1 ≥ 0.7 (hit = cut within one word of a teacher boundary); false splits ≤ 5% on the random half's single-point reviews; synthetic-join recall ≥ 0.8; fewer themes with ≥ 30% of member blocks predicted opposite to the theme's polarity; zero final citations fail `OUTSIDE_MEMBER_SPAN`. Named no-cut/contrast cases and their outcomes are reported, not extra gates. |
| E9 | Reproducibility | cold/warm on `spotify_6w` and `spotify_90d`; Gaussian noise σ = 3e-7 over 10 seeds | Same machine/thread settings, embedding cache cold and label cache warm: identical `themes.jsonl` SHA-256 across cold/warm runs on both datasets. Under noise, **every seed** must retain a final top-level theme count within ±25% of the unperturbed control and the largest final theme's block count ≤ 20% of distinct assigned blocks (excluding noise and children); empty theme sets fail. ARI and one-to-one theme matching at Jaccard ≥ 0.8 are reported, not gated (owner decision R3; S5.1's R6 guard leaves these measurements unchanged). |
| E11 | Generalization | two datasets pulled after the PLAN-016 freeze, with no setting changed: Monster Hunter Wilds (Steam) and YouTube (Google Play) | Per dataset, not pooled: memory frozen (a > 0.99) in ≤ 50% of top-level theme-buckets; out of training range in ≤ 5%; Spearman ρ ≥ 0.80 between top-level themes' latest strength and their 28-day share; on held-out synthetic series from the dataset's own profile, blip false-alarm rate ≤ 0.10 and event F1 ≥ the EMA baseline's; and the owner signs off the topic list with no override entry. Added 2026-10-23 (PLAN-016). **Result 2026-10-23:** Monster Hunter Wilds passes T1–T4; YouTube fails T4 (1/6 false blips, 16.7%) and is recorded as failed by the owner, with the deployed EMA kept and no setting changed. B1 fails on all three datasets (judged by Claude at the owner's request): language and junk clusters carry invented labels with VERIFIED badges, and generic praise splits across several topics. Recorded; nothing retuned. |
| E12 | Unwrapped recap | every card on `spotify_90d` and `steam_1145360` (and later builds) | Per dataset: an independent script reproduces every card number exactly; 100% of shown quotes pass `verify` against the card's scope and member spans, each card VERIFIED or visibly PARTIAL / withheld; synthetic withholding cases 100%; no title names a period longer than the data (a year only on ≥ 300-day windows); byte-identical `unwrapped.json` from the same inputs, stale artifacts dropped with a FALLBACK; owner judges ≥ 90% of quotes on-topic and signs off the deck. Added 2026-10-23 (PLAN-017). **Result 2026-10-23:** passes on `spotify_90d`, `steam_1145360`, `steam_2246340` and `gplay_com_google_android_youtube`; Hades' quote bar passes 19/20 only after a model-free quote-choice fix made in response to its first judgement (16/20), so that pass is not blind. |
| E13 | Ransom-note bot | adversarial fragment set; frozen 20-question set per Spotify and Hades dataset (12 topic, 4 windowed, 4 off-topic) | Model-free fragment verifier catches 100% of bad fragments (paraphrase, dropped word, cross-record fusion, mid-word cut, under 3 words, outside member span, pool or window, fabricated ID) and passes 100% of good ones; ≥ 80% of answerable questions VERIFIED after one rehearsal retry; owner judges ≥ 80% of VERIFIED notes faithful; no failing fragment renders as verified and fallback text never renders as fragments. Humour, latency and retries reported. Added 2026-10-23 (PLAN-017). **Result 2026-10-23:** R1 24/24 bad caught and 11/11 good passed; R2 Spotify 15/16, Hades 13/16; R3 31/31 faithful; R4 passes. |

**PLAN-012 status, 2026-10-22 (closed).** E7 passed: the style corpus recovers 8/8, and on
purified `spotify_90d` with the owner override (S5.3) the numeric bar holds and the owner
signed off the list (R20; `docs/records/2026-10-22-eval-e7-owner-granularity.md`). E8 failed
and was accepted as failed (R23): no splitter was promoted, the v2 TEST was never scored, and
no two-pass run was deployed (`docs/records/2026-10-22-eval-e8-v4-encoder-probe.md`). The named
`thank you to the devs for the help. app is working once again` should not cut, but the
legacy dry run cut after "thank you to the"; `nice songs but too much adds` should cut but
stayed whole (`docs/records/2026-10-21-two-pass-pipeline.md`). Change 16's unpromoted
train-fit artifact kept both whole, passing only the first named case
(`docs/records/2026-10-21-eval-e8-splitting.md`, named cases). These are reported outcomes,
not held-out E8 results. Amended E9 passed **single-pass** on both datasets; perturbation
ARI was about 0.62–0.80, not ≥ 0.95. R6 rescued no node on those inputs, so the verdict
stands; it is a single-pass, same-machine result, not a two-pass or cross-machine one
(`docs/records/2026-10-21-eval-e9-reproducibility.md`, third attempt and R6 cap guard).
E9 passed again on both datasets after the purity pass, with the judge served from its cache
(`docs/records/2026-10-22-theme-purity.md`, "Live results on Spotify").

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
| Embeddings | OpenAI `text-embedding-3-small`, 384-d | Explicit local `BAAI/bge-small-en-v1.5`; MiniLM fallback on local load failure only |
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
  comparison/  # isolated Steam comparisons, retrieval, snapshots and bounded jobs
  report/      # trust breakdown, run.json writer, FastAPI app
tests/         # unit tests per module; adversarial verifier set; synthetic topics
scripts/       # pull_reviews.py, pull_steam.py / pull_reddit.py (optional), run_pipeline.py, train_gate.py
data/          # raw/ cache/ processed/  (gitignored)
web/           # React app (added at the event)
```

### 3.4 Operational constraints

- The demo runs offline from cached data on one laptop CPU. Read endpoints never call a
  model; explicit `/ask`, `/ransom`, builds and comparison jobs may use their bounded
  model paths. Comparison offline misses fail explicitly.
- Secrets live in `.env` (gitignored); `.env.example` holds placeholders only.
- Raw usernames are never stored (salted `author_hash` only).
- PLAN-025 discovery uses OpenAI Responses `web_search`, explicitly approved as a paid
  replacement for SearXNG. One search-model request is capped at three built-in tool actions;
  only actual tool source URLs are leads, never generated prose evidence. Preserve raw
  responses, visible tool/query/source metadata, usage and hashes. Retrieve the identified
  canonical developer note through Steam's full-content news API (at most one date-targeted
  lookup per candidate app), otherwise local Crawl4AI deterministic extraction. Never
  replace a missing old note with unrelated recent posts. Validate same-app developer
  origin; external press is only a lead. Preserve raw responses and extracted snapshots
  under `data/cache/comparison/`, and jobs/results under
  `data/processed/<dataset>/comparisons/<request-id>/`.
- Discovery bounds: three built-in search-tool actions in one search-model request, ten
  retained leads per search action, five candidate games, eight document targets and 24
  application-side source operations including retries within 180 seconds. Provider-internal
  query/page counts are not fully observable. Track search calls separately from fetches.
  Discovery permits three model requests: search, assessment, optional assessment repair on
  the same eight documents/60,000 characters. Extraction keeps 60 seconds/two attempts.
  Disable SDK transport retries. Use the existing OpenAI key/configured model; record model
  and search usage without secrets. Provider/search settings enter cache and acquisition
  identity; preserve historical SearXNG evidence without silently upgrading it.
- Automatic Compare composes those existing stages: at most two extraction and three
  discovery model requests, with 60 seconds for extraction and 180 seconds for discovery,
  within a 240-second overall deadline. Preserve stage and total usage. Workflow/selection
  policy enters cache identity. Each theme is attempted once per current input/policy; cache hits are reused. The feed
  processes a finite list sequentially, stops submitting when left or stopped, exposes progress
  and failures, and never expands into other datasets. Re-render/remount must not duplicate paid work;
  failed, cancelled or interrupted runs do not automatically retry or resume.
- Use one lazy browser, one page at a time, close owned resources on shutdown/interruption,
  bound request counts/time/size, block unnecessary media and reject private/local
  source destinations, redirects and browser subrequests. No local search service remains.
  Missing runtime is a setup error, never an automatic installation.
  Source text is untrusted data. No paid hosting/proxies, autonomous traversal, alternative
  provider, comparison embeddings, historical reviews or outcome-search stage is included.
- Acceptance is PLAN-025 C1–C7 with its minimum-sufficient testing policy: frozen 12-case
  development and separate 20-problem evaluation sets, human evidence review, one live
  non-seeded discovery and exact offline replay, plus desktop/mobile interaction checks.
  Cached fixtures do not establish live discovery or held-out semantic quality.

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
- PLAN-010 — COMPLETED 2026-10-21 — [archive/plans/PLAN-010-insight-card-frontend.md](../archive/plans/PLAN-010-insight-card-frontend.md)
- PLAN-011 — LIVE — [plans/PLAN-011-event-build-and-demo.md](../plans/PLAN-011-event-build-and-demo.md)
- PLAN-012 — COMPLETED 2026-10-22 (E8 failed, accepted by the owner; single-pass) — [archive/plans/PLAN-012-theme-quality.md](../archive/plans/PLAN-012-theme-quality.md)
- PLAN-013 — COMPLETED 2026-10-22 (E3 failed, accepted by the owner) — [archive/plans/PLAN-013-gate-training-and-fgdn.md](../archive/plans/PLAN-013-gate-training-and-fgdn.md)
- PLAN-014 — COMPLETED 2026-10-22 (early stop; E8 stays failed) — [archive/plans/PLAN-014-splitter-multi-topic-gate.md](../archive/plans/PLAN-014-splitter-multi-topic-gate.md)
- PLAN-015 — COMPLETED 2026-10-23 (Gemini splitter pilot failed false splits; E8 stays failed) — [archive/plans/PLAN-015-gemini-splitter-pilot.md](../archive/plans/PLAN-015-gemini-splitter-pilot.md)
- PLAN-016 — COMPLETED 2026-10-23 (E11 failed: YouTube T4 and B1 on all three datasets) — [archive/plans/PLAN-016-threshold-generalization.md](../archive/plans/PLAN-016-threshold-generalization.md)
- PLAN-017 — COMPLETED 2026-10-23 (E12 and E13 pass; Hades U6 after a quote fix) — [archive/plans/PLAN-017-unwrapped-and-ransom-note.md](../archive/plans/PLAN-017-unwrapped-and-ransom-note.md)
- PLAN-018 — COMPLETED 2026-10-23 (hub and build page; live Silksong build from the UI passes H7) — [archive/plans/PLAN-018-build-any-game-or-app-from-the-ui.md](../archive/plans/PLAN-018-build-any-game-or-app-from-the-ui.md)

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
| 2026-10-21 | D2 amended (PLAN-012 changes 2, 6, 7, 11 and 12; text by change 15): exact content offsets/IDs, topic and embedding-hash report fields, group metadata, ratings, split provenance and per-pass timings; member spans are a verifier argument, not added record fields. Contracts and artifact writers are the authority. | Claude |
| 2026-10-21 | D5 amended (PLAN-012 change 11): `OUTSIDE_MEMBER_SPAN` added to failure reasons, matching `contracts.py` and S8. | Claude |
| 2026-10-21 | S2 amended (PLAN-012 changes 9–12, 16 and 18): learned, hash-pinned splitting and two-pass/polarity infrastructure exist but no splitter is promoted. R5/R7 retained E8's bars; CV F1 0.393 / 0.534 / 0.493 leaves shipped runs single-pass with `--no-split` FALLBACK. The next decision is owner review item 12, still open. | Claude |
| 2026-10-21 | S3 amended (PLAN-012 changes 1–2): `single_text_v1`, encoding-aware exact-text cache, source rounding to 1e-4 and `embedding_sha256` through themes and report. Batched throughput/storage wording corrected to the measured encoding and shipped files (E9 record); non-Latin rule unchanged. | Claude |
| 2026-10-21 | S5.3 amended (PLAN-012 change 17, owner decision R8): shipped corpus-centred dual-view guarded centroid grouping v2 at 0.53, singleton eligibility and separately verified group labels over passing citations. In-sample numeric success is not owner sign-off; the confirmatory two-pass run cannot happen while no splitter is promoted (E7 real-data record). Owner decision by Hao Guo. | Claude |
| 2026-10-21 | S6.1 amended (PLAN-012 change 6): topic states use distinct-record union counts and the deployed gate, rank as S6.3 peers, and carry `state_source` / `temporal_pin` in group metadata; missing/stale states fall back visibly. | Claude |
| 2026-10-21 | S8 amended (PLAN-012 change 11): optional `member_spans`, fail-closed `OUTSIDE_MEMBER_SPAN`, raw-offset mapping and adjacent member-block scope. Learned cuts are dormant single-pass; existing block-span checks remain active (span-attribution record). | Claude |
| 2026-10-21 | S10 amended (PLAN-012 change 7): optional `run.json` topics and `/topics` / `/topics/{id}`, with legacy theme fallback and stale-group checks; theme endpoints and the A5 `/ask` amendment unchanged. | Claude |
| 2026-10-21 | §2.6 adds E7's style-variant and real-data grouping bars, including owner sign-off (PLAN-012 §5, R8); key and heading extended to E1–E9. Numeric development success is recorded without claiming full acceptance. | Claude |
| 2026-10-21 | §2.6 adds E8's `[assumed]` bars fixed 2026-10-21, unchanged by owner decisions R5/R7, with named outcomes reported rather than extra gates. No TEST score, promotion or two-pass acceptance is claimed; owner review item 12 remains open. | Claude |
| 2026-10-21 | §2.6 adds E9 as amended by owner decision R3: same-machine cold/warm identity plus every-seed final-theme collapse guard; ARI/Jaccard reported only. Records show single-pass PASS on both datasets, unchanged under R6, not two-pass or cross-machine reproducibility. Owner decision by Hao Guo. | Claude |
| 2026-10-22 | S2 deployment status closed (owner decision R23): changes 19 and 22 missed E8 too, so E8 is accepted as failed. The shipped pipeline is single-pass, and both stage orders now include S5.4's purity stage; the splitter and two-pass runner stay as tested, unpromoted infrastructure, and the v2 TEST was never scored. Owner decision by Hao Guo. | Claude |
| 2026-10-22 | S5.3 amended (PLAN-012 change 21, owner decision R15): a recorded per-dataset owner granularity override, applied after the grouping algorithm and recorded in `group_stats.json`, because no general member-separability rule worked. The owner signed off the resulting `spotify_90d` list (R20). Owner decision by Hao Guo. | Claude |
| 2026-10-22 | S5.4 added (PLAN-012 change 20, owner decisions R14 and R19): a post-label purity pass in which Gemini judges each theme's least typical quarter against its verified label, and off-topic blocks go to noise. The verifier stays model-free. The spot-check was approved (R22). Owner decision by Hao Guo. | Claude |
| 2026-10-22 | S6.5 added (PLAN-013 Part B, tightened by change 14, owner decision R17): the centroid drift memory and the Shifting rule `loo_support_n5_p2_s0.5`, with its disclosed limits. The owner signed off the real list (R21). Owner decision by Hao Guo. | Claude |
| 2026-10-22 | §2.6 PLAN-012 status updated to its close: E7 signed off, E8 accepted as failed, E9 re-passed after the purity pass. | Claude |
| 2026-10-22 | D2 amended (PLAN-012 changes 20 and 21, PLAN-013 Part B): the purity sidecars, `centroid_series.npz` and `group_stats.json`'s `owner_override`. | Claude |
| 2026-10-22 | S2 notes PLAN-014's result: a review-level multi-topic gate cannot lift development F1 to the owner's 0.75 even when perfect (0.7496), so E8 stays failed. No behaviour change. | Claude |
| 2026-10-23 | §2.6 adds E11, generalization to unseen datasets (PLAN-016, approved by Hao Guo): temporal bars T1–T4 and an owner topic sign-off without an override, scored per dataset on two datasets pulled after the freeze. No behaviour change yet. | Claude |
| 2026-10-23 | S2 notes PLAN-015's result: a TRAIN-only Gemini splitter pilot failed the false-split bar (20/281, limit 14), with F1 0.826 and join recall 0.967; Gemini as the splitter is closed and E8 stays failed. No behaviour change. | Claude |
| 2026-10-23 | §2.6 adds E12 (Unwrapped recap) and E13 (ransom-note bot) (PLAN-017, approved by Hao Guo). The D5, S8 and S10 amendments for fragments, `/unwrapped` and `/ransom` follow with PLAN-017 step 1. No behaviour change yet. | Claude |
| 2026-10-23 | D5, S8.1 and S10 amended (PLAN-017, approved by Hao Guo): two fragment-only failure reasons, a model-free fragment verifier beside S8's unchanged `verify`, and the `/unwrapped` and `/ransom` endpoints, with `/ransom`'s wider pool of verified themes' member spans. No behaviour change until PLAN-017's code lands. | Claude |
| 2026-10-23 | S6.2 and E3 amended (PLAN-016 Part A, the owner-approved frozen selection rule): the deployed temporal detector is the plain EMA baseline (α = 0.12, a = 0.88), chosen at 11 of 12 development bars with `spotify_90d` T4 failing; S6.4's learned gate is research only; runs record the policy and a settings hash. Pending the owner's acknowledgement in the batched review. | Claude |
| 2026-10-23 | S10 `/unwrapped` clarified (PLAN-017 step 3 part 2): card C8 is composed when the API starts, from the validated ransom rehearsal cache, and shows only a VERIFIED note for the fixed question. `unwrapped.json` stays deterministic. This documents the implemented behaviour; no other rule changes. | Claude |
| 2026-10-23 | §2.6 E11 result recorded (PLAN-016, owner decision): Monster Hunter Wilds passes T1–T4; YouTube fails T4 and is accepted as failed, with no setting changed. B1 pending. | Claude |
| 2026-10-23 | §2.6 E11 result completed (PLAN-016, archived): B1 fails on Hades, Monster Hunter Wilds and YouTube, judged by Claude at the owner's request; no setting or override changed. | Claude |
| 2026-10-23 | S10 amended (PLAN-018, approved by Hao Guo): the hub serves every dataset from one loopback process and adds build, progress and search endpoints; the per-dataset API and every pipeline rule are unchanged. PLAN-018 LIVE. | Claude |
| 2026-10-23 | §2.6 E12 and E13 results recorded (PLAN-017, archived): both pass on every dataset with a denominator; Hades' E12 quote bar passes after a model-free quote-choice fix (owner option b). | Claude |
| 2026-10-23 | PLAN-018 completed and archived: `scripts/hub.py` and the React build page build and open any Steam game or Google Play app; the H7 live build of Hollow Knight: Silksong used 140 of 400 Gemini answers. No E-number (a feature, not a quality claim). | Claude |
| 2026-10-24 | S5.3, S5.4, S7 and S10 amended (PLAN-020, approved by Leifeng Chen; for Hao Guo's review): OpenAI `gpt-6-luna` default provider with Gemini when no key is set; bounded concurrency (32) with a shared purity client and pacer; re-ask 0% by default; a model-free 10-topic cap with "Other topics"; batched embedding of new texts; hub builds pull the newest 30 days first and extend while there are fewer than 5 topics, in a warm in-process worker that rehearses the note card beside Unwrapped. | Claude |
| 2026-10-24 | §1.1, S9 and S10 amended for the "Unwrapped" UI redesign, made at the session user's request and not yet reviewed by the owner: the React UI removes (not hides) the trust breakdown, model confidence, verifier explanations, Unwrapped card computations, the answer-source labels and the footer with its model metadata, and shows a withheld card's state as one plain line (the withholding reason stays in `unwrapped.json`). S8's badge rules, failure codes, the ransom-note disclaimer and every endpoint are unchanged. Record: [`docs/records/2026-10-24-frontend-unwrapped-redesign.md`](../../docs/records/2026-10-24-frontend-unwrapped-redesign.md). | Claude |
| 2026-10-24 | PLAN-022 approved comparison extension synchronized: separate external evidence and verifier, confirmed Steam problems, bounded SearXNG/Steam/local Crawl4AI collection, OpenAI assessment, isolated jobs and network-free replay; C1–C7 acceptance remains pending execution. | Codex |
| 2026-10-24 | User clarified PLAN-022's target as higher-level gameplay mechanics and balancing systems. Added independent design eligibility, reported behavior, interpreted mechanism/tradeoffs, cited or unknown developer rationale, and an explicit context-labelled refinement/recheck. Technical defects cannot search; old scope artifacts remain historical. The bug-focused evaluation stopped after extraction and corrected-scope acceptance remains open. | Codex |
| 2026-10-24 | User approved including documented design approaches even without an acknowledged matching problem. Cases now distinguish change/approach and reported problem/design goal/documented rule, with matching citation roles and absent unsupported fields. Numeric C2–C4 thresholds, live retrieval, technical exclusion and human review remain required. | Codex |

| 2026-10-24 | User clarified direct central-mechanic and player-action/context fit. Prefer comparable play loops, reject generic balancing analogies, preserve documented approaches and separate evidence bases, and withhold abstract or unclear fits. Earlier unapproved evaluation packet is superseded. | Codex |

| 2026-10-24 | With owner approval, renumbered the Steam-comparison plan from this branch's PLAN-022 to PLAN-025 after main introduced a distinct PLAN-022 drift plan. Historical comparison receipts retain their original identifiers; no scope or acceptance change. | Codex |
| 2026-10-24 | Owner approved outright replacement of SearXNG with metered OpenAI Responses web search using the existing account/model. One search request with at most three built-in actions precedes independent Steam/Crawl4AI capture; discovery permits search, assessment and one repair. Preserve actual tool-source provenance, usage, historical freezes, human confirmation and all quality thresholds. | Codex |
