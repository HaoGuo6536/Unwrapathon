# E12 / E13 — Unwrapped and ransom-note evaluation

Date: 2026-10-23. PLAN-017 step 7, measurement only.
Measured commit: `48d5b78f646ab3f942a80f829e1c9eae3de479a9` on `main`.

## Scope and result

All four datasets' independently recomputed numbers match exactly. U2–U5 pass on all four; R1 and R4 pass; the frozen R2 sets confirm Spotify 15/16 and Hades 13/16. This is **not final E12/E13 acceptance**: U6, R3 and every deck sign-off wait for the owner. The literal frozen U1 input restriction is unmet; the membership-file wording amendment also waits for the owner. No semantic judgements have been filled in. **Update, same day:** the owner pack has since been scored (U6 fails on Hades only; R3 passes); see "Owner judgements" at the end.

Only this new record and `docs/records/2026-10-23-owner-review-e12-e13.md` were added to the repository. No production code, planning document, existing documentation or dataset was changed. No pipeline build, pull or rehearsal was run against repository data; no provider calls, installs, delegation or git mutations were made. Test fixtures and staleness mutations live outside the repository. The existing `PLANNING/.obsidian/` untracked directory was present before this task.

All scripts and detailed evidence are under RUN:
`C:/Users/Hao Guo/.claude/delegations/unwrap2-p017-step7-astra-1/`.
Paths beginning `RUN/` below mean that absolute directory.

### Protocol and provenance

- Predecessor: `C:/Users/Hao Guo/.claude/delegations/unwrap2-p017-astra-1/protocol.json`; verified SHA-256 `ad2cde75ab2b9f1bc21fd7bd534cc4ca5e83a244ee3a15b3b2dfcb1726418462`.
- This evaluation: `RUN/protocol.json`; SHA-256 `f68d9146e345dd2d58134fb78c565d905e38bc4f235aed169f14aff8f2f25784`.
- Frozen at `2026-10-23T12:00:08.321099+00:00`, before acceptance computation. `freeze.py` refuses replacement. The predecessor's acceptance bars, card rules, implementation conventions, 27 R1 cases, both 20-question R2 sets and fixed C8 question were copied unchanged. The new freeze also records input/source hashes, the exact U1 data rule, owner wording and reported-only lucky-dip questions.
- Evidence index: `RUN/evidence_manifest.json`; SHA-256 `c8f8ccea76c9e74b5de3cac9b2f89683595a3f4d53ed054a3c5b14cd060b4154`. It pins scripts, result JSON, logs, per-dataset outputs and fixture-smoke evidence. Dependency/scratch trees and the subsequently written final report/final-verification logs are not part of this compact index.
- Earlier evidence paths and hashes: `RUN/earlier_evidence_hashes.json`; SHA-256 `e394ccc0126f540cfb3925fdc217edc0e73027cdf0cdfd9ce4aebc52457b94c2`. This includes the step-1/2 R1 result and separate review recomputes, step-4 scorer/results, and step-5 handoff, mutation and real-data results. Earlier UI screenshots are historical evidence, not newly repeated four-dataset browser QA.

| Dataset | Source | Observed UTC window | Inclusive days | Stored records | Countable records | Eligible VERIFIED topics |
|---|---|---|---:|---:|---:|---:|
| `spotify_90d` | Google Play Spotify reviews | 2026-07-23–2026-10-20 | 90 | 38,628 | 37,125 | 11 |
| `steam_1145360` | Hades | 2026-07-24–2026-10-23 | 92 | 1,313 | 1,308 | 21 |
| `steam_2246340` | Monster Hunter Wilds | 2026-07-25–2026-10-23 | 91 | 2,664 | 2,657 | 18 |
| `gplay_com_google_android_youtube` | Google Play YouTube app reviews, not YouTube comments | 2026-09-23–2026-10-22 | 30 | 21,138 | 20,664 | 22 |

## Bar table — per dataset

`FAIL*` means only the literal frozen U1 data-source clause fails; numeric comparisons pass. It is not a numerical defect and is not silently waived. It is a PLAN-017 wording conflict only: SPEC-001 §2.6 E12 asks for an independent script and has no records-and-raw-only clause. `PENDING` is unscored owner judgement, not PASS or FAIL. `N/A` is outside the frozen gate or has no eligible denominator. Shared R1/R4 and synthetic U3 results are shown for applicability, not multiplied into separate dataset executions.

