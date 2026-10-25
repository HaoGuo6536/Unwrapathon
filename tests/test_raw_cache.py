"""Write-once caching and pull entry points; never construct a live client."""

import importlib.util
import socket
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from google_play_scraper import Sort
from google_play_scraper.features.reviews import _ContinuationToken

from unwrapathon.contracts import RawItem, SourceType
from unwrapathon.ingest.adapters.app_store import GooglePlayAdapter
from unwrapathon.ingest.cache import write_raw_cache
from unwrapathon.io import read_jsonl
from unwrapathon.paths import raw_path

DAY = "2026-10-21"


@pytest.fixture(autouse=True)
def offline(monkeypatch, tmp_path):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AUTHOR_HASH_SALT", "test-only-salt")
    def blocked(*args, **kwargs):
        raise AssertionError("Network is forbidden in cache tests")
    monkeypatch.setattr(socket.socket, "connect", blocked)


def pull_script(name, monkeypatch):
    path = Path(__file__).resolve().parents[1] / "scripts" / f"pull_{name}.py"
    spec = importlib.util.spec_from_file_location(f"pull_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "load_env", lambda: None)  # Never read the real .env.
    return module


def item(source=SourceType.APP_STORE):
    return RawItem(source_type=source, source_uri="https://example.com/review/1", external_id="1",
                   author_hash="", text="Verbatim café feedback", source_timestamp=1760000000.0,
                   metadata={"fetched_at": 1760000010.0, "adapter_version": "1"})


def test_cache_refuses_overwrite():
    assert write_raw_cache("app_store", iter([item()]), DAY) == 1
    path = raw_path("app_store", DAY)
    original = path.read_bytes()
    def never_iterate():
        pytest.fail("Existing cache must be checked before consuming input")
        yield item()
    with pytest.raises(FileExistsError):
        write_raw_cache("app_store", never_iterate(), DAY)
    assert path.read_bytes() == original
    assert read_jsonl(path, RawItem) == [item()]
    assert "café" in original.decode("utf-8")


def test_cache_failure_cleans_up_and_allows_retry():
    def broken():
        yield item()
        raise RuntimeError("source failed")
    with pytest.raises(RuntimeError, match="source failed"):
        write_raw_cache("app_store", broken(), DAY)
    path = raw_path("app_store", DAY)
    assert not path.exists() and list(path.parent.iterdir()) == []
    assert write_raw_cache("app_store", [item()], DAY) == 1


def test_cache_excludes_concurrent_writer():
    def source():
        with pytest.raises(FileExistsError):
            write_raw_cache("app_store", [item()], DAY)
        yield item()
    assert write_raw_cache("app_store", source(), DAY) == 1
    assert read_jsonl(raw_path("app_store", DAY), RawItem) == [item()]


def test_cache_stale_lock_explains_manual_recovery():
    path = raw_path("app_store", DAY)
    path.parent.mkdir(parents=True)
    lock = path.with_suffix(".jsonl.lock")
    lock.touch()
    def never_iterate():
        pytest.fail("Held lock must be checked before consuming input")
        yield item()
    with pytest.raises(FileExistsError) as exc:
        write_raw_cache("app_store", never_iterate(), DAY)
    assert str(exc.value) == f"pull lock {lock} is held; delete it if no other pull is running"
    assert lock.exists() and not path.exists()


def test_empty_cache_and_summary(caplog):
    assert write_raw_cache("youtube", [], DAY) == 0
    assert raw_path("youtube", DAY).read_bytes() == b""
    assert "wrote 0 items" in caplog.text and "oldest=None newest=None" in caplog.text


def test_cache_summary_and_source_validation(caplog):
    assert write_raw_cache("app_store", [item(), item().model_copy(update={
        "source_timestamp": 1760000020.0,
    })], DAY) == 2
    assert "wrote 2 items" in caplog.text
    assert "oldest=1760000000.0 newest=1760000020.0" in caplog.text
    with pytest.raises(ValueError, match="source_type"):
        write_raw_cache("youtube", [item()], DAY)
    assert not raw_path("youtube", DAY).exists()
    with pytest.raises(ValueError):
        write_raw_cache("../outside", [], DAY)


@pytest.mark.parametrize("name, source, args", [
    ("reviews", "app_store", ["--app-id", "com.example", "--days", "90"]),
    ("reviews", "app_store", ["--csv", "does-not-need-to-exist.csv"]),
    ("youtube", "youtube", ["--video-id", "v1", "--video-id", "v2"]),
    ("twitter_support", "twitter_support", []),
])
@pytest.mark.parametrize("explicit_date", [False, True])
def test_pull_skips_when_cached(name, source, args, explicit_date, monkeypatch, caplog):
    module = pull_script(name, monkeypatch)
    day = DAY if explicit_date else datetime.now(UTC).date().isoformat()
    assert write_raw_cache(source, [], day) == 0
    monkeypatch.delenv("AUTHOR_HASH_SALT")  # Salt/client creation must be after cache check.
    def forbidden(*args, **kwargs):
        pytest.fail("client factory must not be called on a cache hit")
    argv = args + (["--date", day] if explicit_date else [])
    assert module.main(argv, client_factory=forbidden) == 0
    assert "cache exists, not fetching" in caplog.text


def test_pull_reviews_writes_stubbed_source(monkeypatch, caplog):
    module = pull_script("reviews", monkeypatch)
    calls = []
    def reviews(app_id, **kwargs):
        calls.append((app_id, kwargs))
        return [{"reviewId": "r1", "content": "Test customer review", "score": 4,
                 "at": datetime.now(), "userName": "alice_test_user"}], _ContinuationToken(
                     None, "en", "us", Sort.NEWEST.value, 200, None, None,
                 )
    def factory(salt, allow_partial):
        assert not allow_partial
        return GooglePlayAdapter(salt, reviews_fn=reviews, allow_partial=allow_partial)
    assert module.main(["--app-id", "com.example", "--days", "90", "--date", DAY,
                        "--max-items", "1", "--lang", "fr", "--country", "ca"], factory) == 0
    assert calls[0][0] == "com.example" and calls[0][1]["lang"] == "fr"
    assert calls[0][1]["country"] == "ca"
    assert len(read_jsonl(raw_path("app_store", DAY), RawItem)) == 1
    assert "wrote 1 items" in caplog.text and "oldest=" in caplog.text and "newest=" in caplog.text


def test_pull_reviews_defaults_to_concurrent_rating_feeds(monkeypatch):
    module = pull_script("reviews", monkeypatch)
    now = datetime.now().timestamp()
    def reviews(app_id, **kwargs):
        score = kwargs["filter_score_with"]
        assert kwargs["lang"] == "fr" and kwargs["country"] == "ca"
        return [{"reviewId": f"r{score}", "content": "Test customer review", "score": score,
                 "at": datetime.fromtimestamp(now - score)},
                {"reviewId": "old", "content": "old", "score": score,
                 "at": datetime.fromtimestamp(now - 91 * 86400)}], _ContinuationToken(
                     "next", "fr", "ca", Sort.NEWEST.value, 200, score, None)
    def factory(**kwargs):
        return GooglePlayAdapter(**kwargs, reviews_fn=reviews, sleep_fn=lambda _: None)
    assert module.main(["--app-id", "com.example", "--days", "90", "--date", DAY,
                        "--max-items", "300", "--lang", "fr", "--country", "ca"], factory) == 0
    assert [r.external_id for r in read_jsonl(raw_path("app_store", DAY), RawItem)] == [
        "r1", "r2", "r3", "r4", "r5"]


def test_concurrent_and_unfiltered_failure_publish_no_raw_cache(monkeypatch):
    module = pull_script("reviews", monkeypatch)
    now = datetime.now()
    def reviews(app_id, **kwargs):
        if "filter_score_with" in kwargs:
            raise OSError("test filtered feed failure")
        if kwargs["continuation_token"] is None:
            return [{"reviewId": "r1", "content": "Test customer review", "score": 4,
                     "at": now}], _ContinuationToken("next", "en", "us", 2, 200, None, None)
        return [], _ContinuationToken(None, "en", "us", 2, 200, None, None)
    def factory(**kwargs):
        return GooglePlayAdapter(**kwargs, reviews_fn=reviews, sleep_fn=lambda _: None)
    with pytest.raises(RuntimeError, match="ended early"):
        module.main(["--app-id", "com.example", "--date", DAY], factory)
    path = raw_path("app_store", DAY)
    assert not path.exists() and list(path.parent.iterdir()) == []


def test_concurrent_extension_keeps_only_the_older_window(monkeypatch):
    from unwrapathon.ingest.cache import read_coverage, write_coverage

    module = pull_script("reviews", monkeypatch)
    now = datetime.now().timestamp()
    path = raw_path("app_store", DAY)
    existing = item().model_copy(update={"source_timestamp": now - 5 * 86400})
    write_raw_cache("app_store", [existing], DAY)
    previous_since = now - 30 * 86400
    write_coverage(path, previous_since, 30)
    def reviews(app_id, **kwargs):
        score = kwargs["filter_score_with"]
        return [{"reviewId": rid, "content": "Test customer review", "score": score,
                 "at": datetime.fromtimestamp(timestamp)} for rid, timestamp in (
                     ("newer", now - score), (f"older{score}", now - 40 * 86400 - score),
                     ("too-old", now - 100 * 86400))], _ContinuationToken(
                         "next", "en", "us", 2, 200, score, None)
    def factory(**kwargs):
        return GooglePlayAdapter(**kwargs, reviews_fn=reviews, sleep_fn=lambda _: None)
    assert module.main(["--app-id", "com.example", "--date", DAY,
                        "--days", "90", "--extend"], factory) == 0
    rows = read_jsonl(path, RawItem)
    assert [r.external_id for r in rows] == ["1", "older1", "older2", "older3", "older4", "older5"]
    assert all(r.source_timestamp < previous_since for r in rows[1:])
    assert read_coverage(path)["days"] == 90


@pytest.mark.parametrize("allow_partial", [False, True])
def test_pull_reviews_mid_pull_failure_is_atomic_unless_partial(
    monkeypatch, caplog, allow_partial,
):
    module = pull_script("reviews", monkeypatch)
    token = _ContinuationToken("next", "en", "us", Sort.NEWEST.value, 200, None, None)
    calls, sleeps = [], []
    timestamp = datetime.now().timestamp()
    def reviews(app_id, **kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            return [{"reviewId": "r1", "content": "Test customer review", "score": 4,
                     "at": datetime.fromtimestamp(timestamp)}], token
        assert kwargs["continuation_token"] is token
        return [], _ContinuationToken(None, "en", "us", Sort.NEWEST.value, 200, None, None)
    def factory(**kwargs):
        assert kwargs["allow_partial"] is allow_partial
        return GooglePlayAdapter(**kwargs, reviews_fn=reviews, sleep_fn=sleeps.append)
    argv = ["--app-id", "com.example", "--date", DAY, "--workers", "1"]
    if allow_partial:
        argv.append("--allow-partial")
        assert module.main(argv, factory) == 0
        assert len(read_jsonl(raw_path("app_store", DAY), RawItem)) == 1
        assert "FALLBACK: Google Play partial pull: Google Play pull ended early" in caplog.text
        assert f"oldest={timestamp}" in caplog.text and "after 1 pages" in caplog.text
    else:
        with pytest.raises(RuntimeError) as exc:
            module.main(argv, factory)
        assert f"oldest={timestamp}" in str(exc.value)
        assert "after 1 pages" in str(exc.value)
        path = raw_path("app_store", DAY)
        assert not path.exists() and list(path.parent.iterdir()) == []
        assert "FALLBACK:" not in caplog.text
    assert len(calls) == 5 and sleeps == [0.5, 5, 15, 45]


@pytest.mark.parametrize("argv", [[], ["--app-id", "app", "--csv", "reviews.csv"]])
def test_pull_reviews_requires_exactly_one_source(monkeypatch, argv):
    module = pull_script("reviews", monkeypatch)
    monkeypatch.setattr(module, "load_env", lambda: pytest.fail("must reject before loading env"))
    with pytest.raises(SystemExit) as exc:
        module.main(argv)
    assert exc.value.code == 2


def test_pull_reviews_date_help_and_window(monkeypatch, capsys):
    module = pull_script("reviews", monkeypatch)
    with pytest.raises(SystemExit) as exc:
        module.main(["--help"])
    assert exc.value.code == 0
    help_text = " ".join(capsys.readouterr().out.split())
    assert "Only labels the cache file; the since window is counted back from now" in help_text
    before = datetime.now(UTC).timestamp()
    calls = []
    class StubAdapter:
        def __init__(self, **kwargs):
            pass

        def fetch(self, app_id, **kwargs):
            calls.append(kwargs)
            return iter([item()])
    assert module.main(["--app-id", "app", "--days", "0", "--date", "2000-01-01", "--workers", "1"],
                       StubAdapter) == 0
    assert before <= calls[0]["since"] <= datetime.now(UTC).timestamp()
    assert raw_path("app_store", "2000-01-01").exists()


def test_pull_reviews_csv_is_offline(monkeypatch, tmp_path, caplog):
    module = pull_script("reviews", monkeypatch)
    csv_path = tmp_path / "reviews.csv"
    csv_path.write_text("reviewId,content,at,score\nr1,CSV review,2026-10-21 00:00:00,4\n", encoding="utf-8")
    assert module.main(["--csv", str(csv_path), "--days", "3650", "--date", DAY]) == 0
    assert len(read_jsonl(raw_path("app_store", DAY), RawItem)) == 1
    assert "FALLBACK:" in caplog.text


def test_pull_youtube_writes_mocked_source(monkeypatch):
    module = pull_script("youtube", monkeypatch)
    monkeypatch.setenv("YOUTUBE_API_KEY", "stub-key")
    page = {"items": [{"snippet": {"topLevelComment": {"id": "c1", "snippet": {
        "textOriginal": "Some feedback", "publishedAt": "2025-10-09T08:53:20Z",
    }}}}]}
    def factory(**kwargs):
        assert kwargs["timeout"] == 30.0
        return httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=page)))
    assert module.main(["--video-id", "v1", "--max-pages", "1", "--date", DAY], factory) == 0
    assert len(read_jsonl(raw_path("youtube", DAY), RawItem)) == 1


