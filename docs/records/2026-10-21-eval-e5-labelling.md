# E5 — LLM theme labels pass the verifier (2026-10-21)

- **Bar (SPEC-001 §2.6 E5):** on 20 strong top-level themes from real data, ≥ 80% of labels are
  `VERIFIED` after at most one retry.
- **Result: PASS.** 20 of 20 top-level themes (100%) were `VERIFIED` on the first attempt with
  both models tried. No retries, refusals or fallbacks. The 12 child themes were also all
  `VERIFIED`, so every theme in the run passed.
- **Commit:** `2365aad` (PLAN-008).
- **Dataset:** `spotify_90d` (Google Play reviews of Spotify, 90 days, 42,578 blocks). The
  themes are PLAN-005's final consolidation at centred τ = 0.6 (`149b029`): 20 top-level and
  12 child themes.
- **Commands:** `.venv/Scripts/python -m unwrapathon.label --dataset spotify_90d --limit 20`
  (default `gemini-3.8-flash`), then the same with `--model gemini-3.5-flash-lite
  --no-label-cache`. Both runs are live Gemini API calls on the free tier. `--limit 20` caps the
  top-level themes at 20 (all of them); children are labelled too.
- **Environment:** Python 3.13.7 (`.venv`), google-genai 2.32, Windows 11.

## Results

| Model | Top-level `VERIFIED` (E5) | All themes `VERIFIED` | Retries | API calls | Input / output tokens | Wall time |
|---|---|---|---|---|---|---|
| `gemini-3.8-flash` (default) | 20/20 (100%) | 32/32 | 0 | 32 | 90,038 / 11,373 | 41.7 s |
| `gemini-3.5-flash-lite` | 20/20 (100%) | 32/32 | 0 | 32 | 90,016 / 11,514 | 16.4 s |

- In the stored Flash labels, 23 themes have 4 citations and 9 have 3; quotes are 28–178
  characters long. Every citation is a verbatim quote from a member record. The verifier checked each one against `content_raw` without a model
  (PLAN-007).
- The thinking level was `low`, and both models reported 0 thinking tokens.
  `cache_read_input_tokens` was 0 on every call: Gemini reported no implicit cache hits for the
  shared system prompt.
- The live smoke test (`tests/test_label_live.py`, `RUN_LIVE_TESTS=1`) passed once in 9.85 s
  before E5.
- The response cache holds both runs. `--offline` replays the Flash labels with 0 API calls
  (32 cache hits in 0.86 s), and the pipeline runner uses this replay.

## Model choice

Both models clear the bar with no retries. Flash-Lite took 2.5× less wall time for the same
token counts. The default stays `gemini-3.8-flash`, which produced the labels in `run.json`.
Flash-Lite is the bulk option if labelling time matters at the event. Switching takes one flag
(`--model`) and needs no code change.

## What E5 does and does not show

- **It shows attribution:** every quoted sentence exists, character for character, in a record
  that belongs to the theme. A label cannot earn the badge with a paraphrased or invented quote.
- **It does not show that a headline represents its theme.** The verifier checks that quotes
  exist; it does not check that they support the headline. Two cases from this run:
  - **A mixed-language theme.** "User Frustration With Ads and Premium Prompts"
    (`th_9c51ea59a7f91e91`, 1,629 blocks) is mostly non-English (about 17% English-ish text):
    romanised Hindi, Malay/Indonesian and Portuguese. Its headline describes the ads/premium
    complaints among its quotes, not the theme as a whole. bge-small is an English-only model,
    so it groups these reviews by language rather than by topic.
  - **Overlapping themes.** Several top-level themes carry near-identical headlines: about six
    ads/premium variants and six praise variants. The overlap comes from the embedding (review
    length, framing such as "good but too many ads", spelling such as "adds"), not from
    labelling. Every headline is still accurate for its own theme.
- E5 cannot detect over-generalised headlines. A judge-facing demo should show the verifier's
  scope next to the badge: "quotes verified verbatim", not "summary verified".
