# PLAN-013 Part C — real FGDN comparison (2026-10-21)

## Verdict and execution status

Part C's descriptive acceptance criterion is met: the comparison table exists.
Both FGDN rows FAIL the E10 bars. The validation-calibrated novelty has held-out
bucket F1 0.107272 versus Part B vector 0.552134 and EMA 0.502906; it beats only
the no-memory no-alarm endpoint. The runner's original p readout has F1 0.247955,
with higher partial recall than Part B but unacceptable blip FPR 0.468750.
This fixed 40-step FGDN experiment is not evidence for replacing Part B or EMA.

Important process qualification: the scoring command exited 1 AFTER successfully
writing `fgdn/heldout.json` and `fgdn/real.json` and printing all results. Its final
provenance guard detected a concurrent HEAD change only. No hashed input or
scoring source changed. The exclusive receipt and failure stdout are preserved;
there was no regeneration, rescoring, refit, threshold change or receipt retry.
A subsequent saved-count audit passed. This is NOT recorded as an exit-0 scoring
command, nor is the HEAD guard silently relaxed.

## Provenance

- Freeze HEAD: `6cb1ca6aba543780c14b2fda00315edd24d40ce4` (main).
- At final command failure, HEAD was
  `c9b5bcc5e8ae16a84f923312ea036adb68cd62e8` (another agent's PLAN-012 change 6).
- Saved-count audit HEAD: `108593c4959c15cfc34ac10de7ac84719ef04a52`
  (another agent's PLAN-012 log update). This task made no commits.
- Clone commit reported by the supplied log:
  `3f286a35efc2f678367994f84a00bdce1676558e`.
- Runner environment: Python 3.13.7, CPU torch 2.14.1+cpu, NumPy 2.5.4,
  one numerical thread, deterministic algorithms, RNG seed 91, no workers.
- Actual layer: hidden_dim 384, one head, matrix/memory dimension 16, serial
  recurrence, decay_bias_init 2.0, epsilon 1e-6, read_norm_const 1.0.
- All layer projections and sigmoid readout trained jointly through the public
  read/write interface, full-sequence BPTT including burn-in writes. Independent
  per-theme matrix state, read before write; invalid observations carry state.
- Fixed final epoch after 40 Adam steps, learning rate .003, gradient norm clip
  5, no regularisation; log_k bounded [-6,6]. Objective:
  .5*mean(BCE_positive)+.5*mean(BCE_negative), TRAIN only, nine panels.
  Training population: 1,671 positive and 20,607 negative defined buckets.
  Balanced BCE 1.1398468762636185 → 0.6127889752388.
- Frozen training readout: k=3.8438565731048584, theta=0.5511525869369507.
  The comparison module pins these documented constants and the score hash;
  it never opens the runner log, external source or any external code path.
- Supplied runner source hash:
  `04a106865ae665ef050d2d70980fee8cfe00a6baacb32813ad2cd005ff4784c6`.
- Runner requirements hash:
  `d8659d8d6324538868604e1a447dff298823a1c453fb11e31c9a36cf959c0e80`.

All paths in the following tables are relative to `data/cache/drift/v2/`, unless
stated otherwise. Hashes refer to exact bytes. The three copied inputs were read
only. The runner provenance above was read from the copied log, not independently
re-executed or checked against any external repository in this task.

| Input | SHA-256 |
|---|---|
| fgdn/fgdn_scores.npz | 5244f6f1e704cdceab011437bd77effdc01c8f08def1c27ba16662f2fa486c38 |
| fgdn/fgdn_scores.json | 1a29c8613134077e0fd759737c952c6bdb49c6809c212b4e8f8e1cbb6f8f5377 |
| fgdn/runner_README.md | 2c1e39d3d52d7c659fd5c305aa9ab8371614bb2add9b97d3b4256409a24d7370 |
| exports.json | 171e8d7ef9352ef478e9fd001d0d3d54934fd95ecbfd7d54d421f9200d07b4f0 |
| development.json | 844d0962af18c6f9a794da556c75e2928dfa2464090eee5683eac09442f56971 |
| development.npz | ae61ca8c8ce68c44f6a95df95b85da78dc6928ff2dfdfee21079e0e47df015e5 |
| template_encodings.npz | 47534f7a7542a88e8b9387b2e2f3ffb3dc30c3aad9d2090bcdc61e046507700d |
| drift_benchmark.npz | 1bcea7667da408245a098ad8a9644fd8a54657b5f5fab8593d7d88af52487dac |
| centroid_series.npz | 7b6a7206c892dde4d3956008a035faefd216fca3cbdb52a858058684a044eb37 |
| vector_params.json | 3359e2e42724101914c386610445f1a3bc3a17c6911462858fb88d4fab2aaeaf |
| heldout.json (Part B, never rescored) | cb9e2ca36daed72a50987b963bc4e4c31c58ea6a9a27572a1f506f53bca65eaf |

| Output | SHA-256 |
|---|---|
| fgdn/preregistration.md | c82d9fece8785489488e8b8cd2f5af65e539464497880764621b22d93c6197db |
| fgdn/calibration.json | 261c6d13150af843d69f3e7cf7d46863274c960cbc0dd94913a2ba818830f5e7 |
| fgdn/heldout.started.json | 7e7e4d26738b15af5201e3ab89c4fa6d40579b442d8a0bf2ea3ee2501275173b |
| fgdn/heldout.json | 0c9c4c39c19c605d0d1555707b9dc7e36549511aa858c2b39902770c56a58b4f |
| fgdn/real.json | b74e7a1e6ff4d954e5cfa3b52af0467de919bcd37a0d2f57d02e610ca6abfda0 |
| fgdn/calibration_stdout.txt | 62d1a1ec5fcef5425b3baf0b0676112e7d5007f18b90a11e40e156f8b0e6f0ff |
| fgdn/heldout_stdout.txt (including final guard failure) | f60f405ea2060a1f45b7fbcebde864bbcac3db509528fd39906b9f958bbe8ee5 |
| fgdn/audit.json | 6645449b72937977a164053365b307043542d421c52d504f5f62f21134ef33e3 |
| src/unwrapathon/temporal/fgdn_compare.py (repo-relative) | eb5a49931ad9efcb9c830a130046bbbc20ca6cc86ece4dd7cf0e0ec6d5db001d |
| tests/test_fgdn_compare.py (repo-relative) | 8d7c559e23470a04ec9f63eab69d31122f06facf5e8592366fcbc7254295a3b5 |

The receipt and calibration contain the exact-byte hashes of drift_synthetic.py,
vector_gate.py, centroids.py, train.py and the topic fixture. These match at audit.
Git history confirms neither intervening commit changed these dependencies or
any benchmark artifact. Concurrent stage.py/report/group/frontend work was not
edited by this task; those call paths are not executed by this module.

## Pre-registration (verbatim)

The following standalone file was saved and its SHA-256 printed before the first
calibration. The module checks that hash. It remains unchanged.

```text
# PLAN-013 Part C change 12 — pre-registration

Saved before any comparison calibration or held-out label regeneration/scoring.
This is a descriptive comparison, not another Part B fit or deployment decision.
Only v2 inputs are used; attempt-1 exports and seeds are not used.

## Fixed scores and readout

Input fgdn_scores.npz SHA-256:
5244f6f1e704cdceab011437bd77effdc01c8f08def1c27ba16662f2fa486c38.
The layer has already been trained outside this repository. No training, model
loads, embedding generation or external source imports occur in this comparison.
The supplied training log fixes k=3.8438565731048584 and trained theta=
0.5511525869369507. These constants are used only to reproduce the calibration
grid's training-fitted-theta candidate and positive monotone sigmoid. The module
reads score arrays only from the supplied NPZ, plus this repo's v2 artifacts;
it does not load the training log or any external code.

Primary row: FGDN novelty nu=1-cos(read(c_t),c_t), calibrated on VALIDATION.
Secondary row: the runner's own frozen p, threshold p>=0.5, without calibration,
reported explicitly as a diagnostic if its predictions differ. It is not a
second validation-selected model. No choice between rows on held-out outcomes.

## Validation threshold selection (attempt 2's exact rule)

Validation seeds 3–106 inclusive (104 panels), labels and event timing from
v2/development.npz. No held-out scores enter calibration. Call the existing
calibrate function on validation_nu, with the fixed trained theta and k above.
Grid: union of 0,.005,...,2, 401 equally spaced quantiles of all finite validation
nu, training-fitted theta, and 2.01 (no-alarm endpoint). Keep k fixed.
Among candidates with full timely recall>=.85, blip FPR<=.06 and Wilson95 upper
blip FPR<=.08, maximise pooled bucket F1, tie by higher theta. If none are
feasible, select the FPR-safe candidate maximising full recall, then F1, then
higher theta; report margin failure without weakening any bar. If no FPR-safe
candidate exists, stop with an error. Save the entire grid and selected row,
input/source/pre-registration hashes before held-out scoring. Reuse the frozen
calibration, never recalibrate on a scoring invocation.

The Part B validation GO rule governed choosing/deploying its vector candidate.
Here the owner requests a descriptive Part C table even for a weak FGDN model:
a diagnostic calibration fallback does not block this authorised one-shot
comparison. It never counts as a validation PASS or a deployment recommendation.

## Defined buckets, labels and metrics

Use the existing Shifting rule: two consecutive defined observations qualifying
at nu>=theta (equivalently recalibrated p>=.5), or runner p>=.5 for its diagnostic
row. Undefined/NaN buckets never flag and carry the previous defined observation's
qualification across gaps. First 14 calendar buckets warm memory only, never flag.
Require the supplied finite masks to match this repo's defined and n>=5 masks
post burn-in; validate score shapes, ordered seeds and timestamps against the v2
exports manifest and benchmark before scoring. Reject schema-v1 benchmark inputs.

Use make_panel unchanged with the existing template_encodings.npz and seeds
8000–8063 inclusive (64 panels, K=50,T=64,D=384). Claim NEW exclusive-create
fgdn/heldout.started.json before any regeneration/scoring; preserve it even on
failure and refuse a second scoring. Regenerate one panel at a time, verify its
exported counts/masks/centroids/identity, score both pre-fixed rows exactly once.
Never re-score vector/EMA/no-memory: read their saved v2/heldout.json summaries.

Use existing metric_counts and pooled: full/partial/within timely event recall,
hit window [midpoint,midpoint+2], blip FPR on [blip,blip+2] including return
leakage, control-series FPR, post-burn-in bucket precision/recall/F1 (undefined
positives remain misses), missed events and conditional mean/max delays. Pool
sufficient counts, not panel means. Wilson 95% intervals on event recalls/FPR
and bucket precision/recall; no Wilson interval on F1. Intervals are descriptive:
shared templates and correlated buckets do not support independence claims.

E10 bars applied separately to each FGDN row: full timely recall>=.8; partial
recall reported; blip FPR<=.1; hits within window (delay certification also
requires full recall>=.8); bucket F1 strictly greater than BOTH saved EMA and
no-memory baselines. Also report comparison with saved Part B vector F1.
Control FPR and within-topic recall are reported, not additional pass bars.
Part C acceptance is the existence of the comparison table, not an E10 PASS.

## Real series (descriptive only)

Use v2 top-level spotify_90d and spotify_6w exports, fixed whole-window theme
memberships. Report flags / defined post-burn-in theme-buckets and Shifting
themes at the latest calendar bucket for both FGDN rows. Also report flags /
ALL defined theme-buckets (including burn-in in the denominator) to make the
E10 review's vector shares .203 and .308 auditable. Compute vector real-series
figures using frozen v2/vector_params.json only, not synthetic held-out panels.
No threshold is calibrated on real data; synthetic thresholds are NOT real-data
thresholds and these figures are not drift accuracy or grounds for deployment.

## Provenance and caveats

Record HEAD; exact-byte source/input/output/pre-registration hashes; the supplied
log's clone commit 3f286a35efc2f678367994f84a00bdce1676558e, environment and
40-step training details. Preserve all three copied inputs. No writes outside
the authorised new module, toy tests, Part C record and new fgdn cache files.
Shared templates measure temporal rather than unseen-topic generalisation.
The runner's fixed 40 Adam steps are not a converged or budget-matched Part B
search; public read-before-write semantics and zero-vector conventions differ.
No post-held-out tuning, retries or attempt-1 data use.
```

## Validation calibration and freeze

Command (exit 0):
`HF_HUB_OFFLINE=1 .venv/Scripts/python -m unwrapathon.temporal.fgdn_compare --calibrate-only`

804 unique grid candidates. No candidate met all recall/FPR margins. The exact
pre-registered FPR-safe fallback selected theta=.99; the full grid is preserved
in `fgdn/calibration.json`. Fixed k is training-fitted, not refitted here.

| Row | Threshold | Full recall | Partial | Within | Blip FPR [Wilson95] | Control FPR | Bucket F1 |
|---|---:|---:|---:|---:|---|---:|---:|
| calibrated nu | .99 | 309/1040 | 31/1040 | 33/1040 | 62/1040 [.046781,.075691] | 0/1040 | .102113618 |
| original p diagnostic | .5 | 926/1040 | 278/1040 | 86/1040 | 481/1040 [.432391,.492885] | 73/1040 | .245765924 |

Calibration frozen at 2026-10-21T13:26:52.658410+00:00. Held-out receipt was
claimed at 2026-10-21T13:27:05.446302+00:00, before regeneration and scoring.
Validation scores had shape (104,50,64); held-out scores had shape (64,50,64).
Ordered seeds, timestamps, manifest shapes and finite masks matched the actual
v2 export. Each generated held-out panel's c, n, N, defined, seed and timestamps
was checked for exact equality (including NaNs) against its exported panel.
No baseline model was run on these regenerated panels.

## Held-out comparison

Entries are timely event hits / events, with Wilson 95% intervals. F1 has no
Wilson interval. FGDN (p) is the original training readout, NOT recalibrated p;
recalibrated p would be redundant with the primary nu row.

| Method | Full recall | Partial | Within | Blip FPR | Control FPR | Bucket F1 |
|---|---|---|---|---|---|---|
| FGDN (nu) | 185/640 [0.255282,0.325360] | 34/640 [0.038263,0.073319] | 28/640 [0.030440,0.062504] | 33/640 [0.036948,0.071528] | 0/640 [0.000000,0.005966] | 0.107271571 |
| FGDN (p, fixed .5) | 564/640 [0.853884,0.904066] | 180/640 [0.247802,0.317309] | 65/640 [0.080486,0.127393] | 300/640 [0.430390,0.507483] | 44/640 [0.051610,0.091036] | 0.247954688 |
| vector gate | 638/640 [0.988678,0.999143] | 127/640 [0.169378,0.231096] | 293/640 [0.419580,0.496549] | 17/640 [0.016649,0.042125] | 45/640 [0.052962,0.092791] | 0.552133744 |
| EMA | 639/640 [0.991203,0.999724] | 134/640 [0.179634,0.242584] | 289/640 [0.413411,0.490292] | 27/640 [0.029153,0.060685] | 61/640 [0.074917,0.120537] | 0.502906494 |
| no-memory | 0/640 [0.000000,0.005966] | 0/640 [0.000000,0.005966] | 0/640 [0.000000,0.005966] | 0/640 [0.000000,0.005966] | 0/640 [0.000000,0.005966] | 0.000000000 |

| E10 bar | FGDN nu | FGDN original p |
|---|---|---|
| Full timely recall >= .8 | FAIL (.2890625) | PASS (.88125) |
| Partial recall reported | PASS | PASS |
| Blip FPR <= .1 | PASS (.0515625) | FAIL (.46875) |
| Timely-hit / delay certification (also requires recall bar) | FAIL | PASS |
| Bucket F1 > both saved baselines | FAIL | FAIL |
| Overall E10 | FAIL | FAIL |

| Row | TP / FP / FN | Bucket precision [Wilson95] | Bucket recall [Wilson95] | Conditional mean / max delay |
|---|---|---|---|---|
| nu | 759 / 1312 / 11321 | .366490 [.346002,.387471] | .062831 [.058641,.067299] | .797571 / 2 |
| original p | 3940 / 15760 / 8140 | .200000 [.194473,.205644] | .326159 [.317855,.334573] | .545117 / 2 |

Missed full / partial / within events: nu 455 / 606 / 612; original p
76 / 460 / 575. Conditional delay is measured only for timely hits; nu's
short conditional delay does not certify recall. The original p readout's
partial recall .28125 exceeds vector .1984375 and EMA .209375, but with far
more false blip alarms and much worse bucket F1. No-memory's zero F1 is the
registered FPR-safe no-alarm endpoint, not a competitive useful detector.

## Real series — descriptive only

Primary denominator is defined POST-BURN-IN theme-buckets. This reproduces the
review's vector figures .203 and .308. The additional all-defined denominator
includes warm-up buckets where flags are always false; it must not be confused
with the review's denominator. Latest means the final calendar bucket, not each
theme's last individually defined observation. Undefined latest buckets do not
flag. Only top-level themes are included, as in the v2 exports.

| Dataset | Method | Flags / post-burn-in defined | Share | Latest Shifting / themes | Flags / all defined | All-defined share |
|---|---|---:|---:|---:|---:|---:|
| spotify_90d | FGDN nu | 391/1129 | .346324 | 3/20 | 391/1343 | .291139 |
| spotify_90d | FGDN original p | 1097/1129 | .971656 | 8/20 | 1097/1343 | .816828 |
| spotify_90d | vector gate | 229/1129 | .202834 | 0/20 | 229/1343 | .170514 |
| spotify_6w | FGDN nu | 165/377 | .437666 | 2/18 | 165/565 | .292035 |
| spotify_6w | FGDN original p | 352/377 | .933687 | 7/18 | 352/565 | .623009 |
| spotify_6w | vector gate | 116/377 | .307692 | 0/18 | 116/565 | .205310 |

Synthetic thresholds are NOT real-data thresholds. These figures do not measure
accuracy and do not justify deployment or owner sign-off. FGDN's calibrated
threshold flags 35–44% of defined post-burn-in theme-buckets, even more than
the vector's already substantial 20–31%; the original p flags 93–97%.

## Verification and audit

Final requested verification, after concurrent commits:

```text
HF_HUB_OFFLINE=1 .venv/Scripts/python -m pytest -q tests/test_fgdn_compare.py tests/test_drift.py tests/test_repo_rules.py
..................................................................       [100%]
66 passed in 1.86s

.venv/Scripts/python -m ruff check src/unwrapathon/temporal/fgdn_compare.py tests/test_fgdn_compare.py
All checks passed!

ast-grep run -l python -p 'import torch' src/
(no output; exit 1 means no matches)
```

Tests use toy arrays and seeds 17/18 only, never evaluation panels. They cover
calibration equality with calibrate, NaN/non-flagging and gap carry, shape/seed/
timestamp/manifest/mask/range mismatch rejection, exclusive receipt creation,
and a complete toy scoring path whose second invocation stops before generation.
A real second CLI invocation was also refused at entry (exit 1, FileExistsError),
with no scores generated; `fgdn/repeat_refusal_stdout.txt` preserves the refusal.

The saved-count audit, without generation/scoring, verified:
- all frozen source/input/pre-registration/score hashes unchanged;
- saved Part B baseline summaries exactly equal v2/heldout.json;
- the saved calibration grid selects the registered FPR-safe fallback;
- 64 per-panel sufficient-count rows per FGDN method, summing to pooled counts;
- exact F1, event ratios and Wilson intervals from saved sufficient counts;
- both real-series denominator ratios from saved counts.

`fgdn/audit.json` records PASS and the HEAD-only provenance exception. The
original held-out stdout still ends with the real RuntimeError and is not
rewritten to look successful. No source changed after calibration. No network,
model download, direct torch import, external source access, deployment writes,
commits, pushes, branches, stashes, resets, checkouts, worktrees or delegation.
No existing code symbol was edited; new files require no GitNexus impact check.
GitNexus context for calibrate returned symbol not found, so its definition and
call sites were inspected directly and with ast-grep; this was not treated as a
safety certification. PLANNING and other agents' files were left untouched.

## Limitations

- Shared topic/template vocabulary measures temporal generalisation, not unseen
  topics, texts or templates; correlated buckets make Wilson intervals descriptive.
- The runner uses a fixed 40-step final checkpoint, not a converged or budget-
  matched version of Part B's four-candidate search. This result does not establish
  the best possible FGDN performance. No training was changed after these results.
- Read-before-write associative novelty is not identical to Part B's centroid EMA
  distance. The runner scores a valid late first observation; Part B first needs
  an earlier observation to initialise memory. Zero-vector conventions differ:
  runner cosine=0/novelty=1, Part B zero-vector delta=0. Export masks were checked.
- Fixed whole-window theme memberships do not test migration to a new theme;
  the real series have no drift ground truth or separate real-data calibration.
- Attempt-1 exports were not loaded or used by this comparison. The supplied
  runner README describes historical v1 and v2 runs; only the supplied v2 score
  archive and this repo's v2 artifacts enter the comparison.
- Part B's held-out outcomes were already known when this descriptive comparison
  was registered. The Part C receipt prevents repeated metric scoring, not prior
  physical existence of runner-held-out novelty or public knowledge of the seeds.
- Concurrent HEAD advancement caused the final fail-closed command guard. The
  follow-up audit validates saved results under byte-identical scoring inputs and
  sources; it is not a fabricated clean execution or a new held-out attempt.

## Review notes (Opus, 2026-10-21)

**PASS with minors for both change 11 (runner) and change 12 (comparison).** The held-out numbers,
the E10 FAIL verdicts and the table stand.

**Runner (change 11).**
- It imports the real `FGDNLayer` from the clone and uses only its public `read`/`write`. It reads
  before it writes.
- Undefined buckets keep the exact previous memory.
- Burn-in buckets are written but masked out of the loss and the outputs.
- Training reads only the 9 training panels' labels.
- It is deterministic (seed 91, one thread).

**Provenance, confirmed independently by the reviewer.**
- The clone is at `3f286a35…` and clean.
- The copied `fgdn_scores.npz` is byte-identical to the runner's `out/v2`.
- The run log's input hashes match the current v2 exports.

**Training caveat.**
- The 40-update loss is non-monotone: its minimum is 0.6079 at update 36, and it ends at 0.6128.
- On validation, ν separates the classes but overlaps: control median 0.441 (p95 0.529), full-drift
  positives median 0.655. That is why the blip-FPR margin pushes θ up to 0.99.
- The comparison measures "FGDN as configured, with a minimal 40-step readout". It cannot show that
  FGDN is inherently worse than Part B.

**Calibration.** The validation recall target (≥ 0.85) was not met by any FPR-safe threshold: 213
of 804 candidates pass the blip margin, and none reaches the recall target. The pre-registered
fallback chose θ = 0.99. The held-out set was then scored once, as a descriptive comparison only,
which the pre-registration allows.

**Exit 1 after scoring.**
- Exit 1 came from a guard that treats HEAD as an input.
- HEAD advanced through two PLAN-012 commits (`c9b5bcc`, `108593c`). Neither touches any file the
  comparison imports.
- All hashed inputs, sources and scores are byte-identical, so the results stand. They were not
  rescored or retried.
- The guard's source list omits some transitive imports (`temporal/gate.py`, `paths.py`). None of
  them changed.
- `fgdn_compare.py` is left as frozen. Future modules should record HEAD for information only.
