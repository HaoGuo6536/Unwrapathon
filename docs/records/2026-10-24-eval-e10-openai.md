# E10 drift detector on OpenAI embeddings (PLAN-022)

**Result: validation GO and held-out E10 PASS.** The vector gate trained on OpenAI
`text-embedding-3-small` encodings is pinned in `drift_readout.OPENAI_MODEL_SHA256` and now
serves the Shifting readout for runs embedded with that model. BGE runs keep using the v2
detector, unchanged.

- **Authority:** Leifeng Chen, 2026-10-24, "plan and implement. You have my approval."
  For Hao Guo's review.
- **Plan:** [`PLAN-022`](../../PLANNING/plans/PLAN-022-e10-drift-on-openai-embeddings.md).
- **Procedure:** E10 attempt 2 ([record](2026-10-21-eval-e10-drift.md)), replicated with
  five pre-registered differences.

## Why

PLAN-021 made OpenAI the default embedder. The only trained drift detector (E10
attempt 2, `data/cache/drift/v2`) was fitted on BGE vectors. Both models output 384
dimensions, so only a model-name guard kept BGE weights off OpenAI vectors, and every
OpenAI run had drift withheld (null, with a FALLBACK).

## Pre-registration

Saved to `data/cache/drift/openai_v1/preregistration.md` at 2026-10-24 04:24:05 (local),
before the bank was encoded (04:25:39) and before the first fit (04:26:58). SHA-256
`85b4e771dfcbed41bdfb840c47d1a07b64d2cb89d265707908735f70d833eabc`, which the trainer checks.
Verbatim:

```text
# PLAN-022 — E10 on OpenAI encodings: pre-registration

Authority: Leifeng Chen's approval of PLAN-022, 2026-10-24. Written before the OpenAI
template bank is encoded and before any fit or scoring in this directory. Preserve this
file verbatim; the trainer checks the SHA-256 of its bytes.

Procedure: E10 attempt 2's pre-registration (docs/records/2026-10-21-eval-e10-drift.md;
data/cache/drift/v2/preregistration.md, SHA-256
6b458783d0799ea9af69776dd9ff1612126734958c78c3530fdf36cd4e385bea) applies unchanged,
except for these five points.

1. Encoding. The same 1,600 PLAN-005 template texts (eight topics, five templates, forty
   device/time slots) are encoded once with OpenAI text-embedding-3-small at 384
   dimensions, encoding scheme openai_v1_d384_cl100k_truncate8191, through OpenAIEncoder.
   This one encode needs the network. No local fallback and no embedding-cache writes.
   The bank is frozen in template_encodings.npz and never re-encoded, so variation
   between API calls cannot reach any later step.
2. Directory. data/cache/drift/openai_v1. No writes to the v1 or v2 artifacts.
3. Seeds. Fresh held-out seeds 9000-9063 inclusive (64 panels); 8000-8063 are spent on
   BGE. Training seeds 1 and 200-207 and validation seeds 3-106 are reused: their panels
   are generated from this model's own bank, and nothing about this model has been fitted
   or tuned on them.
4. Real checks. The spotify_90d and spotify_6w real checks are BGE-embedded and out of
   scope. The scalar gate and its artifacts are untouched.
5. Deployment. Only after validation GO and a held-out E10 PASS does the drift readout
   load this detector, and only for runs whose embed_stats record text-embedding-3-small
   with the scheme above, pinned by the SHA-256 of this directory's vector_params.json.
   On a validation STOP or a held-out FAIL, nothing is tuned, refitted or retried, and
   OpenAI runs keep drift withheld with a visible fallback.

Unchanged from attempt 2: the generator and panels (K=50, T=64, D=384), pooled
centring, labels, hit window and Shifting rule; the rank-2 gate; exactly four vector
candidates and the EMA .88 and no-memory baselines with their optimiser settings; the
validation calibration grid and selection; the validation GO rule; the one-shot held-out
scoring with an exclusive receipt; and the held-out E10 bars. The real-data post-rule
DriftRule(support_share=.5) is reused and not re-selected.
```

## Code changes (made before `prepare`, so the frozen source manifest covers them)

- `temporal/drift_synthetic.py`: `encoded_templates(directory, model)`, defaulting to BGE.
  BGE's bank metadata is unchanged, so the v2 bank still validates. Adds
  `OPENAI_HELDOUT_SEEDS = 9000–9063`.
