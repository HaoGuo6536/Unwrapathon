# Google Play name lookup repair — 2026-10-24

The user reported that searching by app name (for example `brawl stars`) failed at
the first step of the Add page. Name search was already intended to work; a store
link or package ID was not required.

## Cause and change

Live requests reproduced the hub's HTTP 502 for Spotify and the same malformed
featured-result identity for Brawl Stars. Installed `google-play-scraper` 1.2.7
reads featured app IDs at `[11][0][0]`; Google's response now carries that ID at
`[3]["12"][0][0]`. Titles and developers still decode correctly. The resulting
`appId=None` reaches `valid_gplay_package`, where `len(None)` fails, and the hub
converts that failure to its generic search-unavailable response.

`hub/gplay_search.py` now decodes the minimal identity, title and developer fields
from the search response, supporting both featured layouts and ordinary result
grids. It does not guess IDs from titles or request each app's details. Missing or
invalid individual rows are skipped. Missing/unrecognized search data and HTTP
failures remain errors. The hub's worker limit, deadline, result limit, cache,
offline behavior and local link parsing remain in place. The transport verifies
TLS and limits timeout and decoded response size. Search no longer imports the
scraper that changes urllib's global TLS context; review ingestion is unchanged.

Field-layout reference: [google-play-scraper element specifications](https://github.com/JoMingyu/google-play-scraper/blob/master/google_play_scraper/constants/element.py).
The fixture is a reduced public Brawl Stars response captured during this repair,
containing only the fields needed for name lookup. Other fields are null.

## Validation

- `pytest tests/test_gplay_search.py tests/test_hub_search.py tests/test_adapters.py tests/test_hub_app.py -q`: 200 passed, 4 skipped (local dataset artifacts absent).
- Ruff passes for the four changed/new Python files; `git diff --check` passes.
- Live Brawl Stars, Spotify and budget-planner searches each return ten results;
  Brawl Stars and Spotify have the correct primary app first.
- Live Brawl Stars link lookup succeeds and its adapter returns three reviews.
- Actual hub `/search?source=gplay&q=brawl+stars` returns HTTP 200 and the correct
  first result through FastAPI TestClient with the live store transport.
- No paid model calls or full dataset build were needed for this lookup repair.

GitNexus binding: `Unwrapathon`, this checkout. No registered index was available;
`analyze --index-only --name Unwrapathon` did not complete and its processes were
stopped. Impact commands reported repository-not-found. Caller review was
therefore **text/AST only**, using ast-grep: StoreSearch is constructed by the hub,
and `_gplay` is called by its search route's service. No graph-based safety claim
is made. Existing unrelated working-tree edits were retained.
