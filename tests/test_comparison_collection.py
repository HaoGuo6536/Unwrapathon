"""Transport fixtures cover comparison collection, without testing crawler internals."""

import html
import json
from threading import Event

import httpx
import pytest

from unwrapathon.comparison.contracts import EXTRACTOR_VERSION, SCOPE_VERSION
from unwrapathon.comparison.pipeline import Budget, ComparisonFailure
from unwrapathon.comparison.sources import (
    Sources,
    discovery_queries,
    public_target,
    steam_identity,
)
from unwrapathon.comparison.store import ComparisonStore
from unwrapathon.config import Settings


def sdk_response(pools, *, status="completed", prose="", action_status="completed"):
    return {"id": "resp_fixture", "object": "response", "created_at": 1, "model": "gpt-6-luna",
            "status": status, "usage": {"input_tokens": 123, "output_tokens": 17},
            "output": [{"id": f"ws_{index}", "type": "web_search_call", "status": action_status,
                        "action": {"type": "search", "queries": [f"observed query {index}"],
                                   "sources": [{"type": "url", "url": url} for url in pool]}}
                       for index, pool in enumerate(pools)] +
                      [{"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": prose}]}]}


def sdk_factory(handler, calls):
    import openai

    def receive(request):
        calls.append(json.loads(request.content))
        return handler(request)

    def factory(**kwargs):
        assert kwargs["max_retries"] == 0 and 0 < kwargs["timeout"] <= 60
        return openai.OpenAI(api_key="mock-no-network", http_client=httpx.Client(transport=httpx.MockTransport(receive)), **kwargs)
    return factory


class Extractor:
    closed = False
    def extract(self, page):
        return page, "fixture-extractor"
    def close(self):
        self.closed = True


