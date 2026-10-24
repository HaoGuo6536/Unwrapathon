# User workflows and attached visual references

Verified against the current React source on October 23, 2026.

These diagrams describe current user actions and fallback states. The attached third-party images are design references, not screenshots of Unwrapathon. No implementation changes are proposed here.

Six user journeys plus an overview are available in the interactive map shown in the chat. Every node has at least one reference image and a source link. The images are embedded in that map so browsing it needs no vendor login or external image request.

## Scope

The map covers dataset selection, build/recovery, Unwrapped, topic/theme exploration, Emerging, and the shared normal/ransom/Lucky dip question box. Global navigation remains available between reading views. Topic search, dashboard filters, alert subscriptions, acknowledgement state, and account setup are not current app workflows.

GitNexus and ast-grep were unavailable in this checkout's environment (CLI resolution and helper doctor failed). Routes and actions were verified by reading the source files named under each step; no knowledge-graph freshness claim is made.

## All journeys

Current app · select a step to inspect its public visual references

```mermaid
flowchart TD
  overview_dataset["Choose a dataset"]
  overview_build["Add a game or app"]
  overview_recap["Read Unwrapped"]
  overview_topics["Explore Topics"]
  overview_emerging["Investigate Emerging"]
  overview_proof["Inspect the evidence"]
  overview_ask["Ask the evidence"]
  overview_dataset -.->|"new product"| overview_build
  overview_build -->|"open result"| overview_dataset
  overview_dataset -->|"landing"| overview_recap
  overview_dataset -->|"tab"| overview_topics
  overview_dataset -->|"tab"| overview_emerging
  overview_recap --> overview_proof
  overview_topics --> overview_proof
  overview_emerging --> overview_proof
  overview_recap --> overview_ask
  overview_emerging --> overview_ask
  overview_topics -->|"shared question box"| overview_ask
  overview_ask -->|"inspect support"| overview_proof
```

### Choose a dataset

Open an existing dataset from the picker. The URL, last used dataset, or hub default can choose it initially.

Design cue: Use a recognizable source and product identity in the global picker.

Implementation: [DatasetPicker.tsx](../../../web/src/components/DatasetPicker.tsx).

