# PLANNING registry — Unwrapathon (Attributable Theme Tracker)

> Last audited: 2026-10-20 by /docs-plans audit
> Companion: ../DOCUMENTATION/direction.md (priority and sequencing authority) — not yet created;
> direction linkage is `n/a` until `codebase-documentation` has been run.

All plans were approved LIVE by Hao Guo on 2026-10-20. Suggested order: PLAN-001 → PLAN-007 (parallel
with PLAN-002) → PLAN-003 → PLAN-004 → PLAN-005 → PLAN-006 / PLAN-008 → PLAN-009 → PLAN-010;
PLAN-011 sequences the whole build around the event. PLAN-012 (theme quality) and PLAN-013 (S6.4
gate training and FGDN-style drift memory) were added on 2026-10-21 and approved LIVE by Hao Guo the same day.

## Live

| ID | Type | Title | Status | Created | Updated | Direction | Specs | Supersedes | Path |
|----|------|-------|--------|---------|---------|-----------|-------|------------|------|
| SPEC-001 | spec | Attributable theme tracker prototype | LIVE | 2026-10-20 | 2026-10-24 | n/a | — | none | specs/SPEC-001-attributable-theme-tracker.md |
| PLAN-011 | plan | Prototype is rebuilt within event rules and demoed in 3 minutes | LIVE | 2026-10-20 | 2026-10-20 | n/a | SPEC-001 | none | plans/PLAN-011-event-build-and-demo.md |
| PLAN-019 | plan | Topics stay honest and distinct on datasets the system was not tuned on | DRAFT | 2026-10-23 | 2026-10-23 | n/a | SPEC-001 | none | plans/PLAN-019-honest-distinct-topics-on-unseen-data.md |
| PLAN-020 | plan | A new product builds in about a minute without losing accuracy | LIVE (Leifeng Chen; for Hao Guo's review) | 2026-10-24 | 2026-10-24 | n/a | SPEC-001 | none | plans/PLAN-020-fast-builds.md |
| PLAN-021 | plan | OpenAI embeddings replace CPU encoding and are benchmarked on identical reviews | LIVE (user request in Codex) | 2026-10-24 | 2026-10-24 | n/a | SPEC-001 | none | plans/PLAN-021-openai-embeddings.md |
| PLAN-022 | plan | The Shifting readout works on OpenAI-embedded datasets | LIVE (Leifeng Chen; for Hao Guo's review) | 2026-10-24 | 2026-10-24 | n/a | SPEC-001 | none | plans/PLAN-022-e10-drift-on-openai-embeddings.md |
| PLAN-023 | plan | Reviews split by topic with fixed rules, compared by eye against length splitting | LIVE (Leifeng Chen; for Hao Guo's review) | 2026-10-24 | 2026-10-24 | n/a | SPEC-001 | none | plans/PLAN-023-rule-based-topic-splitting.md |

## Archived

| ID | Type | Title | Final status | Created | Archived | Superseded by / reason | Evidence | Path |
|----|------|-------|--------------|---------|----------|------------------------|----------|------|
| PLAN-001 | plan | Data contracts and package skeleton exist and are tested | COMPLETED | 2026-10-20 | 2026-10-21 | done: every §8 item checked | `2ff4ed8` (code), `0e30436` (log); contract, config and repo-rule tests pass | archive/plans/PLAN-001-data-contracts-and-skeleton.md |
| PLAN-002 | plan | Public sources pulled once into an offline JSONL cache | COMPLETED | 2026-10-20 | 2026-10-21 | done: every §8 item checked | `8d9f513`; 63,596-review Spotify pull; adapter and cache tests pass | archive/plans/PLAN-002-source-adapters-and-cache.md |
| PLAN-003 | plan | Cached raw items become deduplicated, segmented evidence records | COMPLETED | 2026-10-20 | 2026-10-21 | done: every §8 item checked | `88d39a4` (code), `e2ea228` (real ingest log); re-ingest adds 0 | archive/plans/PLAN-003-ingest-dedupe-segment.md |
| PLAN-007 | plan | A pure-function verifier catches every bad citation | COMPLETED | 2026-10-20 | 2026-10-21 | done: every §8 item checked | `60bd037` (code), `a7bca2f`; E4 PASS ([record](../docs/records/2026-10-21-eval-e4-verifier.md)) | archive/plans/PLAN-007-citation-verifier.md |
| PLAN-004 | plan | Blocks are embedded, near-duplicates marked, and a kNN graph built | COMPLETED | 2026-10-20 | 2026-10-21 | done: every §8 item checked | `9bc8308` (code), `fe2ffad`; E1 PASS ([record](../docs/records/2026-10-21-eval-e1-dedupe.md)) | archive/plans/PLAN-004-embeddings-and-knn-graph.md |
| PLAN-005 | plan | Blocks consolidate into stable, hierarchical themes | COMPLETED | 2026-10-20 | 2026-10-21 | done: every §8 item checked | `149b029` (code), `fbc2e82`; E2 PASS with a post-hoc centred threshold ([record](../docs/records/2026-10-21-eval-e2-clustering.md)) | archive/plans/PLAN-005-theme-consolidation.md |
| PLAN-008 | plan | Themes get LLM labels that pass verification after one retry | COMPLETED | 2026-10-20 | 2026-10-21 | done: every §8 item checked | `2365aad` (code), `e5e1489`; E5 PASS, 100% VERIFIED ([record](../docs/records/2026-10-21-eval-e5-labelling.md)) | archive/plans/PLAN-008-llm-theme-labelling.md |
| PLAN-009 | plan | One pipeline run writes run.json and FastAPI serves it offline | COMPLETED | 2026-10-20 | 2026-10-21 | done: every §8 item checked | `52dfb0e` (code), `ad17421`; E6 PASS, 36.7 s for 19,923 blocks ([record](../docs/records/2026-10-21-eval-e6-end-to-end.md)) | archive/plans/PLAN-009-trust-run-artifact-api.md |
| PLAN-006 | plan | Per-theme gated memory flags emerging and fading themes | COMPLETED | 2026-10-20 | 2026-10-21 | done: every §8 item checked; item 2 closed as failed by owner decision R4 | `8eec262`, `4caefef`; E3 FAIL, accepted ([record](../docs/records/2026-10-21-eval-e3-temporal-gate-profiled.md)) | archive/plans/PLAN-006-temporal-gated-memory.md |
| PLAN-010 | plan | Judges browse verified insight cards and ask questions | COMPLETED | 2026-10-20 | 2026-10-21 | done: every §8 item checked; walkthrough signed off by owner decision R10 | `a91ffb2` (UI overhaul), `5bd51d5` (one-command build); walkthrough ([record](../docs/records/2026-10-21-frontend-walkthrough.md)) | archive/plans/PLAN-010-insight-card-frontend.md |
| PLAN-013 | plan | The gate is trained at real-data scale and an FGDN-style memory tracks theme drift | COMPLETED | 2026-10-21 | 2026-10-22 | done: every §8 item checked; item 1 (E3) closed as failed by owner decision R4; Shifting signed off by owner decision R21 | `8eec262`, `4caefef` (Part A), `2d169ae` (Part B), `0b658c3` (Part C), `82e01a7` (change 14); E10 PASS ([record](../docs/records/2026-10-21-eval-e10-drift.md)) | archive/plans/PLAN-013-gate-training-and-fgdn.md |
| PLAN-012 | plan | Themes are distinct, mixed reviews count for each topic, and runs reproduce | COMPLETED | 2026-10-21 | 2026-10-22 | done: every §8 item checked; E7 signed off (R20); E8 closed as failed and the two-pass run as not deployed by owner decision R23 | `49fc2ba` (purity), `47ce6a1` (owner override); E7 PASS ([record](../docs/records/2026-10-22-eval-e7-owner-granularity.md)), E9 PASS | archive/plans/PLAN-012-theme-quality.md |
| PLAN-014 | plan | A review-level multi-topic gate is tested as the last cheap splitter attempt | COMPLETED | 2026-10-22 | 2026-10-22 | done: every §8 item checked; early stop, a perfect gate reaches F1 0.7496 below the owner's 0.75; E8 stays failed (R23) | measurement only; EARLY STOP ([record](../docs/records/2026-10-22-eval-e8-v5-gated-student.md)) | archive/plans/PLAN-014-splitter-multi-topic-gate.md |
| PLAN-015 | plan | A TRAIN-only pilot tests Gemini as the splitter against E8's metrics | COMPLETED | 2026-10-22 | 2026-10-23 | done: every §8 item checked; FAIL on false splits (20/281, limit 14); Gemini as the splitter closed, E8 stays failed (R23) | measurement only; FAIL ([record](../docs/records/2026-10-23-eval-e8-gemini-splitter-pilot.md)) | archive/plans/PLAN-015-gemini-splitter-pilot.md |
| PLAN-016 | plan | Shipped thresholds hold on datasets they were not tuned on | COMPLETED | 2026-10-22 | 2026-10-23 | done: every §8 item checked; E11 fails (YouTube T4, accepted by the owner; B1 fails on all three datasets, judged by Claude at the owner's request); nothing retuned | `d66d39c` (A1 deployed); E11 FAIL ([record](../docs/records/2026-10-23-eval-e11-generalization.md)) | archive/plans/PLAN-016-threshold-generalization.md |
| PLAN-017 | plan | Unwrapped presents the verified topics, and a ransom-note bot answers only in verified fragments | COMPLETED | 2026-10-23 | 2026-10-23 | done: every §8 item checked; E12 and E13 pass, Hades U6 after the step-8 quote fix (Deviation 5) | `cfcf444` (UI), `e90f5ae` (quote fix); E12/E13 PASS ([record](../docs/records/2026-10-23-eval-e12-e13-unwrapped-ransom.md)) | archive/plans/PLAN-017-unwrapped-and-ransom-note.md |
| PLAN-018 | plan | The owner builds and opens a dataset for any Steam game or Google Play app from the UI | COMPLETED | 2026-10-23 | 2026-10-23 | done: every §8 item checked; H1–H7 pass; live Silksong build from the UI used 140 of 400 Gemini answers | `ecf53a9` (hub), `5db1f3c` (UI); H7 PASS ([record](../docs/records/2026-10-23-hub-live-build.md)) | archive/plans/PLAN-018-build-any-game-or-app-from-the-ui.md |
