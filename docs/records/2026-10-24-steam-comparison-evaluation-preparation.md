# PLAN-022 evaluation preparation — 2026-10-24

> Plan identity note (2026-10-24): Steam comparisons are now [PLAN-025](../../PLANNING/plans/PLAN-025-steam-patch-note-comparisons.md), renumbered with owner approval after merging main. Historical PLAN-022 references in this record and frozen artifacts refer to that comparison work.

> **Historical, superseded evaluation.** The user subsequently clarified that the feature
> targets transferable gameplay mechanics and balancing systems. The bug-focused corpus
> below was stopped after extraction, before discovery. Its approvals, hashes and usage
> remain historical evidence; do not resume it or reuse its approval for the replacement
> corpus. The old profile-confirmation request is superseded. See the scope correction in
> the [implementation record](2026-10-24-steam-comparison-implementation.md).

This record describes concrete preparation for human review, **not a held-out evaluation**.
The existing 12-development/20-evaluation fixture remains unchanged. Its source addresses
and synthetic problem summaries did not supply authentic local member evidence, approved
comparison labels, or a completed evaluation. No model call was made by this preparation.

## Prepared artifacts

- [`scripts/comparison/prepare_evaluation.py`](../../scripts/comparison/prepare_evaluation.py)
  opens the existing corpus SQLite database with `mode=ro`, selects disclosed original
  English Steam records, and runs existing ingestion and segmentation. It performs no
  network access, embeddings, clustering, model extraction, search, or scoring.
- The local [human review packet](../../data/cache/comparison/evaluation-review/review_packet.md)
  contains all 20 evaluation rows, exact local review excerpts/member spans, proposed
  source-role quotations, material mismatches, source URLs, and input fingerprints.
- The local [proposed manifest](../../data/cache/comparison/evaluation-review/proposed_manifest.json)
  binds the original scaffold and source-capture manifest hashes to 18 authentic local
  scopes under `data/cache/comparison/evaluation-review/processed/`. The other two rows
  explicitly have no faithful local match. Human approval remains false; the manifest
  status is `proposed_needs_human_review`, never `evaluation_ready`.
- Each populated scope preserves the original corpus payload, a deterministic one-record
  `records.jsonl`, a valid `run.json`, and its comparison input snapshot. Only original
  blocks intersecting the disclosed excerpt and necessary declared context belong to
  the hand-selected theme. Noncontiguous member spans remain separate. Every populated
  scope has one countable review, which is limited evidence, not theme-wide prevalence.

The script selects from 25,000 English Steam reviews across ten apps already in the local
corpus. All selected current-game IDs differ from their proposed candidate-game IDs.
Existing development/evaluation candidate-game separation is preserved. This is hand
selection for component evaluation, not an assertion that the clustering pipeline found
these scopes or that any extracted profile is accurate.

## Material gaps exposed by preparing real inputs

| Row | Status and consequence |
|---|---|
| eval-01 | A genuine Terraria review reports account playtime resets. TF2's source changes map-level tracking. Counting scope and cause differ; replace or explicitly review this weak analogy before declaring a positive. |
| eval-02 | A genuine Fedora/Linux launch regression is available, but the Portal 2 canonical source is unavailable. There is no complete positive evidence chain. |
| eval-04 | A genuine low-settings/720p/30-FPS complaint is available. RDR2 rendering performance differs from RimWorld simulation ticks/mod loading; the local engine is not established as the cause. The source's internal unstable-beta benchmark is not a post-release player outcome. |
| eval-05 | No faithful duplicated-terrain/seam report was found. Environment flicker is not evidence of duplicated terrain. No local source was invented or substituted. |
| eval-06 | No ammunition-spoilage/inserter automation deadlock report was found. Mentions of ammo, spoilers, or save reloads do not support this mechanism. No local scope was fabricated. |
| eval-07 | A genuine player requests a new-gun nerf/removal, without naming the gun or measuring its strength. DBD reverts a character ability curve. The source documents reversal, but that does not make the cross-mechanic match strong. |
| eval-08 | The source intentionally **increases** queue time to tighten skill bands. A long-queue complaint would imply the wrong direction. The proposed authentic input instead reports new PUBG players facing very experienced players; rank mode/skill metrics remain unknown. This is an explicit proposed input amendment. |

