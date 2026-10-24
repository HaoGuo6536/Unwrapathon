# PLAN-012 change 8: teacher set and detector 9a

## Scope and pre-registration (before the first dry run)

Recorded 2026-10-21, against HEAD 108593c. This implements selection and teacher
annotation, not boundary/polarity students, cutting, membership changes or E8.
No live API calls are authorised in this execution. No .env access is authorised.
The orchestrator will run the live command and obtain the owner's batched sign-off.

The spotify_90d records, themes, labels and block embeddings are PRE-rebuild inputs.
Only the detector-enriched selection half depends on these pre-rebuild groups.
Raw review texts and their annotations remain valid across the pending rebuild.
The script fingerprints all five inputs plus embed_stats.json, and refuses to
silently change a frozen selection when inputs or selection parameters change.

### Detector 9a v1 (fixed before measurement)

- Candidate gaps are starts of whitespace-delimited words after the first word,
  indexing `content` (Python Unicode code-point offsets). No semantic word lists.
- For a gap after k of n words, fast score = P + min(k, n-k)/n. P is 1 if the
  final non-whitespace character before the gap has Unicode punctuation category,
  otherwise 0. This is a sentence/clause punctuation prior plus a balance prior,
  NOT token-state dissimilarity. Sort descending by score, then ascending offset;
  retain at most eight gaps. Even unpunctuated reviews have candidates.
- Load the current final labels, recheck their citations with the existing verifier,
  and call `group_themes` at its fixed 0.45 cut. No group-labelling API calls.
- Let u_b be the L2-normalised stored block vector, and mu the mean of u_b over
  ALL stored corpus blocks (including noise and non-countable evidence).
  For each group's UNION of member block IDs B_g, define
  c_g = unit(mean_{b in B_g}(u_b) - mu). Duplicate block IDs contribute once.
  Empty/zero-direction groups are omitted; fewer than two usable groups is an error.
- For each whole review and each retained left/right half, obtain the canonical
  single_text_v1 sentence-transformers embedding, using the stored model name,
  fallback disabled. bge-small's configured CLS pooling is used unchanged.
  Halves are separately encoded, never token-state pooled or sliced from a whole
  embedding. Exact-text memoisation is permitted within the aspects cache only.
- Define z(t) = unit(unit(Embedder(t)) - mu), s(t,g) = z(t) dot c_g.
  At gap q, gain(q) = max_{g != h} [(s(left_q,g) + s(right_q,h))/2]
  - max_g s(whole,g). The pair objective is unweighted; the two group IDs MUST
  differ. Half strings strip only surrounding whitespace. Zero centred text
  vectors map to zero. Best gain ties choose the smallest offset. No gap gives
  offset null, gain null, flagged false. Flag iff best gain >= 0.15 (fixed).
- Detector output is not a learned cut. Punctuation priors can miss off-centre
  unpunctuated transitions in long texts; synthetic stub tests test plumbing,
  not a claim of real-model E8 performance.

### Selection and frozen split

- Seed 42, Python Random, input records sorted by literal record_id.
- Eligible: `is_countable(record)`, at least 20 content characters and at least
  four whitespace-delimited words. Excluded records are listed as unscored in the
  detector output, not assigned invented gains. Eligibility is shared by both halves.
- First sample 650 uniformly without replacement from ALL eligible records.
- From eligible records NOT in the random half, sample 650 uniformly from those
  flagged at margin 0.15. If fewer remain, take all remaining flagged records and
  top up by descending gain (record_id breaks ties). Report both the total flagged
  pool and the available pool after random selection, and the top-up count.
- Independently shuffle each selected half using the same seeded generator in
  fixed random/detector order: 500 train + 150 test per half, disjoint record IDs.
  Annotation batches interleave halves and splits only through a seeded shuffle
  of this frozen selection, not through annotation outcomes. No failed review is
  replaced, no split is recalibrated, and test labels are never used for training.
