---
id: PLAN-021
type: plan
title: OpenAI embeddings replace CPU encoding and are benchmarked on identical reviews
status: LIVE
created: 2026-10-24
updated: 2026-10-24
owner: yifan
specs: [SPEC-001]
---

# PLAN-021 — OpenAI embeddings

## 1. Authorization and outcome

User request in Codex, 2026-10-24: switch to `text-embedding-3-small` using the key
in `.env`, and benchmark how much faster it is. Use 384 dimensions as discussed.

## 2. Scope

Make OpenAI the default encoder for new builds. Keep explicit local models and old
caches usable. Use bounded concurrent requests, exact token limits, row validation,
and a provider/dimension/preprocessing-specific cache namespace. Never fall back to
a different vector space on an API error. Update grouping and offline replay.

## 3. Benchmark

This checkout has no cached reviews or Hugging Face weights. Fetch at most 1,000
public English Silksong reviews and freeze the input. Measure both encoders on the
same deduplicated block/record texts, uncached, on this machine. Separate setup and
download time from repeated encoding time. Report median, individual samples,
API usage, cache replay, and downstream graph/clustering timings where feasible.
Do not claim end-to-end labelled build performance or semantic-quality parity.

## 4. Impact and implementation

Before edits: read SPEC-001 and the GitNexus/ast-grep workflows. Both executables
are unavailable here; Python AST caller inspection is the fallback (not a graph
impact check). Embedder has callers in embedding, grouping, hub/serve, rehearsals,
splitter evaluation/training, and drift fixtures. HIGH shared-component impact was
communicated before edits. Preserve model-specific historical evaluation paths.

Implement provider, default, cache/encoding identity, grouping, offline guard and
tests; then run the benchmark and document exact measurements.

## 5. Validation

- API batching, output order, dimensions/norm/finiteness, token limits and errors.
- Cached/offline operation, no fallback, model/encoding identity checks.
- Local encoder behavior and affected integration tests; full non-live suite.
- Reproducible live benchmark with identical input hashes and recorded settings.

## 6. Risks and deviations

- Similarity thresholds and BGE-trained drift/splitter artifacts are not validated
  for the new model. Preserve existing compatibility checks and report limitations.
- GitNexus, ast-grep and docs-plans are absent in this environment. This new plan
  is registered manually; no existing plan is copied or status-changed.
- Restricted-network attempts could not fetch packages or Steam data; retry with
  normal sandbox escalation. Never log key values.

## 7. Completion

- [ ] Implementation and tests complete.
- [ ] Live timings and limitations recorded in docs/records.

## 8. Execution log

2026-10-24: key presence confirmed without printing it; OpenAI SDK and tiktoken
installed in the project virtual environment. Benchmark data fetch started.
