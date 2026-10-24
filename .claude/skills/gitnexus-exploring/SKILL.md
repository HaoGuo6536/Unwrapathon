---
name: gitnexus-exploring
description: "Use when the user asks how code in this repo works, wants the architecture or an execution flow explained, or is exploring unfamiliar modules — or wants to look up a borrowed shape in the read-only UT-DOM reference repo. Examples: \"How does labelling work?\", \"What calls verify?\", \"Show me the pipeline flow\""
---

# Exploring with GitNexus (Unwrapathon)

Adapted on 2026-10-21 from `C:\Education-app\.claude\skills\gitnexus-exploring\SKILL.md`.

## Bind first

Pass `-r Unwrapathon` on every call, because about 70 repos are indexed. Run `gitnexus status`
first. If the repo is not indexed or the index is stale, run
`gitnexus analyze --index-only --name Unwrapathon`, or say you are falling back to reading
files. State the repository and index freshness alongside your explanation.

## Workflow

```
1. gitnexus status                                          → indexed? current?
2. gitnexus query "<concept>" -r Unwrapathon -g "<goal>"     → related execution flows
3. gitnexus context <symbol> -r Unwrapathon                 → callers / callees / processes
4. gitnexus trace <from> <to> -r Unwrapathon                → "how does A reach B?"
5. Read the source files for detail.
```

## Map of the intended flow

Use this to aim queries. Module boundaries are set in SPEC-001 §3.3:

```
ingest (adapters → RawItem → EvidenceRecord, Block) → embed → graph (kNN)
  → themes (rounds, hierarchy) → temporal (gate, emerging) → label (Anthropic)
  → verify (pure) → report (trust, run.json, FastAPI, /ask)
```

Good first queries: `"pipeline run"`, `"citation verification"`, `"theme consolidation"`,
`"emerging score"`.

## Looking up the UT-DOM reference (read-only)

To compare a contract with its source without opening files in that repo, run:

```bash
gitnexus context EvidenceRecord -r UT-DOM -f src/knowledge/egks/contracts.py
```

Only read-only commands (`context`, `query`, `cypher`, `trace`) are allowed against `UT-DOM`.
Never import, copy wholesale, edit, or re-index it. Cite the path in a comment wherever you
borrow a shape (see `AGENTS.md`).

## Checklist

```
- [ ] gitnexus status — index current (or fallback stated)
- [ ] query for the concept, with -r Unwrapathon
- [ ] context on key symbols
- [ ] read the source to confirm
- [ ] report the repository and index freshness
```
