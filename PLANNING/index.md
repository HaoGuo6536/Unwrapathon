# PLANNING registry — Unwrapathon (Attributable Theme Tracker)

> Last audited: 2026-10-20 by /docs-plans audit
> Companion: ../DOCUMENTATION/direction.md (priority and sequencing authority) — not yet created;
> direction linkage is `n/a` until `codebase-documentation` has been run.

All plans were approved LIVE by Hao Guo on 2026-10-20. Suggested order: PLAN-001 → PLAN-007 (parallel
with PLAN-002) → PLAN-003 → PLAN-004 → PLAN-005 → PLAN-006 / PLAN-008 → PLAN-009 → PLAN-010;
PLAN-011 sequences the whole build around the event.

## Live

| ID | Type | Title | Status | Created | Updated | Direction | Specs | Supersedes | Path |
|----|------|-------|--------|---------|---------|-----------|-------|------------|------|
| SPEC-001 | spec | Attributable theme tracker prototype | LIVE | 2026-10-20 | 2026-10-21 | n/a | — | none | specs/SPEC-001-attributable-theme-tracker.md |
| PLAN-001 | plan | Data contracts and package skeleton exist and are tested | LIVE | 2026-10-20 | 2026-10-20 | n/a | SPEC-001 | none | plans/PLAN-001-data-contracts-and-skeleton.md |
| PLAN-002 | plan | Public sources pulled once into an offline JSONL cache | LIVE | 2026-10-20 | 2026-10-21 | n/a | SPEC-001 | none | plans/PLAN-002-source-adapters-and-cache.md |
| PLAN-003 | plan | Cached raw items become deduplicated, segmented evidence records | LIVE | 2026-10-20 | 2026-10-21 | n/a | SPEC-001 | none | plans/PLAN-003-ingest-dedupe-segment.md |
| PLAN-004 | plan | Blocks are embedded, near-duplicates marked, and a kNN graph built | LIVE | 2026-10-20 | 2026-10-20 | n/a | SPEC-001 | none | plans/PLAN-004-embeddings-and-knn-graph.md |
| PLAN-005 | plan | Blocks consolidate into stable, hierarchical themes | LIVE | 2026-10-20 | 2026-10-20 | n/a | SPEC-001 | none | plans/PLAN-005-theme-consolidation.md |
| PLAN-006 | plan | Per-theme gated memory flags emerging and fading themes | LIVE | 2026-10-20 | 2026-10-21 | n/a | SPEC-001 | none | plans/PLAN-006-temporal-gated-memory.md |
| PLAN-007 | plan | A pure-function verifier catches every bad citation | LIVE | 2026-10-20 | 2026-10-20 | n/a | SPEC-001 | none | plans/PLAN-007-citation-verifier.md |
| PLAN-008 | plan | Themes get LLM labels that pass verification after one retry | LIVE | 2026-10-20 | 2026-10-20 | n/a | SPEC-001 | none | plans/PLAN-008-llm-theme-labelling.md |
| PLAN-009 | plan | One pipeline run writes run.json and FastAPI serves it offline | LIVE | 2026-10-20 | 2026-10-20 | n/a | SPEC-001 | none | plans/PLAN-009-trust-run-artifact-api.md |
| PLAN-010 | plan | Judges browse verified insight cards and ask questions | LIVE | 2026-10-20 | 2026-10-20 | n/a | SPEC-001 | none | plans/PLAN-010-insight-card-frontend.md |
| PLAN-011 | plan | Prototype is rebuilt within event rules and demoed in 3 minutes | LIVE | 2026-10-20 | 2026-10-20 | n/a | SPEC-001 | none | plans/PLAN-011-event-build-and-demo.md |

## Archived

| ID | Type | Title | Final status | Created | Archived | Superseded by / reason | Evidence | Path |
|----|------|-------|--------------|---------|----------|------------------------|----------|------|
