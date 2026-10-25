# Steam comparison operation

PLAN-025 (formerly PLAN-022 on this branch) adds a separate comparison worker to the hub.
Open the **Compare** navigation tab for the Steam game selected in the header. It checks
the game's themes automatically and displays only clear, supported negative gameplay issues,
with discovery progressing alongside each identified issue. There is no topic picker or
required issue-confirmation step in this feed. It uses the underlying review evidence;
a negative overall game rating or theme title alone does not establish a complaint.
Existing Steam topic/theme detail pages retain the manual confirmation workflow.
The main comparison view emphasizes the issue, proposed local fix, practical test and
supporting game example. Detailed quotations, comparison reasoning and search logs are
available on expansion. Every successfully identified eligible issue receives a named-game
proposal before search. A proposed fix is a hypothesis to test, not a demonstrated outcome.
Direct mechanic comparisons are preferred; broader inspiration is allowed and labelled.
When no source-checked example is available, the saved game-inspired proposal remains visible
as unverified inspiration. Existing saved issues can receive a separately cached proposal
without repeating extraction or discovery. A failed proposal-generation request stays failed.
Suitable problems concern player choices, incentives, progression, challenge, fairness or
resource tradeoffs. Technical defects such as corrupted saves and invisible characters
are outside this comparison scope, even when the report is detailed.

Verified comparison cases must match the concrete central mechanic and player decision. Search first
for comparable play loops: crop selection and profitability in farming games, or time
manipulation in combat built around that mechanic. Generic similarities such as balance,
grind or option diversity are insufficient. Genre is useful context, not proof of fit;
another genre can qualify when the same concrete mechanic and constraints are supported.
Return fewer verified comparison cases or no match when close evidence is unavailable;
this does not withhold the separate game-inspired proposal.

For an unclear or insufficient non-technical profile, **Refine and recheck** runs a fresh
bounded extraction with your context separately labelled. It returns new profiles for
confirmation; it does not search. Developer context never becomes review evidence, and
technical-defect profiles cannot use refinement to bypass eligibility. A single detailed
report can support a search and remains labelled as limited support.

The cards distinguish a documented change from a standing design approach. They label
whether the source establishes a reported problem, a developer-stated design goal, or
only the approach itself. A design goal is not evidence of a prior complaint. The model's
mechanism mapping, design tradeoff and proposed local experiment remain separate from
those source facts. Unknown rationale and outcomes remain explicit. A checked quote establishes attribution. It does not prove
that the change worked; patch wording such as “fixed” leaves the outcome unknown unless
an explicit later developer observation is cited.

## Local setup

Use the repository virtual environment and the optional dependency group:

```powershell
.venv/Scripts/python.exe -m pip install -e '.[comparison]'
.venv/Scripts/python.exe -m playwright install chromium
```

The application never installs these at import time or after a missing-runtime error.
Discovery uses OpenAI Responses `web_search` with the existing `OPENAI_API_KEY` and
configured OpenAI label model. It is a metered API: search-tool calls and model/search
content tokens are billed. No SearXNG instance, engine credentials, new account or local
search process is required. No provider fallback is configured.

Only URLs returned in actual web-search source metadata become candidates. Generated
summaries and prose links do not become verified evidence. The collector still retrieves
original developer material through Steam or local Crawl4AI and applies publisher/app,
quotation and direct-mechanic checks. Search relevance is not guaranteed by a citation.

The provider replacement was explicitly approved after Yahoo's search access worked but
its time-slowing diagnostic returned unrelated developer notes. Earlier SearXNG/Brave/Yahoo
runs and their failures remain historical evidence in the feasibility record. Their frozen
approvals and raw acquisitions are not rewritten as OpenAI runs.

The first OpenAI component check completed with two search actions and retained relevant
time-manipulation leads, but no authenticated comparison document. This confirms API access,
not comparison quality or completion of PLAN-025. The live receipt and usage are recorded
in the [feasibility record](records/2026-10-24-steam-comparison-feasibility.md).

Start the hub and UI:

```powershell
.venv/Scripts/python.exe scripts/hub.py --no-warm-worker
```

The automatic feed examines a finite snapshot of top-level themes sequentially. Praise,
neutral observations, vague complaints and technical defects do not launch searches.
A specific complaint can qualify even in a positive review or a mixed theme. The selected
issue and its quotes remain visible as an automatic interpretation, not a human confirmation.
Stop halts the current sequence; leaving the page stops further submissions. Exact cached
jobs are reused, including failures and skipped themes, and do not retry automatically.