| Bar | Spotify | Hades | Monster Hunter Wilds | YouTube |
|---|---|---|---|---|
| U1 — exact numbers / literal input rule | Numeric PASS 37/37; 44/44 dictionary fields. Frozen wording FAIL* | Numeric PASS 38/38; 44/44 fields. Frozen wording FAIL* | Numeric PASS 38/38; 44/44 fields. Frozen wording FAIL* | Numeric PASS 37/37; 44/44 fields. Frozen wording FAIL* |
| U2 — quote verification / visible status | PASS 21/21 spans; 8/8 cards honest | PASS 20/20; 8/8 | PASS 22/22; 8/8 | PASS 13/13; 8/8; C8 withheld |
| U3 — synthetic withholding | PASS 4/4 scenarios, 3 tests, shared | PASS same suite | PASS same suite | PASS same suite |
| U4 — window honesty | PASS 8/8 titles; 90 days | PASS 8/8; 92 days | PASS 8/8; 91 days | PASS 8/8; 30 days |
| U5 — byte rebuild / changed pins | PASS identical; 12/12 mutations dropped | PASS identical; 13/13 dropped | PASS identical; 12/12 dropped | PASS identical; 12/12 dropped |
| U6 — owner quote relevance (judged by Claude for the owner, see the last section) | PASS 21/21 on-topic | **PASS 19/20 = 95% after step 8** (was FAIL 16/20; Deviation 5, not blind) | PASS 22/22 | PASS 13/13 |
| Deck sign-off, part of U6 | approve | approve after step 8 (was do not approve) | approve | approve |
| R1 — deployed fragment adversaries | PASS 24/24 bad, 11/11 good, shared | PASS same suite | PASS same suite | PASS same suite |
| R2 — frozen answerable questions | PASS 15/16 = 93.75% | PASS 13/16 = 81.25% | N/A: no frozen R2 set | N/A: no frozen R2 set |
| R3 — owner whole-note faithfulness (judged by Claude for the owner) | PASS 16/16 faithful | PASS 14/14 | PASS 1/1 | N/A: 0 VERIFIED notes; not a pass |
| R4 — UI honesty | PASS 3/3 clauses, shared vitest + smoke | PASS same suite | PASS same suite | PASS same suite |
| R5 — reported only | Median 8 fragments; 1 stored retry; 3 lucky probes; humour mean 1.38 | Median 5.5; 3 retries; 3 probes; humour mean 1.36 | 8 fragments; 0 retries; 3 probes; humour 2 | 2 fragments in PARTIAL C8; 1 retry; 3 probes; no eligible humour form |

## E12 methods and counts

### U1 — independent numeric oracle and wording amendment

`RUN/u1_independent.py` imports neither `unwrapathon.report.unwrapped` nor `review_meta`. The numerical oracle derives counts and metadata from `records.jsonl` and raw files declared in `dataset.json`, joined by literal `(source_type, external_id)`. Invalid/conflicting fields become null; missing raw joins would be uncomputable, never filled from the sidecar. No raw join is missing here. Steam minutes are converted to hours without rounding. `near_duplicate_of is None` defines countability. Dates are UTC and the observed window is inclusive.

`themes.jsonl`, `groups.jsonl` and final `labels.jsonl` supply topic membership and label eligibility; the existing model-free span mapper/verifier rechecks that eligibility. This is independent numerical recomputation, not an independent implementation of the verifier itself. `run.json` is used only for an auxiliary inclusion check that all eligible members are actually served. `review_meta.json` and `unwrapped.json` are comparison targets, never oracle fallbacks.

Every key of every card's `numbers` dictionary is compared with exact equality, including diagnostic numbers on withheld cards. No tolerance, formula change or threshold tuning was used. Across all four datasets: 150/150 numeric fields and 176/176 complete dictionary fields match. Each full observed window also matches. C8's numbers dictionary is empty; its served verification counts are checked under U2. The additional fixed-parameter audit passes 42/42 fields per dataset (168 total), including booleans/nulls as stored. All 63,743 review-metadata records match the independently joined raw metadata.

The frozen C4 signed-excess rule, both floors (20 and 1.5×), hierarchy promotion and version tie-break are preserved. C5/C6 ranking, review-level privacy exclusions and raw-length/ID tie-breaks are preserved. C7 uses floor(days/3) UTC outer thirds, 20 last-third members, 1.5× growth and the frozen zero-baseline convention. This run did not tune any card to improve its score.

**Needed owner wording amendment:** replace “reading only `records.jsonl` and the raw files” with permission to read `dataset.json` for raw-file resolution and `themes.jsonl`, `groups.jsonl`, final `labels.jsonl` for membership/VERIFIED eligibility, while deriving all counts and metadata independently from records/raw. Permit `run.json` only for the auxiliary deployed-membership check, not numeric values. Sidecars remain comparison targets. SPEC-001 §2.6 E12 has no records-and-raw-only clause; the conflict is in PLAN-017 §5 U1 and the protocol copied from it, so the spec-level bar passes. Without this amendment, literal U1 is FAIL despite exact numbers; neither this task nor the frozen follow-up protocol approves the amendment on the owner's behalf. The owner pack has a blank decision line. No PLAN or SPEC was edited.

The plan's illustrative “today” columns predate countable near-duplicate exclusion and are not acceptance targets: for example Spotify's positive praise-topic members are 5,067, not the illustrative 5,967. The earlier independent review reached the same relevant counts. Its semantic concerns are not converted into owner marks here.

Evidence: `RUN/u1_results.json` SHA-256 `b0a72956bd19b7839fdca81a563eb929f88529b42359a4f2bd4dc9dc914f9ec2`; per-dataset `u1.json`, `independent_scopes.json`, `independent_topics.json`; `parameter_checks.json`.

### U2 — actual served cards, including C8

