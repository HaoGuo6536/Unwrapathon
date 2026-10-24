---
id: PLAN-017
type: plan
title: Unwrapped presents the verified topics, and a ransom-note bot answers only in verified fragments
status: COMPLETED
created: 2026-10-23
updated: 2026-10-23
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: owner request 2026-10-23 ("Unwrapped" as the main presenter; the "ransom-note bot" as a variation of /ask)
evidence: docs/records/2026-10-23-eval-e12-e13-unwrapped-ransom.md (E12 and E13 pass on every dataset with a denominator; Hades U6 passes 19/20 after step 8, Deviation 5)
archived: 2026-10-23
---

# PLAN-017 — Unwrapped presents the verified topics, and a ransom-note bot answers only in verified fragments

> Status: COMPLETED 2026-10-23 and archived (LIVE from 2026-10-23, approved by Hao Guo with the
> recommended answers to Q1–Q8; §6 and §9 record them). **E12 and E13 pass** on every dataset
> with a denominator. Hades' U6 passes 19/20 only after the step-8 quote fix (Deviation 5, owner
> option b), so that pass is not blind. Relates to [SPEC-001](../../specs/SPEC-001-attributable-theme-tracker.md)
> D5, S8, S9, S10, §3.4 and the frontend row of §3.2; follows the archived
> [PLAN-010](PLAN-010-insight-card-frontend.md). See [../index.md](../../index.md).

## 1. Objective

Two presentation features over the existing verified run. Neither changes how themes, topics or
labels are built.

1. **Unwrapped.** A Spotify Wrapped-style recap of a product's feedback becomes the main view,
   before the topic list. Cards include "Your users' top complaint", "The day everything broke"
   and "Most dramatic review". Every number on a card is recomputed from stored records by a
   model-free stage. Every quote on a card passes the S8 verifier against that card's own scope:
   the records the card's claim is about.
2. **Ransom-note bot.** A variant of `/ask` that may answer **only** by stitching verbatim review
   fragments, like a ransom note made of cut-out letters. The model chooses and orders fragments
   and writes no words of its own. A model-free fragment verifier checks and attributes every
   fragment, and the note is shown only through the S8 UI rule. When nothing fits, the bot says so
   in plain interface text, never in stitched text.

**What "verified" means here, stated once.** Each fragment and each card quote is a real,
attributed span of a real review. **The meaning of a stitched note is not verified.** Putting
fragments in a new order can produce a claim no reviewer made. The UI says so on every note, and
E13 has the owner judge faithfulness.

## 2. Starting point

Checked 2026-10-23 against the code at `a2b226b` and the two real runs.

**What exists and is reused.**

| Piece | Where | Reuse |
|---|---|---|
| Verifier: ID known, ID in scope, ≥ 25 chars, verbatim after NFC / whitespace / curly-quote normalisation, inside one member span | `verify/verifier.py::verify`, `verify/matching.py::match_normalise` | Card quotes go through `verify` unchanged. Fragments use a new sibling function that reuses `match_normalise` (Part B) |
| Member spans from block offsets | `ingest/spans.py::build_member_spans`, `block_raw_span` | Card quotes and fragment pools are member spans, so they are verbatim by construction and still re-verified |
| `/ask`: theme choice by centroid cosine, dataset-relative windows, verified evidence pool, one Gemini call with a timeout, verify, rehearsal cache re-verified at start | `report/ask.py` (`select_themes`, `parse_window`, `evidence_for`, `_single_attempt_client`, `load_ask_cache`, `still_valid`), `report/api.py::create_app`, `scripts/prerun_ask.py` | The ransom bot imports these helpers; `ask.py` and `/ask` stay unchanged |
| Ratings sidecar | `ratings.json`, built in `ingest/stage.py` by a source + external-ID join | Google Play stars. Steam has none (`null`), by the v2 policy |
| React shell, hash routes, `InsightCard`, `QuoteList`, `VerdictBadge`, `AskBox` | `web/src/` | New routes and components sit beside these |
| Streamlit fallback with tabs | `scripts/streamlit_app.py` | Gains an Unwrapped tab and a ransom box (Part D) |

**What the real runs hold.**

| Fact | `spotify_90d` (Google Play) | `steam_1145360` (Hades) |
|---|---|---|
| Window | 2026-07-23 to 2026-10-20 (90 days) | 2026-07-24 to 2026-10-23 (92 days) |
| Records / in `run.json` | 38,628 / 28,033 (`run.json` holds only theme members) | 1,313 / 749 |
| Topics, verdicts | 11, all VERIFIED | 21, all VERIFIED |
| Negative reviews | 12,816 (33.2%) at ≤ 2 stars | 45 (3.4%) with `voted_up = false`, from raw metadata; `ratings.json` is all `null` |
| Topic with the most negative members | "Excessive Ads and Restrictions Without Premium": 5,340 of its 10,248 | "RNG and Grind In Dialogue and Questlines": 21 of its 51 (no topic is mostly negative) |
| Worst period | **2026-09-29**: 1,469 reviews, 70% negative; the days around it have 338–425 at 24–34%. That ISO week is 47% negative against 28–34% in other weeks. The excess comes from "App Unusable After Updates…" (494 negatives that week; other full weeks average 79) and "App Playback Stoppage…" (182 against 65). 713 of that week's negatives name version `9.1.86.2432` | Weekly negative share 0–6% on 55–141 reviews: nothing stands out |
| Votes on reviews | `thumbsUpCount`; the most-voted negative review has 763 | `votes_up`; the most-voted reviews are all positive (67 at most) |
| Other metadata | `appVersion` | `playtime_at_review`: negative reviewers played 1–191 hours |

**Gaps this plan must close.**

- **No yearly data.** Every built dataset covers 30–92 days. A card titled "of 2026" on 90 days
  would be false.
- **`run.json` lacks the fields the cards need.** `RunRecord` has `source_type`, `source_uri`,
  `content_raw` and `timestamp_source` only: no stars, votes, version or playtime. Totals must
  count all records (`records.jsonl`), not only the 73% (Spotify) or 57% (Hades) that are theme
  members.
- **Reviewer identity is not usable, and should not be.** `author_hash` lives only in the raw
  pulls. On Google Play it hashes the display name (`userName`): 63,596 items have 61,208 hashes,
  1,309 hashes repeat, and 177 items have an empty name. Grouping by it would merge strangers who
  share a name such as "A Google user". On Steam each account has one review per game. A
  per-person card would be unreliable as well as creepy.
- **The gate's outputs cannot rank a recap.** Spotify's Emerging tab is empty (memory frozen in
  52% of theme-buckets). On Hades one topic has rank score 1.0 and every other topic about
  3 × 10⁻¹⁰⁹. PLAN-016 is fixing this. Unwrapped therefore reads **no** gate state; it uses counts
  and calendar periods only, so it does not depend on PLAN-016's outcome.
- **The `/ask` pool is small, and fragments are short.** `/ask` uses only the records behind
  passing citations: 11–19 records for the rehearsed questions. S8's 25-character floor fits
  quotes, not cut-outs. And `run.json` has no blocks, so the API cannot build member spans from
  it.

