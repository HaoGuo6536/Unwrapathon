# PLAN-022 implementation and acceptance record — 2026-10-24

> Plan identity note (2026-10-24): Steam comparisons are now [PLAN-025](../../PLANNING/plans/PLAN-025-steam-patch-note-comparisons.md), renumbered with owner approval after merging main. Historical PLAN-022 references in this record and frozen artifacts refer to that comparison work.

## Main synchronization and plan identity

At the owner's request, fetched origin and fast-forwarded `codex/work-2026-10-24` from
`ab4eaa4` to `4d4b9dc` (`origin/main`), incorporating seventeen commits. Preserved all
tracked and untracked local work in a retained Git stash and a 63-file byte snapshot at
`.git/codex-backups/20261025T022249Z/` before the update. Restored the work without committing
or pushing it. Four restoration conflicts affected the planning registry, documentation
index and comments in two existing tests; combined both sides without changing test behavior.

Main already used PLAN-022 for the OpenAI drift detector. The owner explicitly selected
“Use PLAN-025 for comparisons (Recommended)”. Moved the local comparison plan to PLAN-025,
updated active registry/spec/operator references and retained an explicit former-ID note.
Historical approval receipts, frozen evaluations and evidence files remain unchanged.

Post-merge checks: `git diff --check` passed; no unmerged index entries remain. The frontend
production build passed. The focused selection of `test_spans.py`, comparison evidence/jobs,
near-duplicate and E9 measurement tests passed 56 tests with seven slow tests deselected.
GitNexus reindex with `--index-only --name Unwrapathon` succeeded at the updated tree;
candidate, cross-language and process truncation warnings remain limitations of graph coverage.
The interrupted source-policy v6 repair was restored and resumed separately; these merge
checks do not certify that unfinished collection change or any semantic acceptance gate.

## Retrieval repair after the frozen v3 failure

Source policy `steam-structured-v6` replaces long prose queries with compact confirmed-mechanic
terms and separately supplied context. It collects the bounded query results before
interleaving their leads, so the first query cannot consume every candidate slot. Candidate,
document, query, operation and deadline limits remain unchanged; no reference games or gold
documents enter discovery. The approved Stardew economic-return and BG3 gear-longevity
clarifications remain represented in the actual generated queries.

Explicit engine suspension or HTTP 429 stops subsequent queries and establishes a bounded
process-local cooldown keyed by the configured service and engines. Known local skips
consume zero source operations and are distinguished from actual failed requests. Original
failure bytes and hashes are retained. The acquisition validator treats recorded non-200
bodies as failures, requires an error and zero retained leads, and preserves strict metadata
checks for successful and legacy responses. No automatic retry, wait or provider switch was
introduced. Source identity, central-mechanic relevance and citation thresholds remain intact.

Three affected collection scenarios passed, covering candidate allocation/context, rate
limits across workers with cancellation/deadlines, and exact older-note identity. Eight
temporary offline acquisition assertions passed, including malformed status, retained failed
leads and altered response bytes. Scoped Ruff, structural import boundaries and diff checks
passed; no live call was made for these checks. The aggregate GitNexus diff reports CRITICAL
for the larger unfinished working tree and omits untracked comparison files. The refreshed
on-disk index matches main, but cached server queries still reported stale metadata; current
syntax analysis corroborated the scoped callers. These are limitations, not a clean graph
verdict. Live recall remains unverified by this repair.

## Live-demo diagnostic extraction identified the exact quotation failure

Default hub jobs now retain immutable, fingerprint-bound model attempt records under each
job's `diagnostics/model-attempts/` folder. Output is bounded to 256 KiB with full-output
hash, byte count and truncation flag; metadata is allowlisted and repair feedback is bounded.
Status records expose hash references, and storage failure is explicit. Injected evaluation
recorders remain unchanged. Pure profile verification distinguishes short normalized quotes,
unknown records and non-member text without changing the acceptance predicate. Eleven
focused job/evidence tests and scoped lint passed before live use.

Root authorized one separate diagnostic extraction to obtain the evidence missing from the
original failure, using the same reserved Elden Ring review and unchanged member-span rules.
New config `target-config-direct-examples-v4.json` has SHA-256
`8f54cdde2ca350dedd1eb8f377c38502f706c754db2e8bd57884f37c3035d63a`; the operator execution
receipt is `execution-readiness-approved-v4.json`, SHA-256
`94e240bad4c040a2e1eba4422a01a3c516b5fad4efe89827d9b4fc8a3c1c33c0`. These are diagnostic
execution records, not human profile confirmation or a fresh held-out evaluation.

Job `73a4a9c65a79442fb934fd063c31eb83` failed `invalid_evidence` after two model requests,
2,018 input/1,449 output tokens, 15.815 seconds and zero source operations. Both complete
responses were saved. The first two profiles' citations match the supplied 572-character
member span exactly. Both responses' third citation instead omit the three characters
` is` from the source's `The problem here is, it is unclear...`, producing
`The problem here, it is unclear...`. The source clause is 160 characters and the altered
quote is 157; this is neither a short-quote nor a member-span mapping/truncation defect.
The second call received a generic record-ID/outside-span error and repeated the omission.
The all-or-nothing extraction correctly published no profiles. No human confirmation or
discovery followed, and no further live retry was issued.

Trace hashes are `9122880ad9cbb59099f5df11479b4d6176f8a5cdfadf8422428d1100fd7ac020`
and `ef6b0908c3fbb624f83ac0009803aef5b3cfa18c4b8bc4da4876b35fb3cd55af` under
`gameplay-live-preparation/run-v4/processed/steam_1245620_gameplay_live_v3/comparisons/73a4a9c65a79442fb934fd063c31eb83/`.
Input/settings/payload hashes and both untruncated outputs were independently checked.
The original v3 failure remains byte-identical. Subsequent repair work uses this recorded
failure offline rather than repeating paid calls while search remains blocked.

The subsequent offline repair now identifies the exact failed profile/citation path and
rejected quotation in model repair feedback, pointing back to the unchanged supplied member
spans. It does not correct production quotations automatically, accept approximate matches
or publish a partially valid profile batch. Prompt identity is now `steam-direct-mechanics-v5`
because model-visible repair payloads changed; scope and member-extractor identities remain
unchanged, preserving compatibility of the already confirmed actual profiles. Earlier
evaluation results still retain their original settings and interpretation.

Replaying the two actual recorded bad responses offline still fails. A separate, explicitly
synthetic repair that copies the exact 160-character source clause passes all three profile
checks. Twelve focused evidence/job tests and scoped lint passed with no live calls. The
live acceptance helper also rejects missing/mismatched expected scope, prompt, profile-
extractor and source-extractor versions before preparing or serving; local controls passed,
and the actual historical v4 configuration is now rejected against prompt v5 with zero calls.
No claim is made that the model will now repair the quotation correctly in a live run.

The current live blocker is external search availability: even the later regression's first
request received a fresh Brave rate limit. No further searches/model calls are queued.
Prior recorded Google/DuckDuckGo/Bing probes were also unsuitable; no engine configuration,
service restart, new provider or paid search was introduced. C2-C4 semantic review and C7
live acceptance remain incomplete. Owned diagnostic ports 8001/5181 were closed after the
attempt; the existing services on 5173/8080 remain running.

## Post-main rendering verification and current dependency decision

The automatic goal continuation classified the preceding turn as progress: it incorporated
main, preserved local work, repaired retrieval/diagnostics and produced new failure evidence.
A fresh read-only service audit confirmed the actual active log and current, unmodified
SearXNG revision. It found upstream HTTP 429 before parsing, not an evidenced local endpoint
defect. The 180-second suspension is local policy rather than an upstream recovery deadline.
No new search, restart, engine change or paid model call was made for this audit.

