# Teacher comparison: free Nous Portal models and a Gemini re-run (2026-10-21)

**Context.** PLAN-012 change 18a, owner decision R7. The owner asked in-session to compare free Nous Portal models against the existing Gemini cuts.

**Diagnostic only.**
- The teacher set (`data/cache/aspects/teacher.jsonl`) and every splitter artifact are unchanged.
- Only TRAIN reviews of the frozen selection reached a prompt; the script asserts this, and TEST stays sealed.

## Method

- **Sample.** 100 accepted TRAIN reviews from the frozen teacher selection, seed 42: 50 from the random half and 50 from the detector half. Records come from the pre-rebuild `records.jsonl`, whose hash matches the frozen selection.
- **Prompt.** Each annotator got the Gemini teacher's own prompt: `ASPECT_SYSTEM_PROMPT`, `build_aspect_prompt` with 20 reviews per call, and the same verbatim-span check (`annotate_aspects.validate_batch`).
  - One retry with span-check feedback, as the teacher had.
  - An API error is resent without feedback.
  - Models that list structured outputs got the JSON schema.
  - Reasoning effort is "low" where a model accepts it, matching the teacher's `thinking_level=low`.
- **Transport.**
  - **Nous models:** through the local `hermes proxy start --provider nous`, which attaches the Portal credential, so the script never sees a key. Every call reported cost 0.
  - **Gemini re-run:** `gemini-3.8-flash`, 5 calls.
  - Every response is cached in `data/cache/teacher_compare/`.
- **Scoring.** E8's rule: a cut counts as a hit if it lands within one word of a teacher boundary, matched one-to-one (`ingest/split.boundary_counts`).
  - "vs Gemini" scores each annotator against the original teacher cuts. Pairwise F1 is symmetric.
  - κ is Cohen's kappa on whether a review has more than one point.
  - "vs majority" is leave-one-out: a boundary counts when most of the other voters cut within one word of it.
  - **Voters:** independent annotators that answered at least 75% of the sample. These are the Gemini teacher, LongCat 2.5, Beam and Solar. The Gemini re-run is a replicate, not a voter.
- **Reproduce from the cache:** `.venv/Scripts/python scripts/compare_teachers.py --sample 100 --gemini-rerun --cached-only` (makes no API call).
  - **Note (change 18b):** the harness now builds the leave-one-out majority from the three fixed voters only (Beam, LongCat 2.5, Solar). The "F1 vs majority" column below reproduces only with the change-18a harness (commit `9970caa`, e.g. `git show 9970caa:scripts/compare_teachers.py`); with the current harness, Beam's 0.758 becomes 0.639. The other columns are unchanged.

## Results

| Annotator | Valid / 100 | Points per review | Multi-point share | P vs Gemini | R vs Gemini | F1 vs Gemini | κ multi-point | F1 vs majority | Median s per call |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Gemini teacher (original) | 100 | 1.99 | 0.57 | — | — | — | — | 0.663 | — |
| **Gemini re-run** | 100 | 2.00 | 0.59 | 0.847 | 0.838 | **0.843** | **0.836** | 0.725 | 13 |
| Beam 1.0 501B | 99 | 2.30 | 0.62 | 0.618 | 0.784 | 0.691 | 0.521 | **0.758** | 6 |
| LongCat 2.5 Preview | 79 | 2.37 | 0.66 | 0.623 | 0.815 | 0.706 | 0.580 | 0.728 | 93 |
| Step 3.7 Flash | 39 | 1.82 | 0.56 | 0.781 | 0.658 | 0.714 | 0.583 | 0.746 | 88 |
| Laguna S 2.1 | 39 | 1.74 | 0.46 | 0.643 | 0.600 | 0.621 | 0.587 | 0.700 | 48 |
| Solar Mini 4 | 99 | 2.01 | 0.55 | 0.602 | 0.602 | 0.602 | 0.509 | 0.631 | 59 |
| Laguna XS 2.1 | 54 | 1.98 | 0.48 | 0.528 | 0.519 | 0.523 | 0.446 | 0.633 | 40 |
| Ornith 1.5 122B | 0 | — | — | — | — | — | — | — | — |
| LongCat 2.0 | not run | — | — | — | — | — | — | — | — |

