"""Concurrent sub-window pulls stop as soon as no further review could be kept, and a window
above the limit is sampled at one rate per UTC day."""

import importlib.util
import socket
import threading
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from unwrapathon.contracts import RawItem
from unwrapathon.ingest.cache import read_coverage
from unwrapathon.ingest.pull_window import day_edges, fetch_windows, sample_days
from unwrapathon.io import read_jsonl
from unwrapathon.paths import raw_path

DAY = 86400


def item(timestamp):
    return RawItem(source_type="steam", source_uri=f"https://example.com/review/{timestamp}",
                   external_id=str(timestamp), author_hash="h", text=f"review {timestamp}",
                   source_timestamp=timestamp)


def one_per_second(start, end):
    """A fake newest-first fetch: one review per whole second, both edges included."""
    for timestamp in range(int(end), int(start) - 1, -1):
        yield item(timestamp)


@pytest.mark.parametrize("windows", [1, 4])
def test_newest_max_items_whatever_the_window_count(windows):
    items = fetch_windows(one_per_second, 0, 400, windows, 50)
    assert [i.source_timestamp for i in items] == list(range(400, 350, -1))


def test_full_window_without_a_limit_keeps_each_boundary_review_once():
    items = fetch_windows(one_per_second, 0, 400, 4, None)
    assert [i.source_timestamp for i in items] == list(range(400, -1, -1))


def test_older_windows_stop_once_newer_ones_hold_the_limit():
    pulled, newest_closed, lock = {}, threading.Event(), threading.Lock()

    def fetch(start, end):
        if start < 300:
            newest_closed.wait(5)  # Older windows start only once the newest has stopped.
        try:
            for review in one_per_second(start, end):
                with lock:
                    pulled[start] = pulled.get(start, 0) + 1
                yield review
        finally:
            if start >= 300:
                newest_closed.set()
    items = fetch_windows(fetch, 0, 400, 4, 50)
    assert [i.source_timestamp for i in items] == list(range(400, 350, -1))
    # The newest stops at the limit; each older one after the review it shares with its newer
    # neighbour (skipped) and its first own review.
    assert pulled == {300: 50, 200: 2, 100: 2, 0: 2}


def test_a_failing_window_stops_the_others():
    pulled, started = [], threading.Barrier(2, timeout=5)

    def fetch(start, end):
        started.wait()
        if start == 0:
            raise RuntimeError("Steam GetAppReviews HTTP 503")
        for review in one_per_second(start, end):
            pulled.append(review.source_timestamp)
            yield review
            if review.source_timestamp == int(end) - 5:
                threading.Event().wait(0.2)  # Let the failure land mid-window.
    with pytest.raises(RuntimeError, match="503"):
        fetch_windows(fetch, 0, 2000, 2, None)
    assert len(pulled) < 100


def test_day_edges_follow_utc_midnights():
    assert day_edges(0.5 * DAY, 2.5 * DAY) == [2.5 * DAY, 2 * DAY, 1 * DAY, 0.5 * DAY]
    assert day_edges(0.5 * DAY, 2 * DAY) == [2 * DAY, 1 * DAY, 0.5 * DAY]  # until on a midnight
    assert day_edges(0.2 * DAY, 0.7 * DAY) == [0.7 * DAY, 0.2 * DAY]


