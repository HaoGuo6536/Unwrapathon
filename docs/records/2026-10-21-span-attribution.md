# PLAN-012 change 11 — span-level attribution

Execution base: `main` at `00525860d0f469b9b537f86f47e0b9a217789ec2`, uncommitted.
No model/API calls, dataset rebuilds, commits or pushes. The concurrent splitter work was not edited.

## Design and integration

- `verify(..., *, member_spans=None)` preserves the existing record-level checks, verdict rules,
  explanation format and ordering. When supplied, the last check requires the normalised quote
  inside ONE normalised member span; absent/empty spans fail closed with `OUTSIDE_MEMBER_SPAN`.
  Matching still uses only NFC, curly-quote mapping and whitespace collapse. Ingestion's zero-width
  removal is NOT added to matching. Inputs are never mutated; the verifier remains pure/model-free.
- `ingest/spans.py` maps `content` offsets to exact `content_raw` substrings using decomposed
  non-whitespace character positions, following the approach in `temporal/drift_readout.py` without
  changing that file. It validates record identity, offsets, block text, full-record normalisation
  and the extracted span's normalisation. It never searches for another occurrence. Boundaries
  cutting a canonical composition, stale content and missing metadata grant no span. Tests cover
  NFC, Hangul, zero-width removal, CRLF/whitespace collapse and repeated text at different offsets.
- `build_member_spans` returns original member-block texts in offset order, including empty lists
  for member records with no usable spans. The same helper accepts a topic's union theme.
- `verify_theme` supplies spans whenever member block IDs or member-record block metadata exist.
  Only genuinely block-less legacy inputs keep record-only verification. Production theme/group
  callers always supply a map, even when it is empty: label attempts/retries, group-stage theme
  re-verification, report theme labels, and report multi-theme topic labels. Singleton topics reuse
  their already reverified theme results. Skipped-small-child report results retain checked=0.
- Structural search also found `build_group_prompt` re-verifying member labels. It now supplies
  spans, so old record-level passing citations cannot leak into group evidence.
- Whole-record ownership keeps the original `content_raw[:2000]`, wrapper, ranking and prompt
  bytes. Partial records expose only successfully mapped member blocks in order, separated by
  blank lines under the same record ID. The verifier still rejects any cross-block quotation.
- React's FailureReason union already anticipated this value; its obsolete "Future" comment was
  removed. React and Streamlit already render arbitrary failure reasons; rendering regression
  tests pass with no component or Streamlit production changes.
- `report/ask.py` is unchanged: its citations are scoped to evidence records, not themes.
- `tests/fixtures/run_fixture.json` is unchanged. Its generator test reconstructs it via
  `make_dataset` + `add_group_fixture` and passes; evidence/result payloads do not change because
  the fixture's cited records are whole-block members. Volatile generation/git metadata is ignored
  by the existing comparison. The label-test fixture now has valid `content = normalise(raw)`
  instead of deliberately inconsistent content; separate tests still enforce raw prompt evidence.

## Impact checks before production edits

All GitNexus calls used `-r Unwrapathon`; ambiguous targets were disambiguated by file path.
The initial ambiguous verify query's preliminary maxRisk was MEDIUM; the authoritative result
below was CRITICAL. Warnings were given before editing the HIGH/CRITICAL symbols; changes are additive.

| Symbol | Authoritative risk | Impacted symbols |
|---|---|---:|
| verify (`verify/verifier.py`) | CRITICAL | 14 |
| verify_theme | UNKNOWN (graph LOW but zero callers) | 0 |
| FailureReason | HIGH | 40 |
| build_theme_prompt | LOW | 3 |
| build_group_prompt | LOW | 2 |
| label_themes | LOW | 3 |
| one_theme (`label/run.py`) | LOW | 3 |
| label_groups | LOW | 1 |
| build_run | LOW | 1 |
| _build_topics | LOW | 2 |
| run_stage (`group/stage.py`) | UNKNOWN (graph LOW but zero callers) | 0 |

`ast-grep run -l python` confirmed verify_theme's test callers, group-stage calls in
`tests/test_groups.py`, dynamic `module.run_stage` dispatch in `scripts/run_pipeline.py`, all verify
call sites, and React's generic failure rendering (`-l tsx`). No index refresh was necessary.
Planning files were left untouched as requested; these findings are recorded here instead of §6.

## Offline pre-rebuild measurement

Read-only comparison of each final label under legacy verification versus member-span checking.
Stored run themes/labels/membership and legacy results were independently checked against stage
files and matched exactly. Prompts were compared as UTF-8 bytes against the function loaded from
`git show HEAD:src/unwrapathon/label/prompt.py`, using the same embeddings, parent labels, histogram,
ranking and limits on each side. This isolates direct prompt changes, not later changes cascading
from a future model response. Every scheduled theme is currently labelled; no inherited/skipped
labels were scored. All block-to-raw mappings succeeded. SHA-256 checks of every file in both
processed directories were identical before/after measurement and were checked again after tests.