- Default batch size 25, hence 52 first-attempt calls; failures are placed FIRST
  in the next batch and get exactly one correction attempt. Final failures remain
  failed, with no manually repaired spans. A quota/API failure stops the run;
  remaining reviews are pending and resume from immutable response cache entries.

### Annotation, matching and replay

- Gemini returns points `{span, polarity, gist}` per literal record_id; span is
  copied from `content_raw`, never normalised `content`. Polarity is one of
  positive/negative/neutral/mixed. At least one point is required per review.
- Matching imports the verifier's `match_normalise`: NFC, curly quote mapping,
  whitespace collapsing ONLY. Exact raw offsets are recovered and checked by
  re-normalising that raw slice. Store the raw slice as `span`, the original
  response separately in the batch cache, and `[char_start, char_end)` into
  content_raw. Ambiguous repeated spans use the earliest non-overlapping occurrence
  in textual order; impossible/overlapping/paraphrased spans fail the review.
- The aspect schema deliberately requests no model-generated offsets. If offsets
  are supplied to the local check, they must be integral, in range and round-trip;
  unknown fields are rejected. No case folding, fuzzy repair or 25-character floor
  (short aspects can be legitimate). Validation is not an S8 VERIFIED badge.
- Cache keys use the shared label cache's canonical hash over model, system,
  schema, user prompt (including exact batch records and retry feedback), token
  limit and thinking level. Each raw response is retained under cache/aspects.
  Cached responses are revalidated; a complete replay makes ZERO API calls,
  including zero connectivity calls and no client construction.
- Before the first uncached batch of each invocation, make one tiny uncached
  connectivity request. Fail closed on quota/429 or any unsuccessful preflight.
  SDK transport retries are disabled. API exception bodies are never logged or
  persisted; only safe classifications/status codes. `--load-env` is live-only
  and calls config.load_env explicitly. Existing make_sync_client always loads
  .env, so it is deliberately not used by this script.
- Dry run writes selection.jsonl, detector results/stats and prompt-size estimates;
  teacher.jsonl contains honest pending rows, and spotcheck_30.md contains pending
  review slots, not fabricated annotations. A dry re-run cannot erase live outputs.
- Spot-check: seeded sample, 11 random/train, 4 random/test, 11 detector/train,
  4 detector/test. It includes failed/pending records rather than hiding them.

## Impact analysis

Repository: Unwrapathon; GitNexus index 108593c equals HEAD 108593c at discovery.
`impact build_theme_prompt -r Unwrapathon`: LOW, 3 impacted symbols.
`impact check_label_limits -r Unwrapathon`: HIGH, 5 impacted symbols; warning
reported before editing. ast-grep confirmed call/import sites. Existing symbols
and theme schemas remain unchanged; only new aspect symbols are appended.
The verifier, shared client and all other agents' files remain read-only.

## Dry-run results

Completed offline on the unchanged pre-rebuild spotify_90d inputs. Formula,
priors, floors, seed and threshold above were fixed before measurement.

| Measurement | Observed |
|---|---:|
| Records / eligible / excluded | 38,628 / 36,412 / 2,216 |
| Topic groups / usable centred directions | 12 / 12 |
| Flagged pool at gain >= 0.15 | 3,009 |
| Flagged pool remaining after random-half draw | 2,961 |
| Detector-half top-ups | 0 |
| Random train / test | 500 / 150 |
| Detector train / test | 500 / 150 |
| Selected unique records | 1,300 |
| First-attempt batches (25 reviews each) | 52 |
| Prompt characters, min / median / max | 4,455 / 6,063.5 / 7,538 |
| Total prompt characters, including repeated system text | 322,571 |
| Approximate prompt tokens (characters / 4, not tokenizer measurement) | 80,642.75 |
| API calls / accepted annotations | 0 / 0 |
| Pending teacher rows / pending owner spot-check slots | 1,300 / 30 |

Gain distribution over eligible reviews:

| Quantile | Gain |
|---|---:|
| Minimum | -0.4206764042624059 |
| 5% | -0.1758526154380165 |
| 25% | -0.0679853938149735 |
| Median | 0.0026798055911780444 |
| 75% | 0.07039747834765381 |
| 95% | 0.1814741925671748 |
| Maximum | 0.4722720351778278 |

### Flagged examples (first three in literal record-ID order, not curated)

- `000ebfa6-605e-5c0f-b024-3987560aecb2`: gain 0.17454900045900262,
  gap 32. Starts `putting the issue of ads aside, | the app gives me a vybful
  days, I really appreciate yo services with my five stars coz u really deserve
  it.` Later asks for student subscription accommodation. The detector finds an
  aspect transition but does not enumerate all points.
- `0038da3f-6bad-5dd5-a0a4-6fae842c55a0`: gain 0.2106214538787765,
  gap 38. Full content: `I'm not using primium and I'm leaving | Spotify and
  suggested to everyone to try jio savan`. This is a mid-phrase candidate, not an
  acceptable learned boundary. It demonstrates why detector flags enrich the
  teacher sample but must never be used alone as production cuts.
- `004a88bc-1321-5ef7-87b8-8285a27f8115`: gain 0.2585963091495562,
  gap 89. Starts `it's a very nice app. everything just so smooth especially the
  way music is recommended. | the ai dj is another banger` and later reports a
  blank screen after connecting a card for a monthly subscription. The best
  detector gap is earlier than that complaint, another limitation of detection
  without the boundary student. Full unchanged text remains in records.jsonl.

All displayed `|` markers are explanatory, not stored text or annotations.
Gaps index `content`; future accepted annotation offsets index `content_raw`.

### Persistence and verification

- Outputs: `data/cache/aspects/selection.jsonl`, `selection_meta.json`,
  `detector.jsonl`, `detector_stats.json`, `detector.sqlite`, `teacher.jsonl`,
  `teacher_stats.json`, `dry_run_stats.json`, `spotcheck_30.md`.
- Selection payload SHA-256:
  `9908e74662c2496c0679fa07a61fae1acae00d3aa4ce6730d776a4be66436590`.
- The six input-file SHA-256 values are in selection_meta.json. A separate
  post-run assertion rehashed every input: all unchanged. Records SHA-256:
  `86b0c91e7c5dd191d4dc446c639d918d9386ffbe5ad8d997697b738d2614dd31`.
- Separate output assertions passed: 1,300 unique pending rows, 1,000 train /
  300 test, 650 per half, 30 stratified spot-check slots, no invented points.
- SQLite quick_check: `ok`; 507,802 exact-text vectors cached. The resumed scan
  encoded 476,470 new texts in 2,876.2788817000037 seconds; these are historical
  scan fields, not work repeated by cached dry runs. Earlier serial work is
  additional. The immediate dry replay reused the frozen selection, made zero
  API calls and did not load an embedding model.
- Focused command: `119 passed in 11.72s`; `ruff check src scripts tests`:
  `All checks passed!`. Fake-client tests exercise the actual live CLI, explicit
  fake-key loading, SDK request options, preflight quota stops, batched retries,
  terminal failures, recovery from interrupted quota runs, and zero-call replay.
- Full suite: `903 passed, 1 skipped, 15 warnings in 200.20s (0:03:20)` at the
  first post-implementation run. Warnings were UMAP precomputed-kNN transform
  support and sklearn's future HDBSCAN copy default. No failures in other agents'
  files at that snapshot. Final full-suite rerun after the scan:
  `905 passed, 1 skipped, 15 warnings in 175.86s (0:02:55)`; no failures.
  Counts increased as the other agents added tests in the shared checkout.