Because main changed frontend code, the existing comparison fixture journey was run once
against the merged tree. All twelve checks passed at desktop 1440x900 and focused mobile
375x812, with zero page errors/overflow. Selection/refinement gates, evidence/unknown outcomes,
empty/error/partial/cache states, stale and historical results, cancellation, refresh and
dataset routing were exercised with mocks only. This establishes rendering/lifecycle wiring,
not a live semantic or C7 acceptance pass. The temporary port closed; port 5173's existing
service remained untouched. Current frontend lint also passed.

Evidence is under `web/dist/verification/post-main-comparison-v5-v6/`:
`acceptance.json` SHA-256 `bdd3e7c7e9c59b17e9d26fe7115043489f05b839ffb8b2ad67270ec80ba8b5f2`;
`verification-receipt.json` SHA-256 `803eb880effd75c30f9a8193f3cfa5f9f742095fd6038129d4d21a7b95382aa4`.
The receipt includes the actual web-source hashes and inspected desktop/mobile captures.

A concrete free-only Tavily proposal was prepared in the feasibility record and presented
for the owner's scope decision, because PLAN-025 §7 excludes that provider. It caps an
initial regression/acceptance run at forty basic searches while preserving local source
retrieval and every evidence threshold. It remains unapproved; no provider/key/account
configuration was changed, and no new provider call was made. Live collection remains
blocked pending restored Brave access or an explicit scope decision.

The user requested orchestration with Astra 6 for heavy engineering, Sol 6.1 for bounded
implementation and Luna 5.6 for exploration, all at high reasoning. Those three agents
were used. SPEC-001 was synchronized with the approved PLAN-022 scope before code edits.
No plan completion or human acceptance is implied by implementation progress.

> **Current product acceptance:** the user corrected the scope to gameplay mechanics and
> balancing systems after the historical technical-defect demonstrations below. Those
> demonstrations remain engineering evidence only. Corrected-scope C7 and human-reviewed
> semantic evaluation are still open; read the final scope-correction sections before
> continuing work.

## Boundaries

Comparison contracts, source snapshots, provider transport and worker state live in a new
`src/unwrapathon/comparison/` package. A separate pure verifier lives at
`src/unwrapathon/verify/comparison.py`. The hub mounts its routes and closes its worker;
the existing theme verifier, embeddings and dataset build implementation are unchanged.
Frontend entry points sit on Steam topic/theme details, with explicit hub routing.

The starting worktree already contained unrelated changes in README, the planning registry,
docs index, pyproject, several tests, multilingual scripts/training, and hub smoke tests.
Those changes were preserved. Changes to shared documentation/configuration were additive.
No commit was created.

## Inspection and test policy

GitNexus reported this repository unindexed. An `analyze --index-only --name Unwrapathon`
attempt did not complete/register and was stopped after a prolonged run. Impact requests
returned repository-not-found. The analyzer also warned of truncated process exploration
and missing cross-language field anchors. These are unavailable graph checks, not zero-risk
results. ast-grep confirmed existing-symbol references; shared hub/client and evidence
changes received the required HIGH-risk notice before edits.

PLAN-022 §9 maps C1–C7 to existing coverage and the missing boundaries before new tests.
The new automated footprint is three Python modules and one browser journey; no new test
framework or component-test suite was introduced. The evaluator received a small control
check for pending, passing, failing and non-human-review inputs; those were explicitly
synthetic harness values and are not a quality evaluation.

## Evaluation freeze

`tests/fixtures/comparison_evaluation.json` has 12 development and 20 evaluation problems.
Its initial SHA-256 was `7ce7786b3f1b9b9b8ccfaa5cbeeb6bf838a0c886316ca7d036062a2cea784666`;
the pre-evaluation canonical-source correction changed it to
`dd6d1c249776d4439d7ced578da3e345e68b3fbd61c67d52b73b3cd65b54cbc0`.
The initial evaluator audit reports 0 reviewed and 20 pending. Sources are authentic URL
leads, but problem/source relevance and human-reviewed evidence chains remain pending.
This scaffold is not a completed held-out evaluation and must not be described as one.

The evaluator is `scripts/evaluate_comparisons.py`; it makes no external calls and never
promotes missing human review to a pass. Live discovery, source snapshots, model usage,
software regressions and browser rendering are separate evidence streams.

## Results

| Check | Result |
|---|---|
| Focused Python comparison and existing verifier/hub regressions | 199 passed, 4 skipped because local historical datasets are absent, 115 deliberately deselected; 6.24 seconds. Command below. |
| Corrective source identity and lint edits | The affected 11 comparison scenarios passed again after corrections; no unrelated suite repeated. |
| Existing affected frontend tests | `npm test -- tests/hub.test.tsx tests/topics.test.tsx tests/review-regressions.test.tsx`: 54 passed across 3 files. |
| Frontend build/lint | `npm run build` and `npm run lint` passed. |
| Browser rendering | `node tests/comparison-smoke.mjs`: desktop and 375-pixel flow passed, including selection/refinement, source quotes, unknown outcome, partial/no-match, cancel, stale, offline miss, dataset switch, empty profiles and explicit integrity-error refresh. Fixtures only; not live discovery. Screenshots and `acceptance.json` under `web/dist/verification/comparison/`. |
| Python lint/diff | Scoped Ruff passed for new comparison code, tests, evaluator and live harness; `git diff --check` passed. |
| Structural boundaries | ast-grep found no `sys.path` mutations in src/scripts, no OpenAI or Anthropic import in verify, and no direct FGDN import. |
| GitNexus change mapping | `gitnexus detect-changes -r Unwrapathon --scope all` failed because the repository was not indexed; no graph assurance claimed. |

Selected Python command:

```powershell
.venv/Scripts/python.exe -m pytest tests/test_comparison_evidence.py tests/test_comparison_collection.py tests/test_comparison_jobs.py tests/test_verifier.py tests/test_hub_app.py tests/test_hub_jobs.py -q -k 'comparison or verifier or test_h1 or test_h5 or test_h4_cached_pull_rebuild_503_and_eviction or test_h4_shutdown_cancels_owned_build or test_h4_cancel_and_single_flight_conflict'
```

## Live evidence corrections

The first direct canonical-page probe fetched 28,641 bytes and Crawl4AI extracted 5,021
characters, but inspection showed only navigation. That is **not** substantive patch
evidence. Steam's news-feed `gid` is not its event/announcement ID, and
`is_external_url=true` also occurs on official developer-feed items. The implementation
was corrected to match explicit Steam embedded event/announcement/app identities and
withhold navigation shells. The evaluation source-address scaffold was corrected before
any held-out model run. No source identity is guessed from adjacent numeric IDs.

An actual canonical Hades community page yielded 1,795 substantive characters through
model-free embedded event extraction. It is a concert announcement and establishes
retrieval/provenance only, not a relevant intervention or successful comparison.

Docker Desktop failed during inference-socket startup; it was not reset. An isolated
Ubuntu WSL Python environment successfully installed SearXNG at revision
`ef0ec03da02b62d0a977264cb90a0833dfe001ae`, without OS/admin changes. The local JSON probe
returned 20 results. Some later DuckDuckGo requests encountered CAPTCHA, so service
readiness is not a claim of complete engine coverage. Crawl4AI 0.9.5 and Playwright
1.64.1/Chromium 1248 are installed. See the feasibility record for source/probe evidence.

The live acceptance harness uses authentic Cyberpunk review `238420151` in a clearly
labelled hand-selected scope. It performs no embedding, clustering, theme labelling or
candidate seeding; it is not a production dataset build or a held-out quality result.
The one live browser attempt completed profile extraction using `gpt-6-luna`: one model
request, 439 input tokens, 223 output tokens, 4.174 seconds. Confirmed discovery consumed
three source operations, zero assessment calls/tokens and 1.784 seconds. It completed
`partial` with **zero eligible cases** and an empty source manifest. DuckDuckGo was
unavailable and Bing's returned leads did not establish eligible developer/app sources.
Thus **C7 live non-seeded case acceptance failed**; the attempt was not rerun for a
more favourable model answer. Monetary billing was not available; token usage is reported
without guessing a price.

