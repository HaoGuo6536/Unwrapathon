# Purity and per-theme relabelling overlap

- Date: 2026-10-24.
- Authority: the session user requested "Relabel each theme as soon as its purity checks finish".
- Plan: [PLAN-020, part H](../../PLANNING/plans/PLAN-020-fast-builds.md).
- Starting commit: `bfaf25f`.

## Implemented behavior

The first-pass purity requests still use their existing bounded pool and cached judge.
Completion order now releases a theme for relabelling as soon as all of that theme's
batches are available. Diagnostics, re-ask sampling and saved purity results retain
their canonical submission order.

`label/relabel.py` runs one bounded async labeller on an in-memory snapshot. Parents
can label independently; children wait for their own judge results, their parent's
surviving membership, and the parent's new label. Removed themes send no label request.
The ordinary `label_themes` implementation supplies prompts, request caches, provider
selection, retries and citation verification for both execution paths.

The preview uses the ordinary purification function and shares its record/index/unit-
embedding context, avoiding repeated normalization of the complete embedding matrix.
It computes per-theme review counts on the same UTC daily/weekly grid as temporal.
Count keys are strings to preserve the existing JSON prompt ordering exactly.

Only the existing purity stage publishes changed membership. Temporal then recomputes
normally. Before publishing early label attempts, the label stage checks all of the
following against the completed artifacts: raw-record/embedding/ID-file hashes,
every surviving theme's complete serialized value, and every theme's bucket counts.
A mismatch cancels the early work and uses ordinary labelling. Quota stops cancel
pending relabel tasks; the runner closes the worker on success, stop or error.
Offline and resumed purity generations retain the existing sequential path.

The final attempt order uses final theme sizes, not the original sizes or completion
order. Early attempts are consumed directly, preserving their original model-call
and cache-hit accounting instead of sending their requests again. Label-stage timing
after purity measures the remaining join/publication work; already-overlapped work
is included in the enclosing purity wall time.

## Verification

- 173 targeted checks passed, including byte-identical saved memberships, label
  attempts and spot checks under daily/weekly grids and one-/forty-item judge batches;
  identical semantic temporal results and request accounting; and a change in final
  theme size order.
- Event-controlled checks confirmed that an independent fast theme labels before a
  slow judge is released, with no early dataset publication; children wait for all
  parent batches and the new parent label; all-dropped themes send no label calls;
  quota stops preserve membership; stale evidence is refused; and the runner consumes
  the early attempts without duplicate label calls.
- Ruff and `git diff --check` passed for the implementation and new checks.
- Final targeted run: **173 passed in 15.60 seconds**.
- Broad offline run (`not live and not slow`): **1,928 passed, 7 skipped, 15 deselected**;
  the run was not green. Its eight failures and twenty-five setup errors were investigated:
  one new comparison fixture needed to drain unrelated shared fallback logs between checks
  (fixed and included in the final targeted run); two E7 checks reject output inside `data/`
  (both passed when scratch output moved to `.pytest_cache/`); the remaining failures were
  missing local tokenizer assets, two frozen numerical-source hash assertions, a verifier
  bootstrap import assertion, and a serving check affected by an empty `HF_HUB_OFFLINE`
  value loaded from `.env`. The tokenizer, hash and bootstrap failures reproduced in an
  isolated unmodified `bfaf25f` source snapshot. The serving failure also reproduced there
  after supplying only the same empty, non-secret offline flag. No production changes were
  made to address those baseline/environment issues, and no full-suite pass is claimed.

GitNexus and ast-grep were unavailable. The required graph impact check could not be
performed; Python AST caller/reference inspection and source reading were used instead,
as recorded in PLAN-020 section 6. No data contracts, verifier rules or API schemas changed.

The Windows sandbox blocks asyncio's internal loopback wake-up socket: even an empty
event loop stalled in stdlib `socketpair`. Offline checks therefore ran outside that
sandbox with local fake model clients. Scratch directories stayed in gitignored
`data/cache` or `.pytest_cache` locations inside the workspace.

## Controlled timing

This is a scheduler measurement, **not a live API or end-to-end product benchmark**.
Three paired runs executed the complete purity → temporal → label tail on the same
small deterministic hierarchy with empty, isolated request caches. The deliberately
slow independent judge took 0.35 seconds; the other judge batches took 0.025 seconds.
Parent/child/independent label delays were 0.25/0.20/0.025 seconds, respectively.

| Mode | Runs, seconds | Median |
|---|---|---|
| Sequential | 0.8902, 0.8912, 0.8872 | 0.8902 s |
| Overlapped | 0.5161, 0.5201, 0.5170 | 0.5170 s |

The median reduction was **41.9% for this controlled tail**. Each run sent exactly
three judge and three label requests, and the saved themes and label attempts were
byte-identical between modes. This percentage must not be applied to the whole live
build: savings depend on the distribution of judge/label latencies and which responses
were already prefetched by initial labelling.

Local raw timing artifact:
`data/cache/relabel-timing-1792881746592572500/summary.json` (gitignored).
No paid API calls or review downloads were made for this timing measurement.
