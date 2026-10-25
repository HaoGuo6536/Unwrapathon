# Unwrapathon — Attributable Theme Tracker

**Status: working pre-event prototype.** The single-pass pipeline, the FastAPI backend and the
React UI are built and tested on Google Play app reviews (Spotify among them) and Steam game
reviews.

A prep prototype for the Unwrapathon (Unwrap.ai's student hackathon, Oct 23–25 2026). It turns
public customer text (Google Play and Steam reviews; YouTube comments and Kaggle
customer-support tweets also have adapters) into themes and emerging issues, and every insight
it shows is backed by quotes that are checked to appear verbatim in the cited source records.
Code written here before the event may not be reusable at it; see [`AGENTS.md`](AGENTS.md).

## Pipeline

Shipped runs are single-pass: ingest → embed → themes → temporal → label → purity → group →
report. Each stage reads the previous stage's files under `data/processed/<dataset>/` and
writes its own.

| Stage | What it does |
|---|---|
| ingest | Source adapters pull into a per-app, per-day raw cache, storing only salted author hashes. Text is normalised, exact duplicates (SHA-256) and records under 20 characters are dropped, and long reviews are packed into 40–300-character blocks. |
| embed | Embeds blocks with OpenAI `text-embedding-3-small` at 384 dimensions (cached by model, encoding and exact text), marks near-duplicates at cosine ≥ 0.97 (kept as evidence, left out of counts) and builds an exact kNN graph (k = 15). |
| themes | UMAP + HDBSCAN with a 10% cluster-size cap, then up to five centroid-merge rounds in mean-centred space (τ = 0.6) that refuse chained merges. Pre-merge clusters stay as child themes; theme IDs hash their founding blocks. |
| temporal | Each theme's daily share of reviews feeds a gated, decaying memory. **Emerging** means at least 2× the decayed baseline with n ≥ 5 on two consecutive days; **Fading** and a separate **Shifting** (content drift) readout are written too. |
| label | The LLM (OpenAI `gpt-6-luna` by default, Gemini without an OpenAI key, Anthropic selectable) writes a label, a summary and 3–5 verbatim quotes per theme. A model-free verifier marks it VERIFIED, PARTIAL or REJECTED, with one retry on failure. |
| purity | The same provider judges each verified theme's least typical 25% of members; off-topic blocks go to noise, then temporal and label run again on what remains. |
| group | Merges labelled themes into **topics** (τ = 0.53, plus per-dataset owner overrides) and verifies each topic's label against its members' records. Above 10 topics, the most similar merge without a model call (cosine ≥ 0.40); any still beyond 10 are shown under **Other topics**. |
| report | Adds hand-set trust scores and writes `run.json`, which FastAPI serves read-only to the React UI (Streamlit fallback). Only `POST /ask` calls a model at request time. |

`scripts/run_pipeline.py --dataset <name> --no-split --from <stage> --until <stage>` re-runs
part of the pipeline. Learned review splitting and a two-pass pipeline are built and tested but
not promoted, because their evaluation (E8) failed. The emerging-detection recall bar (E3) also
failed and was accepted. Evaluation results are in [`docs/records/`](docs/records/).

Full design: [`PLANNING/specs/SPEC-001-attributable-theme-tracker.md`](PLANNING/specs/SPEC-001-attributable-theme-tracker.md).
Implementation plans: [`PLANNING/index.md`](PLANNING/index.md).
Agent and contributor rules: [`AGENTS.md`](AGENTS.md).

## Set up

Commands below are for Git Bash on Windows, from the repository root.

1. **Python 3.13** (pinned in `.python-version`). Some tests pin `ast.dump` output and the
   verifier's import set, which only match 3.13.

       py -3.13 -m venv .venv
       .venv/Scripts/python -m pip install -e ".[dev]"

   Add `,ui-fallback` inside the brackets for the Streamlit fallback.
2. **Node 20.19+ or 22.12+** (tested with 24.14.1; `web/.nvmrc` says 24). Vite, rolldown and
   oxlint need it. On older Node, npm only warns and skips their native binaries, so tests,
   lint and build then crash on startup.

       npm ci --prefix web

3. **Secrets.** Copy `.env.example` to `.env` (the dot matters: only `.env` is gitignored) and
   fill in `OPENAI_API_KEY` and `AUTHOR_HASH_SALT`. New builds use the OpenAI key for
   embeddings. `GEMINI_API_KEY` remains an optional labelling provider. The OpenAI key is
   required: `scripts/hub.py`, `scripts/serve.py` and `scripts/build_dataset.py` exit with an
   error at start without it (`--offline` runs, which replay cached data, are exempt), and
   embedding never falls back to a local model.
4. **Embedding model.** New builds use OpenAI `text-embedding-3-small`, 384 dimensions,
   with up to sixteen requests of 256 texts in flight. Cached vectors replay locally;
   `--offline` refuses uncached API embeddings. Model changes require rebuilding
   derived themes; old BGE snapshots keep using their recorded model for questions.
   To explicitly run the local encoder, pass `--embed-model BAAI/bge-small-en-v1.5`
   to `scripts/run_pipeline.py`. Local-model tests marked `slow` need cached weights:

       .venv/Scripts/python -c "from huggingface_hub import snapshot_download; snapshot_download('BAAI/bge-small-en-v1.5')"

   Shifting detection uses a detector trained for the run's embedding model (PLAN-022):
   OpenAI runs need `data/cache/drift/openai_v1/vector_params.json` and BGE runs need
   `data/cache/drift/v2/vector_params.json`. These two files are the only tracked files
   under `data/cache/` (`.gitattributes` keeps their pinned bytes exact); the OpenAI one is
   committed, while the BGE one still has to be added from the machine that trained it.
   Without the file, drift is withheld with a FALLBACK. Existing
   similarity thresholds are retained and need a quality evaluation in the new vector space.

5. **Check.** `.venv/Scripts/python -m pytest` and `npm test --prefix web`. Pytest runs in
   parallel (`-n auto --maxprocesses 8` via pytest-xdist); pass `-n0` to debug serially. A
   fresh clone skips tests that need local datasets, trained gate artifacts, Streamlit or
   `RUN_LIVE_TESTS=1`.
   `tests/test_knn.py` (chunk 37) and the panel pin in `tests/test_drift_rule.py` compare
   exact float32 values from the owner's CPU and can fail by about 1 ulp on other CPUs.

There is no processed data in a fresh clone: build a dataset (below) before the UI has
anything to show, or use the fixture run in [`web/README.md`](web/README.md).

## Run any game or app

    .venv/Scripts/python scripts/hub.py

With the Python environment and web dependencies installed, this starts the loopback hub and
React UI at http://127.0.0.1:5173. Pick an existing dataset in the header, or choose **Add a game
or app**. Search Steam or Google Play by name, or paste a store link or ID; choose the review
window, limit and language, then press Build. A build pulls the newest 30 days first and adds
30 more while it has fewer than 5 topics (untick the option to pull the whole window); a
finished build offers **Add 30 more days**. The hub keeps a warm build worker ready, so a
build pays no start-up imports. A build usually uses 80–350 model answers;
the default cap is 400 (`--call-cap` changes it). The counter measures cached answers, not
every HTTP retry. Note-card rehearsal is optional and uses 1–2 answers. Cached-data-only
builds make no model calls; an `--offline` hub also disables name search, but still parses IDs.

Progress shows stages, elapsed time, answers, logs and Cancel. Cap, quota, cancellation and
interruption hints explain how to Resume: it resubmits the same request with rebuild enabled,
reusing answers already cached. Same-day rebuilds reuse the first pull's window and limit.
Open the result when it finishes; switching datasets reloads the page to discard old answers.
Protected datasets cannot be rebuilt: the Spotify datasets (`spotify_90d`, `spotify_6w`), the
shared `gplay_apps` and `steam_games` datasets, and the Hades, Monster Hunter Wilds and
YouTube evaluation datasets. Streamlit (`--ui streamlit`) has a picker and
points to React for builds; the single-dataset `scripts/serve.py` workflow stays available.

## Build a new game or app in one command

From the repository root, with the Python environment and React dependencies already installed:

    .venv/Scripts/python scripts/build_dataset.py --steam 1091500 --language english
    .venv/Scripts/python scripts/build_dataset.py --gplay com.duolingo --lang en
    .venv/Scripts/python scripts/build_dataset.py --steam 1091500 --offline --dataset steam_1091500_offline --no-serve

The command prints its plan, pulls into the per-app raw cache (or reuses today's pull), builds
with `--no-split`, reports counts, verdicts, label calls/cache hits and every fallback, then
starts the API and React UI. Open http://127.0.0.1:5173 once ready; Ctrl+C stops both and exits 0.
Interrupting a pull or build exits 130 instead.
The first live build normally uses one label call per theme plus group labels and the purity
judge's batched calls (at most 40 blocks each), up to 32 at a time;
verification retries, relabelling after purity and quota retries can add calls.

- Repeat `--steam` or `--gplay` to combine apps from one source; mixing sources is refused.
  Names default to `steam_<id>` / `gplay_<id>` (dots and hyphens become underscores, letters
  lowercase), with `_plus<N>` for additional apps. Override with a portable `--dataset` name.
- `--days` and `--max-items` pass through to the pull CLI. Steam accepts `--language` names
  such as `english` or `french`; Google Play accepts `--lang` codes such as `en` or `fr`,
  plus `--country`. Each language flag is refused for the other source. Omitted flags keep
  the pull CLI's defaults.
- `--offline` needs an earlier live build of the same apps for cached labels, as in the third
  example. It uses the latest per-app raw cache and cached labels only: no pulls or live calls.
- Existing output requires `--rebuild`, the same source and exactly the same app set, checked
  against `dataset.json` `raw_files`. This is an incremental re-run, not a clean rebuild:
  ingest retains existing records, merges new raw-file history and reuses `window_days`;
  other cached artifacts, including old question answers, remain. Use a new `--dataset` for
  fresh processed output. The four shared datasets (`spotify_90d`, `spotify_6w`, `gplay_apps`, `steam_games`) and the three
  evaluation datasets (`steam_1145360`, `steam_2246340`, `gplay_com_google_android_youtube`) are always protected.
- `--no-serve` builds only; `--ui none` serves only the API; `--ui streamlit` uses the installed
  fallback. `--port 8001` changes the API port and React proxy target. Unless `--no-serve`,
  the command checks the API port and UI port (React 5173 or Streamlit 8501) before any pull
  or pipeline work and checks again before launch. See [`web/README.md`](web/README.md).

Raw caches are per app per day, not per dataset or pull settings. A larger `--max-items` or
`--days` still reuses today's file: delete the printed raw file manually to re-pull that day,
or wait for a later day. A new dataset name alone does not refresh it. Empty raw files stop
before the pipeline; tiny pulls can still fail or yield fewer than two themes because of the
cluster floor. An output folder missing `dataset.json` is an incomplete earlier build; the
command refuses it and explains that `data/processed/<name>` is regenerable and may be deleted
manually. The command never deletes these files or folders for you.

## Gameplay comparisons

Open **Compare** for the Steam game selected in the header. It identifies clear gameplay
complaints, proposes a game-inspired change to test, and uses metered OpenAI web search to
seek developer sources. Direct mechanic matches are preferred; broader inspirations remain
labelled as unverified. Steam/local Crawl4AI captures original source material for publisher
and quotation checks. Saved issues can receive a proposal without repeating their searches.
The existing OpenAI key is used; no local search service is required. See the
[operator guide](docs/steam-comparisons.md) for limits, saved evidence and evaluation status.

## Layout

| Path | What it is |
|---|---|
| `src/unwrapathon/` | Python package (pipeline modules; map in its [`README.md`](src/unwrapathon/README.md)) |
| `web/` | React + TypeScript UI ([`web/README.md`](web/README.md)) |
| `tests/` | Tests |
| `scripts/` | Pipeline and utility scripts |
| `data/` | Local data; raw, cache and processed data are gitignored |
| `PLANNING/` | Specs and implementation plans — registry in [`PLANNING/index.md`](PLANNING/index.md) |
| `docs/` | Records and research — index in [`docs/README.md`](docs/README.md) |
| `pyproject.toml` | Project metadata and dependencies |
| `.env.example` | Template for API keys (copy to `.env`) |
