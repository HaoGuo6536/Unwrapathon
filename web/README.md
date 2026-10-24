# Attributable theme tracker — React UI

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
without that field show "dataset unknown" and disclose it in the footer.

## Hub mode

From the repository root, `.venv/Scripts/python scripts/hub.py` starts the hub and React together. Startup
checks /api/hub: only a 404 selects the unchanged single-dataset mode. In hub mode a labelled
native picker lists titles, source and record counts. The page query `?dataset=<slug>` selects
the dataset; without it the UI uses a still-listed last-used selection (storage may be blocked),
then the hub's default_dataset. Unknown selections show a message and picker, not another dataset.
Switching or opening a build uses a full page navigation to `?dataset=<slug>#/unwrapped`, so
records, answers and deck positions cannot cross datasets. Dataset calls use /api/d/<slug>/…;
/hub, /datasets, /search and /builds are never prefixed.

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

- Hash routes: #/unwrapped (default), #/topics, #/emerging, #/themes/:id,
  #/topics/:id and #/records/:id. The nav is Unwrapped · Topics · Emerging.
- /unwrapped is a direct artifact response. Only a 404 opens Topics and adds
  "unwrapped unavailable: showing Topics" to the footer. Other errors offer retry.
  Artifact fallbacks are also retained in the footer.
- The story deck shows one full-width card at a time. Focus it to use arrow
  keys, swipe horizontally, or use Back/Next and numbered progress dots. No
  autoplay or animation completion is needed; reduced-motion disables animation.
  Cards name the actual window, show their stored numbers and up to three quotes,
  link to topic/theme evidence, and disclose rule/parameters. Withheld cards show
  only the reason and computation, never a candidate claim; C4 reads
  "Nothing broke this window". C8 uses the same ransom-note renderer as questions.
- /topics 404 alone triggers the ranked /themes fallback, disclosed in the footer.
  Other failures remain visible with retry. The future Topic shape follows
  PLAN-012 change 7; all lists retain server order. Topic members mount only
  after their disclosure has been opened.
- VERIFIED quotes get the checkmark. PARTIAL quotes are matched to failures on
  both record_id and quote, with neutral passed marks followed by every failure.
  REJECTED, unchecked and unlabelled cards stay greyed, including last-attempt errors
  fetched from theme detail when list endpoints omit attempts. No evidence is
  truncated or filtered out of the display.
- Quotes resolve original source_uri through /records/:id. HTTP(S) links open
  in a new tab with noopener noreferrer. Show record exposes the original text,
  timestamp, ID, and retrieval errors; failed requests can be retried.
- Emerging reports (e + 1) times baseline; strength is a zero-based inline SVG
  of state.s, with the latest value shown beside it ("latest strength") and in its
  accessible title. Stateless topics chart records per bucket with the "latest bucket"
  count. A pass/fail meter beside the verifier's explanation repeats its n/m passed
  counts; only VERIFIED cards draw the passed part green.
- Trust formulas and label are server-provided (default: heuristic and hand-set), visible
  on hover, keyboard focus, or disclosure activation. Confidence is explicitly
  a model self-report. Optional drift.shifting shows a Shifting tag.
- /ask uses the same InsightCard and S8 treatment, including failed or missing
  answers, cache/live source, HTTP 503 errors, and 422 validation messages.
- The question box's Answer normally / Ransom note radio selects /ask or
  /ransom. Lucky dip is a separate explicit action, sends mode=lucky_dip, and is
  labelled "assembled without a model". Normal ransom requests send mode=live;
  the API may answer from its validated rehearsal cache.
- Ransom fragments form a semantic ordered list with visually hidden date/topic
  labels. Tiles show only their quote; hover or keyboard focus reveals the source
  host, human UTC date, topic label and pass status. Clicking or Enter opens the
  local record view, whose Back link restores the originating view (and deck card).
  Text-derived hashing fixes
  font, paper colour and tilt, with AA-contrast dark text in both colour schemes.
  Only an overall VERIFIED note earns checks; PARTIAL uses neutral passed marks.
  All failed candidates and their reasons are separate from tiles. REJECTED is
  greyed. NO_FRAGMENTS is an honest abstention: question, plain sentence and nearest
  topic labels only, with no rejected badge, pass counts, source or disclaimer.
  503 messages are plain text, never tiles. Every real note
  says "Every fragment is a real review. The order is the bot's." Attribution
  does not verify the assembled meaning.
- Plain CSS (design tokens as custom properties at the top of src/styles.css) supports
  360px through desktop and system light/dark preference, with reduced-motion honoured.
  Inter is bundled from @fontsource-variable/inter; no chart/router libraries, analytics,
  or runtime CDN requests.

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
all four fixture states, source/record actions, child navigation, trust hover
and focus, Emerging, the real /ask 503, and horizontal overflow at 360/768/1440px
in both colour schemes. It blocks non-local browser requests. Both owned server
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
