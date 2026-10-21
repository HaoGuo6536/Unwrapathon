# Unwrapathon — Attributable Theme Tracker

Prep prototype for the Unwrapathon (Unwrap.ai student hackathon, Oct 23–25 2026). It ingests
public customer text, clusters it into themes, flags emerging issues over time, and has an LLM
label each theme with cited record IDs and verbatim quotes that a verifier checks before any
insight card earns a "verified" badge.

**Design spec:** [`PLANNING/specs/SPEC-001-attributable-theme-tracker.md`](PLANNING/specs/SPEC-001-attributable-theme-tracker.md).
Read it before planning or implementing anything. Implementation plans and their status are
registered in [`PLANNING/index.md`](PLANNING/index.md).

## Hackathon rule caution

Libraries, API keys and learning prototypes are normally fine, but **pre-written project code
often is NOT allowed at the event.** Code written here before Oct 23 is for learning the
workflow. Re-check the official Unwrapathon rules before reusing any of it during the event.

## Read-only reference repository

`C:\Users\Hao Guo\Documents\CodingProjects\AI Model\UT-DOM_Project` (the owner's UT-DOM research
repo) is a design reference only. This project borrows the *shape* of its EGKS evidence
contracts (`src/knowledge/egks/contracts.py`: `EvidenceRecord`, `TrustBreakdown`,
`VerificationVerdict`) and the *idea* of its FGDN gated-decay memory
(`src/memory/fgdn/fgdn_core.py`).

- **Never edit that repo** from this project.
- **Never `import` it** and never add it to `sys.path` / `PYTHONPATH`.
- **Re-implement contracts by hand** in this repo; do not copy code wholesale.
- **Cite the source path in a comment** wherever a design element is borrowed, e.g.
  `# Shape borrowed from UT-DOM src/knowledge/egks/contracts.py (EvidenceRecord).`

## Planning documents

Specs and implementation plans live under `PLANNING/`, managed by the `/docs-plans` skill; other
docs live under `docs/`. Nothing but `README.md`, `AGENTS.md` and `CLAUDE.md` belongs at the repo
root (plus tooling files such as `pyproject.toml`, and the `PLANNING/` folder).

| Directory | Contents |
|---|---|
| `PLANNING/index.md` | **The registry.** One row per spec/plan with its id and status. Check it first. |
| `PLANNING/specs/` | Design authority (`SPEC-nnn`). Status `DRAFT` or `LIVE` only. |
| `PLANNING/plans/` | Unfinished implementation plans (`PLAN-nnn`). Status `DRAFT` or `LIVE` only; execute only `LIVE` ones. |
| `PLANNING/archive/` | `COMPLETED`, `SUPERSEDED` or `CANCELLED` specs and plans. Do not plan from these. |
| `docs/plans/` | Inbox for `gitnexus-plan` generated plans only; never put hand-written plans here. |
| `docs/records/` | Execution records and decisions — what happened, not what will happen. |
| `docs/research/` | Research notes and findings (hackathon intel, dataset notes). |

Never copy a spec or plan; move it, and change its status with `/docs-plans status`. Never
delete one: `CANCELLED` + archive is the strongest action. Index of `docs/`: `docs/README.md`.

## Stack

- **Pipeline:** Python 3.11+ — `sentence-transformers`, `hdbscan` / `umap-learn` or
  scikit-learn, `networkx`, `anthropic` SDK, FastAPI. Dependencies in `pyproject.toml`.
- **Frontend:** TBD. React + TypeScript preferred (matches Unwrap's stack); Streamlit as a
  fallback.
- **Secrets:** `.env` (gitignored). `.env.example` is the committed template with placeholders
  only. Never commit real keys.

## Layout

| Path | What it is |
|---|---|
| `src/unwrapathon/` | Python package (see its `README.md` for intended modules) |
| `tests/` | Tests |
| `scripts/` | One-off and pipeline scripts |
| `data/` | Local data; `raw/`, `cache/`, `processed/` are gitignored |
| `.claude/skills/` | Project-specific Claude Code skills |