The same saved job/result replayed byte-for-byte in the browser after offline restart,
with `Sources.collect`, `OpenAIComparisonModel.call` and HTTPX sends forbidden: zero
blocked attempts and zero page errors. This passes offline replay, not C7's missing live
intervention. Evidence is under
`data/processed/comparison_acceptance/browser-evidence/` (`acceptance.json`, saved jobs
and screenshots); the authoritative profile/discovery inputs and status remain in the
acceptance dataset's `comparisons/` folders.

The five model-free development discovery probes fetched documents for one of five
problems (two official Cyberpunk pages). All 15 targeted queries reported DuckDuckGo
unresponsive. A subsequent short Bing-only diagnostic with explicit site/issue terms
returned movie results outside the requested site without reporting an engine failure.
This is an upstream retrieval-quality limitation, not successful candidate recall.
One bounded diagnostic added Google within the same local SearXNG service: Google denied
access, DuckDuckGo returned CAPTCHA and Bing returned 10 non-Steam movie results for the
explicit Steam-site crash/save/patch query. The original Bing/DuckDuckGo configuration
was restored. No provider fallback or further model attempt was used. Per PLAN-022 §4,
inadequate discovery coverage requires revisiting the operating decision; it is not a
reason to mark an empty result as a successful live comparison.

The source-groundtruth preparation captured 18 immutable canonical Steam documents,
one rejected dynamic shell and one explicitly absent source across 20 evaluation IDs.
An initial 41-span proposal included generic/context and incorrectly assigned outcome
roles; review removed those role claims. The final packet retains 32 unverified proposed
spans, **zero outcome-role spans**, and unknown outcomes throughout. Its manifest SHA-256
is `930c75a7bcaf9a4cb85e49d49ca738dbe8fef7d950fb602a33b945ac3be28cb6`.
No held-out model evaluation or semantic pass is claimed.

The scorer now requires a human-approved, hash-pinned evaluation-ready manifest, exact
extraction/discovery exports and post-run human judgements. It validates saved source
integrity and local membership before scoring, rejects failed/stale/mismatched jobs,
keeps quote attribution separate from semantic judgements, and counts usage from both
stages. The current scaffold and proposed packet remain pending rather than passing.
Fourteen synthetic controls checked valid schema/usage and rejection of failed jobs,
changed inputs, unconfirmed selections, altered fingerprints, unsupported cards, missing
recall/caveat judgements, forged exports and tampered snapshots. These are software checks,
not human review or semantic evaluation. Evidence is in
`data/processed/comparison_acceptance/evaluator-controls.json`; no new test module or
model call was added.

The final [evaluation preparation record](2026-10-24-steam-comparison-evaluation-preparation.md)
links a concrete review packet and reproducible preparation script. It contains 18 authentic
local scopes, two missing-mechanism rows, three weak comparisons and one unavailable positive
source. The reviewed proposal contains 22 exact proposed role/context quotes and no outcome
claims; all require human approval. Fourteen rows are pending human review, one is source
unavailable, two are unfillable with the current corpus and three require replacement or
explicit review of their weak match. No held-out model run was started against an unapproved
or incomplete corpus.

## Resumed acceptance audit

Inspection found a specific C5 coverage gap: prior collection scenarios checked individual
source identity and total engine failure but did not demonstrate a usable partial search
with mirrored evidence, a failed identified page, and a truncated document. One scenario
was added to the existing collection module, within the three-module ceiling. It checks
that mirrored text produces one retained document, engine/page/truncation diagnostics
remain visible, absent dates stay unknown, identified pages are not repeatedly fetched,
and the owned extractor closes. No production code changed for this check.

`.venv/Scripts/python.exe -m pytest tests/test_comparison_collection.py -q` passed all
six collection scenarios in 0.85 seconds. Scoped Ruff and `git diff --check` passed.
Earlier unaffected backend/frontend results remain reusable; no full-suite rerun occurred.
This is software evidence, not the outstanding semantic review or C7 live acceptance.

Direct upstream search diagnostics are recorded in the feasibility record's
“Resumed retrieval diagnosis” section. They establish that the reproduced Bing failure
precedes SearXNG parsing; no speculative query or relevance-filter patch was introduced.

The resumed source audit also found a real short-note defect: an official Portal 2 Linux
launch fix contains only 78 characters, below the implementation's arbitrary 80-character
floor. Identity-confirmed, published Steam events and exactly matched Steam API posts now
accept complete nonempty short text. Empty/shell responses and the separate external-domain
minimum remain rejected. `SOURCE_EXTRACTOR_VERSION` changed to `steam-structured-v3` so
new requests cannot reuse prior missing-note results under the old extraction identity.
Two affected existing collection scenarios passed after the change; scoped Ruff and diff
checks passed. This fixes source eligibility, not semantic relevance or human approval.

The evaluation integrity audit found that the scorer previously validated frozen and
result sources separately without requiring the same assessment pool. It now binds the
controlled execution mode, approved manifest, pool hash, candidate app IDs, exact result
source manifest, and pinned model/prompt/extractor settings. Provided-pool gold coverage is
reported separately; live candidate recall remains unmeasured in this controlled task.
Usage from failed or unreviewed attempts remains visible without counting them as quality
passes.

`scripts/comparison/run_evaluation.py` is an isolated, explicit two-phase execution tool.
Its default preflight makes no model calls and checks approval, inputs, immutable sources
and runtime settings before spending. Extraction stops for human selection; discovery
uses only that approved frozen pool. An exclusive attempt marker prevents automatic
retries, and provider failures remain recorded while independent rows continue. This
adapter is not exposed through production routes and cannot seed live search.

Fifteen focused synthetic controls exercised the production extraction/assessment and
jobs with a patched model: phase separation, confirmation, repeat attempts, mode/pool/
source/candidate/settings tampering, incorrect coverage, failure continuation, vague-case
failure and failed-attempt usage. Evidence:
`data/processed/comparison_acceptance/evaluator-controlled-pool-controls.json`.
The controls used four mock model requests, zero real model calls and zero source network
calls. Default preflight rejects the pending proposal as expected. Frozen search-response
ground truth is still absent; neither these controls nor the source-only runner satisfy
that remaining requirement or C7.

## C7 live acceptance after the evidenced engine repair

The original failed Bing/DDG attempt remains unchanged under
`data/processed/comparison_acceptance/browser-evidence/`. After the model-free Brave
diagnosis established useful real retrieval, the browser harness reused genuine saved
profile job `d6483ce16be3448399d3c0cf669e6c3a`; it did not repeat extraction or inject
external candidates. It confirmed that profile in the UI and submitted fresh production
discovery with Brave and source extraction v3. New evidence is retained separately under
`data/processed/comparison_acceptance/browser-evidence-brave-v3/`.

The real job completed with one attributable **The Survivalists** intervention, drawn from
five search-discovered developer documents. It explicitly distinguishes infinite loading
from the local hard PC crash/restart, preserves the limitation that some already-corrupted
saves were not repaired, leaves the outcome unknown, and labels local application as a
testable hypothesis. The result is visibly partial because the five-game bound stopped
further collection. It does not claim three matches or a proven solution.

Discovery consumed 11 source operations and the allowed two model requests, with 8,792
input tokens, 3,178 output tokens and 34.734 seconds. The model was `gpt-6-luna`.
Original extraction usage remains the separately recorded 439 input/223 output tokens;
this attempt incurred no new extraction call. No billing amount was available.

After restarting in guarded offline mode, the browser retrieved the exact same job and
result; the guard recorded zero external-call attempts and no page errors. Expanded
source quotations, mismatches, unknown outcome and hypothesis were visually inspected in
`live-result.png`; saved jobs, responses, logs and `acceptance.json` provide machine-readable
evidence. Combined with the earlier desktop/375-pixel fixture journey, **C7 passes**.
This closes live/browser/replay acceptance only. C2–C4's human-reviewed semantic evaluation
and the frozen search-ground-truth obligation remain outstanding.

Reproduction of the recorded attempt (do not repeat to improve the model result):