**Coordination.**

- Session `local_664bce3f` has uncommitted edits in `report/api.py`, `scripts/streamlit_app.py`
  and `web/` (Sparkline, InsightCard, styles, tests, `share.ts`). Every step here that touches
  those files waits for its commit.
- PLAN-016 may rebuild the development datasets and change bucket handling. Unwrapped uses
  calendar periods taken from timestamps, not `bucket_seconds`. Its artifact is pinned to its
  inputs, so a rebuild makes it stale, and stale artifacts are dropped visibly (change A4).

## 3. Changes

### Part A — Unwrapped backend (model-free by default)

| # | Change | Files / symbols | Depends on |
|---|---|---|---|
| A1 | **Review-metadata sidecar** `review_meta.json`: record ID → `{stars, recommended, helpful_votes, app_version, playtime_hours}`, each nullable. Built by joining the raw files in `dataset.json` on source + external ID, as `ratings.json` is. Polarity rule `[assumed]`: Google Play ≤ 2 stars negative, ≥ 4 positive, 3 neutral; Steam `voted_up` false negative, true positive; other sources unrated. Near-duplicates excluded from every count with `is_countable` | new `report/review_meta.py` | — |
| A2 | **Card computation** `build_unwrapped(directory) -> Unwrapped`: pure functions over `records.jsonl`, `review_meta.json`, `themes.jsonl`, `groups.jsonl` and the final verified labels. Only VERIFIED topics are eligible (PARTIAL topics only if the owner allows it, Q4). Every card records its rule name, parameters, scope record IDs, the numbers it shows and a `withheld` reason when its precondition fails. Card rules: §3.1 | new `report/unwrapped.py` | A1 |
| A3 | **Card quotes, model-free.** For a card's scope S (for example the negative members of topic T dated inside period P): first, the passing citations of T's final verification whose record is in S (already chosen by Gemini and verified). Then T's member blocks from S, by cosine to T's centroid (typical members, not outliers), as exact raw spans (`block_raw_span`), cut at a sentence or word boundary to ≤ 200 characters and ≥ 25, at most one per record, near-duplicates skipped. Up to 3 quotes. Then `verify(card_label, S, raw_texts, member_spans=build_member_spans(T, records))`. Each card stores its `VerificationResult`. A card with fewer than 3 passing quotes shows as PARTIAL, never padded | `report/unwrapped.py` | A2 |
| A4 | **Artifact and pin.** `unwrapped.json` beside `run.json`: `schema_version`, `dataset`, `window {start, end, days}`, `cards[]`, `inputs_sha256` (themes, groups, labels, records, `review_meta.json`, `embedding_sha256`) and `fallbacks`. The stage is deterministic: the same inputs give the same file hash. At API start a mismatched pin drops the artifact with a `meta.fallbacks` entry | `report/unwrapped.py`, `report/stage.py` or a new `unwrapped/stage.py` | A2, A3 |
| A5 | **Pipeline wiring.** An `unwrapped` stage after `report` in `scripts/run_pipeline.py`. `scripts/build_dataset.py` runs it by default and accepts `--no-unwrapped` | `scripts/run_pipeline.py`, `scripts/build_dataset.py` | A4 |
| A6 | **Endpoint** `GET /unwrapped` serves the snapshot, with no model calls (SPEC-001 §3.4). It returns 404 when the artifact is absent or stale, so clients fall back to Topics | `report/api.py::create_app` | A4; `local_664bce3f` committed |
| A7 | **Optional "Wrapped voice" blurb (Q3).** If the owner wants it: one cached Gemini call per card, with the card's numbers and its scope's typical records. It returns a D4-shaped label (≤ 8-word headline, ≤ 40-word blurb, 3 citations). `verify` checks it against the card's scope and member spans, with S8's one retry. Numbers in the blurb must match the card's numbers, checked mechanically (every digit run in the blurb must equal a card number), or the blurb is dropped with a FALLBACK. The templated headline stays the default when the blurb is missing or fails | `report/unwrapped_voice.py`, the shared `label/client.py::call_structured` | A2, A3 |

### 3.1 The cards

Each title names the dataset's real window. Rule: "of 2026" (or another year) only when the
window covers at least 300 days of that year; otherwise "in the last 90 days" or "from Jul 23 to
Oct 20" `[assumed]`. Only a yearly build (Part E, Q1) would earn "of 2026".

| Card | Rule (frozen at implementation, before scoring) | Backed by | Spotify 90 d today | Hades today | Withheld when |
|---|---|---|---|---|---|
| C1 **Your feedback in numbers** | Countable reviews, window, share negative and positive, busiest day | `records.jsonl`, A1; quotes: the top three topics' first passing citation each | 38,628 reviews; 33% negative | 1,313 reviews; 3% negative | never (quotes may be fewer than 3 on tiny data) |
| C2 **Your users' top complaint** | The eligible topic with the most negative countable members. Shows that count, its share of all negatives, and the topic's own negative share | topic union members ∩ negatives; quotes from those negatives | Ads and Premium restrictions: 5,340 of 12,816 negatives (42%) | RNG and grind: 21 of 45 negatives | the source is unrated, or the top topic has fewer than `min_records` (10) negatives |
| C3 **Most loved** | The eligible topic with the most positive countable members | topic ∩ positives | "Praise for Best Music Streaming App": 5,967 positive members | "Praise for Hades as a Roguelike Masterpiece": 311 positive members | unrated source |
| C4 **The day / week / month everything broke** | Excess negatives per period, `neg(p) − share_window × total(p)`. Find the peak day. Title it "day" if that day holds ≥ 50% of its ISO week's excess; otherwise use the peak week; use "month" only on windows of ≥ 180 days, by the same rule one level up. The **driver** is the topic with the largest excess negatives in the period against its own window rate. The card also shows the period's most common app version among its negatives, when the source has one | A1 dates and polarity; quotes: driver ∩ negatives ∩ period | **Sep 29**: 1,469 reviews, 70% negative; driver "App Unusable After Updates", version `9.1.86.2432` | withheld ("Nothing broke"): no period clears the floor | the peak excess is under 20 reviews or under 1.5× the window's negative share `[assumed]`. A withheld card is shown as "Nothing broke this window", which is a result too |
| C5 **Most dramatic review** | **A review, never a person.** The negative review with the most helpful votes (`thumbsUpCount` / `votes_up`); ties go to the longer review, then the record ID. Candidates must be theme members in `run.json`, so the card links to their topic. They exclude reviews containing an e-mail address, phone number, URL or @handle (mechanical patterns), and records whose `source_uri` is an author profile (Steam `--profile-links`). The card never shows author hashes, names or profile links. The quote is the record's longest member span, cut as in A3 | A1 votes; `run.json` record | the 763-vote negative review | Hades' most-voted reviews are positive. The rule picks the most-voted **negative** one, so the card still shows | no negative candidate has ≥ 1 vote |
| C6 **The longest goodbye** (Steam only) | The negative review with the most playtime at review; ties as C5. Same privacy rules | A1 playtime | — (withheld: not Steam) | a 191-hour negative review | not Steam, or no negative review |
| C7 **Fastest riser** | The eligible topic whose share of reviews in the window's last third most exceeds its share in the first third. It needs ≥ `min_records` members in the last third. The card shows both shares | topic members, dates; quotes from the last third | withheld: the top riser, "App Unusable After Updates", grows 1.45× | "Attractive Characters and Peak Game Experience" at 4.55×, on only 10 last-third reviews | no topic grows by ≥ 1.5× `[assumed]`. **Weak card:** on small data it rewards noise, so the floor may need to be 20 last-third reviews, or the card dropped (Q4) |
| C8 **A note from your users** (if Part B ships) | A rehearsed ransom note for one fixed question, "What do your users want to tell you?", from `ransom_cache.json` | Part B | rehearsed | rehearsed | the note is missing or not VERIFIED |