def test_pull_twitter_download_uses_injected_subprocess(monkeypatch):
    module = pull_script("twitter_support", monkeypatch)
    monkeypatch.setattr(module.shutil, "which", lambda name, path: "C:/venv/Scripts/kaggle.exe")
    calls = []
    def runner(command, **kwargs):
        calls.append(command)
        assert kwargs == {"check": True}
        assert command[:5] == ["C:/venv/Scripts/kaggle.exe", "datasets", "download", "-d",
                               "thoughtvector/customer-support-on-twitter"]
        assert command[-1] == "--unzip"
        directory = Path(command[command.index("-p") + 1]) / "twcs"
        directory.mkdir()
        (directory / "twcs.csv").write_text(
            "tweet_id,author_id,inbound,created_at,text\n"
            "1,alice,True,Tue Oct 31 22:10:47 +0000 2017,Please help\n", encoding="utf-8",
        )
    assert module.main(["--date", DAY], runner) == 0
    assert len(calls) == 1
    assert len(read_jsonl(raw_path("twitter_support", DAY), RawItem)) == 1
    # A different cache date reuses the local download without invoking Kaggle again.
    assert module.main(["--date", "2026-10-22"], runner) == 0
    assert len(calls) == 1


def test_allow_partial_rejected_with_csv(tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "pull_reviews_cli", Path(__file__).resolve().parents[1] / "scripts/pull_reviews.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with pytest.raises(SystemExit) as exc:
        module.main(["--csv", str(tmp_path / "x.csv"), "--allow-partial"])
    assert exc.value.code == 2


def test_pull_steam_writes_mocked_source(monkeypatch):
    module = pull_script("steam", monkeypatch)
    page = {"response": {"cursor": "*", "total_matching": 1, "reviews": [{
        "recommendationid": "1", "review": "Some feedback",
        "timestamp_created": int(datetime.now(UTC).timestamp()) - 60,
        "author": {"steamid": "76561198000000001"},
    }]}}
    def factory(**kwargs):
        assert kwargs["timeout"] == 30.0
        def handler(request):
            assert request.url.params["appid"] == "1091500"
            return httpx.Response(200, json=page)  # echoed "*" cursor: one page, no sleep
        return httpx.Client(transport=httpx.MockTransport(handler))
    assert module.main(["--app-id", "1091500", "--days", "1", "--date", DAY], factory) == 0
    item, = read_jsonl(raw_path("steam", DAY), RawItem)
    assert item.source_type == SourceType.STEAM and item.external_id == "1"


def test_per_app_cache_paths_and_write_once(tmp_path):
    default = raw_path("app_store", DAY)
    assert default == tmp_path / "raw" / "app_store" / f"{DAY}.jsonl"
    for app in ("com.example.one", "Example_2-3"):
        path = raw_path("app_store", DAY, app=app)
        assert path == default.parent / app / default.name
        assert write_raw_cache("app_store", [item()], DAY, app=app) == 1
        assert read_jsonl(path, RawItem) == [item()]
        with pytest.raises(FileExistsError):
            write_raw_cache("app_store", [], DAY, app=app)
    assert not default.exists()


@pytest.mark.parametrize("app", ["", ".", "..", "../escape", "a/b", "a\\b", "a:b", "a b", "é", "a\n",
                                 "...", "a.", ".hidden", "CON", "nul", "COM1", "aux.json", "x" * 129])
def test_per_app_cache_rejects_bad_slug(app, tmp_path):
    with pytest.raises(ValueError, match="app slug"):
        raw_path("app_store", DAY, app=app)
    with pytest.raises(ValueError, match="app slug"):
        write_raw_cache("app_store", [], DAY, app=app)
    assert list(tmp_path.iterdir()) == []


def test_per_app_lock_is_scoped_and_failure_is_atomic():
    path = raw_path("app_store", DAY, app="one")
    def broken():
        with pytest.raises(FileExistsError, match="pull lock"):
            write_raw_cache("app_store", [], DAY, app="one")
        assert write_raw_cache("app_store", [item()], DAY, app="two") == 1
        yield item()
        raise RuntimeError("source failed")
    with pytest.raises(RuntimeError, match="source failed"):
        write_raw_cache("app_store", broken(), DAY, app="one")
    assert not path.exists() and list(path.parent.iterdir()) == []
    assert write_raw_cache("app_store", [item()], DAY, app="one") == 1


@pytest.mark.parametrize("name, source, app", [
    ("reviews", "app_store", "com.example"), ("steam", "steam", "1091500"),
])
def test_per_app_pull_skips_only_own_cache(name, source, app, monkeypatch, caplog):
    module = pull_script(name, monkeypatch)
    assert write_raw_cache(source, [], DAY) == 0
    assert write_raw_cache(source, [], DAY, app="other") == 0
    default_bytes = raw_path(source, DAY).read_bytes()
    argv = ["--app-id", app, "--per-app", "--date", DAY, "--max-items", "1"]
    calls = []
    if name == "reviews":
        class StubAdapter:
            def __init__(self, **kwargs):
                pass

            def fetch(self, app_id, **kwargs):
                calls.append(app_id)
                return [item()]
        factory = StubAdapter
    else:
        def factory(**kwargs):
            def handler(request):
                calls.append(request.url.params["appid"])
                return httpx.Response(200, json={"response": {"reviews": [{
                    "recommendationid": "1", "review": "Useful customer feedback",
                    "timestamp_created": int(datetime.now(UTC).timestamp()) - 60,
                }]}})
            return httpx.Client(transport=httpx.MockTransport(handler))
    assert module.main(argv, factory) == 0
    assert calls == [app]
    assert len(read_jsonl(raw_path(source, DAY, app=app), RawItem)) == 1
    assert raw_path(source, DAY).read_bytes() == default_bytes
    monkeypatch.delenv("AUTHOR_HASH_SALT")
    def forbidden(**kwargs):
        pytest.fail("own cache must skip salt loading and client creation")
    assert module.main(argv, forbidden) == 0
    assert "cache exists, not fetching" in caplog.text


def test_per_app_rejected_with_csv(monkeypatch):
    module = pull_script("reviews", monkeypatch)
    monkeypatch.setattr(module, "load_env", lambda: pytest.fail("must reject before loading env"))
    with pytest.raises(SystemExit) as exc:
        module.main(["--csv", "reviews.csv", "--per-app"])
    assert exc.value.code == 2


def windowed_item(external_id, timestamp):
    return RawItem(source_type="steam", source_uri=f"https://example.com/review/{external_id}",
                   external_id=str(external_id), author_hash="h", text=f"review {external_id}",
                   source_timestamp=timestamp)


def test_window_plan_extends_only_the_older_part(tmp_path, monkeypatch):
    from unwrapathon.ingest import pull_window
    from unwrapathon.ingest.cache import write_coverage
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    now = 100 * 86400.0
    target = raw_path("steam", "2026-10-24", app="1")
    assert pull_window.plan(target, 30, now, False, None) == (70 * 86400, now, None)
    write_raw_cache("steam", [windowed_item(1, 95 * 86400)], "2026-10-24", app="1")
    assert pull_window.plan(target, 60, now, False, None) is None  # Cached, no --extend.
    # Unknown coverage cannot establish that the requested window is already cached.
    assert pull_window.plan(target, 60, now, True, None) == (40 * 86400, now, None)
    write_coverage(target, 70 * 86400, 30)
    assert pull_window.plan(target, 60, now, True, 10) == (40 * 86400, 70 * 86400, 9)
    assert pull_window.plan(target, 30, now, True, None) is None  # Already covered.
    assert pull_window.plan(target, 60, now, True, 1) is None  # max_items already reached.


def test_fetch_windows_merges_newest_first_and_truncates():
    from unwrapathon.ingest import pull_window
    seen = []

    def fetch(start, end):
        seen.append((start, end))
        # Inclusive edges: the boundary review appears in both neighbouring windows.
        return [windowed_item(int(t), t) for t in (start, end)]

    items = pull_window.fetch_windows(fetch, 0, 40, 4, None)
    assert sorted(seen) == [(0, 10), (10, 20), (20, 30), (30, 40)]
    assert [item.source_timestamp for item in items] == [40, 30, 20, 10, 0]
    assert [item.external_id for item in pull_window.fetch_windows(fetch, 0, 40, 4, 2)] == ["40", "30"]
    assert len(pull_window.fetch_windows(fetch, 0, 40, 1, None)) == 2


def test_extension_merges_and_records_coverage(tmp_path, monkeypatch):
    from unwrapathon.ingest import pull_window
    from unwrapathon.ingest.cache import read_coverage
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    target = raw_path("steam", "2026-10-24", app="1")
    target.parent.mkdir(parents=True)
    pull_window.publish("steam", [windowed_item(1, 90), windowed_item(2, 80)], "2026-10-24", "1",
                        target, 70, 30, None)
    assert read_coverage(target) == {"since": 70, "days": 30}
    added = pull_window.publish("steam", [windowed_item(2, 80), windowed_item(3, 60), windowed_item(4, 50)],
                                "2026-10-24", "1", target, 40, 60, 2)
    assert added == 2 and [item.external_id for item in read_jsonl(target, RawItem)] == ["1", "2", "3", "4"]
    # Cut short by max_items: the file covers back to its oldest kept review only.
    assert read_coverage(target) == {"since": 50, "days": 60}
    assert not target.with_suffix(".jsonl.lock").exists()


def test_pulled_days_is_the_shortest_windowed_coverage(tmp_path, monkeypatch):
    from unwrapathon.ingest.cache import pulled_days, write_coverage
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    first, second = raw_path("steam", "2026-10-24", app="1"), raw_path("steam", "2026-10-24", app="2")
    for path in (first, second):
        path.parent.mkdir(parents=True)
        path.write_text("", encoding="utf-8")
    now = 100 * 86400.0
    write_coverage(first, now - 30.5 * 86400, 30)
    assert pulled_days([first], now) == 30
    assert pulled_days([first, second], now) is None  # A whole-window pull has no record.
    write_coverage(second, now - 60 * 86400, 60)
    assert pulled_days([str(first), str(second)], now) == 30 and pulled_days([], now) is None


def test_end_dated_pull_records_and_keeps_its_end(tmp_path, monkeypatch):
    from datetime import date

    from unwrapathon.ingest import pull_window
    from unwrapathon.ingest.cache import pulled_days, read_coverage
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    end = pull_window.end_of(date(1970, 4, 9), 200 * 86400.0)
    assert end == 99 * 86400 and pull_window.end_of(None, 5.0) == 5.0
    assert pull_window.end_of(date(1970, 4, 9), 50.0) == 50.0  # Never later than now.
    target = raw_path("steam", "1970-04-09", app="1")
    target.parent.mkdir(parents=True)
    assert pull_window.plan(target, 30, end, False, None) == (69 * 86400, end, None)
    pull_window.publish("steam", [windowed_item(1, 90 * 86400)], "1970-04-09", "1", target, 69 * 86400, 30, None,
                        until=end)
    pull_window.publish("steam", [windowed_item(2, 50 * 86400)], "1970-04-09", "1", target, 39 * 86400, 60, None)
    assert read_coverage(target) == {"since": 39 * 86400, "days": 60, "until": end}
    assert pulled_days([target], 500 * 86400.0) == 60  # Counted from its end, not from now.
