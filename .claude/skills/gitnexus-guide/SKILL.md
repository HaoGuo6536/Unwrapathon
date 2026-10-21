---
name: gitnexus-guide
description: "Use when the user asks about GitNexus itself in this repo — which tools exist, how to query the knowledge graph, repo binding, the graph schema, or which GitNexus skill fits a task. Examples: \"What GitNexus tools are available?\", \"How do I use GitNexus here?\""
---

# GitNexus Guide (Unwrapathon)

Adapted on 2026-10-21 from the standard GitNexus 1.6.9 skills in `C:\Education-app\.claude\skills\`.
Differences for this repo: CLI-first, an explicit `-r` on every call, `--index-only` indexing,
ast-grep instead of the MCP-only `rename`, Python caveats, and UT-DOM kept read-only.

## Ground rules for this repo

1. **Index name.** This repo is registered as `Unwrapathon`. Index or refresh it from the repo root with:

   ```bash
   gitnexus analyze --index-only --name Unwrapathon
   ```

   **Always pass `--index-only`.** A plain `analyze` rewrites a generated block into
   `AGENTS.md` and `CLAUDE.md` and installs a second copy of these skills under
   `.claude/skills/gitnexus/`. This repo keeps its GitNexus rules by hand in `AGENTS.md`.
2. **Not indexed yet?** As of 2026-10-21, `gitnexus status` reports "Repository not indexed"
   because `src/unwrapathon/` holds no code. Until it is indexed, say so plainly and fall back
   to ast-grep (`ast-grep run -l python -p '<pattern>'`) and text search. Do not report a
   graph result you did not get.
3. **Always bind the repo.** The global registry holds about 70 repositories, so pass
   `-r Unwrapathon` on every CLI call. If you are using MCP tools, pass `repo: "Unwrapathon"`.
   Never rely on a default.
4. **UT-DOM is read-only reference.** You may run `-r UT-DOM` queries (`context`, `query`,
   `cypher`) to check a borrowed contract shape. Never run `analyze`, `clean`, `remove` or any
   edit workflow against it (see `AGENTS.md`, "Read-only reference repository").
5. **CLI first.** The GitNexus MCP server is not loaded in this project as of 2026-10-21. Use
   the global `gitnexus` CLI. If MCP tools (`impact`, `context`, …) do appear in a session, they
   are equivalent, but keep the repo binding.

## Skills

| Task | Skill |
|---|---|
| Understand architecture / "How does X work?" | `gitnexus-exploring` |
| Blast radius / "What breaks if I change X?" — required before editing an existing symbol | `gitnexus-impact-analysis` |
| Trace bugs / "Why is X failing?" | `gitnexus-debugging` |
| Rename / extract / split / move | `gitnexus-refactoring` |
| Index, status, clean, list | `gitnexus-cli` |
| Tools, schema, repo rules | `gitnexus-guide` (this file) |
| Structural search/rewrite, confirming UNKNOWN results | `ast-grep` (separate skill, installed from Hermes) |

## CLI reference

| Command | What it gives you |
|---|---|
| `gitnexus query "<concept>" -r Unwrapathon [-g <goal>] [-l N]` | Execution flows (processes) related to a concept, grouped and ranked |
| `gitnexus context <symbol> -r Unwrapathon [-f <file>] [--content]` | Callers, callees and the processes a symbol takes part in |
| `gitnexus impact <symbol> -r Unwrapathon [--direction upstream\|downstream] [--depth 3] [-f <file>] [--kind Function\|Class\|Method]` | Blast radius at depth 1, 2 and 3 |
| `gitnexus trace <from> <to> -r Unwrapathon [--from-file …] [--to-file …]` | Shortest call path from A to B |
| `gitnexus detect-changes -r Unwrapathon --scope all\|staged\|unstaged\|compare [-b main]` | Map the git diff to changed symbols and affected flows |
| `gitnexus cypher "<statement>" -r Unwrapathon` | Raw graph query |
| `gitnexus check -r Unwrapathon` | Structural invariants such as circular imports |

MCP-only tools have no CLI command in 1.6.9: `rename`, `explain`, `pdg_query`, `route_map`,
`shape_check` and `api_impact`. For renames, use the ast-grep path in `gitnexus-refactoring`.

## Python caveats

The call graph is built statically. In Python it can miss the following callers, so an empty
caller set means **UNKNOWN**, not "unused":

- FastAPI route functions are called by the framework through decorators, not by your code.
- pydantic validators and `__post_init__` hooks are called implicitly.
- `getattr` or dispatch through a dict of functions.
- Entry points under `scripts/` that are run as `python scripts/x.py`.
- Calls made through `pytest` fixtures.

Confirm with `ast-grep run -l python -p '$X.<name>($$$)'` or with text search.

## Graph schema

- **Nodes:** File, Folder, Function, Class, Method, CodeElement, Community, Process, Route, and
  others.
- **Edges** (stored as `CodeRelation.type`): CALLS, IMPORTS, EXTENDS, DEFINES, CONTAINS,
  MEMBER_OF, HAS_METHOD, ACCESSES, STEP_IN_PROCESS, HANDLES_ROUTE, and others.

```cypher
MATCH (caller)-[:CodeRelation {type: 'CALLS'}]->(f:Function {name: "verify"})
RETURN caller.name, caller.filePath
```