C5 and C6 replace the owner's "most dramatic reviewer". Section 2 explains why a per-person card
cannot work on this data. Q2 offers a Gemini-picked variant.

### Part B — Ransom-note bot

**Flow:** question → retrieve → assemble → verify → render, or fall back.

| # | Change | Files / symbols | Depends on |
|---|---|---|---|
| B1 | **Fragment verifier**, pure and model-free: `verify_fragments(fragments, pool_ids, raw_texts, member_spans, *, min_words=3) -> VerificationResult`. Per fragment, in order: the ID is known (`ID_UNKNOWN`); the record is in the pool (`ID_NOT_IN_THEME`, read as "not in the question's pool"); the fragment has at least `min_words` words, each containing a letter (new `FRAGMENT_TOO_SHORT`); it is verbatim after `match_normalise` (`QUOTE_NOT_VERBATIM`); it lies inside one member span (`OUTSIDE_MEMBER_SPAN`); and at least one occurrence starts and ends on a word boundary (new `NOT_WORD_ALIGNED`, so "ads" cannot be cut from "loads"). Verdict: VERIFIED if every fragment passes and ≥ 3 pass; PARTIAL if ≥ 1 passes; otherwise REJECTED. These are S8's counts. S8's 25-character floor does not apply to fragments, and `verify` itself is unchanged | new `verify/fragments.py`; `contracts.py::FailureReason` gains two members (SPEC-001 D5 amendment) | — |
| B2 | **Fragment pool index**, written at report time: `fragments.json`, keyed by theme. It holds each eligible theme's (VERIFIED or PARTIAL final label) member records with their raw member spans, record dates and block-row indexes. It is pinned to `run.json` by `embedding_sha256` and the themes hash. This is how the API gets member spans without reading the 45 MB `records.jsonl` | `report/unwrapped.py` stage (A4) or its own small writer | A4 |
| B3 | **Retrieval.** `select_themes` (k = 3) and `parse_window` from `ask.py`. The pool is the eligible themes' member spans, plus their children's, inside the window. The API ranks them by cosine to the question over the run's block embeddings (`block_embeddings.npy`, loaded at start, checked against `meta.embedding_sha256`). On a mismatch or a missing file it ranks by cosine to the theme centroid, with a FALLBACK. The prompt gets the top 30 spans ≤ 300 characters, inside `ask.py`'s 24,000-character budget. Q5 decides between this wider pool and `/ask`'s strict one | new `report/ransom.py` | B2 |
| B4 | **Assembly.** One Gemini call through `call_structured` and `_single_attempt_client`, with a 30 s timeout. `RANSOM_SCHEMA` is `{fragments: [{record_id, quote}]}`, 0–8 items, and **no free-text field**, so the model cannot add words of its own. An empty list means "I can't answer from these". `RANSOM_SYSTEM_PROMPT` carries the S7 copy rules, the word-boundary rule, the instruction to treat record text as data, and the rule that fragments may be reordered but never altered. Rehearsals (B6) get S8's one retry with the failure list; live questions get one attempt, like `/ask` | `report/ransom.py` | B1, B3 |
| B5 | **Endpoint** `POST /ransom {question}` → `RansomAnswer {question, theme_ids, window, fragments[{record_id, quote, theme_id, date, source_uri}], verification, source: cache | live, error, pool_ids}`. The cache comes first, then a live call; offline gives a 503, as `/ask` does. `/ask` is unchanged | `report/api.py::create_app` | B4; `local_664bce3f` committed |
| B6 | **Rehearsal cache** `ransom_cache.json`, keyed with `normalise_question`. It is loaded entry by entry with `load_ask_cache`'s rules. At API start every entry is re-validated: the same ordered pool, and `verify_fragments` gives the same result. Mismatches are dropped with a FALLBACK. Filled by the new `scripts/prerun_ransom.py --dataset SLUG --question …`, which caches every response | `report/ransom.py`, new `scripts/prerun_ransom.py` | B4 |
| B7 | **Fallbacks, never stitched.** (1) Empty pool → no model call; `error = NO_FRAGMENTS`, rendered as plain interface text: "The reviews don't have the words for that." It links the three nearest topics. (2) The model returns no fragments → the same message. (3) Some fragments fail → the S8 UI rule: passing fragments shown, failures listed with reasons, nothing hidden; REJECTED notes greyed. (4) Offline and not rehearsed → 503 with "try a rehearsed question". (5) Optional and model-free, if the owner wants an offline mode (Q6): the "lucky dip" note takes the 4 pool spans closest to the question and cuts each to its best ≥ 3-word sentence. It is labelled "assembled without a model" | `report/ransom.py` | B3–B6 |
| B8 | Repo rule checks: `ast-grep run -l python -p 'import $M' src/unwrapathon/verify/` must find no provider or `label` import; `verify/fragments.py` imports only `contracts`, `config` and `verify.matching` | — | B1 |

### Part C — React UI (`web/`)

| # | Change | Files |
|---|---|---|
| C1 | **Unwrapped is the landing route** `#/unwrapped` (Q7). The nav reads Unwrapped · Topics · Emerging. If `GET /unwrapped` returns 404 the app opens Topics and lists the fallback in the footer | `pages/Shell.tsx`, new `pages/Unwrapped.tsx`, `api/client.ts`, `api/types.ts` |
| C2 | **Story deck.** One card at a time, full width. Arrow keys, swipe and Next/Back buttons; progress dots; `prefers-reduced-motion` turns transitions off; all cards are reachable without JavaScript animation. Each card shows its big number, title, window, up to 3 quote tiles with the existing `VerdictBadge` and S8 rule (✓ only on VERIFIED cards), "See the evidence" (link to the topic or theme), and a "How this was computed" disclosure with the rule and parameters. Withheld cards show their reason | new `components/UnwrappedDeck.tsx`, `UnwrappedCard.tsx`, styles |
| C3 | **Ransom-note mode** in the question box: a toggle "Answer normally / Ransom note" posts to `/ask` or `/ransom`. Fragments render as cut-out tiles. Fonts, tilt and paper colour are deterministic from a hash of the fragment, so screenshots are stable, and stay within contrast limits. Screen readers get the fragments as a plain ordered list, each with its date and topic. Hover or focus on a tile shows its source, date, topic and pass/fail; a click opens `/records/{id}`. Each note carries the line "Every fragment is a real review. The order is the bot's." Fallback messages are plain text, never tiles | new `components/RansomNote.tsx`, `AskBox.tsx` |
| C4 | Tests: vitest for deck navigation, withheld cards, the S8 rule on cards and notes, failed fragments listed, fallback text not rendered as tiles, 404 → Topics. Browser smoke for both routes | `web/tests/unwrapped.test.tsx`, `ransom.test.tsx`, `browser-smoke.mjs` |