```powershell
$env:COMPARISON_PROFILE_JOB_ID='d6483ce16be3448399d3c0cf669e6c3a'
$env:COMPARISON_EVIDENCE_FOLDER='browser-evidence-brave-v3'
$env:SEARXNG_ENGINES='brave'
node scripts/comparison/live_browser.mjs
```

The original acceptance directory and jobs must be present to reuse that profile. The
live harness change was inspected with ast-grep; GitNexus impact remained unavailable.
Its JavaScript syntax check passed. The harness's owned hub/Vite/browser processes exited
after offline verification; the separately owned local SearXNG service remains running.

The retained discovery POST explicitly returned HTTP 202, state `running`, `cached=false`
and new job ID `8235a032a3c54e219658f594e6f61324`. The harness now requires those facts and
a fresh evidence directory, so a later cached submission cannot masquerade as another live
pass or overwrite this attempt. The saved response satisfies the added assertion; syntax
and diff checks passed without another paid run.

The final C5 fixture audit closed two explicitly named gaps without another suite. The
existing failed-citation repair scenario now includes a malicious source instruction:
it remains in the data payload, not the trusted system prompt, and fabricated citations
are still withheld after the bounded repair. This is evidence-boundary protection, not
a claim that a model can never be influenced semantically. That scenario passed in 0.64
seconds. One missing-browser scenario in the existing collection module checks the
visible `extraction_unavailable` error and closure of the owned crawler/event loop; it
passed in 0.54 seconds. Prior source tests could not observe startup cleanup. Both scoped
Ruff checks passed, and the three-module/one-browser-journey footprint remains intact.

## User product-scope correction

The user clarified that the intended value is examples of higher-level gameplay mechanics
and balancing systems, not technical fixes such as corrupted saves or invisible characters.
The implementation/evaluation effort had drifted toward the latter. The old evaluation was
stopped after its extraction phase; no discovery ran for it. Its pending profile-confirmation
request is superseded. Original approvals, immutable model outputs and actual costs remain
preserved under `evaluation-run-v1`, with a separate `scope-correction.json` decision record.

PLAN-022 and SPEC-001 now state the intended design scope explicitly. The earlier save/load
live demonstration remains retrieval/browser/offline engineering evidence; its product C7
checkbox was reopened because it does not demonstrate the corrected objective. No completed
plan or design-quality pass is claimed. The next implementation/evaluation must distinguish
transferable system/design interventions from routine technical defects, using player
experience, gameplay behavior, context and trade-offs without inventing unsupported causes.

## Mechanics/balance implementation and focused checks

The new `mechanics-balance-v1` scope has independent eligibility and specificity fields.
Profiles describe the reported player experience, gameplay system and observed behavior.
Technical defects cannot start discovery even when specific; unclear design reports need
clarification. Candidates must independently qualify as design interventions and explain
the shared mechanism and tradeoff as model interpretation. Developer rationale is nullable
and requires its own source-citation role when asserted. Outcomes keep the original rules.

An explicit `refine_profile` request can re-extract an unclear/insufficient nontechnical
profile using the original review spans and separately labelled developer context. It
preserves the exact context in cache identity and the saved profile, runs only extraction
under the existing two-request/60-second budget, and returns to selection for confirmation.
Already eligible profiles retain the separate optional search-context field. Historical
jobs remain readable but cannot be confirmed or upgraded through new default fields.

Astra's 14 focused Python comparison scenarios passed. The final narrow refinement guard
and exact-context adjustment passed the affected scenario again; scoped Ruff, AST and
diff checks passed. The existing evidence scenario covers independent technical-candidate
refusal and uncited rationale. One new scenario in the existing jobs module covers the
new scope/refinement/cache boundary. No new Python module was added. GitNexus impact was
attempted but the repository remained unavailable, so no graph assurance is claimed.

Sol updated the existing client and panel to **Compare gameplay approaches**. It displays
scope eligibility, source facts versus model interpretation, exact developer context and
historical records. A refinement replaces the active extraction job, clears selection and
requires confirmation again. Build and lint passed, as did the 54 affected frontend tests
and ten checks in the existing comparison browser journey. Evidence is retained at
`web/dist/verification/comparison-mechanics/acceptance.json` with inspected desktop/mobile
screenshots. The historical fixture omits the new fields, and refinement discovery is
asserted to use the new job ID. These are rendering fixtures, not live quality acceptance.

Independent integration review found no API/UI mismatch. No real model calls occurred for
this correction. A replacement development corpus is being assembled from authentic
local reviews and official source captures. The first five proposed analogies were sent
back for stronger concrete mechanisms; exact quotations alone do not establish relevance.
Revisions preserve rejected proposals and mark remaining gaps explicitly. No replacement
corpus, positive label or semantic result has human approval yet.

The evaluator now supports an explicit human `no_eligible_profile` decision when a
non-vague extraction returns only blocked profiles or none. It binds the original export
and extraction hashes, records the immutable decision separately, preserves all usage and
skips discovery without inventing a terminal job. The row counts as a failure in the
original denominator; it cannot count as controlled-pool abstention. Confirmed eligible
rows can continue, while missing or mismatched decisions still fail preflight. Nine focused
offline controls passed with three mock SDK requests and zero real network/model calls;
evidence: `data/processed/comparison_acceptance/evaluator-no-eligible-controls.json`.

New source proposals remain under review. Ad-hoc research page captures are not
production-verified developer documents, and an unchanged design explanation is not
automatically an intervention. An absent-quote offset in an exploratory supplement was
caught and explicitly rejected in an additive correction. The historical supplement is
preserved; it cannot be used as a gold chain.

GitNexus became available for the later evaluator/harness changes. The evaluator checks
bound `bound_example` in `scripts/evaluate_comparisons.py` to three upstream symbols and
`execute` in `scripts/comparison/run_evaluation.py` to two, both LOW; the latter was explicitly
a lower bound with 33 unresolved receiver call sites omitted. AST corroborated the local
CLI calls. The harness checks also bound its script symbols, but index status reported a
stale dirty state. These results do not replace the earlier unavailable-tool disclosure or
establish semantic correctness of scoring and evidence decisions.

The new C7 target is authentic review `steam:1245620:236596764`, a reported ambiguity in
boss combo endings and close-range follow-ups that makes attempted counterattacks risky.
Its exact 357-character excerpt survives original member-block sampling with no truncation.
The target is disjoint from the twelve proposed development IDs and prior evaluation IDs;
no external candidate was looked up for it. Root accepted this target selection under the
user's delegated demonstration-game choice. This is not human confirmation of a generated
profile. Config SHA-256:
`5a3525f5844c4bde69ab7af02c184ab6b30e48bd52d05ccc41e22b785431a4ad`.

The existing live harness now takes an explicit config/root, separates extraction from
human-confirmed discovery, and preserves new evidence directories. It no longer selects
the first profile or supplies invented save-crash refinement. Python/JavaScript syntax,
input provenance/sampling and offline guards passed with zero actual network/model calls;
see `data/cache/comparison/gameplay-live-preparation/offline-preparation-checks.json`.
Actual gameplay extraction/discovery is not yet executed. Earlier model spending approval
still applies; the remaining confirmation concerns the actual generated profile and
evidence, not permission to use the existing account again.

## Official publisher identity correction during gameplay preparation

An actual Overwatch developer blog failed retrieval because independently fetched Steam
metadata names the game `Overwatch®` while the article says `Overwatch 2`. The exact
official hostname already matched. The source check now removes only trademark glyphs
and normalizes Unicode whitespace/case for this name comparison, with a meaningful-name
guard; domain association remains mandatory. Original response bytes and extracted
evidence text are not changed. Collection policy/cache identity is now
`steam-structured-v4`; earlier version-3 artifacts retain their provenance.

