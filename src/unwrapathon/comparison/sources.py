"""OpenAI tool-source leads and bounded canonical developer-note retrieval.

Public HTTP is DNS-pinned and redirects are revalidated. Crawl4AI receives captured
HTML, with JavaScript and all browser requests disabled: source text cannot navigate
the browser into the LAN. Hosted search responses supply leads, not source evidence.
"""

import asyncio
import html
import http.client
import ipaddress
import json
import queue
import re
import socket
import ssl
import threading
import time
from collections import deque
from datetime import datetime
from html.parser import HTMLParser
from importlib.metadata import version
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit, urlunsplit

from unwrapathon.comparison.contracts import ExternalDocument, discovery_block
from unwrapathon.comparison.pipeline import ComparisonFailure
from unwrapathon.comparison.store import digest
from unwrapathon.config import Settings

MAX_BYTES = 2_000_000


def compact_search_terms(value, limit, *, context=False):
    """Keep supplied terms, without expanding them into inferred mechanics or games."""
    if context:
        value = " ".join(part for part in re.split(r"[.;!?]", value)
                         if not re.search(r"\bunknown\b|not (?:stated|specified|reported)|does not describe", part, re.IGNORECASE))
    stop = {"a", "an", "the", "and", "or", "of", "for", "to", "in", "with", "is", "are", "be", "was", "were", "by", "as",
            "that", "this", "it", "its", "player", "players", "review", "reviewer", "reports", "reported", "describes",
            "described", "context", "focus", "on", "preserve", "explicitly", "stated", "local", "passage", "has", "even",
            "while", "feels", "which", "how", "what", "from", "through", "their", "they", "using", "use"}
    terms = []
    for word in re.findall(r"[^\W_]+(?:[-'][^\W_]+)*", value.casefold()):
        if word not in stop and word not in terms and len(word) <= 48:
            if len(" ".join([*terms, word])) > 96:
                break
            terms.append(word)
    return " ".join(terms[:limit])


def discovery_queries(profile, refinement):
    mechanic = compact_search_terms(profile.mechanic, 10)
    context = compact_search_terms(profile.context, 6, context=True)
    # A clarification's explicitly rejected alternative is not a positive search term.
    clarification = compact_search_terms(re.split(r"[,;]\s*not\b", refinement, maxsplit=1, flags=re.IGNORECASE)[0], 8, context=True)
    core = " ".join(part for part in (mechanic, clarification) if part)
    contextual = " ".join(part for part in (core, context) if part)
    return [f"site:store.steampowered.com/news/app/ {core} update",
            f"site:steamcommunity.com/games/ {contextual} changes",
            f"{core} developer official design explanation"]


def identity_name_text(value):
    """Normalize display marks/spacing for identity checks, never stored evidence."""
    return " ".join(value.translate(str.maketrans("", "", "®™")).casefold().split())


def resolve_bounded(host, port, timeout):
    """The OS resolver has no timeout argument; abandon a stuck DNS query safely."""
    result = queue.Queue(maxsize=1)

    def resolve():
        try:
            result.put(socket.getaddrinfo(host, port, type=socket.SOCK_STREAM))
        except OSError as exc:
            result.put(exc)

    threading.Thread(target=resolve, daemon=True, name="comparison-dns").start()
    try:
        value = result.get(timeout=timeout)
    except queue.Empty:
        raise ComparisonFailure("source_unavailable", "Source DNS resolution timed out") from None
    if isinstance(value, Exception):
        raise ComparisonFailure("source_unavailable", "Source DNS resolution failed") from None
    return value


def public_target(url, resolver=socket.getaddrinfo):
    try:
        parsed = urlsplit(url)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
                or parsed.port not in (None, 443) or any(c in url for c in "\r\n\\")):
            raise ValueError()
        addresses = resolver(parsed.hostname, 443, type=socket.SOCK_STREAM)
        ips = [entry[4][0] for entry in addresses]
        if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips):
            raise ValueError()
        return parsed, ips[0]
    except (ValueError, OSError):
        raise ComparisonFailure("unsafe_source", "Source must resolve exclusively to public HTTPS addresses") from None


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, ip, timeout):
        super().__init__(host, timeout=timeout, context=ssl.create_default_context())
        self.pinned_ip = ip

    def connect(self):
        # Connect to the already validated numeric address; retain TLS hostname validation.
        self.sock = socket.create_connection((self.pinned_ip, self.port), self.timeout)
        self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host)


