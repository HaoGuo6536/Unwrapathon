---
id: PLAN-023
type: plan
title: Reviews split by topic with fixed rules, compared by eye against length splitting
status: CANCELLED
created: 2026-10-24
updated: 2026-10-24
owner: Leifeng Chen
specs: [SPEC-001]
---

# PLAN-023 — Rule-based topic splitting

## 1. Authorization and outcome

Leifeng Chen, 2026-10-24: rules-only splitting is the chosen direction ("sure, lets do
that"), with outputs shown as case studies in the local website for a by-eye comparison.
For Hao Guo's review. Outcome: an opt-in `segmenter = "rules"` that cuts reviews at
high-precision topic cues in effectively no time, plus a Splits view and paired case-study
datasets to judge it. The default stays `"length"` until a by-eye check says otherwise.

## 2. Rules (all on normalised `content`)

Normalisation turns single line breaks into spaces, so only blank-line paragraph breaks
survive; list markers are matched inline.

- **Strong cues, always a cut:** a paragraph break; a `Pros:`/`Cons:`/`The good:`/
  `The bad:`/`Positives:`/`Negatives:`/`Edit:`/`Update:`/`TL;DR` header; a bullet or
  checklist glyph (☐ ☑ ☒ ✓ ✔ ✗ ✘ ❌ ✅ • ▪ ►); a sentence-initial transition ("My only
  complaint", "The only problem", "Other than that", "Apart from that", "Aside from
  that", "On the other hand", "That said", "Another issue").
- **Contrast cues, cut only if both sides keep 40+ characters:** "but" and "however".
- A part under 40 characters joins the next part (the last joins the previous), so
  headers stay with their content and tiny fragments never become blocks.
- Inside each part, today's 40–300-character packing still applies; blocks never cross a
  topic cut. Offsets stay exact, so verification and quoting are unchanged.

## 3. Case studies and comparison

- Datasets built twice from the same raw file, `length` and `rules`, for Baldur's Gate 3
  (newest 30 days) and Silksong (90 days), titled in the dataset picker.
- A Splits tab shows each review with length cuts and rule cuts marked, with the cue named,
  filtered to rule cuts, differences, or a fixed 100-review sample for counting wrong
  splits by eye (bar: under 5% of single-point reviews split, as E8 and PLAN-015 used).

## 4. Impact

GitNexus and ast-grep are not installed here, so callers were checked with grep.
`segment` is called by `ingest/stage.py` and `ingest/split_stage.py` (dormant two-pass);
the rules path is reached only with `segmenter = "rules"`. `Settings` gains one field, so
the settings pin in `tests/test_config.py` changes.

## 5. Risks

- False splits at "but"/"however" (PLAN-015's failure mode) and missed cue-less topic
  changes; English-only cue lists.
- Blocks change embeddings, clusters, labels and counts; thresholds were tuned on length
  blocks.

## 6. Completion

- [x] Rules, setting, CLI flag and tests.
- [x] Splits view and API.
- [x] Four case-study datasets built and shown.
- [ ] By-eye check of the 100-review sample (the owner's call: keep, tune or drop).

## 7. Execution log

2026-10-24: plan written and approved.

2026-10-24: `ingest/segment.py` gains `topic_cuts` and `segmenter = "rules"`; the length path
is the old code moved into `_length_ranges`, unchanged. `run_pipeline.py --segmenter`,
`ingest_stats.json` records the segmenter, `GET /splits?view=` (`report/splits.py`) and a
Splits tab with a by-eye tally. Case studies built live from identical raw files
(`bg3_length`/`bg3_rules`, Baldur's Gate 3, 1,477 reviews; `silksong_length`/
`silksong_rules`, Silksong, 2,993 reviews), all labels and topics VERIFIED. Baldur's Gate 3:
335 of 1,477 reviews (22.7%) get a rule cut; cues: paragraph 558, but 376, bullet 99,
however 18, transition 16, header 4; blocks 2,638 → 2,980. First samples already show
"but" splitting one point ("hardly a flawless game, but still one of the best RPGs").

2026-10-24: CANCELLED by Leifeng Chen, who judged that neither rule-based nor model splitting improves quality enough to adopt. Reverted on `day2-backend-branch`; the code stays on the `keyword-split` branch (`7412845`), and length splitting remains the only segmenter.
