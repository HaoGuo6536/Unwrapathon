# Unspooled — React UI for the attributable theme tracker

PLAN-010 changes 1–5 and 8. Scaffolded non-interactively from Vite's react-ts
template; direct dependencies are exact-pinned and package-lock.json is included.
Tested with Node 24.14.1 and npm 11.11.0; Node 20.19+ or 22.12+ is required (`engines` in
package.json, `.nvmrc` says 24).

## Run locally

From the repository root, start the fixture API:

    .venv/Scripts/python scripts/serve.py --dataset fixture --run tests/fixtures/run_fixture.json --offline --no-ask-model --port 8000

In a second Git Bash terminal, from web/:

    npm ci
    npm run dev

Open http://127.0.0.1:5173. Both dev and preview proxy /api to
http://127.0.0.1:8000, stripping the prefix. Override a busy API port with
API_TARGET=http://127.0.0.1:8001 npm run dev; override the UI port with
npm run dev -- --port 5174. The server is loopback-only and strict about its port.

In single-dataset mode the header uses only meta.dataset from the served run. Older APIs
without that field show "dataset unknown" in the header.

## Hub mode

From the repository root, `.venv/Scripts/python scripts/hub.py` starts the hub and React together. Startup
checks /api/hub: only a 404 selects the unchanged single-dataset mode. In hub mode a labelled
native picker lists source and title. The page query `?dataset=<slug>` selects
the dataset; without it the UI uses a still-listed last-used selection (storage may be blocked),
then the first listed dataset. Unknown selections show a message and picker, not another dataset.
Switching or opening a build uses a full page navigation to `?dataset=<slug>#/overview`, so
records, answers and deck positions cannot cross datasets. Dataset calls use /api/d/<slug>/…;
/hub, /datasets, /search, /builds and /comparisons are never prefixed. Switching datasets from
Compare retains #/compare; other dataset switches open Overview.

The Add a game or app link opens #/build. Name search runs only on Enter or Search; store
links and IDs use the same hub parser and work offline. The build form exposes the hub's
window, review-limit, language, cached-only and rehearsal options. Progress polls every 2 s
until terminal, with stage marks, elapsed seconds, answer cap, last 20 log lines and Cancel.
Returning discovers the active or latest job. Failure hints and Resume preserve the original
request with rebuild=true; success opens the new dataset. Only the hub runs the pipeline.
The Streamlit fallback has the dataset picker but points to React for builds.

Run the real-hub/fake-build browser acceptance from web/:

    VERIFICATION_DIR="C:/path/to/RUN/hub" npm run test:hub

This starts tests/fixtures/hub_fixture_server.py with two temporary fixture datasets, isolated
label/build caches and fake_hub_build.py for both build and rehearsal commands. It is offline:
no pulls, real pipeline stages or provider calls. Success and failing-build scenarios run
sequentially on Vite port 5173 (the hub's fixed Origin allow-list); a busy 5173 is a hard stop,
never an excuse to stop someone else's server or widen the hub list. The fixture API uses a
free port through API_TARGET. Installed Edge drives switching, paste, build, return-to-progress,
open and failure hints at 1440 and 375 px with screenshots and JSON evidence. Owned process
trees are stopped and both ports checked closed. No browser or npm dependency is downloaded.

## Behaviour

- Hash routes: #/build (hub home), #/overview, #/unwrapped (single-mode home), #/topics,
  #/compare, #/themes/:id, #/topics/:id and #/records/:id. The former #/emerging aliases
  Overview. The nav retains Add a game or app, Overview, Unwrapped, Topics and Compare.
- Compare sequentially screens top-level Steam themes and presents game-inspired proposals
  with source-checked examples when available. Opening Compare starts this work; Stop or
  leaving the tab prevents further submissions. Unverified inspirations stay clearly labelled.
- /unwrapped is a direct artifact response. Only a 404 opens Topics, which then says
  "No Unwrapped recap for this dataset, so here are its topics." Other errors offer retry.
  Pipeline fallbacks (meta.fallbacks, unwrapped.json fallbacks) are not displayed.
- The story deck shows one card at a time as a full-bleed colour band under a
  yarn progress line, with the data's real window named once above it (so card
  titles drop their repeated "from … to …"). Focus the deck to use arrow keys, swipe
  horizontally, or click a progress dot. The selected dot has a circular outline;
  keyboard focus uses that same ring. No autoplay, and no animation has to
  finish before content is usable. A ball of yarn (wound bands of strands, drawn once in
  src/visuals/yarn.ts) rolls along the line as the deck scrolls, turning by the distance
  it travels and laying its strand behind it; it loses about a third of its size by the
  last page. Each checkpoint is a small dot just below the line. Scrolling back rewinds
  it. Pages alternate sides: every other card puts its visual on the left. Cards are
  named "Feedback Summary", "Top Complaints:", "Most Loved Feature:" (always one line)
  and "Most Dramatic" in the deck, whatever the artifact's titles say. Each card shows
  its headline number, a legend directly under its visual that labels it (for example
  "83.8% positive"), one quote and one link to its
  topic's evidence. Counts have short units alongside them (such as "51 Negative
  Reviews"); topic labels wrap across the available column. The date range omits the
  day count. Withheld cards and their progress stops are omitted, so the deck contains
  only available insights, followed by Ask. If no cards qualify, Ask remains usable.
  Non-withheld verification failures remain visible. C8 uses the ransom-note renderer.
