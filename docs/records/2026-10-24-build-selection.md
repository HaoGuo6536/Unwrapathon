# Build selections and exhausted sources

The owner requested uncapped day/review selectors that actually control a rebuild,
including when the source runs out of reviews. The UI and API now accept positive
whole numbers without the former 365-day and 50,000-review maxima or 100-review minimum.
Normal hub builds request the full window (`chunk_days=0`); early stopping after enough
topics remains an explicitly selectable CLI/API optimization, not the UI default.

The selected window and newest-review cap now reach ingestion. Rebuilds replace the
selected record set rather than merging excluded old records back into the analysis.
Raw caches and content-addressed model caches remain reusable. Known coverage extends
when necessary; unknown legacy coverage is refetched before claiming completeness.
Steam's per-window paginator now receives the cap, and extensions budget for its
inclusive boundary so increasing a cap by one can retrieve an additional review.
Dates before the Unix epoch clamp to zero instead of becoming invalid Steam timestamps.

The source can return fewer reviews than requested. Confirmed coverage plus fewer than
the requested number produces a completion note: all available reviews **in that
window** were used. It does not claim the entire app history is exhausted. Unknown or
capped coverage never gets that claim. Duplicate/short-text filtering can further
reduce processed records. Empty selections fail clearly before replacing existing records.

Validation:

- Backend adapter, ingestion, build and hub suite: 322 passed before the last focused
  additions; the final adapter/build/ingestion subset passed 215 tests.
- Build controls: 26 component tests; TypeScript/Vite production build and Oxlint pass.
- Pipeline/selection regression suite: 57 passed, including the actual pipeline CLI
  replacing an existing record set with a smaller requested selection.
- Real Edge preview form submitted 730 days / 100,000 reviews / no chunking. The live
  API accepted validation and returned the expected existing-dataset conflict, creating
  no paid build. `web/tests/build-selection-smoke.mjs` reproduces this check.
- Existing Dead by Daylight raw data, in a separate validation directory: 7 days / 50
  selected exactly 50 reviews (28 retained records); 14 days / 100 selected 100 (67
  retained); 30 days / 100,000 selected all 2,785 reviews in that window (1,839 retained).
  A 730-day replay over that partial cache did not falsely claim source exhaustion.
- Regression cases cover shrinking/expanding a cached dataset, unknown coverage,
  one-review cap extensions, empty selections, and finite Steam/Google Play sources
  with review limits larger than their available records.

Individual GitNexus impact checks were LOW or UNKNOWN; unknown dynamic CLI/worker
callers were inspected in source and AST search. The aggregate change report marked
the shared ingestion/UI flows critical, so pipeline regressions were included. The
shared registered graph can describe the other checkout; source and tests are authoritative.
Ruff passes with the pre-existing `pull_window.py` RUF007 warning excluded.
