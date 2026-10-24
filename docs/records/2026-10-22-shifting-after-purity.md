# Shifting themes after the purity pass (owner review item 4)

**Date:** 2026-10-22. **For:** Hao Guo, to judge item 4 on `docs/records/2026-10-21-owner-review.md`.

**What changed since the 2026-10-21 examples.** The owner decided two things:
- **Purer themes (R19, PLAN-012 change 20).** Gemini checked each theme's least typical quarter of reviews against its verified label, and the off-topic ones left the theme. A loosely attached review can no longer drag a small day's centre.
- **A tighter Shifting rule (R17, PLAN-013 change 14).** A day now counts only if at least half of its reviews individually agree with the day's move away from the theme's memory. Each review is judged with itself left out (rule `loo_support_n5_p2_s0.5`). Two qualifying days in a row are still needed, each with at least 5 reviews. The trained gate and its threshold are unchanged.

**Known limit, disclosed in the change 14 record.** This rule cannot flag a genuine new complaint carried by fewer than half of a day's reviews.

**How to read each theme.** **Earlier (typical)** shows the 3 member reviews closest to the average of the theme's reviews from at least 7 days before the readout date. **At the readout (new)** shows the quotes the readout picked: reviews near that day's centre and far from the theme's memory, from the theme's tighter three quarters only. A real shift means the new quotes say something the earlier ones don't. Same content reworded, or generic praise, means a false flag.

Quotes are verbatim, cut at 200 characters (…). They are selected mechanically, with no judgement applied. Script: the orchestrator's scratchpad `shifting_after_purity.py`. It reads `data/processed/` and the pre-purity backup `data/cache/prepurity-2026-10-22/`, and writes nothing else.

## Orchestrator reading (for the owner's judgement, not a decision)

- **One flag remains in each dataset, and it is the same theme and day:** "Best Music Streaming App" on 2026-10-13. Its new quotes ("Exceptional streaming and excellent song recommendations"; "the best app for streaming songs, and also u can download stats fm…") say what the earlier ones said, so it reads as **a false flag**: praise reworded.
- **The two flags judged real on 2026-10-21 no longer fire.**
  - **Anger at AI being forced** (`spotify_90d`, "Mixed Feedback on AI Features and DJ"). Its readout days still score p ≈ 0.91 at the gate, but the AI complaints were 3 of 7 reviews that day, fewer than half. The new rule cannot flag a shift carried by a minority, which is the change 14 record's disclosed limit.
  - **The podcast-playback breakage after an update** (`spotify_6w`, "Ads and Playback Issues During Podcast Listening"). Purity removed 59 of its 89 loosest members, and its latest gate score fell from 0.66 to 0.44, below the 0.5 threshold.
- **The false-flag share is down sharply:**
  - `spotify_90d`: 18.3% of theme-days flagged before, 0.9% now;
  - `spotify_6w`: 28.7% before, 3.9% now.

  But recall of the real cases is now 0 of 2. The rule was pre-registered on synthetic data; it was not tuned on these datasets, and it must not be tuned on them now.

## spotify_90d

Flagged theme-days: **9 of 1050** (0.9%) now, against 201 of 1100 (18.3%) before. Themes Shifting at their latest readout: **1** now, 5 before.

| Flagged before (2026-10-21) | Still Shifting now? |
|---|---|
| Mixed Feedback on AI Features and DJ (`th_308039fbb6f0fe0a`) | no |
| Best Music Streaming App (`th_e2234406960bd775`) | yes |
| Excessive Ads Between Songs (`th_5fa3b6be5604fc15`) | no |
| Excessive and Annoying Advertisements in App (`th_7c69c1a38619724c`) | no |
| Discontent with New Widget Update (`th_aee8b42572598c0c`) | no |

### Best Music Streaming App — Shifting as of 2026-10-13 (p = 0.99)

`th_e2234406960bd775`; 314 member blocks; 279 from at least 7 days earlier; 6 records on 2026-10-13. Earlier flags on buckets none.

**Earlier (typical):**
- (2026-07-24) "this is the best music streaming app"
- (2026-08-10) "best music streaming app ever"
- (2026-08-02) "best streaming music app ever"

**At the readout (new):** 4 of 6 passages that day are among the theme's least typical quarter and are not quoted.
- "Exceptional streaming and excellent song recommendations 👌👌👌"
- "this is the best app for streaming songs, and also u can download stats fm to check your stream count"

## spotify_6w

Flagged theme-days: **15 of 380** (3.9%) now, against 117 of 408 (28.7%) before. Themes Shifting at their latest readout: **1** now, 6 before.

| Flagged before (2026-10-21) | Still Shifting now? |
|---|---|
| Best Music Streaming App Feedback (`th_1158f69440b0e2e7`) | yes |
| Great App for Music and Podcasts (`th_87ff40743145d36a`) | no |
| Offline Listening and Downloading Feature Requests (`th_aea46a0e662653fc`) | no |
| Ads and Playback Issues During Podcast Listening (`th_9215ad48411a72c9`) | no |
| App Has Too Many Ads (`th_977db01bc90fc940`) | no |
| AI Music and Recommendation Dissatisfaction (`th_7bfca425c12527fc`) | no |

### Best Music Streaming App — Shifting as of 2026-10-13 (p = 1.00)

`th_1158f69440b0e2e7`; 130 member blocks; 99 from at least 7 days earlier; 5 records on 2026-10-13. Earlier flags on buckets 21.

**Earlier (typical):**
- (2026-09-10) "best music streaming app."
- (2026-10-05) "Best music streaming app I've used."
- (2026-10-02) "Best music streaming app out there in my opinion. Extensive library of music and podcasts is an understatement. When Google killed the old play music app and forced YouTube music on everyone, I wasn't…"

**At the readout (new):** 3 of 5 passages that day are among the theme's least typical quarter and are not quoted.
- "Exceptional streaming and excellent song recommendations 👌👌👌"
- "this is the best app for streaming songs, and also u can download stats fm to check your stream count"

