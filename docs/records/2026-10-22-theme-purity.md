# PLAN-012 change 20 — theme membership purity (2026-10-22)

## Attempt 1 (closeness floor, superseded by R19)

The protocol and results below are retained as historical evidence. They describe
the first, now superseded build, not the current defaults or acceptance status.
Attempt 2 is recorded after this section. No floor/MAD rule remains in production.

## Result and limits

Implemented the pre-registered development winner: one frozen-centroid pass with
`floor = min(0.45, median(member cosines) - 3 * MAD(member cosines))`, using unscaled
MAD and the configured consolidation space. Strictly lower scores go to noise;
equality stays. The default is on (`theme_purity_rule="capped_mad"`), with an exact
`"off"` compatibility path. E2 and amended single-pass E9 pass. No real dataset was
rebuilt or relabelled by this task.

**This is not a semantic fix for the motivating example:** the lyrics review remains
in the ads theme. The development fixtures are easy and do not distinguish several
perfect-scoring rules; the registered conservative tie-break selects a low relative
floor in a dispersed real theme. Some removed reviews still mention the theme and
some retained reviews are off-topic. Do not infer semantic purity from E2/E9 or the
synthetic contamination score. Review the samples before rebuilding paid labels.
A stronger follow-up needs a new protocol, not tuning against these observed results.

**Regression is not all green:** final full pytest is **1 failed, 1388 passed,
1 skipped**. The only failure is `tests/test_config.py::test_settings_match_spec`,
whose exact Settings snapshot lacks the three intentionally added fields. That file
is outside this task's ownership and was not edited. The orchestrator must update
that snapshot and rerun the suite. Ruff and the required structural checks pass.

Starting HEAD: `b31f4f9144675427e588dc6ff8be0b7bc259cc7b`. No commit, push, branch,
stash, checkout, reset, cleanup, worktree operation, delegation or paid call.

## Diagnosis and execution order

The prior read-only diagnosis in `2026-10-21-shifting-quote-regression.md` found
changed round-0 borders, not changed embeddings: 188/369 ads members were previously
noise, including the lyrics review. Loose members disproportionately influence small
Shifting readout days. The existing 25th-percentile **quote** filter remains unchanged;
this pass changes membership, not quote ranking or the frozen drift model.

- R3 exact kNN and R6 cap rescue are unchanged; no edit to `round0.py` was needed.
- Finish all consolidation/adoption rounds and build strong parents/children first.
- In `themes2`, run change-10 polarity correction next, then purity. In ordinary
  `themes`, purity runs at the end of `build_themes`. Direct build callers, including
  E9, get the same pass by default. The stage explicitly defers it in pass 2.
- Normalize the complete corpus, including noise; subtract its mean and renormalize
  for `consolidation_space="centered"`. Explicit raw mode is also supported, but
  parameter selection was in centered space. Canonical block-ID order fixes sums.
- Compute each parent's centroid and member scores **once**, without iteration.
  A removal cannot be adopted by any later operation. No cross-theme reassignment.
- Preserve content-addressed founding theme IDs; recompute stored D3 centroids in
  raw unit space, member records from retained blocks, and clear derived labels/state.
- Follow `build_themes`' existing size rule: fewer than `min_records=10` distinct
  countable records drops the entire parent to noise. Children intersect surviving
  parent membership and are omitted if weak; dropping a child does not remove its
  surviving parent members. Parent dissolution is distinguished from below-floor
  removal in metadata. This final purity rule can drop a polarity-weakened parent;
  with purity off, polarity's previous weak-parent retention remains byte-identical.
- `themes_meta.json.purity` records version, rule, parameters, space, order,
  frozen-centroid policy, per-parent floor/median/MAD/counts, minimum-size effects,
  >25% removal alerts, and child before/after counts. Children are not independently
  thresholded against a second centroid.

## Frozen protocol and development selection

Run root (all measurement artifacts and test temporary directories):
`C:/Users/Hao Guo/.claude/delegations/unwrap2-p012c20-astra-1/`.

`protocol.json` was written before any development score or real-data purity outcome.
It explicitly acknowledges that the supplied diagnosis already disclosed the lyrics
score (~0.31), ads median (~0.45) and Q25 (~0.36); those were not selection targets.
The protocol was not revised after scoring.

- Protocol SHA-256: `3ee6096e44b778ff33983a5eca290b0f3cdd11538d893e1f69067e416801b181`.
- Selection receipt: `selection.json`, completed **2026-10-22T23:09:18.854086Z**,
  SHA-256 `aa822b16cc14b75f3d9edd47d735a2aece51cc952b520ff2d41f39123682344d`.
- Real-data replay began **2026-10-22T23:15:09.842399Z**, after the receipt. E9 also
  began only after selection and implementation.
- Full candidate table and all corpus/rate counts are in that immutable receipt;
  `development.py` is the independent selection harness. Production replay of every
  selected aggregate matches exactly (`production-development-parity.json`).

Candidates (40 total):

1. Absolute floors: 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60.
2. Relative `median - k*MAD`: k = 1, 1.5, 2, 2.5, 3, 4; MAD is not scaled.
3. Capped relative: the same k values, with `min(cap, median-k*MAD)` and cap in
   {0.45, 0.50, 0.55, 0.60}. No member at/above the cap is removed by the floor.

Development inputs are E2 text (`make_corpus(42)`), style variants (24 topic/style
memberships), and E2 Gaussian blobs (`make_blobs(42)`). E2 noise remains in the
corpus mean. Text corpora append 100 fixed generic-praise texts from a 10x10 template
product in `tests/fixtures/purity_corpus.py`. Themes are planted, not cluster-derived.
(Attempt 2 replaced Attempt 1's code in place. The unused fixture was moved out of the
repo to `C:/Users/Hao Guo/.claude/delegations/unwrap2-p012c20-astra-1/archived-repo-files/`.)
At contamination targets 10%, 20%, 30%, inject `ceil(n_true*r/(1-r))` members without
replacing true members: half other planted topics (rounded down), remainder generic
praise or blob noise. Sampling seeds are 11, 29, 47. Each theme/rate/seed is an
independent case over the fixed corpus representation; integer rounding means small
style themes have slightly higher realized fractions. Clean cases are also scored.
Cached bge-small canonical embeddings use the existing 1e-4 grid; no download.