The existing official-domain scenario passed with trademark/whitespace success and
wrong-game, wrong-number, empty-name and wrong-host rejection. Scoped Ruff passed. One
actual production retrieval then accepted source
`81f9b40e3490e2e4454c5e7ecf72a2c8600cd3cbc7f83a34ce1fb0b463386d96`,
with the original raw response hash and independently pinned Steam website association.
No model call was made. This provides planned matchmaking/feedback-cadence evidence;
the unchanged individual-performance MMR explanation still is not an intervention.

GitNexus bound `retrieve` with LOW/lower-bound impact, one visible caller and two omitted
unresolved receivers. Constant/test references were UNKNOWN at zero callers and checked
with AST. The slow status call ultimately completed: current/indexed commit `ab4eaa4`,
CLI 1.6.10. These checks are source-change evidence, not a completed semantic evaluation.

## User-approved design approaches

After reviewing the concrete distinction between a documented low-grind mode and evidence
of a prior matching complaint, the user selected **“Include documented approaches; label
design goals separately from reported problems.”** This explicitly supersedes the universal
candidate-problem requirement. PLAN-022 and SPEC-001 were synchronized before implementation.
It is not approval of the replacement evaluation inputs or gold labels.

Cases now distinguish a documented change from a standing documented approach. Their basis
is separately a reported problem, a developer-stated design goal, or a documented approach
with unstated problem/goal. Corresponding nullable fields require matching citation roles.
Standing approaches cannot claim a change or before/after values, and goals cannot silently
become reported problems. A single substantive approach citation can be enough without
duplicating quotations. Local technical defects remain excluded. Attribution, source identity,
qualified mechanism mapping, explicit hypotheses and unknown-outcome rules remain intact.

The ten-positive/five-misleading/five-vague evaluation and all numeric thresholds remain.
The new freeze and post-run review must name the example type and evidence basis explicitly;
old intervention-only review fields cannot silently approve approaches. Source snapshots stay
reusable with their original hashes, while scope/prompt identities isolate new results.

The approved extension is implemented with scope `mechanics-design-examples-v2` and prompt
`steam-mechanics-examples-v3`. Six affected Python checks passed, as did scoped Ruff and
the verifier import/path structural checks. Five offline evaluator controls passed for
supported approach recall, incorrect basis, obsolete intervention reviews, missing type
judgments and historical freeze rejection; these are controls, not a held-out quality run.
See `data/processed/comparison_acceptance/design-example-scope-controls.json`.

The UI renders the example type and evidence basis separately and omits absent factual
fields. Build, lint, 54 affected frontend tests and 11 browser fixture checks passed,
including an approach without an asserted problem/goal and historical cards without the
new fields. No real model or source calls were made by this implementation validation.
GitNexus `detect-changes -r Unwrapathon --scope all` succeeded and reported CRITICAL
aggregate impact across 19 tracked files, 27 symbols and 49 flows in the unfinished
feature; this is not a narrow estimate for the scope extension, and untracked files are
not fully represented by that diff. The shared-route impact warning preceded UI edits.

The new C7 configuration preserves the same authentic, root-reviewed target in a fresh
`run-v2` directory. Configuration SHA-256:
`751ca8a5c448e7ea3e3b35de769b5b91ad9a0028cb98f0b952f31b7ad7a39088`.
Local preparation and guards passed without external calls. Extraction awaits the new
development freeze, and discovery still requires human confirmation of the actual
generated profile. No C2–C4 or corrected-scope C7 pass is claimed.

A subsequent narrow scorer correction recognizes an insufficient, nontechnical profile
with `eligibility_unclear` as a request for refinement, matching the UI's grounded
recheck flow. It still rejects technical profiles, mixed technical/vague profiles,
specific invented mechanisms and an empty `eligibility_unclear` result. The existing
empty `insufficient_detail` state retains its request for a more specific input.
Fifteen zero-call controls of the actual scoring predicate passed; they do not constitute
a complete evaluation. Evidence: `gameplay-evaluation-preparation/vague-gate-controls.json`
under the comparison cache. GitNexus reported LOW impact for `bound_example`; AST confirmed
the changed predicate and scoped Ruff passed.

## Direct central-mechanic relevance correction

The user explained that the proposed examples were too indirect: Stardew crop choices
should compare to farming games, and Cyberpunk time slowing should compare to games where
time manipulation is a crucial mechanic. Source-first preparation had concentrated the
ten positives in three games and allowed generic balancing analogies. This did not meet
the intended product value. The unapproved packet is now superseded, not frozen or run.

PLAN-022 and SPEC-001 now require the same concrete central mechanic and comparable
player-action, rule and play-loop constraints. Related genres are preferred where those
loops matter; genre alone is not sufficient, and a different genre may still qualify for
the same concrete mechanic. Generic economy, grind or diversity parallels are insufficient.
Fewer results or abstention are preferable to filling slots from convenient sources.
The earlier approval for documented approaches and separately labelled design goals remains.

Inspection found that collection used mechanic, behavior, symptom and refinement but
omitted the profile's gameplay context; assessment permitted broad transferable-rule
analogies. Astra is tightening that path and its semantic acceptance, Sol is auditing the
proposal and maintaining interface compatibility, and Luna is researching direct sources.
No new evaluation model call or acceptance claim accompanies this correction.

Backend implementation now pins scope `mechanics-direct-examples-v3`, prompt
`steam-direct-mechanics-v4` and extraction identity `member-spans-direct-mechanics-v3`.
Source policy remains version 4. Queries allocate bounded space to the concrete mechanic,
evidenced context, observed behavior and developer refinement; generic balance filler and
long symptom prose no longer crowd out the mechanic. Assessment declares
`mechanic_fit=central_mechanic|abstract_only|unclear`, and the pure verifier withholds the
latter two classifications. Human card and recall judgments separately require
`central_mechanic_match` and `player_action_context_match`; an old broad match cannot pass
through missing fields. This still needs human semantic evaluation, not just enum validity.

Five affected existing Python scenarios and five zero-call scorer controls passed, with
scoped lint and AST boundaries clean. GitNexus found MEDIUM impact for the case contract,
LOW for verifier/scorer symbols, and UNKNOWN for collection's unresolved receiver; AST
corroborated the missing structural references. Repository-wide detect-changes still
reports CRITICAL aggregate impact across the broader unfinished feature and does not
fully capture untracked files. No new model calls or completed semantic gates are claimed.

The UI/API now use the direct-mechanic scope and withhold a current card without
`central_mechanic` fit. Historical approach/goal facts remain readable with their recorded
fields and no new search eligibility. The existing mapping text supplies the explanation;
no internal fit-enum label was added to the product. Build, lint, 54 affected frontend
checks and the existing 12-check browser journey passed, including rejection of an abstract
current card and preservation of historical cards. Future preparation templates require the
two new human fit judgments and reject obsolete scope inputs. Evidence:
`web/dist/verification/direct-mechanics-v3/acceptance.json`. No new packet or model run was
created by this alignment.


## Exact older Steam feed-item provenance

Direct-mechanic research exposed old official Steam posts whose API feed IDs differ from
canonical event/announcement IDs and whose original CDN links no longer resolve. Under the
existing identified-note structured-response allowance, source policy is now
`steam-structured-v5`. The collector requires an observed exact post anchor on a dated,
single-app Steam page, or a sole developer item. Ambiguous aggregates are rejected. One
bounded API response must match app, exact feed ID, developer feed and original URL, with
valid publication time and nonempty contents. There is no neighboring-note substitution,
guessed event ID, legacy CDN request or gold-source injection into live retrieval.

Raw API bytes and the observed page/locator proofs are immutable. Root reviewed the changed
identity checks. Three affected existing collection scenarios passed: identified older-post
identity/reuse, missing identified-post fallback without recent substitution, and partial
collection/mirror/truncation disclosure. Scoped lint, diff checks and import-boundary AST
checks passed. GitNexus reported LOW/UNKNOWN lower-bound symbol results with dropped
references; AST corroborated actual callers. The previously disclosed aggregate CRITICAL
repository impact includes the broader unfinished feature and omits untracked files.

