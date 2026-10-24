# E10 tightening — PLAN-013 change 14 (2026-10-22)

## Result and scope

Selected and implemented `loo_support_n5_p2_s0.5`. Held-out seed 2 passes the
registered E10 bars. The previous E10 attempt 2 PASS remains unchanged. This is
a post-rule, not a retrained or recalibrated gate. Frozen model SHA-256:
`3359e2e42724101914c386610445f1a3bc3a17c6911462858fb88d4fab2aaeaf`.
Weights, theta=0.1, k, feature scaling, centroids and memory recurrence are unchanged.

The synthetic success has important limits: partial-drift recall drops to 0/10
on seed 2; 24/50 new stable/contamination series still have a flag somewhere
outside the contamination episode; none of the 11 current real latest-readout
flags survives, including the two examples judged potentially real. This is
not real semantic validation or owner sign-off. The purity rebuild requires a
new diagnostic by the orchestrator, not post-hoc rule selection here.

Run folder (all experiment outputs, copied inputs, scripts and logs):
`C:/Users/Hao Guo/.claude/delegations/unwrap2-p013c14-astra-1/`.
No existing dataset/cache file was written. No network, model downloads,
training, paid calls, delegation, commits or pushes were used. The existing
cached real BGE template vectors were copied byte-for-byte. The hazardous
`train_vector_gate.py real` command was not invoked or modified; direct temporal
calls used `UNWRAPATHON_DATA_DIR=<run folder>/data` and copied gate artifacts.

## Diagnosis and benchmark

On small days, individual loose blocks pull the centroid toward themselves.
A large delta need not represent a shared direction. The ads example's current
bucket has minimum leave-one-out delta 0.207802 (still above theta), but zero
of its six blocks prefers the other five blocks to prior memory. Merely keeping
delta above theta after every deletion does not resolve unrelated outliers.

`make_panel` retains all original types, seeds, RNG calls, centring and labels;
optional `blocks` capture saves the actual sampled vectors without new draws.
A pre-edit toy-panel SHA pin and capture/no-capture identity tests protect the
original arrays. Legacy validation F1 reproduces E10 attempt 2 exactly.

`make_small_n_panel` is a separate panel with its own pooled burn-in centre and
RNG `SeedSequence([seed, 14])`; its rows never affect the original E10 panels.
Each seed has 50 matched pairs, 64 buckets, n uniformly 5–9 per bucket, a shared
source topic/count sequence/pre-event draws, onset 24–39, duration 2–4:

- `contamination`: replace floor(n/2) blocks during the episode with blocks
  from distinct other planted topics, redrawing topics each day; return to
  source afterward. Always negative. Event FPR includes onset through end+2.
- `small_n_shift`: at onset and thereafter, ceil(0.8*n) blocks move to one
  fixed different topic together. Positive labels run onset through end+2;
  timely hits must fall in onset..onset+2. No count-conditioned exclusions.
- Raw centroids are normalised means; subtract the equal-bucket pooled first-14
  reference, exactly as `centroids.py`. Each synthetic block is one record.

Protocol wording says "minority", but its explicit floor(n/2) formula includes
exactly half on even-n days. The formula was implemented unchanged; the fixture
assertion was corrected from <0.5 to <=0.5 before any scoring. A second fixture
assertion was corrected from negative to nonpositive support for an outlier
whose leave-one-out centroid equals memory. Neither changed the protocol/grid.

Actual off-topic block-to-prior-memory delta quantiles (min, p10, median, p90,
max): validation [0.598675, 0.921556, 1.116408, 1.276070, 1.488886]; held-out
[0.628499, 0.940813, 1.107907, 1.308802, 1.391141]. Thus injected blocks really
are distant in the gate's space; no panel was filtered using these scores.

## Frozen protocol and selection

`protocol.json` was written before any candidate scoring, SHA-256
`037766b4e809789cf9e5508586defc87ffe151dbcc0513a249c2bde256fd64ec`.
Validation receipt: 2026-10-22T23:29:43.460704+00:00.
Selection freeze: 2026-10-22T23:31:05.807844+00:00.
Held-out receipt: 2026-10-22T23:31:50.244651+00:00.

Training seeds 1,200–207 are descriptive; selection uses validation 3–106 only.
Held-out seed 2 is generated/scored once after GO, not used to reselect. This
single requested panel has only ten events of each original E10 type; it is
not a replacement for attempt 2's 64-panel result or unseen-topic evaluation.

