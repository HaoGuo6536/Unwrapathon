# Owner review: batched sign-offs for PLAN-016 and PLAN-017 (opened 2026-10-23)

Every scripted step of PLAN-016 (threshold generalization) and PLAN-017 (Unwrapped and the
ransom-note bot) is done, independently reviewed and committed. The items below are the only ones
that need Hao Guo's judgement. Status: **first batch answered 2026-10-23** (items 1, 4, 5, 8 and 9); **review packs judged by Claude at the owner's request, same day** (items 2, 3, 6 and 7). One decision is open: how to close Hades' U6 fail (below).

**How to answer.** For the two review packs, either fill in their blank columns, or reply in chat
with only the exceptions (for example "B1: merge X and Y; U6: quote 3 on Hades C2 is off-topic;
everything else OK"). For items 1, 4, 5, 8 and 9, a letter or "approve" is enough.

| # | Plan | Item | What to check or decide | Evidence | Recommendation |
|---|---|---|---|---|---|
| 1 | PLAN-016 | **YouTube fails E11's T4** | Monster Hunter Wilds passes T1–T4. YouTube passes T1–T3 but has 1 false blip out of 6 (16.7%) against the 10% bar; seeds 2–21 pooled give 3/120 (reported only). An independent recompute confirmed it: a chance high day just before a planted blip fired the EMA's two-day rule. Choose: **(a)** record E11 as failed on YouTube, keep the deployed EMA, and close PLAN-016; **(b)** as (a), plus a new plan to cut single-day false alarms, scored on fresh confirmatory data (no tuning on YouTube) | `2026-10-23-eval-e11-generalization.md` | (a). The plan forbids tuning on confirmatory data, and (b) can follow later if Emerging flags prove noisy in use |
| 2 | PLAN-016 | **B1 topic sign-off** (Hades, MHW, YouTube) | Per dataset, mark any topic that needs a merge or split. B1 passes only if you would sign off with no override entry. Two quotes per theme are the members closest to its centre. Two themes are marked because their quotes are not prose (Hades `th_e329a859d854af6b` is braille ASCII art) | `2026-10-23-owner-review-e11-b1.md` (1,297 lines) | — |
| 3 | PLAN-016 | **Purity spot-check** | 90 judgements (30 per dataset): did Gemini rightly keep or remove each review from its theme? | Same pack, Part C sections | — |
| 4 | PLAN-016 | **Deviation 4** | The Part A protocols (attempts 1–3) and E11's protocol were frozen and hash-checked locally before scoring, but committed only afterwards, because workers cannot commit. Independent reviews confirmed every freeze preceded scoring by file timestamps. This closes §8 box 1 by acknowledgement | PLAN-016 §9 | Acknowledge |
| 5 | PLAN-016 | **SPEC-001 S6.2 and E3 amendment** | The frozen selection rule picked A1, so the deployed temporal detector is the plain EMA (α = 0.12); the learned gate runs only for comparison. Already in SPEC-001 (`d66d39c`) | SPEC-001 S6.2, §7 History | Approve |
| 6 | PLAN-017 | **U6 and deck sign-off** (four datasets) | For each of 76 shown quotes: is it about its card's claim? The bar is at least 90% per dataset, plus a sign-off per deck. The step 1–2 review flagged two Hades quotes as at risk: C2's third (about combat) and C7's second (generic) | `2026-10-23-owner-review-e12-e13.md`, U6 section | — |
| 7 | PLAN-017 | **R3 faithfulness and humour** | For each of 31 VERIFIED notes: is the stitched note faithful, meaning it claims nothing its source reviews do not say (at least 80% per dataset)? Humour 1–3 is reported only. Full source reviews are in the run folder's context file | Same pack, R3 section | — |
| 8 | PLAN-017 | **U1 wording amendment** | U1 says the independent script reads "only `records.jsonl` and the raw files". It also has to read `themes.jsonl`, `groups.jsonl` and `labels.jsonl`, because topic membership lives there. With those, all 150 card numbers on four datasets match exactly, and a reviewer's oracle matched 200 values. SPEC-001's E12 has no such clause; only the plan does. This closes §8 box 4 | `2026-10-23-eval-e12-e13-unwrapped-ransom.md` | Approve |
| 9 | PLAN-017 | **Deviations 1–4 and the S10 note** | (1) The fragment verifier treats apostrophes, hyphens and combining marks inside words as part of the word, so "I can" cannot be cut from "can't". (2) `/ransom` adds `topic_ids`, the `lucky_dip` mode and row-aligned block spans; an empty first answer is never retried. (3) C8 is filled when the API starts, from the validated rehearsal cache, with a plain reason when withheld; SPEC-001 S10 says so. (4) Lucky dip takes four distinct sentences and skips checklist template lines | PLAN-017 §9 | Acknowledge |

**Not blocking.** Two items need nothing from you:
- Nearest-topic links in the ransom view render in a monospace font (cosmetic).
- YouTube's C8 note was PARTIAL, so that card stays withheld with its reason.

**After your answers:**
- **PLAN-016:** I record items 1–5 and tick §8 boxes 1, 4 and 5. PLAN-016 is then archived as COMPLETED, with E11 failed on YouTube if you choose (a).
- **PLAN-017:** I record items 6–9, amend U1, and tick §8 boxes 4 and 5. PLAN-017 is archived if U6 and R3 meet their bars; if not, the failed bar is recorded for your decision.

## Decisions, first batch (2026-10-23)

Hao Guo approved the recommendations in chat on 2026-10-23:

- **Item 1: (a).** E11 is recorded as failed on YouTube (T4: 1/6 false blips against the 10% bar). The deployed EMA is kept, and no setting changes. No follow-up plan is opened now.
- **Item 4: acknowledged.** Deviation 4's local, hash-checked freezes stand in for commits before scoring. PLAN-016 §8 box 1 closes.
- **Item 5: approved.** SPEC-001 S6.2 and E3 keep the plain EMA (α = 0.12) as the deployed detector.
- **Item 8: approved.** PLAN-017 §5 U1 now reads `records.jsonl`, the raw files named in `dataset.json`, and the membership files `themes.jsonl`, `groups.jsonl` and `labels.jsonl`. PLAN-017 §8 box 4 closes.
- **Item 9: acknowledged.** PLAN-017's Deviations 1–4 and the SPEC-001 S10 note on C8 stand.

Items 2, 3, 6 and 7 (the two review packs) are still open; the owner will answer them separately.

## Judgements, second batch (2026-10-23)

Hao Guo asked Claude to score the review packs. Two Opus agents (high effort) filled them; Claude
checked that only judgement cells changed, recounted every tally and re-read the flagged themes'
members. Each filled cell says "Judged by Claude (Opus) at the owner's request".

- **Item 2, B1: FAIL on all three datasets.** Hades needs 4 override entries, Monster Hunter
  Wilds 3, YouTube 3 merges plus one split no override can express. Language and junk clusters
  carry invented labels with VERIFIED badges on every dataset, and generic praise splits across
  several topics. PLAN-016 Part B says a B1 fail is recorded, not retuned: no override applied.
- **Item 3, purity: 26/30, 27/30, 27/30** agreement with Gemini (reported only).
- **Item 6, U6 and decks:** Spotify 21/21, Monster Hunter Wilds 22/22, YouTube 13/13, decks
  approved. **Hades 16/20 = 80%, below the 90% bar; deck not approved.**
- **Item 7, R3: 16/16, 14/14, 1/1 faithful, all pass.** Humour means 1.38, 1.36 and 2.

Details: the "Owner judgements" sections of `2026-10-23-eval-e11-generalization.md` and
`2026-10-23-eval-e12-e13-unwrapped-ransom.md`.

**Done as a result:** PLAN-016 has every §8 box ticked and is archived as COMPLETED, with E11
failed (YouTube T4; B1 on all three). PLAN-017 stays LIVE: §8 box 5 waits on the decision below.

**Open decision: Hades U6.** (a) Record E12 as failed on Hades and keep the deck; or (b,
recommended) fix the model-free quote choice first: rank card quotes by closeness to the topic's
verified citations rather than its centre, skip short generic sentences, and show whole
sentences on single-quote cards. Then rebuild the four decks, re-run U1–U5 by script and
re-judge the changed quotes.

## Decision, third batch (2026-10-23)

Hao Guo approved option (b) for Hades' U6 in chat: fix the model-free quote choice, rebuild the
four decks with the `unwrapped` stage alone, re-run U1–U5 by script and re-judge every changed
quote. PLAN-017 records it as step 8 and Deviation 5. In the same message the owner approved
PLAN-018's Q1–Q7 as written and left the live-build product to Claude.

## Outcome of option (b) (2026-10-23)

PLAN-017 step 8 (`e90f5ae`) changed four Hades quotes and nothing else. U1–U5 still pass on all
four datasets. The re-judge gives Hades 19/20 = 95% on-topic and approves its deck. PLAN-017 has
every §8 box ticked and is archived as COMPLETED. The U6 pass on Hades is recorded as Deviation 5
(the rule changed after scoring), not as a blind result.
