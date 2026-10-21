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
