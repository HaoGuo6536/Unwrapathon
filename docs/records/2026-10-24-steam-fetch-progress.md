# Long Steam rebuilds: parallel fetching, progress and checkpoints

The 900-day / 100,000-review Dead by Daylight rebuild reused its existing 2,787-review,
30-day cache and requested the older interval. It appeared stuck because disabling
topic-driven early stopping also disabled `--windows 4`: the pull command had one
sequential paginator, requesting 100 reviews per page with a one-second pause between
pages. Roughly 97,000 additional reviews require about 970 pages, or over 16 minutes
of configured pauses alone. Nothing was published until the entire pull finished.
The user cancelled that run after about 1,018 seconds; its in-memory extension was lost.

Steam fetching now always uses four concurrent date windows, independently of the
topic-count optimization. Every first/tenth/terminal page logs a window identifier,
received-review count and page count. The hub aggregates those counters without marking
the pull complete or double-counting repeated progress; the Build page displays them.

Each successfully validated date window is atomically checkpointed under the day's
`cache/steam-pulls/` directory. Cache identity includes app, language, profile-link mode,
adapter version and a salt digest; each file pins the window and review cap. Interior
boundaries align to UTC days so retries a few seconds later reuse completed interior
windows. Failed or partial-allowed traversals do not become checkpoints. Main raw-cache
coverage is still published only after all needed windows succeed. A cancelled window
may need to restart, but already completed windows survive.

Validation: 196 adapter/build/progress tests, 103 hub lifecycle tests and 27 frontend component tests passed;
TypeScript/Vite build, Oxlint and Ruff passed. The concurrency regression requires all
four workers to enter together and proves three completed windows survive a fourth's
failure and are reused on retry. A live, isolated 30-day / 1,000-review selection took
27.43 seconds (including one count-discrepancy confirmation); its cached replay took
0.01 seconds. This is not a 100,000-review performance claim. The cancelled large build
was not restarted automatically.

GitNexus marked the shared BuildProgress component HIGH impact; its existing lifecycle
tests and new fetch-counter test passed. Other symbol checks were LOW or UNKNOWN;
dynamic calls were checked directly in source/AST searches.