Used `create_app` and FastAPI `TestClient`, no live client or live embedder, with outbound connects blocked. The saved `served_unwrapped.json` includes the real `compose_c8` overlay, not just the stored placeholder. Ordinary quotes are rerun through `verify` with independently reconstructed card scopes and member spans. Served C8 fragments are rerun through `verify_fragments`, both against the stored ordered pool and independently reconstructed theme spans, with record dates and any question window checked. Served verdict/count/explanation objects match the fresh verifier outputs.

| Dataset | Ordinary quotes passing | Shown C8 fragments passing | Total shown spans | Card statuses |
|---|---:|---:|---:|---|
| Spotify | 13/13 | 8/8 | 21/21 | C1–C4 and C8 VERIFIED; C5 PARTIAL; C6/C7 withheld |
| Hades | 14/14 | 6/6 | 20/20 | C1–C3, C7/C8 VERIFIED; C5/C6 PARTIAL; C4 withheld |
| Monster Hunter Wilds | 14/14 | 8/8 | 22/22 | C1–C3, C7/C8 VERIFIED; C5/C6 PARTIAL; C4 withheld |
| YouTube | 13/13 | 0 shown | 13/13 | C1–C3/C7 VERIFIED; C5 PARTIAL; C4/C6/C8 withheld |

All six shown C5/C6 single-quote cards are deliberately PARTIAL under S8's ≥3-passing-quotes VERIFIED minimum, with reasons; a passing quote does not upgrade the card. YouTube's cache has a PARTIAL two-fragment C8 answer, so `compose_c8` withholds it with “The fixed-question rehearsal is PARTIAL, not VERIFIED.” Those two unshown fragments do not enter U6 or R3. No shown card is REJECTED.

Across the four served decks: 76/76 shown spans pass. This establishes attribution, not on-topicness or whole-note faithfulness.

Evidence: `RUN/backend_results.json` SHA-256 `43ee79d8c8f214076d8eb10b175fc853b133c0b7d7202c78ebf3eb4f57b2c405`; per-dataset `served_unwrapped.json`, `served_meta.json`, `backend_results.json` and `validated_answers.json`.

### U3 — synthetic cases

The existing tests exactly cover the four requested scenarios; all were run in the full suite, with no altered fixtures:

| Scenario | Existing test in `tests/test_unwrapped.py` | Result |
|---|---|---|
| Unrated source withholds C2–C6 | `test_u3_unrated_source_withholds_c2_through_c6` | PASS |
| Flat series gives “Nothing broke” | `test_u3_flat_series_and_nonsteam` | PASS |
| Non-Steam withholds C6 | `test_u3_flat_series_and_nonsteam` | PASS |
| Tiny data does not pad evidence | `test_u3_tiny_never_pads_and_partial_topics_ineligible` | PASS |

Tiny-data qualification: frozen C1 is the “never withheld” exception. The two-record fixture leaves C1 REJECTED with zero quotes; C2/C7 withhold, and no evidence is padded. This does not assert the synthetic C1 is VERIFIED or conceal the exception behind the aggregate 4/4 result.

The flat-series fixture exercises only the excess-below-20 path; the lift-below-1.5× path is shown by the real MHW and YouTube decks, not by a fixture. Evidence: `RUN/u3_results.json`, `pytest-junit.xml`, `pytest_summary.json`.

### U4 — real windows

All 32 stored/served card titles contain the actual window endpoints and name no longer duration. C4 period bounds are inside the window. None of these 30–92-day datasets receives an “of <year>” title. The ≥300-day/year rule and cross-year formatting also run in the existing test suite. The owner pack uses deployed React date/title formatting, including C4's period title and visible full-window header, rather than inventing alternate prose.

### U5 — determinism and stale-input rejection

Each dataset's deck was rebuilt **in memory**, serialized exactly as the writer does, and compared to the original bytes; all four match. The saved result records lengths and both SHA-256 values. This is a deterministic stored-output check; C8's live overlay is intentionally separate.

For each dataset, copied inputs into `RUN/staleness/<slug>/`, relocated raw paths and repinned only that relocation in the scratch artifacts. The relocation changed only `dataset.json`; a baseline API 200 was proved before mutation. Each pinned file was changed independently by appending a newline, and the `embedding_sha256` semantic pin was changed separately in scratch `run.json`. Every mutation made `/unwrapped` return 404 and `/topics` metadata disclose a `FALLBACK: unwrapped:` entry. Each mutation was then restored only in scratch. No hardlinks or repository-data writes were used.

Common pins: `records.jsonl`, `themes.jsonl`, `groups.jsonl`, `labels.jsonl`, `run.json`, `dataset.json`, `block_ids.txt`, `block_embeddings.npy`, `embed_stats.json`, `review_meta.json`, `embedding_sha256`, plus every declared raw file. Hades has two raw files; the others have one. Result: Spotify 12/12, Hades 13/13, MHW 12/12, YouTube 12/12, total 49/49. These are startup-loader mutations, not a claim of hot reload in an already running process.

`ransom_cache.json` is a serve-time C8 dependency, not one of the stored deck's pins. Its entries are separately revalidated by the cache loader; the U5 count is the actual stored-deck pin set, not a fabricated extra cache pin.