The feature is available only in hub mode and requires the Steam dataset's original
`records.jsonl` as well as `run.json`. One comparison request runs at a time, independently
of dataset builds. A rebuild invalidates its old input fingerprint. Refresh requests new
work; repeated matching requests reuse a completed result. Cancelling prevents late
publication. After restart, unfinished requests are interrupted; automatic jobs remain
cached and require an explicit refresh to retry.

## Saved evidence and offline use

Source responses, extracted text and hashes live under `data/cache/comparison/`. Per-dataset
inputs, status and results live under `data/processed/<dataset>/comparisons/<request-id>/`.
Keep both trees when moving a demo; source snapshots are checked again when served.
External sources do not become review records or change theme counts.

```powershell
.venv/Scripts/python.exe scripts/hub.py --offline --no-warm-worker
```

Viewing saved results makes no model or network calls. An uncached request reports
`offline_cache_miss`. The UI remembers the last request for each dataset/scope in browser
storage; the server remains the authority for state and stale-input detection. Missing
or altered source snapshots are integrity failures, never successful empty responses.
Old bug-focused jobs remain readable as historical records. They cannot be confirmed or
silently upgraded into the current `mechanics-direct-examples-v3` scope; extract current profiles.

Discovery permits one search-model request with at most three built-in web-search tool
actions, five games, eight source targets and 24 application-side lookup/fetch attempts
within 180 seconds. It permits three model requests total: search, assessment and optional
assessment repair on the same evidence. Profile extraction keeps 60 seconds/two attempts.
An automatic theme job combines these stages with a maximum of five model requests and
240 seconds. Saved usage distinguishes each stage and the combined workflow total.
Game-inspired proposals are generated within the existing automatic extraction budget.
An older saved issue can receive a separate proposal-only job: one model request within
60 seconds, with no search or re-extraction. Its original comparison evidence remains intact.
SDK retries are disabled. Provider-internal query/page counts are not fully observable;
search-tool usage and our source-operation counts are reported separately.
Partial coverage, rejected cases and unknown outcomes stay visible. Retrieved page text
is untrusted; source requests reject private destinations and the extraction browser
cannot make page subrequests.

## Evaluation and human review

The earlier bug-focused [fixture](../tests/fixtures/comparison_evaluation.json), preparation
packets and approved `evaluation-freeze-v1` are historical. The user corrected the product
scope after the old extraction run; no discovery ran for that evaluation. Do not resume
it, promote its profiles or reuse its approval for new examples. Its original artifacts,
failed row and costs are preserved in the [preparation record](records/2026-10-24-steam-comparison-evaluation-preparation.md).

The user approved the revised gameplay corpus on 2026-10-24. Its exact 12 development
inputs and 20 evaluation cases are frozen under
`data/cache/comparison/gameplay-evaluation-freeze-v3/`; the approval receipt binds the
reviewed packet, immutable source references, settings and rubric. The required examples retain the original acceptance
thresholds. Shared terminology is insufficient: positive pairs must have a transferable
gameplay mechanism and a concrete developer-documented change or design approach. Its
declared type and evidence basis must be supported by the cited source. The replacement
inputs, gold examples, misleading pools and vague labels have corpus-level approval.
The owner subsequently confirmed fifteen generated profiles with two separate search-context
clarifications; five vague inputs stayed unsearched. The frozen v3 discovery returned zero
cards: two live inputs assessed unrelated pools, eight failed after Brave throttling, and
five controlled pools abstained. Its positive relevance target failed. Exact results and
usage are in the [compact discovery record](../data/cache/comparison/gameplay-evaluation-run-v3/post-run-review-v1/compact-post-run-review.md).
Human semantic result judgments have not been supplied; no card-quality pass is inferred.
The frozen manifest identifies `mechanics-direct-examples-v3` and records prior exposure.

Export jobs into a JSON object keyed by evaluation ID, with an envelope containing
`execution`, `extraction` and `discovery` (null for vague cases). The evaluator requires a human-approved
manifest pinning the original run/member evidence, candidate sources, settings and
selection rules. Post-run human reviews bind the exact export, profile, result and source
hashes; provided-pool coverage and planned/beta/reversal claims are audited explicitly. Both
stages' model usage count. See the evaluator's schema/help and review packet for required
fields; incomplete or mismatched artifacts cannot pass.