### Failures
- **LongCat 2.0:** HTTP 404 on every request, so it is dropped from the defaults.
- **Ornith:** every request ended in HTTP 500 or 429, after 8–10 minutes each, and the run was stopped.
- **Step 3.7 Flash:** rate-limited (HTTP 429), so 61 reviews have no cached answer.
- **Invalid JSON:** LongCat 2.5 (21 reviews), Laguna S (61) and Laguna XS (40).
- **Span check:** Beam and Solar each failed it once.

### Pairwise boundary F1 (reviews both annotated)

|  | Gemini | Solar | Step | Beam | LongCat 2.5 | Laguna S | Laguna XS | Gemini re-run |
|---|---|---|---|---|---|---|---|---|
| Gemini | — | 0.60 | 0.71 | 0.69 | 0.71 | 0.62 | 0.52 | 0.84 |
| Solar | 0.60 | — | 0.61 | 0.70 | 0.61 | 0.61 | 0.63 | 0.63 |
| Step | 0.71 | 0.61 | — | 0.68 | 0.76 | 0.73 | 0.64 | 0.72 |
| Beam | 0.69 | 0.70 | 0.68 | — | 0.80 | 0.64 | 0.70 | 0.68 |
| LongCat 2.5 | 0.71 | 0.61 | 0.76 | 0.80 | — | 0.60 | 0.62 | 0.71 |
| Laguna S | 0.62 | 0.61 | 0.73 | 0.64 | 0.60 | — | 0.52 | 0.64 |
| Laguna XS | 0.52 | 0.63 | 0.64 | 0.70 | 0.62 | 0.52 | — | 0.48 |
| Gemini re-run | 0.84 | 0.63 | 0.72 | 0.68 | 0.71 | 0.64 | 0.48 | — |

## What it means

1. **Gemini is consistent with itself.** A fresh run agrees with the original cuts at F1 0.84 (κ 0.84 on whether a review has several points). The E8 student's 0.53 (change 16) is therefore not limited by Gemini's randomness. The gap is the student failing to reproduce Gemini's semantic choices: Gemini consistently cuts only about half of sentence ends (E8 record), on grounds the student's features do not capture.
2. **Gemini's definition of a point is its own.** Other strong models agree with it at only 0.60–0.71, and with each other at 0.52–0.80. The disagreement is mostly about granularity, not location. Beam and LongCat cut more finely (2.3–2.4 points per review against 2.0), find 78–82% of Gemini's cuts and add others. The current prompt ("separate points about different aspects") leaves granularity to the model.
3. **Gemini is not the most central annotator.** Against the leave-one-out majority, Beam (0.758) and LongCat 2.5 (0.728) sit closer to the consensus than the Gemini teacher (0.663).
4. **Usable free annotators.**
   - **Beam 1.0:** 99% valid, about 6 s per batch, the most central. The best second or third annotator.
   - **LongCat 2.5:** agrees well, but 21% invalid JSON and slow.
   - **Solar:** formats reliably but agrees least.
   - **Others:** Step is rate-limited; Laguna and Ornith are not usable as configured.

## Consequences for teacher v2 (change 18b)

- A revised guideline should state the granularity explicitly (when two sentences are one point and when a sentence holds two). Select it by agreement across independent annotators on TRAIN only, not by agreement with Gemini.
- A multi-annotator teacher (Gemini plus Beam, possibly LongCat 2.5) with a majority rule is now cheap: Nous calls cost 0. It would give the student a more model-independent target.
- **Limits:**
  - Agreement is not correctness: annotators can agree on a bad definition.
  - 100 reviews is a small sample.
  - Step, Laguna S and Laguna XS were scored on subsets.
