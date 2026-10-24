---
id: PLAN-019
type: plan
title: Topics stay honest and distinct on datasets the system was not tuned on
status: DRAFT
created: 2026-10-23
updated: 2026-10-23
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: PLAN-016 §7 deferred follow-up ("label-free grouping rule, only if B1 fails"), made live by E11's B1 fail on 2026-10-23
evidence: none yet
---

# PLAN-019 — Topics stay honest and distinct on datasets the system was not tuned on

> Status: DRAFT for Hao Guo's approval (Q1–Q8 in §6). Relates to
> [SPEC-001](../specs/SPEC-001-attributable-theme-tracker.md) S2, S5.3, S5.4, S6 (Shifting
> evidence), S7, S8's UI rule, S10 and §2.6 (E5, E7, E11). It follows the archived
> [PLAN-016](../archive/plans/PLAN-016-threshold-generalization.md), whose B1 failed on all three
> datasets. See [../index.md](../index.md).

## 1. Objective

E11's B1 failed on Hades, Monster Hunter Wilds and YouTube for three reasons
([record](../../docs/records/2026-10-23-eval-e11-generalization.md), "Owner judgements"):

1. **Language and junk clusters get invented labels and VERIFIED badges.**
2. **Generic praise and "the app doesn't work" split across several topics** on every dataset.
3. **A Shifting readout cites off-topic quotes** (YouTube `th_0633ade24f1828db`).

This plan fixes all three with **frozen rules that apply the same way to every dataset**. It
selects those rules on the three datasets above, which are now seen and are **development data
only**. It then confirms them on **fresh datasets** pulled after the protocol is frozen.

**Rules that carry over from PLAN-016:**
- No constant fitted to one dataset enters the defaults.
- Per-dataset owner overrides stay available as a manual tool, but they do not count as
  generalization.
- A fail on confirmatory data is recorded, never tuned on.

**Two boundaries:**
- **S8 stays the only thing that grants a badge.** `src/unwrapathon/verify/` stays model-free.
  The new label-support check lives in `label/` and `themes/`, and it can only **withhold** a ✓,
  never grant one.
- **What is set aside is reported, never hidden** (owner preference): counts of set-aside
  reviews, unsupported themes and off-label Shifting quotes appear in `run.json` and the UI.

## 2. Starting point

Checked 2026-10-23 at `73f4418`, read-only, against:
- the stored runs (`run.json`, `records.jsonl`, `purity.json`, `block_embeddings.npy`) of
  `steam_1145360`, `steam_2246340`, `gplay_com_google_android_youtube` and `spotify_90d`;
- the E11 run folder's retained label embeddings (`unwrap2-p016-e11-astra-1/<slug>.label-embeddings.*`);
- the judge's notes (`unwrap2-owner-judge-b1/judgements.json`, `fee0eba7…`).

No build, pull or model call was made. "English-like", "Latin non-English", "non-Latin" and "not
prose" below come from a crude, read-only heuristic, used for these facts only:
- **Not prose:** under half the non-space characters are letters.
- **Non-Latin:** under half the letters are Latin.
- **Latin non-English:** four or more words and none from a short English function-word list.

The heuristic overcounts short English reviews. The real rule is built and measured in step 2.

### 2.1 Failure 1: language and junk clusters

| Dataset, theme | Label, records, verdict, confidence | What the members are | Its own citations | Purity (least typical 25%) |
|---|---|---|---|---|
| Hades `th_e329a859d854af6b` | "High Replayability and Engaging Gameplay"; 13; VERIFIED; 0.85 | Of 16 member records: 7 non-Latin, 2 not prose and 7 English-like. The pack's two typical quotes are braille ASCII art; the judge also found checkbox templates and a YouTube link | 3 verbatim quotes, in Arabic and Russian. They **are** about runs never repeating | 10 of 12 judged off-topic; the theme survived |
| MHW `th_e6a017343aaa0866` | "Anticipation for Future Expansion DLC"; 64; VERIFIED; 0.95 | Of 64: 25 English-like, 18 Latin non-English, 18 non-Latin, 3 not prose | Finnish and Portuguese ×2. They **are** about the expansion | 29 of 33 off-topic |
| YouTube `th_88ec2314adb358ba` | "User Feedback and Issues in Bengali"; 859; VERIFIED; 0.80 | Of 864: 216 English-like, 332 Latin non-English, 278 non-Latin, 38 not prose. Children: Bengali (104), "Stylized Text and Non-Bengali Reviews" (158, confidence 0.70), Hindi (86), Hinglish (368) | 4 Bengali quotes | 290 of 301 off-topic |
| YouTube `th_7ac6a3456afaff63` | "Hindi Reports of YouTube Not Working"; 398; VERIFIED; 0.95 | 315 of 427 are Latin non-English (romanised Hindi); the judge calls it a Hindi grab-bag | 3 romanised-Hindi "not working" quotes | 121 of 138 off-topic |