Execution-only acceleration: the initial serial scan was interrupted after its
2,250-record checkpoint. SQLite retains completed detections and exact-text
vectors. Before resuming, a real-model offline test checked four independent
worker models against serial single_text_v1 on eight varied texts, in both orders:
bitwise equal. The bounded thread pool changes scheduling only, never batch size
per forward pass, formula, candidates, threshold or selection. The resumed scan
uses four workers and one Torch compute thread. No detector distribution was used
to choose or adjust these settings. Actual installed bge-small pooling reports CLS.

Initial focused tests: four failures in the toy encoder's join localisation:
its missing adjective vectors made several neighbouring gaps exactly tied, and
the registered earliest-offset tie-break selected the earliest. The fixture's
semantic vocabulary was completed (beautiful/sounds/wonderful); the detector and
pre-registration were NOT changed. These are plumbing tests, not measured E8.
After this correction and the parallel equality test: 119 passed; Ruff clean.

## Review notes (Opus, high effort; orchestrator fixes before the live run)

Verdict: **PASS WITH MINORS**. The detector, the selection and the cached outputs are correct. The reviewer checked them against the cached files:

- **Gain.** It is `max over g ≠ h of (s_L,g + s_R,h)/2 − max_g s_W,g`. The diagonal is forced to −inf, and 0 of the 38,628 detections pair a group with itself.
- **Centring.** Halves are centred as `unit(unit(x) − μ)` and groups as `unit(mean(unit members) − μ)`.
- **Flags.** Every flag satisfies `gain ≥ 0.15`, and every best gap starts at a word.
- **Selection.** 1,300 unique IDs, 500/150 per half, none non-countable. All six input hashes and the selection hash match.
- **Spans.** `match_normalise` is imported from `verify/matching.py`. Repeated spans take the earliest occurrence at or after the previous span's end.
- **Key.** It is read only through `config.load_env()`. It never appears in a cache key, in stats or in printed errors.

Findings and what was done. The response cache was empty, so none of the fixes cost a call.

1. **MAJOR: `temperature=0` on a Gemini 3 model.** Google advises keeping Gemini 3 at its default temperature, because lower values can loop. A looping batch hits `MAX_TOKENS` and every review in it retries. The existing label client leaves temperature unset. **Fixed:** temperature is no longer set, and the response key moved to `aspect_response_version: 2`.
2. **MAJOR: resuming was brittle.** The frozen-selection identity hashed all six inputs plus `split.py`, so a quota stop followed by the rebuild, change 9's `split.py` edits or a CRLF checkout would refuse a pure resume. The error also printed only "ValueError". **Fixed:** with a frozen selection present, resuming checks only `records.jsonl` and the selection hash, which are all annotation needs. The script's own plain `ValueError` messages are now printed; other exception bodies are still never logged.
3. **MINOR: no pacing, and the first 429 stopped the run.** **Fixed:**
   - `--min-interval` (default 6 s) spaces live request starts.
   - A 429 that carries `retryDelay` is honoured once, using `label/client.py`'s `_retry_delay`, capped at 60 s. A second 429 stops the run.
4. **MINOR: no HTTP timeout.** **Fixed:** `timeout=300_000` ms.
5. **MINOR: one unknown `record_id` failed the whole batch.** **Fixed:** unknown or malformed entries are dropped. A named review fails only if its own entry is missing, repeated or malformed.
6. **MINOR: spans could start or end mid-word.** **Counted, not rejected.** Rejecting would also reject legitimate CJK spans, which have no word spaces. `teacher_stats.json` records `mid_word_edge_points`, and change 9 can filter on offsets.
7. **MINOR: an unreadable paid response was not cached.** Its read error became an API error, so each re-run would pay for that call again. **Fixed:** the response is cached as `unreadable`, and its reviews retry once and then fail. It is never re-paid.
8. **NIT: test gaps.** Centring is never tested with a nonzero corpus mean, and no test covers a `MAX_TOKENS` or safety finish. These are noted for change 9's tests. New tests cover fixes 2, 3, 5, 6 and 7.
9. **NIT: record wording.**
   - Only 1,148 of the 3,009 flagged best gaps (38%) follow punctuation. The rest come from the balance prior and often fall mid-phrase. That is acceptable for a selection signal, not a cut.
   - Plan change 8 says spans are substrings of `content`; this implementation follows the brief and uses `content_raw`. Only 4 of the 1,300 selected records have `content != content_raw`. Change 9 must map between the two.