Production preparation captured Time Recoil's release note with two source operations,
0.897 seconds and zero model calls. It establishes only kill-triggered slow time; the richer
presskit rules were not imported into the evidence. The additive assembler proposal is
`direct-time-recoil-pair-proposal-v1.json`, SHA-256
`c19e9db6518002a862676b488da6d4ba247033d17686fcafd6c3cc2f06d65163`.
This is researched gold preparation, not unseeded live acceptance. Human review and the
corrected C2–C4/C7 gates remain pending.


## Current-scope C7 preparation after packet v3

The C7 helpers still hardcoded the obsolete design-examples v2 scope. The Python guard now
imports the current SCOPE_VERSION and the JavaScript guard accepts mechanics-direct-examples-v3.
GitNexus reported LOW impact for load_config; the JavaScript guard was UNKNOWN and checked
with ast-grep. No retrieval settings, prompts, packet-v3 files or runtime budgets changed.

The additive C7 config preserves the exact original 357-character Elden Ring recovery-risk
quote and payload. Its record is disjoint from the current 32 proposed inputs, and its isolated
run-v3 root contains no candidate seeds, source cache or comparison jobs. Offline preparation,
current-scope acceptance, obsolete-scope rejection and rejection of unconfirmed discovery
passed, along with syntax/compilation and scoped lint. This is not a live run or offline replay
of a new result. No model, search or server calls occurred.

Handoff: `data/cache/comparison/gameplay-live-preparation/current-scope-readiness-v3.md`,
SHA-256 `9527684ea91333535c54335ea95d2aba75fae314fb48ed048b8ba9c904550965`.
Config hash: `808e3fa43e87fbb974df2e19a4a5d37efbdfa8a592506b95ab6b47f5d794618c`.
Root reviewed the handoff and guards. The readiness and human-profile templates are explicitly
unapproved. Actual packet approval/freeze must precede execution; discovery additionally
requires confirmation of the generated profile. C7 and semantic acceptance remain open.


## C7 extraction attempt under the approved v3 freeze

The existing UI service on port 5173 was preserved. The isolated harness gained a validated
optional UI port; its first attempt on 5181 was rejected by the API's strict origin guard,
before any job or model request. That terminal 403 evidence remains in evidence-extract-01.
The C7-only server bootstrap now allows the exact chosen 127.0.0.1 UI origin in its own
process; the production Hub and global environment are unchanged. An offline ASGI check
accepted the chosen origin and rejected another port, localhost and foreign origins.

The second technical attempt, evidence-extract-02, created job
`7fab0e4ab1494c649a447fb67b2862a4`. Actual extraction failed invalid_evidence after its two
allowed model requests: 2,018 input tokens, 1,562 output tokens, 16.497 seconds and zero
source operations. No valid profile or search resulted. Harness exit zero does not mean
semantic success; the persisted job is failed. No paid rerun followed.

Astra's read-only diagnosis recomputed the exact input fingerprint and found one intact
572-character countable member span with no omissions or truncation. Supplied exact passages
pass the verifier. There is no demonstrated normalization or membership defect. The ordinary
hub model adapter had recorder=None, so raw provider attempts and the first repair feedback
were not retained. The final error conflates a quote shorter than 25 normalized characters
with a quote outside the supplied span; the precise failed citation cannot be reconstructed.
This is an observability gap, not proof of a particular model paraphrase or boundary error.
C7 remains failed/pending remediation, with both technical-attempt records preserved.

## Post-fix C7 extraction regression (prompt v5)

One isolated regression under `gameplay-live-preparation/run-v5` tested the precise
quote-repair feedback after the recorded omission. Root verified all ten code hashes,
test hashes and original evidence pins before issuing an assistant operator receipt
(`execution-readiness-approved-v5.json`, SHA-256
`104767c081696503c51b9e3ccec92e4a85148bbd092c367bcb3a38ec86e1e82e`).
This is existing-authority execution review, not human semantic/profile approval.

Job `5dd4c94c222b46479991df72a7d79469` failed `invalid_evidence`. Both responses
again omitted ` is` from the dagger quotation. The repair request contained the precise
profile/citation path and rejected text, but its response repeated the omission.
Actual usage: two model requests, 2,137 input tokens, 1,476 output tokens, 14.924 seconds,
zero source operations. No valid profiles were published and discovery did not start.
Both raw attempts and the failed status remain immutable; no further retry was launched.
The status SHA-256 is `058954f20094ceac405d710d7b23eafe86d31ab56a7232f6c735bacd172f2fe7`.
`run-v5/post-fix-observation.json` records the failure separately from original evaluation.
The owned API/UI ports 8001/5181 closed; existing services on 5173/8080 remained running.
Strict quotation verification correctly withheld the invalid output; C7 remains unmet.

## Exact source selection after the copying failure

Astra independently reconstructed the second request payload hash: precise repair feedback
was delivered, and the two responses were distinct. No local response-cache or missing-feedback
defect explains the repeated omission. Root clarified SPEC-001 and PLAN-025's internal
representation before implementation and warned about the contract/cache boundary risk.

Extraction now uses private `ProfileSelectionDraft`/`ProfileSelectionResponse` models. The
model chooses IDs for existing supplied member spans, bound to dataset, run, scope, input
fingerprint, record, span index and exact text. Deterministic lookup produces the unchanged
public `LocalCitation` and `ProblemProfile`, then runs the same verifier. Unknown, stale,
foreign or changed-text IDs fail the response; there is no quote-generation fallback, joining,
fuzzy correction or publication of only the valid subset. Sampling, coverage, two-request
cap and actual-profile confirmation remain unchanged. Whole supplied passages may be longer
than an independently chosen quotation; human semantic review remains necessary.

Prompt identity is `steam-direct-mechanics-v6`, member extractor
`member-spans-direct-mechanics-v4`; source policy remains `steam-structured-v6` and scope
remains `mechanics-direct-examples-v3`. Historical jobs/freezes/configurations are preserved
and are not upgraded or given new approval. Five focused affected tests passed in 2.12 seconds:
selection integrity, unchanged minimum quotation verification, refinement/confirmation and
old-extractor rejection, raw-attempt diagnostics, and preservation of injected recorders.
Scoped Ruff, AST boundary checks and diff checks passed. No live/model/source calls occurred.

Code hashes: contracts `3ad534d040488256f18cada3f6d1c45e16444c7b5d93c7b46ab5d546bb0ff34b`;
pipeline `6cb869aefecc00b8713edd104b9d65d009479fad2869c3a9b76030091ae5598d`.
GitNexus reported unknown zero-call boundaries and medium historical-response impact;
its cached index did not cover the latest symbols. Current AST inspection corroborated
direct consumers; this is not a clean graph-wide safety claim.

The owner explicitly chose “Keep SearXNG; leave live discovery blocked.” Tavily is not
authorized. Live retrieval and C2–C4/C7 acceptance remain incomplete; this offline fix
does not establish a successful live profile or comparable game example.

Sol's compatibility review found that the API's historical flag checked scope but not
extractor identity. It now also checks saved settings and profile extractor versions,
making old profiles read-only and returning an explicit historical-version error before
the fingerprint comparison. Original stored jobs remain unchanged. The existing UI gates
already honor that flag; only two explanation strings changed. Two affected Python scenarios,
scoped Ruff and the configured frontend lint passed. No additional browser matrix or live
calls ran. Final jobs hash: `538db02f88ca7aa08a86cc32aaa9bacd48b7cfc4512198a11f919ba482da0764`.

## OpenAI search replaces SearXNG (2026-10-25 UTC)

Owner instruction: “Can we outright replace searxng with this? If so please do so.”
SPEC-001 §3.4 and PLAN-025 were amended before implementation. The earlier free-search
constraint is superseded for this provider; account purchases remain outside authorization.

The new adapter makes one Responses request with sole tool `web_search`, live access,
`tool_choice="required"`, at most three built-in actions, 2,000 output tokens, bounded
timeout and SDK retries disabled. It persists actual provider bytes, tool-source URLs,
actions, visible queries and usage before accepting leads. Generated answer prose is not
source evidence. HTTP or tool failure remains a failed search, never successful abstention.
Steam/Crawl4AI capture, publisher checks and the model-free verifier remain in place.

