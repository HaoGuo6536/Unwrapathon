from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from unwrapathon.report import product_icon


ICON = "https://play-lh.googleusercontent.com/example-icon"


def client(*, offline=False, source="app_store", uri=None):
    run = SimpleNamespace(source_type=source, records={"review": SimpleNamespace(
        source_uri=uri or "https://play.google.com/store/apps/details?id=com.example.app&reviewId=42")})
    app = FastAPI()
    product_icon.install_product_icon(app, run, offline=offline)
    return TestClient(app, follow_redirects=False)


def test_icon_redirect_uses_exact_package_and_caches_lookup(monkeypatch):
    fetch = AsyncMock(return_value=ICON)
    monkeypatch.setattr(product_icon, "_fetch_icon", fetch)
    with client() as api:
        for _ in range(2):
            response = api.get("/product-icon")
            assert response.status_code == 307
            assert response.headers["location"] == ICON
    fetch.assert_awaited_once_with("com.example.app")


@pytest.mark.parametrize("options", [
    {"offline": True}, {"source": "steam"},
    {"uri": "https://example.com/store/apps/details?id=com.example.app"},
])
def test_unavailable_icons_never_fetch(monkeypatch, options):
    fetch = AsyncMock()
    monkeypatch.setattr(product_icon, "_fetch_icon", fetch)
    with client(**options) as api:
        assert api.get("/product-icon").status_code == 404
    fetch.assert_not_awaited()


@pytest.mark.parametrize("error", [httpx.ConnectError("offline"), TimeoutError(), ValueError()])
def test_lookup_failure_is_cached_and_returns_fallback(monkeypatch, error):
    fetch = AsyncMock(side_effect=error)
    monkeypatch.setattr(product_icon, "_fetch_icon", fetch)
    with client() as api:
        assert api.get("/product-icon").status_code == 404
        assert api.get("/product-icon").status_code == 404
    fetch.assert_awaited_once()


@pytest.mark.parametrize("url, expected", [
    (ICON, ICON), ("https://lh3.ggpht.com/icon", "https://lh3.ggpht.com/icon"),
    ("https://googleusercontent.com.attacker.test/icon", None),
    ("http://play-lh.googleusercontent.com/icon", None), ("javascript:alert(1)", None),
])
def test_only_google_artwork_is_accepted(url, expected):
    parser = product_icon._IconParser()
    parser.feed(f'<meta property="og:image" content="{url}">')
    assert parser.icon == expected
