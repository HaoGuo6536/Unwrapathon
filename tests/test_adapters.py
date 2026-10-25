"""Adapter contracts exercised entirely with local stubs and CSVs."""

import csv
import hashlib
import hmac
import socket
import subprocess
import sys
from datetime import UTC, datetime

import httpx
import pytest
from google_play_scraper import Sort
from google_play_scraper.features.reviews import _ContinuationToken

from unwrapathon.contracts import RawItem, SourceType
from unwrapathon.ingest.adapters.app_store import GooglePlayAdapter
from unwrapathon.ingest.adapters.base import hash_author, load_salt
from unwrapathon.ingest.adapters.steam import SteamAdapter, strip_markup
from unwrapathon.ingest.adapters.twitter_support import TwitterSupportAdapter
from unwrapathon.ingest.adapters.youtube import YouTubeAdapter
from unwrapathon.ingest.cache import write_raw_cache
from unwrapathon.io import read_jsonl
from unwrapathon.paths import raw_path

SALT = b"test-only-salt"
EPOCH = 1760000000.0


@pytest.fixture(autouse=True)
def offline(monkeypatch, tmp_path):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    def blocked(*args, **kwargs):
        raise AssertionError("Network is forbidden in adapter tests")
    monkeypatch.setattr(socket.socket, "connect", blocked)


def review(review_id="r1", timestamp=EPOCH, content="Useful customer feedback text"):
    return {"reviewId": review_id, "userName": "alice_test_user", "userImage": "private-image",
            "content": content, "score": 2, "thumbsUpCount": 3, "appVersion": "1.2",
            "at": datetime.fromtimestamp(timestamp)}


def play_token(token=None):
    return _ContinuationToken(token, "en", "us", Sort.NEWEST.value, 200, None, None)


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_play_review_fields():
    token = play_token("next")
    calls, sleeps = [], []
    def stub(app_id, **kwargs):
        calls.append((app_id, kwargs))
        if len(calls) == 1:
            return [review(), review("r2", EPOCH - 1)], token
        assert kwargs["continuation_token"] is token
        return [review("old", EPOCH - 20), review("unreachable")], play_token("more")
    items = list(GooglePlayAdapter(SALT, stub, sleep_fn=sleeps.append).fetch(
        "com.example", since=EPOCH - 10, lang="fr", country="ca",
    ))
    assert len(calls) == 2 and sleeps == [0.5]
    assert calls[0][1] == {"lang": "fr", "country": "ca", "sort": Sort.NEWEST,
                           "count": 200, "continuation_token": None}
    assert [item.external_id for item in items] == ["r1", "r2"]
    for item in items:
        assert item.source_type == SourceType.APP_STORE
        assert item.source_uri == (
            f"https://play.google.com/store/apps/details?id=com.example&reviewId={item.external_id}"
        )
        assert item.text and item.author_hash and item.source_timestamp
        assert item.metadata["app_id"] == "com.example"
        assert item.metadata["score"] == 2 and item.metadata["thumbsUpCount"] == 3
        assert item.metadata["appVersion"] == "1.2"
        assert isinstance(item.metadata["fetched_at"], float)
        assert item.metadata["adapter_version"] == "1"


def test_play_timestamp_local_naive():
    at = datetime.fromtimestamp(1760000000)
    assert at.tzinfo is None
    adapter = GooglePlayAdapter(SALT, lambda *a, **kw: ([dict(review(), at=at)], play_token()))
    assert next(adapter.fetch("com.example", since=0)).source_timestamp == 1760000000.0


def test_play_empty_first_page_raises():
    calls, sleeps = [], []
    def stub(*args, **kwargs):
        calls.append(kwargs)
        return [], play_token()
    adapter = GooglePlayAdapter(SALT, stub, sleep_fn=sleeps.append)
    with pytest.raises(RuntimeError) as exc:
        list(adapter.fetch("com.example", since=0))
    assert str(exc.value) == (
        "Google Play pull ended early at oldest=None (since=0) after 0 pages"
    )
    assert len(calls) == 4 and sleeps == [5, 15, 45]
    assert all(call["continuation_token"] is None for call in calls)


def test_play_genuine_end_confirmed_with_one_rerequest():
    calls, sleeps = [], []
    def stub(*args, **kwargs):
        calls.append(kwargs)
        assert len(calls) <= 2
        return [review()], play_token()
    adapter = GooglePlayAdapter(SALT, stub, sleep_fn=sleeps.append)
    assert [r.external_id for r in adapter.fetch("app", 0)] == ["r1"]
    assert len(calls) == 2 and calls[1]["continuation_token"] is None and sleeps == [0.5]