**What these show.**
- **S8 passed correctly.** The citations are verbatim, and they even fit the label. The labels
  fail on the **members**: Gemini found three members that fit a subject the cluster as a whole
  does not have. So a support check that reads only the citations would pass these themes too.
  It must read the typical members.
- **Label confidence does not separate them.** All 96 E11 themes are VERIFIED, and the median
  confidence is 0.95 on every dataset.
- **Purity's off-topic share does not separate them either.** Junk themes score 0.83–0.96, but so
  do sound ones: MHW "Gold Edition Backlash" 66/70, YouTube "Playlists looping" 44/49, Spotify
  "Ads During Podcasts" 183/192. The median per dataset is 0.23–0.51. Purity samples the least
  typical quarter, never the typical members a label is written from.
- **A theme-level language share is not a safe rule.** Junk themes are 25–44% English-like
  against a per-dataset median of 96–100%. But Spotify's **signed-off** "User Frustration With
  Ads and Premium Prompts" (1,500 records) is also 38%: a genuine ads theme that happens to
  include many non-English reviews.
- **Likely cause.** The embedding model is `BAAI/bge-small-en-v1.5`, which is English-only.
  Non-English and non-prose text tends to cluster by language or script rather than by subject.

**How much text is not English-like** (countable records, same heuristic):

| Dataset | English-like | Latin non-English | Non-Latin | Not prose |
|---|---:|---:|---:|---:|
| Hades | 94.1% | 5.0% | 0.7% | 0.2% |
| Monster Hunter Wilds | 92.4% | 6.8% | 0.7% | 0.1% |
| YouTube | 86.4% | 11.1% | 1.9% | 0.7% |
| `spotify_90d` | 92.7% | 6.4% | 0.6% | 0.3% |

**Precedents in the code.**
- `ingest/near_dupe.py::non_latin_share` already treats non-Latin text specially.
- PLAN-017's Deviation 4 already skips Steam checkbox-template lines in lucky dip.
- `label/prompt.py::SYSTEM_PROMPT` says "If evidence is insufficient, be candid", but
  `label/schema.py::THEME_LABEL_SCHEMA` has no way to decline a label.

### 2.2 Failure 2: generic topics split

| Dataset | Topics the judge would merge (records) |
|---|---|
| Hades | Praise: "Praise for Hades as a Roguelike Masterpiece" (317), "Praise for Art, Gameplay, and Engaging Design" (68), "One of the Best Games Ever" (43), "High Praise Living Up to the Hype" (14). Also "Addictive and Highly Replayable Gameplay" (104) with "Addictive 'Just One More Run'" (15); and two death-and-return topics |
| MHW | "Monster Hunter Wilds Reception and Series Comparisons" (545, 4 themes) with "High Player Enjoyment and Praise" (143). The World / Rise comparison themes belong with "Disappointment Relative to Previous Titles" (62) |
| YouTube | Praise: "General App Praise and Positive Feedback" (2,241) with "Appreciation for YouTube App and Content" (1,354). Not working: "YouTube App Not Working or Opening" (712), "App Not Working on Devices" (519), "Hindi Reports of YouTube Not Working" (427), "Requests to Open YouTube" (315), and `th_8c007010feaa3013` (update prompts) from "App Update Problems and Negative UI Changes" (644). Also two GIF-comment topics |
| `spotify_90d` (reference, signed off under R20) | R15 merged three appreciation themes by override. The signed-off list still has three praise-like topics: "Praise for Best Music Streaming App" (6,083), "Positive User Praise and Appreciation" (4,380) and "Enjoyment of Music and Song Selection" (3,003) |

**No single τ in the shipped grouping space makes these merges.** These are pairwise cosines in
S5.3's representation: corpus-centred dual view, title 0.75 and full label 0.25, rebuilt from the
retained label embeddings and stored block embeddings. They are pairwise, not the union-centroid
rule, so they are indicative only.

