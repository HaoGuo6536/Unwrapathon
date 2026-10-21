---
name: gitnexus-cli
description: "Use when the user needs GitNexus CLI housekeeping in this repo: index or re-index it, check index status or freshness, clean the index, or list indexed repos. Examples: \"Index this repo\", \"Is the GitNexus index stale?\", \"Reanalyze the codebase\""
---

# GitNexus CLI (Unwrapathon)

Adapted on 2026-10-21 from `C:\Education-app\.claude\skills\gitnexus-cli\SKILL.md`. This repo
calls the global `gitnexus` (1.6.9, installed through npm). It does **not** use the
`node .gitnexus/run.cjs` runner.

## analyze — build or refresh the index

```bash
gitnexus analyze --index-only --name Unwrapathon
```

Run it from the repo root. The index is written to `.gitnexus/`, which is gitignored.

| Flag | Use here |
|---|---|
| `--index-only` | **Always.** Without it, analyze injects a generated block into `AGENTS.md`/`CLAUDE.md` and installs duplicate skills under `.claude/skills/gitnexus/`. |
| `--name Unwrapathon` | Registers the stable name used by `-r Unwrapathon`. |
| `--force` | Full re-index when the index looks wrong. |
| `--pdg` | Only if you need taint or dependence data (MCP `explain`/`pdg_query`); off by default. |
| `--embeddings` | Off. Not needed for this repo. |

**When to run it:** once the first real code lands in `src/unwrapathon/`, then after each
plan step that adds or moves modules, and before relying on `impact` if the index predates your
last commit. The index is per working tree. During the hackathon (2026-10-23 to 2026-10-25),
re-index after each big merge.

## status — check freshness

```bash
gitnexus status
```

This reports whether the current repo is indexed and at which commit. Compare that commit with
`git rev-parse --short HEAD`; if they differ, the index is stale.

## list — indexed repos

```bash
gitnexus list
```

About 70 repositories are registered, including `UT-DOM` (read-only reference). That count is
why every query passes `-r`.

## clean — delete this repo's index

```bash
gitnexus clean
```

Run this only from this repo's root, and only when the index is corrupt. Never run `clean`,
`remove` or `analyze` against UT-DOM or any other repo from this project.

## Troubleshooting

- **"Repository not indexed":** expected until code exists; run `analyze` as above.
- **"Not inside a git repository":** run it from the repo root.
- **On Windows PowerShell 5.1:** do not redirect native-command stderr with `2>&1`. The Bash
  tool works fine.
- **npm 11 `npx` crash** (`node.target is null`): the global install avoids it. If the global
  `gitnexus` disappears, reinstall it with `npm i -g gitnexus`.
