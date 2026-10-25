# Backend and storage map

Inspected 2026-10-24, repository commit `274aca0`. This describes the checked-out
implementation, with SPEC-001 as context. It is an inspection record, not an
implementation plan. No builds, downloads, provider requests or backend changes were made.

## What is actually here

The local `data/` tree contains **one file: `README.md`, 503 bytes**. There are no
raw pulls, embedding caches, build histories or processed datasets in this checkout.
Test fixtures under `tests/fixtures/` are separate from backend working data.

The default data root is
`C:\Users\yifan\OneDrive\Documents\Unwrap\Unwrapathon\data`.
`UNWRAPATHON_DATA_DIR` can redirect it; no assignment was found in the current process
or the repository `.env`. This inventory does not describe other machines or a separately
configured running service.

Persistence is **local JSON/JSONL and NumPy/SciPy files**. The inspected application
does not use a relational database, hosted database, vector database, or Redis.

## Request and build flow

```mermaid
flowchart TD
    UI[React UI on localhost:5173] -->|/api proxy| HUB[ASGI hub on localhost:8000]
    HUB --> CAT[Dataset catalog and store search]
    HUB -->|POST /builds| JOB[One active build job]
    JOB --> WORK[Warm worker or build subprocess]
    WORK --> SRC[Steam or Google Play adapter]
    SRC --> RAW[Raw JSONL cache]
    RAW --> ING[Ingest, dedupe, segment]
    ING --> EMB[Local embeddings and kNN graph]
    EMB --> THEME[Theme clustering]
    THEME --> TIME[Daily temporal state]
    TIME --> LAB[Provider labels and mechanical verification]
    LAB --> PUR[Purity judge; rerun temporal and labels]
    PUR --> GROUP[Topic grouping and verified labels]
    GROUP --> RUN[run.json snapshot]
    RUN --> EXTRA[Review metadata, fragments, Unwrapped recap]
    HUB -->|/d/slug/...| API[Per-dataset FastAPI app]
    RUN --> API
    EXTRA --> API
    API --> READ[Topics, themes, evidence, emerging, recap]
    API --> QA[Ask and ransom-note questions]
    QA --> REHEARSED[Validated rehearsal answers]
    QA -->|Live question plus selected evidence| LLM[Configured model provider]
```

The hub is the outer router and build controller. Each dataset has an inner FastAPI
app loaded from its finished snapshot. Reading cards does not rerun the pipeline.
The normal hub/CLI build uses the single-pass stages below; the runner also contains
unpromoted learned-split/two-pass research infrastructure.

| Component | Code | Responsibility |
|---|---|---|
| Startup | [`scripts/hub.py`](../../scripts/hub.py), [`scripts/serve.py`](../../scripts/serve.py) | Multi-dataset hub or single-dataset server; React/Streamlit startup. Hub binds to loopback. |
| Routing/catalog | [`hub/app.py`](../../src/unwrapathon/hub/app.py) | Dataset discovery, Host/Origin checks, dataset routing, in-memory app cache. |
| Builds | [`hub/jobs.py`](../../src/unwrapathon/hub/jobs.py), [`hub/worker.py`](../../src/unwrapathon/hub/worker.py), [`build_dataset.py`](../../scripts/build_dataset.py) | Validate requests, pull data, run pipeline, persist progress/logs, cancel/resume. A second concurrent build receives 409. |
| Pipeline | [`run_pipeline.py`](../../scripts/run_pipeline.py) | `ingest → embed → themes → temporal → label → purity → group → report → unwrapped`. Purity reruns temporal and labels. |
| Evidence | [`ingest/`](../../src/unwrapathon/ingest/) | Source adapters, normalization, deterministic record IDs, deduplication, text blocks. |
| Semantic analysis | [`embed/`](../../src/unwrapathon/embed/), [`graph/`](../../src/unwrapathon/graph/), [`themes/`](../../src/unwrapathon/themes/) | Local vectors, similarity graph, hierarchical theme membership. |
| Trends | [`temporal/`](../../src/unwrapathon/temporal/) | Daily review shares, EMA memory, emerging/fading flags; optional hash-pinned drift model. |
| Labels and proof | [`label/`](../../src/unwrapathon/label/), [`verify/`](../../src/unwrapathon/verify/) | Provider output, retries and cached answers; pure verification of record membership and verbatim spans. |
| Serving | [`report/`](../../src/unwrapathon/report/) | Trust formulas, snapshot construction, recap, evidence retrieval and question endpoints. |

