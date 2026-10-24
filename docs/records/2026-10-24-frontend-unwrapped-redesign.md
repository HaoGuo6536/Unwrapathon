# Frontend redesign: the "Unwrapped" world

- **Date:** 2026-10-23 to 2026-10-24
- **Plan:** none. A direct request in a Claude Code session, run through the impeccable design
  skill. The spec changes it implies are amended in [SPEC-001](../../PLANNING/specs/SPEC-001-attributable-theme-tracker.md)
  (§1.1, S9, S10; history row 2026-10-24).
- **Run by:** Claude, at the session user's request. Not yet reviewed by the owner (Hao Guo).
- **Scope:** every screen of the React UI in `web/`. No endpoint, pipeline stage or verifier rule
  changed.

## The request

The old UI was hard to read, had too many rounded corners, used hard-to-read type and showed
too much information. The user asked for a full redesign in the style of Spotify Wrapped, a
special animation for each analysis, three.js where it helps, no blur anywhere (performance), a
port of the Hedron³ site's "scroll flight" divider with an Unwrap-flavoured 3D mark, and the
font choices (not sizes) of the hedron3.com homepage.

## Decisions the user made

| Question | Answer |
|---|---|
| Who the UI is for | Hackathon judges watching an owner-driven 3-minute demo on a laptop or projector |
| What to do with secondary detail | **Remove it, not hide it**: verifier explanations, trust formulas, model confidence, card computations, model and footer metadata, failure glosses |
| Which 3D mark | An original Unwrapathon mark that nods to Unwrap's speech-bubble logo without copying it |
| Type | hedron3.com homepage faces: Barlow Condensed, Jost, Manrope |
| Corners | Fewer rounded edges (all corners are now square) |

## What changed

- **World.** An Unwrap-navy shell (`#1d1e30`), cream text, coral signal (`#f6524a`). Each
  Unwrapped card is a full-bleed colour band with its own ink: coral, pink/oxblood, lime,
  oxblood/pink, cream, violet/lime, blue, teal. Square corners, 2px rules, no shadows, no blur.
  One committed dark world; it no longer follows the system colour scheme. Back/Next sit in a
  bar stuck to the bottom of the screen while the deck is in view.
- **Type.** Barlow Condensed 600/700/800 for display, Jost for UI, Manrope for reading text, all
  bundled from `@fontsource` (Inter removed). No eyebrow labels above headings.
- **Less information.** Removed: the trust breakdown (`TrustHover`, `Meter`), confidence,
  verifier explanations and pass/fail meters, "How this was computed", the footer's model and
  fallback metadata (the footer is gone), failure glosses, record IDs in record panels, chart
  legends and axis scales, "Rehearsed answer" / "Live answer" labels, withholding rules, and
  the deck's metric rows (a legend on each visual labels its runs instead). Card titles drop the
  repeated window, and each card shows two quotes and one evidence link. Kept: verdict badges,
  every failed quote with its failure code, the reason an unlabelled card has no label, the
  ransom-note disclaimer, the Shifting caveat, and every source link and record view.
- **Notices moved inline.** A missing recap or missing topics is now said on the Topics page
  ("No Unwrapped recap for this dataset, so here are its topics.") instead of in the footer.
- **Per-card animation** (`web/src/components/CardVisual.tsx`). C1: every review rains into a
  sentiment-sorted grid. C2/C3: the polarity grid grows, then the topic's reviews light up.
  C4: the usual negative share rises, then the bad period slams past it. C5: helpful votes drop
  onto one tower. C2/C3 settle as two blocks, the topic's lit. C6: a calendar of squares, one
  per day (or week) of play. C7: the topic's rise
  draws as one stroke. C8: ransom fragments stamp in. Headline numbers count up; share charts
  grow their bars and draw their EMA line on first view, with the last 7 days in coral.
- **Scroll flight** (`web/src/three/logoFlight.ts`). Rebuilt from the Hedron³ author's
  description of `loadLogoFlight()`: same constants (fill .72, spacing .2, 180 copies, a roll
  per 4 mark lengths, draw over .6), orthographic camera in CSS pixels, edges from the real
  model sorted by x, scroll-to-progress mapping, exponential smoothing, reduced-motion final
  frame, context-loss handling. Wide strips only, since this UI's dividers are never tall. The
  mark (`web/src/brand/markShape.ts`) is one outline feeding both the flat SVG and the extruded
  3D model.
- **Performance.** `three` loads lazily (its own chunk) only where WebGL is available. Tile
  fields are one instanced mesh each and stop rendering once settled; the flight renders only
  when scroll progress changes. At most two WebGL contexts exist at once.

## Verification

| Check | Result |
|---|---|
| `npm test` (vitest) | 147 of 147 pass, after updating the tests that asserted removed detail |
| `tsc --noEmit -p tsconfig.app.json`, `npm run lint`, `npm run build` | Clean |
| `npm run test:smoke` (offline fixture API + Edge) | 16 of 16 PASS, including no overflow at 360/768/1440 px |
| Impeccable detector over `web/src` and `web/index.html` | No findings |
| Headless-Edge screenshots of every card at 1440×900 and 390×844 (Limbus Company, `steam_1973530`) | Reviewed; two layout bugs found and fixed (grid areas leaking into cards, a chart observer on a `display: contents` element) |

## Not run, and why

- `npm run test:hub` needs Vite port 5173 free; the session user's own Vite server was on it.
- `tests/real-data-smoke.mjs` targets `spotify_90d` and `steam_1145360`, which are not on this
  machine. Its phone-navigation assertion was updated for the sticky Back/Next bar.
- The AGENTS.md GitNexus impact check: `gitnexus` and `ast-grep` are not installed on this
  machine. Callers of every changed signature (`Unwrapped`, `Themes`, `QuoteList`, the removed
  `TrustHover` and `Meter`) were found by text search and confirmed by `tsc`.

## Finish review

Impeccable's finish reviewer (a fresh subagent) returned **fix** on the first build with eight
material fixes and two ceiling notes. Applied: card palettes cited in the direction contract,
the secondary-detail residue removed (list above), the concept seed recorded
(`seed:9d6ea405ae02d31c`; the brief-pinned direction stands), the first viewport tightened with
sticky Back/Next, legends instead of C1's metric row, distinct C2/C3, C5 and C8 visuals, no rank
counter, full-bleed colour bands and a thinner flight trail (8° edge threshold, copies 0.3 mark
lengths apart). Declined: replacing the "✓ verified" text and the arrows in link names with
icons, because SPEC-001 S8 names the "✓ verified" badge and the tests and smoke runs pin those
accessible names.

Verdict pass (same reviewer, 2026-10-24): **fix**. Resolved: palettes (by amending the
contract), the secondary-detail residue, the seed, C1's metric row, the per-card visuals, the
rank counter and the full-bleed bands. Partial: the first viewport (at 1440×900 the sticky
Back/Next bar covers the second quote's Source and Show record links on C2, C4 and C5 until the
page scrolls) and the flight trail's legibility at full progress. Unresolved: the glyph icons
(declined above). New: C8's left half is empty under the title, and its note still lists up to
three related topics. These open items wait on the user's call.
