---
name: gitnexus-refactoring
description: "Use when the user wants to rename, extract, split, move or restructure existing code in this repo safely. Examples: \"Rename this function\", \"Extract this into a module\", \"Move this to report/\", \"Split this class\""
---

# Refactoring with GitNexus and ast-grep (Unwrapathon)

Adapted on 2026-10-21 from `C:\Education-app\.claude\skills\gitnexus-refactoring\SKILL.md`. The
original relies on the MCP `rename` tool, which has no CLI command in GitNexus 1.6.9. Here,
**GitNexus maps the blast radius and ast-grep makes the edit.** Never rename with plain text
find-and-replace. For ast-grep pattern syntax, pitfalls and the offline `validate` helper, see
the `ast-grep` skill (`.claude/skills/ast-grep/`).

## Bind first

Pass `-r Unwrapathon` on every GitNexus call. Check `gitnexus status` and re-index with
`gitnexus analyze --index-only --name Unwrapathon` if the index is stale. A refactor writes to
disk, so confirm that every path ast-grep will touch is inside this repo. Never point ast-grep
at the UT-DOM tree.

## Workflow

```
1. gitnexus impact <X> -r Unwrapathon --direction upstream   → all dependants (see gitnexus-impact-analysis)
2. gitnexus context <X> -r Unwrapathon                       → incoming/outgoing refs, processes
3. Plan the order: contracts → implementations → callers → tests → scripts → web/ string keys
4. Preview with ast-grep (-r without -U), review, then apply with -U
5. gitnexus analyze --index-only --name Unwrapathon          → refresh
6. gitnexus detect-changes -r Unwrapathon --scope all        → only expected files changed
7. pytest; update the plan's §9 execution log if this is a plan step
```

## Rename a symbol

```
- [ ] gitnexus impact old_name -r Unwrapathon (warn on HIGH/CRITICAL; UNKNOWN → confirm with ast-grep)
- [ ] Preview an identifier-only rewrite, scoped to the files that impact/context named:
      ast-grep run -l python -p 'old_name' -r 'new_name' <files…>
- [ ] Review every hunk; drop files where `obj.old_name` belongs to an unrelated object
- [ ] Apply: the same command with -U
- [ ] Text search for remaining string uses ("old_name" in run.json keys, web/, docs, PLANNING plans)
- [ ] Re-index, detect-changes, pytest
```

**Rewrite the bare identifier, never the whole statement.** Tested with ast-grep 0.44.1 on
2026-10-21:

- The pattern `'old_name'` renames the `def`, call sites, `from … import` names and `obj.old_name`
  attributes. It keeps formatting and leaves string literals alone.
- Rewriting the whole statement is destructive:
  - `'from $M import old_name'` → `'from $M import new_name'` also matches
    `from m import old_name, other` and **drops `other`**.
  - `'def old_name($$$A): $$$B'` collapses the function body onto one line.

## Extract or move a module

```
- [ ] context + impact on everything being moved
- [ ] Respect module boundaries (SPEC-001 §3.3): verify/ imports no model client; report/ reads run.json only
- [ ] Create the new module, move the code, keep the UT-DOM citation comments with the moved code
- [ ] ast-grep rewrite the imports ('from unwrapathon.$OLD import $$$N' → new path); preview then -U
- [ ] Re-index, detect-changes, pytest
```

## Risk rules

| Factor | Mitigation |
|---|---|
| More than 5 callers | ast-grep rewrite rather than hand edits |
| `contracts.py` or `run.json` field names | Also update `web/` and the fixture `run.json`; risk at least HIGH |
| String or dynamic references | Text search; GitNexus and ast-grep cannot see them |
| Same name in UT-DOM | Irrelevant: never bind or edit `UT-DOM` |