def fetch_public(url, budget):
    """At most three redirect hops, bounded bytes, no proxy/environment inheritance."""
    for _ in range(4):
        budget.consume("source_operations")
        parsed, ip = public_target(url, resolver=lambda host, port, **kwargs:
                                  resolve_bounded(host, port, budget.remaining(5)))
        conn = PinnedHTTPS(parsed.hostname, ip, budget.remaining(15))
        try:
            path = urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
            conn.request("GET", path, headers={"User-Agent": "UnwrapathonComparison/1.0", "Accept-Encoding": "identity"})
            response = conn.getresponse()
            if response.status in {301, 302, 303, 307, 308}:
                location = response.getheader("Location")
                if not location:
                    raise ComparisonFailure("source_unavailable", "Redirect omitted its destination")
                url = urljoin(url, location)
                continue
            if response.status != 200:
                raise ComparisonFailure("source_unavailable", f"Source returned HTTP {response.status}")
            if response.getheader("Content-Encoding", "identity") != "identity":
                raise ComparisonFailure("source_unavailable", "Unsupported compressed source response")
            length = response.getheader("Content-Length")
            if length and int(length) > MAX_BYTES:
                raise ComparisonFailure("source_too_large", "Source exceeds the 2 MB response limit")
            chunks, total = [], 0
            while True:
                budget.check()
                chunk = response.read(min(65536, MAX_BYTES + 1 - total))
                if not chunk:
                    break
                chunks.append(chunk)
                total += len(chunk)
                if total > MAX_BYTES:
                    raise ComparisonFailure("source_too_large", "Source exceeds the 2 MB response limit")
            return b"".join(chunks), url
        except ComparisonFailure:
            raise
        except (OSError, ValueError, http.client.HTTPException):
            raise ComparisonFailure("source_unavailable", "Canonical source request failed") from None
        finally:
            conn.close()
    raise ComparisonFailure("unsafe_source", "Source redirect limit reached")


def steam_identity(url):
    """Only app-scoped developer news URLs establish identity; press is only a lead."""
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in (None, 443):
        return None
    if parsed.hostname == "store.steampowered.com":
        match = re.fullmatch(r"/news/app/(\d+)/view/(\d+)/?", parsed.path)
    elif parsed.hostname == "steamcommunity.com":
        match = re.fullmatch(r"/games/([A-Za-z0-9_-]+)/announcements/detail/(\d+)/?", parsed.path)
    else:
        match = None
    return (int(match[1]) if match[1].isdigit() else None, match[2]) if match else None


def steam_news_page(url):
    """A dated single-app index is a locator page, never itself note evidence."""
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.hostname != "store.steampowered.com"
            or parsed.path.rstrip("/") != "/news/posts" or parsed.username or parsed.password
            or parsed.port not in (None, 443)):
        return None
    query = parse_qs(parsed.query, keep_blank_values=True)
    if set(query) - {"appids", "enddate", "l"}:
        return None
    if any(len(query.get(key, [])) != 1 or not query[key][0].isdigit()
           or int(query[key][0]) <= 0 for key in ("appids", "enddate")):
        return None
    return int(query["appids"][0]), int(query["enddate"][0])


def steam_feed_gid(url):
    """Recognize a reference only; legacy CDN links are never requested here."""
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.hostname != "steamstore-a.akamaihd.net"
            or parsed.username or parsed.password or parsed.port not in (None, 443)
            or parsed.query or parsed.fragment):
        return None
    match = re.fullmatch(r"/news/externalpost/steam_community_announcements/(\d+)", parsed.path)
    return match[1] if match else None


