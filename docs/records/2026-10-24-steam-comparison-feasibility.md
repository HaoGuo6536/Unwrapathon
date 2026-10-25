# PLAN-022 Steam comparison feasibility — 2026-10-24

> Plan identity note (2026-10-24): Steam comparisons are now [PLAN-025](../../PLANNING/plans/PLAN-025-steam-patch-note-comparisons.md), renumbered with owner approval after merging main. Historical PLAN-022 references in this record and frozen artifacts refer to that comparison work.

This is a prerequisite and fixture-freeze record for PLAN-022. The optional Crawl4AI package
and its Playwright browser were installed in the project venv; Sol separately started the
isolated WSL SearXNG service for the live probe. No model call was made and no comparison result
is being claimed.
The companion fixture at `tests/fixtures/comparison_evaluation.json` is a provenance and
coverage scaffold only; its human evidence review and scoring remain pending.

## Repository and data state

- The checkout is on `codex/fix-test-suite` with unrelated working-tree changes. They were
  preserved.
- `gitnexus status` reports **Repository not indexed**, and `gitnexus list` does not contain
  `Unwrapathon`. Structural exploration therefore used the required ast-grep skill and direct
  source inspection; no graph impact result is claimed.
- `ast-grep` and `sg` are available globally (reported 0.45.3 in this environment). The
  repository instructions require `-l python` / `-l tsx` and no rewrite was run.
- The project venv is Python 3.13.0, satisfying the project's Python >=3.11 requirement.
  Existing dependencies include FastAPI/Uvicorn, HTTPX, OpenAI, Google GenAI, Anthropic,
  sentence-transformers, HDBSCAN, UMAP, scikit-learn, NumPy, pandas and networkx.
- Current local `data/` contains `data/raw/multilingual-300k/` (300,000 rows: 200,000 Steam
  and 100,000 app-store records) plus multilingual-splitter artifacts. There is no current
  `data/processed/<steam-dataset>/` build. The five-problem probe created ignored
  `data/processed/steam_feasibility_probe/` and `data/cache/comparison/` snapshots; these are
  probe artifacts, not a comparison result or held-out evaluation data.
  Historical Steam cache paths described in `docs/research/2026-10-21-multiapp-corpus.md`
  are not present in this checkout and must not be treated as available fixtures.
- `.env` contains nonempty existing provider entries, but values were not printed. At initial
  audit there was no `SEARXNG_BASE_URL`; the current committed `.env.example` documents the
  loopback SearXNG settings without adding a value to the ignored `.env`.

## Runtime readiness

| Prerequisite | Observation | Consequence |
|---|---|---|
| Python | `.venv` Python 3.13.0 | Ready for the project |
| Crawl4AI | Installed in `.venv` as 0.9.5 | Local extraction path is available |
| Playwright | Installed as 1.64.1 (Patchright 1.64.2 also present) | Python/browser integration is available |
| Playwright browsers | Chromium and Chrome headless shell 1248 installed under `%LOCALAPPDATA%\\ms-playwright` | Browser runtime is available; no install-at-import fallback is used |
| System browser | Chrome executable exists under Program Files | Not a substitute for the pinned Playwright runtime without an explicit supported configuration |
| Docker | Client 29.3.1 and Compose 5.1.1 present; Docker Desktop startup crashes while removing the `dockerInference` unix socket | Container cannot be used until an operator repairs/restarts Docker Desktop; no reset was attempted |
| WSL2 | Ubuntu has Python 3.12.3 and `venv`; isolated SearXNG install is present under `/home/haoguo/.local/share/unwrapathon-searxng` | No OS/admin package changes were required for the isolated setup |
| SearXNG | WSL `searxng-run` serves Windows `127.0.0.1:8080`; JSON is enabled with `bing,duckduckgo` | Discovery path is ready; targeted queries still report per-engine failures honestly |

## Read-only provider probes

The keyless Steam endpoint was probed without credentials:

`GET https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=<id>&count=3&maxlength=0`