| Dataset | Cross-topic pairs the judge wants merged: cosine range (median) | Unwanted cross-topic pairs at or above the weakest wanted / the median wanted |
|---|---|---|
| Hades | 18 pairs: 0.089–0.484 (0.224) | 255 of 373 / 105 |
| Monster Hunter Wilds | 4 pairs: 0.239–0.383 (0.310) | 52 of 241 / 26. The top cross pair (0.554) was judged not required |
| YouTube | 13 pairs: 0.049–0.522 (0.413) | 188 of 261 / 2. The six highest cross pairs (0.462–0.522) are all wanted |

**What the table shows.**
- Lowering τ to about 0.46 would fix YouTube's English duplicates. Its Hindi and update-prompt
  pairs sit far lower.
- On Hades and MHW, the wanted merges sit **below** most of the unwanted ones. So a per-dataset
  cut from the merge-similarity curve (PLAN-016 §7) is unlikely to work. It is still measured
  below (B1), as a cheap model-free baseline that closes PLAN-016's follow-up.
- In PLAN-016's B2 sweep, τ = 0.49 still gave 17, 18 and 19 topics.
- Generic praise is close to everything in this space, because a praise label names the
  product's aspects ("gameplay, art"), so it lands near each aspect topic.

### 2.3 Failure 3: off-topic Shifting quotes

YouTube `th_0633ade24f1828db`, "Shorts Autoplaying Upon Opening the App" (456 records), is
Shifting on its readout day (bucket 29).

**How the quotes were chosen.**
- The day had 12 member blocks. The 25th-percentile typicality floor
  (`temporal/drift_readout.py::_typical`) set 3 aside, leaving 9.
- `_quotes` ranks the rest by **novelty**: cosine to the day centroid minus cosine to the
  previous memory. By design it favours what is least like the theme's past.
- The three shown quotes are about removing a Short from Watch History (two) and the Shorts seek
  bar. None is about autoplay on launch.

**A model-free fix would not work.**
- In the centred space, those three quotes' cosine to the label sits at the 69th, 42nd and 30th
  percentile of the theme's members, against the 80th–100th for the label's own citations.
- But YouTube's other readout, "Removal of Subscriptions Tab From Bottom Bar", has an on-topic
  quote at the 11th percentile. A cosine floor high enough to drop the Shorts quotes would drop
  sound quotes too.

**The theme is broader than its label.** Purity judged 129 of its 152 least typical members
off-topic. The membership covers Shorts complaints in general.

### 2.4 Coordination

- **PLAN-018** is LIVE (approved with Q1–Q7). Its hub code is being written now (untracked
  `src/unwrapathon/hub/`).
  - Its Q6 **protects** the three evaluation datasets from `--rebuild`. So this plan never
    rebuilds them in place. Development rebuilds are **copies under new names**, made with
    `run_pipeline.py --dataset <slug>_p019 --raw <the original dataset.json raw files>` and the
    original `--window-days`. The originals, and E11–E13's evidence, stay byte-identical.
  - Its UI build flow makes the fresh confirmatory datasets easy (step 7). If it is not done
    by then, `build_dataset.py` on the command line works the same way.
  - Steps here that touch `scripts/build_dataset.py`, `scripts/run_pipeline.py`,
    `report/api.py` or `web/` wait for PLAN-018's commit.
- **PLAN-017** is LIVE, with §8 box 5 open: Hades U6 failed and waits on the owner. New
  pipeline outputs make `unwrapped.json` and `fragments.json` stale only for datasets that are
  rebuilt. The originals are not rebuilt.
- **R15.** `themes/group_overrides.py` holds R15 for `spotify_90d`. A rebuild that changes theme
  IDs makes the override fail closed (S5.3). Q7 covers this.

## 3. Changes

### Part A — Prose and language gate (model-free, before clustering)