The remaining proposed positives retain explicit unknown mechanics/context where the
review or source does not establish them. Five misleading rows use authentic, specific
local problems paired with unrelated promotional/content sources. Five vague rows use
authentic broad complaints, with no invented mechanism or update context. All labels still
require human judgment; a source's HTTP 200 or an assistant-selected span is not approval.

Source role suggestions in the preparation packet were inspected separately from the
capture utility's initial suggestions. Generic update introductions are not problem
evidence. Unrelated patch lines are not outcomes. Relevant explicit “fixed” statements can
acknowledge a candidate problem and document a change, but they do not prove success.
No proposed outcome-role quote is promoted from patch wording. DBD's previous buff and its
reversal must be distinguished; the subsequent outcome of the reversal remains unknown.

## What remains before C2–C4 can be measured

1. A human reviews the concrete packet, replaces the two missing local mechanisms and
   unavailable positive source, and accepts or replaces weak analogies. Preserve ten
   genuine positives, five misleading-only pools, and five vague inputs. Do not collect
   historical candidate review corpora, which PLAN-022 excludes.
2. Approve and freeze the resulting input/source manifest, hashes, model/prompt/settings,
   gold candidate games, and selection rubric **before** extracting evaluation profiles.
   The present manifest is a proposed amendment to an incomplete scaffold, not a completed
   prior quality freeze. All source-content inspection so far is disclosed preparation;
   no model evaluation or retrieval tuning uses these rows.
3. Run each profile extraction once under the configured budget and retain all proposed
   profiles and usage. A human explicitly confirms a faithful profile and any refinement
   for the fifteen specific cases before discovery. Vague cases stop at the original
   refinement request; do not improve their inputs to inflate C2.
4. Run one bounded discovery per confirmed case and retain immutable source/search
   snapshots, model outputs, diagnostics, settings, timing and usage for both stages.
   Frozen-pool misleading tests are distinct from unrestricted live retrieval: an unrelated
   supplied promotional page does not prove that no relevant intervention exists elsewhere.
5. A human reviews the unchanged outputs for profile faithfulness, top-three relevance,
   every displayed claim/citation, material mismatches, hypothesis separation, and the
   explicit beta/reversal checks. Record candidate recall with a gold denominator.
   Bind judgments to extraction/export/result hashes, then run the hardened scorer.

No paid rerun should be used to improve a result. A prompt/retrieval change after evaluation
exposure turns a rerun into a regression check, not new held-out evidence. Search-provider
failures are failures/partial coverage, not successful abstention. Live discovery and the
browser journey remain separate C7 obligations.

## Validation

The preparation command validates authentic corpus identity/language/source, exact local
and source quotations, original block membership, dataset/current-app identity, source
raw/text hashes, and valid report/input contracts. It successfully generated 18 real
scopes and two explicit gaps without network/model calls. Scoped Ruff passed. No new
regression suite was added for this reversible preparation artifact.

Final preparation binds the complete 20-row capture manifest (18 captured documents,
two unavailable rows), file SHA-256
`930c75a7bcaf9a4cb85e49d49ca738dbe8fef7d950fb602a33b945ac3be28cb6`.
The proposed manifest file SHA-256 is
`046d822d0b8af4ac113ef5b0ddee85e074a5a902e8189ea78276bed4c7e414a5`.
It contains 18 source-bound rows and 22 independently inspected **proposed** role/context
quotations, with no outcome-role claims. Row states are 14 awaiting human review, one
unavailable source, two unfillable local mechanisms, and three weak comparisons. These
hashes identify preparation files, not human approval or a passing score.

```powershell
.venv/Scripts/python scripts/comparison/prepare_evaluation.py
.venv/Scripts/python -m ruff check scripts/comparison/prepare_evaluation.py
```

The original scaffold, pipeline settings, and all runtime comparison behavior remain
unchanged by this preparation.

## Approved separation of retrieval and abstention evaluation

On 2026-10-24 the owner explicitly approved real, unseeded retrieval for the ten positive
cases and controlled misleading-source pools for the five abstention cases, with any
actual search findings recorded separately. All original quality thresholds and human
review requirements remain. The five vague cases stop after extraction without refinement
that invents specificity.