## Files the backend writes

Paths below are relative to the effective data root. These are implemented storage
locations; none of these working artifacts is present locally at inspection time.

| Location | What is stored | Writer / purpose |
|---|---|---|
| `raw/<source>/<app>/<date>.jsonl` | Public text, source URL, external review/comment ID, salted author hash, source timestamp and source metadata. Google Play uses source folder `app_store`; Steam uses `steam`. Legacy pulls can omit the app folder. | Source pull scripts and `ingest/cache.py`; reusable raw input. |
| Beside raw files: `<date>.window.json` | `since` timestamp and requested `days`. | Tracks how far a chunked pull reaches. Same-day raw files can be extended with older reviews; existing external IDs win. |
| `cache/embeddings/<model-and-encoding>/cache.npz` | Exact-text SHA-256 hashes and unrounded float32 vectors, separated by model and encoding scheme. The NPZ does not contain the original text. | `embed/cache.py`; shared across datasets. |
| `cache/labels/<request-hash>.json` | Parsed labels/quotes, served model, usage, stop/refusal/fallback/error information and API-call count. Purity results also use this cache through a private envelope. | `label/cache.py`; key hashes provider, model, prompts, schema and generation settings. The full request prompt is not a field in the normal cache value. |
| `cache/builds/<job-id>/job.json` | Original build request, dataset slug, state, stage, completed stages, start/elapsed time, answer cap/count, pull and result summaries, errors/hints, log tail and child-process recovery details. | `hub/jobs.py`; reloaded on hub restart. |
| `cache/builds/<job-id>/log.txt`, `cache/builds/spare.json` | Build stdout/stderr log; spare worker PID and process creation identity. | Build audit and interrupted-process recovery. |
| `processed/<dataset>/dataset.json`, `display.json` | Dataset name/source, raw-file history (absolute paths), creation time, window; optional display title. | Ingest manifest and hub display metadata. |
| `processed/<dataset>/records.jsonl` | Full retained evidence records and nested text blocks; detailed fields below. | Ingest; embedding stage updates near-duplicate pointers. |
| `processed/<dataset>/duplicates.jsonl`, `ratings.json` | Exact-duplicate source IDs/URLs/content hashes with retained-record pointers; record-to-stars mapping, with null for missing or unsupported scores. | Ingest accounting and ratings join. |
| `processed/<dataset>/block_embeddings.npy`, `block_ids.txt`, `record_embeddings.npy`, `record_ids.txt` | Rounded float32 embedding matrices and their ordered row IDs. Default encoder is local BGE-small, 384 dimensions. | Embed stage; no vector database. |
| `processed/<dataset>/knn.npz` | Sparse block-to-block cosine-similarity graph. | Graph export. NetworkX views are constructed in memory. |
| `processed/<dataset>/themes.jsonl` | Stable theme IDs, block/record membership, centroids, hierarchy and contract fields for counts/state/labels. Ordinary theme construction writes membership; later stages provide separate enriched artifacts. | Themes stage; purity can revise membership. |
| `processed/<dataset>/temporal.json` | Daily grid and total traffic, per-theme counts/share/memory/gate/emergence series, emerging/fading flags, ranking, optional drift scores/quotes, policy, settings hash and diagnostics. | Temporal stage. Deployed scalar detector is EMA with alpha 0.12; learned scalar-gate training is research. |
| `processed/<dataset>/labels.jsonl` | Each theme-label attempt, requested/served models, label/summary/quotes, verifier result/failures, warnings, usage, cache hit and errors. | Label stage; both attempts retained when retried. |
| `processed/<dataset>/purity_input.json`, `purity.json`, `purity_spotcheck.md` | Frozen pre-purity inputs, judged block membership, removals, batch/cache/error information, agreement diagnostics and sample judgements. | Purity pass. |
| `processed/<dataset>/groups.jsonl`, `group_stats.json` | Topic-group IDs and theme membership, topic labels/verdicts/attempts, daily counts/state, cap merge/set-aside flags; algorithm/input hashes, overrides, temporal pin and statistics. | Group stage; `group_id` becomes API `topic_id`. |
| `processed/<dataset>/run.json` | Validated serving snapshot: metadata, enriched themes, topics and a compact evidence-record index. | Report stage. Main API data source. |
| `processed/<dataset>/review_meta.json` | Record-level stars, recommendation, helpful votes, app version and playtime hours, where available; no dedicated reviewer-identity fields. | Model-free metadata join after report. |
| `processed/<dataset>/fragments.json`, `unwrapped.json` | Attributable member spans with block/row indexes; recap cards with counted numbers, scope IDs, quotes, verification/withholding and input fingerprints. | Model-free Unwrapped stage. |
| `processed/<dataset>/ask_cache.json` | Rehearsed question text, selected themes, date window, answer label/quotes/verdict, evidence IDs and error/source. | Explicit `scripts/prerun_ask.py`. Live `/ask` does not write it. |
| `processed/<dataset>/ransom_cache.json`, `ransom_rehearsals.jsonl` | Rehearsed questions and attributed fragments; question vectors, ordered evidence pools, embedding model, ranking, attempts, provider response text and latency. JSONL audit appends across rehearsals. | Explicit rehearsal script or hub build rehearsal. Live `/ransom` does not write these files. |
| `processed/<dataset>/*_stats.json`, `themes_meta.json`, `pipeline_timings.json`, `pipeline_pass_timings.json` | Counts, model/algorithm/settings/input fingerprints, durations, cache usage and explicit fallbacks. | Individual stages and pipeline runner. |