Grid: evidence N (none), D (every leave-one-out delta >= frozen theta), S (at
least half the blocks have positive leave-one-out support), B (D and S), crossed
with minimum n {5,8,10} and persistence {2,3}: 24 candidates. N/5/2 is the legacy
reference, not eligible for selection. All rules require existing p>=0.5.
For block j, support is
`cos(v_j-centre, unit(sum(other raw blocks))-centre) - cos(v_j-centre, m_before)`.
The block cannot vote itself into the reference. This is NOT the whole-corpus
consolidation/quote space. Deletion does not apply an n-1>=5 guard.

Feasible candidates must pass every original validation E10 bar, have new
small-n timely recall >=0.8, and improve contamination-event FPR over legacy.
Minimise contamination FPR; ties prefer fewer changed knobs, no per-block test,
lower n, shorter persistence, then enumeration order. No ties affected selection.
If no candidate was feasible, the protocol required STOP before seed 2; if
held-out failed, no reselection or default promotion was permitted.

## Validation table

Full/partial/blip denominators are 1,040 each. New-type denominators are 5,200
each. F1 is on original E10 buckets only; the new types cannot inflate it.
S and B have support_share=0.5. "Yes" means every selection constraint passes.

| # | Evidence | n | Persist | Full recall | Partial recall | Blip FPR | E10 F1 | Contamination FPR | Small-n recall | Feasible |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | N, legacy | 5 | 2 | .998077 | .173077 | .046154 | .557660 | 1.000000 | 1.000000 | reference |
| 1 | N | 5 | 3 | .959615 | .035577 | .007692 | .494129 | .752692 | 1.000000 | no |
| 2 | N | 8 | 2 | .953846 | .137500 | .020192 | .539273 | .270577 | .259808 | no |
| 3 | N | 8 | 3 | .867308 | .018269 | .000000 | .460505 | .062308 | .062115 | no |
| 4 | N | 10 | 2 | .887500 | .101923 | .009615 | .514404 | .000000 | .000000 | no |
| 5 | N | 10 | 3 | .782692 | .016346 | .000000 | .429489 | .000000 | .000000 | no |
| 6 | D | 5 | 2 | .994231 | .077885 | .028846 | .549454 | .993077 | 1.000000 | Yes |
| 7 | D | 5 | 3 | .925000 | .007692 | .001923 | .473198 | .704615 | 1.000000 | no |
| 8 | D | 8 | 2 | .945192 | .055769 | .014423 | .527857 | .261346 | .257692 | no |
| 9 | D | 8 | 3 | .836538 | .005769 | .000000 | .440587 | .058077 | .060962 | no |
| 10 | D | 10 | 2 | .874038 | .043269 | .005769 | .501024 | .000000 | .000000 | no |
| 11 | D | 10 | 3 | .764423 | .004808 | .000000 | .410843 | .000000 | .000000 | no |
| 12 | S, selected | 5 | 2 | .947115 | .011538 | .041346 | .513672 | .026731 | 1.000000 | Yes |
| 13 | S | 5 | 3 | .607692 | .000962 | .003846 | .421583 | .001346 | .996154 | no |
| 14 | S | 8 | 2 | .889423 | .006731 | .020192 | .489848 | .001731 | .259615 | no |
| 15 | S | 8 | 3 | .550962 | .000000 | .000000 | .389289 | .000000 | .061923 | no |
| 16 | S | 10 | 2 | .815385 | .004808 | .009615 | .461773 | .000000 | .000000 | no |
| 17 | S | 10 | 3 | .497115 | .000000 | .000000 | .360419 | .000000 | .000000 | no |
| 18 | B | 5 | 2 | .947115 | .008654 | .025000 | .508662 | .014615 | 1.000000 | no |
| 19 | B | 5 | 3 | .604808 | .000962 | .001923 | .411808 | .000769 | .996154 | no |
| 20 | B | 8 | 2 | .889423 | .004808 | .014423 | .483558 | .000769 | .257692 | no |
| 21 | B | 8 | 3 | .549038 | .000000 | .000000 | .380568 | .000000 | .060962 | no |
| 22 | B | 10 | 2 | .815385 | .002885 | .005769 | .455516 | .000000 | .000000 | no |
| 23 | B | 10 | 3 | .496154 | .000000 | .000000 | .352762 | .000000 | .000000 | no |

