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
- **One exception: PLAN-013 Part C** (approved by Hao Guo on 2026-10-21). A clean clone of
  the reference repo, pinned at a recorded commit, may live at
  `C:\Users\Hao Guo\Documents\CodingProjects\UT-DOM-fgdn-clone\`, and a runner at
  `C:\Users\Hao Guo\Documents\CodingProjects\fgdn-runner\` may import `FGDNLayer` from that
  clone, in its own virtual environment with `torch`. Both stay outside this repo. This repo
  only writes `.npz` inputs for the runner and reads its `.npz` outputs. It never imports the
  clone or the runner, never adds either to `sys.path` / `PYTHONPATH`, and never adds `torch`
  to `pyproject.toml`. The original reference repo is still never edited.

## Code-intelligence tools: GitNexus and ast-grep

Both are installed globally through npm (`gitnexus` 1.6.9, `ast-grep` 0.44.1, also callable as
`sg`). Use them before editing existing code and for structural search. Plain text search is
fine for prose and config files.

### GitNexus (knowledge graph: callers, impact, execution flows)

- **Skills.** Six project skills in `.claude/skills/gitnexus-*/` hold the workflows:
  `gitnexus-guide` (start here), `gitnexus-impact-analysis`, `gitnexus-exploring`,
  `gitnexus-debugging`, `gitnexus-refactoring` and `gitnexus-cli`. They were adapted on
  2026-10-21 from the standard skills in `C:\Education-app\.claude\skills\`. Agents without
  skill support should read the `SKILL.md` files directly.
- **This repo is not indexed yet** (`gitnexus status` → "Repository not indexed"). Once
  `src/unwrapathon/` has real code, index it from the repo root and re-run after large changes:

  ```bash
  gitnexus analyze --index-only --name Unwrapathon
  ```

  **Always pass `--index-only`.** A plain `analyze` injects a generated block into this file
  and `CLAUDE.md` and installs duplicate skills under `.claude/skills/gitnexus/`. The index
  lives in `.gitnexus/`, which is gitignored.
- **Always pass `-r Unwrapathon`.** About 70 repositories are registered globally, so never rely
  on a default repo.
- **Impact check before editing an existing symbol.** Every plan's §4 calls for one:
  `gitnexus impact <symbol> -r Unwrapathon` (upstream dependants by default; add `-f <path>`
  or `--kind Function|Class|Method` to disambiguate).
  - Warn the user before editing on HIGH or CRITICAL risk.
  - Treat zero callers as **UNKNOWN**, not safe. Python decorators, FastAPI routes and dynamic
    dispatch hide callers from the graph, so confirm with ast-grep.
  - Run `gitnexus detect-changes -r Unwrapathon --scope all` before committing code.
  - Record anything surprising in the plan's §6. Creating a brand-new file needs no impact
    check.
- **Other useful commands:** `gitnexus context <symbol>` (callers, callees, processes),
  `gitnexus query "<concept>"` (execution flows related to a concept),
  `gitnexus trace <from> <to>`. Each takes `-r Unwrapathon`.
- **No CLI `rename`.** In GitNexus 1.6.9, `rename` is MCP-only and MCP is not configured here.
  Rename with ast-grep instead, following `gitnexus-refactoring`.
- **Read-only reference repo.** UT-DOM is already indexed as `UT-DOM`. To check a borrowed
  shape, query it with `-r UT-DOM` (e.g. `gitnexus context EvidenceRecord -r UT-DOM`)
  instead of opening its files. GitNexus only reads the index, so the read-only rules above
  still hold. Never run `analyze`, `clean` or `remove` against it from this project.
- **Generated plans.** The `docs-plans` skill expects `gitnexus-plan` to write plans to
  `docs/plans/YYYY-MM-DD-gitnexus-plan-<slug>.md` and `gitnexus-work` to execute them. Those
  skills are not installed in this environment as of 2026-10-20. If they are added, never
  edit or rename a generated plan; register it with `/docs-plans register`.

### ast-grep (syntax-aware search and rewrite)

Use ast-grep instead of regex for any search or refactor that depends on code structure.
Always pass `-l python` (or `-l ts` / `-l tsx` for `web/`). Exit code 1 means no match.

**Skill:** `.claude/skills/ast-grep/` was installed on 2026-10-21 from Hermes Agent's official
optional skill (MIT). Read its `SKILL.md` repo notes first; they are the
Unwrapathon-specific rules. The skill has:

- **Pattern syntax and pitfalls:** `references/patterns.md`, `pitfalls.md` and `recipes.md`.
- **YAML rules:** `references/yaml-rules.md` and `sgconfig.md`.
- **A helper script:** `py -I .claude/skills/ast-grep/scripts/ast_grep_helper.py`. Its
  `validate` subcommand checks a pattern offline. Its `replace` previews by default and applies
  only with `--apply`.

Do not run the skill's `install` scripts: ast-grep is already installed, and they download a
binary.

- **Search:** `ast-grep run -l python -p '<pattern>' src/`, where `$X` matches one node and
  `$$$` matches any sequence, e.g. `-p 'def $F($$$): $$$'` or `-p '$C.messages.create($$$)'`.
- **Rewrite:** add `-r '<replacement>'` to preview, then `-U` to apply. Review the diff
  afterwards and run the tests. To rename something, rewrite the **bare identifier**
  (`-p 'old' -r 'new'`) in the files that impact analysis named. Never rewrite whole
  statements: `from $M import old` → `from $M import new` silently drops the other names in a
  multi-name import.
- **Rule checks that back up this file:**
  - `ast-grep run -l python -p 'sys.path.$M($$$)' src/ scripts/` must find nothing.
  - `ast-grep run -l python -p 'import anthropic' src/unwrapathon/verify/` must find nothing:
    the verifier is model-free.
  - Imports of anything from the UT-DOM tree must not exist.
- **Machine-readable output** for scripts: `--json`.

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
- **Frontend:** React + TypeScript (Vite) in `web/`, with `three` for the WebGL card visuals
  and scroll-flight divider (lazy-loaded); Streamlit as a fallback. The visual world is the
  "Unwrapped" redesign of 2026-10-24: 3px corners on controls and boxes, no blur, Barlow Condensed / Jost /
  Manrope. Its design context lives in `web/PRODUCT.md`, `web/DESIGN.md` and
  `web/.impeccable/` (the impeccable skill's files), kept in `web/` so the repo root stays
  as the planning rules below require.
- **Secrets:** `.env` (gitignored). `.env.example` is the committed template with placeholders
  only. Never commit real keys.

## Layout

| Path | What it is |
|---|---|
| `src/unwrapathon/` | Python package (see its `README.md` for intended modules) |
| `web/` | React UI (see its `README.md`) and its design context files |
| `tests/` | Tests |
| `scripts/` | One-off and pipeline scripts |
| `data/` | Local data; `raw/`, `cache/`, `processed/` are gitignored |
| `.claude/skills/` | Project-specific Claude Code skills |