This resolves a real protocol ambiguity: a promotional page paired with a specific problem
does not establish that the open web contains only misleading candidates. An unexpectedly
relevant live source cannot be suppressed to manufacture successful abstention. The
controlled negatives measure refusal to recommend their supplied misleading material;
positive recall measures actual unseeded acquisition of the approved interventions.

The input/gold/settings/rubric freeze precedes model extraction. After explicit profile
confirmation, the positive cases acquire sources once under the production discovery
budget; a separate immutable acquisition record pins the actual search responses and
documents before assessment. Gold misses and provider failures remain in the original
denominator. No gold source is injected into that pool. The earlier source-only runner and
its synthetic controls are component evidence, not a substitute for this full evaluation.
No human approval of the proposed corpus or model-produced profiles is implied by this
protocol decision.

## Human-approved input freeze

The completed version-2 review packet presents twenty authentic local scopes with exact
quotes, source spans, hashes, unknowns and material differences. The owner reviewed it and
explicitly selected **“Approve all 20 proposed examples for the frozen evaluation”** in
Codex. This approval is distinct from the earlier protocol decision.

The approved proposal file SHA-256 is
`8249a8f95f941d9c61cccf6acc7f3f6accf1445d3317ad2ed94efb73d61ee9e6`;
the reviewed packet SHA-256 is
`b3f1c30adb9bfe32158eef19aa4f831d57260735caf574cc18737067bf2952c4`.
The input freeze and approval receipt are retained at
`data/cache/comparison/evaluation-freeze-v1/manifest.json` and `approval_receipt.json`.
Approval was recorded at `2026-10-24T23:42:14.400990+00:00`. Only readiness and approval
metadata changed from the reviewed proposal; inputs, labels, gold sources/interventions,
settings and rubric are unchanged. Its canonical content hash excluding approval is
`d274810fc383553b5e5d163a8a4660580b84e1c443f8b65537afb4390b7a7310`;
the frozen file hash is
`351eeb4337714fb333b2c5959ca9a546c6f6b6704b20a42a6eb740ed7e32891e`.

Compared with the preserved initial scaffold, the approved proposal uses the official
Portal 2 Linux launch note; No Man's Sky's corruption-tolerant save loading instead of
an unsupported RimWorld compatibility promise; and a concrete Elden Ring dodge-input-lag
report paired with The Witcher 3's delayed-dodge fix instead of the weak generic gun/DBD
analogy. The DBD reversal remains as explicitly misleading evidence in the controlled
anti-cheat case. Planned/beta review remains attached to Apex's matchmaking test.
All amendments preceded model evaluation and were presented for human approval.

Model-free preflight on the approved freeze returned `ready`, twenty prepared rows and
no errors. This authorizes the already requested bounded extraction stage, not automatic
profile selection or a semantic pass. Actual extracted profiles still require human
confirmation before discovery, and final unchanged outputs require human C2–C4 judgments.

## First and only frozen extraction run

The approved twenty inputs were extracted once into
`data/cache/comparison/evaluation-run-v1/`. The immutable `extraction-exports.json`
preserves the complete outputs before discovery; file SHA-256
`6156f55db5462ad9710e3e78c73aaa957cd65abdda6236b2af7ee4e1dfb85272`.
`extraction-summary.json` records nineteen `needs_selection` rows and one failed row.
All five vague rows (16–20) returned `insufficient_detail`; no refinement or search was
performed for them. Fourteen specific rows await actual human profile confirmation.

The phase consumed 24 model requests, 10,193 input tokens, 6,154 output tokens and
78.914 summed stage seconds, with zero source operations. These totals include all
repairs and the failed row. Original response text, request hashes, usage and repair
context are retained in immutable `model-attempts` snapshots linked from each export.

`eval-09` failed both permitted attempts. Offline inspection of those exact responses
shows that the first included one quotation shorter than the existing 25-character
minimum and the repair included two. The pipeline therefore reported `invalid_evidence`
and published no profile. The result remains a failed positive in the original ten-row
denominator; it was not re-extracted, hand-repaired, substituted or silently dropped.
No prompt change preceded that recorded result. The later product-scope revision uses a
new prompt and scope identity; it does not repair or reinterpret this failed historical row.