def test_play_truncated_page_recovers_on_rerequest():
    # reviews() swallows a failed inner fetch and returns what it had with a None token.
    calls = []
    def stub(*args, **kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            return [review("r1")], play_token()
        if len(calls) == 2:
            assert kwargs["continuation_token"] is None
            return [review("r1"), review("r2")], play_token("next")
        return [review("old", EPOCH - 100)], play_token("more")
    adapter = GooglePlayAdapter(SALT, stub, sleep_fn=lambda _: None)
    assert [r.external_id for r in adapter.fetch("app", EPOCH - 10)] == ["r1", "r2"]
    assert len(calls) == 3


@pytest.mark.parametrize("allow_partial", [False, True])
def test_play_short_rerequest_is_not_a_genuine_end(allow_partial, caplog):
    pages = iter([[review("r1"), review("r2")], [review("r1")]])
    adapter = GooglePlayAdapter(SALT, lambda *a, **kw: (next(pages), play_token()),
                                sleep_fn=lambda _: None, allow_partial=allow_partial)
    if allow_partial:
        assert [r.external_id for r in adapter.fetch("app", 0)] == ["r1", "r2"]
        assert "FALLBACK: Google Play partial pull" in caplog.text
    else:
        with pytest.raises(RuntimeError, match="short re-request"):
            list(adapter.fetch("app", 0))


def test_play_real_reviews_function_can_be_injected(monkeypatch):
    from google_play_scraper import reviews
    from google_play_scraper.features import reviews as reviews_module

    def failing_fetch(*args, **kwargs):
        raise OSError("simulated network failure")
    monkeypatch.setattr(reviews_module, "_fetch_review_items", failing_fetch)
    adapter = GooglePlayAdapter(SALT, reviews, sleep_fn=lambda _: None)
    with pytest.raises(RuntimeError, match="ended early"):
        list(adapter.fetch("app", 0))


@pytest.mark.parametrize("mid_pull", [False, True])
def test_play_empty_page_retries_same_token_and_recovers(mid_pull):
    calls, sleeps = [], []
    token = play_token("next")
    def stub(*args, **kwargs):
        calls.append(kwargs)
        if mid_pull and len(calls) == 1:
            return [review()], token
        if len(calls) == (2 if mid_pull else 1):
            return [], play_token()
        return [review("r2")], play_token()
    adapter = GooglePlayAdapter(SALT, stub, sleep_fn=sleeps.append)
    assert [r.external_id for r in adapter.fetch("app", 0)] == (
        ["r1", "r2"] if mid_pull else ["r2"]
    )
    # The last call is the end-confirmation re-request of the final page.
    assert len(calls) == (4 if mid_pull else 3)
    assert calls[-2]["continuation_token"] is calls[-1]["continuation_token"]
    assert calls[-1]["continuation_token"] is (token if mid_pull else None)
    assert sleeps == ([0.5, 5, 0.5] if mid_pull else [5, 0.5])


def test_play_missing_at_or_score_skipped_and_counted(monkeypatch, caplog):
    monkeypatch.setenv("UNWRAPATHON_LOG_LEVEL", "DEBUG")
    page = [dict(review("no-at"), at=None), dict(review("no-score"), score=None), review()]
    adapter = GooglePlayAdapter(SALT, lambda *a, **kw: (page, play_token()))
    assert [r.external_id for r in adapter.fetch("app", 0)] == ["r1"]
    assert "skipped 2 Google Play reviews with missing at or score" in caplog.text
    assert all(record.levelname == "DEBUG" for record in caplog.records)


@pytest.mark.parametrize("limit, expected", [(None, ["r1", "r2"]), (1, ["r1"]), (0, [])])
def test_play_max_items_and_empty_content(limit, expected):
    calls = []
    def stub(*args, **kwargs):
        calls.append(kwargs)
        return [review("blank", content="  "), review(), review("r2")], play_token()
    adapter = GooglePlayAdapter(SALT, stub)
    assert [r.external_id for r in adapter.fetch("app", 0, max_items=limit)] == expected
    # No limit: the None-token page is re-requested once to confirm the end.
    assert len(calls) == (0 if limit == 0 else 2 if limit is None else 1)


def test_no_raw_username():
    adapter = GooglePlayAdapter(SALT, lambda *a, **kw: ([review()], play_token()))
    assert write_raw_cache("app_store", adapter.fetch("app", 0), "2026-10-21") == 1
    path = raw_path("app_store", "2026-10-21")
    assert b"alice_test_user" not in path.read_bytes()
    assert b"private-image" not in path.read_bytes()
    hashed = read_jsonl(path, RawItem)[0].author_hash
    assert len(hashed) == 64 and all(c in "0123456789abcdef" for c in hashed)
    assert hashed == hmac.new(SALT, b"alice_test_user", hashlib.sha256).hexdigest()
    assert hashed != hash_author("alice_test_user", b"another-salt")


@pytest.mark.parametrize("value", [None, "", "   "])
def test_missing_salt_fails(monkeypatch, value):
    monkeypatch.delenv("AUTHOR_HASH_SALT", raising=False)
    if value is not None:
        monkeypatch.setenv("AUTHOR_HASH_SALT", value)
    with pytest.raises(ValueError, match="AUTHOR_HASH_SALT"):
        load_salt()


def test_load_salt_and_unknown_authors(monkeypatch):
    monkeypatch.setenv("AUTHOR_HASH_SALT", "fixed salt")
    assert load_salt() == b"fixed salt"
    with pytest.raises(ValueError):
        hash_author("alice", b"")


@pytest.mark.parametrize("name", [None, "", "[deleted]", "[removed]", "A Google user"])
def test_unknown_authors_are_not_hashed(name):
    assert hash_author(name, SALT) == ""


def test_csv_fallback_logs_fallback(tmp_path, caplog):
    path = write_csv(tmp_path / "reviews.csv", [
        {"reviewId": "old", "content": "old", "at": "2020-01-01 00:00:00", "score": "1"},
        {"reviewId": "new", "content": "Verbatim café feedback", "at": "2025-10-09 08:53:20",
         "score": "4"},
    ])
    def no_scraper(*args, **kwargs):
        pytest.fail("CSV fallback must not call reviews")
    adapter = GooglePlayAdapter(SALT, no_scraper)
    items = list(adapter.fetch_csv(path, app_id="app", since=EPOCH))
    assert len(items) == 1 and items[0].source_timestamp == EPOCH
    assert items[0].text == "Verbatim café feedback" and items[0].author_hash == ""
    assert items[0].metadata["score"] == 4
    assert sum("FALLBACK:" in message for message in caplog.messages) == 1


def test_csv_optional_fields_offset_and_limit(tmp_path):
    path = write_csv(tmp_path / "reviews.csv", [{
        "reviewId": "r1", "content": "Good review", "at": "2025-10-09T10:53:20+02:00",
        "score": "5", "userName": "alice_test_user", "appVersion": "2",
    }])
    item = next(GooglePlayAdapter(SALT).fetch_csv(path, max_items=1))
    assert item.source_timestamp == EPOCH and item.author_hash == hash_author("alice_test_user", SALT)
    assert item.metadata["appVersion"] == "2"
    assert "alice_test_user" not in item.model_dump_json()


def test_csv_missing_at_or_score_skipped_and_counted(tmp_path, monkeypatch, caplog):
    monkeypatch.setenv("UNWRAPATHON_LOG_LEVEL", "DEBUG")
    row = {"reviewId": "r1", "content": "Good review", "at": "2025-10-09", "score": "5"}
    path = write_csv(tmp_path / "reviews.csv", [dict(row, at=None), dict(row, score=None), row])
    assert len(list(GooglePlayAdapter(SALT).fetch_csv(path))) == 1
    assert "skipped 2 Google Play reviews with missing at or score" in caplog.text


@pytest.mark.parametrize("stubbed", [False, True])
def test_csv_does_not_import_google_play_scraper(tmp_path, stubbed):
    path = write_csv(tmp_path / "reviews.csv", [{
        "reviewId": "r1", "content": "Good review", "at": "2025-10-09", "score": "5",
    }])
    code = """
import socket
import ssl
import sys

def blocked(*args, **kwargs):
    raise AssertionError("Network is forbidden in adapter subprocess")

socket.socket.connect = blocked
original_context = ssl._create_default_https_context
from unwrapathon.ingest.adapters.app_store import GooglePlayAdapter

def stub(*args, **kwargs):
    raise AssertionError("CSV must not call the scraper")

adapter = GooglePlayAdapter(b"test-only-salt", reviews_fn=stub if sys.argv[2] == "True" else None)
assert len(list(adapter.fetch_csv(sys.argv[1]))) == 1
assert not any(name == "google_play_scraper" or name.startswith("google_play_scraper.")
               for name in sys.modules)
assert ssl._create_default_https_context is original_context
print("CSV import isolation passed")
"""
    result = subprocess.run([sys.executable, "-c", code, str(path), str(stubbed)],
                            capture_output=True, text=True, check=True)
    assert result.stdout.strip() == "CSV import isolation passed"


def youtube_page(token=None, published="2025-10-09T10:53:20+02:00"):
    page = {"items": [{"snippet": {"topLevelComment": {"id": "comment-1", "snippet": {
        "textOriginal": "Original customer comment", "publishedAt": published,
        "authorDisplayName": "alice_test_user", "authorProfileImageUrl": "private-image",
        "authorChannelId": {"value": "channel-1"}, "likeCount": 7,
    }}}}]}
    if token:
        page["nextPageToken"] = token
    return page


def test_youtube_fields(monkeypatch):
    monkeypatch.setenv("YOUTUBE_API_KEY", "stub-key")
    def handler(request):
        assert request.headers["X-Goog-Api-Key"] == "stub-key"
        assert "key" not in request.url.params and "stub-key" not in str(request.url)
        assert request.url.params["videoId"] == "video-1"
        assert request.url.params["maxResults"] == "100"
        return httpx.Response(200, json=youtube_page())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        item, = YouTubeAdapter(SALT, client).fetch(["video-1"])
    assert item.source_type == SourceType.YOUTUBE and item.external_id == "comment-1"
    assert item.source_uri == "https://www.youtube.com/watch?v=video-1&lc=comment-1"
    assert item.text == "Original customer comment" and item.source_timestamp == EPOCH
    assert item.author_hash == hash_author("channel-1", SALT)
    assert item.metadata["likeCount"] == 7 and item.metadata["video_id"] == "video-1"
    assert isinstance(item.metadata["fetched_at"], float) and item.metadata["adapter_version"] == "1"
    assert "alice_test_user" not in item.model_dump_json()
    assert "private-image" not in item.model_dump_json()


def test_youtube_pagination_cap_per_video():
    calls = []
    def handler(request):
        calls.append(dict(request.url.params))
        return httpx.Response(200, json=youtube_page("opaque-next"))
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert len(list(YouTubeAdapter(SALT, client, "key").fetch(["v1", "v2"], 2))) == 4
    assert [c["videoId"] for c in calls] == ["v1", "v1", "v2", "v2"]
    assert "pageToken" not in calls[0] and "pageToken" not in calls[2]
    assert calls[1]["pageToken"] == calls[3]["pageToken"] == "opaque-next"


@pytest.mark.parametrize("status, page, error", [
    (403, {}, RuntimeError),
    (200, youtube_page(published="2025-10-09T08:53:20"), ValueError),
])
def test_youtube_errors_propagate(status, page, error):
    with (
        httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(status, json=page))) as c,
        pytest.raises(error),
    ):
        list(YouTubeAdapter(SALT, c, "key").fetch(["v"]))