Evidence: `RUN/staleness_results.json` SHA-256 `04e718dc52c2061a506f8aa35542080b55b258b6af8e735b8bcab3eb5ddc4087`; per-dataset mutation logs and JSON.

## E13 methods and counts

### R1 — frozen set plus Deviation 1

The first 27 deployed test-case IDs/expected reasons were asserted equal to the predecessor's frozen `r1_cases`. The deployed `verify_fragments` was invoked directly, and actual reasons—not merely rejection booleans—were compared.

| Set | Bad caught | Good passed | Result |
|---|---:|---:|---|
| Original frozen set | 19/19 | 8/8 | PASS; confirms steps 1–2 |
| Deviation 1 addendum | 5/5 | 3/3 | PASS |
| Combined | 24/24 | 11/11 | PASS |

Added bad cases: `contraction_cut_end`, `contraction_cut_start`, `curly_contraction_cut`, `hyphen_cut`, `combining_mark_cut`; all return `NOT_WORD_ALIGNED`. Added good cases: `contraction_whole_good`, `hyphen_whole_good`, `spaced_dash_good`; all pass. The frozen suite also retains its whitespace/curly-quote, NFC, pool/window, fused-record, member-span, ID and short-fragment checks.

Evidence: `RUN/r1_results.json` SHA-256 `c955c5cb05f268eb0b1cbd0968563162672d80eae0bf7dbc9042545b3e7c3ce2`; every input and actual verifier result is saved.

### R2 — independent rescore through the API loader

`measure.py` has its own counting path; it does not import or call step 4's `score_r2.py`. It calls the deployed `ransom.validated_cache`, the same loader used by the API, then indexes the unchanged frozen questions. All stored entries survive revalidation: 21/21 Spotify, 21/21 Hades, 1/1 MHW, 1/1 YouTube. VERIFIED answers' fragments are independently rechecked for provenance/window as well.

- Spotify: 15/16 answerable VERIFIED (93.75%), PASS. Only W04 is PARTIAL, two fragments.
- Hades: 13/16 (81.25%), PASS. T03 is PARTIAL, one fragment; T12 PARTIAL, two; W04 is REJECTED with `NO_FRAGMENTS`, zero fragments.
- This confirms, rather than refutes, step 4's 15/16 and 13/16. Hades sits at the minimum integer passing count for the ≥80% bar.
- Off-topic O01–O04: 4/4 Spotify and 4/4 Hades return `NO_FRAGMENTS`; zero retries. These are reported outcomes, not additional failures or members of the 16-answerable denominator.
- C8 is additional to each frozen 20-question set and is not counted in R2. Only C8 was rehearsed for MHW/YouTube; inventing 20-question coverage for them would change the protocol. Their R2 is N/A.

The current task makes **zero** new Gemini/Anthropic calls. Stored attempts and latency describe earlier rehearsals, not calls made during this evaluation.

Evidence: `RUN/r2_prior_comparison.json`, `backend_results.json`, per-dataset `validated_answers.json` and `backend_results.json`.

### R3 / U6 / deck sign-off — owner pack, not machine scores

The new owner pack contains all eight cards per dataset, including withheld reasons, deployed title/headline/claim text and every actually shown quote with literal record ID and UTC date. It has 76 blank quote judgements: 21 Spotify, 20 Hades, 22 MHW, 13 YouTube. Repeated quote occurrences on different cards are judged separately. Four deck sign-off lines are blank.

R3/R5 contains every VERIFIED rehearsed note: 16 Spotify (15 frozen-set answers plus C8), 14 Hades (13 plus C8), one MHW C8, zero YouTube. All 31 questions and 215 fragments are preserved in order, with blank whole-note faithfulness, humour 1–3 and notes columns. No ID ledger is duplicated in this section. Full record context and per-note attribution remain in RUN. The faithful column's header is explained: yes = faithful/no added claim; no = the note claims something its source reviews do not say.

`validate_pack.py` compared every U6 quote/record/date, title/headline/claim, R3 question and ordered fragment against served outputs and raw context. It also checked the frozen owner header, four blank sign-offs, all 31 blank note rows and the blank U1 amendment decision. All passed. This is a transcription check, not owner judgement.

Evidence: `RUN/owner_source_context.json` SHA-256 `c30a6965943c287915f3a3bac72d00e44ebb681be72605a6a7ad2c1784079b59`; `owner_pack_validation.json` SHA-256 `6f53368d6e39425fca0aa039191ed396f43af8b7df3aa1e4885e1824dace6031`.

### R4 — UI honesty

All three clauses pass the unchanged frontend tests and fixture browser smoke. These are shared renderer-contract tests, not four separate real-dataset visual sign-offs.