The mixed-protocol runner/scorer passed twelve focused mocked controls before execution,
including actual-search response binding, no gold injection, acquisition before assessment
under the same budget, separate app/intervention recall, original malformed-response
retention and sanitized transport failure. Evidence:
`data/processed/comparison_acceptance/evaluator-mixed-protocol-controls.json`.
Those four mock SDK requests made no real network or model calls. Human profile
confirmation and the real discovery/assessment stage are still pending at this point.

## Replacement gameplay preparation after scope correction

The later user correction supersedes the preceding corpus and outstanding profile
confirmation. The user also approved documented design approaches without an acknowledged
prior problem, provided design goals and reported problems are labelled separately.
That scope approval does not approve replacement inputs or gold evidence. The replacement
packet is still being prepared; no gameplay evaluation model calls have run.

The root independently checked all fifteen proposed specific inputs in
`gameplay-evaluation-preparation/specific-fifteen-inputs-revision-03-verified.json` against
the read-only original SQLite corpus: Steam/English identity, original payload hash,
full text, exact quote offsets and quote hashes all match. Artifact SHA-256:
`fb32096803017715aeb9f607254aac3e57d4d4c081c1ce21e12d6e1d16dcf6b9`.
These are provenance checks, not semantic approval of all fifteen. Some inputs remain
too vague or outside gameplay-system scope and will not be forced into positives.

Eight additional specific inputs and five revised vague inputs have independently
checked provenance. Their paths are respectively
`gameplay-evaluation-preparation/specific-eight-alternatives-research-01.json` and
`gameplay-evaluation-preparation/vague-five-inputs-v2.json` under
`data/cache/comparison/`. All are proposals, not an approved freeze.

The root also verified all eight literal source slices and quote hashes, the extracted
text hash and original response hash in
`gameplay-evaluation-preparation/nms-design-approach-spans-v2.json` (SHA-256
`6cd1d6d8a055c07c214b89d17992d38c78fb793f6e7ca2fc37549fb2a5d1eeed`).
Version 2 corrects mission-reward scaling from a supposed stated goal to a directly
documented rule. Source changes must still be distinguished from standing approaches;
neither the artifact title nor a matching keyword supplies a reported prior problem,
developer motivation or successful outcome. Semantic pairing is under review before
the concrete replacement packet is presented for human approval.

The subsequent semantic proposal is
`gameplay-evaluation-preparation/design-example-pairing-proposals-v2.json`, SHA-256
`ecd07184e639237ec9802709c661cc30c22ebe934f9189110aa9eeaac847596b`.
It contains ten proposed positives (six direct comparisons and four qualified design
alternatives) and five controlled misleading cases. The root independently verified all
39 source quotations against the saved document slices and quotation hashes. None is
human-approved yet. Five positives use No Man's Sky, four use Bloons TD 6, and one uses
Overwatch; this is correlated evidence from three games, not ten independent games.

The Overwatch positive concerns match formation using estimated skill, a distinct rule
from the development example about excluding individual statistics from post-match rating
updates. Root accepted that case grouping for the proposal, with same-article exposure
explicitly disclosed. The separate CS2 rating-delta proposal remains excluded because its
standing-policy overlap is less defensible.

Controlled negatives were audited against entire supplied documents, not only selected
irrelevant quotes. An Elden Ring resistance complaint was removed from the Bloons pool
because another part of that patch could offer a relevant immunity-coverage example.
The No Man's Sky pool was removed from the looting/alert complaint because combat-frequency
and pursuit settings could be relevant under the broader approved approach scope.
The corrected pools preserve the planned-change and reversal checks without treating a
potentially useful alternative as a required abstention. No new model calls were made.

## Superseded gameplay packet: direct-fit correction

The user declined to approve this packet and clarified that its repeated No Man's Sky and
Bloons examples were too indirect. Stardew crop-economy complaints should seek comparable
farming games; Cyberpunk time-slowing complaints should seek games built around time
manipulation. A generic shared balancing principle does not meet the intended relevance
standard. The packet and hashes below remain historical; the pending approval request is
superseded. Do not freeze or run this proposal. New direct-fit evidence and a compact review
are needed. Documented approaches remain allowed under the earlier source-basis approval.