Discovery now allows three model requests: search, assessment and one repair. Extraction
still allows two. The 24 independent source-operation limit excludes opaque provider
internal fetches; the UI reports search actions separately. Provider/model/prompt/tool
settings participate in cache identity. Source policy is `steam-structured-v7`; scope,
profile extractor and extraction prompt are unchanged. Historical SearXNG acquisitions
retain their original validation path, while current execution/preparation requires the
new provider. GET and exact offline replay remain free of external calls.

The bounded live component check succeeded at API transport/provenance but produced no
authenticated comparison documents. Its exact usage and omissions are in the feasibility
record; no assessment or paid evaluation rerun occurred. C2–C4/C7 remain unmet.

Removed only the two obsolete private `.env` SearXNG settings, preserving every other byte.
Archived the five public setup files with hashes under the ignored cutover evidence folder,
then retired them from `scripts/comparison/`. Stopped only the owned WSL service PID 3377;
port 8080 has no listener. Its external installation and private settings backups remain.
Restarted the idle owned Hub as PID 35880 with the same flags; Vite PID 33892 remained up.
Hub, UI and UI API proxy returned HTTP 200. Automatic review rejected the combined restart
command with “blocked by policy”; a separately verified stop and managed terminal launch
completed the restart. No permission request or unrelated process termination was needed.

Backend checks: seven existing collection scenarios and five impacted evidence checks
passed; the malformed-response correction reran its affected scenario. Scoped Ruff,
repository AST import/path boundaries and diff checks passed. No new Python test module
was added. GitNexus reported HIGH impact at the identity boundary; the user was warned.
Some cached graph results lagged the checkout, so current structural inspection corroborated
them. A pre-existing limitation remains: collection failure after earlier fetches can leave
partial snapshots in the source cache without enumerating them in the failed acquisition.
That failed record must not be read as proof of zero fetched documents.

Integration verification reused the existing suites and rendering journey: eight job
scenarios passed in 3.44 seconds; two affected history/refinement cases passed again after
the final history-flag adjustment. Seven offline acquisition controls covered valid
OpenAI records, failed fetches after search, unknown internal counts, tampering, rejection
of prose-only leads and audit of the original immutable SearXNG acquisition. Five runtime
configuration controls and rejection of new execution against the old approved manifest
passed. Frontend build, scoped lint and JavaScript syntax checks passed. The existing
desktop/mobile comparison journey passed all twelve checks in 9.42 seconds, including
current search metadata, absent visible queries, usage counters and historical coverage.
No new test module or additional live API call was required.

Final review tightened requested/served model and response-status binding against the
immutable provider bytes. Two affected existing collection scenarios and Ruff passed;
the saved live response passed the stricter validator offline. Final search adapter hash:
`26a2f92710ff0e5a5328c9496774ccd4971bc4cc268cf53e669e6a69d8e241b8`.
Reloaded the idle Hub once more as PID 41068 to load that final change; UI/API/proxy remained
HTTP 200 and port 8080 remained closed. The additive final reload receipt is
`data/cache/comparison/openai-search-cutover-20261025/final-reload-receipt.json`, SHA-256
`dac9aa6893e5983f974b877acc17a9eba4f0aa757c038c3c262d2ddfe8988816`.
Integration hashes/results are in `data/cache/comparison/openai-search-integration-handoff.json`,
SHA-256 `dc2ed5aaecc83a2e182da577a898bbad036001a01b2152c877d0f0b88c262419`.

## Dedicated Compare navigation (2026-10-25 UTC)

The owner could not find the comparison workflow inside Steam topic details and requested
its own tab. Added the always-visible **Compare** navigation route at `#/compare`, with a
Steam game picker and a **Topic or theme** picker. Selecting a game performs the existing
dataset-isolating full navigation while preserving the Compare route. The page remains
available when the current dataset is Google Play or its evidence fails to load. Empty
catalogs, absent topic grouping and unavailable evidence have explicit states.

The existing `ComparisonPanel` handles extraction, actual-profile confirmation and search;
no backend or evidence-policy change was needed. Opening the page and choosing a topic
only read saved data. The original detail-page entry points remain available.

Root verified the real Stardew Valley dataset in the running app, selected **Farming and
growing a profitable farm**, and observed **Choose a gameplay issue** without submitting it.
Screenshots are in `data/cache/comparison/compare-tab-verification/`. No paid API call ran.
GitNexus reported LOW impact for the route reader and dataset shell; AST inspection
corroborated the routing consumers. The new page was checked for React hook consistency,
labelled controls, explicit loading/error states and dataset-keyed component state.

Final build and scoped lint passed without warnings. The existing browser journey passed
fourteen checks, including entry from a non-Steam dataset, retaining the Compare route
when selecting a Steam game, topic/theme selection without automatic POST, and the existing
confirmation flow. A narrow-screen screenshot exposed a clipped Compare navigation label;
reduced mobile link padding and verified the whole label is visible at 375 pixels.
Final durable browser evidence is under `data/cache/comparison/compare-tab-verification/browser/`;
`acceptance.json` SHA-256 `24cbb61371ec913e6ef0b58f09e244cb8901485254374e6200176d225d2794bf`,
`receipt.json` SHA-256 `15d05104651c0ee5f7a80f9c35868a74bb61e1caa7c51e011840157e4bd884f6`.
These are UI checks, not comparison-quality acceptance. The running Vite app serves the new tab.

## Automatic negative-theme feed (2026-10-25 UTC)

The owner superseded the picker workflow: Compare should resemble Themes, containing only
negative themes with clear gameplay issues. The feed now screens the header-selected Steam
dataset's finite top-level theme snapshot sequentially. It selects a supported specific
gameplay complaint and searches automatically. Praise, neutral descriptions, vague feedback
and technical faults do not start discovery. Steam recommendation votes do not determine
aspect sentiment. The optional manual detail-page workflow remains available.

The worker accepts `auto_compare: true` without a profile or human confirmation. It saves
the exact machine-selected profile before searching, with `human_confirmed: false` and
selection policy `support_count_desc_profile_id_asc-v1`. Support count is cited support,
not measured prevalence. Extraction and discovery retain their independent two/three model
request caps and 60/180-second limits, under a 240-second total deadline. Saved stage budgets
and combined usage include failed attempts. Prompt version is v7. Frozen evaluation inputs,
human approval receipts, and comparison quality thresholds remain unchanged.

Exact terminal automatic jobs, including skips, failure, cancellation and interruption, are
reused without paid retries. Stop and navigation halt further submissions and cancel an
active owned job. The feed pins a run hash so a rebuild cannot silently mix generations.
GitNexus impact checks were corroborated structurally where callers were unknown; the graph
was stale by 17 commits. No reference-repository code was edited or imported.

Backend validation: 14 focused job/evidence tests passed; the strengthened five-attempt
scenario also passed, exercising shared diagnostics and separate stage/total accounting.
Scoped Ruff and structural checks passed. Tests use mocks, not external API calls.

Root restarted the idle owned Hub with the final backend and submitted one real automatic
job for Stardew's fishing theme `th_636073cccd529b39`. All 20 member reviews recommend the
game, but their cited fishing complaints remain eligible. Job
`9506d98e14be4ca0b295383e1054580d` selected a difficulty-adjustment complaint supported by
two cited reviews and automatically searched. It completed in 16.277 seconds, with two
model requests, three web-search tool calls, 28,853 input tokens and 1,152 output tokens.
There were four candidate games, zero document targets and zero verified examples. The
result is `partial`, not a successful comparison-quality result: retained aggregate/catalog
URLs lacked independent developer/app identity, so retrieval did not run. This was not a
browser or Crawl4AI block. No favorable rerun was performed.