def test_identified_older_post_matches_identity_and_reuses_snapshot(tmp_path):
    item = {"gid": "123", "url": "https://store.steampowered.com/news/app/20/view/123",
            "feedname": "steam_community_announcements", "is_external_url": True, "date": 100,
            "title": "Old beta", "contents": "[h2]Stamina[/h2]Players reported exhaustion after dodging. "
            "We reduced the stamina cost from 20 to 15. This change is only in the beta branch."}
    calls = []
    def fetch(url, budget):
        calls.append(url)
        return json.dumps({"appnews": {"appid": 20, "newsitems": [item]}}).encode(), url
    store = ComparisonStore(tmp_path)
    lead = {"url": item["url"], "publishedDate": "2020-01-01T00:00:00Z"}
    with Sources(store, Budget(Event()), fetch=fetch, extractor=Extractor()) as source:
        doc = source.retrieve(lead)
        assert doc.publisher == "developer" and doc.published_at == 100
        assert doc.release_at is None and doc.branch is None
        assert "enddate=" in calls[0] and "maxlength=0" in calls[0]
        repeated = source.document(doc.app_id, doc.url, doc.title, doc.text,
                                   json.dumps({"appnews": {"appid": 20, "newsitems": [item]}}).encode(),
                                   doc.publisher_basis, doc.extractor_version, doc.published_at)
        assert repeated.fetched_at == doc.fetched_at
        # A complete developer-feed note can legitimately contain one short fix.
        item["contents"] = "Fixed failing to launch on Linux."
        source.news_apps.clear()
        short = source.retrieve(lead)
        assert short.text == item["contents"]
        source.news_apps.clear()
        item["contents"] = ""
        with pytest.raises(ComparisonFailure, match="published developer note"):
            source.retrieve(lead)

    # Real legacy API URLs carry a feed gid, not an event/announcement gid. Resolve
    # only an observed single item or explicit observed fragment, without touching CDN.
    from types import SimpleNamespace
    observed = "https://store.steampowered.com/news/posts/?appids=20&enddate=200"
    original_url = "https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/456"
    page = ('<div id="post_456"><div class="newsPostBlock steam_community_announcements">'
            '<img class="capsule" src="https://cdn.example/steam/apps/20/capsule.jpg">'
            f'<div class="posttitle"><a href="{original_url}">Identified note</a></div></div></div>')
    feed_item = {**item, "gid": "456", "url": original_url, "date": 150,
                 "contents": "Kills activate slow time during combat."}
    response = {"appnews": {"appid": 20, "newsitems": [feed_item]}}
    calls.clear()

    def observed_fetch(url, budget):
        calls.append(url)
        assert "externalpost" not in url, "A dead legacy CDN must never be fetched"
        return (json.dumps(response).encode() if "ISteamNews" in url else page.encode()), url

    with Sources(store, Budget(Event()), fetch=observed_fetch, extractor=Extractor()) as source:
        doc = source.retrieve({"url": observed})
        assert doc.url == original_url and doc.published_at == 150 and doc.app_id == 20
        assert doc.text == feed_item["contents"] and "456" in doc.publisher_basis
        assert doc.extractor_version == "steam-observed-feed-item-v1"
        assert len(calls) == 2
        store.validate_result({"documents": [doc.model_dump()], "source_manifest": {doc.source_id: doc.text_hash}})
        proofs = list((store.cache / "steam-news-locators").glob("*.json"))
        proof = json.loads(proofs[0].read_bytes())
        assert proof["gid"] == "456" and proof["date"] == 150 and proof["url"] == original_url
        with pytest.raises(ComparisonFailure, match="already used"):
            source.retrieve({"url": observed})
        for patch in ({"gid": "999"}, {"feedname": "press"}, {"url": original_url + "9"},
                      {"date": 201}, {"contents": ""}):
            source.news_apps.clear()
            response["appnews"]["newsitems"] = [{**feed_item, **patch}]
            with pytest.raises(ComparisonFailure, match="absent or mismatched"):
                source.retrieve({"url": observed})
        source.news_apps.clear()
        response["appnews"] = {"appid": 30, "newsitems": [feed_item]}
        with pytest.raises(ComparisonFailure, match="absent or mismatched"):
            source.retrieve({"url": observed})
        response["appnews"] = {"appid": 20, "newsitems": [feed_item]}
        page += page.replace("456", "789")
        source.news_apps.clear()
        before = len(calls)
        with pytest.raises(ComparisonFailure, match="exactly one"):
            source.retrieve({"url": observed})
        assert len(calls) == before + 1  # ambiguity never chooses the first/latest note
        doc = source.retrieve({"url": observed + "#post_456"})
        assert doc.url == original_url
        with pytest.raises(ComparisonFailure, match="exactly one"):
            source.retrieve({"url": observed + "#post_999"})

    # Runtime discovery obtains the locator from an observed result/page, not gold.
    with Sources(store, Budget(Event()), fetch=observed_fetch, extractor=Extractor()) as source:
        source.search_batch = lambda *args: [{"call_id": "ws_observed", "queries": ["observed"],
            "retained_results": [{"url": observed + "#post_456"}]}]
        profile = SimpleNamespace(mechanic="kill-triggered slow time", context="combat", symptom="Repeated slow time",
            observed_behavior="Kills sustain slow time", scope_version=SCOPE_VERSION, extractor_version=EXTRACTOR_VERSION,
            detail_basis="review", developer_context="", eligibility="mechanics_balance", specificity="specific")
        docs, coverage, _ = source.collect(profile, "", [10])
        assert len(docs) == 1 and docs[0].url == original_url and coverage["document_targets"] == 1


def test_missing_identified_post_uses_specific_page_never_recent_substitute(tmp_path):
    calls = []
    def fetch(url, budget):
        calls.append(url)
        if "ISteamNews" in url:
            return b'{"appnews":{"appid":20,"newsitems":[{"gid":"999","contents":"unrelated"}]}}', url
        event = {"gid": "122", "appid": 20, "published": 1, "hidden": 0, "build_id": 1234,
                 "build_branch": "beta", "announcement_body": {"gid": "123", "headline": "Old note",
                    "posttime": 99, "body": "Specific old note about difficulty. " * 5}}
        page = '<div data-partnereventstore="' + html.escape(json.dumps([event]), quote=True) + '"></div>'
        return page.encode(), url
    extractor = Extractor()
    with Sources(ComparisonStore(tmp_path), Budget(Event()), fetch=fetch, extractor=extractor) as source:
        doc = source.retrieve({"url": "https://store.steampowered.com/news/app/20/view/123",
                               "publishedDate": "2020-01-01", "title": "Old note"})
        assert "Specific old note" in doc.text and len(calls) == 2
        assert doc.version == "Steam build 1234" and doc.branch == "beta" and doc.published_at == 99
        with pytest.raises(ComparisonFailure, match="identity"):
            source.retrieve({"url": "https://press.example/game-patch"})
    assert extractor.closed
    # A Steam navigation shell or unrelated adjacent event must never become evidence.
    from unwrapathon.comparison.sources import steam_event
    assert steam_event('<div data-initialEvents="[]"></div>', 20, "123") is None
    raw, _ = fetch("https://steamcommunity.com/games/20/announcements/detail/123", None)
    assert steam_event(raw.decode(), 30, "123") is None
    assert steam_event(raw.decode(), 20, "999") is None
    short = raw.decode().replace("Specific old note about difficulty. " * 5, "Fixed failing to launch on Linux.")
    assert steam_event(short, 20, "123")["text"] == "Fixed failing to launch on Linux."


