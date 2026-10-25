"""Optional Google Play artwork; independent of the offline review snapshot."""

import asyncio
import time
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

import httpx
from fastapi import HTTPException
from fastapi.responses import RedirectResponse

from unwrapathon.ingest.targets import valid_gplay_package


class _IconParser(HTMLParser):
    icon = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("property") == "og:image":
            value = attrs.get("content", "")
            url = urlsplit(value)
            host = url.hostname or ""
            if (url.scheme == "https" and not url.username and not url.password
                    and url.port in {None, 443}
                    and any(host == domain or host.endswith("." + domain)
                            for domain in ("googleusercontent.com", "ggpht.com"))):
                self.icon = value


def _package(run):
    if run.source_type != "app_store":
        return None
    for record in run.records.values():
        try:
            url = urlsplit(record.source_uri)
        except ValueError:
            continue
        ids = parse_qs(url.query).get("id", [])
        if (url.hostname == "play.google.com" and url.path == "/store/apps/details"
                and len(ids) == 1 and valid_gplay_package(ids[0])):
            return ids[0]
    return None


async def _fetch_icon(package):
    async with asyncio.timeout(10):
        async with (
            httpx.AsyncClient(timeout=8, trust_env=False, follow_redirects=False) as client,
            client.stream("GET", "https://play.google.com/store/apps/details",
                          params={"id": package, "hl": "en", "gl": "us"}) as response,
        ):
            response.raise_for_status()
            body = bytearray()
            async for chunk in response.aiter_bytes():
                if len(body) + len(chunk) > 4 * 1024 * 1024:
                    raise ValueError("Google Play page exceeds 4 MB")
                body.extend(chunk)
        parser = _IconParser()
        parser.feed(body.decode("utf-8"))
        return parser.icon


def install_product_icon(app, run, *, offline):
    package = _package(run)
    lock = asyncio.Lock()
    icon, expires = None, 0.0

    @app.get("/product-icon", include_in_schema=False)
    async def product_icon():
        nonlocal icon, expires
        if offline or package is None:
            raise HTTPException(404, "App icon unavailable")
        async with lock:
            if time.monotonic() >= expires:
                try:
                    icon = await _fetch_icon(package)
                except (httpx.HTTPError, TimeoutError, ValueError):
                    icon = None
                # Cache failures too, so missing artwork cannot hammer the store.
                expires = time.monotonic() + 600
        if icon is None:
            raise HTTPException(404, "App icon unavailable")
        return RedirectResponse(icon, headers={"Cache-Control": "private, max-age=600"})