Frozen baseline validation F1: EMA .511750821, no-memory .000000000 (its E10
FPR-safe endpoint, not a missing fit). Selected E10 counts: full 985/1040,
partial 12/1040, within 526/1040, blip 43/1040, control 56/1040; TP=8247,
FP=4238, FN=11378; conditional mean/max hit delay 1.332239/2.
New contamination FPR 139/5200, Wilson95 [.022684,.031476]; small-n recall
5200/5200. However whole-series contamination/stable FPR is 2709/5200 and
bucket FPR 5306/260000. The targeted episode result does not eliminate general
small-day sampling noise. S wins over D because D barely improves contamination.
Larger n loses small-n positives; longer persistence loses original E10 F1.

Training (not selected on): full 89/90, partial 1/90, within 39/90, blip 0/90,
F1 .514930808; contamination 13/450 and small-n recall 450/450.

## Held-out seed 2: E10 PASS, once

| Method | Full | Partial | Within | Blip FPR | E10 F1 |
|---|---:|---:|---:|---:|---:|
| Original frozen gate | 10/10 | 2/10 | 3/10 | 1/10 | .489913545 |
| Selected post-rule | 10/10 | 0/10 | 3/10 | 0/10 | .457516340 |
| Frozen EMA | 10/10 | 2/10 | 3/10 | 1/10 | .446280992 |
| Frozen no-memory | 0/10 | 0/10 | 0/10 | 0/10 | .000000000 |

All registered E10 checks pass: full recall >=.8, blip FPR <=.1, F1 strictly
beats both baselines, partial reported, timely hits with maximum delay 2.
Selected TP=70, FP=46, FN=120; control 0/10; 13 timely hits, mean delay
1.307692, max 2. Full Wilson95 [.722467,1], blip [0,.277533]: point-estimate
PASS is not evidence that those population bounds meet E10 with confidence.
F1 falls versus legacy; the pre-registered bar was to beat the two baselines.

New types: legacy contamination 50/50, selected 0/50 (Wilson95 [0,.071348]);
small-n recall 50/50 ([.928652,1]), max delay 1. Whole-series FPR remains
24/50 (.48), and bucket FPR 39/2500 (.0156). All model/scoring dependency
hashes matched the freeze. Saved held-out arrays permit audit without another
model call. No test data changed the selected rule.

## Implementation and compatibility

`drift_rule.py` implements immutable rule parameters, raw-block leave-one-out
geometry and persistence on the ORIGINAL defined subsequence. An undefined
gap carries qualification; a defined bucket failing n, p or evidence resets
it. Every tightened flag is a subset of legacy flags. Memory, p and delta are
never modified. Real n still counts distinct countable records; support votes
are blocks, so multiple blocks from one review can have multiple votes. This
is block robustness, not a leave-one-record-out guarantee.

`drift_readout.py` defaults to the selected rule after the held-out PASS.
`stage.run_stage(..., drift_rule=LEGACY_RULE)` explicitly restores previous
behaviour; import `LEGACY_RULE` from `unwrapathon.temporal.drift_rule`.
Both `meta.drift.rule` and each non-null theme's `drift.rule` in temporal.json
record name, version, min_n, persistence, loo_delta, support_share, space,
probability threshold and gap policy. Missing-input fallbacks record the rule
too. The quote floor/space remains separate and unchanged. Report/UI schemas
are outside scope: rule metadata is guaranteed in temporal.json, not run.json.

## Real diagnostic only, current pre-purity snapshots

| Dataset | Original flagged/scored | Tightened flagged/scored | Share before -> after | Latest flags |
|---|---:|---:|---|---|
| spotify_90d | 201/1100 | 16/1100 | 18.27% -> 1.45% | 5 -> 0 |
| spotify_6w | 117/408 | 10/408 | 28.68% -> 2.45% | 6 -> 0 |

All 11 latest-readout flags are rejected. Current-day distinct-record n and
block count are separate. Support is positive leave-one-out score count/blocks;
"previous" is the previous original scored bucket, which may be days earlier.
All current-day minimum LOO deltas exceed .1; the selected support test, not
LOO delta, is what rejects them. Passing today alone does not satisfy persistence.