The scorer's model-free preflight reports missing results/reviews as pending. Exit 0 means
the reviewed C2–C4 bars pass; exit 2 means pending or failed. C1/C5/C6
software checks and C7 live/browser acceptance are separate. Do not relabel exposed-set
reruns as fresh held-out evaluation, or fixture rendering as live discovery.

`scripts/comparison/run_evaluation.py` uses the production model and job code. The owner
approved a mixed evaluation: ten positives acquire real unseeded sources, five negatives
use controlled misleading pools, and five vague rows stop after extraction. Its default
is a model-free preflight. Pass `--manifest <new-approved-manifest>` and its matching
`--cache <source-cache>`; the old scope is rejected explicitly.

With the approved freeze and passing execution checks, use `--phase extract
--execute --output <new-attempt-directory>`. Review the saved profiles before using
`--phase discover --execute --output <same-attempt-directory> --selections <human-selections.json>`.
The selection file maps case IDs to human reviewer, confirmation time, profile job/ID/hash,
and refinement. The tool prevents repeated phase attempts and preserves failed-row usage.
Do not create a fresh attempt merely to obtain better answers.

If a non-vague row returns only blocked profiles or no profiles, the human can record a
`no_eligible_profile` decision bound to the original extraction and export hashes. This
preserves the failed row and its cost while allowing confirmed rows to continue. It does
not count as successful misleading-pool abstention and never overrides eligibility.

Positive acquisition freezes its actual search responses and source pool before assessment,
linked to the original input freeze and confirmed profile. Never inject missed gold sources
or edit the approved inputs to match retrieved results. Report app and specific-design-example
recall separately from ranking and controlled abstention. The optional source-only component
mode is not full retrieval evaluation. Production search has no supplied-candidate fallback.
C7 remains open for a real gameplay-design case. The older technical-defect demonstration
and guarded offline replay remain engineering evidence only. Source extraction uses
`steam-structured-v7`, retaining complete short Steam notes only after exact publisher/app/post
identity checks. The latest policy normalizes trademark glyphs and Unicode whitespace for
the game-name comparison on an independently verified official domain; original source
text and hashes remain unchanged. For older Steam feed links, a dated single-app page must
identify an explicit observed post or contain exactly one developer item. One bounded
structured response must match its app, feed ID, developer feed and original URL. Ambiguous
pages and missing items fail closed. The original link, API response and observed-page
proof are preserved; the dead legacy CDN is not requested.

Version 7 uses one OpenAI search request with the confirmed mechanic, supplied context and
grounded query hints. It interleaves leads from actual search-tool source lists, with at most
three built-in tool actions. An API or tool failure stops discovery without retry or fallback;
failure responses remain hashed diagnostic evidence. The unchanged v3 evaluation freeze pins
version 5. Later version 6 SearXNG runs and version 7 OpenAI checks are separate exposed-set
regression evidence, not replacements for that failed evaluation.


The latest C7 diagnostic used the same reserved review in isolated `run-v5` and failed
because the model omitted a word from a quotation on both attempts, despite precise
repair feedback. Its exact responses
are retained; see the [implementation record](records/2026-10-24-steam-comparison-implementation.md).
No valid C7 profile has been confirmed. Prior readiness commands/configurations are
historical, and the helper rejects configurations whose expected runtime versions differ.
Prepare a fresh configuration and execution receipt before a later diagnostic run; discovery
still requires confirmation of its actual profile. The latest source-policy regression also
stopped on a fresh Brave rate limit. The owner rejected Tavily and subsequently authorized
testing other free engines through SearXNG. The Yahoo diagnostic returned search
results and fetched five authenticated developer documents in a zero-model component check.
Qwant denied access. The five Yahoo documents did not supply a direct time-slowing comparison,
so that diagnostic restored access without proving relevance or full live acceptance. OpenAI
web search now replaces SearXNG under the owner's subsequent approval. Original
failed evaluation artifacts and confirmations remain unchanged. See the feasibility record
for raw evidence, engine settings, limits and the temporary-service cache isolation limitation.

Current extraction uses prompt `steam-direct-mechanics-v6` and profile extractor
`member-spans-direct-mechanics-v4`. The model selects IDs for existing supplied review
passages; the application resolves each ID to its exact original quotation and applies
the unchanged verifier. IDs are bound to the input and cannot cite another scope's text.
Public profiles still show quotations, record IDs and coverage. This prevents transcription
changes but does not establish whether a passage supports the model's interpretation.
Previous extraction jobs and approvals remain historical; they are not upgraded in place.
No live acceptance has been established for this extractor.
