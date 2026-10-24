# Shifting quotes off-topic after the rebuild: diagnosis and fix

**Date:** 2026-10-21. **By:** Claude (orchestrator). **Trigger:** Hao Guo's review of
`docs/records/2026-10-21-shifting-examples.md`. The owner reported two problems: "you never have the lyrics" does not
match an ads theme, and the DJ feedback is less clear than before.

## What the owner saw

| Theme (spotify_90d) | Readout day | Quotes before the fix | What was off |
|---|---|---|---|
| Excessive Ads Between Songs (`th_5fa3b6be5604fc15`) | 2026-10-18 | "It plays music? There could be some improvements but its decent."; "Adds play more than music"; "you never have the lyrics because you suck" | Two of three quotes are not about ads |
| Mixed Feedback on AI Features and DJ (`th_308039fbb6f0fe0a`) | 2026-10-03 | "mus music no adds or djs how it should be Done"; "it's really good I love the dj"; "hi good afternoon … music from Dj funky …" | DJ-artist requests and praise, not AI DJ feedback. The first run's third quote was "Cons: AI anything that shouldn't be on here …" |

"Before" means the first readout, `unwrap2-p013a-review-2/proc/spotify_90d`, built before the R3/R6 round-0 rebuild.

## Diagnosis

The analysis was read-only. Round 0 and consolidation were replayed on the final folder, and the replay reproduced all 19 theme ids.

1. **The main cause is the quote rule.**
   - **How it ranks.** `_quotes` ranked the readout day's member blocks by `cos(v, c_t) − cos(v, m_{t−1})`: near today's theme centroid, far from the frozen model's memory.
   - **Why loose members win.** A readout day holds 5–9 reviews, so each one is 11–20% of `c_t`. A loosely attached review both moves `c_t` toward itself and sits far from memory, so it ranks itself first.
   - **Where the on-topic reviews land.** They resemble memory, so they rank last:
     - DJ theme: its three AI complaints ranked 5th–7th of 7.
     - Ads theme: the two clear ad complaints ranked 4th–5th of 6. The lyrics review ranked 3rd.
   - **A leave-one-out check.** Here a review cannot vote for itself. No review on the ads-theme day then agrees with the rest of the day's direction: every score is negative. The shift is an average of unrelated outliers, not a shared new topic.
2. **A secondary cause is changed borders, not lower purity.**
   - **Embeddings did not change.** The block ids and embeddings are the same as the first run (row cosine 1.000), so all the change comes from round 0 (owner decisions R3/R6).
   - **Overall purity barely moved.** The median cosine of members to their own centroid in the consolidation space was 0.551 before and 0.545 after. Adoption is small: 709 blocks, 2%.
   - **But a few themes moved locally:**
     - **Ads theme.** 188 of its 369 members were noise in the first run, including the lyrics review. That review is a weak round-0 member: cosine 0.31, against the theme's 25th percentile of 0.36 and median of 0.45. No lyrics theme exists, and the ads theme is still its nearest theme (next best 0.19).
     - **DJ theme.** 242 of its 261 members come from the first run's DJ theme. It also took in 19 reviews that were noise before. One of them, the "Dj funky" artist request, became a top quote.
3. **Not causes:** the embeddings, the adoption step and the labels' citations. Insight-card quotes are Gemini's verified citations and were on-topic throughout.

## Alternatives tried on the 11 final flags (both Spotify datasets)

| Quote rule | Lyrics quote | DJ quotes | Flags with something to quote | Verdict |
|---|---|---|---|---|
| Unchanged | quoted | DJ-artist requests | 11 / 11 | the problem |
| Nearest theme centroid must be the theme itself | still quoted (its nearest theme is the ads theme) | DJ-artist requests, unchanged | 11 / 11 | not enough |
| Leave-one-out score > 0 | gone | "Dj Funky", "no adds or djs" | 9 / 11 | keeps the DJ-artist requests |
| 25th-percentile floor and leave-one-out score > 0 | gone | none | 5 / 11 | leaves most flags with nothing to quote |
| **Members at or above the theme's 25th-percentile closeness to its centre** | gone | three AI complaints | 11 / 11 | **adopted** |

## Fix (code)

- **The quote floor** (`temporal/drift_readout.py`).
  - Quote candidates must be at or above the theme's 25th percentile of cosine to the theme centroid (`QUOTE_FLOOR_PERCENTILE`). The space is the one the themes were built in (`settings.consolidation_space`, corpus-centred).
  - Ranking, verification and the 3-quote cap are unchanged.
  - The frozen E10 model's outputs (delta, p, shifting, history, readout bucket) are unchanged.
  - The 25 is `[assumed]` and evaluation-informed: it was chosen after reading these 11 flags, not pre-registered.