The superseded proposal is [gameplay-evaluation-packet-v2/review_packet.md](../../data/cache/comparison/gameplay-evaluation-packet-v2/review_packet.md),
SHA-256 `98de16fe88e306c8224c56086151e46e541293fe1c6dc9ef30a7ac8e28fd2965`.
It presents the twenty evaluation cases and twelve separate development inputs, complete
local evidence, typed source facts, interpretation limits and full controlled-pool links.
The proposed manifest hash is
`e5436164351cdd4e5fc0c79b70b9907e1ca16d506fdb42d5a714cbd1196c74f5`;
the development manifest hash is
`2435d2d062e89ecd04ff9f4d9f148d37409b869e851affebaa55702f79c3abdc`.
All approval flags remain false and the freeze time remains unset.

The additive assembler `scripts/comparison/prepare_gameplay_evaluation.py` accepts only
explicit selections, checks original corpus payloads and sampled quote survival, and
copies source/identity snapshots byte for byte. Its independent Astra review found no
concrete integrity blocker. It cannot grant human approval or supply gold sources to
the positive live-retrieval path. Scope, source roles and whole controlled pools remain
explicit; syntax and scoped lint passed without external calls.

Packet version 1 remains a superseded preparation artifact. Root review found stale
development references for Dota and Cyberpunk; version 2 replaces those with the
production Overwatch and Helldivers sources. The root verified that all twenty evaluation
selections are unchanged and only those two development rows changed. Human approval of
this actual replacement packet is required by PLAN-022 §5 before freezing and model work;
the earlier technical-defect corpus approval and later approach-scope approval do not
supply that evidence judgment. C2–C4 and the corrected gameplay C7 remain pending.

Final version-2 preparation validation passed for all 32 local snapshots, 47 exact source
spans (39 evaluation and eight development), and 18 byte-identical source/identity files.
The model-free runner preflight correctly stops at the missing freeze time and approved
manifest status. Preparation made zero model/network calls. The user was asked to review
this exact packet and approve its inputs, types/bases and complete misleading pools;
that request remains pending until an explicit reply arrives.

## Follow-up after the direct-fit correction

The subsequent user reply questioned the indirect matches rather than approving them;
the preceding approval request is superseded. Sol's compact reassessment is retained in
`gameplay-evaluation-preparation/central-mechanic-relevance-review-v1.md`. Only the
matchmaking source remains a candidate under the closer standard; the other nine positive
pairs require replacement or further evidence. Authentic local inputs remain reusable,
but no new gold labels or complete direct-fit evaluation have been approved.

Bounded research found a substantially closer farming example in Global Farmer's Update 2:
legumes restore nitrogen for rotation, and repeatedly growing the same crop increases weeds.
Production retrieval accepted source
`221ee4e3101fd34e7238b2b46962815d84889452bac44b1a70e9a7e6099126c6`.
The legume addition is documented; the weed rule is standing behavior, not a proven new
penalty. No prior monoculture complaint or successful outcome is inferred. Farm scale and
soil simulation remain material differences from Stardew.

Rockstar's Max Payne 2 guidance provides a direct time-slowing research lead: meter drain,
slow regeneration and kill-based refill. The actual production request failed with
`source_unavailable` / `Canonical source request failed`; no result card or accepted source
was produced. A potential support-subdomain identity mismatch was noted separately and
was not reported as the observed failure. Source checks were not relaxed.

The two-source preparation probe used three source operations, 15.798 seconds, zero
searches and zero model calls. Evidence:
`gameplay-evaluation-preparation/direct-mechanic-production-check-v1.json`, SHA-256
`32ae5b69d9293c70a668b29492d259f48069a35ad38ced6139ec94f859f4b4ef`.
These manually researched targets are preparation evidence, not non-seeded live acceptance.


## Direct-mechanic rebuild — candidate evidence review

The user requested continued rebuilding and a compact summary before freezing. The old
packet remains superseded; no new corpus approval, freeze or evaluation model call is
implied by approval of the direction.

