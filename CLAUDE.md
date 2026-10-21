@AGENTS.md

Repo instructions live in `AGENTS.md`, imported above, so every agent (Claude Code, Codex and
others) shares one rule file. Edit `AGENTS.md` rather than adding rules here.

Tooling note: `AGENTS.md` § "Code-intelligence tools: GitNexus and ast-grep" covers the
GitNexus impact check that is required before editing an existing symbol, and how to use
ast-grep for structural search and rewrites. It applies to Claude Code too. The workflows are
the project skills `.claude/skills/gitnexus-*/` (start with `gitnexus-guide`) and
`.claude/skills/ast-grep/` (installed from Hermes; read its repo notes first).