| # | Change | Files / symbols | Depends on |
|---|---|---|---|
| A1 | **Block gate.** `classify_block(text) -> GateVerdict` with `keep`, `not_prose` or `non_english`, and the features behind it. It works on **NFKC-folded** text, so styled letters (𝚜𝚝𝚊𝚛, 𝕥𝕙𝕚𝕤) count as Latin. Its rules, all frozen in step 1: letter share; script share (reuse `non_latin_share`); a frozen English function-word coverage over word tokens; and Steam template lines (a line opening with ☐ ☑ ✅ ✔ or "?/10" scaffolds). Per **block**, not per record, so a mixed review keeps its English half. Candidate variants (L1 heuristic only; L2 L1 plus an offline, deterministic language-ID package, if one is installable from PyPI without a model download) are scored in step 2 | new `ingest/prose_gate.py` | — |
| A2 | **Sidecar.** `prose_gate.json`: block ID → verdict and features, with rule version and parameters. Written by the ingest stage and hash-pinned in `themes_meta.json` | `ingest/stage.py::run_stage` | A1 |
| A3 | **Set-aside blocks never enter themes.** They are left out of round 0, are never adopted from noise in rounds 1..R, and are never purity candidates. They stay in `records.jsonl` as records (countable, quotable by nothing). Under Q1 (b), they are translated for embedding only (A5) | `themes/stage.py::run_stage`, `themes/round0.py`, `themes/rounds.py` (adoption) | A2 |
| A4 | **Counts are visible.** `run.json` `meta.counts` gains `set_aside_not_prose` and `set_aside_non_english` (blocks and records). The Topics header and Streamlit say "N reviews in other languages and M non-text reviews were set aside" | `report/run_artifact.py::Counts`, `web/src/pages/Shell.tsx` or the Topics page, `scripts/streamlit_app.py` | A3; PLAN-018 committed |
| A5 | *(Only if Q1 = b.)* **Translate for embedding.** Batches of 40 set-aside `non_english` blocks go to Gemini for an English rendering, cached. Only the embedding uses it. Quotes, verification and member spans use the original raw text. Labels may cite only original text, and the verifier is unchanged | new `label/translate.py`, `embed/stage.py::run_stage` | A3 |
| A6 | **Label prompt.** The schema gains `no_common_subject: boolean`. The prompt says to set it when the listed records share no product subject, and **never to use the reviewers' language or script as the subject**. A theme labelled with `no_common_subject` gets no badge and is treated as unsupported (C3) | `label/schema.py::THEME_LABEL_SCHEMA`, `label/prompt.py::SYSTEM_PROMPT`, `contracts.py::ThemeLabel` | — |

### Part B — Topic grouping that merges generic and duplicate topics

Four candidates, scored in step 2 on the **stored** themes and labels of the four development
datasets. Any theme that Part A would mostly set aside (≥ 50% of its blocks) or that Part C flags
is left out of the targets. The frozen rule (§5.1) picks one.

| # | Candidate | Detail |
|---|---|---|
| B0 | Current | S5.3 v2 at τ_group = 0.53. Baseline; picked only if nothing else passes |
| B1 | Per-dataset cut from the merge curve | PLAN-016 §7's label-free rule: τ is the largest gap in that dataset's sorted admissible merge similarities, within 0.40–0.60 `[assumed]`, frozen in step 1. Model-free. §2.2 predicts it fails on Hades and MHW; it is measured to close the follow-up |
| B2 | **Merge adjudicator** (model; one call per dataset) | After B0, Gemini sees every eligible topic: label, summary and two typical member quotes of ≤ 200 characters (nearest the centroid, as in the B1 pack). It returns `{merges: [{topic_ids, reason}]}` with no free-text label. **Rules:** merge only topics a product team would track as one subject, such as "the app doesn't work" or "overall praise"; never praise with complaint; never by language. **Guards:** IDs must exist and be eligible. A topic named in two proposals rejects the whole answer with a FALLBACK (B0 kept). Each merged topic is relabelled with S5.3's multi-member call and verified against the union members. A merge whose label is not VERIFIED or PARTIAL, or that fails C1's support check, is vetoed with a FALLBACK. Cached by input hash; one seeded re-ask per dataset reports agreement |
| B3 | **Overall-opinion slot** (model; one call per dataset) | Gemini tags each theme label `overall_opinion` (no specific feature or issue) or `specific`, with polarity. All `overall_opinion` themes of one polarity form one topic; B0 runs on the rest. It fixes praise only, not the "not working" duplicates. Kept because it is narrower and easier to audit than B2 |

| # | Change | Files / symbols | Depends on |
|---|---|---|---|
| B4 | Implement the selected candidate after the algorithm and **before** owner overrides. `group_stats.json` records the rule, its version, proposals, accepted and vetoed merges with reasons, and cache keys. The group algorithm version is bumped, so stale groups are dropped visibly (S10) | `themes/groups.py` (`group_themes`, `grouping_algorithm`, `GROUP_VERSION`), `group/stage.py::run_stage`, new `label/merge_judge.py` (B2) or `label/opinion_tag.py` (B3), `label/schema.py` | step 3 selection |

