---
id: PLAN-010
type: plan
title: Judges browse verified insight cards and ask questions
status: COMPLETED
created: 2026-10-20
updated: 2026-10-21
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: none
evidence: commits a91ffb2 (UI overhaul), c4f9356, 5bd51d5 (one-command build); docs/records/2026-10-21-frontend-walkthrough.md (signed off, R10)
archived: 2026-10-21
---

# PLAN-010 — Judges browse verified insight cards and ask questions

> Status: LIVE since 2026-10-20 (approved by Hao Guo). Implements [SPEC-001](../../specs/SPEC-001-attributable-theme-tracker.md) S10 frontend and `/ask`, the S8 UI (user interface) rule, the frontend row of §3.2, and the UI side of the §2.1 demo story. Amended 2026-10-21 by owner decision: both UIs are built now, topic groups are the main list, and the `/ask` pool follows the amended S10 (changes 5, 9, 11, 12). Direction linkage n/a. See [../../index.md](../../index.md).

## 1. Objective

A React + TypeScript (Vite) app in `web/` shows the ranked insight cards, an Emerging tab,
drill-down to child themes, the trust breakdown on hover, and a question box backed by `/ask`,
with every verification outcome visible: ✓ only in `VERIFIED` cards, `PARTIAL` failures listed,
`REJECTED` and unlabelled cards greyed with the reason. The main list shows PLAN-012's topic
groups, each opening its member themes. `/ask` answers only from verified evidence and is itself
verified. A Streamlit fallback over the same API (application programming interface) is built
alongside the React app.

## 2. Starting point

- FastAPI read endpoints, the `POST /ask` 501 stub, `scripts/serve.py` and
  `tests/fixtures/run_fixture.json` from PLAN-009; `call_structured` and `THEME_LABEL_SCHEMA`
  from PLAN-008; `verify` from PLAN-007; `Embedder` from PLAN-004.
- No `web/` directory yet. Node.js v24.14.1 and npm 11.11.0 are installed (checked
  2026-10-21); `npm install` from the public registry is allowed.
- `/ask` backend done (changes 6, 7, 10, commit `e3921ba`), with three rehearsed `VERIFIED`
  answers in `data/processed/spotify_90d/ask_cache.json`.
