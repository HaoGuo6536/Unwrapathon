"""B6 local parsing, mocked stores, cache expiry, timeout and offline mode."""

import subprocess
import sys
import time
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient
from test_hub_app import ROOT, URL, dataset, hub_for, no_outbound  # noqa: F401 -- shared network guard.

from unwrapathon.hub import gplay_search
from unwrapathon.hub.search import UNAVAILABLE, parse_target


@pytest.fixture(autouse=True)
def fake_scraper(monkeypatch):
    scraper = SimpleNamespace(search=Mock(side_effect=AssertionError("unexpected scraper call")))
    monkeypatch.setattr(gplay_search, "search", lambda *args, **kwargs: scraper.search(*args, **kwargs))
    return scraper


@pytest.mark.parametrize("source,query,expected", [
    ("steam", "1145360", "1145360"), ("steam", "https://store.steampowered.com/app/1145360/Hades/", "1145360"),
    ("steam", "store.steampowered.com/app/10", "10"),
    ("gplay", "com.google.android.youtube", "com.google.android.youtube"),
    ("gplay", "https://play.google.com/store/apps/details?id=com.google.android.youtube&hl=en", "com.google.android.youtube"),
    ("steam", "https://evil.test/app/10", None), ("steam", "https://store.steampowered.com.evil/app/10", None),
    ("steam", "https://evil@store.steampowered.com/app/10", None),
    ("steam", "https://store.steampowered.com/app/10evil", None),
    ("gplay", "https://play.google.com/store/apps/details?id=com.x&id=com.y", None),
])
def test_parse_links_and_ids(source, query, expected):
    assert parse_target(source, query) == expected


@pytest.mark.parametrize("source,q", [("steam", "1145360"), ("steam", "store.steampowered.com/app/1145360"),
    ("gplay", "com.google.android.youtube"),
    ("gplay", "https://play.google.com/store/apps/details?id=com.google.android.youtube")])
def test_local_parse_without_network_and_protection(tmp_path, monkeypatch, source, q):
    monkeypatch.setattr("unwrapathon.hub.search.httpx.AsyncClient", Mock(side_effect=AssertionError("no http")))

    with TestClient(hub_for(tmp_path / "processed", tmp_path, offline=True), base_url=URL) as client:
        response = client.get("/search", params={"source": source, "q": q})
        assert response.status_code == 200
        row, = response.json()
        assert row["protected"] and not row["exists"] and "image" not in row


def test_steam_mock_search_cache_expiry_and_live_exists(tmp_path, monkeypatch):
    calls = []
    def handler(request):
        calls.append(request)
        assert request.url.host == "store.steampowered.com"
        assert dict(request.url.params) == {"term": "fixture game", "l": "english", "cc": "US"}
        return httpx.Response(200, json={"items": [{"id": i, "name": f"Fixture {i}", "tiny_image": "https://bad/image"}
                                                   for i in range(10, 25)]})
    original = httpx.AsyncClient
    def factory(**kwargs):
        assert kwargs == {"timeout": 10, "trust_env": False, "follow_redirects": False}
        return original(transport=httpx.MockTransport(handler), **kwargs)
    monkeypatch.setattr("unwrapathon.hub.search.httpx.AsyncClient", factory)
    hub = hub_for(tmp_path / "processed", tmp_path)
    with TestClient(hub, base_url=URL) as client:
        params = {"source": "steam", "q": "fixture game"}
        rows = client.get("/search", params=params).json()
        assert len(rows) == 10 and len(calls) == 1
        assert all(set(r) == {"source", "app_id", "title", "exists", "protected"} for r in rows)
        directory = tmp_path / "processed/steam_10"
        directory.mkdir(parents=True)
        assert not client.get("/search", params=params).json()[0]["exists"]
        (directory / "run.json").write_text('{}')
        assert not client.get("/search", params=params).json()[0]["exists"]
        dataset(tmp_path / "processed")
        rows = client.get("/search", params=params).json()
        assert rows[0]["exists"] and len(calls) == 1
        key = ("steam", "fixture game", "en", "us")
        stamp, cached = hub.search.cache[key]
        hub.search.cache[key] = stamp - 601, cached
        assert client.get("/search", params=params).status_code == 200
        assert len(calls) == 2


def test_google_play_worker_thread_and_cache(tmp_path, fake_scraper):
    import threading
    calls = []
    def search(q, **kwargs):
        calls.append((q, kwargs, threading.current_thread().name))
        return [{"appId": "com.fixture.app", "title": "Fixture App", "developer": "Fixture Dev",
                 "icon": "https://bad/icon", "screenshots": ["https://bad/screen"]}]
    fake_scraper.search = search
    with TestClient(hub_for(tmp_path / "processed", tmp_path), base_url=URL) as client:
        params = {"source": "gplay", "q": "fixture app", "lang": "fr", "country": "ca"}
        for _ in range(2):
            response = client.get("/search", params=params)
            assert response.status_code == 200
            assert response.json() == [{"source": "gplay", "app_id": "com.fixture.app", "title": "Fixture App",
                                        "developer": "Fixture Dev", "exists": False, "protected": False}]
        assert len(calls) == 1 and calls[0][:2] == ("fixture app", {"lang": "fr", "country": "ca", "n_hits": 10})
        assert "portal" not in calls[0][2]


@pytest.mark.parametrize("source", ["steam", "gplay"])
def test_search_failure_502(tmp_path, monkeypatch, source, fake_scraper):
    if source == "gplay":
        fake_scraper.search = Mock(side_effect=RuntimeError("failure"))
    else:
        original = httpx.AsyncClient
        monkeypatch.setattr("unwrapathon.hub.search.httpx.AsyncClient", lambda **kwargs: original(
            transport=httpx.MockTransport(lambda request: httpx.Response(503)), **kwargs))
    with TestClient(hub_for(tmp_path / "processed", tmp_path), base_url=URL) as client:
        response = client.get("/search", params={"source": source, "q": "fixture app"})
        assert response.status_code == 502 and response.json()["detail"] == UNAVAILABLE[source]