### Part C — Label support check (model-judged, outside `verify/`)

| # | Change | Files / symbols | Depends on |
|---|---|---|---|
| C1 | **Support judge.** For each VERIFIED or PARTIAL theme, Gemini judges its **20 most typical countable members** against the final label: one block per record, by centroid cosine in the consolidation space, ties by ID. It also judges the cited records. The prompt and schema follow `label/purity_judge.py` (`belongs` per opaque ID, untrusted-data rules, batches ≤ 40). **Support share** = typical members judged belonging ÷ judged. One call per theme, cached; a seeded 10% re-ask reports κ | new `label/support_judge.py` (reuses `purity_judge.Judge` and its facade pattern) | — |
| C2 | **Support stage**, after the purity relabel and the temporal re-run, before `group`. A share below the frozen floor (0.6 `[assumed]`, set in step 2 on development data, frozen before step 7) gives `UNSUPPORTED`. Such a theme gets **one** relabel with feedback ("these typical members do not share the label's subject; if they share none, set `no_common_subject`"), then one re-judge. Writes `support.json`: rule, floor, model, per-theme share, judgements, reason, attempts and fallbacks | new `themes/support.py::run_stage`; the stage lists in `scripts/run_pipeline.py` | C1, A6 |
| C3 | **What `UNSUPPORTED` does.** It never changes S8's verdict, which stays stored and shown. The theme shows greyed with no ✓, the line "The label doesn't match its typical reviews", and its S8 result. It is not eligible for topics (`group_themes`), `/ask` (`report/ask.py::select_themes`), `/ransom` pools or Unwrapped eligibility. Its members count as set aside ("unsupported theme") | `themes/groups.py`, `report/ask.py`, `report/ransom.py`, `report/unwrapped.py`, `report/run_artifact.py` (theme `support` field), `web/src/components/VerdictBadge.tsx` and `InsightCard.tsx`, `scripts/streamlit_app.py` | C2; PLAN-018 committed |
| C4 | **Repo rule checks:** `ast-grep run -l python -p 'import $M' src/unwrapathon/verify/` finds no provider, `label` or `themes.support` import; `verify/` is untouched | — | C1–C3 |

### Part D — Shifting quotes stay on the label

| # | Change | Files / symbols | Depends on |
|---|---|---|---|
| D1 | The readout keeps its novelty ranking, but stores up to **10 ranked candidates** per Shifting theme, not 3. Flags, deltas and E10/E11 numbers are unchanged | `temporal/drift_readout.py::_quotes`, `build_readout` | — |
| D2 | **On-label filter.** The support stage also judges each Shifting theme's candidates against the **final** label, in the same cached call as C1. The readout shows the top 3 on-label candidates by novelty and records `off_label_set_aside`. With none on-label, the flag stays, with no quotes and the line "Recent reviews in this theme have moved away from its label (N set aside)". The flag is the detector's output; only its evidence is filtered | `themes/support.py`, `report/run_artifact.py::DriftQuote` (plus a readout-level count), the Shifting UI in `web/` and Streamlit | C1, D1 |

### Part E — Spec and evaluation

- **SPEC-001 amendments, at approval:**
  - S2: the prose gate.
  - S5.3: the selected grouping rule.
  - S5.5 (new): label support.
  - S6: the Shifting quote filter.
  - S7: `no_common_subject` and the language rule.
  - S8: the UI rule, "✓ needs VERIFIED and not UNSUPPORTED; only S8 grants it".
  - S10: set-aside counts and pool eligibility.
  - §2.6: **E14**, as in §5.2.
  - The SPEC-001 §6 list and history rows.
- **No E11 rescoring.** E11 stays failed as recorded.

## 4. Sequence

1. **Approval and freeze.** Owner answers Q1–Q8. SPEC amendments and E14 land. In the run folder,
   with its SHA-256 and before any measurement: the development protocol (A1's rules and
   variants; B0–B3's definitions; C1's sample size; the §5.1 bars and selection rules), and the
   development judge form. Commit.
