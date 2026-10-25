# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Hackathon judges at the Unwrapathon (Unwrap.ai's student hackathon, Oct 23–25 2026), watching a
3-minute live demo that the owner drives on a laptop or projector (PLAN-011). They click through
from a claim to its source review. Confirmed 2026-10-23.

## Product Purpose

Point it at a public feedback stream (Steam or Google Play reviews) and it says what people are
talking about, what is newly rising, and proves every claim with verbatim quotes that link to the
source review. Success is a judge trusting a claim because they clicked a quote and saw the real
review.

## Positioning

Every quote shown is mechanically verified as a verbatim span of a review that belongs to the
theme. A model labels; a model-free verifier decides the badge. Failures stay visible.

## Operating Context

- Owner-driven demo: the Unwrapped story deck first, then Topics, Emerging and the question box.
- Hub mode serves several datasets from one loopback process; the Build page builds new ones.
- Offline demos are normal: read endpoints make no model calls.

## Capabilities and Constraints

- Routes: Unwrapped (story deck, default), Topics, Emerging, theme, topic and record detail,
  Build. Ask box answers normally or as a ransom note of verified fragments.
- Only VERIFIED quotes get the check mark; PARTIAL shows passed quotes then every failure;
  REJECTED and unlabelled stay greyed. Nothing is silently dropped.
- Every ransom note says "Every fragment is a real review. The order is the bot's."
- No autoplay in the story deck; reduced motion is honoured.
- Posted notes use their quoted text for paper colors: blue for praise, red for
  complaints, grey for neutral text. This is a local English heuristic, separate
  from the review's overall rating and the citation verifier.
- Hackathon rule: code written before Oct 23 may not be reusable at the event (AGENTS.md).

## Brand Commitments

- The surface is "Unwrapped": a Spotify Wrapped-style recap, built for Unwrap.ai's hackathon.
- The app is called Unspooled. Its mark is the deck's ball of yarn at rest, its loose end
  trailing left, drawn from the same geometry as the progress bar's ball (user brief, 2026-10-24).
  It replaces the earlier speech-bubble ribbon mark.
- Type is geometric sans throughout: Futura for the big titles (Jost, the open Futura revival,
  where the system lacks Futura), Jost for UI and reading text (user brief, 2026-10-24;
  replaces Barlow Condensed, Manrope and a brief try of Unbounded).
- Blur is limited to the rebuild confirmation's lightly dimmed backdrop (user brief,
  2026-10-24); other surfaces keep the no-blur performance brief of 2026-10-23.

## Evidence on Hand

Real processed datasets under `data/processed/<dataset>/` (Spotify, Steam games, Silksong and
others) and the fixture run `tests/fixtures/run_fixture.json`. No testimonials, customers or
benchmarks exist; none may be invented.

## Product Principles

1. Proof over claims: a quote and its source beat any adjective.
2. One idea per screen: secondary detail (verifier explanations, trust formulas, confidence,
   computation, model and footer metadata, failure glosses) is removed, not hidden
   (confirmed 2026-10-23).
3. Failures are shown, never softened.
4. The demo must survive offline and on a projector.
