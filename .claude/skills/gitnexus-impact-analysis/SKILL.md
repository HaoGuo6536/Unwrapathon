---
name: gitnexus-impact-analysis
description: "Use before editing any existing function, class or method in this repo, before committing code changes, or when the user asks what will break, what depends on something, or whether a change is safe. Examples: \"Is it safe to change X?\", \"What depends on this?\", \"Run the impact check for this plan step\""
---

# Impact analysis (Unwrapathon)

Adapted on 2026-10-21 from `C:\Education-app\.claude\skills\gitnexus-impact-analysis\SKILL.md`.
This is the **GitNexus impact check** that every plan's §4 under `PLANNING/plans/` requires
before you edit an existing symbol. Creating a brand-new file or symbol needs no check.

## Bind first

- Every call passes `-r Unwrapathon`, because about 70 repos are indexed. State the binding in
  your report:

  ```
  Repository: Unwrapathon (<abs path>)   Index: <commit> vs HEAD <commit>
  ```

- Check freshness first with `gitnexus status`. If the index is missing or older than HEAD, run
  `gitnexus analyze --index-only --name Unwrapathon`.
- **If the index cannot be built, the check has not been done.** Say so, then fall back to
  ast-grep (below) and label the result "text/AST only".

## Workflow

```
1. gitnexus status                                                    → index exists and is current
2. gitnexus impact <symbol> -r Unwrapathon --direction upstream       → dependants at d=1/2/3
   (disambiguate: -f src/unwrapathon/<file>.py, --kind Function|Class|Method)
3. gitnexus context <symbol> -r Unwrapathon                           → processes it takes part in
4. Edit.
5. gitnexus detect-changes -r Unwrapathon --scope all                 → pre-commit check
6. Report risk with the binding line; record surprises in the plan's §6.
```

## Reading the result

| Depth | Meaning |
|---|---|
| d=1 | **WILL BREAK**: direct callers or importers |
| d=2 | LIKELY AFFECTED |
| d=3 | MAY NEED TESTING |

| Affected | Risk |
|---|---|
| < 5 symbols, few processes | LOW |
| 5–15 symbols, 2–5 processes | MEDIUM |
| > 15 symbols or many processes | HIGH |
| Touches the verifier (`verify/`), the `run.json` schema, or the data contracts | at least HIGH, because every downstream plan depends on them |
| **Zero callers found** | **UNKNOWN**, not LOW |

**Warn the user before editing on HIGH or CRITICAL.** UNKNOWN means the graph could not
answer. In Python that is common: framework-called FastAPI routes, pydantic validators,
`getattr` dispatch, `scripts/` entry points, and pytest fixtures. Confirm with ast-grep before
treating a symbol as unused:

```bash
ast-grep run -l python -p 'my_symbol' src/ scripts/ tests/
```

The bare-identifier pattern finds every code use of the name: the definition, calls, imports
(including multi-name `from m import a, my_symbol`), and `obj.my_symbol`. It skips strings and
comments. To narrow the results, use `'my_symbol($$$)'` for calls or `'$X.my_symbol($$$)'` for
method calls. ast-grep exits with code 1 when nothing matches. Text search catches string references, such
as `run.json` keys read by `web/`.

## detect-changes caveats

- A zero from `detect-changes` only counts if the checkout you edited is the one that was
  diffed. Inside a worktree, run it from that worktree's root.
- If the output looks truncated or partial, re-run with a higher `-l`. A capped list is not a
  clean check.
- For a branch review, use `--scope compare -b main`.

## Example

```
gitnexus status                         → indexed at a1b2c3d, HEAD a1b2c3d
gitnexus impact verify -r Unwrapathon -f src/unwrapathon/verify/verifier.py
  → d=1: label.run.label_theme (CALLS), report.ask.answer (CALLS)
  → d=2: scripts/run_pipeline.main
Risk: HIGH (verifier; feeds the badge). Warned the user before the edit.
Repository: Unwrapathon (C:\Users\Hao Guo\Documents\CodingProjects\Unwrapathon)  Index: a1b2c3d = HEAD
```