| Dataset | Theme ID / label | Readout date | n / blocks | Min LOO delta | Support current | Support previous (bucket) |
|---|---|---|---:|---:|---|---|
| 90d | th_308039fbb6f0fe0a / Mixed Feedback on AI Features and DJ | Oct 03 | 6/7 | .220178 | 2/7 | 3/6 (62) |
| 90d | th_5fa3b6be5604fc15 / Excessive Ads Between Songs | Oct 18 | 6/6 | .207802 | 0/6 | 0/8 (84) |
| 90d | th_7c69c1a38619724c / Excessive and Annoying Advertisements in App | Oct 18 | 9/9 | .187920 | 3/9 | 0/5 (83) |
| 90d | th_aee8b42572598c0c / Discontent with New Widget Update | Oct 19 | 8/8 | .120103 | 5/8 | 0/6 (87) |
| 90d | th_e2234406960bd775 / Best Music Streaming App | Oct 13 | 6/6 | .283771 | 4/6 | 1/5 (71) |
| 6w | th_1158f69440b0e2e7 / Best Music Streaming App Feedback | Oct 13 | 5/5 | .363876 | 3/5 | 1/5 (28) |
| 6w | th_7bfca425c12527fc / AI Music and Recommendation Dissatisfaction | Oct 19 | 5/5 | .326979 | 4/5 | 1/5 (38) |
| 6w | th_87ff40743145d36a / Great App for Music and Podcasts | Oct 14 | 5/5 | .151027 | 0/5 | 0/6 (34) |
| 6w | th_9215ad48411a72c9 / Ads and Playback Issues During Podcast Listening | Oct 18 | 6/7 | .126109 | 1/7 | 6/16 (39) |
| 6w | th_977db01bc90fc940 / App Has Too Many Ads | Oct 18 | 6/6 | .222797 | 1/6 | 2/5 (36) |
| 6w | th_aea46a0e662653fc / Offline Listening and Downloading Feature Requests | Oct 16 | 7/7 | .307745 | 4/7 | 2/5 (35) |

`real_diagnostic.json` preserves EVERY block ID, LOO delta and support score for
both observations, along with p, n, block count and qualification. Original,
legacy and tightened temporal snapshots are retained separately. Legacy flags,
history, p, delta, readout buckets and quotes exactly match the supplied snapshots
(after removing only the additive rule field). Scalar outputs match exactly
between legacy and tightened runs except elapsed seconds. All 23 protected
original input/artifact hashes and all copied non-output inputs are unchanged;
no concurrent dataset mutation was observed. Real diagnostics occurred only
after selection and held-out scoring. No semantic judgement was used to tune.

## GitNexus and verification

Every existing edited symbol was impact-checked with `-r Unwrapathon` and its
file path before editing. HIGH risks were announced first. AST searches
confirmed definitions/call sites, including dynamic pipeline dispatch.

| Symbol | Risk | Impacted | Action |
|---|---|---:|---|
| make_panel | LOW | 3 | Optional block capture only; old-panel identity test |
| build_readout | HIGH | 3 | Post-rule and metadata, no gate changes |
| load_readout | LOW | 3 | Forward optional rule, retain fail-closed inputs |
| _meta | HIGH | 4 | Add rule metadata |
| temporal.stage.run_stage | LOW | 2 | Forward explicit rule option only |

No zero-caller result occurred. The graph omitted script/test callers that
ast-grep found for make_panel, so LOW is not exhaustive coverage. New functions,
the new module/test file, and appended tests had no pre-existing-symbol edits.
Planning files and all other workers' files were left untouched.

