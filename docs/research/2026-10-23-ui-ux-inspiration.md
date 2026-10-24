# UI/UX references for the Attributable Theme Tracker

Research date: October 23, 2026 (America/Los_Angeles).

User priorities: **theme dashboards and emerging-issue alerts**, with a **polished, visually expressive** direction.

This is a research record, not an implementation plan. It proposes no spec or product changes. Project context comes from [SPEC-001](../../PLANNING/specs/SPEC-001-attributable-theme-tracker.md), the planning registry, and the documented Unwrapped recap and dataset hub.

## Recommendation

Start with **unitQ for anomaly presentation, Dovetail for visual direction, Thematic for choosing which changes deserve attention, and Chattermill for the journey from overview to customer evidence**. Add Linear for compact navigation and Google Trends for a fast list-and-detail interaction.

My recommended combination is an expressive overview above a compact theme list, with an evidence drawer that preserves the selected time window. These are design judgments based on the public references below; they are not claims that one product implements this exact combination.

## Coverage and limits

Screened **26 products** across feedback intelligence, app-review analysis, feedback prioritization, analytics/monitoring, and evidence-oriented research. Used first-party product pages, documentation, changelogs, and public demonstrations. Visually inspected public material for Enterpret, unitQ, Dovetail, Thematic, Amplitude, Linear, Appbot, and Google Trends. Tested the unitQ anomaly-tour navigation and the Google Trends row-to-detail interaction.

The other products were screened through published descriptions and documentation, not authenticated hands-on testing. Marketing illustrations and curated tours can differ from the application. Appbot's linked screenshots include 2021–2022 assets: useful interaction references, not reliable evidence of its current styling. Availability below refers to the material inspected, not an exhaustive test of each product's access policy.

No accounts were created, forms submitted, paid services purchased, or private feedback uploaded. Enterpret's sign-in wall was confirmed; the user was asked whether further authenticated inspection was worthwhile.

## First references to inspect