The RPG proposals now use concrete equipment replacement, enemy level scaling and weapon
upgrade investment rules. `direct-rpg-pair-proposals-v4.json` in the preparation directory
has SHA-256 `c50de36b897d0066a432edd7b8a076986c8898f96d0b2a4d06b4a114a6096129`.
It preserves all original local review text and payload hashes. The BG3 equipment example
is qualified: level/tier scaling addresses the numerical reason to replace old equipment,
not the demand for novel build effects. The two Cyberpunk 2.0 examples cite different rules
in the same article, so article diversity is not claimed. The Lords of the Fallen example
is temporary post-patch compensation, not a permanent reduction in leveling costs; its
expanded exact citations retain eligibility, the ten-day limit and the failed earlier remedy.

`direct-economy-pair-proposals-v2.json` preserves the accepted Global Farmer crop-rotation
example and the unsuccessful economy research. An authentic Destiny Steam teaser does not
contain the desired economy rules; the captured Diablo Loot Reborn note does not establish
the vendor rule in the separate 2.5 article. Neither is promoted to positive gold merely
because it passed publisher verification. Further direct vendor evidence is being checked.

Starbound's 18 January 2016 developer blog explicitly describes guaranteed progression
unlocks for Double Jump, Distortion Sphere and Dash. This is a closer mobility-access lead
than the earlier generic tech-course excerpt. Its pre-release timing must stay visible;
source capture and final selection remain pending. New World's January 2022 travel-cost
change is also under source verification. Research leads, production-accepted sources and
human-approved examples remain separate states. All proposed outcomes remain unknown.


## Replacement direct-mechanic packet v3 — proposed, not frozen

The rebuilt proposal contains ten positive problems across nine candidate games, five
controlled misleading-source cases and five vague inputs, plus twelve separate development
inputs (eight specific design cases, two technical defects and two vague cases). The compact
review is [direct-candidate-review-v2.md](../../data/cache/comparison/gameplay-evaluation-preparation/direct-candidate-review-v2.md),
SHA-256 `3aaeaff6c7207cc475b2c922fb8521db70299a16f227aa3c26d35fe309dad04e`.
The exact evidence packet is [gameplay-evaluation-packet-v3/review_packet.md](../../data/cache/comparison/gameplay-evaluation-packet-v3/review_packet.md),
SHA-256 `c6bce89da58a884c4631af984e7f631824b57d8ddf9060a06a3a32110c460f39`.
The proposed manifest hash is
`8f32051cdb35191769d5236e1b901a1c381ee8d3f7ff4d57d3ae5a0966f38a7c`.

The final proposals replace the indirect positive comparisons with Starbound mobility
progression, Time Recoil kill-triggered slow time, New World travel costs, Lords of the Fallen
weapon-restoration resources, Red Dead Online event economics, Global Farmer crop rotation,
two distinct Cyberpunk equipment/enemy scaling rules, Overwatch matchmaking and Din's Legacy
vendor stock. Temporal and contextual limitations are explicit. No successful local or
candidate outcome is asserted. New World's historical source retains its truncation flag;
its cited travel section is wholly inside the stored prefix and full response bytes remain.
Older Steam feed-item sources also include exact observed-page/locator proof copies.

Whole-pool review rejected Evolve as a required negative because its complete text contains
potentially relevant progression rules. The two affected pools now use the full Time Recoil
release, including its harder-mode replay and leaderboard context; it contains no character
XP or stat-cap rule. The BG3 cap control now selects the original explicit cap paragraph,
with old excerpt history retained. Two proposed development reviews duplicated evaluation
case families and were replaced with authentic camp-rest pacing and flask/stat-investment
reviews. Model-visible member spans contain only these selected mechanics. Historical
researcher exposure to the old proposals remains disclosed, as do reused articles and the
six eligible development inputs without source references. No independent-game or completely
unseen-case claim is made.

Assembly validated all 32 original SQLite payloads and local quotes, eleven complete
stored document/response pairs, 39 citation/context spans (30 distinct ranges), three identity
snapshots and six locator proof files. Source-policy v5 is pinned. The runner preflight
correctly refuses execution without the freeze and approvals. Assembly made zero network or
model calls; preceding manual source research is not unseeded retrieval acceptance. All human
approval flags remain false and the freeze time remains unset. C2-C4 and gameplay C7 remain
open. The user receives the compact proposal before any freezing step.