| Measurement | spotify_90d | spotify_6w |
|---|---:|---:|
| Records | 38,628 | 18,106 |
| Records with >1 block | 3,667 | 1,685 |
| Themes, including children | 32 | 35 |
| Top-level themes | 20 | 18 |
| Themes owning only part of at least one record | 32 | 35 |
| Such top-level themes | 20 | 18 |
| Final theme labels / citations scored | 32 / 119 | 35 / 128 |
| Theme verdict changes (all VERIFIED → PARTIAL) | 3 | 4 |
| OUTSIDE_MEMBER_SPAN citations | 3 | 5 |
| Stored topics / final topic labels | 0 / 0 | 0 / 0 |
| Topic verdict changes | 0 (no labels to score) | 0 (no labels to score) |
| Changed theme prompts / scheduled prompts | 18 / 32 | 22 / 35 |

Neither pre-rebuild directory has `groups.jsonl`; neither run has stored topics. Topic results
are therefore not evidence of zero violations in a built topic set. No grouping/model load was
invented to fill this gap. Changed prompts have different cache keys and cannot reuse the old
prompt's cache entry on relabelling; additional misses from changed parent labels remain unmeasured.

Failing citations (one-based indices; quotation spelling preserved):

| Dataset | Theme | Citation | Record ID | Passed before → after |
|---|---|---:|---|---|
| spotify_90d | th_abc202db76f27e05 | 4 | a4399590-a323-56e1-90b9-39a41ed85a8c | 4 → 3 |
| spotify_90d | th_ac9d604b1b5aabba | 1 | 340c1dd5-290e-5aa2-8cd6-0f64481e7421 | 4 → 3 |
| spotify_90d | th_543f78e5177e63f1 | 4 | 4a2c21a7-c4b8-5517-b49f-bcf227ed1ad9 | 4 → 3 |
| spotify_6w | th_03a0827b9b81a6db | 2 | 33919a1e-58c4-5c5a-9d4d-cd15b04974ed | 3 → 2 |
| spotify_6w | th_22241cf8c6ec0a0c | 3 | 21c25d48-86f1-53c6-a712-80a7e44cb586 | 4 → 3 |
| spotify_6w | th_2eef7049a211b2c9 | 2 | 1596b802-e259-5af4-b22d-6e5d50d40715 | 4 → 2 |
| spotify_6w | th_2eef7049a211b2c9 | 4 | 2f75de97-dcfa-54cb-9072-acb98c6875e8 | 4 → 2 |
| spotify_6w | th_3cfbc7430367466c | 3 | 43ef12ba-d781-52ad-8e17-f2774e6226e9 | 3 → 2 |

Quotes in table order:

1. Free users should at least enjoy listening to their music without smart shufflle and ads every 2 songs.
2. now it's a complete mess of constant unskippable ads and you can't choose more than 6 songs to change every hour
3. I kept getting this error that said 'spotify can't play this right now' so I tried playing another song. That song didn't work either!
4. But still, I think it's really worth paying for premium...you can download your favorite music, listen music without ads, and lots of other even cooler stuff!!!
5. The problem though is when playing a playlist on shuffle it keeps the same order.
6. I paid for Spotify Premium today, but my account still shows Spotify Free even though my payment was deducted.
7. I cannot say enough how much the difficulty cancelling plans makes it so much more likely that I don't use premium again.
8. yet sometimes it feels like I'm listening to ads with a few songs in between.

Input pins (SHA-256; processed files were not rewritten):

| Dataset | File | SHA-256 |
|---|---|---|
| spotify_90d | records.jsonl | 86b0c91e7c5dd191d4dc446c639d918d9386ffbe5ad8d997697b738d2614dd31 |
| spotify_90d | themes.jsonl | c4b6c9a6a1274d416912ae309359ec9c4bb473cf15ac0ef433c19e13520f329c |
| spotify_90d | labels.jsonl | 0eda5b9e4e26bb835d67b65de7a6bcf0965ad30c00ea1647b16fdab47a1ff200 |
| spotify_90d | run.json | 6ef520be2055068821eae886ebcb30d6bdd785c7bff65917d1715b6585e5872e |
| spotify_6w | records.jsonl | 4a3ce21aa0b11ce6c0cab14fed5d99d005765784d5bd204b0ec23e302400c384 |
| spotify_6w | themes.jsonl | 7206b3a3b9de0285136bfe311bda10650414da20b08237b4c45887630bf29040 |
| spotify_6w | labels.jsonl | 1541f34c383bcf88ce336562d0d102a9b12a3f59c8ffab38befb6e5012661a3e |
| spotify_6w | run.json | 42cc891b28d18ede7e0aeec1336c07b7c28a07acb5a16aebfad5516ba66b5d42 |

## Verification and remaining scope gate

Environment: `HF_HUB_OFFLINE=1`, empty `PYTHONPATH`, `PYTHON_DOTENV_DISABLED=1`, `RUN_LIVE_TESTS=0`.
The dotenv-disable flag prevents test subprocesses from loading the real `.env`.