- Each card acts out its number with its own shapes (src/components/CardVisual.tsx):
  C1 uses a dot disc (its reviews first drop into the disc's exact shape in a random order,
  then each moves at a random moment to its own place; src/visuals/disc.ts), C2 a triangle
  pyramid, C3 a heart of hexagons, C4 and C7 comparison jars, C5 a stack of balls, and C6 a
  grid of calendars, 12 hours of play per circled day (src/components/CalendarVisual.tsx).
  Most Loved Feature's headline is the share of positive reviews that mention the topic;
  the heart's cells rise from its tip, the share fills it from the bottom in ochre, and
  it beats once. C6's topic reads "Why they quit: …". C2
  rounds to the nearest complete pyramid and lays it brick by brick, bottom row first.
- Performance, for slow CPUs and browsers without GPU acceleration: the dense shapes
  are drawn on one canvas per card (src/visuals/paint.ts), not as thousands of
  animated SVG nodes. Geometry (src/visuals/shapes.ts) is computed once per card and
  cached. A frame paints only the shapes still moving; finished shapes stay in the
  bitmap (or an offscreen layer, for falling balls), so a
  frame costs a few path fills. If frames still arrive slower than 20 a second, the
  card skips to its finished picture. A page's entrance starts only once the sideways
  scroll has settled on it, and a page left mid-entrance finishes at once. Once drawn,
  a card is a static bitmap, and returning to it never replays. Headline numbers count
  up once their page arrives, writing digits without re-rendering. The yarn ball moves
  by transform only. Reduced motion shows the completed figures.
- The Build page is titled "Research" over a cycling dot-matrix word
  (src/components/DotWord.tsx: each word sampled from the display face into dots that
  move to random places in the next word), with a yarn ball unspooling on the right
  (src/components/YarnHero.tsx: one canvas; the ball steers like a slither.io head, its
  thread peeling off its side edge as it spins, and keeps most of its size until near the
  end (radius follows the cube root of the yarn left). A new ball then starts where the old
  one did, rides the thread winding it up, and sets off again from the far end).
  Builds default to 30 days.
- The app is called Unspooled. Its mark (src/components/BrandMark.tsx) is the deck's ball
  of yarn at rest, drawn from the same geometry as the progress bar's ball
  (src/visuals/yarn.ts); public/favicon.svg is the same drawing in fixed colours.
- /topics 404 alone triggers the ranked /themes fallback, with an inline notice.
  Other failures remain visible with retry. The future Topic shape follows
  PLAN-012 change 7; all lists retain server order. Topic members mount only
  after their disclosure has been opened.
- VERIFIED quotes get the checkmark. PARTIAL quotes are matched to failures on
  both record_id and quote, with neutral passed marks followed by every failure,
  each with its verifier code (no plain-language gloss).
  REJECTED, unchecked and unlabelled cards stay greyed, including last-attempt errors
  fetched from theme detail when list endpoints omit attempts. No evidence is
  truncated or filtered out of the display.
- Quotes resolve original source_uri through /records/:id. HTTP(S) links open
  in a new tab with noopener noreferrer. The original review text and date start collapsed
  under each quote (Show record) on Topics, Emerging and theme pages; the Unwrapped deck
  shows them open. Retrieval errors remain visible and
  failed requests can be retried.
  In the deck, the divider and excerpt sit directly below the headline content; the
  original review scrolls in its own bounded panel. Long text never expands the card
  or its slide. Wheel gestures remain inside the review at either boundary, and a
  focused review handles Page Up/Down and Home/End without turning the deck page.
- Emerging reports (e + 1) times baseline. The share chart is a zero-based inline SVG:
  bars are the daily share (the last 7, which the headline averages, in coral) and the
  line is the smoothed share (EMA); bars grow and the line draws in on first view.
  Stateless topics chart records per bucket with the "latest bucket" count. Optional
  drift.shifting shows a Shifting tag.