Independent Astra review of the stable v3 packet found no blocking integrity or claim-label issue. It recomputed all 32 production input fingerprints, checked 39 source spans, eleven documents, 25 document/response/identity byte-copy comparisons and six locator proofs against the exact API identities. All stable hashes matched. This engineering audit supplies no human semantic approval; no model or network calls occurred.


## Human approval and exact v3 freeze

On 2026-10-24 (America/Los_Angeles), the user explicitly approved: "I approve the revised
20 evaluation cases and 12 development inputs. Freeze the set and continue orchestrating
Plan 22." The additive `gameplay-evaluation-freeze-v3/approval_receipt.json` records the
exact text, thread identity and observation time; unavailable message ID/post time remain
null. This approval covers the corpus, reference evidence, groups, settings and rubric.
It does not invent confirmation of model-generated profiles or judgments of future cards.

The exact reviewed packet hashes were rechecked before freezing. Frozen evaluation manifest
SHA-256: `aa552068b6e80a8c933071a196ec6ac1c80da780e8d82ae1eeb1546ec9ad40bb`;
fixture: `64ec9fd51ff7ab308ce05a99c746e3e084f6e7313e9f302369498de8a704be00`;
development manifest: `0f0afd2999f9fb181828c70bccfb2166870599c4fbbe542f749d3766ec137b74`.
Canonical evaluation approval binding:
`4dc7559b7782cb781705f736870c1f56b37363a4dc5370cb38cf84f1dc158299`.
All 32 local scopes, sources, gold examples, groups, settings, rubric and exposure disclosures
remain unchanged. Prior proposal flags inside historical selected-case metadata are retained;
the new outer approval is authoritative for the reviewed corpus and reference evidence.

The existing model-free runner preflight passed with twenty prepared evaluation entries and
no errors. The twelve development inputs are frozen separately; the evaluation runner does
not execute them. Root verified the approval receipt and file hashes, then launched the single
current evaluation extraction attempt into `gameplay-evaluation-run-v3`. Discovery remains
gated on the exact human-confirmed profiles, and live positives still cannot receive gold
sources as seeds. C2-C4 and the current gameplay C7 remain unproven.


## Frozen v3 extraction completed; profile judgment pending

The single evaluation extraction completed all twenty rows with twenty model requests,
18,316 input tokens, 7,179 output tokens and zero source operations. Summed per-job elapsed
time is 95.363 seconds; this is not a live retrieval speed benchmark. Exports SHA-256 is
`ff1a3a702e3d2849237983d7d4b48c83eb4319f897a00ba8d5cdb3cb31755460`.
All 23 returned profiles and twenty attempt bindings were checked. Fifteen specific inputs
have an eligible suggested choice; four vague inputs have unclear/insufficient profiles,
and the remaining vague BG3 input has no profiles with reason insufficient_detail. No
clarification question is invented for that empty response. No human C2 score is assigned.

The compact profile review is
`gameplay-evaluation-run-v3/profile-review-v1/compact-profile-review-v2.md`, SHA-256
`465f709314fa129a44152a62ab7d5a69cb34b2a23171cc9c55f88fce5ac06eeb`.
It exposes two fidelity caveats: the Stardew interpretation uses yield/output language where
crop economic returns are intended, and the BG3 interpretation overlooks the source's stated
benefit of avoiding rapid gear obsolescence. Optional separate search-context clarifications
are unapproved suggestions and cannot retrospectively change extraction fidelity. Original
model outputs remain immutable. The user asked for an explanation of this review step;
that question is not profile confirmation. Discovery has not started.


## Human profile confirmation and one discovery attempt

The user confirmed: "Okay, use the recommended profiles with those two clarifications and
continue with discovery." The exact fifteen profile IDs and canonical hashes are bound in
`gameplay-evaluation-run-v3/human_selections.json`, SHA-256
`1594729c97a629a6c751629c6fe9c356243eba30940936ebae34b4b77ca7ea5d`.
The confirmation receipt preserves the exact reply and binds the previously reviewed compact
profile packet, extraction export and approved input freeze. The crop-return and equipment-
longevity clarifications are separate approved search context; original profiles are unchanged.
The five vague cases have no discovery selection. No human C2/card/outcome/recall score is
inferred from this selection alone.