| Clause | Direct test evidence |
|---|---|
| No failing fragment is a ✓ tile | `web/tests/ransom.test.tsx:9`, “shows %s fragments under S8, separately from all failed candidates”, for VERIFIED/PARTIAL/REJECTED; excludes failed text and gates ✓. `web/tests/unwrapped.test.tsx:46` checks card S8. Browser smoke's “mocked R4 attacks” repeats failed-candidate assertions. |
| Fallback text never becomes tiles | `web/tests/ransom.test.tsx:46`, “NO_FRAGMENTS is plain text with nearest topic links, never a tile”; `:83`, “a ransom 503 is plain actionable text, never a tile or stale answer”. `web/tests/unwrapped.test.tsx:33` (indirect support) suppresses withheld C4/C8 claims/quotes/notes. Smoke checks real fixture 503 and mocked abstention. |
| The “order is the bot's” disclaimer appears on every note | `web/tests/ransom.test.tsx:29` asserts `NOTE_DISCLAIMER` for all verdicts; `:57`/`:66` checks live/cache and lucky-dip presentation. `web/tests/unwrapped.test.tsx:22` checks the embedded C8 note. Browser smoke checks the disclaimer in the mocked deck/ransom contract. NO_FRAGMENTS is an abstention, not a note, and intentionally has no disclaimer. |

Full vitest: 111/111 tests in 7/7 files. Fixture smoke: all assertions pass, covering 360/768/1440 px light/dark, reduced motion, record route, withheld C4, C8, failed fragments, 404/503 fallbacks and no uncaught browser errors. External browser requests are disallowed. Its real fixture lacks a deck and uses 404→Topics; C8/ransom adversarial rendering uses explicitly mocked contract payloads. These mocks are UI tests, not substituted measurement data.

Streamlit parity also passes in full pytest: `test_ransom_ui_s8_failures_and_numbered_sources` for all three verdicts, `test_ransom_lucky_fallback_and_offline`, `test_unwrapped_tab_withheld_c4_c8_and_s8`, `test_ransom_compact_captions_and_abstention_are_not_rejected_notes`, and local-only lucky-dip loading coverage. Step-5 mutation evidence is cited as historical; its mutation campaign was not rerun or claimed as new here.

Evidence: `RUN/v2-npm-test.log`, `v2-fixture-smoke.log`, `fixture-smoke-v2/`, `pytest-junit.xml`, `checks-node-v2.json`.

### R5 — reported-only runtime and note measurements

Stored rehearsal summaries include C8 and all frozen questions. Fragment medians exclude empty abstentions but include PARTIAL notes. Latency is the historical sum of attempt latencies per question, including an attempt producing an abstention; these are not current API timings.

| Dataset | Nonempty notes / stored questions | Fragment range; median | Stored retries / attempts | Historical latency median / max, seconds | Ranking |
|---|---:|---|---:|---:|---|
| Spotify | 17/21 | 2–8; 8 | 1/22 | 4.756 / 13.879 | blocks 21/21; centroid 0 |
| Hades | 16/21 | 1–8; 5.5 | 3/24 | 4.079 / 7.199 | blocks 21/21; centroid 0 |
| MHW | 1/1 | 8; 8 | 0/1 | 5.720 / 5.720 | blocks 1/1; centroid 0 |
| YouTube | 1/1 | 2; 2, PARTIAL | 1/2 | 5.585 / 5.585 | blocks 1/1; centroid 0 |

Full per-note arrays, attempt counts and exact latency values are retained in `backend_results.json`. Humour has no pass bar and remains blank for the owner.

#### Offline lucky dip — three frozen probes per dataset

The Spotify/Hades probes are predecessor T01/W01/O01. MHW/YouTube use the fixed C8 question plus predecessor Spotify O01/O04, selected in this evaluation's freeze before inference. No new R2 set is implied. Local embedding weights loaded offline; no provider client was supplied. First model load: 5.393 s, reused thereafter.

| Dataset | Probe IDs | Instrumented wall seconds, in order | Result |
|---|---|---|---|
| Spotify | T01, W01, O01 | 0.931, 0.461, 0.765 | all 3 HTTP 200, VERIFIED, four distinct sentences |
| Hades | T01, W01, O01 | 0.112, 0.071, 0.082 | all 3 same |
| MHW | C8, O01, O04 | 0.164, 0.226, 0.231 | all 3 same |
| YouTube | C8, O01, O04 | 0.203, 0.435, 0.226 | all 3 same |

Across 12 probes: 48/48 fragments reverify, four distinct normalized sentences per note, no checklist-opening fragment, no retries/provider calls, block ranking 12/12, centroid fallback 0. Unlike live rehearsals, lucky dip returned a note on each off-topic probe; this is extraction behaviour, **not relevance or faithfulness evidence**. These timings include the request plus an extra local encode/retrieval and verification performed by the probe; they are not isolated endpoint latency or a cold-start SLA. Returned notes and question text are in the evidence, not just counts.

Evidence: `RUN/lucky_results.json` SHA-256 `3c53ef429b02a3ccc250f238aa16001e2f0b0bcb7789a7072dd1ed7baa5f53cc`.

## General checks and execution safeguards