- Requested targeted pytest command: **352 passed in 25.15s** (earlier run: 352 passed in 23.58s).
  Includes the span helper, existing E4 cases with explicit None, check/explanation order,
  immutability, one-span-only matching, prompt bytes, theme/group retry integration, both report
  sites, group-stage re-verification, and Streamlit's actual rendered failure text.
- Requested full pytest command, final run: **1 failed, 978 passed, 1 skipped, 15 warnings in 157.76s**.
  Remaining failure: `tests/test_contracts.py::test_enums_match_spec`, line 111, still asserts the
  old four-value enum. This file is NOT in the authorised edit list; it was not changed. Adding
  the requested enum necessarily requires that assertion to be updated under separate approval.
- Earlier full run during concurrent splitter work: **3 failed, 967 passed, 1 skipped, 15 warnings
  in 190.63s**. Besides the enum assertion, both separator cases of
  `tests/test_split.py::test_learned_join_exact_cut_and_lossless_parts` failed at line 171.
  Those protected files were not fixed here; both pass in the final full run.
- `.venv/Scripts/python -m ruff check src scripts tests`: **All checks passed!** (final run).
  Earlier findings in protected splitter files disappeared with the other agent's edits; our two
  test import-order findings were fixed only in authorised files.
- `ast-grep run -l python -p 'import anthropic' src/unwrapathon/verify/`: no output, exit **1**
  (expected: no matches). The AST import checks and fresh-process model/network-import test pass.
- Web requested chain: `npm run build && npm test && npm run lint && npm run test:smoke`: exit **0**.
  TypeScript/Vite build passed; **4 Vitest files, 70 tests passed**; oxlint passed. Smoke tested
  fixture API/proxy routes, browser evidence rendering, 360/768/1440px light/dark layouts, trust,
  topic fallback, detail, Emerging, offline ask, no external browser requests and owned-PID cleanup.
- Fixture-generator comparison and `git diff --check` pass. No fixture regeneration was needed.

E8's attribution bar (zero final citations failing OUTSIDE_MEMBER_SPAN) is scored AFTER the
change-12 two-pass run, not against these pre-rebuild cached labels. It is not claimed passed here.
The implementation's targeted checks pass; full-suite green remains blocked on permission to
update the out-of-scope enum assertion. No `run.json` was rebuilt.

## Review notes (Opus, high effort; orchestrator fixes)

Verdict: **PASS WITH MINORS**. What the reviewer checked:
- **Offline numbers:** recomputed on both datasets, they match: 18/32 and 22/35 prompts change; 3 and 4 verdict changes; 3 and 5 `OUTSIDE_MEMBER_SPAN` citations.
- **No-spans behaviour:** `verify()` without spans is byte-identical to HEAD on all 67 final labels.
- **Span helper:** across all 7,617 and 3,502 blocks there are 0 `None` spans and 0 round-trip failures.
- **Legacy runs:** both pre-rebuild `run.json` files still validate.

**Before the fixes:** with `test_contracts.py` still unchanged, the full suite failed only its enum assertion, which is outside the child's allowed files. The orchestrator then added `OUTSIDE_MEMBER_SPAN` to that assertion, and the full suite passed (979 passed, 1 skipped). This supersedes the "1 failed" line above.

Findings and what was done:
1. **MINOR: trailing whitespace.** A member quote that ends in whitespace would fail, because spans end at non-space text. **Fixed:** the span-containment test uses `quote.strip()`. `match_normalise` (S8) is unchanged, and a quote outside the member text still fails (new test).
2. **MINOR: a quote across an internal boundary of a wholly owned record failed.** The prompt shows the whole record, so the model cannot see the block boundaries. **Fixed:** `build_member_spans` merges adjacent member blocks into one raw span. A non-member or unmappable block always breaks the run, and the merged span must round-trip through `normalise`, or the blocks stay separate. At the verifier level a quote still has to lie inside ONE given span; the change is that contiguous member text now counts as one span. This decision is recorded in PLAN-012 §6. The offline numbers are unchanged after the fix (re-run: 3 and 5 failing citations, 3 and 4 verdict changes).
3. **NIT: a vacuous assertion in `tests/test_label.py`.** Its fixture texts are already normal, so `"NORMALISED" not in prompt` was always true. **Fixed:** the assertion is removed. The property is covered by `test_prompt_whole_record_bytes_and_partial_raw_blocks`.
4. **NIT: an empty record element could take a prompt slot.** **Fixed:** a record with no quotable member text is skipped, and the top-25 count only includes records shown. Real data has 0 such records, so prompt bytes are unchanged.
5. **NIT: layering.** `verify/` imports the pure `ingest.spans`, and `spans.py` repeats `drift_readout.block_quote`'s mapping without its 240-character cut. The two agree on all 11,119 blocks. `drift_readout` can reuse it later; this was left as is.

After the fixes:
- targeted pytest (verifier, spans, label, run artifact, groups, API, Streamlit, contracts, drift readout): 391 passed;
- ruff: clean.
The full suite and web checks were re-run before the commit.