Five representative apps returned HTTP 200 with structured `appnews.newsitems` and full-content
fields (`gid`, `appid`, `title`, `url`, `date`, `author`, `contents`, `feedlabel`, and related
metadata): Hades (1145360), Monster Hunter Wilds (2246340), Cyberpunk 2077 (1091500), Dota 2
(570), and Baldur's Gate 3 (1086940). The probe confirms per-app retrieval and that full content
is available; it does not establish source relevance, publisher authorship, or a release/build
relationship. The five selected records and raw API responses are stored in the ignored
`data/processed/steam_feasibility_probe/` and `data/cache/comparison/` paths. Some non-ASCII
titles could not be printed by the Windows console; this is a display-encoding issue, not an
API failure.

Before Sol's isolated setup was ready, SearXNG was not queried because no operator-controlled
base URL existed. The official API docs
state that `/` and `/search` accept GET/POST requests, and that `format=json` must be enabled
in the instance settings; an unset format returns HTTP 403 and many public instances disable
JSON. This is why an arbitrary public instance is not a valid substitute for the plan's local
service.

The initial fixture used constructed Steam store `/news/app/.../view/<gid>` links. A canonical
URL audit showed that Steam's keyless API returns external-post URLs whose API gid is not the
final Community announcement identifier. Each retained non-empty fixture URL is now the live
Steam Community endpoint obtained by following that API item's redirects (28 URLs resolved to
HTTP 200); `dev-06` had no current API match and is marked pending source refresh. The Hades
canonical page was fetched through the installed browser path: HTTP 200 and 4,194 Markdown
characters, but it exposed only a Steam shell without the note title/substantive body, so it
was correctly rejected as `source_unavailable`. The raw page is retained at the ignored
`data/cache/comparison/probes/hades-steam-canonical/response.html`. A harmless `example.com`
Crawl4AI smoke crawl succeeded, confirming the local browser setup. No model call was used.

The pre-evaluation Hades URL correction is recorded explicitly: the constructed old URL
`https://store.steampowered.com/news/app/1145360/view/6154735015633625518?l=english` produced
raw SHA-256 `94cfa807041ff34997346b8f662b3cbbcc5c19e178cb06f4ee20fdd2052d0544` (28,641 bytes) and a global shell; the matching Steam
News API external-post URL redirected to canonical
`https://steamcommunity.com/games/1145360/announcements/detail/5121158897699537771`, whose
captured raw SHA-256 is `526bfaf55b2eb63cffc9583fc719373a8470dce328fb37357d9ebcf8dd87aabe` (81,963 bytes). The IDs differ
because the API feed gid is not the Community announcement gid; neither page extraction is
treated as accepted review evidence, and the fixture was frozen before any model/evaluation
run.

## Live local discovery probe

Sol's isolated WSL setup at `/home/haoguo/.local/share/unwrapathon-searxng` is running its
venv `searxng-run` process and is reachable from Windows at `http://127.0.0.1:8080`. A direct
JSON health query returned HTTP 200 with 20 results and no unresponsive engines. The five
marked development profiles were then run through `Sources.collect` with three real SearXNG
queries each, fresh 180-second budgets, and no fixture URL seeds or model calls. Bing returned
10 results for each query; DuckDuckGo was reported unresponsive for all 15 targeted queries.

| Case | Search results | Candidate games | Document targets | Fetched documents | Extracted text |
|---|---:|---:|---:|---:|---|
| dev-01 Hades | 30 | 1 | 0 | 0 | — |
| dev-02 Monster Hunter Wilds | 30 | 0 | 0 | 0 | — |
| dev-03 Cyberpunk 2077 | 30 | 1 | 2 | 2 | 6,506; 4,435 chars |
| dev-04 Dota 2 | 30 | 1 | 2 | 0 | — |
| dev-05 Baldur's Gate 3 | 30 | 1 | 0 | 0 | — |

The two dev-03 documents were official Cyberpunk pages, extracted with
`crawl4ai-0.9.5:raw-html-js-off-network-denied-v1`; they are discovery outputs, not human
review evidence or Steam patch-note acceptance. Search response snapshots and the aggregate
probe record are retained in ignored `data/cache/comparison/search/` and
`data/cache/comparison/probes/five-development-collect.json`. Per-job budgets used 0 model
requests and 3–7 source operations. The result is partial discovery coverage, not a no-match
claim and not an evaluation score.

### Single third-engine diagnostic