def test_google_play_timeout(tmp_path, fake_scraper):
    def slow(*args, **kwargs):
        time.sleep(0.3)
        return []
    fake_scraper.search = slow
    hub = hub_for(tmp_path / "processed", tmp_path)
    hub.search.gplay_timeout = 0.02
    with TestClient(hub, base_url=URL) as client:
        started = time.monotonic()
        response = client.get("/search?source=gplay&q=fixture")
        assert response.status_code == 502 and response.json()["detail"] == UNAVAILABLE["gplay"]
        assert time.monotonic() - started < 0.2


@pytest.mark.parametrize("params", [{"source": "other", "q": "good"}, {"source": "steam", "q": "a"},
    {"source": "steam", "q": "a" * 101}, {"source": "gplay", "q": "good", "lang": "--x"},
    {"source": "gplay", "q": "good", "country": "USA"}])
def test_bad_search_inputs(tmp_path, params):
    with TestClient(hub_for(tmp_path / "processed", tmp_path), base_url=URL) as client:
        assert client.get("/search", params=params).status_code == 422


def test_search_import_does_not_import_google_play_scraper():
    result = subprocess.run([sys.executable, "-c",
        "import sys; import unwrapathon.hub.search; assert 'google_play_scraper' not in sys.modules"],
        cwd=ROOT, capture_output=True, text=True, timeout=20, check=False)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("source", ["steam", "gplay"])
def test_search_bounds_results_and_titles(tmp_path, monkeypatch, fake_scraper, source):
    items = [{"id": i, "name": "T" * 500, "appId": f"com.fixture.app{i}", "title": "T" * 500}
             for i in range(10, 30)]
    fake_scraper.search = lambda *a, **kw: items
    original = httpx.AsyncClient
    monkeypatch.setattr("unwrapathon.hub.search.httpx.AsyncClient", lambda **kwargs: original(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"items": items})), **kwargs))
    with TestClient(hub_for(tmp_path / "processed", tmp_path), base_url=URL) as client:
        response = client.get("/search", params={"source": source, "q": "fixture"})
        assert response.status_code == 200
        assert len(response.json()) == 10
        assert all(len(row["title"]) == 120 for row in response.json())


def test_steam_rejects_body_over_one_megabyte(tmp_path, monkeypatch):
    original = httpx.AsyncClient
    body = b'{"items": [], "padding": "' + b'x' * (1024 * 1024) + b'"}'
    monkeypatch.setattr("unwrapathon.hub.search.httpx.AsyncClient", lambda **kwargs: original(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, content=body)), **kwargs))
    with TestClient(hub_for(tmp_path / "processed", tmp_path), base_url=URL) as client:
        assert client.get("/search?source=steam&q=fixture").status_code == 502


def test_steam_whole_request_deadline(tmp_path, monkeypatch):
    import asyncio
    class Trickle(httpx.AsyncByteStream):
        async def __aiter__(self):
            for chunk in (b'{"items":', b'[]', b'}'):
                await asyncio.sleep(0.04)
                yield chunk
    original = httpx.AsyncClient
    monkeypatch.setattr("unwrapathon.hub.search.httpx.AsyncClient", lambda **kwargs: original(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, stream=Trickle())), **kwargs))
    hub = hub_for(tmp_path / "processed", tmp_path)
    hub.search.steam_timeout = 0.06
    with TestClient(hub, base_url=URL) as client:
        assert client.get("/search?source=steam&q=fixture").status_code == 502


def test_stuck_google_workers_are_daemon_and_bounded(tmp_path, fake_scraper):
    import threading
    release = threading.Event()
    workers = []
    def stuck(*args, **kwargs):
        workers.append(threading.current_thread())
        release.wait(5)
        return []
    fake_scraper.search = stuck
    hub = hub_for(tmp_path / "processed", tmp_path)
    hub.search.gplay_timeout = 0.02
    try:
        with TestClient(hub, base_url=URL) as client:
            for _ in range(6):
                assert client.get("/search?source=gplay&q=fixture").status_code == 502
            assert len(workers) == 4 and all(worker.daemon for worker in workers)
    finally:
        release.set()
        for worker in workers:
            worker.join(timeout=2)


def test_google_play_search_preserves_tls_certificate_checks(tmp_path, monkeypatch, fake_scraper):
    import ssl

    monkeypatch.setattr(ssl, "_create_default_https_context", ssl.create_default_context)
    fake_scraper.search = lambda *a, **kw: []
    with TestClient(hub_for(tmp_path / "processed", tmp_path), base_url=URL) as client:
        assert client.get("/search", params={"source": "gplay", "q": "fixture"}).status_code == 200
    assert ssl._create_default_https_context is ssl.create_default_context


def test_google_play_malformed_result_does_not_hide_valid_apps(tmp_path, fake_scraper):
    fake_scraper.search = lambda *a, **kw: [
        {"appId": None, "title": "Missing identity"}, None,
        {"title": "Missing key"}, {"appId": "com.bad.title", "title": None},
        {"appId": "com.supercell.brawlstars", "title": "Brawl Stars"},
    ]
    with TestClient(hub_for(tmp_path / "processed", tmp_path), base_url=URL) as client:
        response = client.get("/search", params={"source": "gplay", "q": "brawl stars"})
        assert response.status_code == 200
        assert [row["app_id"] for row in response.json()] == ["com.supercell.brawlstars"]
