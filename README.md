# Unwrapathon — Attributable Theme Tracker

**Status: pre-event prototype, nothing implemented yet.**

A prep prototype for the Unwrapathon (Unwrap.ai's student hackathon, Oct 23–25 2026). It turns
public customer text (Reddit, app-store reviews, YouTube comments, Kaggle customer-support
tweets) into themes and emerging issues, and every insight it shows is backed by quotes that
are checked to appear verbatim in the cited source records.

Pipeline: ingest → dedupe by content hash → embed → kNN block graph → iterative clustering into
themes → per-theme gated exponential-decay temporal memory for emerging-issue detection → LLM
labels each theme citing record IDs and verbatim quotes → verifier checks every quote → insight
cards with a "verified" badge.

Full design: [`PLANNING/specs/SPEC-001-attributable-theme-tracker.md`](PLANNING/specs/SPEC-001-attributable-theme-tracker.md).
Implementation plans: [`PLANNING/index.md`](PLANNING/index.md).
Agent and contributor rules: [`AGENTS.md`](AGENTS.md).

## Build a new game or app in one command

From the repository root, with the Python environment and React dependencies already installed:

    .venv/Scripts/python scripts/build_dataset.py --steam 1091500 --language english
    .venv/Scripts/python scripts/build_dataset.py --gplay com.duolingo --lang en
    .venv/Scripts/python scripts/build_dataset.py --steam 1091500 --offline --dataset steam_1091500_offline --no-serve

The command prints its plan, pulls into the per-app raw cache (or reuses today's pull), builds
with `--no-split`, reports counts, verdicts, label calls/cache hits and every fallback, then
starts the API and React UI. Open http://127.0.0.1:5173 once ready; Ctrl+C stops both and exits 0.
Interrupting a pull or build exits 130 instead.
The first live build normally uses one label call per theme plus group labels, under the
configured free Gemini tier; verification retries and quota retries can add calls.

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
  fresh processed output. The four shared datasets (`spotify_90d`, `spotify_6w`, `gplay_apps`, `steam_games`) are always protected.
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

## Layout

| Path | What it is |
|---|---|
| `src/unwrapathon/` | Python package (pipeline modules) |
| `tests/` | Tests |
| `scripts/` | Pipeline and utility scripts |
| `data/` | Local data; raw, cache and processed data are gitignored |
| `PLANNING/` | Specs and implementation plans — registry in [`PLANNING/index.md`](PLANNING/index.md) |
| `docs/` | Records and research — index in [`docs/README.md`](docs/README.md) |
| `pyproject.toml` | Project metadata and dependencies |
| `.env.example` | Template for API keys (copy to `.env`) |
