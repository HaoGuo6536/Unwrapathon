# Owner decisions for the remaining plans (2026-10-21)

Hao Guo made these decisions on 2026-10-21 through in-session questions, before the second
orchestration loop. They cover PLAN-006, PLAN-010, PLAN-012 and PLAN-013. The loop applies the
spec amendments as its first step; the plans already carry their own changes.

## Plans

| # | Decision | Effect |
|---|---|---|
| 1 | PLAN-012 (theme quality) and PLAN-013 (S6.4 gate training and FGDN-style drift memory) approved, DRAFT → LIVE | Both registered LIVE in `PLANNING/index.md`; the Opus plan-review findings were fixed in place before approval |
| 2 | PLAN-010 frontend: **React + TypeScript (Vite) and the Streamlit fallback**, both built now | Supersedes the earlier backend-only scope. `npm install` from the public npm registry is allowed. PLAN-010 changes 5, 9 and §8 amended |
| 3 | Frontend main view: **topic groups as the main list, themes inside** | PLAN-010 change 5 lists PLAN-012's topics (`GET /topics`) and opens member theme cards; falls back to `GET /themes` until PLAN-012 lands |
| 4 | PLAN-011 **kept as written** | Left untouched and outside the loop |
| 5 | Owner sign-offs are **batched** | The loop keeps working and puts every item that needs the owner's judgement on one review page, asking once. A plan waits only on its own sign-off. Items: PLAN-012's topic-group list and 30-annotation spot-check, PLAN-013's shifting themes, PLAN-010's card-state walkthrough and §2.1 steps |
| 6 | PLAN-013 Part C (real FGDN layer) **allowed from a separate checkout** | AGENTS.md gains the exception below (PLAN-013 change 10); `torch` goes into the runner's own environment only |

## Spec amendments (SPEC-001)

Each lands with a row in SPEC-001 §7 History.

| # | Section | Amendment |
|---|---|---|
| A1 | E3, S6.2 | **Scope and threshold aligned.** Recall and delay are measured on guard-eligible events (the events the `n ≥ 5` two-bucket guard can see); all-event recall is reported alongside. Emerging fires at `e ≥ 1` (2× baseline), matching the 2× event labels. Blip FPR ≤ 0.1 and "beats the EMA baseline" are unchanged. Implemented by PLAN-013 change 1 |
| A2 | E6 | **Informational.** The 60 s end-to-end figure becomes a reported timing, not a pass bar (the owner said slower is acceptable) |
| A3 | S5.2 | **Centred consolidation written in.** The shipped design: mean-centred embedding space, greedy centroid linkage with the every-founder guard (no chaining), τ_merge = τ_adopt = 0.6, noted as chosen after looking at the data (E2 record) |
| A4 | S3 | **Non-Latin near-duplicates.** Texts that are mostly non-Latin collapse only on exact duplicates, not on embedding near-duplicates, because the English-only embedder over-marks them (E1 record). Implemented by PLAN-012 change 3 |
| A5 | S10 | **`/ask` evidence pool.** Still verified-set only, but it adds the passing citations of the selected themes' child themes, and each evidence record's date goes into the prompt so time-window questions can be answered. Implemented by PLAN-010 change 11 |
| A6 | §5 | Close the open questions on the frontend (decision 2) and on running the FGDN layer (decision 6) |

## AGENTS.md exception (PLAN-013 change 10)

To be added as a bullet under "Read-only reference repository", worded as follows:

> - **One exception: PLAN-013 Part C** (approved by Hao Guo on 2026-10-21). A clean clone of
>   the reference repo, pinned at a recorded commit, may live at
>   `C:\Users\Hao Guo\Documents\CodingProjects\UT-DOM-fgdn-clone\`, and a runner at
>   `C:\Users\Hao Guo\Documents\CodingProjects\fgdn-runner\` may import `FGDNLayer` from that
>   clone, in its own virtual environment with `torch`. Both stay outside this repo. This repo
>   only writes `.npz` inputs for the runner and reads its `.npz` outputs. It never imports the
>   clone or the runner, never adds either to `sys.path` / `PYTHONPATH`, and never adds `torch`
>   to `pyproject.toml`. The original reference repo is still never edited.

SPEC-001 §3.5 already names S6.4 as the single exception, run from a separate checkout; A6
records that it is now switched on.

## Unchanged

- Gemini behind the provider switch, Spotify reviews as the primary dataset, live calls on the
  free tier with a quota check, commit per plan and archiving once §8 is fully ticked (all
  from the first loop's decisions).
- Never push; children never commit; secrets stay in `.env`.
