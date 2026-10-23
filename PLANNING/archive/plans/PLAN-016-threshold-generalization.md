---
id: PLAN-016
type: plan
title: Shipped thresholds hold on datasets they were not tuned on
status: COMPLETED
created: 2026-10-22
updated: 2026-10-23
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: owner request 2026-10-22 ("It's important that the system is generalizable")
evidence: docs/records/2026-10-23-eval-e11-generalization.md (MHW passes T1–T4, YouTube fails T4; B1 fails on all three; Opus review ACCEPT WITH CORRECTIONS)
archived: 2026-10-23
---

# PLAN-016 — Shipped thresholds hold on datasets they were not tuned on

> Status: COMPLETED 2026-10-23 and archived (LIVE from 2026-10-23, approved by Hao Guo, as written, with the two titles in Part D). **E11 fails:** Monster Hunter Wilds passes T1–T4 and YouTube fails T4 (1/6 false blips), recorded as failed by the owner; B1 fails on Hades, Monster Hunter Wilds and YouTube (judged by Claude at the owner's request). The deployed detector is the plain EMA (α = 0.12); nothing was retuned. Relates to [SPEC-001](../../specs/SPEC-001-attributable-theme-tracker.md) S5.2, S5.3, S5.4, S6 and E2, E3, E7. See [../index.md](../../index.md).

## 1. Objective

Every threshold the pipeline ships should work on a new dataset with no hand tuning. This plan
does three things:
- it fixes the one component that clearly does not generalize, the temporal gate;
- it measures the rest out of sample;
- it confirms both on **two new datasets** pulled after the protocol is frozen. Nobody inspects
  them before scoring, and no setting changes after the freeze.

**Rule for every fix:** no constant fitted to one dataset may enter the defaults. A per-dataset
value is allowed only if a frozen rule computes it from that dataset's own unlabelled data,
and the run records it, as `temporal/profile.py` already does.

## 2. Starting point

**How each threshold was set** (verified 2026-10-22):

| Threshold | How it was set | Evidence of generality |
|---|---|---|
| Temporal gate `w, b` (S6.2) | **One global artifact** for every dataset, `data/cache/gate/gate_params.json` (commit `7db9204`, generator v1). It was trained on generic synthetic series: K = 50, T = 120, about 590 records a day. PLAN-013's per-dataset profiled gate failed E3 and was never deployed | **Fails.** See the table below |
| Emerging guard n ≥ 5 on two buckets, e ≥ 1 | Fixed rules (owner decision A1), not fitted | It is an absolute count, so it scales with volume (table below) |
| Bucket size, 1 day for every source | Decided on Spotify volume (SPEC §5: a median of 409 a day) | Untested at low volume |
| Topic grouping τ_group = 0.53 (S5.3) | Chosen in-sample from 10,970 settings on `spotify_90d`, `spotify_6w`, `gplay_apps` and `steam_games`. The joint pass window is 0.5075–0.5571, and no held-out confirmation ran (`docs/records/2026-10-21-eval-e7-real-data.md`, review notes, attempt 2) | Unknown out of sample |
| Owner override (`themes/group_overrides.py`) | Per-dataset by design; only `spotify_90d` (R15) | None, by definition; a new dataset gets none |
| Consolidation τ = 0.6 centred (S5.2) | Post-hoc on the synthetic planted-topic test, after the pre-registered 1/√2 failed (E2 record) | Synthetic only |
| Purity pass, 25% candidate share (S5.4) | `[assumed]`; Gemini judges | Spot-checked on Spotify only (R22) |

**The temporal gate on every dataset that has a temporal run.** The stage's own FALLBACK
limits are memory frozen ≤ 50% of theme-buckets and out-of-range ≤ 5%.

| Dataset | Median records a day | Memory frozen (a > 0.99) | Out of training range | Theme-days with n ≥ 5 |
|---|---:|---:|---:|---:|
| `spotify_6w` | 384 | 45% | 9.1% | 69% |
| `spotify_90d` | 409 | 52% | 6.0% | 73% |
| `steam_1145360` (Hades) | 14 | 70% | **100%** | **0.3%** |

- The deployed gate trips its own range limit even on Spotify.
- On Hades:
  - Strength is 0 for most themes. "Addictive and Highly Replayable Gameplay" (102 records)
    never exceeds 4 × 10⁻⁷ in 92 days, although its daily share averages 7.4%.
  - With s ≈ 0, the emerging score reaches the hundreds. One topic takes the whole ranking
    (rank score 1.0; the next is 3 × 10⁻¹⁰⁹).
  - Emerging and Shifting (both need n ≥ 5) can almost never fire.
  - `run.json` lists the FALLBACKs, but the outputs are unchanged.
- Session `local_664bce3f` changed only how strength is *displayed*. Its edits to
  `report/api.py`, `scripts/streamlit_app.py` and `web/` are uncommitted. They must land before
  this plan touches those files.

**Topic list on Hades** (21 topics, 4 with more than one theme). This is a first look for the
owner, not a verdict. Several generic topics look like duplicates that 0.53 did not merge:
- "Praise for Hades as a Roguelike Masterpiece" (335 records), "One of the Best Games Ever"
  (42) and "High Praise Living Up to the Hype" (14);
- "Addictive and Highly Replayable Gameplay" (102) and "Addictive 'Just One More Run' Gameplay
  Loop" (15);
- "Praise for Vast Dialogue and Storytelling" (70) and "Rewarding Story and Return to Hades'
  House" (14).

This is the pattern the owner fixed by hand on Spotify (R15: the three appreciation themes
became one topic).

## 3. Changes

### Part A — the temporal gate at any volume (code change, selected by a frozen rule)

| # | Candidate | Detail |
|---|---|---|
| A0 | Current | The global legacy artifact. Baseline only; never selected |
| A1 | Plain EMA | w = 0, α = 0.12 (S6.2's stated baseline). Nothing learned, so it cannot leave its training range |
| A2 | Per-dataset profiled gate | At build time, `temporal/profile.fit_profile` on the dataset's own daily counts, then `scripts/train_gate.py --profile <json>` (train seed 1, held-out seed 2). The artifact and profile hash go in the run's `temporal.json` |
| A3 | Legacy gate with an EMA fallback | Use A0, but switch to A1 when the stage's own frozen (> 50%) or range (> 5%) check trips. Today those checks only log |

Each candidate runs with two bucket rules:
- **daily** (current);
- **adaptive**: the smallest of 1 or 7 days at which a theme at the dataset's median top-level
  share expects at least `emerging_min_n` (5) records per bucket. This is derived from the
  existing guard, not a new constant.

That gives 8 combinations.

**Bars**, on every dataset (T1–T3 are real data; T4 is synthetic):

| Bar | Test | Pass |
|---|---|---|
| T1 | Memory frozen (a > 0.99), share of top-level theme-buckets | ≤ 0.50 |
| T2 | Out of training range (any feature with absolute z above 4), share of theme-buckets; A1 has no range | ≤ 0.05 |
| T3 | Strength tracks share: Spearman ρ, over top-level themes, between latest strength and share over the last 28 days | ≥ 0.80 |
| T4 | Held-out synthetic series from the dataset's own profile: blip false-alarm rate, and E3's event F1 against the EMA baseline | FPR ≤ 0.10; F1 ≥ EMA's |

Reported, not deciding: E3's guard-eligible recall and delay; the share of theme-buckets that
can pass the Emerging guard; and the share of buckets with a defined Shifting centroid.

**Selection rule** (frozen before scoring; applied on the development datasets `spotify_6w`,
`spotify_90d` and `steam_1145360`):
1. Keep the combinations that pass T1–T4 on all three.
2. Prefer a learned one (A2, A3) only if its synthetic F1 beats A1's on every development
   profile; S6.2's gate must earn its place. Among those, take the highest pooled synthetic F1.
3. Otherwise take A1.
4. Prefer daily buckets over adaptive when both pass.
5. If nothing passes everywhere, take the combination with the most passes (ties go to the
   simpler one) and record that.

### Part B — grouping and consolidation, out of sample (measurement only)

| # | Measurement | Detail |
|---|---|---|
| B1 | Owner topic review | For Hades and each new dataset, the owner gets the topic list with member themes, sizes and two typical quotes per theme (memory: owner-judges-evidence-on-topic). The owner marks each needed merge or split. **Pass:** the owner would sign off with no override entry |
| B2 | Threshold sensitivity | Topic counts for τ_group from 0.49 to 0.57 in steps of 0.02, per dataset. Reported, not deciding |
| B3 | Consolidation | Theme count, noise share and the duplicate theme pairs the owner flags in B1. Reported |

On a B1 fail, this plan records it. A label-free grouping rule would be a separate plan; this
one retunes nothing.

### Part C — purity and Shifting on new data (reported)

The purity removal share and its 30-judgement spot-check go to the owner, as R22 did. Shifting
flags and their quotes are reported. Neither decides.

### Part D — two confirmatory datasets

- **Titles** (named by the owner at approval, 2026-10-23):
  - **Low volume:** *Monster Hunter Wilds* on Steam (app 2246340), English, 90 days. About 33
    reviews a day (500 newest over 15.2 days, 2026-10-23), or about 3,000 records.
  - **High volume:** *YouTube* on Google Play (`com.google.android.youtube`), `en` / `us`,
    **30 days**. About 1,500 reviews a day (1,000 newest over 15.7 hours), or about 46,000
    records, close to `spotify_90d`'s size. 90 days would be about 138,000 records and
    exceed the Gemini budget.
- **Band amended before the freeze:** "low volume" is a median under **50** records a day, not
  30. The owner's low-volume pick sits at about 33. That is still 12× below Spotify, and Hades
  (14 a day) covers the very low end as development data. Only timestamps and counts were
  read in the volume check; no review text was looked at.
- **How they run:** each is pulled and built with `scripts/build_dataset.py` (pull → build →
  label → purity → report) **after** the protocol and the Part A selection are frozen and
  committed.
- **What is scored:** T1–T4 and B1–B3, with no change to any setting.

## 4. Sequence

1. **Freeze the protocol.** In the run folder, with its SHA-256, before any new measurement:
   - Part A's candidates, bucket rule, bars and selection rule;
   - B1's review form;
   - the two titles and the call budget.

   It also proposes the SPEC-001 amendment that adds **E11, generalization to unseen
   datasets**, made of T1–T4 and B1, to §2.6. Commit both.
2. **Part A on development data** (worker, offline).
   - Score all 8 combinations on the three development datasets and their profiles.
   - Apply the selection rule.
   - Record the result before writing any code.
3. **Implement the selection** (worker; GitNexus impact check first). Likely touches:
   - `temporal/stage.py` (artifact per dataset or the EMA fallback);
   - `scripts/build_dataset.py` (profile and train at build time, if A2 wins);
   - bucket handling (if adaptive wins).

   Adaptive buckets reach the UI's day labels, so this step waits until session
   `local_664bce3f`'s edits are committed. Tests; rebuild the three development datasets and
   confirm the bars reproduce. Commit.
4. **Confirmatory builds** (orchestrator). Quota preflight; pull and build the two new
   datasets; cache every response. Nobody looks at their output before step 5.
5. **Score E11.** T1–T4 by script, then B1 by the owner (one batched review that also covers
   Hades), with B2, B3 and Part C reported.
6. **Record and review.** `docs/records/<date>-eval-e11-generalization.md`, then an Opus
   review. The verdict per dataset and per bar goes to the owner. A fail is recorded as a fail;
   no setting changes on confirmatory data.

**Budget:**
- Part A: at most 2 CPU hours.
- Gemini: at most 600 calls on the free tier for the two confirmatory builds. Estimated from
  past builds (`spotify_90d`: 38,628 records, 334 calls; Hades: 1,313 records, 87 calls), the
  plan expects about 380 for YouTube and about 100 for Monster Hunter Wilds. This may span two
  quota days. If the cap would be passed, stop and ask.
- Two public pulls.

**Who:** GPT 6 Astra (xhigh) for Part A's measurement and implementation. The orchestrator
runs pulls and live calls. Then an Opus review at high effort. The owner does B1 and the purity
spot-check.

## 5. Verification

- The protocol hash is committed before Part A scoring. The Part A selection is committed
  before the confirmatory pulls.
- The confirmatory datasets' `run.json` files record the same settings hash as the frozen
  selection.
- A0's numbers reproduce the table in §2 before any candidate is scored.
- `pytest`, `ruff` and `npm run build` pass after step 3. `gitnexus detect-changes -r
  Unwrapathon --scope all` runs before the code commit.
- The review recomputes T1–T4 from the stored outputs.

## 6. Risks and open questions

| Risk | Kind | Effect | Handling |
|---|---|---|---|
| EMA (A1) may win, retiring S6.2's learned gate | result | The "novelty budget" component goes unused | The selection rule makes the gate beat EMA to ship; the owner sees the comparison |
| T3 uses a 28-day share; Hades-size data is noisy | method | ρ is unstable with few records | Reported with its theme count; the low-volume confirmatory dataset tests it |
| Two confirmatory datasets is a small sample | method | One lucky pass | Volume is spread on purpose; per-dataset verdicts, not pooled |
| B1 is the owner's judgement | method | Not automatic | Same standard as E7's sign-off; the form is frozen first |
| Adaptive buckets change S6's semantics (Emerging is weekly on small data) | design | The UI says "today" when it means "this week" | The UI's bucket labels must follow the run's `bucket_seconds`; checked in step 3 |
| Overlap with the strength-display session | coordination | Edit conflicts | Step 3 waits for that session's commit |

## 7. Deferred follow-ups

- A label-free grouping rule (for example a per-dataset cut from the merge-similarity curve),
  only if B1 fails.
- Per-dataset owner overrides stay available as a manual tool, but they do not count as
  generalization.

## 8. Definition of done

- [x] The protocol and the E11 amendment are frozen and committed before Part A scoring.
- [x] Part A's selection is recorded and implemented, with tests passing and the development
  bars reproduced.
- [x] Both confirmatory datasets are built under the frozen settings and scored on T1–T4.
- [x] The owner's B1 review (Hades plus both new datasets) and the purity spot-check are
  recorded.
- [x] The record and its Opus review are in `docs/records/`, and the owner's decision on any
  failed bar is recorded.

## 9. Execution log

| Date | Step | Result | Evidence |
|---|---|---|---|
| 2026-10-22 | Written | DRAFT for the owner's approval, after the owner asked whether thresholds are fitted to datasets. Facts in §2 checked against `temporal.json`, `group_stats.json`, `run.json` and the E2 and E7 records | this file |
| 2026-10-23 | Approval | DRAFT → LIVE (Hao Guo), as written. Titles: Monster Hunter Wilds (Steam) and YouTube (Google Play). E11 added to SPEC-001 §2.6 | in-session |
| 2026-10-23 | Volume check (orchestrator) | Public review timestamps only: Monster Hunter Wilds about 33 English reviews a day; YouTube about 1,500 a day (`en`/`us`). The low-volume band was widened to under 50 a day, and YouTube's window set to 30 days, both before any freeze or measurement (Part D) | this file |
| 2026-10-23 | Part A, attempt 1 (Astra, xhigh) | **STOP before any candidate was scored.** Protocol frozen (`8ec6fa05…`). A0's daily numbers in §2 reproduced exactly on all three datasets. Then `temporal/profile.fit_profile` raised on Hades: no theme reaches the dispersion estimator's mean of 5 a day. The profiler itself does not handle low volume, which blocked T4 and A2 for every candidate | `unwrap2-p016a-astra-1`; `docs/records/2026-10-23-eval-e11-part-a-development.md` |
| 2026-10-23 | Deviation 1: profiler fix (orchestrator) | A prerequisite code change, not in §3. At Hades-like volume, dispersion is not identifiable: on synthetic series at 14 records a day, the estimator returned 0–1.4 for a true value of 0. Instead of failing or guessing, `fit_profile` now records dispersion 0 (Poisson) with `dispersion_estimated: false`. Estimated profiles hash exactly as before; Spotify profiles are unchanged. Attempt 2 also reports T4 at dispersion 0.5 for any unestimated profile, as a sensitivity check that cannot decide. Fast suite 1,438 passed | `b618119` |
| 2026-10-23 | Part A, attempt 2 (Astra, xhigh) | All 24 rows scored under a successor protocol (`d07d5e77…`); A0's sanity numbers and the Spotify profiles matched attempt 1 exactly. The frozen rule would pick A1 daily (11 of 12 bars; it fails `spotify_90d` T4 on 1 false blip of 5). **But the result was not accepted.** Post-score checks found a second defect: Hades's synthetic panels gave 22 of 29 themes a zero base rate, and `persistent_labels` counted 0 ≥ 2×0 as a spike, so 1,980 of 2,047 Hades labels were spurious | `unwrap2-p016a-astra-2`; record, "Attempt 2" |
| 2026-10-23 | Deviation 2: generator fix (orchestrator) | When a daily-median rank share is zero, `fit_profile` now uses each theme's pooled share over full days (`rank_statistic: pooled`), and a zero rate is never a spike. Hades panels: 0 zero-base themes and 213 labels. Dense profiles and labels are unchanged, and stored profiles keep their hashes. Fast suite 1,439 passed | `31adf6c` |
| 2026-10-23 | Deviation 3: T4 resolution (reported only) | One held-out panel has only about 5 blips, so T4's false-alarm rate moves in steps of 0.2. Attempt 3 also reports T4 pooled over held-out seeds 2–21. Seed 2 stays the deciding T4, and the bars and selection rule are unchanged. This was added after seeing attempt 2, so it cannot decide | this file |
| 2026-10-23 | Part A, attempt 3 (Astra, xhigh) | All 24 rows scored under successor protocol `b84086eb…`, which only adds keys to attempt 2's. A0's sanity numbers, the Spotify profiles, all Spotify rows and their output arrays equal attempt 2's exactly; all 128 synthetic panels have zero zero-base themes. **Nothing passes everywhere, so rule 5 selects A1 daily (plain EMA, α 0.12), 11 of 12 bars.** It fails `spotify_90d` T4 on 1 false blip of 5 (0.20 > 0.10). A3 daily also scores 11 but falls back to A1 on every dataset, so the simpler A1 wins. Its Hades T4 pass compares F1 0 with F1 0 | `unwrap2-p016a-astra-3`; record, "Attempt 3" |
| 2026-10-23 | Independent review (Opus, high) | **ACCEPT WITH CORRECTIONS.** T1–T4 recomputed from raw records and stored panels for all 24 rows without the worker's scripts: 0 mismatches, no verdict changes; the pooled seeds 2–21 table also reproduces. The selection holds under other readings of "most passes" and under pooled T4. Corrections are additions only: 9 of A1's 11 passes hold by construction; A1 daily never fires on Hades, where no theme-bucket is guard-eligible; Hades T3 margin is thin (0.817) | record, "Independent review" |
| 2026-10-23 | Deviation 4: protocol hashes not committed before scoring | §5 and §8 box 1 ask for the protocol hash to be committed before Part A scoring. Workers may not commit, and none of `8ec6fa05…`, `d07d5e77…` or `b84086eb…` was committed before its attempt scored; each was frozen and hashed in its run folder seconds before scoring, and every protocol only adds keys to the one before. The reviewer's independent recompute bounds the impact. `b84086eb…` is first committed here, which also commits the Part A selection before the confirmatory pulls (§5). §8 box 1 stays unticked until the owner acknowledges this | this file |
| 2026-10-23 | Step 3, implementation (Astra, xhigh) | A1 deployed as the default for theme and topic states (`detect_default`: `run_ema`, a = 0.88 exactly); the legacy gate only as a non-writing diagnostic; policy and `settings_sha256` in `temporal.json` and `run.json`; UI says "smoothed share (EMA)" and the frozen-memory note is gone. The worker stopped before the rebuild because `group2` runs the local embedding model, which the brief's "any model call" stop rule had not meant to cover | `unwrap2-p016-step3-astra-1` |
| 2026-10-23 | Step 3, review (Opus, high) and fixes (orchestrator) | **ACCEPT WITH CORRECTIONS**, all applied: `train_vector_gate.py`'s legacy check now loads the artifact explicitly; the policy records the bucket actually run (a non-daily run gets a FALLBACK and never claims A1/daily); a `policy: null` snapshot no longer crashes `group_states`; `run.json` copies `temporal.json`'s hash and flags a report run under other settings; the hash moved to `config.settings_sha256`, so `temporal/` no longer imports `report/`; the footer reads α from the run | `5687a22` |
| 2026-10-23 | Step 3, rebuild and reproduction (orchestrator) | `spotify_6w`, `spotify_90d` and `steam_1145360` rebuilt offline (`--from temporal --until temporal`, then `--from group2 --until report`; labels from cache, no network or LLM call). Against the pre-rebuild copies, only states, pins, gate and policy metadata and label-cache bookkeeping changed; labels, membership, themes and records are identical. The gate FALLBACKs disappeared and none were added. All three record `settings_sha256` `1a35c9c4…`. From the rebuilt files: states equal attempt 3's A1 arrays within 1e-13; T1 = 0, T3 0.935 / 0.908 / 0.817 and T4 equal attempt 3's A1 daily rows, `spotify_90d` still failing T4 (1 of 5). `/ask`'s cache serves 4 of 4. Fast suite 1,560 passed; web 87 passed; build clean. §8 box 2 ticked. PLAN-017's `unwrapped.json` and `fragments.json` are now stale, as expected | `reproduction-results-final.json` in the step-3 run folder |
| 2026-10-23 | Step 4, confirmatory builds (orchestrator) | Quota preflight passed; both built at `d66d39c` with `build_dataset.py` defaults (single pass, daily buckets), every Gemini response cached, and a watchdog on the call cap. **Monster Hunter Wilds** (`steam_2246340`, English, 90 days): 3,627 pulled, 2,664 records (961 too short), median 28 a day; 115 Gemini calls (two label passes 26 + 25, purity 61, topic labels 3). **YouTube** (`gplay_com_google_android_youtube`, en/us, 30 days): 53,330 pulled, about 1,780 a day as the volume check said, but 32,070 are under the 20-character floor, so 21,138 records, median 691 a day (still high volume, not the ~46,000 estimated); 223 Gemini calls. Total 339 of the 600-call cap, including the preflight. Both `run.json` files record `settings_sha256` `1a35c9c4…`, the frozen selection's (§5). Only counts, call totals and the settings hash were read; themes and labels stay unread until scoring | build logs in `~/.claude/delegations/unwrap2-p016-step4/` |
| 2026-10-23 | Step 5, E11 scoring (Astra, xhigh) | Protocol `c4c30344…` (successor of `b84086eb…`; every T1–T4 definition inherited unchanged, A1 daily only, no setting changed) frozen at 09:55:55Z, before the first confirmatory output was opened (09:56:19Z); like Deviation 4, its hash was not committed before scoring. Both `run.json` files carry `1a35c9c4…`. **Monster Hunter Wilds PASS:** T1 0/2,093, T2 not applicable to A1 (pass by the inherited rule), T3 ρ 0.883 (23 themes), T4 0/6 false blips with F1 0.1375 equal to EMA (11/0/138). **YouTube FAIL on T4:** T1 0/720, T3 ρ 0.950 (24 themes), T4 **1/6 = 16.7%** false blips against the 10% bar, F1 0.430 equal to EMA (26/4/65). Reported only: pooled seeds 2–21 give 1/120 and 3/120 false blips; Emerging fired 3 and 8 times, never on the latest day. B2 topic counts at τ_group 0.49–0.57: MHW 18–21, YouTube 19–22, Hades 17–24, with 0.53 reproducing the stored groups. B3: 23 and 24 top-level themes, about 50% block noise, 18 and 22 topics. Purity removed 10.4% (MHW), 12.3% (YouTube) and 8.3% (Hades). A logging-only crash after MHW was continued without rerunning it | `docs/records/2026-10-23-eval-e11-generalization.md`; `unwrap2-p016-e11-astra-1` |
| 2026-10-23 | Step 6, independent review (Opus, high) | **ACCEPT WITH CORRECTIONS**; no verdict changes. Every deciding number was recomputed with the reviewer's own code and matches, as do the pooled seeds, the dispersion sensitivity, B2, B3, purity and Shifting. YouTube's false alarm is a chance high count the day before a blip that fired the EMA's two-day rule, not a measurement error. All 192 owner-pack quotes and 96 set-aside ledgers check out. Wording corrections applied to the record (what `freeze.py` read; the finalization-time qualifier). The 33,302-line owner pack was condensed to 1,297 lines by GPT 6.1 Sol: ledgers left in the run folder by hash, CRLF note added, spot-check headings demoted with current labels shown, two non-prose quote sets marked. All quotes, judgements and Shifting quotes carry over (Sol's validation and an orchestrator check) | `unwrap2-p016-e11-astra-1/review/`; `unwrap2-p016-b1pack-sol-1` |
| 2026-10-23 | Waiting on the owner | B1 sign-off for Hades, MHW and YouTube, and the purity spot-check (`docs/records/2026-10-23-owner-review-e11-b1.md`); the decision on YouTube's failed T4, a fail on confirmatory data that this plan records and does not tune; acknowledgement of Deviation 4; and the SPEC-001 S6.2/E3 amendment. These go on the batched owner review page with PLAN-017's sign-offs | this file |
| 2026-10-23 | Owner decisions (Hao Guo) | **E11 is recorded as failed on YouTube** (option a): T4's 1/6 false blips stand, the deployed EMA is kept, and no setting changes; no follow-up plan for now. Monster Hunter Wilds passes T1–T4. Deviation 4 is acknowledged, closing §8 box 1 (hash-checked local freezes before scoring, committed afterwards). The SPEC-001 S6.2/E3 amendment is approved. With the record, its Opus review and this decision in place, §8 box 5 closes. §8 box 4 (B1 and the purity spot-check) waits for the owner's pack | `docs/records/2026-10-23-owner-review.md` |
| 2026-10-23 | B1 and purity judged (Claude, at the owner's request) | Hao Guo asked Claude to score the pack. An Opus judge (high) filled it after sampling 8–12 random members per theme beyond the pack's quotes; Claude checked that only blank cells changed and re-read three flagged themes. **B1 fails on all three datasets:** Hades needs 4 override entries, Monster Hunter Wilds 3, YouTube 3 merges plus a split no override can express. Common causes: language and junk clusters with invented labels and VERIFIED badges (`th_e329a859d854af6b`, `th_e6a017343aaa0866`, `th_88ec2314adb358ba`), and generic praise or "app not working" split across several topics. Purity agreement with Gemini: 26/30, 27/30, 27/30. As Part B says, the fail is recorded and nothing is retuned; no override applied. §8 box 4 closes, so every box is ticked and the plan is archived as COMPLETED. §7's label-free grouping rule is now a live candidate follow-up | `docs/records/2026-10-23-eval-e11-generalization.md` (Owner judgements), `docs/records/2026-10-23-owner-review-e11-b1.md`; `unwrap2-owner-judge-b1/judgements.json` (`fee0eba7…`) |