def test_partial_collection_deduplicates_mirrors_and_discloses_failed_truncated_sources(tmp_path):
    """A usable lead must not hide incomplete coverage or multiply mirrored evidence."""
    from types import SimpleNamespace

    urls = [f"https://store.steampowered.com/news/app/20/view/{gid}" for gid in (123, 124, 125)]
    calls, attempts = [], []
    payload = sdk_response([urls[:1], urls[1:2], urls[2:]])
    body = "Players reported dodge stamina limits. We reduced dodge cost.\n" * 3400
    fetched = []

    def fetch(url, budget):
        budget.consume("source_operations")
        fetched.append(url)
        if url == urls[2]:
            raise ComparisonFailure("source_unavailable", "Identified page load failed")
        gid = url.rsplit("/", 1)[1]
        event = {"gid": gid, "appid": 20, "published": 1, "hidden": 0,
                 "announcement_body": {"gid": gid, "headline": "Save update", "body": body}}
        page = '<div data-partnereventstore="' + html.escape(json.dumps([event]), quote=True) + '"></div>'
        return page.encode(), url

    extractor = Extractor()
    budget = Budget(Event(), model_limit=3)
    with Sources(
        ComparisonStore(tmp_path), budget,
        search_client=sdk_factory(lambda request: httpx.Response(200, json=payload), calls),
        fetch=fetch, extractor=extractor, recorder=attempts.append,
    ) as sources:
        documents, coverage, diagnostics = sources.collect(
            SimpleNamespace(symptom="irrelevant symptom " * 100, mechanic="dodge stamina",
                            context="real-time melee combat", observed_behavior="Dodges consume stamina",
                            eligibility="mechanics_balance", specificity="specific", scope_version=SCOPE_VERSION,
                            extractor_version=EXTRACTOR_VERSION, detail_basis="review", developer_context=""), "controller timing", [10],
        )
        from unwrapathon.comparison.search import validate_search_record
        record = sources.search_records[0]
        raw = (sources.store.cache / "search" / (record["response_sha256"] + ".json")).read_bytes()
        validate_search_record(record, raw)
        altered = json.loads(json.dumps(record))
        altered["retained_results"].append({"url": "https://invented.example"})
        with pytest.raises(ValueError, match="metadata changed"):
            validate_search_record(altered, raw)
        for key, replacement in (("model", "invented-served-model"), ("status", "failed"),
                                 ("requested_model", "invented-requested-model")):
            with pytest.raises(ValueError, match="model|status"):
                validate_search_record({**record, key: replacement}, raw)
    assert len(documents) == 1 and documents[0].truncated
    assert documents[0].published_at is None  # absent dates remain unknown
    assert len(documents[0].text) == 200000 and fetched == urls
    assert coverage["candidate_games"] == 1 and coverage["document_targets"] == 3
    assert coverage["fetched_documents"] == 1 and len(coverage["queries"]) == 3
    assert coverage["provider_internal_counts_known"] is False
    assert budget.counts == {"source_operations": 3, "model_requests": 1, "search_requests": 1,
                             "search_tool_calls": 3, "input_tokens": 123, "output_tokens": 17}
    assert len(calls) == 1 and calls[0]["max_tool_calls"] == 3
    assert calls[0]["tool_choice"] == "required"
    assert calls[0]["tools"] == [{"type": "web_search", "external_web_access": True}]
    assert calls[0]["include"] == ["web_search_call.action.sources"]
    assert json.loads(calls[0]["input"])["developer_refinement"] == "controller timing"
    assert len(attempts) == 1 and attempts[0]["record_kind"] == "web_search"
    assert attempts[0]["response_sha256"] == record["response_sha256"]
    assert any("Duplicate/mirrored" in item for item in diagnostics)
    assert any("text-size limit" in item for item in diagnostics)
    assert any("page load failed" in item for item in diagnostics)
    assert extractor.closed
    budget.consume("model_requests")
    budget.consume("model_requests")
    with pytest.raises(ComparisonFailure, match="limit"):
        budget.consume("model_requests")

    # All three bounded result lists get an opportunity before admitting five games.
    # Over-cap new apps do not prevent a later target for an already admitted game.
    searches, fetched = [], []
    pools = [[f"https://store.steampowered.com/news/app/{app}/view/123" for app in range(start, start + 10)]
             for start in (20, 30, 40)]
    pools[0][-1] = "https://store.steampowered.com/news/app/20/view/999"

    def search_response(request):
        return httpx.Response(200, json=sdk_response(pools))

    def allocated_fetch(url, budget):
        assert len(searches) == 1
        budget.consume("source_operations")
        app, gid = steam_identity(url)
        fetched.append((app, gid))
        event = {"gid": gid, "appid": app, "published": 1, "hidden": 0,
                 "announcement_body": {"gid": gid, "headline": "Dodge rule",
                                       "body": f"Game {app} note {gid}: dodging consumes stamina."}}
        return ('<div data-partnereventstore="' + html.escape(json.dumps([event])) + '"></div>').encode(), url

    profile = SimpleNamespace(mechanic="dodge stamina", context="real-time melee combat; genre unknown",
        observed_behavior="long prose must not enter the query " * 30, symptom="generic dissatisfaction",
        eligibility="mechanics_balance", specificity="specific", scope_version=SCOPE_VERSION,
        extractor_version=EXTRACTOR_VERSION, detail_basis="review", developer_context="")
    for query in discovery_queries(profile, "Preserve resource longevity and economic returns, not an assumed price rule."):
        assert "resource longevity economic returns" in query
        assert "unknown" not in query and "assumed" not in query and len(query.split()) <= 25
    with Sources(
        ComparisonStore(tmp_path / "allocated"), Budget(Event(), model_limit=3), search_client=sdk_factory(search_response, searches),
        fetch=allocated_fetch, extractor=Extractor(),
    ) as sources:
        docs, coverage, diagnostics = sources.collect(profile, "", [10])
    assert [doc.app_id for doc in docs] == [20, 30, 40, 21, 31, 20]
    assert coverage["candidate_games"] == 5 and coverage["document_targets"] == 6
    assert len(searches) == 1 and len(fetched) == 6
    assert "Candidate-game or document-target limit reached" in diagnostics