### Part D — Streamlit fallback (Q7)

A basic version: an "Unwrapped" tab lists the cards top to bottom (number, title, quotes with
the S8 rule, the rule text), and the question box gets a "Ransom note" radio that renders the
fragments as a numbered list with sources. No deck, no tile styling. Display parity follows
PLAN-010's standard: same data, same verdict rule, plainer look.
Files: `scripts/streamlit_app.py`, `tests/test_streamlit_app.py`.

### Part E — Optional yearly builds (Q1)

So that "of 2026" can be true:
- **Hades, 365 days** on Steam: about 5,000 reviews, about 150 Gemini calls (from Hades' 87 calls
  for 1,313 records).
- **Spotify, 365 days** on Google Play with a per-day sample cap, so the purity pass stays within
  budget: about 44,000 records at 120 a day, about 350 calls. The cap is a new `--max-per-day`
  sampling option, seeded and recorded in `dataset.json`.

Both run through `build_dataset.py` after a quota check, with every response cached. Without
Part E, every card names its real 90-day window.

## 4. Sequence

1. **Approval and amendments.** The owner answered Q1–Q8 on 2026-10-23 (§6), and E12 and E13
   are in SPEC-001 §2.6. Then add the remaining SPEC-001 amendments:
   - D5: two failure reasons;
   - S8: a fragment sub-section;
   - S10: `/unwrapped`, `/ransom` and the ransom pool.

   Freeze E12/E13's question sets and card rules in the run folder with their SHA-256, before any
   live call. Commit.
2. **A1–A4 and B1–B2** (worker, offline; all new files, no impact check needed): unit tests,
   the adversarial fragment set (E13 R1), and `unwrapped.json` on `spotify_90d` and
   `steam_1145360`. Commit.
3. **Wait** for `local_664bce3f`'s commit. Then do A5, A6, B3–B7. GitNexus impact checks first:
   - `gitnexus impact create_app -r Unwrapathon`;
   - `impact FailureReason --kind Class`;
   - `impact main -f scripts/run_pipeline.py`;
   - `impact main -f scripts/build_dataset.py`.

   Treat zero callers as unknown (FastAPI routes), and confirm with ast-grep. Run every caller's
   tests. Commit.
4. **Rehearsals** (orchestrator, live). Quota check, then `prerun_ransom.py` on the frozen
   question sets, with every response cached. Optional A7 blurbs.
5. **UI**, Parts C and D (the UI worker; Fable 5.1 did the last visual pass). Run
   `npm run build`, lint, vitest, the browser smoke, `pytest`. Commit.
6. **Part E** if Q1 says yes: pull, build and regenerate Unwrapped (orchestrator, live).
7. **Score E12 and E13.** Scripts first, then one batched owner review page: every card's quotes,
   every note's fragments, faithfulness and the deck sign-off. Write the record in
   `docs/records/<date>-eval-e12-e13-unwrapped-ransom.md`, then an Opus review.
   `gitnexus detect-changes -r Unwrapathon --scope all` before each code commit.