Optional research storage also includes `cache/gate/`, `cache/drift/v2/`,
`cache/splitter/`, `cache/split/`, per-dataset `centroid_series.npz`,
`split_stats.json`, `split_manifest.json`, and `pass1/`. These hold learned parameters,
training/evaluation artifacts or two-pass snapshots. The real FGDN experiment exchanges
NPZ files with a separate external runner; the shipped backend does not import UT-DOM
or use that runner as an application database.

## Data relationships and fields

```mermaid
flowchart LR
    RAW[RawItem] -->|normalize and dedupe| REC[EvidenceRecord]
    REC -->|one to many| BLK[Block]
    BLK -->|semantic membership| TH[Theme]
    TH -->|root themes partitioned| TOP[Topic / ThemeGroup]
    TH --> CIT[Label citations: record ID plus quote]
    TOP --> CIT
    CIT --> REC
    REC -->|row IDs| VEC[Separate embedding arrays]
```

- **RawItem:** `source_type`, `source_uri`, `external_id`, `author_hash`, `text`,
  `source_timestamp`, `metadata`. Google Play metadata includes app ID, stars, helpful
  votes and version. Steam includes recommendation, helpful votes, playtime, purchase/free/
  early-access flags and update time. Adapters also record fetch time and version.
- **EvidenceRecord:** `record_id`, source type/URL, `content` (normalized), `content_raw`,
  content SHA-256, source/ingest timestamps, provenance (adapter/version/fetch time/external
  ID), optional trust, nested blocks and `near_duplicate_of`. It does **not** retain
  `author_hash` or arbitrary raw metadata; those remain in raw files, with selected metadata
  joined into sidecars. Embeddings are excluded from its JSON serialization.
- **Block:** `block_id = record_id:ordinal`, parent record ID, ordinal, normalized-content
  start/end offsets, text, optional theme ID. Its embedding is also excluded from JSON.
- **Theme:** ID, member block and record IDs, centroid, parent ID, bucket counts and optional
  state/label/verdict. `run.json` enriches it with child IDs, countable record count, trust,
  label-attempt history and optional drift.
- **Topic:** ID, root-theme IDs, label/verdict, bucket counts/state, trust, `merged_by_cap`
  and `set_aside`. Topic counts use a distinct-record union. Multiple blocks from a review
  can land in different themes; duplicate counting within a theme/topic is avoided.
- **Run record view:** only `source_type`, `source_uri`, `content_raw`, `timestamp_source`,
  keyed by record ID. The snapshot includes the union of records belonging to themes;
  noise-only records remain in `records.jsonl` and are absent from the serving index.
- **Verification:** verdict, checked/passed counts, failing record/quote/reason and explanation.
  It establishes attributable quoted evidence. It does not independently establish that an
  LLM's interpretation of a theme is correct. Trust scores use explicit hand-set formulas.

Contracts: [`contracts.py`](../../src/unwrapathon/contracts.py),
[`run_artifact.py`](../../src/unwrapathon/report/run_artifact.py),
[`label/models.py`](../../src/unwrapathon/label/models.py),
[`themes/groups.py`](../../src/unwrapathon/themes/groups.py).

## API surface