- UI choice decided 2026-10-21: React first, Streamlit fallback built too.
- Topic groups (`topics` in `run.json`, `GET /topics`) come from PLAN-012 change 7.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | Scaffold: `npm create vite@latest web -- --template react-ts`; dev-server proxy `/api` → `http://127.0.0.1:8000` with the prefix stripped, so no CORS (cross-origin resource sharing) setup is needed `[assumed]`; hand-written types mirroring PLAN-009's `run.json` shape; typed `fetch` wrappers | `web/vite.config.ts`, `web/src/api/types.ts`, `web/src/api/client.ts` | PLAN-009 |
| 2 | `InsightCard`: label, summary, `record_count`, `Sparkline` of `state.s` (inline SVG (scalable vector graphics), no chart library `[assumed]`), Emerging badge "`(e + 1)`× baseline" from `state.emerging_score` `[assumed: x / s]`, Fading tag, 3–5 quotes with source links (`source_uri`, new tab) and "show record" (`GET /records/{id}`), `confidence` shown as "model self-report" | `web/src/components/InsightCard.tsx`, `Sparkline.tsx` | 1 |
| 3 | S8 UI rule in `QuoteList`: `VERIFIED` → every quote with ✓; `PARTIAL` → passing quotes (citations not in `failures`, matched on `record_id` + `quote`) with a neutral "passed" mark and **no** ✓ `[assumed reading of "only VERIFIED quotes get the ✓"]`, then each failure with its reason; `REJECTED` → card greyed with `explanation` and failures; no label → greyed with the last attempt's error. Nothing is filtered out | `web/src/components/QuoteList.tsx`, `InsightCard.tsx` | 2 |
| 4 | `TrustHover`: six dimensions, their formula strings from `meta.trust_formulas`, total, and the label "heuristic trust (hand-set weights)" | `web/src/components/TrustHover.tsx` | 2 |
| 5 | Pages: topic list (`GET /topics`, PLAN-012 change 7; each topic shows its group label and opens its member theme cards, ranked by the softmax readout; until PLAN-012 lands, the page falls back to `GET /themes` and lists that fallback in the footer), Emerging tab (`GET /emerging`, sorted by `e`; empty state says no theme met the rule), theme detail with child drill-down (`GET /themes/{id}`). Header shows `dataset`; footer shows "UI: React", the models used and `meta.fallbacks` | `web/src/pages/{Themes,Emerging,ThemeDetail}.tsx`, `web/src/App.tsx` | 2–4 |
| 6 | `answer_question(question, run, embedder, client, settings, k=3) -> AskAnswer` `[assumed k]`: embed the question with `meta.embedding_model`; top-k top-level themes by centroid cosine; optional window from "today", "yesterday", "this week", "last week", "this month", "last N days", relative to the dataset's latest timestamp `[assumed]`; evidence = only the records cited by **passing** citations of those themes' final verification (inside the window), rendered as in PLAN-008; no evidence → no model call. One `call_structured` with an `ASK_SYSTEM_PROMPT` carrying the S7 quoting rules and `THEME_LABEL_SCHEMA` (label = headline, summary = answer) `[assumed reuse of D4]`; `verify(label, evidence_ids, raw_texts)`; no retry `[assumed]`. Returns `{question, theme_ids, window, label, verification, source: "cache" \| "live", error}` | `src/unwrapathon/report/ask.py` | PLAN-004, PLAN-007, PLAN-008, PLAN-009 |
| 7 | `POST /ask {question}` replaces the 501 stub: answers from `ask_cache.json` (key = case-folded, whitespace-collapsed question) first, else a live call with a 30 s timeout `[assumed]`; offline or failed → HTTP (Hypertext Transfer Protocol) 503 with `error`. The embedder loads at API start with `HF_HUB_OFFLINE=1`. `create_app` gains optional `embedder`, `client` and `ask_cache_path` arguments so tests inject stubs. `scripts/prerun_ask.py --dataset SLUG --question "…"` fills the cache | `src/unwrapathon/report/api.py`, `scripts/prerun_ask.py` | 6, PLAN-009 |
| 8 | `AskBox` rendering the answer with `InsightCard` (same S8 rule); a 503 shows "live questions need the network; try a rehearsed question" | `web/src/components/AskBox.tsx` | 3, 7 |
| 9 | Streamlit fallback over the same API, footer "UI: Streamlit"; optional extra `ui-fallback = ["streamlit"]`; run with `streamlit run scripts/streamlit_app.py` | `scripts/streamlit_app.py`, `pyproject.toml` | PLAN-009 |
| 10 | Tests | `tests/test_ask.py` | 6, 7 |
| 11 | **Amended S10 `/ask` pool** (approved 2026-10-21): evidence adds the records cited by passing citations of each selected theme's child themes, still only from final verifications; each evidence record's date goes into the prompt; the window filter applies to those dates. Pool order: theme rank, then parent before children, then citation order. `still_valid` re-checks against the new pool, so `prerun_ask.py` re-runs the rehearsed questions plus one windowed question | `src/unwrapathon/report/ask.py`, `scripts/prerun_ask.py`, `tests/test_ask.py` | 6, 7 |
| 12 | Topic and drift display: `TopicList` and `TopicCard` (group label, member count, combined sparkline); a "Shifting" tag on theme cards when `drift.shifting` is present (PLAN-013 change 9; hidden when absent); the Streamlit fallback shows the same | `web/src/components/{TopicList,TopicCard}.tsx`, `scripts/streamlit_app.py` | 5, 9, PLAN-012 change 7 |

## 4. Sequence

1. Changes 1–3 against the fixture (`.venv/Scripts/python scripts/serve.py --run tests/fixtures/run_fixture.json`, then `npm run dev` in `web/`); commit.
2. Changes 4–5; commit.
3. Changes 6–7 + `tests/test_ask.py` (done, `e3921ba`); change 11; re-run the rehearsed
   questions; then change 8; commit.
4. Change 9 (Streamlit fallback) over the same API; commit.
5. Change 12 once PLAN-012 change 7 has landed (and the Shifting tag once PLAN-013 change 9
   has); commit.
6. Walk the four card states and the five §2.1 steps; record them in
   `docs/records/YYYY-MM-DD-frontend-walkthrough.md` with screenshots, for the owner's
   batched sign-off.

