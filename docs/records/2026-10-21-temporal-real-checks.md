# Temporal real-data checks — 2026-10-21

PLAN-013 change 5. This record is opened before execution. Only temporal.json
and centroid_series.npz may be written in the two processed datasets. The
scalar artifact deployed by the stage remains data/cache/gate/gate_params.json.
The Part A feature-version-3 artifact is gate_params_profiled_v2.json; its file
suffix is the experiment version, not its feature schema. It is diagnostic
only, evaluated in memory with an explicit non-writing stage option.

## Fixed checks and interpretation

For spotify_90d and spotify_6w, daily buckets, default Settings:
- fraction of ALL theme-buckets with a>.99 <.10 (preserve historical scope;
  children included in this diagnostic, excluded from per-theme flag-day bars);
- no e-range fallback: e (legacy) or its corresponding log_ratio feature (v3)
  may not have |z|>4 in more than 5% of all theme-buckets;
- Oct 16 replay must flag each top-level theme whose saved label contains
  'widget' (case-insensitive); missing labels are not silently treated as pass;
- each top-level theme may flag on at most three days outside Oct 14–18,
  inclusive. No exclusion of early/partial days or known troublesome themes.

Out-of-range fraction means fraction with ANY head feature |z|>4; per-feature
fractions remain available, and the e-specific bar uses its own fraction.
An actual prefix detector run checks the widget replay. Frozen and range
metadata are diagnostic, never clipping or changing the detector output.

These datasets use pre-PLAN-012, old-encoding embeddings and memberships.
Their measured input hashes and existing embed metadata will identify this
population. These are not post-rebuild acceptance results. Re-run after the
owner's rebuild; no E3 acceptance/deployment decision is made here.

GitNexus before edits: run_stage LOW (2 impacted), _range_check LOW (3 impacted).
head_features remains unchanged. New stage options require write=False for an
alternate artifact, so a diagnostic cannot silently replace deployment.

## Results: all four comparisons FAIL

| Dataset / artifact | Frozen | Any-feature out of range | No e-range fallback | Oct 16 widget | Max outside days | Verdict |
|---|---:|---:|---|---|---:|---|
| spotify_90d / legacy | 56.111111% | 7.326389% | FAIL (e: 6.111111%) | PASS | 25 | FAIL |
| spotify_90d / Part A v3 | 0% | 0.868056% | PASS | PASS | 11 | FAIL |
| spotify_6w / legacy | 43.189369% | 6.578073% | PASS | PASS | 7 | FAIL |
| spotify_6w / Part A v3 | 0% | 2.059801% | PASS | PASS | 6 | FAIL |

Widget labels/IDs (not hand-selected IDs without labels):
- spotify_90d: `th_309d47d382a1c38d`, "Dissatisfaction With the New App Widget".
- spotify_6w: `th_f265d09ebc2a7426`, "Frustration With New Home Screen Widget Update".
Both full-window lookups and actual prefix detector replays agree for both artifacts.

Outside-window failures:
- 90d legacy: "Excessive and Annoying Advertisements in App" 25 days;
  "Enjoyment of Music and Favorite Songs" 7 days.
- 90d v3: "Excessive and Annoying Advertisements in App" 11 days.
- 6w legacy: "Enjoyment of Music and Song Selection" 7 days.
- 6w v3: "Appreciation for App Experience and Usability" 6 days;
  "App Malfunctions and \"Something Went Wrong\" Errors" 6 days.

Complete per-top-level-theme dates/counts, labels and feature diagnostics are in
`data/cache/drift/real_checks.json`; all four printed rows (including zero-count
themes) and warnings are in `data/cache/drift/real_stdout.txt`. These are local,
gitignored evidence. No new scalar model was trained or deployed.

## Provenance and exports