def steam_news_locators(page, app_id):
    """Read explicit item anchors inside same-app developer blocks; no guessed IDs."""
    class Posts(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.current, self.depth, self.items = None, 0, []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "div":
                match = re.fullmatch(r"post_(\d+)", attrs.get("id", ""))
                if match and self.current is None:
                    self.current = {"gid": match[1], "developer": False, "app": False, "urls": []}
                    self.depth = 0
                if self.current is not None:
                    self.depth += 1
                    if "steam_community_announcements" in attrs.get("class", "").split():
                        self.current["developer"] = True
            if self.current is None:
                return
            if tag == "img" and "capsule" in attrs.get("class", "").split():
                image_path = urlsplit(attrs.get("src", "")).path
                self.current["app"] = bool(re.search(rf"/apps/{app_id}/", image_path))
            if tag == "a" and steam_feed_gid(attrs.get("href", "")) == self.current["gid"]:
                self.current["urls"].append(attrs["href"])

        def handle_endtag(self, tag):
            if tag == "div" and self.current is not None:
                self.depth -= 1
                if self.depth == 0:
                    item = self.current
                    if item["developer"] and item["app"] and len(set(item["urls"])) == 1:
                        self.items.append({"app_id": app_id, "gid": item["gid"], "url": item["urls"][0]})
                    self.current = None

    parser = Posts()
    parser.feed(page)
    return list({item["gid"]: item for item in parser.items}.values())


class TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.hidden = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.hidden += 1
        if tag in {"p", "br", "div", "li", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"}:
            self.hidden = max(0, self.hidden - 1)
        if tag in {"p", "div", "li", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def steam_text(content):
    # Preserve paragraph/heading context while stripping deterministic Steam BBCode/HTML.
    content = re.sub(r"\[/?(?:h[1-6]|list|\*|p)(?:=[^\]]*)?\]", "\n", content, flags=re.IGNORECASE)
    content = re.sub(r"\[/?(?:b|i|u|strike|url|quote|code|img|previewyoutube|table|tr|td|th)(?:=[^\]]*)?\]", "", content, flags=re.IGNORECASE)
    parser = TextParser()
    parser.feed(content)
    return "\n\n".join(re.sub(r"[ \t]+", " ", part).strip() for part in re.split(r"\n+", "".join(parser.parts)) if part.strip())


def page_title(page):
    match = re.search(r"<title\b[^>]*>(.*?)</title>", page, re.IGNORECASE | re.DOTALL)
    return html.unescape(re.sub(r"<[^>]+>", "", match[1])).strip() if match else ""


def steam_event(page, app_id, post_id):
    """Match Steam's embedded event/announcement identities, never a neighbouring post.

    Steam's news-feed gid, event gid and announcement gid are different identifiers.
    Only an explicit link in the captured structured payload connects them.
    """
    class Events(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.events = []

        def handle_starttag(self, tag, attrs):
            for key, value in attrs:
                if key.lower() in {"data-initialevents", "data-partnereventstore"}:
                    try:
                        parsed = json.loads(value)
                        if isinstance(parsed, list):
                            self.events.extend(item for item in parsed if isinstance(item, dict))
                    except (ValueError, TypeError):
                        pass

    parser = Events()
    parser.feed(page)
    for event in parser.events:
        announcement = event.get("announcement_body") or {}
        if (str(event.get("gid")) != post_id and str(announcement.get("gid")) != post_id):
            continue
        candidate_app = event.get("appid")
        if (not isinstance(candidate_app, int) or candidate_app <= 0
                or (app_id is not None and candidate_app != app_id)
                or event.get("hidden") or not event.get("published") or announcement.get("hidden")):
            continue
        text = steam_text(announcement.get("body", ""))
        # Complete identity-verified notes may be a single sentence (Portal 2's
        # Linux launch fix, for example). Length is not a provenance check.
        if not text.strip():
            continue
        return {"app_id": candidate_app, "text": text, "title": announcement.get("headline") or event.get("event_name", ""),
                "published_at": announcement.get("posttime"), "branch": event.get("build_branch") or None,
                "version": f"Steam build {event['build_id']}" if event.get("build_id") else None,
                "event_id": str(event.get("gid")), "announcement_id": str(announcement.get("gid"))}
    return None


class CrawlExtractor:
    def __init__(self, budget):
        self.budget, self.crawler, self.loop = budget, None, None
        self.blocked_requests = 0

    async def _extract(self, html_text):
        try:
            from crawl4ai import (
                AsyncWebCrawler,
                BrowserConfig,
                CacheMode,
                CrawlerRunConfig,
            )
        except ImportError:
            raise ComparisonFailure("extraction_unavailable", "Install the optional comparison dependencies and Crawl4AI browser") from None
        if self.crawler is None:
            self.crawler = AsyncWebCrawler(config=BrowserConfig(
                headless=True, java_script_enabled=False, ignore_https_errors=False,
                light_mode=True, verbose=False,
                extra_args=["--disable-background-networking", "--disable-component-update", "--disable-sync"],
            ))

            async def protect(page, context, **kwargs):
                async def deny(route):
                    self.blocked_requests += 1
                    await route.abort()
                await context.route("**/*", deny)
                return page

            self.crawler.crawler_strategy.set_hook("on_page_context_created", protect)
            try:
                await self.crawler.start()
            except Exception:  # noqa: BLE001 -- third-party browser setup failures become a visible setup state.
                raise ComparisonFailure("extraction_unavailable", "Crawl4AI browser is unavailable; run the documented local setup") from None
        result = await self.crawler.arun(url="raw:" + html_text, config=CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS, page_timeout=int(self.budget.remaining(15) * 1000),
            word_count_threshold=0, excluded_tags=["script", "style", "nav", "footer", "header"],
            exclude_external_images=True, remove_overlay_elements=False, verbose=False,
        ))
        if not result.success:
            raise ComparisonFailure("source_unavailable", "Crawl4AI could not extract the captured page")
        text = result.markdown.raw_markdown if hasattr(result.markdown, "raw_markdown") else str(result.markdown or "")
        return text.strip(), "crawl4ai-" + version("crawl4ai") + ":raw-html-js-off-network-denied-v1"

    def extract(self, html_text):
        if self.loop is None:
            self.loop = asyncio.new_event_loop()
        try:
            return self.loop.run_until_complete(asyncio.wait_for(self._extract(html_text), self.budget.remaining(25)))
        except ComparisonFailure:
            raise
        except Exception:  # noqa: BLE001 -- isolate browser/runtime failures from the hub.
            raise ComparisonFailure("extraction_unavailable", "Local Crawl4AI extraction failed or timed out") from None

    def close(self):
        if self.loop:
            try:
                if self.crawler:
                    self.loop.run_until_complete(asyncio.wait_for(self.crawler.close(), 5))
            finally:
                self.loop.close()


class Sources:
    def __init__(self, store, budget, *, fetch=fetch_public, search_client=None, extractor=None, settings=None, recorder=None):
        self.store, self.budget, self.fetch = store, budget, fetch
        self.search_client = search_client
        self.settings, self.recorder = settings or Settings(), recorder
        self.extractor = extractor or CrawlExtractor(budget)
        self.news_apps = set()
        self.official_apps = {}
        self.search_records = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.extractor.close()

    def search_batch(self, profile, refinement, current_apps):
        from unwrapathon.comparison.search import OpenAILeadSearch
        payload = {"problem": {key: getattr(profile, key) for key in
                   ("symptom", "mechanic", "context", "observed_behavior", "eligibility", "detail_basis")},
                   "developer_refinement": refinement,
                   "developer_context": getattr(profile, "developer_context", ""),
                   "unknowns": getattr(profile, "unknowns", []),
                   "current_app_ids": sorted(current_apps), "query_hints": discovery_queries(profile, refinement)}
        return OpenAILeadSearch(self.settings, self.store, self.budget, recorder=self.recorder,
                                client_factory=self.search_client).search(payload, self.search_records)

    def official_app(self, app_id):
        if app_id not in self.official_apps:
            # Steam's own store association, never an authorship claim supplied by search.
            self.official_apps[app_id] = None
            url = "https://store.steampowered.com/api/appdetails?" + urlencode({"appids": app_id, "l": "english"})
            raw, _ = self.fetch(url, self.budget)
            try:
                entry = json.loads(raw).get(str(app_id), {})
                data = entry.get("data", {}) if entry.get("success") else {}
                website = data.get("website", "")
                parsed = urlsplit(website)
                name = data.get("name", "").strip()
                if parsed.scheme in {"http", "https"} and parsed.hostname and len(name) >= 3:
                    self.official_apps[app_id] = {"host": parsed.hostname.lower().removeprefix("www."),
                                                  "name": name, "metadata_hash": digest(raw)}
                    self.store._immutable(self.store.cache / "app-identity" / (digest(raw) + ".json"), raw)
            except (ValueError, TypeError, AttributeError):
                pass
        return self.official_apps[app_id]

    def retrieve(self, lead, *, official=None):
        url = lead["url"]
        if steam_news_page(url) is not None:
            return self.retrieve_feed_note(url)
        identity = steam_identity(url)
        if official is not None:
            app_id, association = official
            raw, canonical = self.fetch(url, self.budget)
            host = (urlsplit(canonical).hostname or "").lower().removeprefix("www.")
            if host != association["host"]:
                raise ComparisonFailure("unverified_publisher", "Developer-page redirect left the Steam-listed official domain")
            page = raw.decode("utf-8", errors="replace")
            text, extractor_version = self.extractor.extract(page)
            game_name = identity_name_text(association["name"])
            if (sum(char.isalnum() for char in game_name) < 3
                    or game_name not in identity_name_text(text)):
                raise ComparisonFailure("unverified_publisher", "Official-domain page does not identify this game")
            return self.document(app_id, canonical, page_title(page), text, raw,
                f"Steam appdetails identifies official domain; page names {association['name']}; metadata {association['metadata_hash']}",
                extractor_version, publisher_identity_hash=association["metadata_hash"])
        if identity is None:
            raise ComparisonFailure("unverified_publisher", "Lead lacks an independently established Steam app/developer identity")
        app_id, gid = identity
        # Query only for an explicitly dated discovered item; never substitute recent posts.
        date = lead.get("publishedDate")
        try:
            timestamp = datetime.fromisoformat(str(date)).timestamp() if date else None
        except ValueError:
            timestamp = None
        if app_id is not None and timestamp is not None and app_id not in self.news_apps:
            self.news_apps.add(app_id)
            params = urlencode({"appid": app_id, "enddate": int(timestamp) + 86400,
                                "count": 20, "maxlength": 0, "feeds": "steam_community_announcements"})
            try:
                raw, _ = self.fetch("https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?" + params, self.budget)
                news = json.loads(raw).get("appnews", {})
                if int(news.get("appid", 0)) == app_id:
                    for item in news.get("newsitems", []):
                        item_identity = steam_identity(item.get("url", ""))
                        if (item_identity == identity
                                and item.get("feedname") == "steam_community_announcements"):
                            text = steam_text(item.get("contents", ""))
                            return self.document(app_id, url, item.get("title", ""), text, raw,
                                "Steam app-scoped developer announcements feed; identified post matched",
                                "steam-news-bbcode-html-v1", item.get("date"), verified_steam=True)
            except (ValueError, TypeError, ComparisonFailure) as exc:
                if isinstance(exc, ComparisonFailure) and exc.reason in {"cancelled", "budget_exhausted", "unsafe_source"}:
                    raise
        raw, canonical = self.fetch(url, self.budget)
        canonical_identity = steam_identity(canonical)
        if (canonical_identity is None or canonical_identity[1] != gid
                or (app_id is not None and canonical_identity[0] not in {None, app_id})):
            raise ComparisonFailure("unverified_publisher", "Redirect changed the app or identified announcement")
        page = raw.decode("utf-8", errors="replace")
        event = steam_event(page, app_id if app_id is not None else canonical_identity[0], gid)
        if event:
            return self.document(event["app_id"], canonical, event["title"], event["text"], raw,
                f"Steam embedded published developer event {event['event_id']} / announcement {event['announcement_id']}; app identity matched",
                "steam-embedded-event-bbcode-v1", event["published_at"], version=event["version"], branch=event["branch"],
                verified_steam=True)
        # Empty event payloads are missing/invalid notes, not a license to cite a news hub's navigation.
        raise ComparisonFailure("source_unavailable", "Captured Steam page did not contain the identified published developer note")

    def retrieve_feed_note(self, observed_url):
        """Authenticate one observed feed item through Steam, without its legacy CDN."""
        app_id, enddate = steam_news_page(observed_url)
        parsed = urlsplit(observed_url)
        fragment = re.fullmatch(r"post_(\d+)", parsed.fragment) if parsed.fragment else None
        if parsed.fragment and fragment is None:
            raise ComparisonFailure("unverified_publisher", "Steam news fragment does not identify an observed post")
        page_url = urlunsplit(parsed._replace(fragment=""))
        page_raw, canonical = self.fetch(page_url, self.budget)
        if steam_news_page(canonical) != (app_id, enddate):
            raise ComparisonFailure("unverified_publisher", "Steam locator redirect changed app or date")
        locators = steam_news_locators(page_raw.decode("utf-8", errors="replace"), app_id)
        if fragment:
            locators = [item for item in locators if item["gid"] == fragment[1]]
        if len(locators) != 1:
            raise ComparisonFailure("source_unavailable", "Steam news page does not identify exactly one developer note")
        locator = locators[0]
        if app_id in self.news_apps:
            raise ComparisonFailure("source_unavailable", "Date-targeted Steam lookup already used for this app")
        self.news_apps.add(app_id)
        params = urlencode({"appid": app_id, "enddate": enddate, "count": 20,
                            "maxlength": 0, "feeds": "steam_community_announcements"})
        api_url = "https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?" + params
        raw, final_api = self.fetch(api_url, self.budget)
        if final_api != api_url:
            raise ComparisonFailure("unverified_publisher", "Steam structured source changed its endpoint")
        try:
            news = json.loads(raw)["appnews"]
            items = [item for item in news.get("newsitems", []) if str(item.get("gid")) == locator["gid"]]
            if type(news.get("appid")) is not int or news["appid"] != app_id or len(items) != 1:
                raise ValueError()
            item = items[0]
            if (item.get("feedname") != "steam_community_announcements" or item.get("url") != locator["url"]
                    or steam_feed_gid(item["url"]) != locator["gid"]
                    or type(item.get("date")) is not int or not 0 < item["date"] <= enddate
                    or not isinstance(item.get("contents"), str) or not item["contents"].strip()):
                raise ValueError()
        except (ValueError, KeyError, TypeError, AttributeError):
            raise ComparisonFailure("source_unavailable", "Exact observed Steam feed item was absent or mismatched") from None
        text = steam_text(item["contents"])
        basis = (f"Steam app-scoped developer feed; exact observed gid {locator['gid']}; "
                 f"published {item['date']}; structured source {api_url}")
        doc = self.document(app_id, locator["url"], item.get("title", ""), text, raw, basis,
                            "steam-observed-feed-item-v1", item["date"], verified_steam=True)
        # Keep discovery provenance separate from the stable API-backed document identity.
        page_hash = digest(page_raw)
        self.store._immutable(self.store.cache / "steam-news-locators" / (page_hash + ".html"), page_raw)
        proof = {**locator, "observed_url": observed_url, "page_hash": page_hash, "date": item["date"],
                 "api_url": api_url, "api_hash": digest(raw), "source_id": doc.source_id}
        self.store._immutable(self.store.cache / "steam-news-locators" / (digest(proof) + ".json"),
                              json.dumps(proof, sort_keys=True).encode())
        return doc

    def document(self, app_id, url, title, text, raw, basis, extractor, published_at=None, publisher_identity_hash=None,
                 version=None, branch=None, verified_steam=False):
        if not text.strip() or (not verified_steam and len(text.strip()) < 80):
            raise ComparisonFailure("source_unavailable", "Identified note has insufficient substantive text")
        # Preserve an immutable complete bounded extraction; assessment gets separate windows.
        truncated = len(text) > 200000
        text = text[:200000]
        raw_hash, text_hash = digest(raw), digest(text.encode())
        source_id = digest({"url": url, "app": app_id, "raw": raw_hash, "text": text_hash,
                            "extractor": extractor, "publisher_identity": publisher_identity_hash})
        doc = ExternalDocument(source_id=source_id, app_id=app_id, url=url, publisher="developer",
            publisher_basis=basis, title=title, published_at=published_at, fetched_at=time.time(),
            publisher_identity_hash=publisher_identity_hash,
            version=version, branch=branch,
            raw_hash=raw_hash, text_hash=text_hash, text=text, extractor_version=extractor, truncated=truncated)
        # Reusing exactly the same extraction reuses its original capture timestamp too.
        path = self.store.cache / "sources" / source_id / "document.json"
        if path.is_file():
            saved = ExternalDocument.model_validate_json(path.read_text("utf-8"))
            if saved.model_dump(exclude={"fetched_at"}) != doc.model_dump(exclude={"fetched_at"}):
                raise ComparisonFailure("invalid_evidence", "Source identity conflict")
            doc = saved
        self.store.source(doc, raw)
        return doc

    def collect(self, profile, refinement, current_apps):
        if blocked := discovery_block(profile):
            raise ComparisonFailure(*blocked)
        coverage = {"queries": [], "candidate_games": 0, "document_targets": 0, "fetched_documents": 0,
                    "omitted_sections": 0, "browser_requests_blocked": 0,
                    "search_provider": "openai_web_search", "provider_internal_counts_known": False}
        diagnostics, documents, apps, targets, hashes = [], [], set(), set(), set()
        try:
            batches = self.search_batch(profile, refinement, current_apps)
        except ComparisonFailure as exc:
            coverage["search_error"] = exc.reason
            coverage["search_record_sha256"] = [digest(record) for record in self.search_records]
            raise ComparisonFailure(exc.reason, str(exc), details={**exc.details, "coverage": coverage,
                                    "diagnostics": [str(exc)]}) from exc
        queues = [deque(batch["retained_results"]) for batch in batches]
        coverage["search_record_sha256"] = [digest(record) for record in self.search_records]
        coverage["queries"] = [{"call_id": batch["call_id"], "queries": batch["queries"],
                                "results": len(batch["retained_results"])} for batch in batches]
        # Collect searches before admitting games, then interleave their ordered leads.
        # This is allocation, not relevance ranking; no first query owns all five slots.
        leads = []
        while queues:
            leads.extend(queue.popleft() for queue in queues if queue)
            queues = [queue for queue in queues if queue]
        pending, deferred = deque(leads), set()
        while pending:
            lead = pending.popleft()
            self.budget.check()
            url = lead.get("url", "")
            identity = steam_identity(url)
            news_page = steam_news_page(url)
            if identity is None and news_page is not None:
                identity = (news_page[0], "feed:" + str(news_page[1]) + ":" + urlsplit(url).fragment)
            official = None
            if identity is None:
                parsed = urlsplit(url)
                catalog = re.match(r"/app/(\d+)(?:/|$)", parsed.path) if parsed.hostname == "store.steampowered.com" else None
                if catalog and int(catalog[1]) not in current_apps and len(apps) < 5:
                    apps.add(int(catalog[1]))
                    continue  # a catalog page is a lead, never intervention evidence
                host = (parsed.hostname or "").lower().removeprefix("www.")
                if host and parsed.scheme == "https" and host not in {"store.steampowered.com", "steamcommunity.com"}:
                    for candidate in sorted(apps):
                        try:
                            association = self.official_app(candidate)
                            if association and association["host"] == host:
                                official = candidate, association
                                identity = (candidate, urlunsplit(("https", host, parsed.path, parsed.query, "")))
                                break
                        except ComparisonFailure as exc:
                            if exc.reason in {"cancelled", "budget_exhausted"}:
                                raise
                            diagnostics.append(f"Steam app identity unavailable for {candidate}: {exc}")
                if identity is None:
                    # Retry binding once after later observed Steam identities, without
                    # moving every external lead behind all Steam document targets.
                    if host and parsed.scheme == "https" and host not in {"store.steampowered.com", "steamcommunity.com"} and url not in deferred:
                        deferred.add(url)
                        pending.append(lead)
                        continue
                    diagnostics.append("Omitted lead without independently confirmed developer/app identity: " + str(url)[:200])
                    continue
            app_id, _gid = identity
            if app_id in current_apps or identity in targets:
                continue
            if (len(apps) >= 5 and app_id not in apps) or len(targets) >= 8:
                if "Candidate-game or document-target limit reached" not in diagnostics:
                    diagnostics.append("Candidate-game or document-target limit reached")
                if len(targets) >= 8:
                    break
                continue  # Later leads may belong to an already admitted game.
            if app_id is not None:
                apps.add(app_id)
            targets.add(identity)
            try:
                doc = self.retrieve(lead, official=official)
                if doc.app_id in current_apps:
                    diagnostics.append("Excluded the current game after resolving its Steam vanity identity")
                    continue
                apps.add(doc.app_id)
                if doc.text_hash not in hashes:
                    documents.append(doc)
                    hashes.add(doc.text_hash)
                else:
                    diagnostics.append("Duplicate/mirrored source excluded")
                if doc.truncated:
                    diagnostics.append("Source extraction reached the text-size limit")
            except ComparisonFailure as exc:
                if exc.reason in {"cancelled", "budget_exhausted", "extraction_unavailable"}:
                    raise
                diagnostics.append(f"{url}: {exc}")
        coverage.update(candidate_games=len(apps), document_targets=len(targets), fetched_documents=len(documents),
                        browser_requests_blocked=getattr(self.extractor, "blocked_requests", 0))
        return documents, coverage, diagnostics