After the five-profile run, one bounded diagnostic used the exact query
`site:steamcommunity.com "crash" "save" "patch"` with a temporary third `google` engine in
the same owned WSL SearXNG instance. It returned HTTP 200 and 10 results, but Google reported
`access denied`, DuckDuckGo reported `CAPTCHA`, and Bing's 10 results were all non-adherent
film/wiki/IMDb/YouTube pages (0/10 `steamcommunity.com` URLs). This is provenance for the
diagnostic only, not a benchmark or source-quality score. The wrapper was reverted to its
original `bing,duckduckgo` configuration and the owned service was restarted and re-verified;
no public instance, proxy, account, model call, or provider tournament was used.

## Official documentation checked

- [Steam ISteamNews interface](https://partner.steamgames.com/doc/webapi/ISteamNews?language=english):
  `GetNewsForApp/v2` is keyless and per-app; `appid` is required, `enddate` is a Unix cutoff,
  `count` bounds posts, and `maxlength=0` requests full content. The publisher-authenticated
  endpoint is separate and requires the owning publisher key.
- [SearXNG Search API](https://docs.searxng.org/dev/search_api.html): use `/search` (or `/`)
  with `q` and `format=json`; JSON must be enabled in the instance's `search:` settings.
- [Crawl4AI installation](https://docs.crawl4ai.com/basic/installation/): the current local
  path is `pip install crawl4ai` followed by `playwright install` (or the documented
  `crawl4ai-setup` route), then the simple `AsyncWebCrawler` verification crawl. Docker and
  local-server paths are documented as in progress/coming soon, so they are not a reliable
  substitute for the plan's local Python worker.
- [Crawl4AI quick start](https://docs.crawl4ai.com/core/quickstart/): use one async
  `AsyncWebCrawler` context, `BrowserConfig`, and bounded `CrawlerRunConfig` calls; the
  default browser is Chromium and the library can return deterministic Markdown without an
  LLM extraction strategy.

## Reproducible setup path and current state

1. The reproducible no-admin path is the isolated WSL venv at
   `/home/haoguo/.local/share/unwrapathon-searxng` (source revision
   `ef0ec03da02b62d0a977264cb90a0833dfe001ae`). It is currently running `searxng-run` and
   exposes loopback JSON on Windows at `127.0.0.1:8080` with `bing,duckduckgo` selected.
2. The repo-local `scripts/comparison/searxng/compose.yml` and settings example remain an
   alternative for a repaired Docker Desktop. Docker's current startup error is an inaccessible
   `dockerInference` unix socket while the Inference manager initializes; do not factory-reset
   the installation as part of this plan.
3. Set `SEARXNG_BASE_URL` and `SEARXNG_ENGINES` in the ignored `.env` (the live probe exported
   them only for its process), then rerun the five-profile probe with fresh budgets. Record
   engine failures, source classification, extraction status, and missing date/build metadata.
   Crawl4AI/Playwright is already installed in the project venv. Do not treat search snippets as
   citable evidence.

The local service setup is complete for this feasibility run. The remaining operational issue is
DuckDuckGo's unresponsive-engine result on targeted queries; the pipeline reports it per query
and does not silently substitute a public service. Existing model-key entries are not a
prerequisite for this read-only check, and no key values were logged.

## Frozen evaluation scaffold

`tests/fixtures/comparison_evaluation.json` contains 12 development problems (five marked for
the five-problem feasibility slice) and a disjoint 20-case evaluation scaffold: 10 positive,
5 misleading-only, and 5 vague. It includes an intentional reversal case (Dead by Daylight),
an explicitly planned/test case (Apex Legends), and missing-source cases. Every case carries
`evidence_review: pending_human` through the file-level status; no case is a pass claim. The
fixture contains source URLs and notes, but no fabricated review quotes or synthetic completed
outcomes.

The 28 non-empty fixture URLs were resolved by matching each original candidate to a keyless
Steam News item, following its external-post redirect, and recording the final Steam Community
endpoint. All returned HTTP 200 at freeze time. This is source-address existence evidence only,
not a content or relevance judgement; no quote or human review is implied.

For the evaluation-only human-review handoff, `data/cache/comparison/evaluation-review/source_manifest.json`
contains all 20 frozen IDs: 18 immutable Steam source documents, one
immutable rejected dynamic-shell response (`eval-02`), and one explicit no-source case
(`eval-20`). It contains 32 conservatively retained assistant-proposed quote spans with
character offsets and quote hashes, each marked `assistant_proposed_pending_human` and
unverified; generic/context spans are explicitly excluded from candidate-problem or
intervention support, and no outcome-role spans remain. These are review suggestions, not
labels, scores, or completed evidence judgements. No held-out case, model call, or retrieval
tuning was introduced while preparing this packet.

## Decision

PLAN-022 is feasible at the Steam API, local SearXNG, and Python/browser dependency levels. The
five-profile live discovery probe is **partially covered**: Bing returned results, DuckDuckGo
was unresponsive for targeted queries, and Steam's dynamic shell was correctly rejected as
non-substantive where encountered. Docker remains an optional, currently unhealthy alternative;
the isolated WSL service is the reproducible path. Implementation must not silently fall back to
a public SearXNG instance, an absent browser, or a managed extraction service.

## Resumed retrieval diagnosis

The resumed investigation reproduced the bad results upstream of SearXNG. A direct
Windows HTTPS request to Bing carried the complete escaped query
`site:steamcommunity.com/games/ "save game" crash patch`; the returned page title and
search box echoed that exact query, while its actual result cards contained USCIS SAVE
and dictionary pages. SearXNG's JSON also retained the full query. This reproduction
does not support a client query-encoding or SearXNG result-parser defect.

Three bounded Bing controls returned similarly unrelated results: the natural-language
query `savegame corruption patch notes` returned Harvard pages, a quoted savegame query
returned salad recipes, and a Steam-only site query returned soup recipes. These
responses reported no engine error. HTTP success and a nonempty result list therefore
do not establish useful discovery coverage. Changing problem wording repeatedly would
not address the demonstrated upstream failure.

The raw upstream HTML, SearXNG response and control responses are retained under
`data/cache/comparison/probes/resumed/`; `diagnosis.json` binds their hashes and records
the observed queries/cards. The direct Bing HTML SHA-256 is
`ddca549575360d71dae84a2553866a8affa4f5c418ace058a093a416c892fa68`.
No model call, runtime source-seeding fallback, relevance-filter workaround, or paid
service was introduced by this diagnosis. C7 remains unmet. Further action is limited
to a coordinated diagnostic of an available unpaid engine in the same local SearXNG
instance, followed by an explicit operating decision if coverage remains inadequate.

## Single Brave engine diagnostic

One bounded diagnostic temporarily added the installed, keyless Brave engine to the
same loopback SearXNG instance for the development query
'site:steamcommunity.com patch crash loading save'. Brave returned Steam Community
discussion URLs, including several crash-after-loading-save results, while Bing in
the same response returned unrelated non-Steam cards and DuckDuckGo reported
CAPTCHA. The Brave results were user discussions rather than verified developer
announcements, so they demonstrate discovery reach only and were not used as
evidence, fixture labels, scoring, or retrieval tuning. The temporary third-engine
settings were restored; the owned service is running with the original
'bing,duckduckgo' configuration. No public instance, proxy, account, or paid
provider was used.

## Brave collection and persistent operating choice

A subsequent bounded `Sources.collect` used the original saved live Cyberpunk profile
`9183f3ea7eae95e75f306322`, without rewriting its query, injecting candidate URLs, or
calling a model. The first query returned ten leads and five independently verified
Steam developer documents: The Survivalists, Understand, The Universim, ASTRONEER and
Skautfold: Usurper. Collection stopped at the five-game bound and disclosed that limit;
11 source operations took 4.861 seconds. The notes cover save/load failures, repair or
workarounds. Relevance and outcome support are not established by retrieval alone.

Evidence: `data/cache/comparison/diagnostics/2026-10-24-brave-cyberpunk-collect.json`
and raw search snapshot
`548276716fb96160bd00a9205c16f4c8baf9c6f115800204753fc2f7a1a4e3f7.json`
under `data/cache/comparison/search/`. The metadata binds all five raw/text/source hashes.
These are genuine search-discovered sources, not the evaluation packet's supplied pool.

The operator configuration was consequently changed to the unpaid, keyless Brave engine
in the same local SearXNG instance. The WSL wrapper's defaults/probe, container settings
example and public environment template now preserve that choice; the ignored `.env`
pins `SEARXNG_ENGINES=brave`. The owned service was restarted as PID 1248 and returned HTTP
200 at health verification. Earlier Bing/DDG configuration descriptions above record
historical attempts, not the current operating setting. No new provider, public instance,
proxy, subscription or model call was introduced by this configuration change.

The Portal 2 source was also retrieved through the corrected production path: exact
published Steam event/app/announcement identity accepted its complete 78-character Linux
launch note. `data/cache/comparison/diagnostics/2026-10-24-portal2-production-retrieve.json`
records source `c51c588b4fd0eeef1a8282cfef1496f64689035f714c4b6c87384cb16fb3cef2`.
This closes that source-availability defect; human semantic review remains required.

## Current upstream blocker and unapproved free-only alternative

The subsequent read-only audit found the owned SearXNG process still running as WSL PID
1248 at source revision `ef0ec03da02b62d0a977264cb90a0833dfe001ae`, an unmodified October 24
checkout matching the revision shown in the official engine documentation. Its active log
is `service.log`, not the older `service-brave.log`. It records Brave transport HTTP 429 at
19:12:40 and 19:38:41 PDT, with a 180-second local suspension. The latter is the exact failed
v6 regression query. Expiration of this local timer is not an upstream recovery guarantee.
No stale endpoint/header defect was evidenced; the raw upstream body/headers were not saved,
so the evidence cannot distinguish traffic throttling from an anti-bot/IP restriction.
No restart, query or configuration change was made for this audit.

Official implementation references: [Brave engine](https://docs.searxng.org/dev/engines/online/brave.html)
and [HTTP error mapping](https://raw.githubusercontent.com/searxng/searxng/master/searx/network/raise_for_httperror.py).

**Proposal only, not approved or implemented:** revisit Tavily solely for search leads,
keeping the existing Steam/local Crawl4AI source retrieval, authenticity checks, direct
mechanic requirement and semantic thresholds. Use its free Researcher plan, basic search,
automatic parameter selection off, at most ten leads per request and the existing maximum
of three queries per comparison. Cap the initial regression/acceptance work at forty basic
search attempts in total; ten positives and one live demonstration require at most thirty-
three queries, leaving seven for a bounded setup/availability check without expanding any
per-comparison budget. No managed extraction, paid upgrade, subscription, automatic provider
fallback, seeded candidate source or unlabelled rerun is proposed. Existing failed evidence
remains preserved. A local free-account key and actual scope approval would be prerequisites.

Tavily currently documents 1,000 free credits per month without a credit card and one credit
per basic search. This establishes the proposed quota bound, not retrieval quality or account
availability. Sources: [pricing](https://www.tavily.com/pricing) and
[credit accounting](https://docs.tavily.com/documentation/api-credits), checked during this
continuation. The [search contract](https://docs.tavily.com/documentation/api-reference/endpoint/search)
supports explicitly disabled automatic parameters, generated answers and raw content. Search
snippets would remain leads only, never attributable source evidence. No provider call or
account action was made. PLAN-025 §7 currently excludes Tavily, so this proposal requires an
explicit user scope decision; current operation remains SearXNG/Brave.

**Owner decision:** “Keep SearXNG; leave live discovery blocked.” The proposed Tavily
change is rejected. Do not create an account, request a key, change providers or repeat the
proposal. SearXNG remains the approved architecture; no new search run is authorized by
this decision. The repeated upstream Brave failures and unmet live acceptance remain
visible. Further live discovery needs an external service recovery or a new owner direction.

### Owner-requested documentation/update investigation

The owner subsequently asked why Firefox was blocking SearXNG and requested an online
documentation/update check. The recorded failing component is Brave Search behind SearXNG;
Firefox is not in this pipeline's request path. No Firefox-specific fault was demonstrated.

Read-only inspection found local checkout and live upstream `master`/`HEAD` both at
`ef0ec03da02b62d0a977264cb90a0833dfe001ae` (runtime version `2026.10.24+ef0ec03`).
The owned process imports from this source checkout, not a stale installed package copy.
The relevant upstream [PR 6836](https://github.com/searxng/searxng/pull/6836), merged
October 19, removes a partial Accept-Encoding override associated with premature Brave
429 responses and handles its changed result encoding. Both changes are already present
locally. [Issue 6819](https://github.com/searxng/searxng/issues/6819) documents that failure;
it does not prove the remaining local failures have the same cause. The
[maintenance documentation](https://docs.searxng.org/admin/update-searxng.html) describes
SearXNG as a rolling release whose update method depends on the installation. No newer
revision was available; no reinstall, restart or configuration change was performed.

One fresh diagnostic search under this new troubleshooting request, at
2026-10-25 03:15:56 UTC (October 24 20:15:56 PDT), queried `SearXNG` through the existing
Brave engine. The local endpoint returned HTTP 200 JSON with zero results and
`[["brave", "too many requests"]]`, in 0.246 seconds. No automatic retry or model call
followed. Raw response and receipt are in
`data/cache/comparison/searxng-maintenance-20261025/status-probe-01/`; raw SHA-256
`ecfefddb34c1ff4495ae9005681f3212bd236ad2aae3bd54035f2cad21d7b3e1`.
This confirms continued upstream-engine failure, not successful search or a specific
IP/anti-bot diagnosis. Comparison discovery and acceptance remain blocked.

Astra also verified that installed `curl_cffi 0.16.3` matches the repository's exact
dependency pin. The ordinary Brave request path uses the current Chrome transport defaults
and has no configured header/proxy override. No missing fix or dependency mismatch justified
a local header patch. Upstream response headers/body were not captured, so the exact reason
for rejection remains unknown; no quota, IP reputation or anti-bot cause is asserted as fact.

### Free alternative engines authorized and tested

The owner next authorized trying another free engine through SearXNG to unblock PLAN-025.
This permits an engine configuration change within the existing provider architecture;
it does not authorize Tavily, purchases, seeded results or relaxed relevance standards.

Luna inspected current installed/official engine implementations. Qwant and Yahoo require
no API key. Mojeek and Startpage are inactive by default because their integrations require
CPU-heavy proof-of-work challenges; they were excluded from this bounded test. Yahoo's
documented query-handling concerns were treated as a reason to test relevance, not assume it.

A separate loopback instance on port 8081 enabled only Qwant and Yahoo. One `Steam patch notes`
query per engine produced:

| Engine | Result | Interpretation |
|---|---|---|
| Qwant | 0 results, `access denied` | Unusable in this probe; no retry |
| Yahoo | 7 relevant general patch-note results, no engine failures | Working free search transport |

Yahoo then ran two production-generated queries from the unchanged, previously confirmed
time-slowing profile: a Steam-news query and a broader official-design query. Production
search/retrieval functions captured five authenticated Steam developer documents in twelve
source operations, about 4.2 seconds, with zero model requests. All five source identities,
raw/text hashes and the two query-response bindings passed Astra's independent review.
The original profile remains historical under the new extractor: this is a source-component
diagnostic, not a current full comparison job or replacement evaluation.

**Relevance remains inadequate for this case: zero of the five documents supplies a direct
time-slowing combat example.** They describe Tinykin races, BULLACATOR progression/speed mode,
ACE COMBAT matchmaking, driving challenges and CAP2 aircraft/missions. Broad-query discussions
without independently verified developer provenance were correctly excluded. Authentic
retrieval is not semantic acceptance. The current query leaves its central mechanic
unprotected among generic terms; improving query precision remains work to validate.

Evidence: `data/cache/comparison/searxng-alternatives-20261025/`, including raw initial
responses, `component-yahoo/result.json` (SHA-256
`fe0bbfcdd6e81774f197da23d8ca34b3e959d8e0286a1c17328b5b812853b391`) and source snapshots.
No named gold games or source URLs were seeded. Original approved artifacts were unchanged.

Isolation limitation: the temporary service initially used SearXNG's default shared `/tmp`
cache files, and its new secret cleared transient DATA_CACHE/ENGINES_CACHE tables. The
original service process/configuration and project evidence files were not changed by this.
The preserved receipt records the event; future probe startup now has a process-specific
TMPDIR. No restart/repeated searches were used to conceal or undo that observation.

Yahoo was then selected durably in the WSL startup configuration, Docker settings example,
`.env.example` and the ignored `.env` engine field. All other `.env` bytes were preserved.
The original private WSL settings were backed up without publishing their secret. The
temporary 8081 process was stopped and only the owned 8080 service was restarted; its
readiness/configuration endpoints confirmed Yahoo only. The Hub still held Brave in its
environment, so its idle owned process/workers were restarted with identical launch settings
and Yahoo. Vite unexpectedly exited during that restart and was restored with the standard
managed `npm run dev` command on port 5173. Hub, UI, API proxy and SearXNG readiness returned
HTTP 200. No extra searches or model calls were used for these configuration checks.

Bash syntax, YAML and engine environment checks passed. Receipt:
`durable-yahoo-selection-receipt.json`, SHA-256
`f3c4ef69f45f0db25d23026e995fd4f2f879bd0d1156e4a73b2df9a8fa5dbdf9`.
Search access and authenticated retrieval now work through a free engine; direct-mechanic
relevance and the remaining PLAN-025 acceptance requirements are still unmet.

### OpenAI hosted web-search investigation (not a provider change)

The owner requested investigation of OpenAI API web search instead of Yahoo. Official
[web-search documentation](https://developers.openai.com/api/docs/guides/tools-web-search)
supports Responses `web_search`, domain filters and `web_search_call.action.sources`.
The [GPT-6 Luna model page](https://developers.openai.com/api/docs/models/gpt-6-luna)
lists Responses web search as supported; the installed OpenAI SDK 3.37.0 exposes the
required interface. Account-specific execution has not been tested.

Current [pricing](https://developers.openai.com/api/docs/pricing) is $10 per 1,000 search
tool calls, plus model and search-content token charges. Six search calls would have
$0.06 in search fees, not a $0.06 total cost. The existing free-search constraint has not
been waived by this research request. No billable API calls or provider/config changes occurred.

Astra recommends a separate lead-discovery adapter: preserve actual tool source URLs,
actions, response hashes and usage; do not admit invented prose URLs as retrieved sources.
Keep original-source capture through Steam/Crawl4AI, publisher/app checks, exact quotation
verification and human semantic review. Generated search answers are not publisher evidence.

This requires an explicit budget-policy change before integration: one search-model request
plus assessment and its repair totals three model requests, exceeding the existing discovery
cap of two. The documented `max_tool_calls` bounds built-in calls, not all internal provider
queries/pages; retain separate accounting for application fetches and disclose that limit.
Version provider/search settings and acquisition validation instead of fabricating SearXNG
response records. Frozen outputs/approvals remain unchanged; reused inputs are regression
evidence. A small capped trial is the recommended next step if paid search is authorized,
with direct-mechanic source quality judged before replacing Yahoo.

### OpenAI replacement approved and exercised (2026-10-25 UTC)

The owner then explicitly requested outright replacement. OpenAI Responses `web_search`
is now the sole production discovery provider, using the existing key and configured
`gpt-6-luna` at low effort. No account purchase or fallback was added. Source policy is
`steam-structured-v7`; the earlier provider investigations remain unchanged above.

One bounded, exposed-input component check used the exact previously confirmed time-slowing
profile as query context. It did not upgrade that historical profile, call full discovery,
assess candidates, or establish C7. The API completed in 11.216 seconds with one model
request, two search actions, seven visible query strings, 19,732 input tokens and 316 output
tokens. Provider-internal request counts are unknown. At the documented price, search fees
are $0.02 plus token charges; this is not a total-cost claim.

The retained tool metadata contained 20 leads, including Time Recoil, Ascend to Zero and
SUPERHOT material. Three independent Steam appdetails requests established candidate-domain
associations, but none matched a usable retained developer page. There were zero document
targets and zero authenticated comparison documents. One purportedly useful Steam lead
actually identified Exodus, so it could not authenticate SUPERHOT. A Time Recoil press-kit
source was outside the ten-lead cap for its action. Aggregate news pages, discussions and
press coverage were not promoted into developer evidence. No second search was run to seek
a better result. Search access works; comparison relevance and full acceptance remain open.

Evidence under `data/cache/comparison/openai-search-cutover-20261025/`:
- `result.json` SHA-256 `2eead389cc792ecf62cc78843810c67f89291b9647283e7cd8af515227bf6123`.
- Raw provider response SHA-256 `a0adca371466f7441d714751c0440fe1eb7e0b48773b6d108a3f61fe2e298ba2`.
- Executed helper SHA-256 `4383378e071d5c871a66494277b61f2289ea0c3c3c378fa6cf33ef6470254c66`.
- `cutover-receipt.json` SHA-256 `b61c04d35dcb3d6c339060bb4be85a904a41a35b4516e0440ca219d47f3f72bc`.

Astra independently audited the raw response, retained batches, usage, source omissions,
attempt hash and original profile binding. The generic catalog omission text in the helper
means the catalog was not a comparison document; those catalogs did establish candidate IDs.
Original evaluation exports, human selections and confirmation-receipt hashes still match.
