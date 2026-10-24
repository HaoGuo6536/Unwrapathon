# E7 topic grouping — synthetic PASS; real data pending the rebuild

Date: 2026-10-21. PLAN-012 changes 4, 5 and 7, and the groups part of change 13.
Code: commit `e46ae6d`. Bar (PLAN-012 §5, fixed before the run): on the
style-variant corpus, at least 7 of 8 planted topics have one group with purity
≥ 0.9 that holds ≥ 80% of the topic's themes, and no group spans two planted topics.

## Synthetic result: PASS (8/8)

| Group | Planted topic | Themes | Purity | Coverage | Verdict | Group label |
|---|---|---:|---:|---:|---|---|
| `grp_dff0e1c75fc1a3fe` | login | 3 | 1.0 | 1.0 | VERIFIED | Login Loops and Verification Failures |
| `grp_949d8e718f366501` | advertisements | 3 | 1.0 | 1.0 | VERIFIED | Frequent, Repetitive, and Disruptive Advertisements |
| `grp_6cad10248996d669` | offline downloads | 3 | 1.0 | 1.0 | VERIFIED | Offline Song Downloads and Playback Failures |
| `grp_3ddc433076018e7b` | subscription price | 3 | 1.0 | 1.0 | VERIFIED | High Subscription Costs and Price Increases |
| `grp_c133e6967e22c047` | shuffle | 3 | 1.0 | 1.0 | VERIFIED | Playlist Shuffle Lacks Randomness and Repeats Songs |
| `grp_a0ac55fa1dbf99ec` | podcasts | 3 | 1.0 | 1.0 | VERIFIED | Podcast Playback Position and Progress Tracking Issues |
| `grp_a380a792745bb027` | crashes | 3 | 1.0 | 1.0 | VERIFIED | App Crashes and Freezes on Startup |
| `grp_8f1b7fd4757f3836` | audio quality | 3 | 1.0 | 1.0 | VERIFIED | Poor audio quality and compression issues |

- **Recovery:** 8 of 8 topics recovered; no mixed group.
- **Theme labels:** 24 of 24 VERIFIED on the first attempt (E5 rate 1.0), with no retries.
- **Group labels:** 8 of 8 VERIFIED against the union of member records.
- **Calls:** 34 on `gemini-3.8-flash` in total:
  - 2 connectivity checks;
  - 24 theme labels;
  - 8 group labels.
  The repo-script re-run came entirely from the label cache (32 hits).

**Sensitivity of τ_group (report only; the cut stays 0.45).** These figures re-cut the same
centred label embeddings:

- **Similarity gap:**
  - Within-topic pairwise centred cosine is at least 0.727.
  - Cross-topic pairwise centred cosine is at most 0.205.
  - The weakest within-topic merge happens at 0.749, and the strongest cross-topic merge at 0.123.
- **Passing range:** E7 passes for every cut from 0.15 to 0.75. It fails at 0.10, where groups
  mix, and at 0.80, where topics split.

So this corpus is easy: the three styles share each topic's template vocabulary. It shows the
mechanism works end to end, not that 0.45 is right for real data. The `spotify_90d` check
below is the real test.

## Corpus and harness

- **Corpus** (`tests/fixtures/style_variants.py`): 8 PLAN-005 topics × 3 styles × 5 templates ×
  4 device slots = 480 records, timestamped over 20 days.
  - **Terse:** the template alone.
  - **Good but:** one of 5 praise openers + ", but" + the template.
  - **Rant:** one of 5 openers + the template + the next template + one of 5 closers.
  - Openers and closers rotate by template, device and topic.
- **Planted themes:** membership is set at the theme boundary (24 themes), so E7 measures
  grouping, not E2 clustering.
- **Pipeline:** ingest and embed ran offline with `BAAI/bge-small-en-v1.5` and
  `single_text_v1`.
- **Near-duplicates:** 17 records. Every planted theme keeps 11–20 countable records, above the
  production `min_records` of 10. The harness refuses to run below it.
- **Harness:** `scripts/measure_e7.py`, with `--scratch-root` (default `data/cache/e7`,
  gitignored) and `--live --load-env`.
  - `--load-env` loads the key through `config.load_env()` and prints nothing.
  - It makes one connectivity call before the batch and stops on a quota error.
  - Settings are production apart from `label_concurrency = 1`.

**Provenance** (SHA-256):