Eligibility: true-member removal <=5% separately for each corpus x rate, pooled over
its themes/seeds, including clean cases. Maximize pooled contaminant recall, then
minimize true removals, then mean effective floor, then the registered family/JSON
ordering. Minimum useful recall is 50%. No real-data score participates.

| Corpus | Target contamination | True-member evaluations | Planted contaminants | True removed | Contaminants removed |
|---|---:|---:|---:|---:|---:|
| E2 text | 0% | 4800 | 0 | 0 | 0 |
| E2 text | 10% | 4800 | 552 | 0 | 552 |
| E2 text | 20% | 4800 | 1200 | 0 | 1200 |
| E2 text | 30% | 4800 | 2064 | 0 | 2064 |
| Style variants | 0% | 1440 | 0 | 0 | 0 |
| Style variants | 10% | 1440 | 216 | 0 | 216 |
| Style variants | 20% | 1440 | 360 | 0 | 360 |
| Style variants | 30% | 1440 | 648 | 0 | 648 |
| Gaussian blobs | 0% | 4800 | 0 | 0 | 0 |
| Gaussian blobs | 10% | 4800 | 552 | 0 | 552 |
| Gaussian blobs | 20% | 4800 | 1200 | 0 | 1200 |
| Gaussian blobs | 30% | 4800 | 2064 | 0 | 2064 |

These are repeated-case evaluations, not independent unique sentences: **8856/8856
contaminants removed; 0/44160 true-member evaluations removed**. The cap protects
otherwise tight true themes from the unscaled MAD rule's small-tail cuts.

| Best eligible candidate by family | Contaminant recall | True removals | Mean effective floor |
|---|---:|---:|---:|
| absolute 0.45 | 1.000000 | 0 | 0.450000 |
| relative MAD, k=4 | 0.999774 | 317 | 0.643060 |
| **capped MAD, cap=0.45, k=3** | **1.000000** | **0** | **0.448069** |

The last wins the predeclared lower-mean-floor tie-break; no Spotify outcome changed
that choice. This is development selection, not held-out semantic validation.

Registered guardrails: existing E2 bar; E9 cold/warm identity plus every-seed collapse
guard; report any parent losing >25%, including minimum-size dissolution. We also
checked every child for >25% loss. No removal cap hides large losses.

## Read-only real-data results

`measure_real.py` copied records, block IDs/embeddings, embedding metadata and kNN
inputs, plus read-only reference themes/labels, into `real-data/`. Only the copied
theme stage ran, once off and once on. Source SHA-256s are retained in
`real-data/measurements.json`; independent final readback confirms they are unchanged.
No junction or writable link to real data was used.

Counts below are **top-level themes**, excluding children. Removed share uses
pre-pass assigned blocks; largest share uses post-pass assigned blocks, as E9 does.

| Dataset | Themes before -> after | Assigned before -> after | Moved to noise | % of assigned before | % of all input blocks | Largest / assigned after | Parents below minimum |
|---|---:|---:|---:|---:|---:|---:|---:|
| spotify_90d | 19 -> 19 | 32472 -> 30955 | 1517 | 4.6717% | 3.5629% | 12.2468% | 0 |
| spotify_6w | 19 -> 19 | 14201 -> 13524 | 677 | 4.7673% | 3.3981% | 11.2762% | 0 |
| gplay_apps | 28 -> 28 | 7038 -> 6770 | 268 | 3.8079% | 2.8249% | 12.1566% | 0 |
| steam_games | 35 -> 35 | 11322 -> 10843 | 479 | 4.2307% | 2.2308% | 14.4333% | 0 |

Largest theme / all input blocks after: 8.9037%, 7.6545%, 8.6750%, 7.2886%, respectively.
Children stay 9, 18, 19, 9. No parent or child falls below minimum size on these inputs.
Maximum parent removal shares are 8.1395%, 10.2041%, 6.1856%, 10.6095%; maximum child
losses are 13.8264%, 17.3854%, 18.0952%, 16.7832%. No >25% alert, including children.

Complete per-theme results, not just selected themes:

- `real-data/per-theme.tsv`: all **101 parents**, labels, counts, removal shares,
  effective floors and minimum-size/alert fields.
- `real-data/all-themes.tsv`: all **156 parents and children**, with parent IDs and
  explicit kind; child losses are hierarchy intersections, not extra noise counts.
- `real-data/measurements.json`: machine-readable parent results, custody hashes and
  samples. Each copied dataset's `themes_meta.json` also contains child counts.

All four **off** replays reproduce the original `themes.jsonl` bytes exactly,
including IDs, hierarchy, member ordering and centroids. On hashes:

| Dataset | New themes.jsonl SHA-256 |
|---|---|
| spotify_90d | `f902020a2764d31377d1952f5f813c8648cd0c8a27f139136d311d69898f73d8` |
| spotify_6w | `430a4826609e6128bc30e72b5eb6acf6c759a4d8a127d70908691b474701130a` |
| gplay_apps | `cd914deb1cd6a0e0bb7bb0c34d638b66984a08f85676734e861a36234b619a3d` |
| steam_games | `bf7f1e5a4fad62dfadfdfb5926d04f3e705c0d9145da92d81015b5b08fa1ff94` |

### Lyrics outcome and near-floor samples

`516e960e-5c0f-590d-bf25-f90b33c52388:0`, verbatim:

> you never have the lyrics because you suck

**KEPT** in `th_5fa3b6be5604fc15`: cosine **0.313550450**, frozen floor **0.187129467**.
The relative rule identifies extreme outliers in that theme, not every member below
its previously observed 25th percentile. Do not claim this resolves the owner example.

