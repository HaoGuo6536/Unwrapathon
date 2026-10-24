---
id: PLAN-024
type: plan
title: gpt-6-luna splits reviews by topic, compared by eye against rules and length
status: CANCELLED
created: 2026-10-24
updated: 2026-10-24
owner: Leifeng Chen
specs: [SPEC-001]
---

# PLAN-024 — Model topic splitting

## 1. Authorization and outcome

Leifeng Chen, 2026-10-24: "let's try gpt-6-luna instead of rule-based splitting (branch the
keywords split and do this on a new branch)". The keyword split stays on `keyword-split`
(PLAN-023); this work is on `llm-split`, built from it. For Hao Guo's review. Outcome: an
opt-in `segmenter = "llm"`, case studies beside the length and rule ones, and its cost in
build time.

## 2. Design

- **Who is asked:** reviews of at least 80 characters (both sides of a cut must keep the
  40-character minimum), 30 per call, all calls in one round (at most 64 in flight), at
  `reasoning: none` (`low` silently dropped a third of reviews in the 2026-10-24 probe).
- **What comes back:** per review, the first six words of each new point. Each anchor must
  occur exactly once, after the start, or it is ignored; parts under 40 characters merge as
  with the rules. Length packing then runs inside each part, so offsets stay exact.
- **Reliability:** reviews an answer leaves out are retried once; failed calls and offline
  misses keep length splitting for their reviews, with a visible FALLBACK and counts in
  `ingest_stats.json["model_split"]`.
- **Caching:** answers are stored as `data/cache/labels/split-<key>.json`, so the hub's
  answer cap counts them and offline rebuilds replay them.
- **Comparison:** ingest writes `topic_cuts.json`; the Splits view shows this dataset's
  blocks and the model's cuts against length cuts, with the same 100-review by-eye tally.

## 3. Impact

GitNexus and ast-grep are not installed here, so callers were checked with grep.
`segment` gains an optional `model_cuts` argument (callers: ingest stage and the dormant
two-pass split stage); `ingest.stage.run_stage` gains `offline`; `Settings` gains
`split_batch_size` and `split_reasoning_effort`.

## 4. Risks

- Over-splitting, as Gemini did in PLAN-015 (7.1% of single-point reviews), and silent
  omissions; answers vary between calls, so only the cache makes rebuilds reproducible.
- Up to ~330 calls at the hub's 10,000-review maximum, near its 400-answer cap.

## 5. Completion

- [x] Splitter, setting, CLI flag, Splits view and tests.
- [x] Case studies built and timed.
- [ ] By-eye check of the 100-review sample (the owner's call).

## 6. Execution log

2026-10-24: plan written and approved; branches `keyword-split` (at 7412845) and `llm-split`.

2026-10-24: `ingest/model_split.py`, `segmenter = "llm"`, `run_pipeline.py --segmenter llm`,
`topic_cuts.json`, Splits view generalised (`split_cuts`, `splitter`). Live case studies
from the same raw files as PLAN-023:

| Dataset | Model step | Calls | Reviews cut | Cuts | Unmatched anchors | Blocks | Topics |
|---|---:|---:|---:|---:|---:|---:|---:|
| `bg3_llm` (1,477 reviews) | 9.9 s | 27 | 313 of 803 sent | 818 | 7 | 2,887 (length 2,638, rules 2,980) | 19 (length 22, rules 16) |
| `silksong_llm` (2,993) | 16.5 s | 54 | 575 of 1,618 sent | 1,546 | 12 | 6,255 (length 5,885, rules 6,688) | 18 (length 15, rules 16) |

No review went unanswered and no call failed; every label and topic is VERIFIED. The first
sample already shows over-splitting of one-point praise (review 562ecd53, cut into 5).
Python suite 1,980 passed (3 known float pins); web 150 passed.

2026-10-24: CANCELLED by Leifeng Chen, who judged that neither rule-based nor model splitting improves quality enough to adopt. Reverted on `day2-backend-branch`; the code stays on the `llm-split` branch (`50848dd`), and length splitting remains the only segmenter.