- **Readout-day counts.** Each Shifting entry now carries `day_blocks` (that day's countable member blocks) and `loose_blocks` (those below the floor).
  - `ThemeDrift` has them as optional fields, so older runs still load.
  - The React and Streamlit "Why Shifting" panels say how many passages are among the theme's least typical quarter. When that is half or more of the day, they add: "Most of that day is loosely attached, so these quotes may not be what moved the flag."
  - When nothing can be quoted, the panel says so, instead of hiding the flag's explanation: "This may be new content attaching to the theme, or loose membership." It does not call the flag spurious.
  - The space is read from `themes_meta.json` (`consolidation_space`), falling back to the run's settings, so quotes use the space the themes were actually built in.
  - If the space cannot be built, the flags are kept: there are no quotes, the counts are null, and one FALLBACK is logged.
- **A known blind spot.** A real shift that is still under a quarter of a theme's whole-window membership is that theme's loosest quarter, so it gets no quotes. Such a minority is arguably an Emerging theme, not this theme shifting. The panel says when a flag has nothing to quote, without calling it spurious.

## Result on the final runs

The re-run was offline (`--from temporal --until report --no-split --offline`), with 0 API calls.
- Labels, groups and themes are byte-identical.
- The flag counts are unchanged:

  | Dataset | Shifting themes | Flagged theme-buckets |
  |---|---:|---:|
  | spotify_90d | 5 | 201 / 1100 |
  | spotify_6w | 6 | 117 / 408 |

- All 11 flags still have quotes.

Loose passages on each readout day:

| Dataset | Theme | Loose / day passages |
|---|---|---|
| spotify_90d | Mixed Feedback on AI Features and DJ | 4 / 7 |
| spotify_90d | Excessive Ads Between Songs | 2 / 6 |
| spotify_90d | Excessive and Annoying Advertisements in App | 3 / 9 |
| spotify_90d | Discontent with New Widget Update | 0 / 8 |
| spotify_90d | Best Music Streaming App | 4 / 6 |
| spotify_6w | Best Music Streaming App Feedback | 3 / 5 |
| spotify_6w | AI Music and Recommendation Dissatisfaction | 1 / 5 |
| spotify_6w | Great App for Music and Podcasts | 1 / 5 |
| spotify_6w | Ads and Playback Issues During Podcast Listening | 3 / 7 |
| spotify_6w | App Has Too Many Ads | 0 / 6 |
| spotify_6w | Offline Listening and Downloading Feature Requests | 1 / 7 |

- **The widget theme**, the one known real event, is quoted entirely from on-topic reviews, with 0 loose passages.
- **Where half or more of the day's passages are loose** (DJ, Best Music on both datasets), the flag most likely rests on loosely attached reviews.
- **`docs/records/2026-10-21-shifting-examples.md`** was regenerated. Each theme now shows its earlier typical quotes, the new readout quotes, the count of loose passages and the quotes before the fix.

## Review

The review was an Opus subagent at high effort, read-only. **Verdict: PASS with minors.**
- **Confirmed:**
  - the floor uses the same space and centroid definition as consolidation;
  - ties are kept;
  - the frozen model's outputs are untouched;
  - older runs still validate;
  - the 25th-percentile rule is a defensible, labelled `[assumed]` heuristic, and the alternatives fail for the reasons given.
- **Fixed after review:**
  1. A caution line when half or more of the day is loose.
  2. Wording: "least typical quarter" and "passages" throughout, and no "rests on loosely attached reviews" claim for unquoted flags.
  3. The space now comes from `themes_meta.json`.
  4. A failure to build the space keeps the flags.
  5. Tests for:
     - forwarding the space;
     - an older drift object without counts;
     - a `ThemeDrift` validator, which requires the counts paired and `loose_blocks ≤ day_blocks`.
  6. The `_quotes` parameter `centroid` is renamed `day_centroid`.
  7. The step 7 readout record points here.
- **Also fixed:** `test_runner_passes_options_and_reuses_window`. It failed at HEAD before this change: patching the shared `importlib.import_module` broke networkx's own import. It now patches only the runner's reference.
- **Checks after the fixes:**
  - The full pytest suite: 1330 passed, 1 skipped. It excludes the change 19 agent's new test file, which is still in progress.
  - ruff, vitest (73), `npm run build` and oxlint all pass.
  - Both offline re-runs reproduce identical drift entries.
- **GitNexus impact:**
  - `_quotes` and `build_readout` are HIGH: they are on the temporal stage path. Their callers are only `load_readout` → `temporal.stage.run_stage`, and the edit changes quotes only.
  - `load_readout` and `ThemeDrift` are LOW.

## Left open

- **Theme membership.** The ads theme stays loose: half of its members were noise before R3/R6. The lyrics review is still a member.
  - A purity pass would tighten every theme and need E2, a relabel, E7/E9 and step 7 again. An example pass: send members below a closeness floor back to noise.
  - That is a design change for the owner. PLAN-012 change 19 may rebuild the themes anyway.
- **Owner review item 4** (the Shifting sign-off) is still open, on the regenerated examples.
