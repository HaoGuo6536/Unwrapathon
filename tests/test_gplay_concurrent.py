"""Rating-feed concurrency must preserve complete windows and a global review cap."""

import socket
from datetime import datetime
from threading import Barrier, Lock

import pytest
from google_play_scraper import Sort
from google_play_scraper.features.reviews import _ContinuationToken

from unwrapathon.ingest.adapters.app_store import GooglePlayAdapter

SALT = b"test-only-salt"
NOW = 1790000000


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Network is forbidden in concurrent adapter tests")
    monkeypatch.setattr(socket.socket, "connect", blocked)


def review(rid, timestamp, score):
    return {"reviewId": rid, "at": datetime.fromtimestamp(timestamp), "score": score,
            "content": "Useful customer feedback", "userName": "test-author"}


def token(value=None, score=None):
    return _ContinuationToken(value, "fr", "ca", Sort.NEWEST.value, 200, score, None)


@pytest.mark.parametrize("limit", [None, 250])
def test_parallel_feeds_overlap_and_preserve_window_and_global_newest_limit(limit):
    barrier = Barrier(5, timeout=5)
    calls, lock = [], Lock()
    # Uneven ratings over time. Each feed needs multiple pages; a per-rating
    # quota of limit/5 would miss reviews when ratings are unevenly distributed.
    rows = [review(f"r{i}", NOW - i, 1 if i < 600 else i % 4 + 2) for i in range(1500)]
    rows += [review("newer", NOW + 1, 1), review("too-old", NOW - 2000, 5)]
    rows.sort(key=lambda row: -row["at"].timestamp())

    def fetch(app_id, **kwargs):
        assert app_id == "com.example"
        assert kwargs["lang"] == "fr" and kwargs["country"] == "ca"
        assert kwargs["sort"] == Sort.NEWEST and kwargs["count"] == 200
        score = kwargs.get("filter_score_with")
        previous = kwargs["continuation_token"]
        if score is not None and previous is None:
            barrier.wait()  # Deadlocks/times out if the five feeds run serially.
        if previous is not None:
            assert previous.filter_score_with == score
        offset = previous.token if previous else 0
        feed = [row for row in rows if score is None or row["score"] == score]
        page = feed[offset:offset + 200]
        next_offset = offset + 200 if offset + 200 < len(feed) else None
        with lock:
            calls.append((score, offset))
        return page, token(next_offset, score)

    adapter = GooglePlayAdapter(SALT, fetch, sleep_fn=lambda _: None)
    options = {"since": NOW - 1490, "until": NOW + 0.5, "lang": "fr", "country": "ca",
               "max_items": limit}
    serial = list(adapter.fetch("com.example", **options))
    parallel = list(adapter.fetch_concurrent("com.example", **options))
    assert [item.external_id for item in parallel] == [item.external_id for item in serial]
    assert len(parallel) == (1491 if limit is None else limit)
    assert all(NOW - 1490 <= item.source_timestamp < NOW + 0.5 for item in parallel)
    assert {score for score, _ in calls if score is not None} == {1, 2, 3, 4, 5}
    assert all(item.author_hash == serial[0].author_hash for item in parallel)
    assert not any("test-author" in item.model_dump_json() for item in parallel)


def test_cross_feed_duplicate_ids_are_counted_once_and_ties_are_deterministic():
    def fetch(*args, **kwargs):
        score = kwargs["filter_score_with"]
        return [review("same", NOW, score), review(f"r{score}", NOW, score),
                review("old", NOW - 20, score)], token("next", score)
    adapter = GooglePlayAdapter(SALT, fetch, sleep_fn=lambda _: None)
    items = list(adapter.fetch_concurrent("com.example", since=NOW - 10))
    assert [item.external_id for item in items] == ["r1", "r2", "r3", "r4", "r5", "same"]
    assert items[-1].metadata["score"] == 1  # Stable winner regardless of feed completion order.


@pytest.mark.parametrize("problem", ["empty", "wrong-rating", "network", "short-confirmation"])
def test_incomplete_feed_retries_unfiltered_without_yielding_partial_results(problem, caplog):
    filtered_calls = []
    def fetch(*args, **kwargs):
        score = kwargs.get("filter_score_with")
        if score is None:
            return [review("serial-only", NOW, 4), review("old", NOW - 20, 4)], token("more")
        filtered_calls.append(score)
        if problem == "empty":
            return [], token(None, score)
        if problem == "wrong-rating":
            return [review("invalid", NOW, score % 5 + 1)], token("next", score)
        if problem == "network":
            raise OSError("test connection failed")
        # A shorter re-request is the existing adapter's incomplete-end signal.
        count = filtered_calls.count(score)
        return ([review("partial", NOW, score), review("partial2", NOW, score)]
                if count == 1 else [review("partial", NOW, score)]), token(None, score)
    adapter = GooglePlayAdapter(SALT, fetch, sleep_fn=lambda _: None)
    assert [r.external_id for r in adapter.fetch_concurrent("app", NOW - 10)] == ["serial-only"]
    assert "FALLBACK: Google Play concurrent pull" in caplog.text
    assert "retrying with the unfiltered feed" in caplog.text
    assert filtered_calls


@pytest.mark.parametrize("allow_partial", [False, True])
def test_fallback_retains_original_strict_or_explicit_partial_policy(allow_partial):
    def fetch(*args, **kwargs):
        if "filter_score_with" in kwargs:
            raise OSError("filtered feed failed")
        if kwargs["continuation_token"] is None:
            return [review("kept", NOW, 4)], token("next")
        return [], token()
    adapter = GooglePlayAdapter(SALT, fetch, sleep_fn=lambda _: None, allow_partial=allow_partial)
    if allow_partial:
        assert [r.external_id for r in adapter.fetch_concurrent("app", NOW - 10)] == ["kept"]
    else:
        iterator = adapter.fetch_concurrent("app", NOW - 10)
        assert next(iterator).external_id == "kept"  # The serial path's original streaming contract.
        with pytest.raises(RuntimeError, match="ended early"):
            list(iterator)


@pytest.mark.parametrize("limit, workers", [(0, 5), (1, 5), (200, 5), (None, 1)])
def test_single_page_limits_and_one_worker_keep_unfiltered_path(limit, workers):
    def fetch(*args, **kwargs):
        assert "filter_score_with" not in kwargs
        return [review("kept", NOW, 4), review("old", NOW - 20, 4)], token("next")
    adapter = GooglePlayAdapter(SALT, fetch, sleep_fn=lambda _: None)
    assert len(list(adapter.fetch_concurrent("app", NOW - 10, max_items=limit, workers=workers))) == (
        0 if limit == 0 else 1)


@pytest.mark.parametrize("workers,limit", [(0, None), (6, None), (5, -1)])
def test_invalid_settings_fail_before_any_requests(workers, limit):
    def forbidden(*args, **kwargs):
        pytest.fail("invalid settings must not send requests")
    with pytest.raises(ValueError):
        list(GooglePlayAdapter(SALT, forbidden).fetch_concurrent("app", NOW - 10,
                                                              workers=workers, max_items=limit))