@pytest.mark.parametrize("request_error", [False, True])
def test_youtube_errors_do_not_leak_key_or_url(request_error):
    def handler(request):
        assert request.headers["X-Goog-Api-Key"] == "stub-key"
        assert "stub-key" not in str(request.url) and "key" not in request.url.params
        if request_error:
            raise httpx.ConnectError(f"stub-key at {request.url}", request=request)
        return httpx.Response(403, json={"error": {"message": "stub-key"}})
    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(RuntimeError) as exc,
    ):
        list(YouTubeAdapter(SALT, client, "stub-key").fetch(["video-1"]))
    expected = "request failed" if request_error else "HTTP 403"
    assert str(exc.value) == f"YouTube commentThreads {expected} for video video-1"
    assert "stub-key" not in str(exc.value) and "https://" not in str(exc.value)
    assert exc.value.__suppress_context__


def test_youtube_empty_page_stops():
    calls = []
    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"items": [], "nextPageToken": "next"})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert list(YouTubeAdapter(SALT, client, "key").fetch(["v"])) == []
    assert len(calls) == 1


def test_twitter_inbound_only(tmp_path):
    row = {"tweet_id": "1", "author_id": "alice_test_user", "inbound": "True",
           "created_at": "Tue Oct 31 22:10:47 +0000 2017", "text": "Please fix this issue"}
    path = write_csv(tmp_path / "twcs.csv", [row, dict(row, tweet_id="2", inbound="False")])
    item, = TwitterSupportAdapter(SALT).fetch(path)
    assert item.source_type == SourceType.TWITTER_SUPPORT and item.external_id == "1"
    assert item.source_uri == "https://twitter.com/i/web/status/1" and item.text == row["text"]
    assert item.source_timestamp == datetime(2017, 10, 31, 22, 10, 47, tzinfo=UTC).timestamp()
    assert item.author_hash == hash_author(row["author_id"], SALT)
    assert isinstance(item.metadata["fetched_at"], float) and item.metadata["adapter_version"] == "1"
    assert "alice_test_user" not in item.model_dump_json()