React sends `/api/...`; Vite strips `/api` and proxies to loopback port 8000 by default.
Dataset endpoints support `/d/<slug>/...` through the hub; an unprefixed dataset request
uses its default dataset. The UI stores the last selected slug in browser localStorage
under `unwrapathon.dataset`; this is separate from backend storage.

| Method and backend path | Returns / effect | Disk writes or network |
|---|---|---|
| `GET /hub` | Offline/build/search capabilities, answer cap, default dataset. | Read only. |
| `GET /datasets` | Built dataset catalog, counts/window, protection/loading flags. | Reads manifests and snapshots. |
| `GET /search` | Steam/Google Play name search, or parsed store ID/link. | Store network calls for names; in-memory cache. |
| `POST /builds` | Starts build; returns 202 and job. | Writes raw/processed/cache/log artifacts; live builds call stores and model provider. |
| `GET /builds`, `GET /builds/{job_id}` | Persisted job history/progress/log tail. | No new application data. |
| `DELETE /builds/{job_id}` | Cancels a build. | Updates job state; this is not dataset deletion. |
| `GET /topics`, `GET /topics/{topic_id}` | Ranked topic list or detail. | In-memory snapshot. |
| `GET /themes`, `GET /themes/{theme_id}` | Ranked root summaries; full detail includes centroid/membership/attempts and child summaries. | In-memory snapshot. |
| `GET /emerging?all=false` | Emerging roots, or all roots sorted by emergence. | In-memory snapshot. |
| `GET /records/{record_id}` | Compact source record including original text and URL. | In-memory snapshot; unknown or noise-only IDs are 404. |
| `GET /unwrapped` | Validated recap; 404 if unavailable/stale. | Loaded sidecar. Card C8 is composed in memory from a valid note rehearsal. |
| `POST /ask` | Verified-evidence Q&A; validated rehearsal first. | Live mode embeds question locally and calls configured provider; no automatic response persistence. |
| `POST /ransom` | Attributed fragments; rehearsal first, live or `lucky_dip` mode. | Live mode calls provider; lucky dip selects locally; no automatic response persistence. |

Pipeline model calls create theme/topic labels and judge purity. Live question calls send
the question and selected public evidence. Code defaults to OpenAI, falls back to Gemini
when no OpenAI key is configured, and supports Anthropic selection. This is source-code
configuration, not a claim about which provider is running on this machine.

## Memory, retention and ownership

- The hub retains up to **3 dataset apps** by default using an LRU. Their parsed snapshots,
  prepared response dictionaries and validated rehearsal answers live in RAM. Question
  embedders are shared by model name and are not evicted with the dataset apps.
- Store-search results use a **600-second TTL**, capped at **256 query entries** in memory.
  Search results are not written as a database or disk history.
- A successful or terminal build evicts the dataset app/catalog entry so subsequent access
  reloads artifacts. A loaded app otherwise serves its snapshot; it does not watch every
  file for changes on each card request.
- Raw author identity is replaced with salted HMAC-SHA256 in adapter output. Public text
  and source URLs are still stored verbatim; Steam's optional profile-link setting embeds
  a public Steam account ID in the URL. This is pseudonymization, not text anonymization.
- API credentials and the author-hash salt are configuration in environment variables/
  gitignored `.env`, not fields in the normal evidence/snapshot contracts. No credential
  values are included in this map. Embedding model weights use the Hugging Face cache,
  which was not inventoried here.
- Raw files, model-response caches and build logs have **no age-based expiry implemented**.
  Processed outputs are replaced on reruns. Rebuild ingestion keeps existing records and
  raw-file history; selecting a shorter window does not act as deletion of earlier records.
- Purity membership changes explicitly invalidate selected derived files, including
  `run.json` and `ask_cache.json`, before rebuilding. Other stale artifacts are rejected by
  input hashes, temporal pins or re-verification. This is validity checking, not retention.
- Most JSON/array writers use temporary files and atomic replacement. The whole multi-stage
  build is not one database transaction, so interrupted builds can leave partial outputs.
- Working raw/cache/processed directories are gitignored. No backend account store,
  authenticated user sessions, or automatic live chat transcript store was found.

## Inspection method

Read the planning registry, SPEC-001, pipeline, route handlers, contracts, persistence
helpers and source adapters. Used Python AST inspection to enumerate route decorators,
model fields and persistence calls, then confirmed behavior in source. GitNexus and
ast-grep were unavailable on this machine's PATH/global npm install, so no graph-index
freshness or call-graph result is claimed. Inventory used filesystem metadata; no app
was started and no existing data was changed.