Command: `HF_HUB_OFFLINE=1 .venv/Scripts/python -u scripts/train_vector_gate.py real`.
Execution exited 0. Actual HEAD: cd843c2ea73669d68ea370fd0550078a795bf4d8.
Run timestamp: 2026-10-21T12:10:39.070158+00:00. Temporal-source manifest hash
(SHA256 of sorted, compact JSON mapping relative path to exact file SHA256):
`983b5d458303ec34c9de8b10003cd2e33fbc181ae985d9b01e9c6e4702925110`.
Script SHA256: `d5a6835ac58e1734a01bc495ec2835384ea0f09731ca021648a00439b87bd337`.
Exact source manifest and scoped git status are retained in real_checks.json.

Scalar artifacts, checked unchanged before/after:
- legacy: `485c73448c42d04111a8eadbfba9b1caad7c3861ab1f5ac0f952083a46a6a581`
- v3: `072d336ea19d4b62378b2cb7bd5dd6fe9ff9031f92621f5ae9c85cfcd1761c47`

Input hashes are recorded individually in real_checks.json and checked again
after execution to catch concurrent rebuilds. Key population identifiers:
- 90d themes: `c4b6c9a6a1274d416912ae309359ec9c4bb473cf15ac0ef433c19e13520f329c`
- 90d block embeddings: `b4958471e168ea15a285b3c995a6a0b38c8c50e033539416efc1f6fcca41d08a`
- 6w themes: `7206b3a3b9de0285136bfe311bda10650414da20b08237b4c45887630bf29040`
- 6w block embeddings: `6b07125932d9dcd0db6753ac6b5f4beb7497107bbfc20fde4861d03bad173d77`
Existing embed_stats.json names BAAI/bge-small-en-v1.5 but has no canonical
encoding-scheme field; these outputs are explicitly pre-rebuild.

Written output SHA256:
- 90d temporal.json: `ec4b44973e7ee690d754282e94a7f065fc365e38f53bfb0a8cb731d160087962`
- 6w temporal.json: `b2436d63c8f655a01ee6bda6e5a7f113809cf29031c78a6b685c0e372cfb9681`
- 90d centroid_series.npz: `1542702329549e209ca89be5c8a4a6460fc62d8bbcf59ed26e0f4c3da7b54cbe`
- 6w centroid_series.npz: `ec75ec00c306b81b4afb977e9ba8de2d667d89772ace87532e5b744a3b45c0e5`
- combined cache/drift/centroid_series.npz: `a99490bf4504e5603ddc3d047b58f7ec6e22d4b36726afc5845dc1b6afb90ab3`

The combined centroid archive prefixes every array with `spotify_90d_` or
`spotify_6w_`; per-dataset archives use the same keys without prefixes.
K,T,D are (32,90,384) and (35,43,384), respectively (children included):
`c`, `raw`: (K,T,D) float32; `defined`: (K,T) bool; `n`: (K,T) int64;
`N`: (T,) int64; `centre`: (K,D) float64; `theme_ids`: (K,) Unicode;
`origin`, `bucket_seconds`, `burn_in`: scalars. Undefined vectors are NaN.
First 14 centred vectors are calibration-only, not causal scores. No real
Shifting readout is claimed: change 9 remains out of scope.

## Verification

79 targeted drift/temporal tests passed (4.00s); Ruff passed. The new regression
test recomputes the any-feature range fraction and top-level flag-day counts,
asserts byte-identical deployed output after an in-memory alternate-artifact
run, and rejects alternate-artifact writes. Existing legacy/v2/v3, prefix and
fallback tests remain green. The artifact audit verifies both source scalar
artifacts unchanged, real input hashes unchanged, legacy still deployed, and
combined/per-dataset centroid arrays identical.

Full suite: 4 failed, 760 passed, 1 skipped, 18 warnings in 105.71s. The four
out-of-scope Streamlit failures and complete logs are listed in the E10 record;
no unrelated files were fixed. ast-grep found no sys.path mutations. No commits
or pushes. Both artifact comparisons remain FAIL; real checks must be repeated
after the owner-directed PLAN-012 rebuild.

## Review notes (Opus, 2026-10-21)