[Amplitude: Feedback source and insight list](https://amplitude.com/ai-feedback)

![Amplitude: Feedback source and insight list](images/amplitude-insights.jpg)

### Add a game or app

In hub mode, choose Steam or Google Play, find a product, set options, and explicitly start a build.

Design cue: Use a focused setup flow with a clear final Build action.

Implementation: [Build.tsx](../../../web/src/pages/Build.tsx).

[SentiSum: A focused setup step](https://help.sentisum.com/how-smart-alerting-works)

![SentiSum: A focused setup step](images/sentisum-config.jpg)

An analogy for build configuration only; our app does not currently expose alert setup or sensitivity settings.

[Amplitude: Feedback source and insight list](https://amplitude.com/ai-feedback)

![Amplitude: Feedback source and insight list](images/amplitude-insights.jpg)

### Read Unwrapped

The default landing view is a recap deck. Navigate cards, inspect numbers and quotes, or open the linked topic evidence.

Design cue: Give the overview expressive hierarchy while keeping its source evidence close.

Implementation: [Unwrapped.tsx](../../../web/src/pages/Unwrapped.tsx).

[Dovetail: Executive dashboard composition](https://dovetail.com/product/ai-dashboards/)

![Dovetail: Executive dashboard composition](images/dovetail-report.jpg)

[Dovetail: Metrics with customer evidence](https://dovetail.com/product/ai-dashboards/)

![Dovetail: Metrics with customer evidence](images/dovetail-overview.jpg)

### Explore Topics

Read topic cards, expand their member themes, and open a theme to inspect child themes and evidence.

Design cue: Make themes easy to compare before expanding their evidence.

Implementation: [TopicCard.tsx](../../../web/src/components/TopicCard.tsx).

[Appbot: Compare topic count, share, and trend](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Compare topic count, share, and trend](images/appbot-topics.jpg)

Published screenshot asset dated 2022; use the interaction pattern, not its age as evidence of current styling.

[Amplitude: Feedback source and insight list](https://amplitude.com/ai-feedback)

![Amplitude: Feedback source and insight list](images/amplitude-insights.jpg)

### Investigate Emerging

Read themes ranked by emergence score, inspect the multiple of baseline, and open the theme for more detail.

Design cue: Show the size of a theme and its change together.

Implementation: [Emerging.tsx](../../../web/src/pages/Emerging.tsx).

[Thematic: Different kinds of theme changes](https://help.getthematic.com/article/116-significant-changes)

![Thematic: Different kinds of theme changes](images/thematic-changes.jpg)

[SentiSum: Preview the series being monitored](https://help.sentisum.com/how-smart-alerting-works)

![SentiSum: Preview the series being monitored](images/sentisum-settings.jpg)

This is a published alert-preview chart. Our app uses its own EMA baseline and does not expose alert settings.

### Inspect the evidence

Show the original record inline or follow a source link. Recap notes and ransom fragments also link to an Original review page.

Design cue: Make exact supporting text and its full context available in one place.

Implementation: [QuoteList.tsx](../../../web/src/components/QuoteList.tsx).

[Appbot: Highlight the supporting review text](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Highlight the supporting review text](images/appbot-quotes.jpg)

Published screenshot asset dated 2021. Topic highlighting is not equivalent to our citation verifier.

[Elicit: Supporting quote and rationale](https://elicit.com/solutions/literature-review)

![Elicit: Supporting quote and rationale](images/elicit-evidence.jpg)

### Ask the evidence

From every reading view, ask a normal question, request a ransom note, or use Lucky dip. Inspect the checked output and related evidence.

Design cue: Keep the question, answer, and supporting quotes connected.

Implementation: [AskBox.tsx](../../../web/src/components/AskBox.tsx).

[Amplitude: Ask questions about feedback](https://amplitude.com/ai-feedback)

![Amplitude: Ask questions about feedback](images/amplitude-chat.jpg)

[Elicit: Supporting quote and rationale](https://elicit.com/solutions/literature-review)

![Elicit: Supporting quote and rationale](images/elicit-evidence.jpg)

## Choose a dataset

Switching dataset opens Unwrapped and clears the previous dataset’s local answer state

```mermaid
flowchart TD
  dataset_open["Open the app"]
  dataset_pick["Choose built dataset"]
  dataset_empty["No valid dataset"]
  dataset_add["Add a game or app"]
  dataset_recap["Open Unwrapped"]
  dataset_topics["Topics fallback"]
  dataset_open -->|"valid choice"| dataset_pick
  dataset_open -.->|"missing / unknown"| dataset_empty
  dataset_empty -->|"choose another"| dataset_pick
  dataset_empty -.->|"none built"| dataset_add
  dataset_pick --> dataset_recap
  dataset_recap -.->|"recap unavailable"| dataset_topics
```

### Open the app

The hub chooses a valid dataset from the URL, last used selection, or configured default.

Design cue: Make the active dataset and its coverage visible in the shell.

Implementation: [hub.ts](../../../web/src/api/hub.ts).

[Dovetail: Executive dashboard composition](https://dovetail.com/product/ai-dashboards/)

![Dovetail: Executive dashboard composition](images/dovetail-report.jpg)

### Choose built dataset

Use the global dataset picker. Entries identify the product, source, and record count.

Design cue: Use source identity and a small amount of quantitative context.

Implementation: [DatasetPicker.tsx](../../../web/src/components/DatasetPicker.tsx).

[Amplitude: Feedback source and insight list](https://amplitude.com/ai-feedback)

![Amplitude: Feedback source and insight list](images/amplitude-insights.jpg)

### No valid dataset

Unknown or missing datasets show an explanation and ask the user to choose. An empty hub invites adding a game or app.

Design cue: Keep recovery near the source-selection control; avoid an empty dashboard with no next step.

Implementation: [Shell.tsx](../../../web/src/pages/Shell.tsx).

[Amplitude: Feedback source and insight list](https://amplitude.com/ai-feedback)

![Amplitude: Feedback source and insight list](images/amplitude-insights.jpg)

### Add a game or app

Open the build page from the picker when the desired product has no built dataset.

Design cue: Collect the source and scope in a focused setup form.

Implementation: [DatasetPicker.tsx](../../../web/src/components/DatasetPicker.tsx).

[SentiSum: A focused setup step](https://help.sentisum.com/how-smart-alerting-works)

![SentiSum: A focused setup step](images/sentisum-config.jpg)

An analogy for build configuration only; our app does not currently expose alert setup or sensitivity settings.

### Open Unwrapped

A dataset switch navigates to its Unwrapped view and discards the previous dataset’s answers, deck position, and record caches.

Design cue: Make a dataset switch visibly change the overview and its time coverage.

Implementation: [hub.ts](../../../web/src/api/hub.ts).

[Dovetail: Executive dashboard composition](https://dovetail.com/product/ai-dashboards/)

![Dovetail: Executive dashboard composition](images/dovetail-report.jpg)

[Dovetail: Metrics with customer evidence](https://dovetail.com/product/ai-dashboards/)

![Dovetail: Metrics with customer evidence](images/dovetail-overview.jpg)

### Topics fallback

If the recap is absent or stale, the UI opens Topics and displays the fallback reason.

Design cue: Keep the useful next view available when the recap cannot be served.

Implementation: [Unwrapped.tsx](../../../web/src/pages/Unwrapped.tsx).

[Appbot: Compare topic count, share, and trend](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Compare topic count, share, and trend](images/appbot-topics.jpg)

Published screenshot asset dated 2022; use the interaction pattern, not its age as evidence of current styling.

## Build a dataset

Hub mode only · building starts when the user presses Build

```mermaid
flowchart TD
  build_find["Find game or app"]
  build_select["Select a product"]
  build_existing["Open built dataset"]
  build_options["Set scope · Build"]
  build_progress["Watch build stages"]
  build_recover["Stopped · recover"]
  build_done["Open completed build"]
  build_find --> build_select
  build_select -.->|"already built"| build_existing
  build_select -->|"new / rebuild"| build_options
  build_options --> build_progress
  build_progress -.->|"stopped / failed"| build_recover
  build_recover -->|"Resume"| build_progress
  build_progress -->|"complete"| build_done
```

### Find game or app

Choose Steam or Google Play. Search by name, or paste a store link or ID. When name search is disabled, links and IDs remain available.

Design cue: Make source choice obvious and offer a direct identifier path.

Implementation: [Build.tsx](../../../web/src/pages/Build.tsx).

[Amplitude: Feedback source and insight list](https://amplitude.com/ai-feedback)

![Amplitude: Feedback source and insight list](images/amplitude-insights.jpg)

[SentiSum: A focused setup step](https://help.sentisum.com/how-smart-alerting-works)

![SentiSum: A focused setup step](images/sentisum-config.jpg)

An analogy for build configuration only; our app does not currently expose alert setup or sensitivity settings.

### Select a product

Choose a search result. Built products offer Open. Protected datasets cannot be rebuilt.

Design cue: Show identity and state beside each result before asking for a commitment.

Implementation: [Build.tsx](../../../web/src/pages/Build.tsx).

[Amplitude: Feedback source and insight list](https://amplitude.com/ai-feedback)

![Amplitude: Feedback source and insight list](images/amplitude-insights.jpg)

### Open built dataset

Use Open for a finished dataset. Eligible existing datasets can instead be rebuilt; an unfinished earlier build can resume from cached answers.

Design cue: Distinguish opening a finished result from starting work again.

Implementation: [Build.tsx](../../../web/src/pages/Build.tsx).

[Amplitude: Feedback source and insight list](https://amplitude.com/ai-feedback)

![Amplitude: Feedback source and insight list](images/amplitude-insights.jpg)

[Dovetail: Executive dashboard composition](https://dovetail.com/product/ai-dashboards/)

![Dovetail: Executive dashboard composition](images/dovetail-report.jpg)

### Set scope · Build

Set days, review limit, language and country where applicable, cached-only mode, and note rehearsal. Press Build explicitly.

Design cue: Group scope and limits clearly before the main action.

Implementation: [Build.tsx](../../../web/src/pages/Build.tsx).

[SentiSum: A focused setup step](https://help.sentisum.com/how-smart-alerting-works)

![SentiSum: A focused setup step](images/sentisum-config.jpg)

An analogy for build configuration only; our app does not currently expose alert setup or sensitivity settings.

### Watch build stages

Follow named stages, elapsed time, answer usage, record count, and optional recent logs. The user can cancel an active job.

Design cue: Use named progress states with counts and one clear next action. These references are layout analogies, not build-progress screenshots.

Implementation: [BuildProgress.tsx](../../../web/src/components/BuildProgress.tsx).

[Linear: Project status and context](https://linear.app/docs/projects)

![Linear: Project status and context](images/linear-progress.jpg)

A project-status layout analogy, not a screenshot of a feedback-import job.

[Amplitude: Feedback source and insight list](https://amplitude.com/ai-feedback)

![Amplitude: Feedback source and insight list](images/amplitude-insights.jpg)

### Stopped · recover

Failed, quota-stopped, capped, cancelled, or interrupted builds retain a reason and a Resume action. A progress-request error offers Retry progress.

Design cue: Put the explanation beside the recovery action. This is an explanation-layout analogy.

Implementation: [BuildProgress.tsx](../../../web/src/components/BuildProgress.tsx).

[Linear: Project status and context](https://linear.app/docs/projects)

![Linear: Project status and context](images/linear-progress.jpg)

A project-status layout analogy, not a screenshot of a feedback-import job.

[Elicit: Supporting quote and rationale](https://elicit.com/solutions/literature-review)

![Elicit: Supporting quote and rationale](images/elicit-evidence.jpg)

### Open completed build

The completed job reports record/theme/topic counts and verdicts. Open switches to that dataset’s Unwrapped view.

Design cue: Make the transition from processing to a useful result explicit.

Implementation: [BuildProgress.tsx](../../../web/src/components/BuildProgress.tsx).

[Dovetail: Executive dashboard composition](https://dovetail.com/product/ai-dashboards/)

![Dovetail: Executive dashboard composition](images/dovetail-report.jpg)

[Amplitude: Feedback source and insight list](https://amplitude.com/ai-feedback)

![Amplitude: Feedback source and insight list](images/amplitude-insights.jpg)

## Read Unwrapped

Recap cards keep their actual date window, attribution, and withholding reasons

```mermaid
flowchart TD
  recap_landing["Open Unwrapped"]
  recap_cards["Browse story cards"]
  recap_unavailable["Open Topics instead"]
  recap_explain["Read metric + quotes"]
  recap_withheld["Withheld / partial"]
  recap_topic["See topic evidence"]
  recap_landing --> recap_cards
  recap_landing -.->|"not available"| recap_unavailable
  recap_cards --> recap_explain
  recap_cards -.->|"insufficient / failed"| recap_withheld
  recap_explain -->|"See the evidence"| recap_topic
```

### Open Unwrapped

Read the product’s recap for the actual available time window.

Design cue: Lead with a clear, expressive overview and explicit coverage.

Implementation: [Unwrapped.tsx](../../../web/src/pages/Unwrapped.tsx).

[Dovetail: Executive dashboard composition](https://dovetail.com/product/ai-dashboards/)

![Dovetail: Executive dashboard composition](images/dovetail-report.jpg)

### Browse story cards

Move with Back/Next, arrow keys, swipe, or the card chooser. Cards do not autoplay.

Design cue: Give each story a clear hierarchy and keep its evidence visible.

Implementation: [UnwrappedDeck.tsx](../../../web/src/components/UnwrappedDeck.tsx).

[Dovetail: Metrics with customer evidence](https://dovetail.com/product/ai-dashboards/)

![Dovetail: Metrics with customer evidence](images/dovetail-overview.jpg)

[Dovetail: Executive dashboard composition](https://dovetail.com/product/ai-dashboards/)

![Dovetail: Executive dashboard composition](images/dovetail-report.jpg)

### Open Topics instead

An unavailable or stale recap sends the user to Topics with the fallback recorded visibly.

Design cue: Offer a useful alternate view when the recap is unavailable.

Implementation: [Unwrapped.tsx](../../../web/src/pages/Unwrapped.tsx).

[Appbot: Compare topic count, share, and trend](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Compare topic count, share, and trend](images/appbot-topics.jpg)

Published screenshot asset dated 2022; use the interaction pattern, not its age as evidence of current styling.

### Read metric + quotes

Inspect the card’s headline number, supporting quotes, verdict, and How this was computed disclosure.

Design cue: Connect a strong headline with inspectable support.

Implementation: [UnwrappedCard.tsx](../../../web/src/components/UnwrappedCard.tsx).

[Dovetail: Metrics with customer evidence](https://dovetail.com/product/ai-dashboards/)

![Dovetail: Metrics with customer evidence](images/dovetail-overview.jpg)

[Elicit: Supporting quote and rationale](https://elicit.com/solutions/literature-review)

![Elicit: Supporting quote and rationale](images/elicit-evidence.jpg)

### Withheld / partial

A withheld card shows why it could not be produced. Partial and rejected verification states stay visible; failed quotes have reasons.

Design cue: Place the reason where the claim would otherwise appear. The pictured reference is an evidence-explanation pattern.

Implementation: [UnwrappedCard.tsx](../../../web/src/components/UnwrappedCard.tsx).

[Elicit: Supporting quote and rationale](https://elicit.com/solutions/literature-review)

![Elicit: Supporting quote and rationale](images/elicit-evidence.jpg)

### See topic evidence

Follow the card’s evidence link to the relevant topic or theme. The note card’s fragments can open an Original review page.

Design cue: Keep a direct path from the headline into the supporting records.

Implementation: [UnwrappedCard.tsx](../../../web/src/components/UnwrappedCard.tsx).

[Thematic: Different kinds of theme changes](https://help.getthematic.com/article/116-significant-changes)

![Thematic: Different kinds of theme changes](images/thematic-changes.jpg)

[Appbot: Highlight the supporting review text](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Highlight the supporting review text](images/appbot-quotes.jpg)

Published screenshot asset dated 2021. Topic highlighting is not equivalent to our citation verifier.

## Explore Topics

Topic cards expand into member themes; the current app does not have topic search or a filter toolbar

```mermaid
flowchart TD
  topics_list["Read Topics"]
  topics_themes["Expand member themes"]
  topics_fallback["Theme list fallback"]
  topics_detail["Open a theme"]
  topics_quote["Check quote + verdict"]
  topics_record["Show record / source"]
  topics_list --> topics_themes
  topics_list -.->|"topics unavailable"| topics_fallback
  topics_fallback --> topics_detail
  topics_themes --> topics_detail
  topics_detail --> topics_quote
  topics_quote --> topics_record
```

### Read Topics

Browse the server-ordered topic cards with summary, count, chart, verification, and quotes.

Design cue: Use aligned summary metrics to make comparisons faster.

Implementation: [TopicList.tsx](../../../web/src/components/TopicList.tsx).

[Appbot: Compare topic count, share, and trend](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Compare topic count, share, and trend](images/appbot-topics.jpg)

Published screenshot asset dated 2022; use the interaction pattern, not its age as evidence of current styling.

[Amplitude: Feedback source and insight list](https://amplitude.com/ai-feedback)

![Amplitude: Feedback source and insight list](images/amplitude-insights.jpg)

### Expand member themes

Open the topic’s disclosure to load and read its member-theme cards.

Design cue: Provide progressive detail without losing the broader topic context.

Implementation: [TopicCard.tsx](../../../web/src/components/TopicCard.tsx).

[Thematic: Different kinds of theme changes](https://help.getthematic.com/article/116-significant-changes)

![Thematic: Different kinds of theme changes](images/thematic-changes.jpg)

[Appbot: Compare topic count, share, and trend](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Compare topic count, share, and trend](images/appbot-topics.jpg)

Published screenshot asset dated 2022; use the interaction pattern, not its age as evidence of current styling.

### Theme list fallback

If grouped topics are unavailable, show themes in readout order and state the fallback.

Design cue: Keep the base information usable when grouping is absent.

Implementation: [Themes.tsx](../../../web/src/pages/Themes.tsx).

[Appbot: Compare topic count, share, and trend](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Compare topic count, share, and trend](images/appbot-topics.jpg)

Published screenshot asset dated 2022; use the interaction pattern, not its age as evidence of current styling.

### Open a theme

Inspect the full theme card, parent link, child themes, and any exploratory Why Shifting section.

Design cue: Keep the selected theme, trend, and supporting comments together.

Implementation: [ThemeDetail.tsx](../../../web/src/pages/ThemeDetail.tsx).

[Thematic: Different kinds of theme changes](https://help.getthematic.com/article/116-significant-changes)

![Thematic: Different kinds of theme changes](images/thematic-changes.jpg)

[Appbot: Highlight the supporting review text](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Highlight the supporting review text](images/appbot-quotes.jpg)

Published screenshot asset dated 2021. Topic highlighting is not equivalent to our citation verifier.

### Check quote + verdict

Read passing and failed citations, their verification reasons, and the heuristic trust disclosure where available.

Design cue: Visually separate the claim, exact quote, and explanation of its status.

Implementation: [InsightCard.tsx](../../../web/src/components/InsightCard.tsx).

[Elicit: Supporting quote and rationale](https://elicit.com/solutions/literature-review)

![Elicit: Supporting quote and rationale](images/elicit-evidence.jpg)

[Appbot: Highlight the supporting review text](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Highlight the supporting review text](images/appbot-quotes.jpg)

Published screenshot asset dated 2021. Topic highlighting is not equivalent to our citation verifier.

### Show record / source

Show the full original record inline, including ID, date and source type, or open a safe external source link. Record-load failures offer Retry record.

Design cue: Reveal the quote in its full context and keep source access obvious.

Implementation: [QuoteList.tsx](../../../web/src/components/QuoteList.tsx).

[Appbot: Highlight the supporting review text](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Highlight the supporting review text](images/appbot-quotes.jpg)

Published screenshot asset dated 2021. Topic highlighting is not equivalent to our citation verifier.

[Elicit: Supporting quote and rationale](https://elicit.com/solutions/literature-review)

![Elicit: Supporting quote and rationale](images/elicit-evidence.jpg)

## Investigate Emerging

Emerging is a read-only investigation view; notification subscriptions and alert configuration are not current app workflows

```mermaid
flowchart TD
  emerging_open["Open Emerging"]
  emerging_cards["Inspect rising themes"]
  emerging_empty["No theme qualifies"]
  emerging_baseline["Read share vs baseline"]
  emerging_detail["Open theme details"]
  emerging_proof["Inspect original reviews"]
  emerging_open --> emerging_cards
  emerging_open -.->|"no qualifying themes"| emerging_empty
  emerging_cards --> emerging_baseline
  emerging_baseline --> emerging_detail
  emerging_detail --> emerging_proof
```

### Open Emerging

Read themes ordered by emergence score rather than total size.

Design cue: Make newly changing themes easy to find separately from large established ones.

Implementation: [Emerging.tsx](../../../web/src/pages/Emerging.tsx).

[Thematic: Different kinds of theme changes](https://help.getthematic.com/article/116-significant-changes)

![Thematic: Different kinds of theme changes](images/thematic-changes.jpg)

### Inspect rising themes

Read the theme cards and their Emerging multiple of baseline.

Design cue: Keep absolute count or share beside relative growth.

Implementation: [InsightCard.tsx](../../../web/src/components/InsightCard.tsx).

[Thematic: Different kinds of theme changes](https://help.getthematic.com/article/116-significant-changes)

![Thematic: Different kinds of theme changes](images/thematic-changes.jpg)

[Appbot: Compare topic count, share, and trend](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Compare topic count, share, and trend](images/appbot-topics.jpg)

Published screenshot asset dated 2022; use the interaction pattern, not its age as evidence of current styling.

### No theme qualifies

The view states No theme met the Emerging rule when the result list is empty.

Design cue: Treat no significant change as a valid result, with a clear empty-state explanation.

Implementation: [Emerging.tsx](../../../web/src/pages/Emerging.tsx).

[Thematic: Different kinds of theme changes](https://help.getthematic.com/article/116-significant-changes)

![Thematic: Different kinds of theme changes](images/thematic-changes.jpg)

### Read share vs baseline

Compare observed review share with smoothed EMA share. The Emerging badge reflects the deployed rule: at least 2× the prior baseline and at least five records in two consecutive buckets.

Design cue: Show the comparison series clearly; preserve our actual EMA semantics rather than a vendor’s confidence band.

Implementation: [InsightCard.tsx](../../../web/src/components/InsightCard.tsx).

[SentiSum: Preview the series being monitored](https://help.sentisum.com/how-smart-alerting-works)

![SentiSum: Preview the series being monitored](images/sentisum-settings.jpg)

This is a published alert-preview chart. Our app uses its own EMA baseline and does not expose alert settings.

[Thematic: Different kinds of theme changes](https://help.getthematic.com/article/116-significant-changes)

![Thematic: Different kinds of theme changes](images/thematic-changes.jpg)

### Open theme details

Inspect child themes, supporting quotes, and Why Shifting when present. Shifting is an exploratory semantic signal, separate from an Emerging prevalence increase.

Design cue: Keep the change explanation and feedback evidence within the same investigation.

Implementation: [ThemeDetail.tsx](../../../web/src/pages/ThemeDetail.tsx).

[Thematic: Different kinds of theme changes](https://help.getthematic.com/article/116-significant-changes)

![Thematic: Different kinds of theme changes](images/thematic-changes.jpg)

[Appbot: Highlight the supporting review text](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Highlight the supporting review text](images/appbot-quotes.jpg)

Published screenshot asset dated 2021. Topic highlighting is not equivalent to our citation verifier.

### Inspect original reviews

Read citation checks, show records, and follow source links. Citation verification does not establish that a change is important or causal.

Design cue: Make the distinction between evidence attribution and interpretation explicit.

Implementation: [QuoteList.tsx](../../../web/src/components/QuoteList.tsx).

[Appbot: Highlight the supporting review text](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Highlight the supporting review text](images/appbot-quotes.jpg)

Published screenshot asset dated 2021. Topic highlighting is not equivalent to our citation verifier.

[Elicit: Supporting quote and rationale](https://elicit.com/solutions/literature-review)

![Elicit: Supporting quote and rationale](images/elicit-evidence.jpg)

## Ask the evidence

Shared question box on reading views · normal answer, ransom note, or model-free Lucky dip

```mermaid
flowchart TD
  ask_style["Choose answer style"]
  ask_question["Ask a question"]
  ask_normal["Read normal answer"]
  ask_note["Read fragment note"]
  ask_fallback["No answer · recover"]
  ask_inspect["Inspect supporting review"]
  ask_related["Explore related themes"]
  ask_style --> ask_question
  ask_question -->|"normal"| ask_normal
  ask_question -->|"ransom / Lucky dip"| ask_note
  ask_normal --> ask_inspect
  ask_note -->|"click fragment"| ask_inspect
  ask_note -.->|"empty / failed / offline"| ask_fallback
  ask_normal -.->|"unavailable"| ask_fallback
  ask_inspect --> ask_related
  ask_fallback -.->|"nearest topics"| ask_related
```

### Choose answer style

Choose Answer normally or Ransom note. Lucky dip is a separate action that assembles fragments without a model.

Design cue: Use a clear mode choice while preserving the question’s context.

Implementation: [AskBox.tsx](../../../web/src/components/AskBox.tsx).

[Amplitude: Ask questions about feedback](https://amplitude.com/ai-feedback)

![Amplitude: Ask questions about feedback](images/amplitude-chat.jpg)

[Appbot: Highlight the supporting review text](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Highlight the supporting review text](images/appbot-quotes.jpg)

Published screenshot asset dated 2021. Topic highlighting is not equivalent to our citation verifier.

### Ask a question

Enter a question up to 500 characters. Questions can name a time window. Submit and wait for the evidence checks.

Design cue: Keep the prompt and current dataset context visible while waiting.

Implementation: [AskBox.tsx](../../../web/src/components/AskBox.tsx).

[Amplitude: Ask questions about feedback](https://amplitude.com/ai-feedback)

![Amplitude: Ask questions about feedback](images/amplitude-chat.jpg)

### Read normal answer

Normal answers use passing citations, then render as a checked insight card with related themes.

Design cue: Link each generated statement to its exact supporting text.

Implementation: [AskBox.tsx](../../../web/src/components/AskBox.tsx).

[Elicit: Supporting quote and rationale](https://elicit.com/solutions/literature-review)

![Elicit: Supporting quote and rationale](images/elicit-evidence.jpg)

[Dovetail: Metrics with customer evidence](https://dovetail.com/product/ai-dashboards/)

![Dovetail: Metrics with customer evidence](images/dovetail-overview.jpg)

### Read fragment note

Ransom notes use verified themes’ member spans. Lucky dip is model-free. Failed fragments are listed separately; attribution does not verify the stitched meaning.

Design cue: Borrow attribution and source inspection; the references do not provide a direct visual analogue for ransom-note tiles.

Implementation: [RansomNote.tsx](../../../web/src/components/RansomNote.tsx).

[Appbot: Highlight the supporting review text](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Highlight the supporting review text](images/appbot-quotes.jpg)

Published screenshot asset dated 2021. Topic highlighting is not equivalent to our citation verifier.

[Elicit: Supporting quote and rationale](https://elicit.com/solutions/literature-review)

![Elicit: Supporting quote and rationale](images/elicit-evidence.jpg)

### No answer · recover

No fragments yields a plain fallback and nearest topics. Offline uncached live questions show an error and suggest a rehearsed question; partial/rejected checks remain visible.

Design cue: Explain the limit and offer a relevant next step without inventing an answer.

Implementation: [RansomNote.tsx](../../../web/src/components/RansomNote.tsx).

[Elicit: Supporting quote and rationale](https://elicit.com/solutions/literature-review)

![Elicit: Supporting quote and rationale](images/elicit-evidence.jpg)

### Inspect supporting review

For normal answers, Show record reveals the original inline. Clicking a ransom fragment opens Original review with a Back link.

Design cue: Make supporting text inspectable without losing the question.

Implementation: [EvidenceDetail.tsx](../../../web/src/pages/EvidenceDetail.tsx).

[Appbot: Highlight the supporting review text](https://support.appbot.co/help-docs/how-to-use-topics/)

![Appbot: Highlight the supporting review text](images/appbot-quotes.jpg)

Published screenshot asset dated 2021. Topic highlighting is not equivalent to our citation verifier.

[Elicit: Supporting quote and rationale](https://elicit.com/solutions/literature-review)

![Elicit: Supporting quote and rationale](images/elicit-evidence.jpg)

### Explore related themes

Follow related theme or topic links to continue the investigation in the main evidence views.

Design cue: Give the answer a clear path back into browsable feedback.

Implementation: [RansomNote.tsx](../../../web/src/components/RansomNote.tsx).

[Thematic: Different kinds of theme changes](https://help.getthematic.com/article/116-significant-changes)

![Thematic: Different kinds of theme changes](images/thematic-changes.jpg)

[Amplitude: Feedback source and insight list](https://amplitude.com/ai-feedback)

![Amplitude: Feedback source and insight list](images/amplitude-insights.jpg)

## Public image provenance

Images are resized copies of public vendor-published product illustrations or documentation screenshots. Source pages, original image URLs, retrieval date, original SHA-256, and resized dimensions are recorded in [reference-manifest.json](reference-manifest.json). The reference assets are used for this private design study; no account access is needed.

## Verification

The graph validates every node, edge, implementation-source path, and reference attachment during assembly. The executable script passed a JavaScript syntax check, and all 11 embedded image payloads matched their local reference assets. In the browser, all 45 step selections across the overview and six journeys updated their detail and reference image. The layout was visually checked at 736 px and 320 px; the narrow view stacks the steps. These are checks of the research map, not end-to-end tests of the application.
