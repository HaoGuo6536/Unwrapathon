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
