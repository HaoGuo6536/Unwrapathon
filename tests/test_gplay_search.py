"""Name lookup against a reduced public Brawl Stars search payload (2026-10-24)."""

import json
import ssl
from pathlib import Path

import httpx
import pytest

from unwrapathon.hub import gplay_search


@pytest.fixture
def payload():
    return json.loads((Path(__file__).parent / "fixtures/gplay_search_brawl_stars.json").read_text())


def page(payload):
    return "<script>AF_initDataCallback({key: 'ds:4', hash: 'fixture', data:" + json.dumps(payload) + ", sideChannel: {}});</script>"


def test_featured_app_identity_and_related_apps(payload):
    rows = gplay_search.parse_results(page(payload))
    assert rows[0] == {"appId": "com.supercell.brawlstars", "title": "Brawl Stars", "developer": "Supercell"}
    assert len(rows) > 1
    assert all(set(row) == {"appId", "title", "developer"} for row in rows)


def test_legacy_featured_layout(payload):
    top = payload[0][1][0][23][16]
    app_id = top[3]["12"][0][0]
    top[3] = None
    top.extend([None] * 8)
    top[11] = [[app_id]]
    assert gplay_search.parse_results(page(payload))[0]["appId"] == "com.supercell.brawlstars"


def test_grid_only_and_malformed_featured_identity(payload):
    expected = gplay_search.parse_results(page(payload))[1:]
    assert expected
    payload[0][1][0][23][16][3] = {"12": [[None, 7]]}
    assert gplay_search.parse_results(page(payload)) == expected
    payload[0][1][0][23] = None
    assert gplay_search.parse_results(page(payload)) == expected


def test_featured_only_and_empty_results(payload):
    for section in payload[0][1]:
        section[22] = None
    assert [row["appId"] for row in gplay_search.parse_results(page(payload))] == ["com.supercell.brawlstars"]
    assert gplay_search.parse_results(page([[None, []]])) == []


@pytest.mark.parametrize("html", ["<html>Service unavailable</html>", page({}), page([[None, None]])])
def test_unrecognized_response_is_an_error(html):
    with pytest.raises((ValueError, TypeError)):
        gplay_search.parse_results(html)


def test_search_uses_locale_and_verified_bounded_transport(payload, monkeypatch):
    original = httpx.Client
    context = ssl._create_default_https_context

    def handler(request):
        assert str(request.url.copy_with(query=None)) == "https://play.google.com/store/search"
        assert dict(request.url.params) == {"q": "brawl stars", "c": "apps", "hl": "fr", "gl": "ca"}
        return httpx.Response(200, text=page(payload))

    def factory(**kwargs):
        assert kwargs == {"timeout": 10, "trust_env": False, "follow_redirects": False}
        return original(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(gplay_search.httpx, "Client", factory)
    rows = gplay_search.search("brawl stars", lang="fr", country="ca", n_hits=1)
    assert [row["appId"] for row in rows] == ["com.supercell.brawlstars"]
    assert ssl._create_default_https_context is context


@pytest.mark.parametrize("status,body", [(503, b"unavailable"), (302, b""), (200, b"x" * (4 * 1024 * 1024 + 1))],
                         ids=["http-error", "redirect", "oversized"])
def test_search_rejects_http_errors_redirects_and_oversized_bodies(status, body, monkeypatch):
    original = httpx.Client
    monkeypatch.setattr(gplay_search.httpx, "Client", lambda **kwargs: original(
        transport=httpx.MockTransport(lambda request: httpx.Response(status, content=body)), **kwargs))
    with pytest.raises((httpx.HTTPStatusError, ValueError)):
        gplay_search.search("brawl stars")