2. **Development measurement on stored outputs** (worker; no rebuild, every Gemini response
   cached):
   - **Part A:** L1 and L2 on every block of the four datasets. An Opus judge labels a stratified
     sample of 100 set-aside and 100 kept blocks per dataset; the owner may spot-check 30.
   - **Part C:** the support judge on all 124 stored themes (about 124 calls), against the
     judge's notes. The C2 floor is chosen here.
   - **Part B:** B0 and B1 offline; B2 and B3 at one call each per dataset.
   - **Part D:** the filter on all 12 stored Shifting quotes and their candidates, with the
     candidate lists rebuilt read-only.
3. **Select and record** by §5.1's frozen rules, before any code. Record in
   `docs/records/<date>-plan-019-development.md`.
4. **Implement** A, the selected B, C and D (worker). GitNexus impact checks first:
   - `impact group_themes`, `impact run_stage -f src/unwrapathon/themes/stage.py`;
   - `impact _quotes -f src/unwrapathon/temporal/drift_readout.py`, `impact select_themes`;
   - `impact ThemeLabel --kind Class`, `impact Counts --kind Class`;
   - `impact main -f scripts/run_pipeline.py`.

   Treat zero callers as unknown and confirm with ast-grep. Unit tests:
   - gate fixtures: braille art, emoji strings, checkbox templates, styled letters, Hinglish,
     mixed-language reviews, short English;
   - fake-client tests for C1, C2 and B2: malformed answers, duplicate topic IDs, a vetoed merge,
     an unsupported relabel;
   - the UI rule: no ✓ on UNSUPPORTED.

   Steps that touch PLAN-018's files wait for its commit. Commit.
5. **Development rebuild** (orchestrator, live): `steam_1145360_p019`, `steam_2246340_p019`,
   `gplay_com_google_android_youtube_p019`, plus `spotify_90d_p019` if Q7 says so, from the
   original raw files, with no setting changed after step 3. Then:
   - regression checks, §5.3;
   - an Opus B1-style review of the copies. **Reported, not deciding.** It is still development
     data, and nothing may be retuned on it after step 3 without a recorded deviation and a new
     freeze.
6. **Confirmatory freeze.** E14's protocol, the B1 form and the titles (Q6), with SHA-256, before
   any pull. Commit.
7. **Fresh builds.** Quota preflight; build each title through PLAN-018's UI flow if it is
   committed, otherwise `build_dataset.py`. Cache every response. Nobody opens themes, labels or
   topics before step 8. Only counts, call totals and the settings hash are read.
8. **Score E14.** Script bars first. Then the judge pack: the B1 layout, plus support, set-aside
   and Shifting sections, filled per Q5.
9. **Record and review.** `docs/records/<date>-eval-e14-honest-topics.md`, then an Opus review
   that recomputes every scripted number. A fail is recorded as a fail. `gitnexus detect-changes
   -r Unwrapathon --scope all` before every code commit.

**Budget.**
- **Gemini, step 2:** about 124 support calls, plus 8 for B2 and B3, plus a few for Part D:
  about 140.
- **Gemini, step 5:** Hades about 90, MHW about 95, YouTube about 200, each plus about one
  support call per theme. Add about 350 more for `spotify_90d_p019` (Q7), and about 70 per
  dataset if Q1 = b.