Full verbatim block text, IDs and nine-decimal cosines are in
`real-data/near-floor-samples.txt`, sorted by distance to the frozen floor, then ID:

| Dataset / pre-rebuild label | Floor | Removed shown / available | Kept shown / available |
|---|---:|---:|---:|
| spotify_90d / Excessive Ads Between Songs | 0.187129467 | 10 / 10 | 10 / 359 |
| spotify_90d / Mixed Feedback on AI Features and DJ | 0.302617373 | 10 / 11 | 10 / 250 |
| spotify_6w / AI Music and Recommendation Dissatisfaction | 0.338401242 | **4 / 4** | 10 / 106 |

Only four members were removed from the third theme, so ten removed examples do not
exist. All four are shown; none are invented or borrowed from another theme. All
**54 sampled blocks** were independently checked against the copied record blocks.
The file contains complete existing blocks, not truncated excerpts; segmentation can
already end a block mid-sentence. Labels identify old themes, not new verified labels.

These samples expose the limitation: the ads theme retains “need translation from
one language to another” while removing some mixed reviews that explicitly mention
ads. The DJ theme removes some AI complaints. No human false-removal rate is claimed.

## E2 and E9

E2's existing unmodified bar: >=7/8 topics recovered, purity >=0.9 and coverage >=0.5
for a recovered topic, stable outputs. Cached-model slow test: **8/8**, all topic
purities **1.0**, coverage **0.8–1.0**, 15 final top-level themes. The existing production
E9 fixture diagnostic independently builds twice and confirms complete-payload and
ID identity (`e2-production.log`). Gaussian blobs: **8/8**, purity **1.0**, coverage
**1.0**. No E2 threshold or fixture bar changed.

E9 used the requested existing script, `--variant production`, with output and
`--scratch-root` under this run root, once per Spotify dataset. The default mode is
single-pass `--no-split`. Cold runs copied raw inputs and existing label/gate caches
but no embeddings; warm reused cold1. This is the script's real cold/warm path, not
a replay pretending the embedding cache was cold.

| Dataset | Cold1 / cold2 / warm new vectors | Identical theme bytes | Control / perturbation theme range | Worst largest/assigned | ARI range (reported only) | Seeds passing guard |
|---|---|---|---|---:|---|---|
| spotify_6w | 21606 / 21606 / 0 | yes | 19 / 17–19 | 15.3978% | 0.633038–0.758671 | 10/10 |
| spotify_90d | 46231 / 46231 / 0 | yes | 19 / 18–21 | 16.2781% | 0.670701–0.818752 | 10/10 |

Both **PASS**: every seed is nonempty, theme count within inclusive +/-25% of its
control, largest final parent <=20% of assigned blocks. The unperturbed replays also
match the pipeline. Jaccard >=0.8 matched-reference shares range 0.578947–0.684211
(6w) and 0.578947–0.894737 (90d); they do not gate. Both datasets' cold/warm hashes
match the new themes hashes above. Same machine/thread settings only, not
cross-machine or high-ARI robustness; no two-pass real E9 claim.

Cold1/cold2/warm seconds: 296.923 / 247.593 / 34.005 (6w),
546.362 / 367.786 / 57.257 (90d). Entire E9: 716.920 s and 1249.566 s. Jobs shared CPU
with tests/measurements; these are not isolated performance benchmarks.

Saved evidence: `e9-spotify_6w/results.json`, `e9-spotify_90d/results.json`, stage logs,
and all 22 control/seed snapshots. `audit.py` independently recomputes ARI, one-to-one
Jaccard matching, theme counts, assigned shares and verdicts from those snapshots;
`independent-audit.json` passes and also verifies source custody and sample text.
The first audit harness failed because `str.splitlines()` splits literal Unicode
line separators inside JSON strings; it was repaired to iterate JSONL file lines.
The failed log is preserved. This did not affect production or measurement results.

All label API counts are zero. New memberships mostly miss old label caches (6w one
hit, 90d none); E9 is **not** a relabelling/E5 acceptance result. Cached-only labels
and missing optional scratch drift artifacts do not replace the required live relabel
and real Shifting regression.

## Verification and impact