- `scripts/train_vector_gate.py`: `--embed-model` selects the directory, pre-registration
  hash and held-out seeds from `SPACES`. The default stays BGE/v2, and `real` is
  BGE-only.
- `temporal/drift_readout.py`: `detector_for(embed_stats)` maps BGE (or no recorded model)
  to v2 and `MODEL_SHA256`, and OpenAI with its scheme to openai_v1 and
  `OPENAI_MODEL_SHA256`. Anything else, or an OpenAI run without the scheme, fails
  closed. During the experiment the OpenAI pin was `None` (not deployed); it was set only
  after the held-out PASS, so the reader differs from the frozen manifest by that one
  constant.

## Run

`prepare`, `train` and `score` used `--embed-model text-embedding-3-small`.

- **Prepare:** 9 training panels, 104 validation panels, 1,040 validation blips.
  Template-text SHA-256 `404940b9…c70794` is the fixture's 1,600 texts.
- **Train:** 22.8 minutes for 6 fits, the four candidates then the two baselines.
- **Score:** 110 s.

Frozen and scored at HEAD `c6091199a20c78f237261ac00c504cff1533b536`.
- **Temporal-source manifest:** `62f79113e7963d0ee4d7041e2e3953c69ec39e97cdec8567acd23a7ed8444c3e`.
- **Trainer:** `b2d808d6bcaa815bda8f18c8843505a9f66c4e9f0cd426107c80b4aa2f1ad140`.

Both were identical at freeze and at scoring; the scorer checks them before claiming its
receipt. The scoped `git status` at freeze shows the uncommitted PLAN-022 edits to the
trainer, `drift_readout.py`, `drift_synthetic.py` and `tests/test_drift.py`.

### Candidates

| Candidate | U/V init scale | Gate L2 | Iterations | Converged | Validation F1 |
|---|---:|---:|---:|---|---:|
| 1 | 0.1 | 0.001 | 60 | yes | 0.536079521 |
| 2 | 0.1 | 0.0001 | 350 | no, iteration cap | 0.556401619 |
| 3 | 0.3 | 0.001 | 172 | yes | 0.537130415 |
| 4, selected | 0.3 | 0.0001 | 350 | no, iteration cap | 0.557686316 |

Candidate 4 was selected by validation bucket F1 only, as in attempt 2. The
iteration-capped fits are finite improving fits, eligible under the pre-registration,
not converged optima, and none was retried. Selected gate: max|U|=0.646421,
max|V|=1.463268, b in [2.0936, 2.7257], θ=0.121353, log k=2.919146.

### Validation (1,040 events of each kind; brackets are Wilson 95%)

| Method | θ | Full | Partial | Within | Blip FPR [Wilson95] | Control FPR | Bucket F1 |
|---|---:|---|---|---|---|---|---:|
| vector | 0.121352576 | 1038/1040 | 157/1040 | 506/1040 | 38/1040 [0.026735,0.049753] | 59/1040 | 0.557686316 |
| EMA .88 | 0.108735093 | 1038/1040 | 189/1040 | 526/1040 | 61/1040 [0.045931,0.074625] | 94/1040 | 0.514723783 |
| no memory | 2.010000000 | 0/1040 | 0/1040 | 0/1040 | 0/1040 [0,0.003680] | 0/1040 | 0 |

```text
VALIDATION STOP RULE {"checks": {"blip_fpr_le_0_06": true, "blip_wilson_upper_le_0_08": true, "f1_margin_ema_ge_0_01": true, "f1_margin_no_memory_ge_0_01": true, "full_recall_ge_0_85": true}, "decision": "GO", "passed": true}
```

### Held-out, seeds 9000–9063, scored once (640 events of each kind)

| Method | Full [Wilson95] | Partial [Wilson95] | Within [Wilson95] | Blip FPR [Wilson95] | Control FPR [Wilson95] | Bucket F1 | Mean/max delay |
|---|---|---|---|---|---|---:|---|
| vector | 637/640 [.986310,.998405] | 69/640 [.086082,.134223] | 324/640 [.467594,.544831] | 15/640 [.014254,.038308] | 46/640 [.054316,.094543] | 0.557715339 | 0.767961 / 2 |
| EMA .88 | 637/640 [.986310,.998405] | 90/640 [.115831,.169707] | 337/640 [.487837,.564971] | 31/640 [.034331,.067932] | 68/640 [.084681,.132518] | 0.515692412 | 0.746241 / 2 |
| no memory | 0/640 | 0/640 | 0/640 | 0/640 | 0/640 | 0 | no hits |