def test_search_failure_is_not_no_match_and_request_budget_is_hard(tmp_path):
    from unwrapathon.comparison.search import OpenAILeadSearch, validate_search_record

    good = "https://store.steampowered.com/news/app/20/view/123"
    invalid = ["http://example.com/x", "https://user@example.com/x", "https://127.0.0.1/x",
               "https://[::1]/x", "https://localhost/x", "https://example.com:444/x", "file:///tmp/x"]
    response = sdk_response([[*invalid, good, good] + [f"https://example.com/{i}" for i in range(20)]],
                            prose="https://invented.example/not-a-tool-source")
    calls, records = [], []
    store = ComparisonStore(tmp_path)
    budget = Budget(Event(), model_limit=3)
    search = OpenAILeadSearch(Settings(), store, budget,
        client_factory=sdk_factory(lambda request: httpx.Response(200, json=response), calls))
    batches = search.search({"mechanic": "stamina"}, records)
    assert len(batches[0]["retained_results"]) == 10
    assert batches[0]["retained_results"][0] == {"url": good}
    assert all(x["url"] not in invalid and "invented" not in x["url"] for x in records[0]["retained_results"])
    with pytest.raises(ComparisonFailure, match="search_requests"):
        search.search({}, records)
    assert len(calls) == 1 and budget.counts["model_requests"] == 1
    assert budget.counts["source_operations"] == 0

    for index, broken in enumerate([sdk_response([], prose=good), sdk_response([invalid], prose=good),
                                   sdk_response([[good]], action_status="failed"),
                                   sdk_response([[good]] * 4), sdk_response([[good]], status="incomplete"),
                                   {**sdk_response([[good]]), "error": {"code": "server_error"}}]):
        calls, records, attempts = [], [], []
        search = OpenAILeadSearch(Settings(), store, Budget(Event(), model_limit=3), recorder=attempts.append,
            client_factory=sdk_factory(lambda request, broken=broken: httpx.Response(200, json=broken), calls))
        with pytest.raises(ComparisonFailure):
            search.search({"fixture": index}, records)
        assert len(calls) == 1 and records[0]["error"] and len(attempts) == 1
        assert search.budget.counts["input_tokens"] == 123 and search.budget.counts["output_tokens"] == 17
        raw = (store.cache / "search" / (records[0]["response_sha256"] + ".json")).read_bytes()
        validate_search_record(records[0], raw)

    calls, records = [], []
    search = OpenAILeadSearch(Settings(), store, Budget(Event(), model_limit=3),
        client_factory=sdk_factory(lambda request: httpx.Response(429, json={"error": {"message": "quota", "type": "rate_limit"}}), calls))
    with pytest.raises(ComparisonFailure) as error:
        search.search({}, records)
    assert error.value.reason == "search_rate_limited" and len(calls) == 1
    assert records[0]["actions"] == [] and records[0]["retained_results"] == []
    raw = (store.cache / "search" / (records[0]["response_sha256"] + ".json")).read_bytes()
    validate_search_record(records[0], raw)
    assert json.loads(raw)["error"]["message"] == "quota"
    with pytest.raises(ValueError, match="Unsupported"):
        validate_search_record({"query": "old", "engine_failures": []}, b'{}')

    # Non-JSON errors retain their actual bytes; a timeout retains an attempt with
    # unavailable usage, rather than pretending a provider response existed.
    def timeout(request):
        raise httpx.ReadTimeout("mock timeout", request=request)

    for handler in (lambda request: httpx.Response(503, text="upstream unavailable"),
                    lambda request: httpx.Response(200, content=b'null', headers={"Content-Type": "application/json"}), timeout):
        calls, records, attempts = [], [], []
        search = OpenAILeadSearch(Settings(), store, Budget(Event(), model_limit=3), recorder=attempts.append,
                                 client_factory=sdk_factory(handler, calls))
        with pytest.raises(ComparisonFailure):
            search.search({}, records)
        assert len(calls) == len(attempts) == 1 and records[0]["usage_available"] is False
        raw = ((store.cache / "search" / (records[0]["response_sha256"] + ".json")).read_bytes()
               if records[0]["response_sha256"] else None)
        validate_search_record(records[0], raw)

    # Cancel/deadline/cap gates stop before any SDK request. No automatic retry.
    for kind in ("cancelled", "deadline", "model_cap"):
        calls, records = [], []
        budget = Budget(Event())
        if kind == "cancelled":
            budget.cancelled.set()
        elif kind == "deadline":
            budget.deadline = 0
        else:
            budget.counts["model_requests"] = 2
        search = OpenAILeadSearch(Settings(), store, budget,
            client_factory=sdk_factory(lambda request: httpx.Response(200, json=response), calls))
        with pytest.raises(ComparisonFailure):
            search.search({}, records)
        assert calls == [] and records == []
    budget = Budget(Event())
    budget.counts["source_operations"] = 24
    with pytest.raises(ComparisonFailure, match="source_operations"):
        budget.consume("source_operations")