GitNexus impact check: run `gitnexus impact answer_question -r Unwrapathon`,
`gitnexus impact evidence_for -r Unwrapathon` and `gitnexus impact still_valid -r Unwrapathon`
before change 11, and `gitnexus impact create_app -r Unwrapathon` before any `api.py` edit; FastAPI routes
hide callers from the graph, so treat zero callers as unknown and confirm with ast-grep
(`AGENTS.md`). All other files are new.

## 5. Verification

- `.venv/Scripts/python -m pytest tests/test_ask.py`:
  - `test_evidence_only_verified_set`: the prompt holds only records cited by passing citations of the top-k themes.
  - `test_answer_is_verified`; `test_unverifiable_answer_shown` (a stubbed bad answer returns HTTP 200 with `REJECTED`, not an empty body).
  - `test_cache_hit_no_client_call`, `test_offline_returns_503`, `test_window_filter`, `test_no_evidence_no_call`.
- `npm run build` in `web/` (type-check + bundle) exits 0.
- Fixture walk-through: the `VERIFIED`, `PARTIAL`, `REJECTED` and unlabelled fixture themes
  render per change 3 (checked by hand, noted in §9).
- `test_pool_includes_child_citations`, `test_prompt_carries_record_dates` and
  `test_window_filter_uses_record_dates` for change 11.
- Walkthrough: the five steps of SPEC-001 §2.1 on the real `run.json` with the network off
  (step 1 = the dataset chosen at `serve.py` start and shown in the header `[assumed]`), in
  both the React app and the Streamlit fallback.
- Fallback signals: footer "UI: React" vs "UI: Streamlit"; footer lists `meta.fallbacks`;
  `/ask` answers carry `source: "cache"` or `"live"`.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| `/ask` stalls on a live model call | UX | A long wait with no answer | Rehearsed questions in `ask_cache.json`; 30 s timeout; live call is a bonus |
| S8 "only VERIFIED quotes get the ✓" is ambiguous for passing quotes in `PARTIAL` cards; S6.2 "n× its baseline" could mean `e` or `e + 1` | spec ambiguity | Badge and multiplier wording | `[assumed]` readings in changes 2–3; flag for SPEC-001 S8 / S6.2 |
| §2.1 step 1 "pick a dataset" has no matching S10 endpoint | spec gap | Step 1 is narrated, not clicked | Dataset picker deferred (PLAN-009 §7). The owner chose a CLI instead (2026-10-21): `scripts/build_dataset.py` builds and serves a new Steam game or Google Play app in one command (§9) |
| `/ask` evidence is only the 3–5 records each selected theme's label cites (SPEC-001 S10: "no retrieval outside the verified set"), and the prompt carries no record dates | spec limit | Windowed questions get little or no evidence: "What went wrong with the new widget last week?" found 2 records and answered that the evidence has no timing details | Owner approved the amended S10 pool on 2026-10-21: change 11 (`d9dab5a`). Windowed questions on themes without children stay thin (widget last week: 3 evidence records), because only verified citations may be used |
| PLAN-012 changes theme ids | technical | The topic page and every rehearsed answer must follow the new run | Change 5's `/themes` fallback; re-run `prerun_ask.py` after PLAN-012's rebuild |
| Rehearsed answers are tied to one `run.json` | technical | A rebuilt run can invalidate them | `create_app` re-verifies each cached answer against the current run and drops mismatches with a FALLBACK; re-run `prerun_ask.py` after a rebuild |
| `npm run test:smoke` starts the API with `create_app(...)` rather than `scripts/serve.py` | test coverage | The smoke no longer exercises the `serve.py` CLI | Kept so the smoke needs no `.env` or model load; `tests/test_run_artifact.py` covers `serve.py` |
| `tests/fixtures/run_fixture.json` has `latest_bucket = 1`, but topic counts reach bucket 5 | test data | The browser smoke checks a 2-point counts line cut off by the grid | A real run cannot produce this; vitest and pytest test the zero-filled grid with `latest_bucket = 4`. Regenerate the fixture when it next changes |
| The fixture's topic `state` values (for example "latest strength" 0.754 against its single member theme's 0.030, and the verified topic's 0.908) are hand-written | test data | The overhauled cards show the latest strength on screen, so the mismatch is visible in fixture screenshots | Topics and themes share one calculation on one scale, so a real run is consistent. Regenerate the fixture with the `latest_bucket` fix |