All commands ran from the repo root with `env PYTHONPATH= .venv/Scripts/python ...`.
`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `PYTHON_DOTENV_DISABLED=1`, and numerical
thread limits OMP/OPENBLAS/MKL/NUMBA=2 were set. No `.env` or credential was read.

- Final focused `test_purity.py`, `test_themes.py`, `test_round0_r3.py`: **93 passed**
  in 49.45 s (`focused-complete.log`); `test_purity.py` alone: **21 passed**.
- Final full `-m pytest -q`, including slow tests: **1 failed, 1388 passed, 1 skipped,
  20 warnings in 220.08 s** (`full-suite-final.log`). Only the out-of-scope Settings
  snapshot fails, solely due to `theme_purity_rule="capped_mad"`,
  `theme_purity_floor=0.45`, `theme_purity_mad_k=3.0`. This task caused that expected
  snapshot delta; it is not attributed to an unrelated concurrent change.
- `-m ruff check src scripts tests`: **PASS**.
- Required ast-grep checks for `sys.path.$M($$$)` in src/scripts and `import anthropic`
  in verify: **no matches**, expected exit 1. Verifier remains untouched/model-free.
- `git diff --check`: **PASS** (Git warns about existing CRLF checkout policy).
- Tests cover planted removal/true retention, raw/centered space, frozen rather than
  iterative centroids, equality/cap behavior, input immutability, permutation
  determinism, minimum countable records, hierarchy, both passes, metadata,
  pre-change byte hash, and off preserving polarity's weak-parent bytes.
- One existing angular hierarchy test consolidated in explicit raw mode but built
  with implicit centered settings. It now passes RAW to both calls, matching its
  intended geometry. Its assertions were not weakened.

GitNexus repository: Unwrapathon. The index is **stale**, e5de136 vs HEAD b31f4f9.
Refreshing it would write outside the owned files, so it was not rebuilt. `status`
does not accept `-r`; the initial rejected invocation was followed by cwd-bound
`gitnexus status`, which confirmed the correct checkout. Current ast-grep call sites
were inspected alongside the actual definitions, including E9 and dynamic pipeline
dispatch that the graph omits.

| Existing symbol checked before editing | Graph result | Interpretation |
|---|---|---|
| `Settings` (`config.py`) | CRITICAL, 44 upstream, 31 direct | Warned before editing; new fields only |
| `build_themes` | LOW, 3 upstream, 1 direct | Stage plus direct E9/test callers confirmed with AST |
| `themes.stage.run_stage` | LOW, 2 upstream, 1 direct | CLI plus dynamic pipeline dispatch confirmed with AST |
| `test_children_point_to_parent` | 0 callers (graph calls it LOW) | **UNKNOWN**; definition confirmed with AST, exercised by pytest |

New files need no prior-symbol impact check. `rounds.py`, `round0.py`, `polarity.py`,
all other prohibited modules, plans and existing records were left untouched.
Verification is a point-in-time shared-checkout result. Concurrent changes in
temporal modules and their tests appeared during final checks; they are not this
task's edits and were neither reverted nor included in its owned-file diff.

## Orchestrator follow-up

1. Update the exact Settings snapshot in `tests/test_config.py` with the three values
   above, then rerun full pytest. Do not describe this checkout as fully green yet.
2. Review the near-floor examples and the **retained lyrics review** with the owner.
   Numeric gates pass, but semantic sign-off has not been obtained. If another rule
   is desired, register it as a new experiment with more realistic contaminants;
   do not present a Spotify-tuned successor as the original pre-registration.
3. Rebuild themes on all real datasets only after that review, then relabel changed
   memberships (parents and children), run E7 including change 21's topic granularity,
   and keep the same E2/E9 regression gates. These scratch outputs are not deployed.
4. Re-run PLAN-013 step 7 / Shifting readout and owner review items 2 and 4; the existing
   25th-percentile quote floor is unchanged but its membership input has changed.
5. Rebuild reports and rehearsed `prerun_ask.py` answers. Pass-2 code is tested here,
   but any later promoted splitter needs its own real two-pass E9 and attribution
   checks; the new splitter/group-space work remains outside this task.

## Attempt 2 — Gemini-checked purity (R19)

Run folder: `C:/Users/Hao Guo/.claude/delegations/unwrap2-p012c20-astra-2/`.
Only scratch copies were processed. No network, paid calls, model downloads, or
real dataset/cache writes. `PYTHON_DOTENV_DISABLED=1` prevented credential loading;
`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `RUN_LIVE_TESTS=0`, and
OMP/OPENBLAS/MKL/NUMBA thread limits of 2 were set. Python commands used
`env PYTHONPATH= .venv/Scripts/python` from the repository root. The concurrent
temporal worker's files were not edited. No commit or push was made by this worker.

### Rule, identities and provenance

- `theme_purity_rule` is now `"off" | "llm_judge"`, default `llm_judge`.
  `theme_purity_percent=25.0` is the assumed candidate fraction, not a removal
  quota. Round up per theme, sort by cosine ascending, break ties by block ID.
  Use `rounds.consolidation_embeddings` on the complete canonical block-ID-ordered
  corpus (including noise) and `rounds.centroid` on the theme's frozen members.
  The actual space is read from `themes_meta.json`, not guessed from today's default.
- Every eligible parent **and child** is checked against its own final label and
  summary. Eligibility requires a stored VERIFIED/PARTIAL result and current
  member-span re-verification. REJECTED, unlabelled and skipped small children
  receive no judgement. A raw block's `text` is sent losslessly as a JSON string;
  the remainder of its record is never included. Opaque IDs identify theme/block
  pairs, not record IDs.
- At most `theme_purity_batch_size=40` blocks of one theme per structured call.
  Mixed reviews belong when any part mentions the topic, irrespective of sentiment;
  generic praise and other topics do not. Uncertainty explicitly means true.
  Missing/duplicate IDs stay; unknown IDs conservatively retain the entire batch;
  malformed responses retain the entire batch. All are counted and logged.
- A first-answer false removes the block from the theme whose label judged it.
  A parent's false sends the block to noise. A child's false keeps it in the
  parent, because the child's narrower label can reject a review that still
  discusses the parent's broader topic. Children intersect the surviving parent.
  A parent below `min_records` distinct countable records dissolves into noise; a
  weak child's omission alone does not remove its surviving parent's blocks.
  (Corrected after review; the worker's build also stripped a child's false from
  the parent. See "Review and orchestrator fixes" below.)
- Founding theme IDs **remain stable**. Changed themes get new member-record unions
  and raw-unit-space centroids; unchanged serialized themes are retained exactly.
  Changed membership invalidates labels, temporal/drift, groups, run.json and the
  rehearsed `ask_cache.json` before publication. Ordinary downstream stages rebuild them. The verifier is unchanged
  and model-free; semantic judgement never grants a verification badge.
- `purity_input.json` freezes the generation's original and labelled themes, model,
  parameters, and records/embedding/ID hashes. Resumes use this frozen quarter,
  never iteratively trim another quarter. Inputs are rechecked before publication;
  a publication receipt holds both allowed theme hashes for crash recovery. A
  clustering rebuild resets the purity generation. Do not change parameters/model
  mid-generation; rebuild themes and initial labels to start a new one.
- `purity.json` records parameters, model, per-theme candidates/judged/removed,
  missing/unknown/duplicate/unparseable counts, every first verdict (null when
  unresolved, with an effective keep flag), rechecks, request keys, agreement,
  quota status and totals. `themes_meta.json` receives the summary and updated
  noise/theme/child counts. `purity_spotcheck.md` round-robins seeded shuffled themes
  separately for 15 false and 15 true judgements, preserving complete block text.
  If either stratum has fewer than 15, it reports that shortage instead of padding.

### Client/cache boundary and quota handling