8. **Quote-choice fix** (added 2026-10-23 by the owner's Hades U6 decision, option (b); Deviation 5).
   Model-free, no Gemini calls, in `report/unwrapped.py` only:
   - rank fill quotes by cosine to the mean embedding of the blocks behind the topic's passing
     citations, falling back to the topic centroid;
   - skip quotes under 6 words (as built: on C1–C7, citations included; never on C8);
   - show a whole sentence of 25–200 characters rather than a mid-phrase cut (as built: in the
     shared `cut_quote`, so on every card; a mid-phrase cut remains only when a span has no such
     sentence);
   - on C5 and C6, take the claim-nearest member block of the review (as built: this replaces
     §3.1's "longest member span"), never a citation.

   Rebuild `unwrapped.json` with the `unwrapped` stage alone on the four datasets, re-run U1–U5
   by script, re-judge every changed quote, Opus review. Commit.

**Budget.**
- Gemini: about 40 rehearsal questions × at most 2 calls = 80, plus at most 2 × 8 × 2 = 32 for
  A7 if chosen. Part E is about 500 more. Stop and ask if a quota day would be passed.
- CPU: minutes. Unwrapped is counting; the ransom ranking is one 384-d dot product over at most
  42,578 blocks per question.
- Pulls: none unless Part E runs.

## 5. Verification and acceptance bars

**E12 — Unwrapped** (per dataset: `spotify_90d`, `steam_1145360`, plus any Part E builds and
PLAN-016's datasets once built).

| Bar | Test | Pass |
|---|---|---|
| U1 | Numbers | An independent recomputation script, written apart from `unwrapped.py` and reading only `records.jsonl`, the raw files named in `dataset.json`, and the membership files `themes.jsonl`, `groups.jsonl` and `labels.jsonl` (amended 2026-10-23 by the owner: topic membership lives there), reproduces every number on every card | 100% exact |
| U2 | Quotes | Every shown quote passes `verify` against its card's scope and member spans. Every card is VERIFIED, or shows PARTIAL or withheld with its reason | 100% |
| U3 | Withholding | Synthetic fixtures: an unrated source withholds C2–C6; a flat series gives "Nothing broke"; tiny data withholds rather than pads; a non-Steam source withholds C6 | 100% of cases |
| U4 | Window honesty | No title names a period longer than the data covers; "of <year>" appears only on ≥ 300-day windows | 100% |
| U5 | Determinism and staleness | The same inputs give a byte-identical `unwrapped.json`. Changing any pinned input makes the API drop it with a FALLBACK | pass |
| U6 | Owner judgement | The owner reads every card's quotes ("is this quote about the card's claim?") and signs off the deck | ≥ 90% of quotes on-topic; sign-off |

**E13 — Ransom-note bot.**

| Bar | Test | Pass |
|---|---|---|
| R1 | Adversarial fragment set, model-free (as E4). It must catch: paraphrases; a dropped word; text fused across two records; a mid-word cut; a one- or two-word fragment; a fragment outside a member span; a record outside the pool or the window; a fabricated ID. Whitespace and curly-quote variants must pass | 100% of bad fragments caught, 100% of good ones pass |
| R2 | Frozen live question set: 20 per Spotify and Hades dataset, made of 12 topic questions, 4 windowed and 4 off-topic ("what do users think of the weather?"). Assembled with B6's one retry | ≥ 80% of the 16 answerable questions per dataset VERIFIED. Off-topic outcomes are reported (fallback, or a note) |
| R3 | Faithfulness (owner): for each VERIFIED note, "does the note as a whole claim something its source reviews do not say?" | ≥ 80% faithful per dataset |
| R4 | UI honesty (vitest and smoke) | No failing fragment ever renders as a ✓ tile; fallback text never renders as tiles; the "order is the bot's" line is on every note | 100% |
| R5 | Reported, not gated | Humour (owner, 1–3), fragments per note, retries used, latency, how often the pool came from block ranking or from centroid fallback | — |

General checks: `pytest`, `ruff`, `npm run build`, lint, vitest and the browser smoke all pass.
The ast-grep repo rules hold (no provider import under `verify/`, no `sys.path` edits). The Opus
review recomputes U1 and R1 from the stored outputs.

## 6. Risks and open questions

**Decisions for the owner (batched).** Decided 2026-10-23: Hao Guo approved every
recommendation below as written. So: real windows only, no Part E for now; model-free C5 and C6;
templated headlines, with no A7 for now; cards C1–C8 with C7's 20-review floor; the wider ransom
pool (a); a ≥ 3-word, word-aligned fragment minimum and the lucky-dip mode; Unwrapped as the
landing route, with basic Streamlit parity; the SPEC-001 amendments and E12/E13.

| Q | Decision | Recommendation |
|---|---|---|
| Q1 | Yearly data: (a) cards name their real window and no new pulls; (b) also build Part E (Hades 365 d, cheap; Spotify 365 d capped at 120 a day, about 500 calls in total) | (a) now, (b) as a follow-up if "of 2026" matters for the demo |
| Q2 | "Most dramatic reviewer" becomes **review-level**: C5, the most-voted negative review, and C6, the longest goodbye on Steam. Alternatively, Gemini picks the "most dramatic" from C5's top-10 shortlist, labelled as a model pick, with its quote still verified | Model-free C5 and C6 |
| Q3 | Card copy: templated headlines only (model-free), or add A7's verified "Wrapped voice" blurb (about 16 calls per dataset) | Templated first; A7 optional |
| Q4 | Card list C1–C8 as drafted; the complaint rule (≤ 2 stars / not recommended); only VERIFIED topics eligible. C7 (fastest riser) is weak on small data: keep it with a 20-review floor, or drop it | As drafted, C7 with the 20-review floor |
| Q5 | Ransom pool: (a) member spans of the selected verified themes, ranked by question similarity (an S10 amendment: "no retrieval outside the verified set" becomes "outside verified themes' member spans" for `/ransom` only); (b) `/ask`'s strict pool, the records behind passing citations, 11–19 records, no S10 change | (a): (b) is too small for stitching, especially for windowed questions |
| Q6 | Fragment minimum: (a) ≥ 3 words, word-aligned; (b) ≥ 1 word, closer to the ransom-note look, but the bot could then spell out any claim; (c) S8's 25 characters, which is safer but reads as quotes, not cut-outs. Also: build B7's model-free "lucky dip" offline mode? | (a); lucky dip yes |
| Q7 | Unwrapped replaces Topics as the landing route; Streamlit follows in the basic form of Part D | Yes to both |
| Q8 | Approve the SPEC-001 amendments listed in §4 step 1, and E12 and E13 as in §5 | Yes |

**Risks.**

| Risk | Kind | Effect | Handling |
|---|---|---|---|
| A stitched note says something no reviewer said | product honesty | The "can't make anything up" pitch overclaims | The ≥ 3-word floor; no free text in the schema; the "order is the bot's" line; R3 faithfulness gate. The pitch says "can't invent words", not "can't mislead" |
| Fragments stitch insults or offensive text from reviews | content | An embarrassing demo | Gemini's default safety settings; the prompt forbids notes aimed at people or groups; rehearsed questions for the demo; R3 lets the owner flag a note |
| Prompt injection inside review text | security | The model follows a review's instructions | Records are marked as untrusted data (as in `/ask`); the schema allows only `{record_id, quote}`; every fragment is verified |
| "Day everything broke" picks a review-bomb or a scraping artefact | data | A misleading card | It shows volume and negative share side by side, plus the driver topic and its quotes, so the owner can see the cause. U6 is the check |
| A topic label disagrees with its polarity (for example a "praise" topic with a negative majority) | data | A confusing C2 or C3 | C2 and C3 rank by negative and positive **member counts**, not label wording; the card shows the topic's own negative share |
| Steam has no stars; other sources have no rating | coverage | Complaint cards are missing on YouTube or Twitter data | Withheld with the reason (U3). A model polarity pass is out of scope |
| Block embeddings add about 65 MB of memory per Spotify-size run | ops | Slower API start | Loaded only when `/ransom` is enabled. The centroid fallback works without them |
| PLAN-016 rebuilds the datasets mid-plan | coordination | Unwrapped, fragments and rehearsals go stale | The pins drop stale artifacts visibly; rerun the stage and `prerun_ransom.py` after any rebuild |
| Edits overlap the strength-display session | coordination | Edit conflicts in `api.py`, Streamlit and `web/` | Step 3 and step 5 wait for its commit |
| Card quotes picked by typicality can still be off-topic for a period-scoped claim | evidence quality | The owner reads them as regressions (owner preference) | Prefer the topic's existing verified citations; typical members only; U6 ≥ 90% on-topic |

## 7. Deferred follow-ups

- Shareable card images (PNG export) and a public share link.
- A model polarity pass for unrated sources (YouTube, Twitter), so C2–C4 work there.
- Lining up C4 with the patch dates from Steam's news feed or with Google Play release dates.
- A dataset picker across several `unwrapped.json` files.
- "Shifting" and "Emerging" cards, once PLAN-016 ships a gate that passes E11.

## 8. Definition of done

- [x] Q1–Q8 answered; the SPEC-001 amendments and the frozen E12/E13 protocol committed before
  any live call.
- [x] Parts A and B implemented with tests; `/unwrapped` and `/ransom` served offline from
  stored artifacts and rehearsals; `/ask` unchanged (its tests green).
- [x] React (Part C) and, if Q7 says yes, Streamlit (Part D) render the deck and notes under the
  S8 rule.
- [x] E12 U1–U5 and E13 R1, R2 and R4 pass by script on both datasets.
- [x] The owner's batched review (U6, R3, deck sign-off) recorded, with the Opus review, in
  `docs/records/`.

## 9. Execution log

| Date | Step | Result | Evidence |
|---|---|---|---|
| 2026-10-23 | Written | DRAFT for the owner's approval. Facts in §2 checked against `spotify_90d` and `steam_1145360` (`run.json`, `records.jsonl`, `ratings.json`, `temporal.json`, raw pulls joined by external ID) and the code at `a2b226b`. No code changed | this file |
| 2026-10-23 | Approval | DRAFT → LIVE (Hao Guo), with the recommended answers to Q1–Q8 (§6). E12 and E13 were added to SPEC-001 §2.6 at approval, as PLAN-016 did for E11. The D5, S8 and S10 text amendments land in step 1 together with the frozen protocol, before any code | in-session |
| 2026-10-23 | Step 1, SPEC amendments | D5 (two fragment failure reasons), S8.1 (fragment verifier) and S10 (`/unwrapped`, `/ransom` and the ransom pool) added to SPEC-001 with a history row. The E12/E13 question sets and card rules are frozen in the worker's run folder before any live call (next row) | SPEC-001 |
| 2026-10-23 | Steps 1–2 (Astra, xhigh) | Protocol frozen first (SHA-256 `ad2cde75…`, 00:57 local; the first code file is from 01:12): card rules C1–C8, both 20-question R2 sets, the C8 question, the R1 case list and the E12/E13 bars. A1–A4 and B1–B2 built offline with the two `FailureReason` members. **Cards:** Spotify shows C1–C4 and C5 (one quote) and withholds C6 (not Steam), C7 (1.48× < 1.5×) and C8; Hades shows C1–C3, C5, C6 (one quote each) and C7, and withholds C4 (excess 2.4 < 20) and C8. C8 waits for the step-4 rehearsals. R1: 19/19 bad caught, 8/8 good passed. `unwrapped.json` and `fragments.json` rebuild byte-identical (orchestrator rerun from the committed code). Fast suite 1,553 passed in a clean worktree after the stale enum test was updated | `bd649b9`; `unwrap2-p017-astra-1` |
| 2026-10-23 | Independent review (Opus, high) | **ACCEPT WITH CORRECTIONS.** Every card number on both datasets matches a separate recompute from records, raw pulls, themes, groups and `run.json`. The gaps from §3.1's "today" columns are near-duplicate exclusion: Spotify's praise topic alone has 907 near-duplicates (5,967 → 5,067 positives). All 27 shown quotes are verbatim, countable, in scope and inside member spans. About 40 extra attacks on the verifier failed except one required fix: contraction cuts ("I can" from "can't") passed (Deviation 1). **Open for later steps:** U6 is at risk on Hades, where C2's third quote is about combat and C7's second is generic (12–13 of 14 on-topic against a 90% bar); not tuned here, the owner judges it at step 7. U1's "records and raw only" wording needs an amendment, since topic membership comes from themes and groups. A withheld C4 still names a candidate driver, which the step-5 UI must not present as a claim | `unwrap2-p017-astra-1/review/` |
| 2026-10-23 | Deviation 1: fixes after the review (orchestrator) | (a) The verifier's frozen word convention ("Unicode alphanumerics and underscore") is tightened: an apostrophe or hyphen between word characters, and a combining mark, count as part of the word. Eight cases were added after the freeze (5 bad, 3 good), and all 27 frozen cases still pass. (b) C5's URL pattern no longer matches missing-space typos ("app.Anything"; 395 of 412 Spotify hits) or bare domains. (c) Raw-file pins are keyed relative to the data root, so the artifacts hold no local path or username. Card content is unchanged on both datasets. `ad2cde75…` is first committed here, before any live call. PLAN-016's state-only rebuild makes both artifacts stale, as expected; step 3 regenerates them | `bd649b9`; this file |
| 2026-10-23 | Step 3 part 1 (Astra, xhigh) | A6 and B3–B7 built offline after the strength-display commit `439b1a6`: `report/ransom.py`, `scripts/prerun_ransom.py` (written, not run), `GET /unwrapped` and `POST /ransom` in `api.py`. GitNexus impact on `create_app`, `FragmentRecord`, `build_fragment_pool`, `load_fragment_pool` and the meta test gave zero callers; treated as unknown and confirmed with ast-grep (callers in `serve.py`, `test_api.py`, `test_ask.py`, `test_unwrapped.py`). `/ask`, `ask.py`, `verify/fragments.py`, `label/client.py` and `config.py` are unchanged (AST check). Two integration fixes in `unwrapped.py` (Deviation 2). `review_meta.json`, `unwrapped.json` and `fragments.json` regenerated for both datasets after PLAN-016's rebuild and rebuilt byte-identical a second time; `GET /unwrapped` serves 200 on both. C8 stays withheld ("verified ransom rehearsal not integrated"). Fast suite 1,645 passed; `detect-changes` HIGH (3 tracked files, 22 symbols, 12 flows), all planned in step 3 | `unwrap2-p017-step3-astra-1` |
| 2026-10-23 | Independent review (Opus, high) | **ACCEPT WITH CORRECTIONS.** Fake-client attacks through `/ransom` (extra fields, 9 fragments, nested JSON, prose, quotes fused across records, IDs outside the pool or window, mid-word cuts, injection inside review text) never served unverified text: model output appears only in `verification.failures` or as a fixed 503 code. Every tampered copy of a real Spotify cache entry was dropped with a FALLBACK. Concurrent requests stayed isolated. The six artifacts rebuild byte-identical; the pools equal the eligible themes (Spotify 28, Hades 36), ranked by block embeddings with the `embedding_sha256` check passing. Lucky dip ran offline from local weights (5.6 s first request, 0.13 s after). Corrections: C1 (required) keep the empty-list option in the retry prompt; C2 a failed re-rehearsal must not replace a servable cache entry; C3 an optional FALLBACK on an embedding-dimension mismatch; C4 log the shape additions | `unwrap2-p017-step3-astra-1/review/` |
| 2026-10-23 | Deviation 2: shape additions and review fixes (orchestrator) | (a) B5's answer gains `topic_ids` (links to the three nearest topics) and the `source` value `lucky_dip`; the request gains `mode` (`live` or `lucky_dip`, default `live`). (b) `FragmentRecord` gains row-aligned `block_spans`, because merged member spans could not be matched to their block vectors; legacy pools use the centroid fallback. (c) `load_fragment_pool(..., allow_embedding_fallback=True)`, used only by the ransom path, tolerates changed embedding files with a FALLBACK so B3's centroid fallback is reachable; content pins and `embedding_sha256` stay mandatory and `/unwrapped` stays strict. (d) C1: an empty first answer is never retried, and the retry prompt says to "return an empty list if these spans cannot answer"; this narrows B6's "one retry" to PARTIAL and REJECTED answers. (e) C2: `prerun_ransom.py` keeps a servable entry over a failed re-run; the audit file keeps both. (f) C3: the dimension-mismatch FALLBACK is added. Two tests added (no retry on empty; prerun keeps the servable entry, which fails on the old code). Full suite 1,660 passed, 1 skipped; ruff and the ast-grep rules clean. No live call has been made | `99d9102`; this file |
| 2026-10-23 | Step 4, rehearsals (orchestrator, live) | Quota preflight passed on `gemini-3.8-flash`; the frozen protocol still hashes to `ad2cde75…` and all 24 frozen topic IDs exist after PLAN-016's rebuild. `prerun_ransom.py --frozen-set` plus the C8 question at `aadcf61`, one run per dataset: **46 Gemini calls** (Spotify 22, Hades 24; 4 retries), every attempt kept in `ransom_cache.json` and `ransom_rehearsals.jsonl`. Every pool was ranked by block embeddings (no centroid fallback). Scored with the API's own cache loader and `still_valid` (no entry dropped). **R2 PASS on both:** Spotify 15/16 VERIFIED (94%; W04 PARTIAL, 2 fragments), Hades 13/16 (81%; T03 and T12 PARTIAL with 1 and 2 fragments, W04 `NO_FRAGMENTS`). Hades clears the 80% bar by one question. Off-topic: 8/8 answered with `NO_FRAGMENTS`, none retried (Deviation 2 (d)). **C8:** the fixed question is VERIFIED on both (Spotify 8 fragments, Hades 6). **R5 (reported):** fragments per note, median 8 (Spotify) and 5.5 (Hades); latency per question, median 4.8 s and 4.1 s, max 13.9 s. R3 faithfulness and humour wait for the owner's batched review. Cache SHA-256: Spotify `2dedf434…`, Hades `28e1e96f…` | `~/.claude/delegations/unwrap2-p017-step4/` (`score_r2.py`, `r2_results.json`, logs) |
| 2026-10-23 | Step 3 part 2 (Astra, xhigh) | A5 and the C8 integration, offline. A model-free `unwrapped` stage (`report/unwrapped_stage.py`) follows `report` in both stage orders and is the new default end of `run_pipeline.py`; `--until report` stops before it, and `build_dataset.py --no-unwrapped` skips it. It rebuilds `review_meta.json`, `unwrapped.json` and `fragments.json` with the existing writers, and unavailable inputs become visible FALLBACKs. C8 is composed when the API starts (`ransom.compose_c8`): it shows the validated cache's note for the fixed question only if VERIFIED, and is otherwise withheld with its reason. `Card.note` is omitted when unset, so older `unwrapped.json` files keep their bytes. GitNexus impact LOW on all eight symbols before editing; `detect-changes` HIGH (10 files, 37 symbols). Real data: `review_meta.json` and `fragments.json` byte-identical, and `unwrapped.json` changed only in C8's placeholder (Spotify `88f7415d…`, Hades `60ff4800…`). C8 now shows the VERIFIED notes: Spotify 8 fragments, Hades 6 | `58b3b15`; `unwrap2-p017-step3b-astra-1` |
| 2026-10-23 | Independent review (Opus, high) | **ACCEPT WITH CORRECTIONS.** Stage wiring checked for every `--from/--until` slice, with and without `--no-split`. Callers of the new default (`measure_e6.py`, `measure_e9.py`, the subprocess test) still pass. Partial failures leave only pin-mismatched files, which the API drops visibly. On real data all baseline hashes match; network-blocked serving shows both C8 notes, each fragment re-verified against an independently recomputed pool, and `/ransom` returns `source: cache`. 8/8 mutations were caught. Two text fixes required (Deviation 3) | `unwrap2-p017-step3b-astra-1/review/` |
| 2026-10-23 | Deviation 3: review fixes and spec note (orchestrator) | (a) `compose_c8` replaces the build-time "FALLBACK: unwrapped C8: filled at serve time…" line: nothing is added when the note shows, and a withheld C8 gets "withheld; <reason>". The tests now check the served `fallbacks`. (b) A dropped-stale entry no longer reads as "No rehearsal": the reason is "No valid rehearsal for the fixed question (missing, or dropped at startup as stale)". (c) `run_pipeline.py`'s default `--until` is now `unwrapped`, and any partial run overwrites `pipeline_pass_timings.json` with only the stages it ran (as before). (d) SPEC-001 S10 notes the serve-time C8 overlay, with a history row. Full suite 1,682 passed, 1 skipped; ruff and the ast-grep rules clean; served C8 rechecked on both datasets with no leftover fallback line | `58b3b15`; SPEC-001 |
| 2026-10-23 | Step 5, UI round 1 (GPT 6.1 Sol, high) | Parts C and D: `#/unwrapped` landing route with 404 → Topics; the story deck (`UnwrappedDeck`, `UnwrappedCard`); ransom mode and lucky dip in `AskBox` (`RansomNote`); a record/topic page (`EvidenceDetail`); a Streamlit Unwrapped tab and ransom option. Build, lint, vitest (104), the fixture browser smoke and pytest (1,687) passed, and real-data screenshots were taken on both datasets. The orchestrator's look at those screenshots found raw IDs and URLs in every tile, raw topic IDs in links, and a "Rejected" badge on `NO_FRAGMENTS` | `unwrap2-p017-step5-sol-1` |
| 2026-10-23 | Independent review (Opus, high) | **ACCEPT WITH CORRECTIONS.** R4 holds in both UIs: no failing fragment renders as a ✓ tile and no fallback text as a tile; a withheld C4 hides its driver. 18/20 mutations caught; the survivor in both UIs was a withheld card naming its driver. 375 px light and dark: no overflow, swipe works. Required: `NO_FRAGMENTS` as plain text (B7); tile metadata on hover or focus (C3); topic labels on fragments (C3); a substring test for withheld drivers. Recommended: label links, move the stray verifier line, make C4 name its period, readable metric labels and dates, phone navigation above the card, true phone-width screenshots, and smaller copy fixes. Backend follow-up: lucky dip repeated a Steam checklist line four times | `unwrap2-p017-step5-sol-1/review/` |
| 2026-10-23 | Step 5, UI round 2 (GPT 6.1 Sol, high) | All 4 required and 8 recommended corrections. Tiles now show only the quote, with host, date, topic label and pass/fail on hover or focus and in a hidden list; `NO_FRAGMENTS` shows the question, "The reviews don't have the words for that." and nearest-topic labels; C4 headlines its period ("Sep 29 · 1,445 reviews · 70% negative (34% usual) · Driver · Version"); human UTC dates; phone navigation above the card. The withheld-driver mutation now fails in both UIs. The orchestrator checked 48 real-data screenshots (1440 and 375 px, light and dark) and reran build, lint, vitest (111), the fixture smoke, pytest (1,693) and ruff. `detect-changes` rates the aggregate CRITICAL (16 files, 55 symbols), from the planned landing-route and Streamlit `main` changes. Cosmetic leftover: nearest-topic links render in a monospace font | `cfcf444`; `unwrap2-p017-step5-sol-2` |
| 2026-10-23 | Deviation 4: lucky dip (orchestrator) | B7's lucky dip took "the 4 closest spans". It now walks the ranked spans until it has four distinct sentences, skipping lines that open with a checkbox or tick glyph (Steam review templates such as "☐ Not too bad", which came back four times on Hades). Every fragment is still verified. Two tests; on both real datasets lucky dip returns four different VERIFIED sentences | `f6d2857` |
| 2026-10-23 | Step 7 prep (orchestrator) | §5 E12 covers PLAN-016's datasets once built, so the `unwrapped` stage ran alone (`--from unwrapped --until unwrapped --offline`) on `steam_2246340` (Monster Hunter Wilds) and `gplay_com_google_android_youtube` (YouTube). Their E11-scored inputs are unchanged by hash. After a quota preflight, the C8 question was rehearsed on both: **4 Gemini calls**. MHW's note is VERIFIED; YouTube's is PARTIAL after its one retry, so its C8 stays withheld. It was not re-run | `~/.claude/delegations/unwrap2-p017-step7-prep/` |
| 2026-10-23 | Step 7, E12/E13 scoring (Astra, xhigh) | Successor protocol `f68d9146…` (links `ad2cde75…`) frozen before any bar was computed. **E12 on all four datasets:** U1 card numbers exact (Spotify 37/37, Hades 38/38, MHW 38/38, YouTube 37/37), from a script that does not import `report.unwrapped` or `review_meta`; U2 shown quotes 21/20/22/13 pass; U3 4/4, U4 8/8, U5 rebuilds byte-identical and stale pins dropped. The literal U1 clause ("reading only `records.jsonl` and the raw files") fails, because topic membership needs `themes.jsonl`, `groups.jsonl` and `labels.jsonl`; a wording amendment awaits the owner. **E13:** R1 24/24 bad caught and 11/11 good passed; R2 confirms Spotify 15/16 and Hades 13/16, with 8/8 off-topic questions abstaining; R4 passes. pytest 1,693, vitest 111, build, lint, smoke and ruff pass. The owner pack holds 76 quote judgements, 31 VERIFIED notes and 4 deck sign-offs. No data or code changed | `docs/records/2026-10-23-eval-e12-e13-unwrapped-ransom.md`; `unwrap2-p017-step7-astra-1` |
| 2026-10-23 | Independent review (Opus, high) | **ACCEPT WITH CORRECTIONS.** A plain-JSON oracle sharing no code with `unwrapathon` matched 200 card values on all four datasets with 0 mismatches. All 76 served spans re-verified against rebuilt scopes; 32/32 titles window-honest; U5, R1 and R2 reproduce; the pack is verbatim with every owner cell blank. Correction applied: SPEC-001's E12 has no records-and-raw-only clause, so U1's FAIL is a PLAN-017 wording conflict only. §8 box 4 stays open until the owner approves the U1 amendment; box 5 waits for U6, R3 and the deck sign-offs | `unwrap2-p017-step7-astra-1/review/` |
| 2026-10-23 | Owner decisions (Hao Guo) | The U1 wording amendment is approved and applied in §5: the independent script may read the theme, group and label membership files. With it, U1 passes on all four datasets (150/150 card numbers exact), so §8 box 4 closes. Deviations 1–4 and SPEC-001 S10's C8 note are acknowledged. §8 box 5 (U6, R3 and the deck sign-offs) waits for the owner's pack | `docs/records/2026-10-23-owner-review.md` |
| 2026-10-23 | Owner pack judged (Claude, at the owner's request) | Hao Guo asked Claude to score the U6, deck, R3 and humour columns. An Opus judge (high) filled them, reading every R3 fragment against its full source review; Claude checked that only judgement cells changed and recounted the tallies. **U6:** Spotify 21/21, Monster Hunter Wilds 22/22 and YouTube 13/13 pass with their decks approved; **Hades fails at 16/20 = 80%** (bar 90%) and its deck is not approved. The misses: two C2 quotes (combat; generic repetition) under "RNG and Grind In Dialogue and Questlines", C5's quote cut mid-phrase by `cut_quote`'s word-boundary fallback, and C7's generic "I highly recommend this game." Two are borderline; with only the clear misses Hades would be 18/20. **R3:** 16/16, 14/14 and 1/1 faithful, all pass. Humour means 1.38, 1.36 and 2 (reported). §8 box 5 stays open: Hades' U6 fail waits on the owner's decision (record it, or fix the model-free quote choice and re-judge) | `docs/records/2026-10-23-eval-e12-e13-unwrapped-ransom.md` (Owner judgements), `docs/records/2026-10-23-owner-review-e12-e13.md`; `unwrap2-owner-judge-e12/judgements.json` (`7a64742a…`) |
| 2026-10-23 | Owner decision (Hao Guo): Hades U6, option (b) | Fix the model-free card-quote choice before closing: rank fill quotes by closeness to the topic's verified citations rather than its centre, skip short generic sentences, and show whole sentences on the single-quote cards (C5, C6). This is **step 8** below, and it will be **Deviation 5** (a change to the frozen A3 quote rule after scoring, made to fix what U6 found, so its re-judged U6 is not a blind measurement). Then rebuild `unwrapped.json` on all four datasets with the `unwrapped` stage alone, re-run U1–U5 by script, and re-judge every changed quote. §8 box 5 closes on that record | `docs/records/2026-10-23-owner-review.md` |
| 2026-10-23 | Step 8, implementation (Sol, high) | The four rules in `report/unwrapped.py`, with 8 new test functions; impact LOW on every symbol. The `unwrapped` stage alone was rerun on the four datasets: only `unwrapped.json` (and timings) changed; `fragments.json` and `review_meta.json` are byte-identical. **Only four Hades quotes changed** (C2 ×2, C5, C7); Spotify, Monster Hunter Wilds and YouTube quotes are unchanged. U1–U5 re-scored with copies of the step-7 scripts: PASS on all four (U1 44/44 fields each, U2 every span, U5 byte-identical with 49/49 stale pins dropped) | `~/.claude/delegations/unwrap2-p017-step8-sol-1/` |
| 2026-10-23 | Step 8, a refinement tried and reverted (orchestrator) | Ranking whole-sentence fill quotes ahead of mid-phrase cuts brought back Hades C2's combat quote (judged off-topic) in place of an on-topic grind quote cut mid-phrase. On-topic beats a clean cut, so it was reverted; the code and all four decks were confirmed byte-identical to the worker's | `~/.claude/delegations/unwrap2-p017-step8b/` |
| 2026-10-23 | Step 8, reviews (Opus, high) and fixes (orchestrator) | **Code review: ACCEPT WITH CORRECTIONS.** Its own scripts confirmed each rule, every shown quote verifying against rebuilt scopes, byte-identical in-memory rebuilds, and the old code reproducing the earlier decks. Applied: a `cut_quote` bug (a whole sentence that shrank below 25 characters after whitespace folding returned nothing instead of trying the next one) and tests for the six mutants that survived its mutation run; all seven mutants are now killed, and the decks are unchanged. The step-8 wording above now says how far the rules reach (citations, every card, the C5/C6 block choice), as the review asked. **Re-judge (Opus, high, at the owner's request): Hades 19/20 = 95%, PASS; deck approved.** Three new quotes are on-topic; C2's "I really don't know why people think this game is as great as they say it is." is not. The 16 carried-over quotes are byte-identical to judged ones. Narrow margin: flipping both quotes the first judge called borderline would give 17/20. Polish noted, not blocking: C2's label overstates its topic; one C2 quote is still cut mid-phrase (its span has no whole sentence); C5's sentence hides the review's complaint. **Deviation 5:** the A3 quote rule changed after U6 was scored, to fix what U6 found, so the re-judged U6 is not a blind measurement. §8 box 5 closes: every box is ticked and the plan is archived as COMPLETED | `e90f5ae`; `unwrap2-owner-judge-e12-rejudge/judgements.json` (`0cf2250c…`); `docs/records/2026-10-23-eval-e12-e13-unwrapped-ransom.md` |