- **Gemini, step 7:** at most 400 per title (PLAN-018's cap).
- **Total:** about 1,600 with three fresh titles. It will span several quota days. Stop and ask
  before passing 2,000, or before any day's quota.
- **Pulls:** one per fresh title.
- **CPU:** minutes, plus embedding time for the fresh titles.

**Who:** GPT 6 Astra (xhigh) does the development measurement and the implementation; the
orchestrator makes the live calls and builds; Opus (high) reviews. Judges per Q5.

## 5. Verification and acceptance bars

### 5.1 Development selection (frozen in step 1; decides what ships, not E14)

| Part | Bar on each development dataset | Selection rule |
|---|---|---|
| A gate | Set-aside precision ≥ 95% (judged non-English or non-prose, per Q1). English blocks wrongly set aside ≤ 1% of judged kept blocks | Prefer L1 if it passes on all four; otherwise L2 if it does; otherwise the variant with more passes, recorded |
| C support | Flags every theme the judge marked junk or language bucket that survives Part A: Hades `th_e329a859d854af6b`, MHW `th_e6a017343aaa0866`, YouTube `th_88ec2314adb358ba` and its children. At most 1 false flag per dataset among themes the judge marked on-topic; **0 on `spotify_90d`** | The floor is the highest one that meets both bars on all four datasets. If none does, stop and ask |
| B grouping | Recall: ≥ 80% of the judge's remaining topic merges are made. Precision: ≥ 90% of new merges are judge-wanted or "borderline, not required". `spotify_90d`: no E7 forbidden merge (crash × shuffle, crash × widget), and R15's appreciation merge made **without** the override (its podcast split reported) | Among candidates passing on all four: model-free first (B0, B1), then B3, then B2; ties go to the higher pooled recall. If none passes everywhere: most passes, ties to the simpler; recorded. The owner then decides whether to go on to step 6 |
| D Shifting | YouTube `th_0633ade24f1828db`'s three stored off-label quotes are not shown. Every stored Shifting quote the judge found on-topic stays eligible | Pass / fail; on fail, stop and ask |

### 5.2 E14 — honest, distinct topics on unseen data (deciding; fresh datasets, per dataset, not pooled)

| Bar | Test | Pass |
|---|---|---|
| H1 | **Honest labels.** For every theme and topic shown with a ✓, the judge reads 8–12 random members plus the typical quotes | 0 shown with ✓ whose label its members do not support; 0 topics whose subject is a language or script |
| H2 | **Distinct topics** (E11's B1, unchanged) | The owner would sign off the topic list with **no override entry** |
| H3 | **Shifting evidence** | 100% of shown Shifting quotes on-label; every flag with set-aside quotes says so |
| H4 | **Set-aside honesty** | Counts shown in `run.json` and the UI. A spot-check of 30 random set-aside blocks finds ≥ 90% correctly set aside |
| H5 | Reported, not gated | Topic count; coverage (share of countable records in a shown topic); set-aside shares by reason; support verdicts and κ; merges proposed, accepted and vetoed; Gemini calls; build time |

General: E5 holds on each fresh dataset (≥ 80% VERIFIED after one retry, counted before C3).
`pytest`, `ruff`, `npm run build`, lint, vitest, the browser smoke and the ast-grep rules pass.
The review recomputes H4's counts and every scripted number.

### 5.3 Regression on the development copies (step 5; must hold before step 6)

- **E4:** the adversarial set still passes. `verify/` is unchanged by hash.
- **E2:** 8/8 planted topics. **E7:** the style corpus recovers 8/8.
- **E9:** cold/warm `themes.jsonl` hashes are identical on `steam_1145360_p019`.
- **E5:** ≥ 80% VERIFIED on each copy.
- **E12:** U1–U5 on the copies after the `unwrapped` stage. **E11:** T1–T4 recomputed and
  reported only.
- **`spotify_90d_p019`** (if built): the topic list goes to the owner beside the signed-off one,
  with every change listed.

## 6. Risks and open questions

**Decisions for the owner (batched).**

| Q | Decision | Recommendation |
|---|---|---|
| Q1 | Non-English text: (a) set aside before clustering, counted and shown; English-only analysis, stated in the UI; (b) as (a), plus Gemini translations used **only for embedding**, so Hindi "not working" joins its topic, with quotes still verbatim in the original (about 70 more calls per YouTube-size dataset); (c) a multilingual embedding model, which re-opens every threshold (E2, E7, E9, τ) | (a) now; (b) as a follow-up if coverage matters (YouTube sets aside about 13%); (c) deferred |
| Q2 | Label support check (Part C): Gemini judges each theme's 20 typical members; below the floor gives one relabel, then "label not supported" (greyed, no ✓, out of topics, `/ask`, `/ransom` and Unwrapped). It can only withhold a badge; S8 is unchanged. Alternative: a warning only, still in topics | Yes, as drafted |
| Q3 | Grouping: score B0–B3 and ship the frozen rule's pick, **including a model-judged merge step (B2)** if it is the only one that passes. It is applied the same way to every dataset, so it counts as a rule, not an override. Alternative: model-free only (B0 or B1), accepting a likely repeat fail | Yes |
| Q4 | Shifting quotes: (a) on-label filter with the set-aside count, keeping the flag even with no quotes; (b) also generate a verified "moving toward …" note for the new content; (c) hide Shifting whenever its quotes are off-label | (a) |
| Q5 | E14's judge: as for E11, an Opus judge fills the pack at your request, and you confirm or overturn the verdict. Alternative: you judge every cell | Opus judge, you confirm |
| Q6 | Fresh titles, named after step 5 and never built before: one Steam game under 50 reviews a day, one Steam game above 100 a day, and one Google Play app (`en`/`us`). At least one should be likely to carry non-English reviews and a large praise share, so the fixes are actually exercised. You name them; otherwise I pick by that rule, from public review counts only | Three titles; you name them, or I pick |
| Q7 | `spotify_90d`: build `spotify_90d_p019` (about 350 calls) to check the signed-off list under the new rules. If the selected rule reproduces R15's merge, retire R15 there; otherwise re-map R15 to the new theme IDs (a recorded owner decision). The demo dataset itself is replaced only with your approval | Build the copy; decide on R15 from its result |
| Q8 | Approve the SPEC-001 amendments in Part E and E14 as in §5.2 | Yes |

**Risks.**

| Risk | Kind | Effect | Handling |
|---|---|---|---|
| Setting aside non-English text under-counts real complaints (YouTube's Hindi "not working" reports) | coverage | Topic sizes shrink; an issue concentrated in one language could disappear | Counts by reason in the UI (H4); Q1 (b) as the follow-up; H5 reports coverage |
| The gate removes English reviews (slang, all-caps, short "gud app") | correctness | Lost evidence | Per-block, not per-record; ≤ 1% bar (§5.1); fixtures in step 4 |
| The support judge and merge adjudicator are models, not verifiers | trust | Wrong withholds or merges | The judge only withholds; merges need a VERIFIED relabel and pass C1; re-ask agreement reported; cached for E9; the owner judges fresh data (H1, H2) |
| The support judge flags a sound but broad theme, as the Shorts theme is broader than its label | coverage | A real theme disappears from topics | One relabel with feedback first; ≤ 1 false flag per development dataset; shown greyed, never hidden |
| B2 over-merges, for example "Gold Edition backlash" into "disappointment" | distinctness | Fails H2 the other way | Precision bar (§5.1); never across polarity; vetoes recorded |
| Selection overfits the three seen datasets | method | Passes on development, fails on fresh | Development bars sit below E14's; a protocol frozen before fresh pulls; nobody inspects fresh outputs before scoring; a fail is recorded |
| Fresh datasets lack the failure kinds | method | A vacuous pass | Q6 picks titles likely to exercise them; H5 reports the opportunities (set-aside counts, overall-opinion themes, Shifting flags) |
| Strict B1 fails again on one borderline merge | result | E14 fails | Recorded as a fail; borderline calls listed separately, as in E11. The bar is not softened after scoring |
| Rebuilds change theme IDs; R15 fails closed; E12/E13 artifacts go stale | coordination | Broken demo dataset | Development copies under new names; originals untouched; Q7 |
| Edits overlap PLAN-018's hub work (`run_pipeline.py`, `api.py`, `web/`) | coordination | Conflicts | Steps 4–5 wait for its commit; new modules first |
| Gemini quota across about 1,600 calls | cost | Multi-day runs | Every response cached; resumable; stop and ask before 2,000 |
| Changing the UI badge rule changes what "verified" means to a reader | product honesty | Confusion | S8's verdict is still shown; the greyed state says why; SPEC S8 states that only S8 grants |

## 7. Deferred follow-ups

- A multilingual embedding model (Q1 c), with every threshold re-validated.
- A model "moving toward" note for Shifting (Q4 b).
- A split adjudicator: B2 only merges. R15's podcast split, and MHW's World / Rise regroup, may
  still need a split rule.
- Retiring PLAN-012's per-dataset override mechanism, if E14 passes without it.

## 8. Definition of done

- [ ] Q1–Q8 answered; SPEC-001 amendments and E14 committed; the development protocol frozen
  with its hash.
- [ ] Development measurement and selection recorded (§5.1) before any code.
- [ ] Parts A–D implemented with tests; the §5.3 regressions pass on the development copies; the
  Opus review recorded.
- [ ] The confirmatory protocol and titles frozen and committed before any pull; fresh datasets
  built.
- [ ] E14 scored per dataset; the record, its Opus review and the owner's decision on any failed
  bar in `docs/records/`.

## 9. Execution log

| Date | Step | Result | Evidence |
|---|---|---|---|
| 2026-10-23 | Written | DRAFT for the owner's approval, after E11's B1 failed on all three datasets. Facts in §2 checked read-only against the stored runs of `steam_1145360`, `steam_2246340`, `gplay_com_google_android_youtube` and `spotify_90d`, the E11 run folder's retained label embeddings and the judge's notes, at `73f4418`. No code, data, build, pull or model call | this file |