The existing `label/client.py` and `label/cache.py` are hard-coded to ThemeLabel.
They remain read-only. `label/purity_judge.py` supplies a local SDK facade: it sends
the **new judge schema** to Gemini, then puts the raw JSON answer in a private
ThemeLabel transport envelope for the existing parser/cache. This envelope never
enters labels.jsonl, citations or verification. Raw responses are retained in the
cache, including malformed answers; transient error receipts have a separate
non-replay key so they cannot poison resume. There is no new HTTP client or global
parser patch. The real `call_structured` path, refusal handling, token accounting
and up-to-five-attempt 429/503 retry policy are reused and fake-client tested.

Model resolution uses `label.run.resolve_model(settings, "gemini", model)`.
The judge is always Gemini, independent of the label provider; `--purity-model`
selects its model. Request-start pacing is 6 seconds by default, following the
existing aspect annotator, and also applies to retry starts. Exhausted quota stops
before membership publication, returns runner exit 2, and preserves successful
cache entries. Resume with `--from purity`; already answered batches are not paid
again. An offline cache miss never constructs a client, retains unresolved blocks,
and emits one aggregate `FALLBACK: purity:`. An offline-partial generation can be
resumed using the same frozen inputs and cache.

Agreement samples `ceil(0.10 * judged theme/block pairs)` globally with seed 42,
then shuffles and batches separately within themes. The recheck prompt carries a
neutral batch marker (`"batch": "B"` against `"A"`), hence a distinct cache entry
without wording that hints at a re-ask. Only paired valid answers
contribute to agreement and Cohen's kappa; undefined/degenerate kappa is null,
not a fabricated perfect score. The first answer always determines membership.
The re-ask percentage and seed are Settings fields.

### Stage order and calls

Single pass:

`ingest -> embed -> themes -> temporal -> label -> purity[judge + re-ask -> temporal -> label] -> group -> report`

Two pass:

`ingest -> embed -> themes -> label -> group -> split -> embed2 -> themes2/polarity -> temporal -> label2 -> purity[judge + re-ask -> temporal -> label] -> group2 -> report`

Purity never runs before initial labels or in two-pass pass 1. The initial temporal
stage preserves existing label-prompt/cache compatibility. The second temporal
stage recomputes all counts and drift readout from surviving memberships; the
second label stage reselects/verifies evidence and reuses any unchanged prompt's
cache, including correction prompts. Group labels can incur further calls.
`--until purity` includes this temporal/relabel repair but not groups/report.
`--from purity` resumes judging or repairs its downstream tail without reclustering.
`off` skips this tail and preserves the old clustering output bytes. An all-noise
result writes an empty temporal grid and still produces a valid empty report,
without changing the existing detector's nonempty-input contract.

### Planner measurements (no calls)

`scripts/purity_plan.py --dataset <name> --output-dir <scratch>` exported every
would-be first/recheck prompt and explicitly marked current-label baseline prompts.
Exact post-removal label prompts cannot be known before verdicts. All four source
datasets were copied into this run folder and selected via `UNWRAPATHON_DATA_DIR`.
`source-custody.json` pins every copied input; the planner does not modify datasets.

| Dataset | Eligible themes incl. children | Candidates | First batches | Re-ask blocks / batches | Label rerun first / with correction | Core total / with label correction |
|---|---:|---:|---:|---:|---:|---:|
| spotify_90d | 28 | 9,944 | 261 | 995 / 42 | 28 / 56 | 331 / 359 |
| spotify_6w | 37 | 5,257 | 149 | 526 / 39 | 37 / 74 | 225 / 262 |
| gplay_apps | 47 | 2,409 | 82 | 241 / 44 | 47 / 94 | 173 / 220 |
| steam_games | 44 | 3,624 | 111 | 363 / 45 | 44 / 88 | 200 / 244 |

These are budgets, **not measured paid-call counts**. Recheck planning assumes all
first responses parse; actual valid coverage can change the sample/batch count.
Dropped themes and label-cache hits reduce the rerun cost. Core totals exclude
initial labelling, groups and transport retries. The planner also prints a separate
upper bound including group-label corrections; a provider retry can multiply each
uncached logical request by up to five. The initial planner had zero judge hits;
the E9 fake cache was populated later, only under the scratch data root.

The final planner rerun (`plans-final/`) adds the group-label first-call ceilings
9 / 9 / 14 / 17 for Spotify 90d / 6w / Play / Steam, respectively. Including label
and group corrections gives pipeline ceilings **377 / 280 / 248 / 278**, before
transport retries. Spotify now reports 303 / 188 judge-cache hits in this scratch
root because it contains the explicitly fake E9 entries, not live Gemini answers.
The other datasets still have zero hits. Final custody verification checked all
42 copied source inputs: none changed.

### Verification coverage

Final full suite, including slow tests: **1,430 passed, 1 skipped, 20 warnings in
181.39s** (`full-suite-with-gate.log`). Only the explicitly disabled live-label
test is skipped. Earlier isolated runs passed 1,428 with two additional skips
because trained/profiled gate artifacts were absent. Those two artifacts were
then SHA-checked and copied read-only from the source cache into the scratch test
data root; both held-out tests passed individually, and the entire suite was rerun.
No test failed; the temporal worker's files were untouched. The warnings are
existing UMAP precomputed-index and sklearn copy-default warnings.

The final focused selection (`test_purity`, `test_run_pipeline_purity`, `test_pipeline`,
`test_run_artifact`, `test_config`, `test_themes`) passed **164 tests**, including
the slow E2 text/ID checks. The purity/runner subset after publication hardening
passed **28 tests**. Ruff passed on `src scripts tests`. Required ast-grep searches
found no sys.path mutations or verifier Anthropic imports; inspection of every
verifier import confirmed no judge dependency.