```text
E10 PASS {"blip_fpr_le_0_1": true, "f1_beats_both": true, "full_recall_ge_0_8": true, "hits_in_window": true, "partial_recall_reported": true}
```

Vector bucket counts: TP=6054, FP=3541, FN=6061. Its F1 exceeds the EMA baseline by
0.042023 absolute.

## Compared with BGE (attempt 2)

| Held-out | BGE vector | OpenAI vector |
|---|---:|---:|
| Full timely recall | 638/640 | 637/640 |
| Partial timely recall | 127/640 | **69/640** |
| Within-topic recall | 293/640 | 324/640 |
| Blip FPR | 17/640 | 15/640 |
| Control FPR | 45/640 | 46/640 |
| Bucket F1 | 0.552134 | 0.557715 |
| F1 margin over EMA | 0.049227 | 0.042023 |

## Limitations

- **Partial shifts are caught less often.** Partial-shift recall (30% mixtures) is
  0.108, against BGE's 0.198 and this model's own EMA at 0.141. Those shifts are
  detected less often on OpenAI vectors.
- **Same caveats as BGE.** The fits are iteration-capped, the text templates are
  shared, the Wilson intervals are descriptive, and a synthetic PASS is not real-drift
  ground truth.
- **Post-rule not re-selected.** `DriftRule(support_share=.5)` was selected on BGE
  (PLAN-013 change 14) and is reused here.
- **No real-data checks.** No BGE-style spotify replay was run.

## End-to-end check

I copied the OpenAI-embedded Silksong run (2,993 reviews, daily buckets, from the
PLAN-021 review) into a scratch data directory with this `vector_params.json`, and
re-ran `run_pipeline.py --from temporal --until temporal --no-split --offline`:

- **Before:** `meta.drift.model_sha256` was null and drift was withheld.
- **After:** `model_sha256` = `6a317c16…`; 7 of 33 themes have a readout and 1 is
  Shifting (bucket 56, p=0.927). Child themes and themes without enough five-record days
  have none, as with BGE.

## Artifacts (`data/cache/drift/openai_v1/`; only `vector_params.json` is tracked)

| Artifact | SHA-256 |
|---|---|
| preregistration.md | 85b4e771dfcbed41bdfb840c47d1a07b64d2cb89d265707908735f70d833eabc |
| template_encodings.npz | 8d86320c452322c0a06e7767c08d930bd7161025eb7c98a208b73b36a6a5dc92 |
| development.npz | f5fb9cad5e01e36ed75c32cb1998ca7aee0ed330350d560b8478d18c1216bf9e |
| vector_params.json (pinned, 7.0 MB) | 6a317c160fd68691878f1188bc2b0603bb957e0b2125c2353af54ff4ece89800 |
| heldout.started.json | 2c732e9c683da4969b2f4138398705fd48ea852a413240ef191d0b0477ee89e5 |
| heldout.json | 573a71dc8302c90eda16fbdcbeaeeb2fefb67d4ce40e4ced6e5e419acb29c50f |
| drift_benchmark.npz | 69cc80f630ba309f9de914d0dd62ef738a3e6998a2efc7ca9ce5a9941f16aeca |
| exports.json | 38beb48896c693e8a16511917cba25ab01d4d79a631f072fcc1f44b7bdf6800c |

The full stdout is in `prepare_stdout.txt`, `train_stdout.txt` and `heldout_stdout.txt`
in the same directory. Those files and the large `.npz` archives stay gitignored and live
only on the training machine. `vector_params.json` is tracked in git so every machine
gets the OpenAI readout. It is marked `binary` in `.gitattributes`, because
`core.autocrlf` would otherwise turn its trailing newline into CRLF on checkout and break
the SHA-256 pin. A round trip through a scratch index, checked out with
`core.autocrlf=true`, reproduced the pinned hash exactly.

## Verification

- **Drift and temporal tests:** 181 passed; the one failure is the known 1-ulp panel
  pin in `test_drift_rule.py`.
- **New tests:** per-space detector choice, the undeployed and pinned OpenAI detector,
  the trainer's space selection, and template-bank model provenance.
- **Full suite** (before the one-constant pin): 1,952 passed, 8 skipped, and the 3 known
  float-pin failures (`test_drift_rule` panel pin, `test_knn` chunk 37 ×2).
- **Lint:** ruff is clean on all changed files.
