"""Store lookup with local ID parsing, bounded network calls and no image content."""

import asyncio
import json
import re
import time
from collections import OrderedDict
from threading import BoundedSemaphore, Thread
from urllib.parse import parse_qs, urlsplit

import httpx
from fastapi import HTTPException

from unwrapathon.ingest.targets import (
    PROTECTED,
    dataset_name,
    valid_gplay_package,
    valid_steam_id,
)
from unwrapathon.report.run_artifact import RunArtifact

# Per store: the popup says which store is down and what still works.
UNAVAILABLE = {"steam": "Steam search is not responding right now. Try again in a minute, "
                        "or paste a store link or ID.",
               "gplay": "Google Play search is not responding right now. Try again in a minute, "
                        "or paste a store link or ID."}


def parse_target(source, query):
    valid = valid_steam_id if source == "steam" else valid_gplay_package
    if valid(query):
        return query
    url = urlsplit(query if "://" in query else "https://" + query)
    if url.scheme not in {"http", "https"} or url.username or url.password or url.port not in {None, 80, 443}:
        return None
    if source == "steam" and url.hostname == "store.steampowered.com":
        match = re.fullmatch(r"/app/([1-9][0-9]*)(?:/[^/]*)?/?", url.path)
        if match:
            return match[1]
    if source == "gplay" and url.hostname == "play.google.com" and url.path == "/store/apps/details":
        ids = parse_qs(url.query).get("id", [])
        if len(ids) == 1 and valid_gplay_package(ids[0]):
            return ids[0]
    return None


class StoreSearch:
    def __init__(self, processed_root, *, offline=False):
        self.root = processed_root
        self.offline = offline
        self.cache = OrderedDict()
        self.ttl = 600
        self.gplay_timeout = 15
        self.steam_timeout = 10
        self.valid_runs = {}
        self.workers = BoundedSemaphore(4)

    async def _gplay(self, q, lang, country):
        # Scraper calls cannot be cancelled. Bound abandoned workers and make them
        # daemons so a stuck third-party request cannot hold up hub shutdown.
        if not self.workers.acquire(blocking=False):
            raise TimeoutError("search workers busy")
        loop = asyncio.get_running_loop()
        result = loop.create_future()

        def deliver(value, error):
            if not result.done():
                if error is not None:
                    result.set_exception(error)
                else:
                    result.set_result(value)

        def worker():
            value, error = None, None
            try:
                from unwrapathon.hub.gplay_search import search

                value = search(q, lang=lang, country=country, n_hits=10)
            except Exception as exc:  # noqa: BLE001 -- deliver third-party failures to the request.
                error = exc
            finally:
                self.workers.release()
            try:
                loop.call_soon_threadsafe(deliver, value, error)
            except RuntimeError:
                pass  # Request timed out and its event loop has already stopped.

        Thread(target=worker, name="hub-store-search", daemon=True).start()
        return await asyncio.wait_for(result, timeout=self.gplay_timeout)

    async def _steam(self, q):
        # HTTPX times out each phase; this deadline also bounds a trickling body.
        async with asyncio.timeout(self.steam_timeout):
            async with (
                httpx.AsyncClient(timeout=10, trust_env=False, follow_redirects=False) as client,
                client.stream("GET", "https://store.steampowered.com/api/storesearch/",
                              params={"term": q, "l": "english", "cc": "US"}) as response,
            ):
                response.raise_for_status()
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    if len(body) + len(chunk) > 1024 * 1024:
                        raise ValueError("store response exceeds 1 MB")
                    body.extend(chunk)
                return json.loads(body)["items"]

    def _exists(self, slug):
        directory = self.root / slug
        target = directory / "run.json"
        try:
            if directory.is_symlink() or target.is_symlink():
                return False
            stat = target.stat()
            signature = stat.st_mtime_ns, stat.st_size
            cached = self.valid_runs.get(slug)
            if cached is None or cached[0] != signature:
                run = RunArtifact.model_validate_json(target.read_text(encoding="utf-8"))
                self.valid_runs[slug] = signature, run.dataset == slug
            return self.valid_runs[slug][1]
        except (OSError, ValueError):
            return False

    def _flags(self, rows):
        # Flags are live, not cached: a successful build must be visible immediately.
        return [{**row, "exists": self._exists(dataset_name(row["source"], [row["app_id"]])),
                 "protected": dataset_name(row["source"], [row["app_id"]]) in PROTECTED} for row in rows]

    async def search(self, source, q, lang="en", country="us"):
        if (source not in {"steam", "gplay"} or not 2 <= len(q) <= 100
                or re.fullmatch(r"[a-z]{2}(-[A-Z]{2})?", lang) is None
                or re.fullmatch(r"[a-z]{2}", country) is None):
            raise HTTPException(422, "Invalid search parameters")
        try:
            target = parse_target(source, q)
        except ValueError:
            target = None
        if target:
            return await asyncio.to_thread(self._flags, [{"source": source, "app_id": target, "title": target}])
        if self.offline:
            raise HTTPException(403, "Offline hub disables name search; paste a store link or ID")
        key = source, q, lang, country
        cached = self.cache.get(key)
        if cached is not None and time.monotonic() - cached[0] < self.ttl:
            self.cache.move_to_end(key)
            return await asyncio.to_thread(self._flags, cached[1])
        try:
            if source == "steam":
                items = await self._steam(q)
            else:
                items = await self._gplay(q, lang, country)
            rows = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                app_id = str(item.get("id")) if source == "steam" else item.get("appId")
                valid = valid_steam_id if source == "steam" else valid_gplay_package
                if not isinstance(app_id, str) or not valid(app_id):
                    continue
                title = item.get("name") if source == "steam" else item.get("title")
                if not isinstance(title, str) or not title.strip():
                    continue
                row = {"source": source, "app_id": app_id, "title": title[:120]}
                if source == "gplay" and item.get("developer"):
                    row["developer"] = str(item["developer"])[:120]
                rows.append(row)
                if len(rows) == 10:
                    break
        except Exception:  # noqa: BLE001 -- third-party scraper exceptions are not an API contract.
            raise HTTPException(502, UNAVAILABLE[source]) from None
        self.cache[key] = time.monotonic(), rows
        self.cache.move_to_end(key)
        while len(self.cache) > 256:
            self.cache.popitem(last=False)
        # Validating a large run.json takes a moment; keep it off the event loop.
        return await asyncio.to_thread(self._flags, rows)