All existing pre-discovery guards passed, including exact persisted extraction identity,
profile eligibility/hashes, confirmation times and operator search configuration. Root
verified the selected IDs and refinements and launched the single discovery phase into the
existing v3 attempt directory. Ten positives use unseeded live collection and acquisition
freeze before assessment; five misleading-source cases use their approved controlled pools.
No current C7 profile exists, and this confirmation does not authorize a fabricated C7 selection.

## Frozen v3 discovery completed: relevance target failed

The authorized discovery process exited successfully, but the result quality did not pass.
Final `gameplay-evaluation-run-v3/exports.json` SHA-256 is
`c713204ce8773e075bb65221be16284fbdbf4a6ca849ba4d85202d61a283ca3b`.
All fifteen selected inputs were attempted; the five vague inputs stayed unsearched.
The two approved clarifications remained separate search context.

The first two positive inputs each fetched five developer documents, assessed them, and
returned zero cards with partial coverage. Both filled the candidate limit after the first
long, prose-heavy query, without trying the other query forms. The other eight positives
failed with `search_failed`, zero fetched documents and zero assessment calls. Saved raw
search responses show Brave reporting `too many requests` on the first query of positive
03, followed by twenty-three responses reporting `Suspended: too many requests`. These
are collection failures, not evidence that comparable examples do not exist.

All five controlled inputs returned zero cards. Controls 01 and 05 reported `no_match`;
02–04 retained partial coverage and omitted-section diagnostics. This is an observed
abstention count, not a fabricated human semantic approval. No cards were displayed, so
the positive relevance requirement of at least eight successful problems cannot pass;
display precision is undefined, not 100 percent. Human profile and source judgments remain
unassigned. Existing source/attempt integrity checks remain separate from semantic scores.

Discovery consumed 47 source operations and seven model requests, with 31,735 input and
644 output tokens. Summed discovery stage time was 32.319 seconds. Combined with extraction,
the evaluation used 27 model requests, 50,051 input tokens and 7,823 output tokens; summed
stage time was 127.682 seconds, excluding human review and orchestration time. The twelve
development inputs were not executed by this runner. No dollar cost is inferred from tokens.

Original exports, acquisition snapshots, raw searches, model attempts and approved inputs
remain preserved. Offline diagnosis is addressing overly long queries, candidate allocation
and repeated calls during reported engine suspension. Any subsequent retrieval change
exposes this set to development; a later run must be labelled a regression check, never a
fresh held-out result. No acceptance threshold, source-authenticity rule or direct-mechanic
requirement is weakened by the failed run.

## Source-policy v6 regression stopped on a fresh rate limit

Prepared a separate exposed-set regression using the unchanged approved profiles and
clarifications. Its local check validated all twenty original inputs/extractions and all
fifteen confirmations, reconstructed the original extraction export byte for byte, and
pinned 131 provenance/code files. Original v3 manifests, approvals, exports and jobs were
not changed. The new receipt separates original extraction settings from source-policy v6
discovery settings; it does not invent human approval of a new held-out evaluation.

Root explicitly launched the initial two-case regression after the offline repair checks.
The first case made exactly one source request and received a fresh Brave `too many requests`
response, rather than a previously suspended response. It stopped with `search_rate_limited`,
zero fetched sources, zero model requests/tokens and 0.531 seconds elapsed. The other nine
positive cases remain unattempted. Existing controls/vague results are referenced unchanged,
not reassessed. The stop/cooldown behavior worked; query relevance and candidate-allocation
quality remain unverified live. No automatic retry was launched.

Artifacts: `gameplay-regression-v6/preparation-receipt.json`, file SHA-256
`5c35ca7e4ef8c944012c07356ac8f6ad8ce0d627d04f609da3f2fb2239c5d0d2`, canonical receipt
`b006b51f3b7f4235c079183608d5083897d3fd39b392de62fb6713bd6ea254f9`;
`assistant-failure-audit.json`, SHA-256
`0f3ab20c615e2d147b134d9576897f608df8082360032d415e28d2b4c2f9c4ec`.
The audit rechecked exact acquisition/response provenance, the one actual request, batch
stop, copied extraction jobs and unchanged original artifacts. This failed regression does
not replace the frozen evaluation or establish a semantic pass.
