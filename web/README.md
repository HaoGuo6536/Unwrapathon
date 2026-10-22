# Attributable theme tracker — React UI

PLAN-010 changes 1–5 and 8. Scaffolded non-interactively from Vite's react-ts
template; direct dependencies are exact-pinned and package-lock.json is included.
Tested with Node 24.14.1 and npm 11.11.0.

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

The header uses only meta.dataset from the served run. Older APIs without that
field show "dataset unknown" and disclose it in the footer. No local dataset
override is supported.

## Behaviour

- Hash routes: #/topics (default), #/emerging, #/themes/:id.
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

Full curl response bodies, server logs, and six screenshots are written only
to dist/verification/ (ignored). A rebuild clears them. npm run test:browser
can also target already-running servers using UI_BASE_URL.

The real /topics path and rehearsed /ask success remain integration checks for
when PLAN-012 and a matching ask_cache.json are available. The current fixture
intentionally supplies /topics 404 and /ask 503.
