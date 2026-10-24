---
id: PLAN-018
type: plan
title: The owner builds and opens a dataset for any Steam game or Google Play app from the UI
status: COMPLETED
created: 2026-10-23
updated: 2026-10-23
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: owner request 2026-10-23 ("add functionality for me to run any game, or any app through the pipeline through the UI")
evidence: none yet
---

# PLAN-018 — The owner builds and opens a dataset for any Steam game or Google Play app from the UI

> Status: LIVE from 2026-10-23 (approved by Hao Guo with every recommendation in Q1–Q7; §6 and §9
> record them). Relates to
> [SPEC-001](../../specs/SPEC-001-attributable-theme-tracker.md) S10 and the frontend row of §3.2.
> It follows the one-command build `scripts/build_dataset.py` (PLAN-010 change 13, archived) and
> PLAN-017's Unwrapped deck. See [../../index.md](../../index.md).

## 1. Objective

Today a new game or app needs the command line: `build_dataset.py --steam <id>` builds it, and
`serve.py --dataset <name>` serves **one** dataset per process. After this plan, from the React UI
the owner can:

1. **Pick any built dataset** from a picker in the header and switch between them, with no
   restart.
2. **Add a game or app.** Search Steam or Google Play by name, or paste a store link or ID. Set
   the window and review limit, start the build, watch its progress stage by stage, and open the
   new dataset's Unwrapped deck when it finishes.

Nothing about how themes, labels, topics, verification or cards are computed changes. The UI
runs the existing `build_dataset.py` unchanged in behaviour, so every new dataset gets the same
pipeline, verifier and fallbacks as the four built so far.

## 2. Starting point

Checked 2026-10-23 against the code at `688dee0`.

**What exists and is reused.**

| Piece | Where | Reuse |
|---|---|---|
| One-command build: validation, pull or cache, `run_pipeline.py --no-split`, report, optional serve | `scripts/build_dataset.py` (`parse_args`, `dataset_name`, `validate_target`, `PROTECTED`, `main`) | The hub runs it as a subprocess with `--no-serve --ui none`. Its rules for IDs, names and rebuilds stay the single source of truth |
| Stage progress on stdout | `run_pipeline.py` prints `<stage>: <seconds>s` after each stage; `build_dataset.py` prints `<app>: pulled`, `<app>: N non-empty raw records`, `Records: …; themes: …`, `Labels: API calls=…` and `FAILED <step>: …` | Parsed for the progress view; no new output needed |
| Quota handling | Purity stops cleanly on a quota error (`run_pipeline.py` exit 2, "quota stop"); the label client retries 429 / 503 up to 4 times | Mapped to a "quota stop: resume later" state |
| Label cache | `data/cache/labels/<key>.json`, one file per Gemini answer, written by labelling, purity and group labels | New files during a build count its Gemini answers (the PLAN-016 watchdog did this) |
| Single-dataset API | `report/api.py::create_app(run_path, …)`; `scripts/serve.py` binds `127.0.0.1` | Each dataset is still served by its own `create_app` instance, unchanged |
| C8 rehearsal | `scripts/prerun_ransom.py --dataset X --question …`; `report/unwrapped.py::FIXED_QUESTION` | Optional last build step, so a new deck's "A note from your users" card can show |
| Name search | `google-play-scraper` (already a dependency) has `search()`; Steam's public store search returns app IDs and names; `httpx` is a dependency | Search endpoint (Part B) |
| React client | `web/src/api/client.ts::request` fetches `/api<path>`; Vite proxies `/api` to `127.0.0.1:8000`; `Shell.tsx` shows "Dataset: <name>" from `meta.dataset` | The prefix and the header gain dataset awareness (Part C) |
| Streamlit | `scripts/streamlit_app.py --api http://127.0.0.1:8000` | Gains a dataset picker only (Part D) |