PASS with minors. The four bars are implemented as stated. The widget theme is found by its
label and cross-checked against a real prefix replay. The FAIL is real.

- **Why the ads theme fails.** "Excessive and Annoying Advertisements" (`th_0fd25…`) is small and
  flat: n = 2–14 per day, median share 1.4%, no trend.
  - **Legacy artifact:** its 25 flags are scattered from Jul 27 to Oct 9. That is Poisson noise
    next to the n ≥ 5 guard, which is exactly the false-Emerging case the bar exists to catch;
    it is not a counting bug.
  - **Part A v3 artifact:** all 11 flags fall in the first 35 days, so baseline warm-up
    contributes. Whether warm-up is excluded from the bar is the owner's call (review page
    item 7).
- **Side effect.** The legacy run used `write=True` with the Oct 16 `at` readout, so the deployed
  `temporal.json` files carry `meta.at`.
  - It is harmless: only the stage's `__main__` reads it.
  - E10 attempt 2 switches the replay to `write=False` and re-runs the deployed stage without `at`.
- **Commits.**
  - The stage diagnostics are commit `7899dc5`.
  - The `real` subcommand of `scripts/train_vector_gate.py` that produced these numbers lands
    with Part B.
  - These are pre-rebuild numbers; re-run after PLAN-012's rebuild.

## Step 7 re-run on the final single-pass themes

Run folder: `C:/Users/Hao Guo/.claude/delegations/unwrap2-p013s7-sol-1/`.
Execution: 2026-10-22T04:39:21.992791+00:00 to 2026-10-22T04:39:32.170396+00:00 (2026-10-21 Pacific).
HEAD before/after: `ff274ab035b49de0deb5baab94330954aab70b15`. No commits or pushes.

These are **final single-pass themes**, not two-pass themes: PLAN-012's splitter
was not promoted after its final E8 attempt. Both unchanged `run.json` files
contain `FALLBACK: split: --no-split requested; single-pass`; both embed metadata
files say `single_text_v1`. The owner's R3/R6 round 0 and change-17 attempt-2
groups are the supplied final rebuild population. No splitter or group was run.

### Method and write-scope verification

Repeated the original fixed checks and all four dataset/artifact comparisons,
with default Settings and daily buckets. Frozen/range diagnostics include all
theme-buckets (children included); outside-window flags use top-level themes
only. Kept the original `[assumed]` bars: frozen <10%; no e/log_ratio range
fallback (|z|>4 in no more than 5%); every top-level theme whose final saved label
contains `widget`, ignoring case, must flag on Oct 16; no top-level theme may flag on more than 3 days
outside Oct 14–18 inclusive. No warm-up/partial-day exclusion or tuning.

Read `scripts/train_vector_gate.py` and its stage/export callees first. Its
current CACHE constant points at `data/cache/drift/v2/`, rather than the two
cache paths authorized here. `step7_run.py` imports that exact unchanged script,
sets only its in-memory CACHE destination to `data/cache/drift/`, and calls
`real_checks()`. The pinned vector model still loads from `drift/v2/`.
Command: `env PYTHONPATH= PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 RUN_LIVE_TESTS=0 .venv/Scripts/python -u 'C:/Users/Hao Guo/.claude/delegations/unwrap2-p013s7-sol-1/step7_run.py'`.
No prepare/train/score, pipeline, report rebuild, network call or model download
was performed.

Before execution, copied both authorized cache artifacts and both datasets'
existing temporal/centroid outputs into `before/` in the run folder; hashed all
inputs and outputs. Both artifacts' Oct 16 stage calls use `write=False`, and
the script checks them against actual prefix `detect` runs. Only the latest
default deployed temporal stage writes, once per dataset, with no `at` or
alternate artifact. The wrapper immediately compares each written temporal
JSON against its snapshot, removing only `seconds`, and stops on any other
difference. Result: both equal apart from `meta.seconds`; neither has `meta.at`.
All inputs, scalar/vector artifacts, temporal sources and both `run.json` files
matched exact SHA-256 before, after and after the tests/audit. The existing v2
real-check/centroid exports were protected and stayed unchanged. Per-dataset
centroid exports now describe the final themes, not their stale pre-rebuild
contents. Combined/per-dataset arrays match exactly (including NaNs).