STEAMID = "76561198000000001"


def steam_review(review_id="s1", timestamp=EPOCH, text="Crashes after the latest patch"):
    return {"recommendationid": review_id, "review": text, "language": "english",
            "timestamp_created": int(timestamp), "timestamp_updated": int(timestamp) + 60,
            "voted_up": False, "votes_up": 4, "votes_funny": 1, "steam_purchase": True,
            "received_for_free": False, "written_during_early_access": False,
            "author": {"steamid": STEAMID, "playtime_at_review": 300, "num_reviews": 2}}


def steam_pages(*pages, total=None):
    """MockTransport handler serving pages in cursor order, then the empty echo page."""
    total = sum(len(p) for p in pages) if total is None else total
    calls = []
    def handler(request):
        calls.append(dict(request.url.params))
        index = len(calls) - 1
        if index >= len(pages):
            return httpx.Response(200, json={"response": {
                "reviews": [], "cursor": request.url.params["cursor"], "total_matching": total}})
        return httpx.Response(200, json={"response": {
            "reviews": pages[index], "cursor": f"c+/{index + 1}=", "total_matching": total}})
    return handler, calls


def steam_fetch(handler, since=0, allow_partial=False, profile_links=False,
                sleep_fn=lambda s: None, **kwargs):
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = SteamAdapter(SALT, client, sleep_fn=sleep_fn, allow_partial=allow_partial,
                               profile_links=profile_links)
        return list(adapter.fetch(440, since, until=EPOCH + 3600, **kwargs))