Focused pytest: 156 passed in 5.77s. Ruff over `src scripts tests`: all checks
passed. Both required ast-grep forbidden-pattern searches: no output, exit 1.
Full pytest (`-q`, with basetemp under the run folder): 1 failed, 1421 passed,
1 skipped, 20 warnings in 190.03s. The sole failure is
`tests/test_config.py::test_settings_match_spec`: the parallel purity work added
`theme_purity_rule='capped_mad'`, `theme_purity_floor=0.45` and
`theme_purity_mad_k=3.0`, absent from the expected dictionary. The config diff
confirms those additions; the isolated test fails identically in 0.19s without
importing the temporal modules. This task did not edit config or that test,
and leaves the unrelated failure to their owner. Warnings are UMAP's supplied
neighbour-index warning and sklearn's HDBSCAN copy-default warning.
`git diff --check` passes (only Git's existing LF/CRLF notices).
Initial focused test run had the two fixture-assertion errors described above;
initial Ruff found import formatting and one dictionary-iteration style issue,
then an unused import after default promotion. These were corrected without
changing any scored implementation dependency.

Audit under Python `-O`: PASS. Independently reconstructs pooled counts, F1,
selection, event hits and saved post-rule flags; does not regenerate or run
held-out inference. No independent reviewer or subagent was used.

Artifact SHA-256 values:
- selection.json: `faa93f380e47819ebb42d4bd6d4916a181d743e9dce979583d4faf1f39bda407`
- heldout.json: `e36a30d4c81c7ac05087c58eef7e14c54d59b135f19439a2a0c256ced079ae68`
- real_diagnostic.json: `5519c865ad54e4d86faa6b7a8ab9b2e03093cac655afd380694e4dcffd4ad801`
- template bank: `47534f7a7542a88e8b9387b2e2f3ffb3dc30c3aad9d2090bcdc61e046507700d`

Exact per-panel counts, Wilson intervals, full 24-candidate results, input/source
hashes, exclusive receipts and test output are in the run folder. Remaining
acceptance outside this task: post-purity real readout and owner sign-off.

## Review (Opus, high effort, read-only, 2026-10-22)

**Verdict: PASS with minors.** It confirmed:
- the protocol was frozen before any candidate was scored, and selection used validation seeds only;
- held-out seed 2 was scored once, and the real diagnostic ran after selection;
- the legacy validation F1 (.557660) and EMA F1 (.511751) match E10 attempt 2 exactly, and `data/cache/drift/v2/` is untouched;
- leave-one-out support uses the same raw-sum, normalise and centre steps as `centroids.py` and the pre-update memory the gate used, so it is causal;
- `LEGACY_RULE` reproduces the previous flags on every panel, and the gate maths, weights, θ, k and model SHA are unchanged.

**Fixed by the orchestrator:**
- `drift_rule.py` no longer defines a second `DEFAULT_RULE` (it pointed at the legacy rule, unlike `drift_readout.DEFAULT_RULE`).
- A test now pins the deployed default, `loo_support_n5_p2_s0.5`, and checks it is recorded in `temporal.json`.

**Disclosed limitations:**
1. **A thin validation margin.** Validation F1 was .513672 against EMA's .511751, a margin of .0019. This protocol required only "beats EMA" at validation, which the brief allowed. Under E10 attempt 2's validation go-ahead rule (F1 ≥ EMA + .01) the selected rule would have been a STOP; only D/5/2 clears +.01 there. On held-out the margin is .0112.
2. **What the rule redefines.** In effect, Shifting now means "most of the day's reviews moved together".
   - The new `small_n_shift` positive is easy: 80% of a bucket jumps to a different planted topic.
   - Partial drift (up to 30% of a theme) cannot reach a 0.5 support share by construction: validation recall .0115, held-out 0/10.
   - A new complaint emerging as a minority inside a theme is therefore out of reach. Both real flags the orchestrator read as plausible are that kind:
     - `spotify_6w` podcast playback, 2026-10-18: support 1/7, and the previous bucket 6/16;
     - `spotify_90d` forced AI, 2026-10-03: support 2/7.
   - That case belongs to the Emerging (volume) path, or to a separate pre-registered minority-cohesion test (do the reviews far from memory agree with each other?), which would need the owner's approval.
3. **The looser grid option is not a compromise.** D/5/2 (every leave-one-out delta ≥ θ) has a contamination false-flag rate of .993, against legacy's 1.000. On real data it would keep 10 of the 11 latest flags, including the 7 reworded-content flags.
4. **Remaining flags look like noise.** After tightening, 1.45% (90d) and 2.45% (6w) of theme-days are flagged. That is about the synthetic stable-series noise floor (≈2.0% of validation buckets, 1.56% held-out), so the remaining flags are mostly small-day sampling noise.
5. **Votes are per block,** so a review with two blocks votes twice.
6. **The legacy option is reachable only from Python** (`temporal.stage.run_stage(drift_rule=LEGACY_RULE)`); there is no CLI flag.

**Next.** The real readout is re-run after PLAN-012 change 20's purity rebuild, and owner item 4 is asked again on that list, with limitation 2 stated.