Fake-client tests exercise planted off-topic removal, mixed-topic retention,
VERIFIED/PARTIAL eligibility, REJECTED/unlabelled exclusion, exact block text,
canonical selection, missing/unknown/duplicate IDs, malformed answers, offline
one-FALLBACK behavior, hierarchy and countable minimum-size drops, seeded agreement
and degenerate kappa, 40-item batching, 30-item stratified spot-checks, quota/cache
resume, interrupted publication, generation-drift refusal, and idempotence.
Actual runner tests cover both final-pass names through temporal, relabel, grouping
and RunArtifact validation, surviving-member citations/counts, drift-loader inputs,
unchanged-label cache reuse, all-noise output, and quota stopping before downstream.

All four **off** clustering replays are byte-identical to the source themes:

| Dataset | themes.jsonl SHA-256 |
|---|---|
| spotify_90d | `880a34fdadb86e5fb8cebd7bbb6a81bda3413aa76db69ef9b4052951337475fe` |
| spotify_6w | `6cc1963f56d0c608f41983379ce8c504691427e3874b896b324912038535dda7` |
| gplay_apps | `63bedf7ed6b56c097d5696a91abb5943c5f1a8e1cb91ca065f9ad486a52feb99` |
| steam_games | `a75d45eca39fb4890ea618eb25dad3c339b6cfe61376d104d6982ab323a3f1cb` |

### E9 offline cache replay

`e9_cached.py` used the existing measurement runner on isolated copies: real cold
embedding/clustering followed by warm cached replay, both with `--offline` and
local model weights. Initial label/gate/drift caches were copied, never linked for
writing. Judge entries were **explicitly synthetic**, with served-model marker
`FAKE-E9-cache-oracle` and arbitrary `belongs = not opaque_id.endswith("0")`.
They test removal/cache plumbing, **not semantic quality or real Gemini agreement**.

| Dataset | Cold / warm seconds | Cold / warm new embedding vectors | Judge hits each run | Removed blocks each run | Judge API calls / misses |
|---|---:|---:|---:|---:|---:|
| spotify_6w | 236.46 / 36.03 | 21,606 / 0 | 188 | 338 | 0 / 0 |
| spotify_90d | 498.59 / 60.38 | 46,231 / 0 | 303 | 616 | 0 / 0 |

Both runs' final RunArtifact validated; each cold/warm pair had byte-identical
themes.jsonl and identical embedding SHA-256. The script exited 0 and saved
`e9-results.json`, per-run logs and theme/purity snapshots under `e9/<dataset>/`.

| Dataset | Cold = warm themes SHA-256 | Cold = warm embedding SHA-256 |
|---|---|---|
| spotify_6w | `e8d97fb6b11db5a50f0548321fd310acef1dbfb46fb916ee23b41d6088a2477a` | `681ecfb4cf394d2a68675a6a711fb4259d6e21dff8db445530bc8ccdbbdbcb88` |
| spotify_90d | `f6198bda53f76ecbf0d91f05984f6540b501eccee989b723610ccbe889ef276c` | `2f55a55fb03aee045ab8da55439bc4f9ad099efa2abc486613aa56cc3820c08b` |

The full live E9/perturbation and semantic spot-check gates remain the
orchestrator's work after live judging; this is not a substitute for them.

### Orchestrator live-run sequence

1. Run the planner on the intended generation and model, saving its prompts/budget.
   Check available Gemini quota, including label/group corrections and retry margin.
   Do not copy any `FAKE-E9-cache-oracle` entry from this worker's scratch caches.
2. Start Spotify first, with current verified labels: the pass refuses labels
   whose `label_stats.json` `themes_sha256` is not the current `themes.jsonl`, so
   datasets labelled before this change need their label stage re-run first
   (prompts are unchanged, so it is served from the label cache). Then run purity
   with the chosen `--purity-model`.
   The runner already repairs temporal/labels. On quota exit 2, resume the same
   generation with `--from purity`; do not rerun clustering just to clear the stop.
3. Read purity.json and purity_spotcheck.md: check false removals, mixed reviews,
   retained uncertainty, the motivating lyrics/language cases, coverage, agreement
   and kappa. These fake-client runs establish plumbing, not Gemini accuracy.
4. Finish `--from group --no-split` through report (or `group2` after a real split).
   If rerunning temporal/labels explicitly, preserve the purity generation; do not
   accidentally recluster. Repeat other datasets only after Spotify review.
5. Re-run E7 with change 21, the full E9 including perturbations on the live-purified
   generation, PLAN-013 Shifting readout and owner items 2/4, then rehearsed answers.
   E9's perturbation baseline now compares replays with the pre-purity membership
   in `purity_input.json` (orchestrator fix). No semantic acceptance or real
   two-pass E9 is inferred from the fake cache test.

### GitNexus impact record

All queries used `-r Unwrapathon` and an explicit file. Existing-symbol checks
preceded the implementation; the three entry-point queries were repeated at the
end. `Settings`: CRITICAL, 44 impacted / 31 direct; changes are confined to new
purity settings. `build_themes`: LOW, 3 / 1. `themes.stage.run_stage`: LOW, 2 / 1.
Runner `stage_range`, `setup_environment`, `run_one`: LOW, 2 / 1 each; `main`:
LOW, 1 / 1. The full suite and structural searches cover the Settings fan-out.

The index had no targets for the first build's untracked `closeness_floor` and
`purify_themes`: UNKNOWN, zero, not evidence of safety. The same UNKNOWN/not-found
result applied to these existing symbols in its untracked `test_purity.py`:

- `fixture`, `built`, `test_off_is_byte_identical_to_prechange_fixture`
- `test_contaminant_to_noise_true_members_kept_and_children_intersect`
- `test_default_build_applies_once_and_matches_explicit_postpass`
- `test_deterministic_under_corpus_and_theme_reordering`
- `test_minimum_size_uses_countable_records_and_drops_whole_parent`
- `test_weak_child_omission_does_not_remove_parent_members`
- `test_rule_families_and_unscaled_mad`
- `test_absolute_equality_and_capped_clearly_belongs_are_kept`
- `test_invalid_configuration_fails_even_without_themes`
- `test_empty_corpus_and_off_does_not_recheck_weak_themes`
- `test_stage_metadata_and_both_passes_after_polarity`
- `test_no_iterative_recentering`
- `test_pass2_off_preserves_polarity_weak_parent_bytes`