- Removed, not hidden (2026-10-24): trust breakdowns and formulas, model confidence,
  verifier explanations and pass/fail meters, card computations and withholding rules,
  chart legends and axis scales (the chart's accessible title keeps them), "Rehearsed
  answer" / "Live answer" labels, and the footer with its model and fallback metadata.
- /ask uses the same InsightCard and S8 treatment, including failed or missing
  answers, HTTP 503 errors, and 422 validation messages.
- The question box's Answer normally / Ransom note radio selects /ask or
  /ransom. Lucky dip is a separate explicit action and sends mode=lucky_dip (it is
  assembled without a model). Normal ransom requests send mode=live; the API may
  answer from its validated rehearsal cache.
- Ransom fragments form a semantic ordered list with visually hidden date/topic
  labels. Tiles show only their quote; hover or keyboard focus reveals the source
  host, human UTC date, topic label and pass status. Clicking or Enter opens the
  local record view, whose Back link restores the originating view (and deck card).
  Text-derived hashing fixes
  font, paper colour and tilt, with AA-contrast dark text in both colour schemes.
  Only an overall VERIFIED note earns checks; PARTIAL uses neutral passed marks.
  All failed candidates and their reasons are separate from tiles. REJECTED is
  greyed. NO_FRAGMENTS is an honest abstention: question, plain sentence and nearest
  topic labels only, with no rejected badge, source or disclaimer. Notes show no
  pass counts.
  503 messages are plain text, never tiles. Every real note
  says "Every fragment is a real review. The order is the bot's." Attribution
  does not verify the assembled meaning.
- Plain CSS (semantic tokens as custom properties at the top of src/styles.css) supports
  360px through desktop in one committed world: an Unwrap-navy shell, drenched story
  cards and a cream question box. It does not follow the system colour scheme. Square
  corners throughout, no shadows, and blur only on the rebuild confirmation backdrop; reduced
  motion is honoured. Type is geometric sans throughout: Futura for the big titles where
  the system has it (macOS), else Jost, the open Futura revival (@fontsource-variable),
  which also sets UI and reading text. Deck
  titles stay on one line, sized to fit the text column. three is the only rendering dependency and loads lazily; no
  chart/router libraries, analytics, or runtime CDN requests. Design context for the
  impeccable skill: PRODUCT.md, DESIGN.md and .impeccable/ in this folder.

## Verification

From web/:

    npm install
    npm run build
    npx tsc --noEmit -p tsconfig.app.json
    npm run lint
    npm test
    npm run test:smoke

Unit/component tests read the real repository fixture without changing it and
use explicit mocked HTTP responses for future topics and cache/live answers.
Those mocks are test-only, not substitutes for live proxy smoke results.

The smoke runner starts the offline fixture API and Vite as child processes,
uses curl.exe through /api for all five requested routes, then drives the
installed Microsoft Edge via playwright-core (no browser download). It checks
all four fixture states, source/record actions, child navigation, that secondary
detail is removed (no trust breakdown, confidence or computation), Emerging, the real /ask
503, and horizontal overflow at 360/768/1440px with the navy shell in both emulated
colour schemes. It blocks non-local browser requests. Both owned server
PIDs are stopped in finally, and closed listening ports are checked. Busy ports
are replaced with free ports and printed. Run on Windows with Edge installed;
BROWSER_CHANNEL=chrome can select an installed Chrome instead.

Full curl response bodies, server logs, and screenshots default to
dist/verification/ (ignored). A rebuild clears them. Set VERIFICATION_DIR to an
absolute directory to keep evidence elsewhere. npm run test:browser
can also target already-running servers using UI_BASE_URL.

The fixture serves real /topics, /unwrapped 404, and /ask and /ransom 503.
browser-smoke.mjs checks these actual HTTP outcomes first, then explicitly mocks
the new 200 UI contracts using fixture citations to exercise deck/C8/ransom
rendering and local record routing. These mocks are not backend acceptance.

For real, read-only integration on the two development datasets, from web/:

    VERIFICATION_DIR="C:/path/to/RUN/real-data" PROTOCOL_PATH="C:/path/to/protocol.json" node tests/real-data-smoke.mjs

That runner starts scripts/serve.py --offline --no-ask-model and Vite on free
loopback ports for spotify_90d and steam_1145360. It uses no mocked responses,
blocks outside browser hosts, asks the fixed C8 question and frozen O01, and
explicitly exercises local model-free lucky dip. It captures C1/C4/C8, a focused
rehearsed note, NO_FRAGMENTS and lucky dip at exactly 1440×900 and 375×812 in
light and dark (24 screenshots per dataset). It checks overflow, hover/focus
metadata, reachable phone navigation, source/back routes and reduced motion,
compares artifact/cache hashes before
and after, then stops its exact owned server PIDs and verifies closed ports.
It never pulls, builds a dataset, rehearses, or constructs a live model client.