| Check | Result | Evidence |
|---|---|---|
| Full pytest | PASS: 1,693 passed, 1 skipped, 0 failures/errors; 20 warnings; 200.55 s pytest duration | `pytest.log`, `pytest-junit.xml`, `checks-python.json` |
| `ruff check src scripts tests` | PASS, zero diagnostics; `--no-cache` prevents repository cache writes | `ruff.log` |
| `npm test` | PASS, 111 tests / 7 files | `v2-npm-test.log` |
| `npm run build` | PASS, TypeScript and Vite; 43 modules transformed | `v2-npm-build.log` |
| `npm run lint` | PASS, exit 0, zero diagnostics, real `web/` working directory | `npm-lint-real-web.log`, `checks-lint-real.json` |
| `npm run test:smoke` | PASS, fixture HTTP/browser assertions and server cleanup | `v2-fixture-smoke.log` |
| ast-grep repo rules | PASS: zero `sys.path.$M($$$)` calls in `src/ scripts/`; zero `import anthropic` under verifier; zero provider/model imports under verifier; zero UT-DOM/FGDN/EGKS imports | `ast_rules_summary.json`, `ast-*.log` |

The skipped test is `tests.test_label_live::test_label_live`, requiring `RUN_LIVE_TESTS=1`; it was deliberately not enabled. The warnings are UMAP precomputed-neighbour-index limitations and scikit-learn's future `copy` default, not failures. AST import inspection covered 18 verifier import statements and 999 import statements under `src/ scripts/`; the explicit no-match searches exit 1 as documented, not as a failed rule.

