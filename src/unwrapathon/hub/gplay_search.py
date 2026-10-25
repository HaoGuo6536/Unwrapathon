"""Small, bounded Google Play name lookup for the hub (no app-detail requests)."""

import json
import re

import httpx

from unwrapathon.ingest.targets import valid_gplay_package

_SEARCH_DATA = re.compile(
    r"AF_initDataCallback\(\{key:\s*'ds:4',.*?\bdata:(.*?),\s*sideChannel:",
    re.DOTALL,
)
_MAX_BYTES = 4 * 1024 * 1024


def _at(value, *path):
    for key in path:
        try:
            value = value[key]
        except (IndexError, KeyError, TypeError):
            return None
    return value


def parse_results(html):
    """Read both featured and grid results; never infer an ID from an app title.

    Field locations follow google-play-scraper's SearchResult/ SearchResultOnTop
    (constants/element.py). The live featured layout observed on 2026-10-24 stores
    identity at [3]["12"][0][0], instead of the older [11][0][0].
    """
    match = _SEARCH_DATA.search(html)
    if match is None:
        raise ValueError("Google Play search data is missing")
    sections = _at(json.loads(match[1]), 0, 1)
    if not isinstance(sections, list):
        raise TypeError("Unrecognized Google Play search data")
    rows, seen = [], set()

    def add(app_id, title, developer):
        if (not isinstance(app_id, str) or not valid_gplay_package(app_id)
                or not isinstance(title, str) or not title.strip() or app_id in seen):
            return
        seen.add(app_id)
        row = {"appId": app_id, "title": title}
        if isinstance(developer, str) and developer:
            row["developer"] = developer
        rows.append(row)

    for section in sections:
        top = _at(section, 23, 16)
        if top is not None:
            app_id = _at(top, 3, "12", 0, 0) or _at(top, 11, 0, 0)
            add(app_id, _at(top, 2, 0, 0), _at(top, 2, 68, 0))
        grid = _at(section, 22, 0)
        if isinstance(grid, list):
            for item in grid:
                add(_at(item, 0, 0, 0), _at(item, 0, 3), _at(item, 0, 14))
    return rows


def search(query, *, lang="en", country="us", n_hits=10):
    # TLS verification stays enabled. The hub also bounds worker count and the
    # whole operation's deadline; the transport timeout releases stalled workers.
    with (
        httpx.Client(timeout=10, trust_env=False, follow_redirects=False) as client,
        client.stream("GET", "https://play.google.com/store/search",
                      params={"q": query, "c": "apps", "hl": lang, "gl": country}) as response,
    ):
        response.raise_for_status()
        body = bytearray()
        for chunk in response.iter_bytes():
            if len(body) + len(chunk) > _MAX_BYTES:
                raise ValueError("Google Play search response exceeds 4 MB")
            body.extend(chunk)
    return parse_results(body.decode("utf-8"))[:n_hits]
