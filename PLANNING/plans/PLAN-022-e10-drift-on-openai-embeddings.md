---
id: PLAN-022
type: plan
title: The Shifting readout works on OpenAI-embedded datasets
status: LIVE
created: 2026-10-24
updated: 2026-10-24
owner: Leifeng Chen
specs: [SPEC-001]
---

# PLAN-022 — E10 drift detector for OpenAI embeddings

## 1. Authorization and outcome

Leifeng Chen, 2026-10-24: "plan and implement. You have my approval." For Hao Guo's
review. Outcome: datasets embedded with OpenAI `text-embedding-3-small` (PLAN-021) get
a Shifting readout (SPEC-001 §S6.5) from a detector trained on that embedding space,
instead of drift withheld for every theme.

## 2. Problem

The E10 vector gate (`data/cache/drift/v2/vector_params.json`, pinned by
`drift_readout.MODEL_SHA256`) was trained on BGE encodings of the PLAN-005 template
bank. Both models output 384 dimensions, so nothing but the guard added in PLAN-021
stops BGE weights from scoring OpenAI vectors. The guard sets drift to null with a
FALLBACK for every non-BGE run.

## 3. Approach

Replicate E10 attempt 2 exactly on OpenAI encodings. The procedure is attempt 2's
pre-registration (`docs/records/2026-10-21-eval-e10-drift.md`); this plan changes only
the template bank's encoder, the directory and the held-out seeds. The full text,
saved before any encode or fit, is `data/cache/drift/openai_v1/preregistration.md`
and is copied in the record.

- **Generator:** `drift_synthetic.encoded_templates` takes the embedding model. The BGE
  metadata stays byte-identical, so the frozen v2 bank still validates.
- **Trainer:** `scripts/train_vector_gate.py --embed-model text-embedding-3-small`
  selects the directory, the pre-registration hash and the held-out seeds for that
  space. The default stays BGE/v2. `real` stays BGE-only.
- **Reader:** `drift_readout` picks the frozen detector by the run's recorded
  `model_used` and `encoding_scheme`: BGE → v2, unchanged, and OpenAI with
  `openai_v1_d384_cl100k_truncate8191` → openai_v1, pinned by its own SHA-256. Any
  other model fails closed, as before.
- **Deployment rule:** pinned in the reader only after validation GO and a held-out
  E10 PASS. On STOP or FAIL nothing is tuned or retried, and OpenAI runs keep drift
  withheld with a visible FALLBACK.

## 4. Impact

GitNexus and ast-grep are not installed on this machine, so callers were checked with
grep. `load_readout` is called by `temporal/stage.py` and tests. `encoded_templates`
is called by the trainer only. Trainer globals are patched by `tests/test_drift.py`;
module-level names are kept. `drift_synthetic.py` edits change the temporal-source
manifest, but v2's held-out seeds are already spent, so its score check never re-runs.

## 5. Validation

- Unit tests: the reader picks a detector per space, unknown spaces fail closed, the
  BGE bank metadata is unchanged, and the trainer selects per-space settings.
- Prepare, train and score on OpenAI, recording validation and held-out tables.
- An end-to-end temporal run on an OpenAI-embedded dataset shows a non-null readout.
- Full Python suite.

## 6. Risks and deviations

- `DriftRule(support_share=.5)` was selected on BGE (PLAN-013 change 14) and is reused,
  not re-selected.
- Synthetic PASS is not real-drift ground truth, the same caveat as for BGE.
- The BGE v2 detector file is not on this machine, so BGE drift can only be checked by
  tests here.

## 7. Completion

- [x] Code, tests and pre-registration in place.
- [x] OpenAI E10 run recorded in docs/records.
- [x] Reader pinned (only on PASS), SPEC-001 §S6.5 amended, suite green.

## 8. Execution log

2026-10-24: plan written and approved.

2026-10-24: pre-registration saved (SHA-256 `85b4e771…eabc`) before encoding. The
OpenAI bank was encoded, then 6 fits ran in 22.8 minutes. Validation GO: candidate 4,
F1 0.5577 vs EMA 0.5147, blip FPR 38/1040. Held-out seeds 9000–9063 were scored once:
E10 PASS, with F1 0.5577 vs EMA 0.5157, full recall 637/640 and blip FPR 15/640.
Partial-shift recall is 69/640, below BGE's 127/640: recorded as a limitation, not
tuned. `OPENAI_MODEL_SHA256` was pinned to `6a317c16…9800` after scoring. On the
OpenAI-embedded Silksong run the readout went from withheld to 7 themes with drift and
1 Shifting. Record: `docs/records/2026-10-24-eval-e10-openai.md`.

2026-10-24: at Leifeng Chen's request, `data/cache/drift/{v2,openai_v1}/vector_params.json`
are no longer gitignored, so every machine gets the detectors. They are the only tracked
cache files, marked `binary` in `.gitattributes` so `core.autocrlf` cannot change their
pinned bytes. A scratch-index checkout reproduced the OpenAI pin exactly.