The script's final stdout sentence still says "Pre-rebuild old embeddings."
That is stale descriptive text, not the input identity: the hashes below and
`embed_stats.json` establish this run's final `single_text_v1` population.

Exploratory GitNexus checks (no existing code symbol was edited): real_checks
reported LOW / 0 impacted, treated as UNKNOWN; ast-grep confirmed its dictionary
dispatch in main. temporal.run_stage reported LOW / 2 impacted; ast-grep also
confirmed script/test/dynamic call paths. No code, plan or other record edited.

### Results: all four comparisons still FAIL

| Dataset / artifact | Frozen <10% | Any-feature out of range (diagnostic) | No e-range fallback | Oct 16 widget | Max outside days <=3 | Overall |
|---|---|---:|---|---|---|---|
| spotify_90d / legacy (deployed) | FAIL (58.650794%) | 7.579365% | FAIL (e: 5.912698%) | PASS | FAIL (17) | FAIL |
| spotify_90d / Part A v3 (diagnostic only) | PASS (0.000000%) | 1.190476% | PASS (log_ratio: 0.714286%) | PASS | FAIL (12) | FAIL |
| spotify_6w / legacy (deployed) | FAIL (47.517285%) | 5.719673% | PASS (e: 3.142678%) | PASS | FAIL (8) | FAIL |
| spotify_6w / Part A v3 (diagnostic only) | PASS (0.000000%) | 1.068510% | PASS (log_ratio: 0.628536%) | PASS | FAIL (7) | FAIL |

Widget selection by final saved label (both artifacts and prefix replay agree):
- spotify_90d: `th_aee8b42572598c0c` — Discontent with New Widget Update; Oct 16 flag PASS.
- spotify_6w: `th_d23b21d2318ca9b8` — Frustration With New Home Screen Widget; Oct 16 flag PASS.

Every outside-window failure (complete dates in `real_checks.final.json`):
- spotify_90d / legacy: `th_7c69c1a38619724c` — Excessive and Annoying Advertisements in App: 17 days.
- spotify_90d / part_a_v3: `th_7c69c1a38619724c` — Excessive and Annoying Advertisements in App: 12 days.
- spotify_90d / part_a_v3: `th_ead508ca555ba541` — App Glitches and Song Playback Issues: 9 days.
- spotify_6w / legacy: `th_0caa7d7ed7033c4b` — Enjoyment of Music and Song Selection: 8 days.
- spotify_6w / part_a_v3: `th_2a3f989a7678521c` — Appreciation for Very Good and Enjoyable Experience: 7 days.

Comparison with the first pre-rebuild run: all four overall verdicts remain
FAIL and every widget check remains PASS. Legacy frozen share rose from
56.111111% to 58.650794% (90d) and 43.189369% to 47.517285% (6w); diagnostic
v3 remains 0%. No-e-range verdicts remain FAIL/PASS for legacy 90d/6w and
PASS/PASS for v3. Max outside days changed 25 -> 17 and 7 -> 8 for legacy,
11 -> 12 and 6 -> 7 for v3 (90d,6w). Memberships and labels changed, so these
are population comparisons, not a controlled detector-improvement claim.
The deployed legacy artifact is unchanged; v3 was never deployed. This does
not reopen E3 (accepted as failed) or assert real-data acceptance.

### SHA-256 provenance

