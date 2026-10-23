# Owner decisions for the remaining plans (2026-10-21)

Hao Guo made these decisions on 2026-10-21 through in-session questions, before the second
orchestration loop. They cover PLAN-006, PLAN-010, PLAN-012 and PLAN-013. The loop applies the
spec amendments as its first step; the plans already carry their own changes.

## Plans

| # | Decision | Effect |
|---|---|---|
| 1 | PLAN-012 (theme quality) and PLAN-013 (S6.4 gate training and FGDN-style drift memory) approved, DRAFT → LIVE | Both registered LIVE in `PLANNING/index.md`; the Opus plan-review findings were fixed in place before approval |
| 2 | PLAN-010 frontend: **React + TypeScript (Vite) and the Streamlit fallback**, both built now | Supersedes the earlier backend-only scope. `npm install` from the public npm registry is allowed. PLAN-010 changes 5, 9 and §8 amended |
| 3 | Frontend main view: **topic groups as the main list, themes inside** | PLAN-010 change 5 lists PLAN-012's topics (`GET /topics`) and opens member theme cards; falls back to `GET /themes` until PLAN-012 lands |
| 4 | PLAN-011 **kept as written** | Left untouched and outside the loop |
| 5 | Owner sign-offs are **batched** | The loop keeps working and puts every item that needs the owner's judgement on one review page, asking once. A plan waits only on its own sign-off. Items: PLAN-012's topic-group list and 30-annotation spot-check, PLAN-013's shifting themes, PLAN-010's card-state walkthrough and §2.1 steps |
| 6 | PLAN-013 Part C (real FGDN layer) **allowed from a separate checkout** | AGENTS.md gains the exception below (PLAN-013 change 10); `torch` goes into the runner's own environment only |

## Spec amendments (SPEC-001)

Each lands with a row in SPEC-001 §7 History.

| # | Section | Amendment |
|---|---|---|
| A1 | E3, S6.2 | **Scope and threshold aligned.** Recall and delay are measured on guard-eligible events (the events the `n ≥ 5` two-bucket guard can see); all-event recall is reported alongside. Emerging fires at `e ≥ 1` (2× baseline), matching the 2× event labels. Blip FPR ≤ 0.1 and "beats the EMA baseline" are unchanged. Implemented by PLAN-013 change 1 |
| A2 | E6 | **Informational.** The 60 s end-to-end figure becomes a reported timing, not a pass bar (the owner said slower is acceptable) |
| A3 | S5.2 | **Centred consolidation written in.** The shipped design: mean-centred embedding space, greedy centroid linkage with the every-founder guard (no chaining), τ_merge = τ_adopt = 0.6, noted as chosen after looking at the data (E2 record) |
| A4 | S3 | **Non-Latin near-duplicates.** Texts that are mostly non-Latin collapse only on exact duplicates, not on embedding near-duplicates, because the English-only embedder over-marks them (E1 record). Implemented by PLAN-012 change 3 |
| A5 | S10 | **`/ask` evidence pool.** Still verified-set only, but it adds the passing citations of the selected themes' child themes, and each evidence record's date goes into the prompt so time-window questions can be answered. Implemented by PLAN-010 change 11 |
| A6 | §5 | Close the open questions on the frontend (decision 2) and on running the FGDN layer (decision 6) |

## AGENTS.md exception (PLAN-013 change 10)

To be added as a bullet under "Read-only reference repository", worded as follows:

