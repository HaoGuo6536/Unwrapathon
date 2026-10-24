# E11 generalization — PLAN-016 step 5

Date: 2026-10-23. Status: complete. Measurement, independent review, owner decisions and the B1 / purity judgements (scored by Claude at the owner's request) are recorded. No setting was changed.

## Result and scope

Monster Hunter Wilds passes the scripted T1–T4 bars. YouTube fails T4: one false alarm among six held-out blips is above the 10% limit. Its other bars pass. The reported-only multi-seed result does not replace this failure. E11 includes the owner's B1 sign-off, so Monster Hunter Wilds is not yet an overall E11 PASS; YouTube has a deciding failure regardless of the pending B1 decision. No retuning or owner override was applied. **Final, same day:** B1 fails on all three datasets (see "Owner judgements" at the end), so E11 fails on Monster Hunter Wilds on B1 and on YouTube on T4 and B1.

The only deciding evaluation here is the deployed A1 daily detector (plain EMA, α = 0.12, a = 0.88) on `steam_2246340` and `gplay_com_google_android_youtube`, separately. Hades (`steam_1145360`) is included in the owner pack and reported B2/B3/Part C comparisons, not rescored as a confirmatory temporal dataset. These are the existing step-4 builds, not new pulls or builds.

The only repository outputs of this task are this record and [the owner review pack](2026-10-23-owner-review-e11-b1.md). Repository code, settings, existing documents and data were not edited. No network, download, live LLM call, pipeline stage, git mutation or delegation was used. B2 used local CPU embedding inference with offline-only loading and no embedding-cache writes. The shared PLAN-017 work was left alone.

## Frozen evidence and provenance

RUN: `C:/Users/Hao Guo/.claude/delegations/unwrap2-p016-e11-astra-1/`.

- Frozen at: `2026-10-23T09:55:55.116150+00:00`, before semantic inspection of confirmatory outputs.
- Protocol: `protocol.json`; SHA-256 `c4c30344f43d0adfe2eb588cf5d72a3af59f7b528bf640397270371f6c9bbb3e`.
- Predecessor protocol: `unwrap2-p016a-astra-3/protocol.json`; verified SHA-256 `b84086eb532934b8eda48fca65f902fc8f77a2d3223d1d522ddc2d985d692d69`.
- Settings SHA-256: `1a35c9c46a9b89668b23cb6dc71dac0484700fa5914d3b14e90a2b1d14458762`; matches both confirmatory `run.json` / `temporal.json` snapshots and the deployed selection.
- Checkout HEAD at freeze: `ee2c5ee34ae56d6254c22d4fba6393b5c728c384`.
- `freeze.py` decoded each confirmatory `run.json` in memory only to read `settings_sha256`; nothing else from it was printed or saved before the freeze.

The protocol contains byte hashes of the processed inputs, including all seven required files per dataset (`records.jsonl`, `themes.jsonl`, `groups.jsonl`, `labels.jsonl`, `temporal.json`, `run.json`, `purity.json`), plus embedding/purity provenance, relevant source hashes, predecessor evidence hashes, the exact plan B1/B2/B3/Part C text and the owner's evidence rule. All T1–T4 definitions are inherited unchanged. The protocol and settings were checked before and after measurement and cross-checks. `protocol.sha256.json` pins the protocol; `artifact-manifest.json` records the final evidence and report hashes.

## Deciding T1–T4

All decisions use unrounded values. T1 and T3 use top-level themes; children are not extra independent observations. T2's inherited all-theme scope would include children, but A1 has no learned feature range.

| Dataset | T1: share with a > 0.99, ≤ 50% | T2: out-of-training-range share, ≤ 5% | T3: latest strength vs 28-day share, ρ ≥ 0.80 | T4: seed-2 blip FPR ≤ 10% and F1 ≥ EMA | Scripted result |
|---|---|---|---|---|---|
| Monster Hunter Wilds | 0 / 2,093 = 0%; PASS | N/A, no learned range; PASS by inherited rule | 0.8830564304438637; 23 themes; PASS | 0 / 6 = 0%; F1 0.137500 = EMA 0.137500; PASS | PASS |
| YouTube | 0 / 720 = 0%; PASS | N/A, no learned range; PASS by inherited rule | 0.9495652173913043; 24 themes; PASS | 1 / 6 = 16.666667%; F1 0.4297520661157025 = EMA; FAIL | FAIL |

A1's T1/T2 and the F1 comparison pass by construction; these are not independent evidence that useful changes are being detected. T2 is null, not an empirically measured zero. T4's FPR requirement is not automatic and fails for YouTube.

### Real-data denominators and independent T3 code path

| Dataset | Top-level / all themes | Daily buckets | Top-level / all theme-buckets | Countable records | Records in final 28-day window |
|---|---:|---:|---:|---:|---:|
| Monster Hunter Wilds | 23 / 26 | 91 | 2,093 / 2,366 | 2,657 | 770 |
| YouTube | 24 / 34 | 30 | 720 / 1,020 | 20,664 | 19,957 |

The share window is `latest_timestamp - 28*86400 < timestamp <= latest_timestamp`, over distinct countable records. Its denominator includes records with no theme. Theme membership counts are distinct record IDs, not blocks. Spearman uses average ranks for ties.

`crosscheck.py` independently reconstructs the full daily counts and window shares from `records.jsonl` + `themes.jsonl`, manually computes tied ranks, and reconstructs the EMA with scalar loops. Target shares, counts and flags match exactly; both the stored-strength and raw-EMA paths produce exactly the T3 values above. `crosscheck.json` records the equality assertions. This is a second worker code path, not the independent reviewer requested by step 6.

### T4 deciding panel counts

`fit_profile` was run read-only on each dataset's own daily counts. Seed 1 is unused because A1 learns nothing; seed 2 alone decides. The profile excludes partial boundary days, so its synthetic bucket count need not equal the real snapshot's count. E3's inherited “event F1” is the micro bucket F1 `2*tp/(2*tp+fp+fn)`, not a newly defined event-level F1.

| Dataset | Synthetic themes × daily buckets | Blips / false blips | Persistent events / timely detected / missed | Bucket tp / fp / fn | F1 / baseline F1 |
|---|---|---|---|---|---|
| Monster Hunter Wilds | 23 × 89 | 6 / 0 | 12 / 3 / 9 | 11 / 0 / 138 | 0.137500 / 0.137500 |
| YouTube | 24 × 28 | 6 / 1 | 12 / 7 / 5 | 26 / 4 / 65 | 0.4297520661157025 / same |

Profiles, injected event lists, counts, rates, labels and both detector/baseline flags are saved under `profiles/` and `panels/<dataset>/`. The raw labels agree with the persistent injection intervals; no panel has a zero-base theme. The separate worker reference EMA/event-metric implementation reproduces all saved metrics and flags across 41 panels (40 main panels and one dispersion sensitivity).

## Reported-only temporal measures

These do not alter T1–T4 or pool the two datasets together.

### Guard eligibility, recall and delay

| Dataset | Real guard-eligible theme-buckets | Emerging flag buckets / ever-flagged themes / latest-flagged themes | Seed-2 observed guard-eligible events detected / eligible | Mean / maximum timely delay, days |
|---|---|---|---|---|
| Monster Hunter Wilds | 49 / 2,093 = 2.341137% | 3 / 3 / 0 | 2 / 2 = 100% | 1 / 1 |
| YouTube | 493 / 720 = 68.472222% | 8 / 4 / 0 | 7 / 12 = 58.333333% | 0.857143 / 1 |

The real guard requires at least five countable theme records in each of two consecutive daily buckets, including the initially unqualified first bucket in the denominator. Low-volume MHW has very little opportunity to fire. A 2/2 conditional synthetic recall is not broad sensitivity: its all-event timely recall is 3/12 and its bucket recall is 11/149. YouTube's all-event timely recall is 7/12 and bucket recall is 26/91. Delay is conditional on a timely detection, never an imputed delay for misses. Expected-count-eligible seed-2 recall is also 2/2 for MHW and 7/12 for YouTube.

### Deviation 3: pooled seeds 2–21, reported only

Counts are summed across 20 held-out panels per dataset, never rates averaged. A1 and the EMA baseline remain identical.

| Dataset | False blips / blips; FPR | tp / fp / fn | F1 = EMA | All persistent events detected / total | Observed eligible detected / eligible | Conditional observed delay mean / max, days |
|---|---|---|---|---|---|---|
| Monster Hunter Wilds | 1 / 120; 0.833333% | 108 / 31 / 2,979 | 0.06695598264104154 | 27 / 240 | 26 / 34 | 0.923077 / 1 |
| YouTube | 3 / 120; 2.5% | 429 / 27 / 1,266 | 0.398884239888424 | 124 / 240 | 124 / 237 | 0.862903 / 1 |

The pooled YouTube FPR is below 10%, but cannot rescue its deciding seed-2 failure. Expected-count-eligible pooled recall is 17/37 for MHW and 124/240 for YouTube. Full metrics and denominators are retained in `temporal-results.json`.

### Deviation 1: unestimated-dispersion sensitivity, reported only

MHW's profile has median traffic 28/day, pooled rank shares and dispersion 0 with `dispersion_estimated=false`. Its unchanged deciding panel uses that profile. The inherited additional dispersion-0.5 seed-2 panel gives false blips 0/6, tp/fp/fn 12/9/137, F1 = baseline 0.1411764705882353, timely detection 2/12 overall and 2/2 observed-eligible, mean/max eligible delay 1/1 day. This is a panel sensitivity, not a setting change. YouTube's dispersion is estimated, so it does not receive that optional panel.

## B2: topic-count sensitivity, reported only

| Dataset | τ = 0.49 | 0.51 | 0.53, deployed | 0.55 | 0.57 |
|---|---:|---:|---:|---:|---:|
| Monster Hunter Wilds | 18 | 18 | 18 | 19 | 21 |
| YouTube | 19 | 20 | 22 | 22 | 22 |
| Hades, comparison | 17 | 18 | 21 | 23 | 24 |

The pure `group_themes` function is callable without writing. It was called with transient sweep arguments, not changed settings. The shipped rule uses corpus-centered, unit-normalized label-title and title-plus-summary embeddings, a 0.75/0.25 dual view, deterministic centroid agglomeration and its member-fit guard. Raw member-centroid cosine is not a substitute for this rule. The stored block embeddings provide the corpus mean; canonical label embeddings were obtained with local-only `BAAI/bge-small-en-v1.5`, `single_text_v1`, batch size 1, CPU, no cache writes. The 152 unique encoded texts and vectors are retained in RUN.

At τ = 0.53, full theme memberships and topic counts exactly reproduce stored `groups.jsonl` on all three datasets. A separate implementation over the saved vectors also reproduces all 15 sweep memberships. This is reproducibility evidence, not an owner grouping-quality judgement.

## B3: consolidation, reported only

Noise below means final blocks assigned to no top-level theme divided by all stored blocks. A separate countable-record measure avoids treating block noise and review coverage as interchangeable. Children are shown but not double-counted in root coverage.

| Dataset | Top-level / child / all themes | Topics | Noise blocks / all blocks; share | Unassigned countable records / all countable records |
|---|---|---:|---|---|
| Monster Hunter Wilds | 23 / 3 / 26 | 18 | 3,069 / 6,070; 50.5601% | 875 / 2,657 |
| YouTube | 24 / 10 / 34 | 22 | 11,553 / 23,457; 49.2518% | 9,598 / 20,664 |
| Hades | 29 / 7 / 36 | 21 | 1,103 / 2,235; 49.3512% | 564 / 1,308 |

Duplicate theme pairs: pending the owner, not assessed by this worker. All 96 current theme verdicts are stored `VERIFIED`; that badge checks evidence attribution, not owner acceptance of topic boundaries or of every member.

## Part C: purity and Shifting, reported only

### Purity

Removal is the unique set of blocks formerly assigned to a top-level theme but no longer assigned after purity, divided by the pre-purity assigned-block set. This differs from false membership judgements (a block can belong to several themes) and from the fraction of every stored block removed.

| Dataset | Removed / pre-purity assigned blocks | Removal share | Removal / all blocks | Spot-check |
|---|---|---:|---|---|
| Monster Hunter Wilds | 347 / 3,348 | 10.364397% | 347 / 6,070 | 15 false + 15 true |
| YouTube | 1,668 / 13,572 | 12.290009% | 1,668 / 23,457 | 15 false + 15 true |
| Hades | 102 / 1,234 | 8.265802% | 102 / 2,235 | 15 false + 15 true |

All three purity snapshots say `complete`. The existing 30-judgement files are copied byte-identically into RUN and verbatim into the owner pack with separate blank judgement columns. They are the stored model judgements, not human answers; the owner spot-check remains unfilled. Per-theme removed, affected, near-duplicate and unquoted record IDs are in the pack and `<dataset>.set-aside.json`.

### Shifting: distinguish centroid eligibility from a scored readout

| Dataset | Count-eligible defined centroids / all root theme-buckets | Scored drift buckets after burn-in and prior observation | Historical flagged buckets / scored buckets | Stored readout Shifting themes |
|---|---|---|---|---:|
| Monster Hunter Wilds | 109 / 2,093 | 83 / 2,093 | 8 / 83 = 9.638554% | 0 |
| YouTube | 568 / 720 | 307 / 720 | 14 / 307 = 4.560261% | 2 |
| Hades | 9 / 2,668 | 6 / 2,668 | 4 / 6 = 66.666667% | 2 |

The inherited reported-only defined-centroid share is the first numeric column. A pure centroid reconstruction confirms it equals `n >= 5` on these inputs. Scoring additionally requires the 14-day burn-in and a preceding defined observation; the scored counts match `temporal.json` exactly. No Shifting model was fitted or rerun.

Every historically flagged theme, bucket index and UTC date, each stored readout flag, and every stored quote appear in the owner pack. YouTube's stored Shifting readouts are “Shorts Autoplaying Upon Opening the App” and “Removal of Subscriptions Tab From Bottom Bar”; Hades's are “Praise for Hades as a Roguelike Masterpiece” and “Praise as an Outstanding Roguelike Game”. MHW has historical flags on two themes but no stored readout marked Shifting.

Stored Shifting quotes are copied as stored, separately from B1's two ≤200-character centroid-nearest quotes; they were not replaced with more flattering evidence. All 12 stored Shifting quotes are exact raw member-span substrings. Historical flags often have an empty `quotes` array: the snapshot only retains quotes for its Shifting readout day. No historical evidence was invented or regenerated. For Hades, a stored readout is the last defined theme day, not necessarily the dataset's final day. The very small Hades scored denominator is shown rather than hidden.

## Owner pack and pending decisions

[2026-10-23-owner-review-e11-b1.md](2026-10-23-owner-review-e11-b1.md) contains 61 topics, all 96 themes including children, 192 typical quotes, countable sizes and stored verdicts. Each quote is selected by descending cosine to its stored theme centroid, with one best member block per distinct countable record; ties use record/block IDs. It is an exact raw member-span prefix, no longer than 200 characters and cut at a whitespace boundary. No semantic filtering was applied. Per-theme set-aside counts distinguish the two-example display limit, noncountable near-duplicates, pre-purity removals and dissolved themes. After the independent review the pack was condensed from 33,302 to 1,297 lines (GPT 6.1 Sol, `unwrap2-p016-b1pack-sol-1`): the full ID ledgers stay in RUN as `<dataset>.set-aside.json`, cited by path and SHA-256, and the byte-exact original pack is kept as `owner-review-e11-b1.full.md` (`e2fc685d…`). A mechanical check confirmed all 61 topics, 96 themes, 192 quotes (record ID, block ID and text), 90 purity judgements and 12 Shifting quotes carried over, with every owner cell blank. A neutral line marks the quotes that are not prose (Hades `th_e329a859d854af6b`, both quotes; YouTube `th_88ec2314adb358ba`, quote 2). Topic/theme “merge / split / OK” cells, duplicate-pair fields and all owner purity judgements remain blank.

B1 passes only if the owner would sign off with no override entry. The owner must decide B1 and review the purity samples; a separate reviewer must recompute the record. This task does not complete those human gates or change PLAN-016's registry/status. YouTube's T4 failure is preserved for the owner's decision.

## Execution, CPU time and verification

Measured process CPU seconds (not wall time):

| Operation | CPU seconds |
|---|---:|
| Protocol/input freeze | 0.171875 |
| Successful temporal continuation, YouTube | 0.406250 |
| B1/B2/B3/Part C measurement, including local embeddings | 10.406250 |
| Second-path raw T3 / panel / grouping / quote checks | 1.046875 |
| Defined-centroid and scored-mask verification | 0.703125 |
| Recorded subtotal of those operations | 12.734375 |

This is not total task CPU. The first temporal process completed and saved MHW, then failed while printing because `json` had not been imported. Its CPU time was not exception-recorded and is unknown; imports, exploratory probes, failed checks, report rendering and Ruff are also excluded from this subtotal. B1/B2/B3/Part C measured wall time was 11.346374 seconds. No fabricated total is supplied.

The failed temporal output and completed MHW artifacts were preserved. Only the missing import and later style formatting were repaired; `continue_temporal.py` recorded the failed-log and retained-result hashes before scoring YouTube. MHW was not rerun or overwritten. `logging-failure-continuation.json`, `score-temporal.log` and `continue-temporal.log` preserve this history.

A supplementary drift-count probe initially assumed burn-in alone explained the scored mask; an assertion rejected that assumption. Source inspection established the additional prior-observation requirement. The first dedicated check then stopped on a missing `bucketise` settings argument, before saving results; the corrected check constructs the already-verified stored grid and passes. These were diagnostic implementation corrections, not protocol, detector or result changes. Initial Ruff style findings were fixed only in RUN scripts; logs retain failed and successful checks.

Verification artifacts: `crosscheck.json`, `shifting-defined-check.json`, `report-verification.json` (initial publication), `report-verification-final.json`, `ruff-final.log`, `execution-notes.json` and `artifact-manifest.json`. Ruff is scoped to RUN's Python scripts with cache writes disabled; no repository-wide tests or frontend build are required for these measurement-only records. The final report verification checks report coverage, verbatim samples/quotes, empty owner fields, unchanged frozen inputs and matching report hashes. The independent review is the last section.

The shared checkout advanced during this task. A stricter final directory-membership assertion stopped because `data/processed/steam_1145360/ransom_cache.json` and `ransom_rehearsals.jsonl` appeared after the freeze. As of finalization (03:23 local), no pinned file changed or disappeared on any dataset. At 03:26, PLAN-017 work rewrote Hades `pipeline_pass_timings.json` and `unwrapped.json`; neither is an input to B1–B3 or Part C. These unrelated additions were not created, consumed or inspected by this measurement; only their filenames were observed. `shared-checkout-observation.json` records the exact difference, and the failed finalization log is retained. Finalization permits only those observed extra paths while still requiring every frozen input hash and all report checks to match. The original publication is retained in RUN; this provenance-only report addition does not change any metric, verdict, protocol or owner-pack byte.

## Limitations and deviations

- All applicable deciding bars were computed. T2 is inapplicable by the inherited A1 rule; B1, duplicate-theme judgements and the purity spot-check are intentionally left to the owner.
- One deciding panel has only six blips, so a single false alarm exceeds the 10% bar. Multi-seed results are reported only. Small observed-eligible denominators also limit recall interpretation.
- MHW's low-volume dispersion is unestimated. Deviation 1's explicit Poisson profile and 0.5 sensitivity are retained; Deviation 2's positive pooled shares / nonzero-rate labels are retained. No new profiler or generator change was made.
- Deviation 3's seeds 2–21 pooling was added after development attempt 2 and remains non-deciding. No cross-dataset pooling occurs here.
- Existing Deviation 4 remains: the development protocols were hashed before scoring but not committed then. This step's local protocol and B1 form were frozen after the builds, before output inspection, as explicitly requested; no commit was made or claimed. This does not retroactively satisfy the plan's original pre-build B1-form / pre-score-commit requirement.
- The B2 sweep changes only pure-function measurement arguments, never stored settings. Local label embedding inference is not a live LLM call. No grouping-quality judgement was made by the worker.
- Historical Shifting quotes missing from the stored snapshot cannot be supplied under the read-only/no-stage constraints. The absent quotes are explicitly marked in the pack.
- The logging failure leaves initial MHW CPU time unknown. Exact failure evidence and successful continuation are preserved; no metric was discarded or tuned after inspection.
- A worker cross-check is not an independent review. Step 6's external review, the owner's B1 and purity decisions, and acknowledgement of outstanding deviations remain pending.

## Independent review

**Opus (high effort), 2026-10-23: ACCEPT WITH CORRECTIONS.** No verdict changes.

An independent Opus reviewer recomputed every deciding number from the stored data with its own code, using repository code only to build the inherited synthetic panels.
- **Pre-registration:** the protocol hash, its link to the Part A protocol, the inherited definitions, the settings hash and all confirmatory input hashes check out.
- **Monster Hunter Wilds passes:** T1 is 0/2,093, T3 is 0.883, and T4 has 0 false blips out of 6.
- **YouTube fails:** T1 is 0/720 and T3 is 0.950, but T4 has 1 false blip out of 6 (16.7%). The false alarm came from a chance high count the day before a blip, which fired the EMA's two-day rule; it is not a measurement error.
- **By construction:** T2 is not applicable to A1 under the inherited rule. T1, T2 and the F1-versus-EMA comparison pass by construction for A1.
- **Reported-only measures:** the pooled seeds 2–21, the dispersion sensitivity, B2 (including exact reproduction at 0.53), B3, purity and Shifting all reproduce exactly.
- **Owner pack:** all 192 quotes and all 96 set-aside ledgers check correct. Six Hades quotes show Windows line breaks as plain ones, and one Hades theme's two typical quotes are ASCII art. The owner columns are blank.

**Corrections applied:**
1. The note above that `freeze.py` read `run.json` only for its settings hash.
2. The finalization-time qualifier on "no pinned file changed".
3. In the owner pack, the CRLF note and the demoted spot-check headings with current labels.
4. The recommended condensation of the 33,000-line pack, 86% of it ID lists, before the owner signs off B1.

This record therefore differs from the run folder's `.final.md` and its manifest hash, which are the pre-review version. The reviewer's scripts and outputs are in `RUN/review/`: `recompute_e11.py`, `t4_detail.py`, `review_b.py`, `check_pack.py` and `check_ledgers.py`.

## Owner judgements (2026-10-23)

Hao Guo decided item 1 (YouTube's T4, option a) in chat and asked Claude to score the B1 pack and
the purity spot-check on the owner's behalf. An Opus agent (high effort) filled
`2026-10-23-owner-review-e11-b1.md`. It read PLAN-016 Parts B and C and the override format in
`themes/group_overrides.py`, and sampled 8–12 random members per theme from each dataset's
`run.json` and `records.jsonl`, beyond the pack's two quotes per theme. It held each dataset to
the Spotify R15 precedent: two separate generic-praise topics count as a needed merge. Claude
checked that only blank cells changed and rows were added to the duplicate-pair tables (every
original row survives), and re-read three of the flagged themes' members in `run.json`.
Judgements: `C:/Users/Hao Guo/.claude/delegations/unwrap2-owner-judge-b1/judgements.json`,
SHA-256 `fee0eba71699ed1d0c151332694231baed6db118ffb76cddf01b929101e8d723`.

| Dataset | B1 (sign-off with no override) | Override entries needed | Purity agreement with Gemini |
|---|---|---|---|
| Hades | **FAIL** | 4: split `th_e329a859d854af6b` (ASCII art, checkbox templates, mixed languages); merge the two "addictive / one more run" topics; merge four overall-praise topics; merge the two death-and-return topics | 26/30 |
| Monster Hunter Wilds | **FAIL** | 3: split `th_e6a017343aaa0866` ("Anticipation for Future Expansion DLC", in fact a catch-all of non-English reviews); merge the two general-enjoyment topics; regroup the World / Rise comparison themes with "Disappointment Relative to Previous Titles" | 27/30 |
| YouTube | **FAIL** | 3 merges (generic praise; four "app not working / not opening / update" topics plus `th_8c007010feaa3013`; the two GIF-comment topics) and one split no theme-level override can express: `th_88ec2314adb358ba` ("User Feedback and Issues in Bengali", 864 records) groups by script, not subject | 27/30 |

**What the fails have in common.**
1. **Language and junk clusters carry invented labels and VERIFIED badges** on all three
   datasets. S8 checks that quotes are verbatim and attributed, not that they support the label.
2. **Generic praise, and "the app doesn't work", split across several topics** on every dataset.
   This is the fragmentation PLAN-012 fixed on Spotify only with an owner override (R15), so it
   is systematic, not three one-off accidents.
3. YouTube's Shifting readout for `th_0633ade24f1828db` ("Shorts Autoplaying Upon Opening the
   App") cites three stored quotes about Shorts in Watch History and the Shorts seek bar, not
   autoplay on launch.

**Purity disagreements (10 of 90).** The clearest error is Hades sample 23, a negative "boring
and exhausting" review kept under a praise theme. Five of the ten are low-to-moderate
confidence; whether a review "belongs" to a language-bucket theme is hardly answerable.

**Borderline calls.** The Hades death/return merge and the Monster Hunter Wilds praise /
comparison regroup are moderate confidence. Several overlaps (difficulty design vs hard-but-fun,
combat feel vs build variety on Hades; meme praise vs general praise, combat vs weapon enjoyment
on Monster Hunter Wilds) were left as not required. None changes a verdict: each dataset fails
on at least one high-confidence entry (the junk or language theme).

**Consequence.** As PLAN-016 Part B says, the fail is recorded and nothing is retuned. No
override was applied; per-dataset overrides would not count as generalization. PLAN-016 §7's
deferred "label-free grouping rule, only if B1 fails" is now live as a candidate follow-up, with
the language-cluster problem added to it.