The following were returned as LOW/zero callers, treated as **UNKNOWN** rather
than safe (pytest discovers them dynamically):

- `tests/test_config.py`: `test_settings_match_spec`
- `tests/test_pipeline.py`: `test_pass_names_and_ranges`,
  `test_runner_default_sequence_and_cross_pass_resume`,
  `test_runner_skips_second_clustering_after_group_fallback`,
  `test_pipeline_label_to_report_with_fake_client`,
  `test_split_dataset_refuses_pass1_and_no_split_resumes`,
  `test_split_slice_without_params_runs_the_single_pass_tail`
- `tests/test_run_artifact.py`: `test_runner_passes_options_and_reuses_window`,
  `test_partial_runner_preserves_timings_and_writes_report_once`,
  `test_runner_ignores_invalid_prior_timings`

Each zero/not-found result was followed by `ast-grep run -l python -p '<symbol>'
src scripts tests`; outputs and the impact JSON are retained in the run folder as
`ast-*.txt`, `impact-*.txt`, and `impact-summary.json`. Brand-new modules/tests did
not require index impact checks. The inherited `tests/test_themes.py` change from
Attempt 1 remains; no additional clustering behavior was changed here.

## Review and orchestrator fixes (2026-10-22)

An independent Opus review (high effort) of Attempt 2 returned **PASS with minors,
on one condition**: F1 had to be fixed before live results. The reviewer confirmed:

- the prompt has all three rules and nothing pushes Gemini toward removal;
- inputs are verbatim block text with opaque IDs, in batches of at most 40;
- the cache key is complete;
- offline runs never build a client;
- the quota stop and resume work;
- the frozen generation, the candidate space, the κ formula and the runner order are correct;
- the legitimacy of the `test_pipeline.py` / `test_run_artifact.py` edits: timing fields equal the old stage list, and `off` is needed where tests assert fixed call positions;
- the scope.

It rebuilt a scratch `gplay_apps` with `off`: `themes.jsonl` was byte-identical
(`63bedf7e…`). The orchestrator applied every fix itself; the worker had used
both delegations for this task.

| Finding | Severity | Fix |
|---|---|---|
| F1: one global rejected set, so a child's false also stripped the block from its parent. That is wrong because each child is judged against its narrower label; `spotify_90d` has 1,820 child candidates. | Major | Rejections are kept per theme (`purify_themes`). Child = (members − own falses) ∩ parent survivors. The test that locked in the old behaviour was replaced by `test_child_rejection_keeps_block_in_parent` and `test_parent_rejection_goes_to_noise_and_children_follow`. |
| F2: E9's perturbation baseline compared clustering replays with the purified `themes.jsonl`, so it would fail once live verdicts exist. | Medium | `scripts/measure_e9.py` compares with `purity_input.json["themes"]` when present. |
| F3: `ask_cache.json` survived a membership change, so rehearsed answers could cite removed reviews. | Minor | It is added to the invalidation list. `prerun_ask.py` is re-run after the downstream rebuild. While a purity pass is mid-run, a running `serve.py` has no `run.json`. |
| F4: `retry_pending` exited 0 with only per-batch warnings. | Minor | One aggregate `FALLBACK: purity:` is logged and recorded. Unparseable answers stay cached by design (`label/cache.py`) and count under `unparseable_count`; their blocks are kept. |
| F5: labels were not tied to the themes they describe, and founding IDs recur across rebuilds. | Minor | The label stage records `themes_sha256` in `label_stats.json`. A new purity generation refuses labels whose hash is not the current `themes.jsonl` (`test_labels_for_another_themes_build_are_refused`). |
| F6: after publication the planner re-planned from purified themes, and parts of the budget were unstated. | Minor | The planner uses the frozen `purity_input.json` snapshot when present, reports `labels_describe_current_themes`, and notes the unbudgeted `prerun_ask.py` refresh and the re-ask re-sampling on resume. |
| The re-ask prompt said "independent agreement recheck". | Nit | Changed to the neutral `"batch": "A" / "B"` marker. |
| `off` showed `"awaiting_labels"` in `themes_meta.json`. | Nit | It now shows `"off"`. |

Test gaps the reviewer noted and left open:

- the fake judge keys on a word, so "mixed review kept" proves plumbing, not semantics;
- the runner's pass-through of `--purity-model` is not directly asserted.

The live spot-check file is the semantic check.

## Live results on Spotify (orchestrator, 2026-10-22)

Run at commit `49fc2ba` with `gemini-3.8-flash` (free tier). Before the run:

