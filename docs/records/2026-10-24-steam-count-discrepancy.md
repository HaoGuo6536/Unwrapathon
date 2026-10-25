# Steam count discrepancy recovery

The isolated preview's Dead by Daylight build (`steam_381210`) failed before ingestion:
Steam advertised 474 matching reviews but returned 473 unique IDs after six pages,
including its terminal empty page. A live reproduction over Unix timestamps
1790305777–1790953777 returned 99 entries on the first page. Disabling off-topic or
quality filtering did not change that first-page result. The underlying reason Steam
counts an entry it does not deliver is unknown.

The adapter now permits at most a 0.5% shortfall only when a second traversal of the
same frozen window produces exactly the same IDs and reported total. Every page must
report that same total, and both passes must reach an empty page echoing the requested
cursor. Small datasets receive no minimum-one allowance. Larger gaps, changing sets or
totals, stalled/cyclic cursors and exhausted HTTP retries still fail. An explicit item
cap retains its existing behavior.

Accepted discrepancies emit a `FALLBACK: Steam count discrepancy` warning in the build
log. Every returned raw item records `metadata.pull_quality` with reported/retrieved/
missing counts, the queried interval and the two confirming passes. This describes
enumeration of the available reviews, not proof that Steam's missing review is harmless.
Items are buffered until validation finishes, so strict failures yield no partial batch.

Validation: 180 adapter/build tests passed, including nine new regression cases; Ruff
passed. The live interval returned the same 473 IDs on both passes, of which 472 had
nonblank text. All 472 raw items carried the 474/473/1 discrepancy metadata. The build
was resubmitted with the user's unchanged request in the isolated preview data directory.
It succeeded, caching 2,787 unique nonblank raw reviews. A second interval also confirmed
a 737/736/1 discrepancy and retained its warning/metadata. Overview returned `ready`:
1,837 countable reviews, 29 interior days, nine evaluated windows, zero confirmed events
and four watch candidates. The build used the requested chunking policy and stopped
after the first 30-day chunk had enough topics.

GitNexus's shared `Unwrapathon` index pointed at the other checkout and was 12 commits
behind this branch. Its LOW impact result was checked against the actual adapter,
pull-script and tests using AST searches; the shared index was not replaced.
The requested `gitnexus analyze --index-only --name Unwrapathon` refresh parsed this
worktree but refused registration because that name belongs to the other checkout.
Duplicate-name registration was not enabled. Tests and source inspection are the
validation authority for this isolated branch.