| Input under data/processed/DATASET (unchanged) | spotify_90d SHA-256 | spotify_6w SHA-256 |
|---|---|---|
| dataset.json | b789d5e91f807e12268fe11a190f06c5ab58b1197e74eb27f74c593537e75b7d | 7250b9ad5309bfcec2383fa7c06b4c443071ad54458d46f0ef40c8df743b7e3c |
| records.jsonl | 70d7dbbd5cd08583be030aacbff8ddfaa2cd259809f6c68db12a7b6771388521 | d1c5020a5c4b4bdc60584552ccb0b1c9c6f7f55b542d7cc635e613abe0f5435a |
| themes.jsonl | 880a34fdadb86e5fb8cebd7bbb6a81bda3413aa76db69ef9b4052951337475fe | 6cc1963f56d0c608f41983379ce8c504691427e3874b896b324912038535dda7 |
| block_embeddings.npy | ddcf6599592a855345a0dbfc8678d7b2273f4958f63cfdb4f24777ad89dafd64 | 5fcd4f83ddc0e623dc6192cc942610285a2ade153b54baa240649fe314ac9185 |
| block_ids.txt | c3a73a0a03936311b1a930aeb2e5786b47c4194017b42e28e8d2b92fc6c05c99 | 89d85ceba02de49f7e55e62da31c3b103542eda8c860e5dda7421678e773e3b8 |
| labels.jsonl | 4a6a37ef84c172f4be22da4832906caab4173981eba7f4f522609e8f26334fd6 | 8e440b8ee19d3f09bf214c1ae2da2055828da020389c36fb0481a6f0788b5df2 |
| run.json | 45fb56cab93cb623b7230fc6267b78fe43d1cdc088834230af0e3172b6a3a07f | 7451f123ef7334f6b11fb6b4a932c7d14010b6e21b4c591ef7696f84da89376a |
| embed_stats.json | 562bf5cd0af709b5b8f08def6f9ee78377c9a22457b0039ed9e4e24a67f98c89 | 127bbc4481aed1bd8e7ce7b9e9b69a98ecfd1c13dea194e3d7f4d047b791a811 |

| Authorized output | Before SHA-256 | After SHA-256 |
|---|---|---|
| data/processed/spotify_90d/temporal.json | f21310b3ac85c8a63ded58c7b47cf6e3caa8bd2929b99e6158a421a5dc93746f | 46fa24cb2da42afda20ddcfb615a878955a9a8524cb970324c9f227887d8d5ab |
| data/processed/spotify_90d/centroid_series.npz | 8b90c80bf48dfa1f6e6772c1f1f902f6d08549ea2c391c10d3aca97b8f33fa66 | 6abaf70317a0cdf8f2efb0ecfa9eea0b0ad77f61872e7590e1e2cb602b2c8cd6 |
| data/processed/spotify_6w/temporal.json | 8998d323ebd3ccc298a5a6eb112684cd1d525b19fa157931bf9c31fd056611c0 | cd5b42148a4adb885780ad6c3aeedb0106568ea13be389f5185174ebee997b5f |
| data/processed/spotify_6w/centroid_series.npz | 1e13f5938b53073765d1da2f01dac3baad4a0b83d20c281a88a1ba23ef10a112 | 4d53f028fb23f5572b8358faf9c2ed24bb1adccf7b949310feda580e1f3e9bfc |
| data/cache/drift/real_checks.json | 1aa49d31fba4d602397947968f783a4a023efa273d903886e41c6a9f64a6eb8c | 597341522c95801d2ad5fea5d2b9c21a72cde2d87f076692a1747a320612681d |
| data/cache/drift/centroid_series.npz | a99490bf4504e5603ddc3d047b58f7ec6e22d4b36726afc5845dc1b6afb90ab3 | 5465eb2f19f3b23b7ff9d619b823065ce7426ff94a03c8a315cece5185cfac57 |

| Protected model/source | SHA-256, unchanged |
|---|---|
| data/cache/gate/gate_params.json | 485c73448c42d04111a8eadbfba9b1caad7c3861ab1f5ac0f952083a46a6a581 |
| data/cache/gate/gate_params_profiled_v2.json | 072d336ea19d4b62378b2cb7bd5dd6fe9ff9031f92621f5ae9c85cfcd1761c47 |
| data/cache/drift/v2/vector_params.json | 3359e2e42724101914c386610445f1a3bc3a17c6911462858fb88d4fab2aaeaf |
| scripts/train_vector_gate.py | 3febc1d337d1af770c863244ae4ee70602f8dd17baa4b84e4c1f9f674df887be |

