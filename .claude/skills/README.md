Project-specific Claude Code skills for this repo go in this directory.

| Skill | Use for |
|---|---|
| `gitnexus-guide` | Start here: GitNexus rules for this repo (`-r Unwrapathon`, `--index-only`, UT-DOM read-only) and the command reference |
| `gitnexus-impact-analysis` | The impact check required before editing an existing symbol, and before committing |
| `gitnexus-exploring` | How code works; execution flows; read-only UT-DOM lookups |
| `gitnexus-debugging` | Tracing a failure through callers and callees |
| `gitnexus-refactoring` | Rename, extract and move, using GitNexus for blast radius and ast-grep for the edit |
| `gitnexus-cli` | Index, status, list, clean |
| `ast-grep` | Structural search and rewrite, YAML lint rules, and an offline pattern validator. Installed 2026-10-21 from Hermes Agent's official optional skill (MIT); the repo notes at the top of its `SKILL.md` override the upstream text. Do not run its `install` scripts |

The `gitnexus-*` skills were adapted on 2026-10-21 from the standard GitNexus 1.6.9 skills in
`C:\Education-app\.claude\skills\`. Edit them here. `gitnexus analyze --index-only` never
overwrites them; a plain `gitnexus analyze` would install a second copy under
`.claude/skills/gitnexus/`.