> - **One exception: PLAN-013 Part C** (approved by Hao Guo on 2026-10-21). A clean clone of
>   the reference repo, pinned at a recorded commit, may live at
>   `C:\Users\Hao Guo\Documents\CodingProjects\UT-DOM-fgdn-clone\`, and a runner at
>   `C:\Users\Hao Guo\Documents\CodingProjects\fgdn-runner\` may import `FGDNLayer` from that
>   clone, in its own virtual environment with `torch`. Both stay outside this repo. This repo
>   only writes `.npz` inputs for the runner and reads its `.npz` outputs. It never imports the
>   clone or the runner, never adds either to `sys.path` / `PYTHONPATH`, and never adds `torch`
>   to `pyproject.toml`. The original reference repo is still never edited.

SPEC-001 §3.5 already names S6.4 as the single exception, run from a separate checkout; A6
records that it is now switched on.

## Unchanged

- Gemini behind the provider switch, Spotify reviews as the primary dataset, live calls on the
  free tier with a quota check, commit per plan and archiving once §8 is fully ticked (all
  from the first loop's decisions).
- Never push; children never commit; secrets stay in `.env`.

## Owner review answers, first batch (2026-10-21)

From the batched review page (`docs/records/2026-10-21-owner-review.md`), answered in-session on 2026-10-21.

| # | Decision | Effect |
|---|---|---|
| R1 | E3 guard eligibility uses **observed** counts (review item 1) | Keeps `4caefef`; expected-count recall stays reported |
| R2 | The 30 teacher annotations are **approved** (item 3) | PLAN-012's teacher set stands |
| R3 | S5.1 round 0 = **exact kNN into UMAP + a 10% HDBSCAN size cap** (item 6) | E9 gates on same-machine cold/warm sameness. The perturbation ARI becomes a reported figure, and a collapse guard is the perturbation bar (every seed: largest share ≤ 0.2, theme count within ±25% of the control). S5.1 and E9 are amended, E2 re-runs, then the rebuild and relabel |
| R4 | E3 is **accepted as failed** (item 7, option a) | Documented. PLAN-006 §8 item 2 and PLAN-013 §8 item 1 close as failed, and PLAN-006 is archived |
| R5 | E8: **new boundary features or a stronger model** (item 8, option 3) | A new PLAN-012 change (16) with its own pre-registered CV round. The 0.7 bar is unchanged; the one-time test scoring follows the rebuild and retrain |

## Owner review answers, second batch (2026-10-21)

Answered in-session on 2026-10-21 (review items 9 and 10, plus two questions from the owner).

| # | Decision | Effect |
|---|---|---|
| R6 | Round 0 gets the **stronger guard** (item 9): a cluster that HDBSCAN rejects only because it exceeds the 10% cap, and that has no selected descendant, is kept as a cluster | S5.1 is amended again. E2 re-runs (the blob test should return to 8/8) and E9 re-runs on both datasets. If Spotify's round-0 themes change, pass 1 is rebuilt and relabelled |
| R7 | Splitter: **align the teacher, widen the data, retrain** (item 10). The owner wants reviews with several points handled, not avoided | (a) Diagnostic: compare the Gemini teacher with the free Nous Portal models and a fresh Gemini run on 100 TRAIN reviews (owner request, in-session). (b) Rewrite the teacher guideline so cuts follow an explicit rule, chosen by agreement on TRAIN only. (c) Pull reviews from more Google Play apps and a range of Steam games, one raw cache per app. (d) Build teacher set v2 across sources, with its own frozen TRAIN/TEST partition, annotated in batched, cached calls. (e) Retrain the splitter on change 16's infrastructure and score TEST once. The E8 bars are unchanged |
| R8 | **Duplicate themes are a priority** (owner question with item 9). They are not yet fixed: on the rebuilt `spotify_90d`, ads/Premium variants span about 6 topic groups, against E7's bar of ≤ 2 | New PLAN-012 change 17 targets E7's real-data bar before the owner signs off the group list |

Answers given in-session:
- **More than two segments.** The splitter is not limited to two segments. It scores every word gap and may cut at any number of them, suppressing cuts within two words of a stronger one. Each piece becomes its own block (`record_id:ordinal`, exact offsets).
- **Reviews with several points.** Each piece is embedded and clustered on its own, so one review can count toward several themes. Change 11 then requires each quote to come from the theme's own piece.

## Owner review answers, third batch (2026-10-21)

Answered in-session on 2026-10-21 (review items 2, 4, 5, 11 and 12).

| # | Decision | Effect |
|---|---|---|
| R9 | E8: a **third splitter attempt** (item 12), with a different model class, for example a fine-tuned token classifier, and its own pre-registered CV round | New PLAN-012 change 19. E8's bars and the LOSO gates are unchanged. The registered v2 teacher (TRAIN only) and its frozen TEST are reused. If it is promoted, Spotify is rebuilt two-pass, and E7, E9, PLAN-013 step 7 and the rehearsed answers re-run on the two-pass themes |
| R10 | The walkthrough is **signed off** (item 5) | PLAN-010 §8 item 5 is ticked, and PLAN-010 is archived as COMPLETED |
| R11 | The teacher v2 spot-check is **approved** (item 11) | The 1,500 teacher v2 annotations stand as change 19's training and TEST data |
| R12 | Items 2 and 4 are **not yet answered**. The owner asked how topics are made and for Shifting examples | Answered in-session (below). `docs/records/2026-10-21-shifting-examples.md` gives before/after quotes for each flagged theme. Both items are asked again once change 19 settles which themes are final |

Answers given in-session:
- **Topics are generated, not hard-coded.**
  1. HDBSCAN clusters review blocks into themes (S5).
  2. Gemini names each theme. Its label stands only if its cited quotes pass the mechanical verifier (S7, S8).
  3. Change 17's grouping merges themes into topics by the similarity of their verified labels (corpus-centred, cut 0.53, S5.3), and Gemini names each multi-theme group under the same verification.

  Nothing in the topic list is typed in by hand. The cut and its views were pre-registered on development data.


## Owner review answers, fourth batch (2026-10-22)

Answered in-session on 2026-10-22 (review items 2, 13 and 14; item 4 is asked again with a clearer explanation).

| # | Decision | Effect |
|---|---|---|
| R13 | E8: a **fourth splitter attempt** (item 13, option b) | New PLAN-012 change 22. It needs a new idea first, chosen with the owner (asked in-session). E8's bars and the LOSO gates are unchanged, and the v2 TEST stays sealed. Correction to the question as asked: the amount of teacher data was **not** ruled out. Every attempt trained on about 1,000 reviews (v1 1,000, v2 1,050) |
| R14 | Run a **theme membership purity pass** (item 14, option b) | New PLAN-012 change 20: members below a closeness floor go back to noise. Every theme changes, so E2, the relabel, E7, E9, PLAN-013 step 7 and `prerun_ask.py` re-run, and items 2 and 4 are asked again on the new themes |
| R15 | Topic groups (item 2): **keep paid-podcast ads as their own topic** (option b), and **merge topics 8 and 9** ("Appreciation for Spotify Music Streaming" with "Appreciation for Music Streaming App Experience") unless their member reviews genuinely differ | New PLAN-012 change 21, applied to the themes after the purity pass. The merge is checked on the member reviews, not the labels. Item 2 is asked again on the result |
| R16 | Item 4: the owner asked for a clearer explanation of the Shifting issue | Explained in-session with a per-flag reading. The decision is asked again |
| R17 | Item 4: **tighten the Shifting detector** (option b, answered as "tighten it") | New PLAN-013 change 14. The existing rule already needs p ≥ 0.5 on two consecutive defined buckets with n ≥ 5, so tightening targets the diagnosed failure: a small day whose shift is an average of a few loosely attached reviews. Candidate rules (a shared-direction test that survives leaving out any one review, a larger minimum day size, longer persistence) are pre-registered on the synthetic benchmark extended with that failure mode, and E10 must still pass. The frozen gate weights are unchanged. The real list is re-read after the purity pass and asked again |
| R18 | Fourth splitter attempt (R13): **first measure whether more data helps, then try a larger encoder; Gemini as the splitter only as a last resort** | Change 22 starts with a learning curve on the registered recipe (TRAIN only; the v2 TEST stays sealed), including the v1 TRAIN annotations (same guideline) as a free extra-data point. The larger encoder needs a download, confirmed with the owner first (proposed: `BAAI/bge-base-en-v1.5`, MIT, 438 MB `model.safetensors`) |
| R19 | Purity pass signal: **Gemini checks each theme's loosest members against its verified label; off-topic ones go to noise** (option 2 of four) | Change 20's first build used a closeness floor, chosen by a protocol frozen before real data. It passed E2 and E9, but on real near-floor samples closeness did not separate on-topic from off-topic reviews: it removed genuine AI complaints and kept regional-language requests inside the ads theme. Change 20 is redesigned: candidates are each theme's least typical quarter by closeness, Gemini judges each against the theme's verified label (mixed reviews that discuss the topic belong), cached; off-topic goes to noise. The owner spot-checks 30 judgements, and a seeded re-ask sample measures agreement. The verifier stays model-free |

## Owner review answers, fifth batch (2026-10-22)

Answered in-session on 2026-10-22 (review items 2, 4, 15 and 16), each with the recommended option.

| # | Decision | Effect |
|---|---|---|
| R20 | Topic groups (item 2): **sign off the `spotify_90d` list as is** (option a): 11 topics after the purity pass and change 21, with the podcast topic's broad membership recorded as a caveat | E7 passes with the owner's sign-off. PLAN-012 §8 item 2 is ticked |
| R21 | Shifting themes (item 4): **sign off as is** (option a): after the purity pass and change 14, one Shifting theme per dataset, which reads as a false flag (reworded praise), and neither of the two cases judged real on 2026-10-21 still fires; minority shifts cannot be flagged, a recorded limit | PLAN-013 §8 item 3 is ticked, and PLAN-013 is archived as COMPLETED. E10 stays as recorded |
| R22 | The purity spot-check is **approved** (item 15) | Change 20's Gemini judgements stand on both Spotify datasets |
| R23 | E8 (item 16): **accept as failed and close PLAN-012 single-pass** (option 1) | PLAN-012 §8 item 3 (E8) closes as failed and item 4 (two-pass `run.json`) as not deployed, as R4 did for E3. The splitter code and the two-pass runner stay as tested, unpromoted infrastructure; the v2 TEST was never scored. Every §8 item is checked, so PLAN-012 is archived as COMPLETED |