def test_steam_fields_and_request():
    handler, calls = steam_pages([steam_review()])
    item, = steam_fetch(handler, since=EPOCH - 86400)
    assert calls[0] == {"appid": "440", "filter": "1", "languages[0]": "english",
                        "purchase_type": "1", "num_per_page": "100", "cursor": "*",
                        "date_range_start": str(int(EPOCH - 86400)),
                        "date_range_end": str(int(EPOCH + 3600))}
    assert item.source_type == SourceType.STEAM and item.external_id == "s1"
    assert item.source_uri == "https://steamcommunity.com/app/440/reviews/?browsefilter=mostrecent"
    assert item.text == "Crashes after the latest patch" and item.source_timestamp == EPOCH
    assert item.author_hash == hash_author(STEAMID, SALT)
    assert item.metadata["voted_up"] is False and item.metadata["votes_up"] == 4
    assert item.metadata["playtime_at_review"] == 300 and item.metadata["app_id"] == 440
    assert item.metadata["timestamp_updated"] == EPOCH + 60
    assert isinstance(item.metadata["fetched_at"], float) and item.metadata["adapter_version"] == "1"
    assert STEAMID not in item.model_dump_json()


def test_steam_profile_links_open_the_specific_review():
    handler, _ = steam_pages([steam_review()])
    item, = steam_fetch(handler, profile_links=True)
    assert item.source_uri == f"https://steamcommunity.com/profiles/{STEAMID}/recommended/440/"


def test_steam_direct_review_links_are_the_default():
    handler, _ = steam_pages([steam_review()])
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = SteamAdapter(SALT, client, sleep_fn=lambda _: None)
        item, = adapter.fetch(440, 0, until=EPOCH + 3600)
    assert item.source_uri == f"https://steamcommunity.com/profiles/{STEAMID}/recommended/440/"


def test_steam_cursor_pagination_to_the_empty_echo_page():
    handler, calls = steam_pages([steam_review("a"), steam_review("b")],
                                 [steam_review("b"), steam_review("c")], total=3)
    sleeps = []
    items = steam_fetch(handler, sleep_fn=sleeps.append)
    assert [i.external_id for i in items] == ["a", "b", "c"]  # repeated "b" emitted once
    assert [c["cursor"] for c in calls] == ["*", "c+/1=", "c+/2="]
    assert sleeps == [1.0, 1.0]