def test_public_transport_rejects_private_resolution_and_cross_app_redirect(tmp_path, monkeypatch):
    for url in ("http://example.com/", "https://user@example.com/", "https://example.com:444/", "file:///tmp/x"):
        with pytest.raises(ComparisonFailure):
            public_target(url, resolver=lambda *a, **k: [])
    for address in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "::1"):
        with pytest.raises(ComparisonFailure):
            public_target("https://example.com/", resolver=lambda *a, address=address, **k: [(None, None, None, None, (address, 443))])
    assert steam_identity("https://store.steampowered.com/news/app/20/view/123") == (20, "123")
    with Sources(ComparisonStore(tmp_path), Budget(Event()), extractor=Extractor(),
                 fetch=lambda *a: (b"x", "https://store.steampowered.com/news/app/30/view/123")) as source, pytest.raises(
                     ComparisonFailure, match="changed the app",
                 ):
        source.retrieve({"url": "https://store.steampowered.com/news/app/20/view/123"})
    # The actual transport validates redirect destinations before making a second connection.
    from unwrapathon.comparison.sources import fetch_public
    connections = []
    class Connection:
        def __init__(self, host, *args):
            connections.append(host)
        def request(self, *args, **kwargs):
            pass
        def getresponse(self):
            return self
        status = 302
        def getheader(self, name):
            return "http://127.0.0.1:9999/private"
        def close(self):
            pass
    monkeypatch.setattr("unwrapathon.comparison.sources.PinnedHTTPS", Connection)
    monkeypatch.setattr("unwrapathon.comparison.sources.resolve_bounded",
                        lambda *args: [(None, None, None, None, ("8.8.8.8", 443))])
    with pytest.raises(ComparisonFailure, match="public HTTPS"):
        fetch_public("https://example.com/note", Budget(Event()))
    assert connections == ["example.com"]
    cancelled = Event()
    cancelled.set()
    with pytest.raises(ComparisonFailure, match="cancelled"):
        fetch_public("https://example.com/note", Budget(cancelled))
    assert connections == ["example.com"]