| Item | Hash |
|---|---|
| `tests/fixtures/style_variants.py` | `1395d7f7b7806703f73917c5cc60e82606e964164eaba92ae3682532069c73da` |
| `themes.jsonl` (24 planted themes) | `e452e7d9a93a8778545a5a0ab79a4a0a86181c536b0fca4522ab13e22781e15f` |
| `block_embeddings.npy` | `eea355dd04008c83f461257acf1ed98a9fb758f9dd418c2faa642ef40e9f1c8d` |
| `embedding_sha256` | `a0f0e1e5a48fdb0467259e268714807d5dc86a2482c837cb01cae849d34254e9` |
| `labels.jsonl` | `ee25fa944f6a6d387e7737d2687e4b6b20291cefcc647beff550ef496e4c9197` |

The live run used the delegation scratch harness. Re-running `scripts/measure_e7.py` from the
repo reproduced the following byte for byte:

- `themes.jsonl`;
- the block embeddings;
- `embedding_sha256`.

`records.jsonl` differs only in `timestamp_ingested`. The repo run then scored PASS from the
cached labels.

## Implemented behaviour

- **Group stage.** A new `group` stage runs between `label` and `report`.
  - It writes `groups.jsonl` (groups, label attempts, and distinct countable union-record
    bucket counts).
  - It writes `group_stats.json`: model, encoding, cut, calls, verdict counts, bucket grid and
    an `inputs` fingerprint of `themes.jsonl` and `labels.jsonl`.
- **Group labels.**
  - One structured call per multi-member group, over passing citations only, with member labels
    as context.
  - It follows the S7 rules, has one verifier-driven retry, and uses the label cache. Cache keys
    cannot collide with theme prompts.
  - It is verified with the unchanged, model-free `verify()` against the union of members.
  - Singletons reuse their theme's label and verification.
- **`run.json` `topics`.**
  - The field is optional: legacy runs validate.
  - Fields: union bucket counts, S9 trust over the distinct union records and blocks, and
    `state` null until change 6 plugs the gate's union-count state into
    `report._build_topics`.
  - The report re-verifies stale group labels.
  - It drops all topics with a FALLBACK when themes or labels changed after grouping.
- **API.** `GET /topics` is ranked by the best member's readout, then by id; `GET /topics/{id}`
  returns 404 for unknown ids. Theme endpoints are unchanged.

## Verification

- Full suite: 769 passed, 1 skipped.
- Groups, report, API, Streamlit, label, `/ask`: 275 passed.
- `tests/test_measure_e7.py`: 2 passed.
- Ruff is clean; no `sys.path` edits; the verifier is model-free.
- `cd web && npm run build && npm test` passes (child run). The React `Topic` type matches;
  `Timings` lacks the optional `group` field, which is harmless and goes to PLAN-010 change 12.

## Review notes (Opus, 2026-10-21)

Production code PASS for changes 4, 5 and 7. **FAIL on tests and fixture, fixed by the
orchestrator before E7 ran:**

1. **The full suite was red.** Four Streamlit tests assumed no topics in the shared fixture.
   - Fix: they now drop `topics` and test the themes fallback.
   - A new walkthrough renders the fixture's topics in API order.
2. **The rant boilerplate starved E7.** One shared filler paragraph made a topic's rants
   near-duplicates of each other, and 4 of 8 rant themes kept only 1–3 countable records. The
   first harness hid this with `min_records = 1`.
   - Fix: phrasing now rotates, the corpus is 20 records per theme, settings are production,
     and the harness refuses to run below `min_records`.
   - A first rebuild with rotating rants still left 3 "good but" themes at 5–8 countable
     records (only the device word differed). The praise opener now rotates too.

Minors:

- **Stale `groups.jsonl` after re-clustering or relabelling:** fixed with the `inputs`
  fingerprint and a test.
- **No test at the 0.45 boundary:** fixed (similarities 0.46 and 0.44).
- **Deferred to PLAN-010 change 12:**
  - the Streamlit title for an unlabelled topic, and its reason line;
  - the React `Timings.group` type.
- **Recorded in PLAN-012 §6:**
  - ranking by the best member's readout until change 6;
  - mean-centring makes a two-theme run antipodal (very small runs lean to singletons).

## Real data

Pending the `spotify_90d` rebuild, which waits on the owner's S5.1 decision (review page
item 6). The bar, from PLAN-012 §5:

- ads and Premium variants fall into at most 2 groups;
- no crash × shuffle or crash × widget merge;
- the owner signs off the group list (review page item 2).