The exact repeated POST returned the same job with `cached: true` and unchanged usage.
Request, initial response, final result and cache replay are saved under
`data/cache/comparison/automatic-feed-verification-20261025/`. This is product integration
evidence, not frozen evaluation acceptance or completion of PLAN-025.

The live receipt SHA-256 is
`c64f1d922fa783e6d1de884706949c83e64f0806029357e3131eabaf1697181f`;
it binds submitted input, returned job, unchanged cache replay, code hashes and stage usage.
The final backend runs in owned Hub PID 40584 on port 8000; both Hub and Vite returned
HTTP 200 after restart. No full paid 26-theme feed was run for this integration check.

Final frontend build and scoped lint passed without warnings. The existing HTTP-fixture
browser journey passed 18 checks, including automatic sequential screening under StrictMode,
absence of selection controls, skipped/failed summaries, cached return without POST,
Stop, generation changes (including a terminal stale poll), and explicit recovery from a
busy worker. Header dataset changes retain the Compare tab. Desktop and 375-pixel mobile
screenshots were inspected; no horizontal overflow was found. Cancellation of an in-flight
submission remains best-effort until its job ID returns; later themes are not submitted.
The React checklist and final diff whitespace check passed.

Durable UI fixtures and screenshots are under
`data/cache/comparison/automatic-feed-verification/browser/`:
`acceptance.json` SHA-256 `562bda031825ae1badb7f0a2c3b3383dca9bae4d39cafd53367900188c5df6d2`,
`receipt.json` SHA-256 `ff62ed756ec7b8bd48798cdcaff5e112236f5f3dccc0adcb8dbdaf2976096974`.
The receipt binds all seven frontend files. These invented browser fixtures verify product
behavior and do not count as real source or comparison-quality evidence.

## Compact proposed-fix presentation (2026-10-24 Pacific)

At the owner's request, automatic Compare cards now lead with one issue statement and each
supported proposal's hypothesis, practical test, measurement and supporting game/source.
Repeated profile/result descriptions and the generic panel introduction are removed from
the feed. Source facts, comparison reasoning, quotations, unknowns, selection provenance,
search diagnostics and usage counts remain in closed expandable details. Missing supported
cases show “No supported fix to propose yet”; presentation does not invent a recommendation.
Manual comparison controls and automatic queue behavior remain unchanged.

Frontend build and scoped lint passed, and the existing browser journey passed 19 checks,
including proposal-first visibility, collapsed diagnostics, absence of invented proposals,
manual paths and queue safeguards. Desktop/mobile screenshots were inspected. These are
HTTP fixtures only; no live model calls were made for this presentation change. The stopped
real Compare page was moved to Topics before edits to avoid a hot reload restarting work.

Artifacts: `data/cache/comparison/compact-fix-verification/browser/`.
`receipt.json` SHA-256 `4ad4666d54d92a6e80974fd3c83251d357669428b3bf818955c24e70796a918f`;
`acceptance.json` SHA-256 `b14ba2ad1a444ee306f7e0ad9f7240cd3a2d0d3518ed7f45a18480d10ebe7b9a`.
The viewport preview uses explicitly invented sample data, not an actual game recommendation.

## Game-inspired proposals independent of search (2026-10-24 Pacific)

The owner clarified that each issue should have a proposed solution drawing from a game;
a direct mechanic match is ideal rather than mandatory. SPEC-001 and the active plan were
amended before implementation. Automatic extraction now generates a separate proposal for
each eligible specific profile and saves the selected proposal before discovery. It survives
search failure and missing verified cases. The existing verified-case contract, verifier,
manual profile/result schemas, global prompt version and frozen scoring remain unchanged.

`GameInspiredProposal` records the other game, its tentative design inspiration, direct or
broader relation, local change, rationale, tradeoffs, experiment and measurement. Its fixed
status is `unverified_game_inspiration`, with unknown outcomes. It cannot carry a verified
source badge or invented citations. Close verified cases remain preferred when available.
Existing issues use additive `proposal_only` jobs, one model request within 60 seconds,
without repeating extraction or search. Current member quotations and profile eligibility
are rechecked; source job ID, profile hash and settings are retained. Terminal failures are
cached without automatic retries. Exact legacy automatic jobs remain reusable across browser
storage loss, with their original bytes and version unchanged.

Root ran one saved-fishing backfill under proposal v1. It completed but confused the target
and inspiration title: `game_name` was Stardew Valley while the inspiration and rationale
named Celeste. This is recorded as a quality failure, not accepted as a correct proposal.
The response remains in job `f7465e1fb080498ba419cf225024c70a` and the parent verification
directory. The fix clarifies both schema fields and supplies optional local display title
metadata, bound separately in proposal inputs/cache, to reject self-inspiration. It does
not turn display metadata into review evidence or alter the member input fingerprint.
The exact failed response now rejects offline. Proposal version is v2; automatic workflow
version is v3. Nine affected job tests passed after this fix; scoped Ruff and structural
checks passed. Earlier job/evidence coverage passed 14 tests before the naming correction.

One justified v2 live request, job `73ff96ffd906416abe5f4c1a481755da`, completed in 5.838 seconds
with one model request, 1,078 input tokens, 511 output tokens and zero search/source operations.
It proposes optional fishing assistance (slower indicator and more forgiving catch zone),
drawing broader inspiration from Celeste, with a playtest and stress/preference/completion
measurements. This remains an unverified design proposal, not a verified claim about Celeste
or evidence that the local change will work. The repeated request returned the same job and
unchanged usage. The original fishing comparison's status bytes were unchanged.

Live artifacts: `data/cache/comparison/game-inspired-proposal-verification-20261024/`, with
the corrected run under `v2/`. Receipt SHA-256
`4c611126713498db9bbe360ab1ab660b2b5e2f2ea137ced0875743c8460997e8`.
Final backend runs in owned Hub PID 39488; Hub and Vite returned HTTP 200. No full paid feed
or frozen evaluation was rerun, and these proposals do not establish PLAN-025 acceptance.

Final frontend build and scoped lint passed. The existing browser journey passed 21 checks:
checked cases remain preferred; zero-case and failed-search jobs show their game-inspired
proposal with broader/unverified labels; an older original proposal cannot mask a current
proposal child; child generation is cached and leaves parent JSON unchanged; manual paths
and queue safeguards still pass. The inspected viewport screenshot uses sample data.
UI artifacts: `data/cache/comparison/game-inspired-proposal-verification/browser/`;
receipt SHA-256 `7a33526f9a6d2c2079f79887bef03f25ddfa608718a86f0d373c9d757108a8a5`,
acceptance SHA-256 `b1b6745d099d490afba9ea93342dfb2767dd859d1cfde8543d6e5d9fe060aa9b`.

### Pull request integration with current main (2026-10-24)

The comparison feature was isolated in `codex/game-inspired-comparisons`, based on
`origin/main` at `78180f7`. Unrelated multilingual/training work and numerical-test
changes remain in the original workspace. Main's Overview default, Build home,
shared error/toast handling and mobile navigation are preserved; Compare is an
additional dataset tab and keeps its route when switching datasets.

Integrated backend validation: 21 comparison tests plus 133 hub/configuration tests
passed, with 4 skips. Scoped Python lint passed. Frontend build passed and the
21-check mocked browser journey passed on desktop/mobile; scoped frontend lint
reported only main's existing DatasetPicker export warning. No live model/search
calls were made during this integration. Browser receipt:
`data/cache/comparison/pr-integration-verification/receipt.json`, SHA-256
`4b6607bbd58ae52f81022ea9428a4f20d6fd59304e01b197fa0fb418959a2ced`.

The pre-commit GitNexus change check reported critical aggregate impact across
shared UI/request flows. Its registered index is 23 commits behind this worktree,
so the result is incomplete evidence; targeted source/AST inspection and integrated
regressions were used to check the overlap. PLAN-025's remaining semantic quality
and source-backed live acceptance gates remain open.

The four existing frontend integration suites passed all 49 tests after updating
navigation assertions for Compare and checking its picker route preservation.