Exact per-file source/input manifests: `before.json` (SHA-256
`686913e1e89deb4d3403f417031169c5b8bcdebc8756ba26c5158d7a9b1ba38e`) and `after.json`
(`f6cc1c1417b771ecb980eead8b0d1e5c3553939692c0193effcaa998e700f451`). Original cache files
remain byte-for-byte in `before/data/cache/drift/`. The first run's pointers above
(its results file and the combined-archive hash) now resolve to this re-run's
`real_checks.json` and `centroid_series.npz`; the first-run copies are those `before/`
files. `data/cache/drift/real_stdout.txt` is still the first run's stdout; this run's
is in the run folder. Read-only reconstruction:
`readout_audit.json` (`0e12effd8cbb0e22fd4b8c95be324b9d163a274baaee05e1ab3e843d8141b1d8`).

### Verification and shared-checkout findings

- Targeted: `env PYTHONPATH= HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 RUN_LIVE_TESTS=0 .venv/Scripts/python -m pytest -q tests -k "temporal or drift or gate"`: 155 passed, 1059 deselected (9.90s).
- Full: `.venv/Scripts/python -m pytest -q`, same offline environment: 1 failed, 1212 passed, 1 skipped, 20 warnings (168.22s). The unrelated failure is `tests/test_repo_rules.py::test_no_ut_dom_imports`: its literal-string scanner rejects PYTHONPATH in concurrent new `scripts/build_dataset.py:111` and `tests/test_build_dataset.py:53`. Those files were not edited here; this docs/data-only task did not cause it.
- `.venv/Scripts/python -m ruff check src scripts tests`: All checks passed.
- Read-only audit: exact frozen-vector inference, flag histories, counts,
  readout dates, final labels, 33 complete quote payloads/ranking, run drift
  parity, centroid archive parity and protected hashes all PASS.
- Logs: `real_stdout.txt`, `pytest_targeted.txt`, `pytest_full.txt`, `ruff.txt`,
  `audit_stdout.txt` in the run folder. Only these two records are this task's
  tracked modifications. The shared checkout also contains other agents' edits
  and the pre-existing untracked `PLANNING/.obsidian/`; they were left alone.

Final shared-checkout follow-up: the concurrent agent corrected its repo-rule
failure without edits from this task (isolated check: 1 passed). A fresh full
suite then passed: **1277 passed, 1 skipped, 20 warnings in 172.05s**
(`pytest_full_followup.txt`). Final targeted run: 155 passed, 1123 deselected
in 9.61s (`pytest_targeted_final.txt`); final Ruff passed (`ruff_final.txt`).
Other agents advanced HEAD (to `e674c23`, later `daa03ab`);
this task made no commit. Protected inputs/outputs were re-hashed unchanged.

### Review notes (Opus, high effort; orchestrator fixes)

Verdict: **PASS WITH FIXES.** The reviewer independently recomputed, read-only:
- the frozen and out-of-range shares, which match exactly;
- the outside-window flag days and theme IDs;
- the Oct 16 widget flag, in both the full run and a prefix replay.

The method matches the first run: the same bars, the same theme scope (all theme-buckets for frozen and range shares; top-level themes for flag days), and no tuning. Redirecting `CACHE` in memory changes only where `real_checks()` writes its two final files, not what it computes. All 46 protected inputs are unchanged; `temporal.json` differs only in `meta.seconds`; the diff only adds lines.

**Fixed by the orchestrator:**
- the widget bar now says top-level;
- the first run's evidence pointers now say where the first-run copies live;
- the HEAD note.

**Latent hazard (PLAN-013 §6):** `train_vector_gate.py real` now exports to `data/cache/drift/v2/`, which holds E10's frozen real export, so a re-run as written would overwrite it.

