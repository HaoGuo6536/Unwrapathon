---
name: gitnexus-debugging
description: "Use when the user is debugging a failure in this repo — a failing test, a wrong pipeline output, an API error, a citation that should or should not verify — and the cause has to be traced through callers and callees. Examples: \"Why is X failing?\", \"Where does this error come from?\", \"Why is this theme REJECTED?\""
---

# Debugging with GitNexus (Unwrapathon)

Adapted on 2026-10-21 from `C:\Education-app\.claude\skills\gitnexus-debugging\SKILL.md`.

## Bind first

Pass `-r Unwrapathon` on every call; `cypher` especially carries no in-band repo. A stale index
describes the code from before the bug, so check `gitnexus status` and re-index with
`gitnexus analyze --index-only --name Unwrapathon` if needed. State the repository and index
freshness alongside the diagnosis.

## Workflow

```
1. Reproduce: run the failing test (pytest -k <name>) or the command; keep the exact error.
2. gitnexus query "<error text or symptom>" -r Unwrapathon     → related flows
3. gitnexus context <suspect> -r Unwrapathon                   → callers / callees
4. gitnexus trace <entry> <suspect> -r Unwrapathon             → shortest path
5. gitnexus cypher "<MATCH …>" -r Unwrapathon                  → custom traces if needed
6. Read the source and confirm the root cause; fix it; re-run the test.
```

## Patterns for this pipeline

| Symptom | Approach |
|---|---|
| Card shows REJECTED or PARTIAL | `context verify`; check the `FailureReason` in `run.json` first. Usually it is a model quote, not a verifier bug (SPEC-001 S8). |
| Wrong theme counts | Trace `ingest` → near-dupe marking → `themes` build; check exclusions from `near_duplicate_of`. |
| Emerging flag fires on a traffic swing | `context` on the gate and signals; check that the share `x = n/N_t` is used, not the raw count (S6.1). |
| API 500 | `query "<route path>"`. FastAPI routes are called by the framework, so the graph may show no callers. |
| Fallback path fired silently | Look for the log line or `run.json` metadata that names the fallback, such as the MiniLM embedder, label propagation, or the Haiku model. |
| Recent regression | `gitnexus detect-changes -r Unwrapathon --scope compare -b main` |

## When the graph cannot see it

Dynamic dispatch, decorators and string keys (`run.json` fields read by `web/`) are invisible
to static calls. Use these instead:

```bash
ast-grep run -l python -p '$X.get("<key>")' src/
```

Also run a text search for the key across `web/`.
