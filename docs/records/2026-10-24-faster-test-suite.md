# Faster backend test suite (2026-10-24)

The backend suite took 6 min 1 s serially (2,027 tests). Two changes bring it to about
100–115 s on the owner's 22-core machine.

## Deleted tests for closed experiments

About 200 tests, 178 s of the serial run. Each covered a script or splitter that is closed or not
deployed: E9 passed and PLAN-012 is archived; E8 closed as failed and the two-pass split is not
deployed (R23; `build_dataset.py` always passes `--no-split`); PLAN-014 and PLAN-015 are archived.

- `test_measure_e9.py`
- `test_split_token.py`, `test_split_token_review.py`, `test_split_strong.py`
- `test_train_splitter.py`, `test_train_splitter_v2.py`
- `test_annotate_aspects.py`, `test_annotate_aspects_v2.py`
- `test_compare_teachers.py`, `test_guideline_audit.py`

`test_round0_r3.py` imported the `scripts/measure_e9.py` loader from `test_measure_e9.py`; it now
loads the script itself, so its round-0 tests are kept. `test_split.py` is kept because
`themes/polarity.py` imports `ingest/split.py`. The `split` stage in `scripts/run_pipeline.py`
(two-pass mode, without `--no-split`) no longer has tests of its own.

## Parallel runs

`pytest-xdist` is a dev dependency and `pyproject.toml` sets `addopts = "-n auto --maxprocesses 8"`.
Use `-n0` to run serially.

| Workers | Wall time | Extra failures |
|---|---|---|
| serial | 361 s (before deletions) | — |
| 4 | 114 s | none |
| 6 (worksteal) | 101 s | none |
| 8 | 100–116 s | none |
| 12 (worksteal) | 101 s | `test_pacer_spaces_request_starts_across_threads`, `test_h4_watchdog_does_not_wait_for_catalog_lock` |
| 22 (`auto`) | 122 s | the two above plus `test_h4_cap_and_resume_cache_hits` |

Above 8 workers, every worker runs torch with all of its threads, the CPU is oversubscribed, and
the timing-sensitive pacer and hub-watchdog tests fail. Setting `OMP_NUM_THREADS=1` made it worse
(142 s, two hub failures). The cap of 8 keeps those tests stable.

In every configuration, the same three tests fail: `test_knn.py` chunk 37 (×2) and the panel pin
in `test_drift_rule.py`. They are the known float32 ulp differences from other CPUs that the
README describes.