| Priority | Reference | Best use | Public starting point |
|---|---|---|---|
| 1 | unitQ Monitor | Emerging-issue explanation and alert states | [Anomaly step of public tour](https://www.unitq.com/tours/unitq-monitor/#anomaly) |
| 2 | Dovetail | Expressive product visuals and chart-to-evidence framing | [AI Dashboards](https://dovetail.com/product/ai-dashboards/) |
| 3 | Thematic | Distinguishing rare rising themes from large changes | [Significant Changes, with screenshots](https://help.getthematic.com/article/116-significant-changes) |
| 4 | Chattermill | Progressive detail and useful alert pages | [Feedback page](https://docs.chattermill.com/en/articles/13886180-the-new-feedback-page), [Alerts](https://docs.chattermill.com/en/articles/9060128-using-alerts) |
| 5 | Enterpret | Chart overlays, filters, and anomaly investigation | [Quantify anomalies](https://helpcenter.enterpret.com/en/articles/8824926-anomalies-visualisations-on-quantify) |
| 6 | Amplitude AI Feedback | A readable insight list and persistent trend tracking | [Product screens/video](https://amplitude.com/ai-feedback), [Saved Trends documentation](https://amplitude.com/docs/amplitude-ai/ai-feedback#saved-trends) |
| 7 | Linear | Visual restraint, compact controls, chart drilldown | [Insights](https://linear.app/insights) |
| 8 | Google Trends | Scannable trend rows and contextual detail panel | [Trending now](https://trends.google.com/trending) |
| 9 | Appbot | Topic count/share/sentiment/sparkline in one row | [Topics walkthrough and screenshots](https://support.appbot.co/help-docs/how-to-use-topics/) |

### unitQ: explain the anomaly where it appears

The public tour's Anomaly step pairs a time series and a shaded normal range with a marked outlier, a short explanation, and OK / Warning / Critical / Recovery states. It combines relative change with concrete mention counts and affected-version context. This was visible without signing in. [Public tour](https://www.unitq.com/tours/unitq-monitor/#anomaly), [Monitor product page](https://www.unitq.com/products/unitq-monitor/).

**Borrow:** a short explanation beside the chart; restrained severity colors; time and source context in the alert. **Adapt:** our detector uses an EMA baseline and persistence guard. Show that actual baseline; a seasonal confidence band would need additional backend support. Treat the tour as a curated demonstration rather than an authenticated application session.

### Dovetail: make the overview feel designed

Its dashboard material connects sentiment and theme movement to customer feedback and cited follow-up questions. The inspected page uses a dark presentation, strong type hierarchy, substantial whitespace, and product scenes that place customer quotes beside metrics. [AI Dashboards](https://dovetail.com/product/ai-dashboards/).

**Borrow:** a distinctive overview, generous headline sizing, rounded insight surfaces, and an obvious bridge from a metric to its evidence. Keep dense analysis legible with calmer surfaces. Public screenshots were enough for this visual pass; the signed-in app was not inspected.

### Thematic: distinguish types of change

Its Significant Changes view distinguishes rare rising themes, changes in volume, and changes in average score. Its dashboard documentation also includes recently emerged rare themes and large changes in mentions. [Significant Changes](https://help.getthematic.com/article/116-significant-changes), [Dashboard widgets](https://help.getthematic.com/article/72-dashboards).

**Borrow:** distinguish a large established theme from a small theme becoming important. Show a theme's current size alongside its change. **Adapt:** a separate rare-theme lane would be an exploratory view, not a reason to bypass our minimum-count and persistence rules. Documentation screenshots are public; the portal dashboard requires an account according to its documentation.

### Chattermill: keep context through the investigation

The feedback page moves through Highlights, Observations, and Feedback while retaining filters. Its alert detail includes a historical graph, a summary, raw feedback, and contextual metadata; alerts can be marked Open or Reviewed. [Feedback page](https://docs.chattermill.com/en/articles/13886180-the-new-feedback-page), [Alerts](https://docs.chattermill.com/en/articles/9060128-using-alerts).

**Borrow:** carry dataset, date, and source selections from overview to quotes. Put the explanation and the underlying records in the same investigation. Reviewed is a useful future workflow idea, but it requires persisted user state and is not a current tracker capability. Public documentation was inspected; the application was not.

### Enterpret: combine trend magnitude and anomaly markers

Quantify documents anomaly dots overlaid on bar/trend views, record-level investigation, and adjustable sensitivity. Its dashboard page describes chart-to-feedback navigation. [Quantify anomalies](https://helpcenter.enterpret.com/en/articles/8824926-anomalies-visualisations-on-quantify), [Dashboards](https://www.enterpret.com/platform/dashboards-and-reporting).

**Borrow:** an anomaly marker on the same chart people already use, with a compact explanation and access to records. Keep mathematical sensitivity controls away from the main demo until they help a user make a decision. The [full dashboard](https://dashboard.enterpret.com/login) presented a login form. Public material supports this recommendation; authenticated behavior remains untested.

### Amplitude AI Feedback: separate discovery from continued tracking

The product page shows a compact insight list. Documentation describes New Insights and Saved Trends; saved rows include mentions, week-over-week change, and sparklines. Trend details link to original mentions. [Product page](https://amplitude.com/ai-feedback), [AI Feedback documentation](https://amplitude.com/docs/amplitude-ai/ai-feedback).

**Borrow:** a readable row with just enough quantitative context, plus a detail view for deeper reading. Persistent tracking is an appealing later feature; our existing stable theme IDs already support continuity without requiring a new watchlist. **Research correction:** Kraftful should not be counted as an independent contemporary competitor here: [Amplitude acquired it](https://amplitude.com/press/amplitude-acquires-kraftful).

### Linear and Google Trends: fast comparison without losing place

Linear's public Insights page demonstrates compact analytics controls, modular dashboards, and drilling from a data point into underlying issues. [Linear Insights](https://linear.app/insights).

Google Trends' live table puts volume, growth, start time, status, and a sparkline into comparable rows. Clicking a row opened a detail panel while keeping the list visible. [Trending now](https://trends.google.com/trending), [official interaction guide](https://support.google.com/trends/answer/3076011?hl=en).

**Borrow:** a clear selected row, a persistent list, and an adjacent investigation. Use growth and count together. These are interaction references; their metrics and domain meanings differ from customer feedback.

### Appbot: the closest compact topic-row reference

Topics combine sentiment, mention count, share of reviews, and a trendline. The documented drilldown highlights the text associated with a topic. [Topics walkthrough](https://support.appbot.co/help-docs/how-to-use-topics/).

**Borrow:** a topic table for comparing many themes and span highlighting in the evidence view. Modernize the visual treatment; the published screenshot assets are older. A highlighted topic match is a different claim from our mechanical citation checks.

## Complete landscape: 26 services

“Public” means this linked reference can be studied without an authenticated application session. It does not imply that the product itself is free or fully accessible. Recommendations in the third column are my design interpretations.

| # | Service and first-party reference | Specific inspiration | What was available in this pass |
|---|---|---|---|
| 1 | [Unwrap](https://www.unwrap.ai/) | Plain-language change headlines, source previews, proactive insight framing | Public app-review examples and feature pages; full app untested |
| 2 | [Enterpret](https://www.enterpret.com/platform/dashboards-and-reporting) | Scoped dashboards, anomaly overlays, feedback drilldown | Public docs; dashboard login confirmed |
| 3 | [Thematic](https://help.getthematic.com/article/116-significant-changes) | Rare rising themes, volume/score distinctions | Public screenshots; portal account documented |
| 4 | [Chattermill](https://docs.chattermill.com/en/articles/13886180-the-new-feedback-page) | Summary → observation → verbatim feedback, retained filters | Public docs and product imagery; app untested |
| 5 | [unitQ Monitor](https://www.unitq.com/tours/unitq-monitor/#anomaly) | Baseline explanation, severity, recovery | Public guided tour inspected |
| 6 | [SentiSum](https://help.sentisum.com/how-smart-alerting-works) | Alert configuration with live chart preview; current count, delta, source-ticket links | Public illustrated setup guide |
| 7 | [Dovetail](https://dovetail.com/product/ai-dashboards/) | Expressive hierarchy and metric-to-customer-evidence connection | Public screenshots inspected; app untested |
| 8 | [Amplitude AI Feedback](https://amplitude.com/docs/amplitude-ai/ai-feedback) | New insights, saved trends, compact mention rows | Public screens, videos, and documentation |
| 9 | [Zefi](https://www.zefi.ai/zefi-ai-identify-insights-with-dashboards-analytics) | Stakeholder-specific dashboard composition | Public product illustrations; live app untested |
| 10 | [Birdie](https://birdie.ai/platform) | Customer signals connected to prioritized opportunities | Public platform overview; live app untested |
| 11 | [Appbot](https://support.appbot.co/help-docs/how-to-use-topics/) | Topic count, share, sentiment, sparkline, highlighted text | Public walkthrough; some screenshot assets dated 2021–2022 |
| 12 | [AppFollow](https://support.appfollow.io/hc/en-us/articles/25629802953105-AI-Summary) | Summaries across review views; explanation of overlapping topic percentages | Public support documentation |
| 13 | [AppTweak](https://help.apptweak.com/en/articles/7183084-tags-in-app-reviews-manager) | Tag summaries and period-comparison indicators | Public walkthrough |
| 14 | [Appfigures](https://appfigures.com/products/app-review-monitoring) | Review filters and lightweight notification controls | Public product reference |
| 15 | [Productboard](https://support.productboard.com/hc/en-us/articles/4407361748499-Identify-trends-in-collected-feedback-on-the-Analytics-page) | Trend/rank modes, selectable entity rows, sidebar details | Public illustrated guide; analytics plan restrictions documented |
| 16 | [Canny](https://canny.io/features/autopilot) | Feedback intake, deduplication, and triage workflow | Public feature page and [feedback changelog](https://feedback.canny.io/changelog) |
| 17 | [UserVoice](https://uservoice.com/blog/feedback-insights-dashboard) | Attention-oriented dashboard sections and feedback status | Public screenshot article; app untested |
| 18 | [Savio](https://www.savio.io/) | Prioritization list, counts and contextual filtering | Public screenshots and an embedded demo link |
| 19 | [Linear](https://linear.app/insights) | Compact navigation, purposeful chart controls, modular layouts | Public product scenes inspected; app untested |
| 20 | [Sentry](https://blog.sentry.io/find-trending-problems-faster-with-escalating-issues/) | New/escalating issue triage and priority | Public walkthrough; app untested |
| 21 | [PostHog](https://posthog.com/docs/data/annotations) | Release and incident annotations on charts | Public illustrated documentation |
| 22 | [Mixpanel](https://mixpanel.com/blog/introducing-foundational-templates/) | Dashboard templates and consistent report composition | Public template article; demo account not used |
| 23 | [Google Trends](https://trends.google.com/trending) | Trend table, start time, status, detail panel | Live table and row-to-panel interaction inspected |
| 24 | [Exploding Topics](https://explodingtopics.com/) | Attractive trend cards with growth and absolute volume | Public trend listings; Pro features untested |
| 25 | [Elicit](https://elicit.com/solutions/literature-review) | Claim-to-supporting-quote inspection | Public screenshots; evidence interaction inferred from published material |
| 26 | [Marvin](https://help.heymarvin.com/en/articles/10702883-thematic-trend-and-emotion-analysis-in-analyze-notes) | Themes/subthemes with supporting sources and insight reports | Public research-analysis documentation |

Canny, Savio, and UserVoice are stronger references for prioritization and closing the loop than for anomaly detection. Elicit and Marvin matter mainly for evidence interactions. PostHog, Sentry, and Linear are adjacent references, not direct replacements for this project.

## Patterns that fit this project

| User question | Useful pattern | Reference | Tracker-specific adaptation |
|---|---|---|---|
| What changed? | One prominent change headline and compact supporting cards | Unwrap, Dovetail | Use the dataset's actual covered dates and computed values |
| Which theme matters? | Sortable rows with current share, count, change, and sparkline | Appbot, Amplitude | Keep counts and share distinct; label the chosen sort |
| Why was this flagged? | Observed line, baseline, highlighted flag, short explanation | unitQ, Enterpret | Show the deployed EMA and two-bucket persistence rule accurately |
| Is it small but worth watching? | A separate rare/rising discovery lane | Thematic | A future exploration view; official Emerging eligibility stays intact |
| What did customers actually say? | Detail drawer with highlighted quote and full source context | Chattermill, Appbot, Elicit | Preserve record ID, date, source link, verified span, and selected window |
| Did a release coincide with it? | Date annotation on the trend | PostHog | Use available app-version/patch metadata; coincidence is not causation |
| How do I compare themes quickly? | Persistent list beside selected detail | Google Trends, Linear | Preserve sorting, scroll position, and filters when closing a detail |
| Has someone handled this? | Reviewed or acknowledged state | Chattermill, Sentry | Later workflow feature requiring persisted state; separate from verification |

## Suggested visual direction

**A lively overview with a calm investigation view** is my strongest fit for the user's stated preference. A charcoal or deep-plum shell can give Unwrapped a recognizable identity; bright, well-spaced chart and evidence surfaces can keep the analysis readable. Use a small palette with separate roles for theme identity, trend direction, and verification. These are proposed choices, not extracted vendor design tokens.

An overview could contain one dominant change story, a few supporting metrics, and a compact theme table. Selecting a theme could reveal its trend, current share and denominator, a short summary, and the strongest source evidence in a drawer. This keeps the expressive recap compatible with detailed comparison.

For the existing Emerging view, make the baseline comparison prominent and show the underlying sample size. Distinguish **Emerging** (a change in prevalence), **Shifting** (a change in what the theme contains), and **citation verification**. Use words and icons alongside color so these meanings stay readable.

The verification treatment is especially important here. The spec records cases where citations pass but labels remain misleading. A badge should explain that the quotes and attribution passed the defined checks; it cannot imply that an interpretation, cause, or stitched note's meaning has been proven. Show PARTIAL, REJECTED, and withheld states with their reasons, as required by the existing contract.

Avoid importing metrics the dataset cannot support. Revenue-at-risk and account-level impact are useful enterprise examples, but this project uses public reviews. Counts, review share, dates, source, version, and available ratings are the relevant context.

## Access decisions

| Candidate | Extra value from a signed-in pass | Recommendation |
|---|---|---|
| Enterpret | Real hover/drilldown behavior, filter handling, keyboard flow | Highest priority if an account is readily available; user asked before proceeding |
| Dovetail | Theme-to-source transition and evidence-panel behavior | Worth a later pass if the chosen direction uses its visual approach |
| Chattermill | How filters survive movement among summaries, observations, and quotes | Useful second interaction pass; public documentation already explains the concept |
| Amplitude | Saved-trend creation and detailed feedback navigation | Useful if persistent monitoring becomes a design priority |
| Thematic | Exact theme expansion and comparison workflow | Screenshots are sufficient for the current information-architecture pass |

Only Enterpret's login form was opened. Other entries identify the value of a possible authenticated pass; no authenticated inspection is claimed. Public material is sufficient to choose a direction without booking a sales demo.

## Short viewing route

1. Open [unitQ's anomaly tour](https://www.unitq.com/tours/unitq-monitor/#anomaly): study how the chart and one-sentence explanation work together.
2. Open [Dovetail AI Dashboards](https://dovetail.com/product/ai-dashboards/): choose which hierarchy, spacing, and contrast feel right.
3. Open [Thematic Significant Changes](https://help.getthematic.com/article/116-significant-changes): examine how different changes are grouped.
4. Read [Chattermill's feedback-page guide](https://docs.chattermill.com/en/articles/13886180-the-new-feedback-page): follow overview → specific issue → actual quote.
5. Click a row in [Google Trends](https://trends.google.com/trending): assess whether this persistent-list/detail-panel pattern suits the tracker.

For the next design exercise, compare two concrete compositions using the same data: an expressive overview with a table underneath, and a list with a persistent evidence panel. This is a suggested comparison, not a registered implementation plan.