## 7. Deferred follow-ups

- Matched-span highlighting inside the source record (needs verifier offsets, PLAN-007 §7).
- Dataset picker across several `run.json` files.

## 8. Definition of done

- [x] `tests/test_ask.py` passes; `npm run build` exits 0.
- [x] All four card states render from `tests/fixtures/run_fixture.json` (§9 note).
- [x] The topic list opens its member themes on the real `run.json` (after PLAN-012 change 7). Checked 2026-10-21 on the single-pass `spotify_90d` run (§9).
- [x] The five SPEC-001 §2.1 steps work on the real `run.json` with the network off, `/ask` answering from `ask_cache.json`, in React and in the Streamlit fallback. Checked 2026-10-21 on the final single-pass `spotify_90d` run (§9). Step 1 is narrated, and step 4's list is empty on real data.
- [x] The walkthrough record exists and the owner has signed it off (batched review page). Signed off 2026-10-21 (owner decision R10; `docs/records/2026-10-21-frontend-walkthrough.md`).

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
| 2026-10-21 | Scope | Pre-event run covers the backend only (changes 6, 7, 10): `/ask` + `ask_cache.json`. No `web/`, no Streamlit fallback; those stay for the event (PLAN-011) | owner decision 2026-10-21 |
| 2026-10-21 | Changes 6, 7, 10 (Sol) | `report/ask.py` (windows, theme selection, verified evidence, bounded prompt, single live call with timeout, verify, cache I/O), `POST /ask` in `api.py`, `serve.py` background question model and `--offline` / `--no-ask-model`, `scripts/prerun_ask.py`, `tests/test_ask.py` (40 tests). Two `test_api.py` assertions pinned to the old 501 stub were updated by the orchestrator | `unwrap-p010-sol-1` |
| 2026-10-21 | Opus review → fixes (orchestrator) | FAIL (MAJOR: provider failures were cached and later served as HTTP 200). Fixed: only answers and "no evidence" replies are cached or served; one attempt with an HTTP timeout on both providers; evidence in theme-rank order; cached answers re-verified against the current run; entry-by-entry cache loading and no overwrite of an unreadable cache; prerun writes next to the run; `--offline` skips the question model; neutral error names; "last 1 day". 8 tests added. Re-review: PASS; its minor follow-ups were applied too (tests for stale-cache drops, strict per-entry loading in prerun, evidence must still be cited by the theme, a clearer no-model message). `gitnexus detect-changes`: risk high via `create_app`; every caller (serve.py, test_api, test_ask, measure_e6) re-run green | commit `e3921ba` |
| 2026-10-21 | Rehearsed questions (live, `gemini-3.8-flash`) | `spotify_90d`: "Why are people angry about ads?" `VERIFIED` (12 evidence records); "What do users say about shuffle?" `VERIFIED` (11); "What do users dislike about the new widget?" `VERIFIED` (12). A windowed widget question was dropped (see §6) | `data/processed/spotify_90d/ask_cache.json` |
| 2026-10-21 | Status | Backend done; §8 items need `web/` (event work), so the plan stays LIVE | — |
| 2026-10-21 | Scope amended | Owner decisions: React + TypeScript (Vite) and the Streamlit fallback are both built now (supersedes the backend-only row above); topic groups are the main list with themes inside; amended S10 `/ask` pool approved. Changes 5 and 9's timing, §4 and §8 rewritten; changes 11 and 12 added; the fixed-hour UI switch is dropped | `docs/records/2026-10-21-owner-decisions.md` |
| 2026-10-21 | Changes 1–5, 8 (Sol) | Vite `react-ts` app in `web/` with exact-pinned dependencies and lockfile: typed API client, `InsightCard` + `Sparkline`, `QuoteList` (S8 rule), `TrustHover`, Topics page with `/themes` fallback on 404, Emerging, theme detail with drill-down, `AskBox`; light/dark, 360 px+. 21 vitest tests, oxlint, a fixture curl smoke and an optional Edge browser smoke (`npm run test:smoke`, not part of `npm test`) | `unwrap2-p010web-sol-1` |
| 2026-10-21 | Opus review → fixes (Sol) → re-review | PASS with 2 MAJOR: the header dataset came from a build-time env var, not the served run; unlabelled cards could say "No label attempt recorded." when an attempt existed. Fixed with `meta.dataset` on `/themes` and `/emerging` (`api.py`, additive; `create_app` LOW, callers re-run green), the explanation in the reason chain, the API's order kept, unchecked cards greyed, fetches aborted on unmount, lazy topic members, zero-based sparklines, a mounted live region, the backend trust label, pinned `@testing-library/dom`, tests type-checked. Re-review PASS; its 3 minors applied by the orchestrator. 43 vitest tests; `tests/test_api.py` + `tests/test_ask.py` 61 passed | commit `8e61a85` |
| 2026-10-21 | Change 9 (Sol) → Opus review → fixes → re-review | Streamlit fallback `scripts/streamlit_app.py` over HTTP only (topics with `/themes` fallback, Emerging, detail, records, S8 rule, trust, ask), optional extra `ui-fallback = ["streamlit==1.66.0"]`. First review FAIL on 2 MAJOR (HTML-escaping before Markdown-escaping showed apostrophes as `&#x27;`; an unlabelled card hid its attempt's explanation); fixed with plain backslash escaping, the React reason chain, cached GETs per API URL, 5 s/35 s timeouts, verbatim greyed bodies and display parity. Re-review PASS; its 3 minors applied by the orchestrator. 54 tests | commit `4f67115` |
| 2026-10-21 | Change 11 (Sol) → Opus review | Pool adds the passing citations of each selected theme's children (parent, then children, then citation order); record dates in the prompt; window filter on those dates; `still_valid` against the new pool; `prerun_ask.py --rehearsal`. Review PASS (MAJOR, product: windowed widget evidence stays small because widget themes have no children). Minors applied by the orchestrator: a theme whose verification did not check every citation contributes nothing; a bad timestamp renders `date="unknown"`; the prerun test now proves models load after the question check. `evidence_for` HIGH in GitNexus, every caller re-run green; 75 tests | commit `d9dab5a` |
| 2026-10-21 | Rehearsal (live, `gemini-3.8-flash`, 4 calls) | `spotify_90d`: ads `VERIFIED` (19 evidence records, was 12), shuffle `VERIFIED` (11), widget `VERIFIED` (12), "What went wrong with the new widget last week?" `VERIFIED` (3, window 2026-10-12 to 2026-10-19: a 4×1 widget without previous/next controls, a 4×2 size too large). Must be re-run after PLAN-012 rebuilds the run | `data/processed/spotify_90d/ask_cache.json` |
| 2026-10-21 | Change 12 (Sol) | `TopicList`, topic cards with "Unlabelled topic · id", member counts and a zero-filled records-per-bucket sparkline while topics have no temporal state; Shifting tag hidden unless `drift.shifting`; `Topic.drift?`, `Timings.group`; Streamlit parity. npm build, 62 vitest tests, lint, and Edge smoke on the fixture API pass | `unwrap2-p010c12-sol-1` |
| 2026-10-21 | Opus review | PASS with minors, fixed by the orchestrator: labelled topics without a verification now read "Not checked by the verifier." like themes (test added); Streamlit takes the error from the last attempt only, as React does; "1 member theme". Two §6 notes (smoke API launch, fixture `latest_bucket`). **§8 item 2 ticked:** all four card states (VERIFIED, PARTIAL, REJECTED, unlabelled) render from the fixture in vitest, the Streamlit tests and the Edge browser smoke. The Shifting tag's data waits on PLAN-013 change 9 | commit `b8eb3af` |
| 2026-10-21 | Shifting tag live | PLAN-013 change 9 landed (`022e210`): theme cards show the tag from real `drift.shifting`, as "Shifting · as of <readout date>", with "Why Shifting" quotes on the detail page in React and Streamlit (`web/src/api/drift.ts`; tests in `web/tests/shifting.test.tsx`, `tests/test_streamlit_app.py`). Topics carry no drift | `docs/records/2026-10-21-temporal-shifting-readout.md` |
| 2026-10-21 | §8 item 3 on real data (orchestrator, built-in browser) | `serve.py --dataset spotify_90d --offline --no-ask-model` + `npm run dev`, using the regenerated single-pass `run.json` (PLAN-012 change 17 groups, all labels VERIFIED): 7 topics render; the 8-theme ads topic's disclosure mounts its 8 VERIFIED member cards in server order. **Item 3 ticked.** For item 4: `/ask` answers from `ask_cache.json` offline (`source: cache`), but after the relabel the last-week widget question answers "insufficient evidence" (1 dated record in the pool, against 3 before), so the walkthrough must be re-run on the final two-pass build. `.claude/launch.json` adds preview configs for the API and UI | `.claude/launch.json` |
| 2026-10-21 | Visual overhaul (Fable 5.1, owner request) + Opus review | Design tokens for light and dark, Inter bundled offline (`@fontsource-variable/inter` 5.3.0), `VerdictBadge` (icon + text; `data-verdict` keeps the raw verdict), a pass/fail `Meter`, trust meters, the latest value beside each sparkline, quote states with plain-language failure glosses, underline tabs, chips. No test edited; the tested copy is unchanged. Agent-measured contrast: 0 failures across 151 text elements per scheme (lowest 4.56:1). Review PASS WITH FIXES, fixed by the orchestrator: PARTIAL passes drawn neutral, not green (the README and this plan's S8 reading); the ask-box line no longer claims answers come "only from verified quotes" (S10: records behind passing citations); failed quotes keep their red rule on VERIFIED cards; the meter is a `<span>`, valid inside `<summary>`; the trust line gets a chevron; fallback notices are a plain list; the quote-length gloss no longer hard-codes 25; the Emerging intro says "current-bucket share"; the on-screen latest strength matches the title's 4 decimals. `npm run build`, lint, 70 vitest tests and the 12 browser checks pass. JS +5.3 kB; CSS 6.3 → 21.1 kB | Fable 5.1 subagent (Agent tool); commit `a91ffb2`; `web/dist/verification/` (local) |
| 2026-10-21 | §8 item 4, walkthrough (orchestrator, built-in browser) | Final single-pass `spotify_90d` (PLAN-012's splitter not promoted), regenerated offline with every label from the cache. `serve.py --offline --no-ask-model`, with the React dev server and the Streamlit fallback; every React request went to localhost. Steps 2, 3 and 5 pass: 10 VERIFIED topics; the 7-member ads topic mounts its cards; the four rehearsed questions answer from `ask_cache.json`, and the windowed widget one honestly reports insufficient evidence. Failure states were checked on the fixture. Step 1 is the `--dataset` chip. Step 4: the Emerging tab is empty on both Spotify runs, because the gate's memory is frozen in 58.7% of theme-buckets and the widget surge (17/27/16 records on Oct 14–16) leaves `s` flat; this is PLAN-013/PLAN-006's E3 issue, not the UI's. Fixed: the "Source: cache" chip spacing. **Item 4 ticked**; item 5 waits on the owner (review page, item 5) | `docs/records/2026-10-21-frontend-walkthrough.md`; `data/cache/walkthrough/` (local) |
| 2026-10-21 | One-command build (Sol, owner request) + Opus review | `scripts/build_dataset.py --steam <id>` or `--gplay <id>` runs pull → pipeline (`--no-split`) → report → serve (API plus React or Streamlit). It refuses the four shared datasets, empty raw files, incomplete or mismatched `--rebuild`s, wrong-source language flags and busy ports, and force-kills its process trees on Ctrl+C (130 while building, 0 while serving). Live on Hades (Steam 1145360): 1,869 reviews → 1,303 records, 28 themes, 16 topics, 34/34 VERIFIED with 38 Gemini calls in about 2 minutes; `--offline --rebuild` reused every label and served it in React. Review 1 PASS WITH FIXES (Windows cleanup waited on a non-forced `taskkill`; empty pulls left stuck folders; `--rebuild` merged other apps; one shared language flag; late port errors; tests mirrored the code), all fixed in try 2 with real-CLI tests: 180 targeted tests pass, ruff clean. CLI only; the UI picker was not chosen | `unwrap2-build-sol-1`, `unwrap2-build-sol-2`; commit `5bd51d5`; `README.md` |
| 2026-10-21 | Owner sign-off; closed | The owner signed off the walkthrough (R10). **§8 item 5 ticked; every item is checked, so the plan is archived as COMPLETED.** If PLAN-012 change 19 ships two-pass runs, the UI needs no change; `prerun_ask.py` re-runs under PLAN-012 | `docs/records/2026-10-21-owner-decisions.md` (third batch) |