- the planner was re-run on the real datasets (budgets matched the worker's);
- a one-request quota check passed;
- both datasets were backed up to `data/cache/prepurity-2026-10-22/`.

Commands (single-pass, the shipped pipeline):

1. `--from label --until label --no-split --offline`. This recorded `themes_sha256`. Every label came from the cache (37/37 and 28/28), and the content is identical to the backup apart from the cache flags.
2. `--from purity --until purity --no-split`, live.
3. `--from group --no-split`, live.

| | `spotify_6w` | `spotify_90d` |
|---|---:|---:|
| Eligible themes (incl. children) | 37 | 28 |
| Candidates / judged | 5,257 / 5,257 | 9,944 / 9,904 |
| Judged off-topic (share of judged) | 2,024 (38.5%) | 4,029 (40.7%) |
| Blocks sent to noise | 1,342 | 3,095 |
| Noise blocks before → after | 5,722 → 7,064 of 19,923 | 10,106 → 13,201 of 42,578 |
| Themes dropped below minimum size | 0 | 0 |
| Judge calls (first + re-ask) | 188 | 303 |
| Unresolved | 0 | 40 (one batch returned an unknown id; kept) |
| Re-ask agreement / Cohen's κ | 0.901 / 0.794 (526 pairs) | 0.875 / 0.740 (991 pairs) |
| Relabel calls; final verdicts | 36; 37/37 VERIFIED | 29; 28/28 VERIFIED |
| Group-label calls; topics before → after | 5; 11 → 11 | 3; 10 → 11 |
| Elapsed (purity + downstream) | 27 min | 45 min |

- **Spot-check files** (30 judgements each: 15 off-topic, 15 kept) are in `data/processed/<dataset>/purity_spotcheck.md` and go on the owner review page.
- **The orchestrator's own reading** of 36 sampled `spotify_6w` judgements across four high-rejection themes found the drops genuinely off-topic for their theme:
  - generic praise or ad complaints in the offline-download theme;
  - gibberish and other-game text in an ads theme;
  - audiobook complaints in the podcast theme.

  The kept reviews were on-topic, including terse or non-English ones. Rejection is high inside the least typical quarter because that quarter is where the stray members collect. Whole-theme removal shares are lower: 1,342 of 19,923 blocks, and 3,095 of 42,578.
- **Rehearsed /ask answers** on `spotify_90d` were re-asked live, because `ask_cache.json` had been invalidated. All 4 are VERIFIED. The two widget questions behave as before: an on-topic widget answer, and an honest no-evidence answer for "last week".
- **Temporal, with change 14's rule:**

  | | `spotify_90d` | `spotify_6w` |
  |---|---|---|
  | Flagged theme-days | 201/1,100 → 9/1,050 | 117/408 → 15/380 |
  | Shifting themes | 5 → 1 | 6 → 1 |

  See `docs/records/2026-10-22-shifting-after-purity.md`.
- **Temporal FALLBACKs:** the gate's `e` input is now out of range on `spotify_6w` (|z| > 4 in 6.5% of theme-buckets, against a 5% threshold); outputs are unchanged. On `spotify_90d` that FALLBACK is gone, and the memory-frozen FALLBACK moved from 58.7% to 52.0%.
- **E9 on `spotify_6w`: PASS.** Two cold runs and one warm run produced identical `themes.jsonl`, and its hash is exactly the live purified file's (`a9d2315c…`). The judge was served entirely from the cache (188 hits, 0 calls), and the perturbation check passed against the pre-purity membership (`data/cache/e9/post-purity/spotify_6w/`).
- **E9 on `spotify_90d`: PASS.** The run was made from an isolated worktree at `0ff08cb`. A first attempt in the shared checkout broke when its second cold run imported the change 21 worker's half-finished grouping edit. The first cold run had already matched. Cold, cold and warm runs all produced identical `themes.jsonl`, equal to the live purified file (`4b19f814…`). Each judge pass came from the cache (303 hits, 0 calls), and the perturbation check passed (`data/cache/e9/post-purity/spotify_90d-isolated/`).
- **Known E9 limitation:** E9's scratch copy omits `cache/drift/`, so its runs have a null drift readout. E9's bar is `themes.jsonl` identity, which is unaffected.
- **Not yet purified:** `gplay_apps` and `steam_games`. They have pass-1 artifacts only (no temporal or report). They feed the splitter's group spaces, and they are deferred until a splitter path needs them (planner ceilings 248 and 278 calls).

## One-command build with purity: Hades (orchestrator, 2026-10-22)

`scripts/build_dataset.py` runs `run_pipeline.py`'s single-pass stages, so it has
included the purity stage since change 20. Its printed stage list still left purity out,
and it had not been run since purity landed.

- **Fix:** the printed stage list now names purity, and the "Labelling" line now reads
  "Labelling and purity checks". A new test,
  `test_printed_stages_match_the_single_pass_runner`, pins the list to `SINGLE_STAGES`.
  `tests/test_build_dataset.py`: 111 passed.
- **Run:** `scripts/build_dataset.py --steam 1145360 --rebuild --no-serve`, live, after a
  one-call quota preflight (OK, `gemini-3.8-flash` served). The previous build was backed up
  to `data/cache/prepurity-hades-2026-10-22/` (local, gitignored). The run pulled a fresh
  raw file (1,849 reviews, dated 2026-10-23 UTC) and merged it into the existing records.
  It exited 0; the purity stage took 407 s.

| | Before (2026-10-21 build) | After this rebuild |
|---|---|---|
| Records | 1,303 | 1,313 |
| Themes (top-level) | 28 | 29 |
| Theme labels | 34/34 VERIFIED | 36/36 VERIFIED |
| Topics | 16 | 21, all VERIFIED |
| Purity | none | 58 judge calls, 102 blocks to noise, re-ask κ 0.93 (43 compared), no fallbacks |

- **Live calls:** 123 new cached Gemini responses: 58 purity judgements, 4 topic labels,
  and 61 theme labels across the label and relabel passes.
- **Serving:** `serve.py --dataset steam_1145360 --offline --no-ask-model` (launch config
  `api-steam-hades`) and the React dev server, in the built-in browser. `/topics` returned
  21 topics, all VERIFIED, and a topic detail returned 200. The React page rendered the topic
  cards with verified evidence quotes and logged no console errors.
- **Read with care:**
  - Ten new records and the purity pass both changed the themes, so the rise from 16 to 21
    topics is not attributed to either. Some new topics are near-duplicate praise, for
    example "Addictive and Highly Replayable Gameplay" (5 themes) beside "Addictive 'Just
    One More Run' Gameplay Loop" (1 theme).
  - The temporal gate reports the same FALLBACKs as before on this Steam data: inputs
    outside its training range, and memory frozen in 70.4% of theme-buckets. Some topic
    strengths are therefore near zero. "Praise for Vast Dialogue and Storytelling" ends at
    about 9e-7, which its card shows as "0.0000 latest strength" under a rising chart. Its
    predecessor theme ended at about 8e-7 before this rebuild, so this is the known
    real-data gate limit (PLAN-013 change 5), not a purity effect.
- `gplay_apps` and `steam_games` are still not purified; this was a separate dataset.
