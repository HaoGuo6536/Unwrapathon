# Frontend walkthrough: the five demo steps on the final run (PLAN-010 §8 items 4–5)

**Date:** 2026-10-21. **By:** Claude (orchestrator), in the Claude desktop app's built-in browser.
**For:** Hao Guo's sign-off (owner review page, item 5).

## Setup

- **Run.** The final `spotify_90d` `run.json` is **single-pass**: PLAN-012's splitter was not promoted (`docs/records/2026-10-21-eval-e8-v2.md`, last section).
  - It was regenerated offline at `ff274ab` with `run_pipeline.py --dataset spotify_90d --from temporal --until report --no-split --offline`.
  - All 28 labels and the group labels came from the cache, with 0 API calls.
  - Topics, themes and labels match the backup taken before the pass-1 rebuild in content. Only timings, the commit and the cache-hit flags differ.
  - 10 topics and 28 themes, all VERIFIED.
- **Servers.**
  - API: `scripts/serve.py --dataset spotify_90d --offline --no-ask-model` (no live client, no question embedder).
  - React: `npm run dev` in `web/`, with the overhauled UI (commit `a91ffb2`).
  - Streamlit fallback: `streamlit run scripts/streamlit_app.py -- --api http://127.0.0.1:8000`. A `streamlit` entry was added to `.claude/launch.json`.
  - The failure states come from `tests/fixtures/run_fixture.json`, served by the `api-fixture` launch entry, because the real run has no failing card.
- **Network.** Every request the React tab made went to `localhost:5173`: the page, the bundled Inter font and the proxied `/api/*`. There were no external origins. `/ask` answered from `ask_cache.json` (`source: cache`). The aborted duplicate fetches in the log are React's development-mode double effects.
- **Screenshots** (local and gitignored; the built-in browser's own captures at 0.6 scale): `data/cache/walkthrough/01-…` to `10-…`.

## The five steps (SPEC-001 §2.1)

| Step | What it asks | What the walkthrough showed | Screens | Result |
|---|---|---|---|---|
| 1 | Pick a dataset | Chosen when the API starts (`--dataset`) and shown as the "Dataset: spotify_90d" chip. There is no in-UI picker: it was deferred (PLAN-010 §6), and the owner chose the CLI route instead. `scripts/build_dataset.py` now builds and serves a new Steam game or Google Play app in one command (commit `5bd51d5`) | 01 | works as narrated |
| 2 | Ranked insight cards | 10 topics ranked by S6.3, each with label, summary, verdict badge, pass/fail meter, strength sparkline, confidence (marked as a model self-report), 3–5 quotes and the trust disclosure. The ads topic's "7 member themes · open cards" mounts its 7 VERIFIED member cards in server order, each with its record count (e.g. 706) | 01, 02 | pass |
| 3 | ✓ verified quotes, links, greyed failures | Real quotes show "✓ verified", "Source ↗" (opens the Google Play review) and "Show record" (raw text, timestamp, id). Failure states on the fixture: REJECTED is greyed with a red "Rejected" badge, a hatched 0/3 meter and `QUOTE_NOT_VERBATIM` with its plain-language gloss on each failed quote; PARTIAL has a neutral "passed" mark, 1/3 passed and the failures listed below it, nothing hidden; unlabelled says "No label attempt recorded." | 01, 02, 06, 07, 08 | pass |
| 4 | Emerging tab | **Empty on real data**: "No theme met the Emerging rule." on both Spotify datasets at their latest buckets (90d bucket 89, 6w bucket 42). The fixture shows the tag ("Emerging · 3.0× baseline"). The Shifting tag shows on 5 `spotify_90d` themes, e.g. the widget theme's "Shifting · as of 2026-10-19" | 03, 05, 07 | mechanism works; real list empty (see Findings) |
| 5 | Question box | Offline, all 4 rehearsed questions answer from the cache with VERIFIED cards. Example: "what do users dislike about the new widget?" gives "Loss of functionality, sizing, and offline errors", 4/4 passed. The windowed "what went wrong with the new widget last week?" answers honestly "Insufficient evidence to determine last week issues" (VERIFIED, confidence 0.30, window "last week"). An unrehearsed question needs the network (503 message) | 04 | pass, windowed answer weak |

**Streamlit fallback** on the same API: topics with verdicts, quotes and record ids; the cached answer to "why are people angry about ads?" (VERIFIED, 4/4); Emerging empty in the same way. The earlier "keyboard_arrow_right" icon-text glitch did not appear (screens 09, 10).

## Findings

1. **Step 4 has nothing to show on real data, and the strength line hides the widget surge.**
   - The widget theme's daily record counts for buckets 84–86 (Oct 14–16) are 17, 27 and 16, against 0–4 before.
   - Its gated strength `s` stays at 0.0041–0.0042 over the last 12 buckets, and its emergence score at the latest bucket is −0.81.
   - The run's own FALLBACKs, shown in the footer, explain why: "memory frozen in 58.7% of theme-buckets", and e outside the synthetic training range.
   - This is the known temporal-gate issue: PLAN-006 item 2 and PLAN-013's E3 closed as failed (owner decision R4), and the step 3 real-data checks failed (`docs/records/2026-10-21-temporal-real-checks.md`). It is not a frontend fault.
   - The Shifting tags do surface the widget theme.
2. **The windowed question is weak.** The S10 pool holds only the records behind passing citations, and just one is dated in the last week (PLAN-010 §6). The answer is honest, not wrong.
3. **Fixed during the walkthrough.** The answer's "Source: cache" chip rendered as "Source:cache", because inline-flex dropped the space. `.chip` now has a small gap. Build, lint, 70 tests and the browser smoke pass.
4. **Fixture values.** Fixture topic strengths are hand-written (0.754 against a member's 0.030), as noted in PLAN-010 §6. Real runs compute both on one scale.

## For the owner

- Do the cards, failure states and Streamlit fallback look right?
- Is an empty Emerging tab with honest FALLBACK notices acceptable for the shipped gate?
- Is the "insufficient evidence" windowed answer acceptable?