10. **Note: `detector.sqlite` is 1.1 GB.** It is gitignored and the live run does not need it. It is kept for change 9, which can reuse its 507k cached text vectors.

**Live call budget per invocation:**
- typical: 1 preflight + 52 batches + a few retry batches;
- worst case: about 1 + 106, plus one wait-and-retry per 429 that names a delay.

After the fixes:
- `pytest tests/test_annotate_aspects.py tests/test_split.py tests/test_label.py`: 127 passed;
- `ruff`: clean;
- `--dry-run` replays the frozen selection with 0 calls.

## Live annotation

Run by the orchestrator on 2026-10-21, 07:56–08:15 PDT, at commit `4e067ae`, with `HF_HUB_OFFLINE=1 .venv/Scripts/python scripts/annotate_aspects.py --live --load-env`. The model served was `gemini-3.8-flash` (free tier), with the default 6 s pacing. The key was loaded through `config.load_env()`; the run output contains no key material, which was checked.

- **Calls:** 54 = 1 preflight (the quota and connectivity check, which passed) + 53 batches (52 initial + 1 retry batch). There were 0 quota waits and no block.
- **Outcome:** 1,299 accepted and 1 failed. The failure is `bec983d8-8dcb-535c-a983-ee1ba17fbc4e` (random/train): both attempts gave "span not verbatim or overlaps/out of textual order". It is marked failed and was not repaired. Two reviews were retried (`retry_reviews` = 2); one then passed.
- **Mid-word span edges:** 0.
- **Replay:** re-running `--live --load-env` made 0 calls (53 cache hits, no preflight, no client).

| Measure | Value |
|---|---|
| Points per accepted review | 1: 514 · 2: 452 · 3: 214 · 4: 73 · 5: 28 · 6: 13 · 7: 4 · 8: 1 |
| Teacher boundaries (k − 1 per review) | 1,307 |
| Multi-point share, random half | 45.1% (649 accepted) |
| Multi-point share, detector half | 75.7% (650) |
| Multi-point share, train / test | 61.5% (999) / 57.0% (300) |
| Single-point reviews, random half (train / test) | 269 / 87 |
| Single-point reviews, detector half (train / test) | 116 / 42 |
| Point polarity | negative 1,239 · positive 1,199 · neutral 139 · mixed 29 |

**Observations for change 9 and the owner:**
- **The detector half is richer in multi-point reviews** (75.7% against 45.1%), so the 9a selection signal works.
- **The teacher's "points" are finer than topic changes.** The random half is 45% multi-point, while §2 measured 11% praise-then-turn. Some boundaries separate two points with the same polarity and aspect family, such as two kinds of praise. The cut rule's gain ≥ m gate is what keeps those from cutting. Change 9 should report the share of boundaries where polarity changes.
- **Spans do not always tile the text.** Uncovered text can sit between consecutive spans, for example characters 125–205 of `202c507d-…`. Change 9 must pre-register where a teacher boundary sits in that case.

**Output hashes (SHA-256):**
- `teacher.jsonl`: `3fb01c37…c7ac99`
- `teacher_stats.json`: `14246d19…6655ead`
- `spotcheck_30.md`: `482ca2ef…0772f2`
- `selection.jsonl`, unchanged: `d153a191…2eca8978a`

**Owner spot-check:** `data/cache/aspects/spotcheck_30.md` holds 30 annotations, all accepted, seeded and stratified 11 train + 4 test per half. It is item 3 on `docs/records/2026-10-21-owner-review.md`. "Accepted" means the mechanical span checks passed; whether the spans, polarity and gists are right is the owner's call. E8 and the learned splitter are change 9.