**What builds cost** (from the four existing datasets' stats files).

| Dataset | Raw items → records | Gemini answers (label + purity + group) | Embed time |
|---|---|---|---|
| Hades `steam_1145360` | 1,849 → 1,313 | 25 + 58 + few ≈ 85 | 5 s |
| Monster Hunter Wilds `steam_2246340` | 3,627 → 2,664 | 25 + 61 + few ≈ 90 | 64 s |
| YouTube `gplay_com_google_android_youtube` | 53,330 → 21,138 | 34 + 153 + few ≈ 190 | 174 s |
| Spotify `spotify_90d` | 63,596 → 38,628 | 29 + 303 + few ≈ 340 | 8 s (cached) |

Purity calls grow with the number of records; labelling grows with the number of themes.

**Gaps.**

- One dataset per server process, so switching datasets means a restart.
- No HTTP endpoint starts a build; builds print to a terminal only.
- No name lookup: the owner must know the Steam app ID or Google Play package.
- Raw pulls are cached per day (`data/raw/<source>/<app>/<YYYY-MM-DD>.jsonl`). A same-day
  rebuild silently reuses that pull, whatever window or limit it asks for.
- `PROTECTED` covers `spotify_90d`, `spotify_6w`, `gplay_apps` and `steam_games` only. The
  evaluation datasets `steam_1145360`, `steam_2246340` and `gplay_com_google_android_youtube`
  can be rebuilt with `--rebuild`, which would change the records behind E11, E12 and E13.

## 3. Changes

### Part A — Hub server (`127.0.0.1` only)

| # | Change | Files / symbols |
|---|---|---|
| A1 | **Hub app** `create_hub(processed_root, *, client, settings, offline, max_loaded=3, call_cap=400)`. It is an ASGI dispatcher: `/d/<slug>/<path>` goes to that dataset's own `create_app`, loaded lazily on first use and kept in a small LRU cache (`max_loaded`, default 3, because one Spotify-size app holds its run and about 65 MB of block embeddings). Bare paths (`/themes`, `/unwrapped`, …) go to the default dataset, so `serve.py`-era clients and Streamlit keep working. `<slug>` must match `^[a-z0-9_]{1,64}$` and name a directory with `run.json`; anything else is 404. One live client and one question embedder per model name are shared by every loaded app | new `src/unwrapathon/hub/app.py` |
| A2 | **Hub endpoints**: `GET /hub` (`{builds_enabled, search_enabled, offline, call_cap, default_dataset}`; a plain `create_app` returns 404 here, which is how clients tell the two modes apart). `GET /datasets`: one row per directory with a valid `run.json`, giving `{slug, title, source_type, records, topics, window, created_at, protected, loaded, has_unwrapped}`. `title` comes from an optional `display.json` sidecar that the hub writes after a build; otherwise it is the slug | `hub/app.py` |
| A3 | **Request safety.** Every hub response checks `Host` (only `127.0.0.1:<port>` or `localhost:<port>`, against DNS rebinding). State-changing requests (`POST`, `DELETE`) also need `Content-Type: application/json` (415 otherwise; this forces a CORS preflight that the hub never grants) and an `Origin` that is absent or one of `http://127.0.0.1:5173` and `http://localhost:5173` (403 otherwise). The hub adds no CORS middleware | `hub/app.py` |
| A4 | **CLI** `scripts/hub.py [--port 8000] [--default-dataset SLUG] [--offline] [--no-ask-model] [--max-loaded 3] [--call-cap 400] [--ui react|streamlit|none]`. Like `build_dataset.py`'s serve step, it starts the UI too, so one command opens everything. The child-process helpers it needs (`start_child`, `stop_children`, `check_port`, `wait_for_ui`) move from `build_dataset.py` to a new `src/unwrapathon/devserver.py`, imported by both. `serve.py` is unchanged | new `scripts/hub.py`, new `src/unwrapathon/devserver.py`, `scripts/build_dataset.py` (imports only) |

### Part B — Build jobs and search

| # | Change | Files / symbols |
|---|---|---|
| B1 | **Shared target rules.** `dataset_name`, the Steam-ID check and the protected set move from `build_dataset.py` into `src/unwrapathon/ingest/targets.py`; `build_dataset.py` imports them, so the hub and the CLI apply the same rules. `PROTECTED` gains the three evaluation datasets (Q6); the CLI keeps its existing `--rebuild` refusal message for them | new `ingest/targets.py`, `scripts/build_dataset.py` |
| B2 | **Build request** `POST /builds {source: steam|gplay, app_id, days=90, max_items=10000, language="english" (Steam), lang="en", country="us" (Google Play), rebuild=false, offline=false, rehearse_c8=true, title?}`, validated by a pydantic model before anything runs: a Steam ID is a positive decimal; a Google Play package matches `^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$` (≤ 150 characters); `days` 1–365; `max_items` 100–50,000; `language` `^[a-z]{2,20}$`; `lang` `^[a-z]{2}(-[A-Z]{2})?$`; `country` `^[a-z]{2}$`; `title` ≤ 120 characters, display only. The dataset name is always derived by `dataset_name` (no free-form names). The argv is a list (never a shell string). Responses: 202 with the job; 409 when another build runs (one at a time: builds share the CPU, the label cache and the Gemini quota); 409 `{exists: true}` when the dataset exists and `rebuild` is false, so the UI offers "Open" or "Rebuild"; 403 for a protected dataset; 422 for invalid input | new `src/unwrapathon/hub/jobs.py` |
| B3 | **Runner.** One background thread runs `build_dataset.py --steam|--gplay <id> --no-serve --ui none …`, then, when `rehearse_c8` is on and the build is live, `prerun_ransom.py --dataset <slug> --question "<FIXED_QUESTION>"`. Output (stdout and stderr) goes line by line to `data/cache/builds/<job_id>/log.txt` and to the progress parser. The job's state is written to `job.json` beside it after every change, so a hub restart lists earlier jobs (a job that was running when the hub stopped shows as `interrupted`). States: `queued`, `running` (with `stage`), `succeeded`, `failed`, `quota_stopped`, `capped`, `cancelled`, `interrupted`. Stages, in order: `pull`, `ingest`, `embed`, `themes`, `temporal`, `label`, `purity`, `group`, `report`, `unwrapped`, `rehearse`. On success the hub writes `display.json` and evicts any loaded app for that slug. While a rebuild runs, that slug's routes return 503 "being rebuilt" | `hub/jobs.py` |
| B4 | **Gemini cap.** A watchdog counts new files in `data/cache/labels/` since the job started (each is one Gemini answer), plus the rehearsal's answers. At `call_cap` (default 400, Q2) it stops the build's whole process tree (Windows: `taskkill /T /F /PID`; POSIX: the process group) within 5 s and marks the job `capped`. Resuming is the same request with `rebuild=true`: every answer already received is a cache hit, so a resumed build spends only what is left. Offline builds (`offline=true`) make no calls | `hub/jobs.py` |
| B5 | **Job endpoints.** `GET /builds` (recent jobs, newest first), `GET /builds/<id>` (`{state, stage, stages_done, started_at, elapsed_s, gemini_answers, call_cap, raw: {cached_today, records}, summary: {records, themes, topics, verdicts}, error, hint, log_tail[≤ 200 lines]}`), `DELETE /builds/<id>` (cancel: stop the process tree, mark `cancelled`). Hints are plain text for the known failures: zero reviews ("widen the window or check the language"), fewer than 2 themes (the existing `pull_hint`), quota stop ("resume after the daily reset; answers so far are cached"), cap reached ("resume to continue; answers so far are cached"), and a same-day cached pull ("this rebuild reuses today's pull; its window and limit stay as first pulled") | `hub/jobs.py`, `hub/app.py` |
| B6 | **Search** `GET /search?source=steam|gplay&q=…[&lang=&country=]`. A pasted store link (`store.steampowered.com/app/<id>`, `play.google.com/store/apps/details?id=<pkg>`) or a bare ID is parsed without any network call. Otherwise Steam uses the public store search (`store.steampowered.com/api/storesearch/?term=…&l=english&cc=US`, `httpx`, 10 s timeout), and Google Play uses `google_play_scraper.search(q, lang, country, n_hits=10)` in a worker thread with a 15 s timeout. Each result is `{source, app_id, title, developer?, exists, protected}`, up to 10. `q` is 2–100 characters. Answers are cached in memory for 10 minutes. No images are fetched or returned. Failures give 502 "search unavailable; paste a store link or ID". An `--offline` hub disables name search (links and IDs still parse) | new `src/unwrapathon/hub/search.py` |

### Part C — React UI (`web/`)

| # | Change | Files |
|---|---|---|
| C1 | **Mode detection and prefix.** At start the app calls `GET /api/hub`. On 404 it runs exactly as today (single-dataset mode: no picker, no build page). In hub mode the selected dataset lives in the page URL's query (`/?dataset=<slug>#/unwrapped`), and `request()` prefixes `/d/<slug>`. Without a query it uses the last-used dataset (in `localStorage`, read and written inside try/catch) or else the most recently built one. Switching datasets reloads the page, so no state (the record cache in `client.ts`, deck position, answers) crosses datasets | `api/client.ts`, new `api/hub.ts`, `api/types.ts`, `pages/Shell.tsx` |
| C2 | **Dataset picker** in the header in place of "Dataset: <name>": a native `<select>` listing titles with source and record count, keyboard accessible, plus an "Add a game or app" link | new `components/DatasetPicker.tsx`, `pages/Shell.tsx`, styles |
| C3 | **Build page** `#/build`. Source tabs (Steam · Google Play). A search box that searches on Enter or a button, never per keystroke, with results showing title, developer and ID, and an "already built" or "protected" tag. A paste field for a link or ID. Options: window in days (default 90), review limit (default 10,000), language (Steam) or language and country (Google Play), "Use cached data only (no Gemini calls)", and "Rehearse the note card (1–2 Gemini calls)". A cost line: "Usually 80–350 Gemini answers; stops at 400". The Build button, or "Open" and "Rebuild" when the dataset exists | new `pages/Build.tsx`, styles |
| C4 | **Progress view** (polls `GET /builds/<id>` every 2 s): the stage list with done, current and pending marks; elapsed time; Gemini answers against the cap; the last 20 log lines in a collapsible `<pre>`; Cancel. Success shows the summary (records, themes, topics, verdict counts) and "Open <title>". Failure, quota stop, cap and cancel show their plain hint, and Resume where it applies. Leaving the page does not stop a build; returning shows the running job. Status changes are announced in an `aria-live` region | new `components/BuildProgress.tsx`, `pages/Build.tsx` |
| C5 | **Tests.** Vitest: single mode unchanged (no picker, no `/d/` prefix); hub mode prefixes requests; switching reloads with `?dataset=`; the search, build, progress and open flow on a mocked hub; the 409 exists, 403 protected and 422 paths; each terminal state's message and Resume; Cancel. Browser smoke: a fixture hub with two datasets and a fake build command; switch datasets, run a fake build to success, open it | `web/tests/hub.test.tsx`, `web/tests/build.test.tsx`, `web/tests/browser-smoke.mjs` |

### Part D — Streamlit (dataset picker only, Q5)

A sidebar select box lists `GET /datasets` when the API is a hub and prefixes requests with
`/d/<slug>`; with a plain `serve.py` API it is hidden. The build page is React only; Streamlit
shows a one-line pointer to it. Files: `scripts/streamlit_app.py`, `tests/test_streamlit_app.py`.

### Part E — Docs and spec

- SPEC-001 S10 amendment (Q7): the hub, its dataset routes and its build and search endpoints;
  read endpoints stay model-free; builds run the unchanged pipeline.
- `README.md`: "Run any game or app" (`py scripts/hub.py`, then the UI's Add page);
  `web/README.md`: hub mode and the smoke command.

## 4. Sequence

1. **Approval.** The owner answers Q1–Q7. Amend SPEC-001 S10 with a §7 History row. Plan → LIVE.
   Commit.
2. **Parts A and B** (worker; design-heavy: an ASGI dispatcher, process trees on Windows, the
   watchdog). GitNexus impact checks first, on `main`, `serve`, `start_child`, `stop_children`,
   `check_port`, `wait_for_ui`, `dataset_name` and `validate_target` in
   `scripts/build_dataset.py` (`-f scripts/build_dataset.py`), and on `create_app` (read-only
   use; it must not change). Treat zero callers as unknown and confirm with ast-grep. Tests use a
   fake build script that prints stage lines and writes label-cache files into a temporary cache,
   so no test pulls or calls Gemini. Commit.
3. **Parts C and D** (UI worker), against the committed hub. `npm run build`, lint, vitest, the
   browser smoke, `pytest`. Commit.
4. **Opus review** of steps 2–3 against §5. Fix or re-delegate, at most twice per step.
5. **Live acceptance** (orchestrator, H7). Gemini quota check first. In the built-in browser,
   search for a game or app not yet built (Q4), build it with the defaults, take a screenshot of
   each phase, open the result. Every response is cached.
6. **Record** `docs/records/<date>-hub-live-build.md`, tick §8, archive. `gitnexus detect-changes
   -r Unwrapathon --scope all` before each code commit.

**Budget.** Gemini: about 80–200 answers for the live build (a Hades-to-YouTube-size product),
under the 400 cap; no other live calls. Pulls: one product. CPU: minutes.

## 5. Verification and acceptance bars

This is a feature, not a new quality claim, so it adds no E-number. The bars are pass/fail
checks.

| Bar | Test | Pass |
|---|---|---|
| H1 | Dataset routes are faithful: for each of the four datasets, every read endpoint through `/d/<slug>/…` returns JSON identical to the same `create_app` served alone (TestClient, outbound network blocked); bare paths serve the default dataset | 100% identical |
| H2 | Nothing existing changes: `serve.py`, `/ask`, `/ransom`, `/unwrapped` and every existing pytest and vitest pass unchanged; single-dataset mode in the UI shows no picker and no prefix | all green |
| H3 | Input safety: a table of bad inputs is refused with 422, 403 or 409 before any subprocess starts. It includes non-decimal and option-like IDs (`--rebuild`, `-1`), shell metacharacters, path traversal, Windows device names, overlong values, out-of-range days and limits, malformed language codes, and the protected datasets. The argv is a list | 100%; the subprocess is never called |
| H4 | Job behaviour with the fake build: stages arrive in order; success lists and opens the dataset; failure surfaces its `FAILED` line and hint; exit 2 → `quota_stopped`; the cap stops the process tree within 5 s → `capped`; resume continues from cache hits; cancel works; a second build gets 409; a restarted hub shows `interrupted`; a same-day cached pull shows its hint; a rebuild returns 503 for that slug until it ends | 100% of cases |
| H5 | Request safety: a foreign `Host` → 403 on every endpoint; a foreign `Origin` or a non-JSON body on `POST` / `DELETE` → 403 / 415; the hub binds `127.0.0.1` only; an offline hub refuses name search and live builds | 100% |
| H6 | UI (vitest and smoke): the C5 cases | all pass |
| H7 | Live acceptance: one real build of a product not built before, started and opened entirely from the UI in the built-in browser, with screenshots of search, progress and the new deck. Gemini answers stay under the cap; the new dataset's Unwrapped and Topics load. Verdict counts and the time taken are reported (no bar: label quality is E5's job) | pass |

General checks: `pytest`, `ruff check src scripts tests`, `npm run build`, `npm run lint`,
vitest, the browser smoke and the ast-grep repo rules (no `sys.path` edits; no provider import
under `verify/`).

## 6. Risks and open questions

**Decisions for the owner (batched).** Decided 2026-10-23: Hao Guo approved every
recommendation below as written, and left the live-acceptance product to Claude (Q4).

| Q | Decision | Recommendation |
|---|---|---|
| Q1 | Serving: (a) one hub serves every dataset and runs builds, with a dataset picker; (b) keep one dataset per server, and after a build the UI asks you to restart on the new dataset | (a) |
| Q2 | Gemini cap per build: stop at 400 answers (Spotify, the largest so far, used about 340), resumable from cache | 400 |
| Q3 | Build defaults: a 90-day window and at most 10,000 reviews (YouTube's 53,000 took about 3 minutes to embed and about 190 answers); both adjustable on the page, up to 365 days and 50,000 reviews | As stated |
| Q4 | Name search through Steam's public store search and Google Play's scraper search (live lookups, no key), plus pasting a link or ID. Live acceptance builds one product found that way: you name it, or I pick a mid-size Steam game not yet built | Yes; I pick unless you name one |
| Q5 | The build page is React only; Streamlit gets the dataset picker | Yes |
| Q6 | Add the three evaluation datasets (Hades, Monster Hunter Wilds, YouTube) to the protected list, so neither the UI nor `--rebuild` can change the records behind E11–E13 | Yes |
| Q7 | Amend SPEC-001 S10 for the hub's routes and its build and search endpoints | Yes |

**Risks.**

| Risk | Kind | Effect | Handling |
|---|---|---|---|
| A web page in the same browser posts to the hub | security | Builds or Gemini spending started by another site | A3: Host check, JSON-only state changes (forces a preflight that is never granted), Origin allow-list, loopback bind, no CORS |
| Process-tree kill fails on Windows | ops | A capped or cancelled build keeps calling Gemini | `taskkill /T /F`; H4 tests it on this machine with a fake child that spawns a grandchild |
| The answer count misses failed attempts (429 / 503 retries leave no cache file) | cost | Actual requests can exceed the counted answers | The label client already retries at most 4 times per call; a quota error stops the build anyway. Reported as a limitation |
| Memory with several large datasets loaded | ops | A slow or swapping machine | LRU of 3 loaded apps; unloading drops the app and its embeddings |
| A same-day rebuild reuses the first pull | correctness | The window or limit the owner set has no effect | Detected and shown as a hint before and after the build |
| Third-party search changes or rate-limits | availability | Name search breaks | Links and IDs always work; search failures say so plainly |
| A popular app's newest 10,000 reviews cover only days, not 90 | product | A short-window deck | Cards already name the data's real window (U4); the summary shows the window |
| Builds are slow on big products | ops | A long wait | The progress view, elapsed time and Cancel; the cap bounds the cost |

## 7. Deferred follow-ups

- Apple App Store and other sources (the pipeline supports Steam and Google Play only).
- Several builds at once, or a queue.
- Thumbnails in search results (left out so the UI loads no third-party content).
- Deleting datasets from the UI.

## 8. Definition of done

- [x] Q1–Q7 answered; SPEC-001 S10 amended; plan LIVE.
- [x] Parts A and B implemented with tests; H1, H3, H4 and H5 pass.
- [x] Parts C and D implemented with tests; H2 and H6 pass.
- [x] Opus review recorded; H7 live acceptance recorded in `docs/records/`.

## 9. Execution log

| Date | Step | Result | Evidence |
|---|---|---|---|
| 2026-10-23 | Drafted | DRAFT for the owner's Q1–Q7 | this file |
| 2026-10-23 | Approval | DRAFT → LIVE (Hao Guo): every Q1–Q7 recommendation approved; Claude picks the live-acceptance product. SPEC-001 S10 amended for the hub | in-session |
| 2026-10-23 | Step 2, Parts A and B (Astra, xhigh) | Hub (`hub/app.py`, `jobs.py`, `search.py`, `scripts/hub.py`), shared target rules (`ingest/targets.py`, `PROTECTED` now with the three evaluation datasets) and child-process helpers (`devserver.py`); `build_dataset.py` imports both, CLI behaviour unchanged (its 113 tests pass). Impact LOW on all eight build-script symbols; `create_app` zero callers, confirmed with ast-grep and unchanged. H1 (four real datasets), H3 (52 bad inputs, none spawns), H4 (19 cases, including a real Windows grandchild killed within 5 s) and H5 (87 cases) pass. Deviations: a thin `stop_children` forwarder stays in `build_dataset.py` for its tests; legacy CLI Google Play input rules are unchanged while the hub uses the strict package rule; the rehearsal reserves two answers under the cap | `~/.claude/delegations/unwrap2-p018-hub-astra-1/` |
| 2026-10-23 | Step 4, review (Opus, high) | **ACCEPT WITH CORRECTIONS**, no security blocker: every Host, Origin, Content-Type, path, protected and loopback probe held. Five should-fix: redirects lost the `/d/<slug>` prefix; a failed C8 rehearsal failed a built dataset and any exit 2 read as a quota stop; only success evicted; a hard-killed hub left its build running uncapped; the hub's offline model flag leaked into live builds. Ten nits, including google-play-scraper switching off urllib TLS checks at import | in-session |
| 2026-10-23 | Step 4, fix round (Sol, high) and re-review (Opus, high) | All 15 fixed with a test each (1,985 passed). Re-review: findings 1, 2, 3 and 5 fixed, no regression or deadlock; finding 4 only partly: a build was assigned its Job Object after `Popen`, and the venv launcher's real interpreter escaped it (measured: 10/10 escapes with a 5 ms delay), so `run_pipeline` could outlive a hard-killed hub. **Orchestrator fix:** `scripts/hub.py` puts the hub process itself in a kill-on-close Job Object (`contain_hub_process`) before creating the hub, so every build is born inside it; the per-build job stays as a second layer. Shown with real processes: without containment the grandchild survived, with it the grandchild was killed (`test_contained_hub_kills_builds_that_escape_their_own_job`). Also fixed: TLS checks restored right after the scraper import, the `exists` check moved off the event loop, unknown slugs no longer grow the lock table, and a restart keeps the last measured elapsed time (`test_interrupted_elapsed_time_freezes_at_restart` now expects it). Full suite 1,989 passed, ruff clean, repo rules hold | `ecf53a9`; `~/.claude/delegations/unwrap2-p018-hubfix-sol-1/` |
| 2026-10-23 | Step 3, Parts C, D and E (Sol, high) | React hub mode (`api/hub.ts`, `DatasetPicker`, `pages/Build.tsx`, `BuildProgress`; `request()` prefixes only the seven dataset endpoints), Streamlit picker, fixture hub (`tests/fixtures/hub_fixture_server.py`) and `npm run test:hub`, README and web/README. Impact: `request` CRITICAL (26 upstream symbols), warned before editing; `Shell` zero graph callers, confirmed through `App.tsx`. H2: every existing vitest (111) and pytest passes unchanged; single mode shows no picker and no prefix. H6: 31 new vitest cases and the hub smoke (success and failure at 1440 and 375 px). Deviations: (1) single mode answers `#/build` with a pointer to `scripts/hub.py` instead of "Page not found"; (2) the hub smoke runs its success and failure scenarios against two fixture hubs one after the other; (3) fake builds write no Unwrapped deck, so Open exercises the Topics fallback | `~/.claude/delegations/unwrap2-p018-ui-sol-1/` |
| 2026-10-23 | Step 4, review (Opus, high) | **ACCEPT WITH CORRECTIONS**; every body, field, state, stage and 409/403/422 shape traced to the hub with no mismatch. Four should-fix: a pasted ID overwrote a stored title with the raw ID; a 409 for an unfinished build offered Open to a dataset that does not load; starting a build during a search left the search forms disabled; a non-404 `/hub` error dropped the whole page frame. Four nits: the evidence-label provider remounted the Ask box and serialised `/topics` after `/themes`; a missing `--default-dataset` read as "No datasets"; deviation 1 unrecorded; README's protected list was wrong | in-session |
| 2026-10-23 | Step 4, fixes (orchestrator) | All eight fixed in `Build.tsx`, `Shell.tsx` and `EvidenceLabels.tsx` (new optional `enabled` prop; zero graph callers, uses confirmed with ast-grep), with five new vitest cases; the hub smoke now expects a null title and the slug as heading. README: the protected list names all seven datasets in both sections, and the hub command uses `.venv/Scripts/python`. Vitest 147 passed, build and lint clean, `test:hub` and `test:smoke` pass, full pytest 1,993 passed, ruff clean, repo rules hold | `5db1f3c` |
| 2026-10-23 | Step 5, H7 live acceptance (orchestrator) | **PASS.** Hollow Knight: Silksong (Steam 1030300, not built before) searched by name, built with the defaults and opened, all from `#/build` in the built-in browser after a Gemini quota check. `succeeded` in 760 s (purity 545 s); 140 Gemini answers of the 400 cap (+139 label-cache files); 4,574 raw reviews, 3,004 records, 27 themes, 23 topics; VERIFIED 32, UNLABELLED 1. Unwrapped (6 cards shown, C4 and C7 withheld by rule, C8 from a VERIFIED rehearsal) and Topics load with no server or console errors. Observed, no bar: the unlabelled topic sorts first, two difficulty topics overlap (PLAN-019's target), C2 and C3 name the same mixed topic, older datasets show slugs in the picker | [record](../../../docs/records/2026-10-23-hub-live-build.md) |
| 2026-10-23 | Closed | Every §8 item checked; PLAN-018 COMPLETED and archived | this file |
