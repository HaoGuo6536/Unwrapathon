# Hub live build: Hollow Knight: Silksong from the UI (PLAN-018 H7)

- **Date:** 2026-10-23 (the build ran 18:01–18:14 local time)
- **Plan:** [PLAN-018](../../PLANNING/archive/plans/PLAN-018-build-any-game-or-app-from-the-ui.md),
  §4 step 5, bar H7
- **Run by:** Claude (orchestrator), in the desktop app's built-in browser
- **Product:** Hollow Knight: Silksong, Steam app 1030300, not built before. Claude chose it, as the
  owner asked. A volume check before the build counted 4,611 English Steam reviews in the last
  90 days, under the 10,000 default limit.
- **Code:** hub `ecf53a9`, UI `5db1f3c`

## Result: H7 PASS

| H7 requirement | Result |
|---|---|
| A real build of a product not built before, started and opened only from the UI | Searched by name on `#/build`, built with the defaults, opened with "Open Hollow Knight: Silksong" |
| Screenshots of search, progress and the new deck | 8 screenshots, listed below |
| Gemini answers stay under the cap | 140 of 400 |
| The new dataset's Unwrapped and Topics load | Both load: 8 cards (6 shown, 2 withheld) and 23 topics; no server or console errors |
| Verdict counts and time reported | Below |

## What was done

1. **Quota check.** Ran one Gemini quota check (`status: ok`, `gemini-3.8-flash`). The label
   cache held 1,392 files.
2. **Start.** Started `scripts/hub.py` with no flags through the preview launcher. That serves
   React on 5173 and the hub on 8000, and the header picker listed the five datasets that have a
   `run.json`.
3. **Search.** On `#/build`, searched "Hollow Knight Silksong" by name on the Steam tab. There were
   two results: the game (ID 1030300, preselected) and its soundtrack (3928720).
4. **Build.** Kept the defaults and pressed Build:
   - 90 days;
   - review limit 10,000;
   - language `english`;
   - cached data only off;
   - note-card rehearsal on.

   The cost line read "Usually 80–350 Gemini answers; stops at 400".
5. **Progress.** The progress view polled to `succeeded`.
6. **Open.** Clicked "Open Hollow Knight: Silksong". This reloaded to `?dataset=steam_1030300`
   with the picker on "Hollow Knight: Silksong · Steam · 3,004". The Unwrapped deck rendered, then
   Topics.

## Numbers

| Measure | Value |
|---|---|
| Job | `b68fdd559fb8426f95a1a4c454fbd6cf`, state `succeeded`, 11 stages done |
| Elapsed | 760 s |
| Stage times | pull about 13 s, ingest 0.2 s, embed 60.4 s, themes 12.7 s, temporal 0.2 s, label 42.9 s, purity 545.3 s, group 14.7 s, report 1.3 s, Unwrapped 6.2 s, C8 rehearsal 5.3 s |
| Gemini answers | 140 by the hub's counter (cap 400) |
| Label cache | +139 files (1,392 → 1,531) |
| Label calls | 30 API, 3 cache hits |
| Topic-label calls | 2 API |
| Raw reviews | 4,574 non-empty, in `data/raw/steam/1030300/2026-10-24.jsonl` |
| Records | 3,004 after dedupe |
| Unwrapped window | 2,984 reviews, 2026-07-26 to 2026-10-24 (91 days) |
| Themes | 27 (6 children) |
| Topics | 23 |
| Verdicts, children included | VERIFIED 32, PARTIAL 0, REJECTED 0, UNLABELLED 1 |
| `unwrapped.json` | SHA-256 prefix `8476691a` |

The raw file and the window end are dated 2026-10-24 because the pull stamps UTC dates. Purity
checks took 72% of the time; that matches the 2026-10-21 owner note that slower builds are fine.

### Unwrapped deck as served

| Card | Shown | Topic or reason |
|---|---|---|
| C1 Your feedback in numbers | yes, 3/3 quotes pass | 2,984 reviews; 89.3% positive, 10.7% negative; busiest day 2026-09-06 (51) |
| C2 Top complaint | yes, 3/3 | Comparisons Between Silksong and Hollow Knight |
| C3 Most loved | yes, 3/3 | Comparisons Between Silksong and Hollow Knight |
| C4 What broke | withheld | "excess below 20 reviews" |
| C5 Most dramatic review | yes, 1/1 | Tedious Boss Runbacks and Pre-Boss Gauntlets |
| C6 The longest goodbye | yes, 1/1 | Hornet's Fluid Movement and Agile Combat Style |
| C7 Fastest riser | withheld | "No topic grows by at least 1.5x" |
| C8 A note from your users | yes, filled when the API starts from the VERIFIED rehearsal | three topics |

## Screenshots

These are local and gitignored, in `data/cache/hub-live-build/`:

1. `1-search-results.jpg`: the name search, with the game preselected.
2. `2-build-options.jpg`: the defaults, the cost line and Build.
3. `3-progress-started.jpg`: progress just after Build, all stages pending.
4. `4-progress-labelling.jpg`: "Running · Label themes", 175 s, 32/400 answers, 4,574 raw records.
5. `5-build-succeeded.jpg`: the summary (3004 records · 27 themes · 23 topics; VERIFIED 32, UNLABELLED 1) and Open.
6. `6-deck-opened.jpg`: the picker on the new dataset and the Unwrapped deck, card 1 of 8.
7. `7-deck-card1.jpg`: card C1's numbers and verified quotes.
8. `8-topics.jpg`: the Topics view of the new dataset.

## Observations (no bar; H7 does not judge label quality)

1. **The unlabelled topic sorts first.** It is a single-theme topic, `grp_eeec6c11bc5349ac`,
   showing "No label attempt recorded", and it is the first entry on Topics. This is the one
   UNLABELLED verdict.
2. **Fragmentation is still visible.** "High Difficulty but Rewarding and Fun Gameplay" and
   "Silksong's High Difficulty and Rewarding Gameplay" are separate topics. This matches the B1
   failure recorded for E11, and PLAN-019 (DRAFT) targets it.
3. **C2 and C3 name the same mixed topic.** "Comparisons Between Silksong and Hollow Knight" holds
   both praise and complaints, so it wins both the complaint card and the praise card. Each card's
   quotes follow its own claim and pass.
4. **The older datasets show their slugs in the picker.** Examples are `steam_1145360` and
   `gplay_com_google_android_youtube`. They have no `display.json` title; a hub build writes one.
   Adding titles for them would be a small data-only follow-up.
5. **Build stays enabled while a build runs.** Pressing it would return 409 busy, which the page
   handles by showing the running job.
6. **No errors.** Neither the hub log nor the browser console recorded one.
