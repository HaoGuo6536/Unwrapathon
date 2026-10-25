"""Native Google Play pages must not confuse count drift or errors with exhaustion."""

import socket
from threading import Barrier, Lock

import pytest
from google_play_scraper.features import reviews as transport

from unwrapathon.ingest.adapters.app_store import GooglePlayAdapter
from unwrapathon.ingest.cache import write_raw_cache
from unwrapathon.paths import raw_path

NOW = 1790000000


def row(index, score=4):
    # Scraper wire layout: exercise its real extraction and timestamp conversion.
    return [str(index), ["author", [None, None, None, [None, None, "image"]]],
            score, None, "Useful customer feedback", [NOW - index], 2, None, None, None, "1.2"]


@pytest.fixture(autouse=True)
def offline(monkeypatch, tmp_path):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(socket.socket, "connect", lambda *args: pytest.fail("Unexpected network"))


def test_short_pages_continue_and_variable_final_count_is_exhaustion(monkeypatch):
    calls = []

    def fetch(url, app, sort, count, score, device, cursor):
        calls.append(cursor)
        assert app == "com.example" and sort == 2 and count == 200
        assert "hl=fr" in url and "gl=ca" in url
        if cursor is None:
            return [row(i) for i in range(199)], "next"
        assert cursor == "next"
        return [row(i) for i in range(199, 297)], None

    monkeypatch.setattr(transport, "_fetch_review_items", fetch)
    items = list(GooglePlayAdapter(b"salt", sleep_fn=lambda _: None).fetch(
        "com.example", NOW - 1000, lang="fr", country="ca", max_items=1000))
    assert [item.external_id for item in items] == [str(i) for i in range(297)]
    assert calls == [None, "next"]  # No exact-size padding or length-based re-request.


def test_transient_failure_retries_the_same_cursor_and_preserves_unique_cap(monkeypatch):
    calls, sleeps = [], []

    def fetch(*args):
        cursor = args[-1]
        calls.append(cursor)
        if len(calls) == 2:
            raise OSError("temporary outage")
        if cursor is None:
            return [row(0), row(1)], "next"
        return [row(1), row(2), row(3)], "unneeded"

    monkeypatch.setattr(transport, "_fetch_review_items", fetch)
    items = list(GooglePlayAdapter(b"salt", sleep_fn=sleeps.append).fetch("app", 0, max_items=3))
    assert [item.external_id for item in items] == ["0", "1", "2"]
    assert calls == [None, "next", "next"]
    assert 5 in sleeps


@pytest.mark.parametrize("initially_empty", [False, True])
def test_successful_empty_terminal_page_is_natural_exhaustion(monkeypatch, initially_empty):
    calls = []

    def fetch(*args):
        calls.append(args[-1])
        if initially_empty or args[-1] is not None:
            return [], None
        return [row(0)], "next"

    monkeypatch.setattr(transport, "_fetch_review_items", fetch)
    items = list(GooglePlayAdapter(b"salt", sleep_fn=lambda _: None).fetch("app", 0))
    assert len(items) == (0 if initially_empty else 1)
    assert len(calls) == (1 if initially_empty else 2)


@pytest.mark.parametrize("failure", [OSError, ValueError])
def test_transport_or_parse_failure_does_not_publish_partial_cache(monkeypatch, failure):
    calls = []

    def fetch(*args):
        calls.append(args[-1])
        if args[-1] is None:
            return [row(0)], "next"
        raise failure("source failed")

    monkeypatch.setattr(transport, "_fetch_review_items", fetch)
    adapter = GooglePlayAdapter(b"salt", sleep_fn=lambda _: None)
    with pytest.raises(RuntimeError, match="ended early"):
        write_raw_cache("app_store", adapter.fetch("app", 0), "2026-10-24")
    assert not raw_path("app_store", "2026-10-24").exists()
    assert calls == [None] + ["next"] * 4


def test_repeated_cursor_cannot_loop_forever(monkeypatch):
    calls = []

    def fetch(*args):
        calls.append(args[-1])
        return [row(0)], "stuck"

    monkeypatch.setattr(transport, "_fetch_review_items", fetch)
    with pytest.raises(RuntimeError, match="repeated cursor"):
        list(GooglePlayAdapter(b"salt", sleep_fn=lambda _: None).fetch("app", 0))
    assert calls == [None, "stuck"]


def test_native_rating_feeds_stay_parallel_with_empty_rating_and_global_cap(monkeypatch):
    barrier, lock = Barrier(5, timeout=5), Lock()
    calls = []

    def fetch(url, app, sort, count, score, device, cursor):
        assert score in range(1, 6), "No unfiltered fallback for a genuinely empty rating"
        assert cursor is None
        with lock:
            calls.append(score)
        barrier.wait()  # All five requests must overlap, not run serially.
        return ([] if score == 2 else [row(i * 5 + score, score) for i in range(99)]), None

    monkeypatch.setattr(transport, "_fetch_review_items", fetch)
    items = list(GooglePlayAdapter(b"salt", sleep_fn=lambda _: None).fetch_concurrent(
        "app", NOW - 1000, max_items=250))
    expected = sorted(i * 5 + score for score in (1, 3, 4, 5) for i in range(99))[:250]
    assert [item.external_id for item in items] == list(map(str, expected))
    assert sorted(calls) == [1, 2, 3, 4, 5]


def test_native_failed_rating_falls_back_without_leaking_filtered_rows(monkeypatch):
    def fetch(url, app, sort, count, score, device, cursor):
        if score == 1:
            raise OSError("rating feed unavailable")
        return [row(100 if score is None else score, score or 4)], None

    monkeypatch.setattr(transport, "_fetch_review_items", fetch)
    items = list(GooglePlayAdapter(b"salt", sleep_fn=lambda _: None).fetch_concurrent("app", 0))
    assert [item.external_id for item in items] == ["100"]