Python used the repository `.venv/Scripts/python` with empty `PYTHONPATH`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` and bytecode disabled. Pytest cache was disabled and temporary/JUnit output redirected to RUN; Numba cache was isolated there. Python audit guards blocked external connects, actual repository `.env` reads, and repository writes. Node used installed local dependencies, without installation or external fetches. The browser forbade external requests; fixture backend/offline mode used no model client.

To honor the repository's two-file write limit, npm test/build/smoke ran in a byte-verified copy at `RUN/web-sandbox-v2/web/`, with source/dependency hashes recorded in `node-v2-source-dependency-equivalence.json`. Only non-writing lint ran in the real `web/` directory. The fixture runner started its own API/Vite on free ports 60728/60729, then stopped PIDs 8916/9272 and verified both ports released. The earlier failed sandbox runner also cleaned its owned processes. Windows Job Object accounting reports zero active descendants after every tracked command; no unrelated server was stopped.

Two harness failures are preserved, not erased:

1. The first Node sandbox copy incorrectly excluded package-internal `dist` directories, causing its npm commands to fail. A new `web-sandbox-v2` retained dependency `dist` files and checked copied-file hashes before the successful test/build/smoke runs. Original `npm-*.log`/`fixture-smoke.log` and `checks-node.json` remain.
2. Sandbox-v2 lint scanned dependency/build output because it lacked the parent repository `.gitignore` context. That lint failure is retained in `v2-npm-lint.log`; it is not the accepted result. Unchanged `npm run lint` in real `web/` is the authoritative clean run. No source or lint rules were changed to obtain it.

`preservation.json` verifies all frozen dataset-input hashes unchanged (16/17/16/16 entries, including absent optional entries), zero source-hash changes, and zero path/size/mtime changes across all 12,863 files under `data/`. Hash verification covers the actual frozen inputs; the broader data-tree inventory is a metadata check, not a claim that every unrelated data file was content-hashed. SHA-256: `2a92aede2f3f19e436c82285ec303c0174c3f7fa287492c7dd2a69ac54abff7e`.

## Changes since the predecessor freeze — disclosed, not new tuning

All are already recorded in PLAN-017 §9 and are measured as deployed:

1. **Deviation 1:** word boundaries now include internal apostrophes/hyphens and combining marks (the eight additional R1 cases above). C5's URL exclusion no longer treats missing-space text such as `app.Anything` or bare domains as URLs. Raw-file pin keys are data-root-relative, avoiding local usernames/absolute paths in artifacts. The initial review recorded unchanged card content after those fixes.
2. **Deviation 2:** answers gained `topic_ids` and source `lucky_dip`; requests gained `mode` with default `live`. `FragmentRecord.block_spans` aligns spans to block rows. Ransom alone permits embedding-file fallback with an explicit FALLBACK while content/embedding identity remain mandatory; `/unwrapped` stays strict. Empty first answers are never retried, and retry prompts permit abstention. Prerun retains a servable entry over a failed rerun and stores both attempts in the audit. Dimension mismatch produces a fallback. This explains zero retries for the stored off-topic abstentions; it does not change R2's denominator or threshold.
3. **Deviation 3:** served C8 replaces its build-time placeholder fallback; a shown note has no leftover placeholder, while withheld C8 names its reason. Missing-or-stale rehearsal wording no longer misleadingly says only “No rehearsal.” The pipeline default is `--until unwrapped`, partial runs retain only their executed timing stages, and S10 documents the serve-time overlay. No pipeline was executed against real data here.
4. **Deviation 4:** lucky dip walks ranked spans until it has four distinct sentences and skips checkbox/tick-opening template lines, instead of simply taking the four closest spans. All 12 current probes report the deployed behaviour, with no threshold tuning.
5. **Step-3 integration:** model-free `unwrapped` follows report; C8 is filled only at API startup from the validated VERIFIED fixed-question cache; unset `Card.note` remains omitted to preserve old artifact bytes. Stored-deck determinism and served C8 verification were therefore scored separately.
6. **Step-4 rehearsals:** the caches supply the frozen question answers and C8; the earlier live counts were not rerun. MHW/YouTube have only the later C8 rehearsals (VERIFIED/PARTIAL respectively).
7. **Step-5 UI:** Unwrapped landing route and 404→Topics fallback, React/Streamlit deck and ransom presentation, evidence routes, withheld-driver suppression, plain `NO_FRAGMENTS`, hover/focus provenance plus hidden accessible lists, human topic labels/dates/metrics, C4 period headline, phone navigation, and one C8 badge are deployed. The owner pack uses that presentation; numerical comparison still targets exact stored values rather than rounded headline text. Cosmetic nearest-topic monospace styling noted in §9 is not an E12/E13 gate.
8. **This evaluation's procedural differences:** U1's membership-file amendment remains unapproved; R5 adds reported-only frozen probes on the two newer datasets; npm write-producing checks are isolated in a hash-equivalent sandbox; the two harness failures above remain visible. No acceptance threshold, question set, fixture or production code changed.

## CPU time and limitations

Host: Windows 11, Python 3.13.7, AMD Ryzen 9 9950X3D, 16 physical cores / 32 logical processors (`RUN/hardware.json`). CPU figures are summed CPU seconds, not elapsed wall time. Python measurements use `process_time` across threads; command measurements use Windows Job Object user+kernel CPU including descendants.

| Workload | Measured CPU seconds | Wall seconds |
|---|---:|---:|
| Independent U1 recomputation | 4.141 | 4.146 |
| Backend U2/U4/U5 rebuild, R1/R2/R5 cache scoring | 28.156 | 28.418 |
| Scratch staleness campaign | 43.625 | 45.102 |
| Offline lucky probes, local model load and checks | 93.078 | 17.124 |
| Full pytest, including descendants | 285.813 | 203.822 |
| Ruff | 0.313 | 0.108 |
| Successful v2 npm test | 9.125 | 1.649 |
| Successful v2 npm build | 3.172 | 1.683 |
| Successful v2 fixture smoke | 6.609 | 4.585 |
| Authoritative real-web lint | 0.219 | 0.295 |

Total over **all tracked workloads**, including AST checks, both failed harness runs and junction commands: **485.28125 CPU seconds (8.088 minutes)**. Summed workload wall time is 314.679 s; tasks overlapped, so it is not session elapsed time. It excludes planning, initial hashing, sandbox copies, report/audit generation and most Python interpreter/import startup. It is measured workload CPU, not an invented complete-session total. Full accounting: `RUN/cpu_summary.json`, SHA-256 `f90894e7aac840d78a0dbd440359a0702f8a6f07d1b7a1689f0ecd53cf0cb734`.

Other limitations: no live-provider quality/latency retest; no fresh four-dataset real-browser screenshot campaign; no new independent-model review (delegation was forbidden); R3/U6 cannot be inferred from exact provenance; the two newer datasets have no frozen R2 denominator; YouTube has no VERIFIED note for R3. All four decks still require owner sign-off. The literal U1 input wording requires an owner decision, even though the independently recomputed numbers are exact. The independent review is the last section.

## Independent review

**Opus (high effort), 2026-10-23: ACCEPT WITH CORRECTIONS.** No wrong number, failed quote, or claim to U6, R3 or the deck sign-off was found.

- **Pre-registration.** The protocol was frozen before any computation and links to `ad2cde75…`. All 65 input hashes and 133 manifest entries still match.
- **U1.** A plain-JSON oracle that shares no code with `unwrapathon` matched 200 card values on all four datasets: counts, shares, C4's period, excess, driver and version, the C5/C6 picks and C7's growth. The worker's U1 script does not import `report.unwrapped` or `review_meta`, even transitively.
- **U2 and U4.** All 76 served spans pass `verify` or `verify_fragments` against scopes and member spans rebuilt by the reviewer, and all 32 titles are window-honest.
- **U5.** Rebuilds are byte-identical, and stale pins give 404 with a FALLBACK.
- **R1 and R2.** R1 is 24/24 bad caught and 11/11 good passed. R2 through `validated_cache` is Spotify 15/16 and Hades 13/16, with all 8 off-topic questions abstaining.
- **Owner pack.** It is verbatim: 76 rows, 31 notes and 215 fragments, with every owner cell blank.

**Correction applied:** SPEC-001's E12 has no records-and-raw-only clause, so U1's `FAIL*` is a plan-wording conflict only (lines 33 and 62). The optional notes on U3's flat-series path and the indirect R4 citation were also applied.

**Risks noted:** the faithful column's yes/no polarity (now restated in bold in the pack), and R3's source context living outside the pack.

The reviewer's scripts are in `RUN/review/`: `my_u1.py`, `my_u2.py`, `my_u5.py`, `my_r2.py` and `my_pack.py`.


## Owner judgements (2026-10-23)

Hao Guo asked Claude to score the owner pack on the owner's behalf. An Opus agent (high effort) filled
every U6, deck sign-off, R3 and humour cell of `2026-10-23-owner-review-e12-e13.md`, reading each
R3 fragment against its full source review in `RUN/owner_source_context.json`. Claude checked
that only judgement cells changed (no quote, date or ID differs from the blank pack) and
recounted the tallies from `judgements.json` (SHA-256 `7a64742a6086f1a3fd18ab8c00f8149416efde84a1fba175ac17839003893b89`,
kept in `C:/Users/Hao Guo/.claude/delegations/unwrap2-owner-judge-e12/`). The U1 amendment line
records Hao Guo's own approval (`688dee0`), not a judgement by Claude.

| Dataset | U6 on-topic | Deck | R3 faithful | Humour mean (reported) |
|---|---|---|---|---|
| Spotify | 21/21, PASS | approve | 16/16, PASS | 1.38 |
| Hades | **16/20 = 80%, FAIL** (bar 90%) | **do not approve** | 14/14, PASS | 1.36 |
| Monster Hunter Wilds | 22/22, PASS | approve | 1/1, PASS | 2 |
| YouTube | 13/13, PASS | approve | no VERIFIED note | — |

**The four Hades quotes judged off-topic:**
- C2 (top complaint, "RNG and Grind In Dialogue and Questlines"), `a1c56267`: "the gameplay is
  very repetitive and monotonous", with no RNG, dialogue or quests.
- C2, `57a79cd3`: about combat ("The fighting gameplay is one of the worst parts").
- C5 (most dramatic review, topic "Skill-based difficulty and customizable run modifiers"),
  `9f322af4`: a complaint that upgrades are worthless, and the quote is cut mid-phrase ("lose a
  lot of") because `cut_quote` falls back to a word boundary when no sentence ends within 200
  characters.
- C7 (fastest riser, "Addictive and Highly Replayable Gameplay"), `14c0e0cc`: "I highly
  recommend this game.", which is generic.

The judge called C2's first quote and C5's quote borderline. With only the two clear misses,
Hades would be 18/20 = 90% and pass. The judge also found C2's topic label broader in its wording
than its 21 negative members, most of which are generic repetition complaints.

**Noted, not failing:** YouTube's C7 shows 194.91× growth from 2 first-third reviews (shown as
0.0%); Spotify's C5 quote opens with an offline bug rather than its shuffle sentence. R3's 31/31
may look generous: whole verbatim sentences are hard to make unfaithful, and the riskiest
fragments (context-dependent "it", a dropped "if you go with the paid option") were read
against their sources and judged not to add a claim.

**E12 result:** U1–U5 pass on all four datasets; U6 passes on Spotify, Monster Hunter Wilds and
YouTube and **fails on Hades**. **E13 result:** R1, R2, R3 and R4 pass on every dataset that has
a denominator. The owner decides how to close Hades' U6 (`2026-10-23-owner-review.md`).

## Step 8 and the Hades re-judge (2026-10-23)

The owner chose option (b) for Hades' U6 fail: fix the model-free quote choice, then re-judge.
PLAN-017 step 8 (`e90f5ae`) ranks fill quotes by closeness to the topic's verified citations,
requires 6 words with letters on C1–C7, prefers whole sentences in `cut_quote`, and has C5/C6
show the claim-nearest member block. Rerunning the `unwrapped` stage changed only four Hades
quotes. Every other deck's quotes, and every number, scope, title and verdict, are unchanged.

**U1–U5, re-scored** with copies of this record's scripts
(`~/.claude/delegations/unwrap2-p017-step8-sol-1/`): PASS on all four datasets. An Opus code
review (ACCEPT WITH CORRECTIONS) recomputed the quotes, scopes and byte-identical rebuilds with
its own scripts. Its one code bug and six test gaps were fixed, with the decks unchanged.

**U6, Hades, re-judged** by an Opus agent at the owner's request, on the same strict standard
(`unwrap2-owner-judge-e12-rejudge/judgements.json`, SHA-256
`0cf2250c0bdd67543c76e4ed18d3faf375abcc7f7634949b7e0385643db359c1`):

| Card | New quote (record) | On-topic? |
|---|---|---|
| C2 | "…I'm not sure that grinding to complete the main story is great game design to" (`cafa724a`) | yes (cut mid-phrase: its span has no whole sentence) |
| C2 | "I really don't know why people think this game is as great as they say it is." (`a809abcb`) | no (generic) |
| C5 | "Obviously, that loop isn't for everyone, but this game is way more focused on you getting better skill-wise." (`9f322af4`) | yes |
| C7 | "One of the best and most replayable games of all time" (`8280ef6c`) | yes |

The other 16 quotes are byte-identical to quotes judged on the same card, so their verdicts
carry over: **19/20 = 95%, PASS; deck approved.** The margin is narrow: two carried-over quotes
were borderline in the first judgement, and flipping both would give 17/20.

**Deviation 5.** The quote rule was changed after U6 was scored, to fix what U6 found, so this
pass is not a blind measurement. The change is model-free and touches no number.

**Final result.** E12: U1–U6 pass on all four datasets, with Hades' U6 after Deviation 5. E13:
R1–R4 pass on every dataset with a denominator (YouTube has no VERIFIED note for R3).