@pytest.mark.parametrize("allow_partial", [False, True])
def test_steam_short_pull_is_not_a_genuine_end(allow_partial, caplog):
    handler, _ = steam_pages([steam_review("a"), steam_review("b")], total=5)
    if not allow_partial:
        with pytest.raises(RuntimeError, match="ended at 2 of 5 matching reviews"):
            steam_fetch(handler)
        return
    assert len(steam_fetch(handler, allow_partial=True)) == 2
    assert sum("FALLBACK: Steam partial pull" in m for m in caplog.messages) == 1


def test_steam_count_is_one_single_review_request_and_fetch_reports_the_total():
    handler, calls = steam_pages([steam_review("a"), steam_review("b")], total=2)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = SteamAdapter(SALT, client, sleep_fn=lambda _: None)
        assert adapter.count(440, EPOCH - 86400, EPOCH + 3600, language="french") == 2
    assert calls[0]["num_per_page"] == "1" and calls[0]["languages[0]"] == "french"
    assert calls[0]["date_range_start"] == str(int(EPOCH - 86400))
    totals = []
    handler, _ = steam_pages([steam_review("a"), steam_review("b")], total=2)
    assert len(steam_fetch(handler, on_total=totals.append)) == 2 and totals == [2]


def test_steam_tolerates_reviews_deleted_mid_pull(caplog):
    # Slay the Spire, 2026-10-25: 10307 of 10308 after 105 pages failed the whole build.
    page = [steam_review(str(i)) for i in range(100)]
    handler, _ = steam_pages(page, total=101)
    assert len(steam_fetch(handler)) == 100
    assert sum("ended at 100 of 101 matching reviews" in m for m in caplog.messages) == 1


def test_steam_stops_at_since_without_completeness_error():
    handler, calls = steam_pages([steam_review("new"), steam_review("old", EPOCH - 10)],
                                 [steam_review("older", EPOCH - 20)], total=1000)
    assert [i.external_id for i in steam_fetch(handler, since=EPOCH - 5)] == ["new"]
    assert len(calls) == 1


def test_steam_strips_markup_skips_empty_and_limits():
    marked = "[h1]Verdict[/h1][b]Great[/b] game, [url=https://x.test]patch[/url] broke saves"
    handler, _ = steam_pages([steam_review("a", text=marked), steam_review("b", text="[b] [/b]"),
                              steam_review("c"), steam_review("d")])
    items = steam_fetch(handler, max_items=2)
    assert [i.external_id for i in items] == ["a", "c"]
    assert items[0].text == "Verdict\nGreat game, patch broke saves"


def test_strip_markup_keeps_plain_text_verbatim():
    assert strip_markup("  plain [not a tag] text \n") == "  plain [not a tag] text \n"
    assert strip_markup("[list][*]one[*]two[/list]") == "one\ntwo"


def test_steam_retries_throttling_then_recovers():
    responses = [httpx.Response(429), httpx.Response(503)]
    page_handler, _ = steam_pages([steam_review()])
    def handler(request):
        return responses.pop(0) if responses else page_handler(request)
    sleeps = []
    assert len(steam_fetch(handler, sleep_fn=sleeps.append)) == 1
    assert sleeps == [5, 15, 1.0]  # two retry backoffs, then the pause before the echo page


@pytest.mark.parametrize("request_error", [False, True])
def test_steam_retries_exhausted_do_not_leak_url(request_error):
    def handler(request):
        if request_error:
            raise httpx.ConnectError(f"failed at {request.url}", request=request)
        return httpx.Response(429)
    with pytest.raises(RuntimeError) as exc:
        steam_fetch(handler)
    expected = "request failed" if request_error else "HTTP 429"
    assert str(exc.value) == f"Steam GetAppReviews {expected} for app 440 after 0 pages (0 reviews)"
    assert "https://" not in str(exc.value)


def test_steam_client_error_is_not_retried():
    calls = []
    def handler(request):
        calls.append(request)
        return httpx.Response(400)
    with pytest.raises(RuntimeError, match="^Steam GetAppReviews HTTP 400 for app 440$"):
        steam_fetch(handler)
    assert len(calls) == 1


def test_steam_no_raw_author_in_cache():
    handler, _ = steam_pages([steam_review()])
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = SteamAdapter(SALT, client, sleep_fn=lambda s: None, profile_links=False)
        assert write_raw_cache("steam", adapter.fetch(440, 0, until=EPOCH + 1), "2026-10-21") == 1
    assert STEAMID.encode() not in raw_path("steam", "2026-10-21").read_bytes()