def test_official_developer_association_is_pinned_not_taken_from_search(tmp_path):
    store = ComparisonStore(tmp_path)
    metadata = json.dumps({"20": {"success": True, "data": {"name": "Other®\u00a0Game™", "website": "https://developer.example"}}}).encode()
    page = b'<title>Actual beta note</title><p>Other Game players reported stamina exhaustion. We reduced dodge cost from 20 to 15 for beta users.</p>'
    canonical_host = "developer.example"
    def fetch(url, budget):
        if "appdetails" in url:
            return metadata, url
        return page, url.replace("developer.example", canonical_host)
    with Sources(store, Budget(Event()), fetch=fetch, extractor=Extractor()) as source:
        identity = source.official_app(20)
        doc = source.retrieve({"url": "https://developer.example/beta", "title": "Invented title", "publishedDate": "2020-01-01"},
                              official=(20, identity))
        assert doc.title == "Actual beta note" and doc.published_at is None
        result = {"documents": [doc.model_dump()], "source_manifest": {doc.source_id: doc.text_hash}}
        store.validate_result(result)
        assert doc.text == page.decode()  # Identity normalization must not rewrite evidence.
        with pytest.raises(ComparisonFailure, match="does not identify"):
            source.retrieve({"url": "https://developer.example/beta"}, official=(20, {**identity, "name": "Other Game 2"}))
        with pytest.raises(ComparisonFailure, match="does not identify"):
            source.retrieve({"url": "https://developer.example/beta"}, official=(20, {**identity, "name": " ® ™ "}))
        page = page.replace(b"Other Game", b"Different Game")
        with pytest.raises(ComparisonFailure, match="does not identify"):
            source.retrieve({"url": "https://developer.example/beta"}, official=(20, identity))
        canonical_host = "impostor.example"
        with pytest.raises(ComparisonFailure, match="official domain"):
            source.retrieve({"url": "https://developer.example/beta"}, official=(20, identity))
        (store.cache / "app-identity" / (doc.publisher_identity_hash + ".json")).write_text("{}")
        with pytest.raises((ValueError, KeyError)):
            store.validate_result(result)


def test_missing_browser_is_explicit_and_closes_owned_extractor(tmp_path, monkeypatch):
    """Installed package with a missing browser must fail visibly and release its loop."""
    import sys
    from types import SimpleNamespace

    class UnavailableBrowser:
        closed = False

        def __init__(self, **kwargs):
            self.crawler_strategy = SimpleNamespace(set_hook=lambda *args: None)

        async def start(self):
            raise OSError("Browser executable is absent")

        async def arun(self, **kwargs):
            raise AssertionError("Missing browser must not perform extraction")

        async def close(self):
            self.closed = True

    monkeypatch.setitem(sys.modules, "crawl4ai", SimpleNamespace(
        AsyncWebCrawler=UnavailableBrowser, BrowserConfig=SimpleNamespace,
        CacheMode=SimpleNamespace(BYPASS="bypass"), CrawlerRunConfig=SimpleNamespace,
    ))
    with Sources(ComparisonStore(tmp_path), Budget(Event())) as sources:
        with pytest.raises(ComparisonFailure) as error:
            sources.extractor.extract("<p>Captured official developer note</p>")
        assert error.value.reason == "extraction_unavailable"
        assert "browser is unavailable" in str(error.value)
    assert sources.extractor.crawler.closed and sources.extractor.loop.is_closed()