def per_day(counts):
    """A fake newest-first day fetch over reviews spread evenly through each listed day."""
    stamps = sorted((day * DAY + DAY * (i + 0.5) / n for day, n in counts.items()
                     for i in range(n)), reverse=True)
    pulled = Counter()

    def fetch(start, end, on_total):
        inside = [t for t in stamps if start <= t <= end]
        on_total(len(inside))
        for t in inside:
            pulled[int(start // DAY)] += 1
            yield item(t)
    return fetch, pulled


def test_sample_keeps_one_share_of_every_day_and_stops_at_each_quota():
    fetch, pulled = per_day({0: 40, 1: 0, 2: 100})
    items = sample_days(fetch, 0, 3 * DAY, 0.5, 4)
    kept = Counter(int(i.source_timestamp // DAY) for i in items)
    assert kept == {2: 50, 0: 20}
    assert pulled == kept  # No day reads past its quota.
    assert [i.source_timestamp for i in items] == sorted((i.source_timestamp for i in items),
                                                         reverse=True)


def test_sample_counts_a_midnight_review_in_the_newer_day_only():
    def fetch(start, end, on_total):
        inside = [t for t in (2 * DAY, 1.5 * DAY) if start <= t <= end]
        on_total(len(inside))
        yield from map(item, inside)
    items = sample_days(fetch, DAY, 2.5 * DAY, 1.0, 2)
    assert [i.source_timestamp for i in items] == [2 * DAY, 1.5 * DAY]


@pytest.fixture
def offline(monkeypatch, tmp_path):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AUTHOR_HASH_SALT", "test-only-salt")
    monkeypatch.setattr(socket.socket, "connect", lambda *a, **k: pytest.fail("network used"))
    path = Path(__file__).resolve().parents[1] / "scripts" / "pull_steam.py"
    spec = importlib.util.spec_from_file_location("pull_steam_sample", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "load_env", lambda: None)  # Never read the real .env.
    return module


def steam_site(stamps):
    """A fake GetAppReviews: date-range filter, newest first, 100 a page, page-index cursors."""
    calls = []

    def handler(request):
        params = request.url.params
        calls.append(dict(params))
        start, end = int(params["date_range_start"]), int(params["date_range_end"])
        inside = [t for t in stamps if start <= t <= end]
        size = int(params["num_per_page"])
        page = 0 if params["cursor"] == "*" else int(params["cursor"])
        reviews = [{"recommendationid": str(t), "review": f"review {t}", "timestamp_created": t,
                    "author": {"steamid": "76561198000000001"}}
                   for t in inside[page * size:(page + 1) * size]]
        cursor = str(page + 1) if reviews else params["cursor"]
        return httpx.Response(200, json={"response": {
            "reviews": reviews, "cursor": cursor, "total_matching": len(inside)}})
    return handler, calls


def test_pull_steam_samples_every_day_above_the_limit(offline):
    now = int(datetime.now(UTC).timestamp())
    stamps = list(range(now - 60, now - 3 * DAY, -864))  # 100 a day, newest first
    handler, calls = steam_site(stamps)
    day = datetime.now(UTC).date()
    assert offline.main(["--app-id", "7", "--per-app", "--days", "3", "--max-items", "150",
                         "--windows", "4", "--sample", "--date", day.isoformat()],
                        lambda **kw: httpx.Client(transport=httpx.MockTransport(handler))) == 0
    target = raw_path("steam", day, app="7")
    kept = read_jsonl(target, RawItem)
    assert abs(len(kept) - 150) <= 2  # One rounding per UTC day.
    totals = Counter(t // DAY for t in stamps)
    for utc_day, count in Counter(int(i.source_timestamp) // DAY for i in kept).items():
        assert abs(count - totals[utc_day] * 150 / len(stamps)) <= 1
    assert len(set(int(i.source_timestamp) // DAY for i in kept)) == len(totals)
    # One count, then one page per UTC day: every quota fits in a first page.
    assert calls[0]["num_per_page"] == "1" and len(calls) == 1 + len(totals)
    coverage = read_coverage(target)
    assert abs(coverage["since"] - (now - 3 * DAY)) < 60  # The whole window, but marked a sample.
    assert coverage["sample"] == {"rate": 150 / len(stamps), "max_items": 150}


def test_pull_steam_under_the_limit_pulls_everything(offline):
    now = int(datetime.now(UTC).timestamp())
    stamps = list(range(now - 60, now - 3 * DAY, -864))
    handler, calls = steam_site(stamps)
    day = datetime.now(UTC).date()
    assert offline.main(["--app-id", "7", "--per-app", "--days", "3", "--max-items", "1000",
                         "--windows", "4", "--sample", "--date", day.isoformat()],
                        lambda **kw: httpx.Client(transport=httpx.MockTransport(handler))) == 0
    assert len(read_jsonl(raw_path("steam", day, app="7"), RawItem)) == len(stamps)
    assert calls[0]["num_per_page"] == "1"  # The preliminary count, then ordinary windows.
    assert "sample" not in read_coverage(raw_path("steam", day, app="7"))
