# Steam review cap is a shared budget

The four-window fix passed the entire remaining cap to every worker. Consequently
the 100,000-review rebuild collected more than its budget across windows, then kept
paging to finish and confirm each window before trimming the combined result. This
was an orchestration bug; the displayed review limit was not a collection stop condition.

Capped Steam pulls now visit date windows newest first. Each window receives only the
unfilled budget, including an allowance for already-seen IDs at inclusive boundaries.
Once enough distinct reviews are available, no older window is requested. Stopping
arbitrary racing workers at a combined count would not guarantee the newest reviews,
so capped windows deliberately run in chronological priority order. Their inter-page
pause is 0.1 seconds; HTTP throttling/network retry backoff remains unchanged. Uncapped
full-window pulls retain concurrency. Successfully completed checkpoints remain reusable,
including larger prior checkpoints that can satisfy a smaller remaining budget.

Validation: 200 adapter/build/selection/progress tests passed, plus Ruff. New regressions
cover exact global budgeting, skipping older windows, boundary duplicate accounting,
reuse of larger checkpoints and source exhaustion below the requested count. A fresh
isolated live 1,000-review pull used only two of four windows: 741 reviews from the newest
window, then exactly 259 from the next. It made 12 page requests, finished in 4.13 seconds,
and saved exactly 1,000 reviews; the older two windows were never requested.

The already-running large build completed its old fetch implementation while the fix
was being validated. It saved exactly 100,000 raw reviews and moved to embedding; it
was not interrupted or restarted. Future pull subprocesses load the corrected code.
