"""A changing source count is not permission to silently accept a truncated export."""

import httpx
import pytest

from unwrapathon.ingest.adapters.steam import SteamAdapter


def run_pull(*, total=400, second_count=399, second_changed=False,
             stalled=False, failure=False, changing_total=False, max_items=None):
    calls = []
    attempt = 0

    def handler(request):
        nonlocal attempt
        cursor = request.url.params["cursor"]
        if cursor == "*":
            attempt += 1
        calls.append((attempt, dict(request.url.params)))
        if failure and attempt >= 2:
            return httpx.Response(503)
        offset = 0 if cursor == "*" else int(cursor)
        count = 399 if attempt == 1 else second_count
        reviews = [{"recommendationid": str(i + (1000 if second_changed and attempt == 2 else 0)),
                    "timestamp_created": 100, "review": "A review", "author": {}}
                   for i in range(offset, min(offset + 100, count))]
        next_cursor = str(offset + 100) if reviews else cursor
        if stalled and offset == 300:
            next_cursor = cursor
        return httpx.Response(200, json={"response": {
            "reviews": reviews, "cursor": next_cursor,
            "total_matching": total + (1 if changing_total and offset == 100 else 0)}})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = SteamAdapter(b"salt", client, sleep_fn=lambda _: None)
        items = list(adapter.fetch(381210, 0, until=200, max_items=max_items))
    return items, calls


def test_stable_small_discrepancy_is_rechecked_and_recorded(caplog):
    items, calls = run_pull()
    assert len(items) == len({item.external_id for item in items}) == 399
    assert len(calls) == 10
    assert calls[0][1] == calls[5][1]  # same frozen window and filters
    assert all(item.metadata["pull_quality"] == {
        "status": "count_discrepancy", "reported": 400, "retrieved": 399,
        "missing": 1, "since": 0, "until": 200, "verified_passes": 2,
    } for item in items)
    assert sum("FALLBACK: Steam count discrepancy" in m for m in caplog.messages) == 1


def test_retry_can_recover_missing_review_without_duplicates():
    items, calls = run_pull(second_count=400)
    assert len(items) == len({item.external_id for item in items}) == 400
    assert "pull_quality" not in items[0].metadata
    assert len(calls) == 10


@pytest.mark.parametrize("kwargs", [
    {"total": 402},  # exceeds 0.5%
    {"second_count": 398},  # different set on replay
    {"second_changed": True},  # same count is insufficient
    {"stalled": True},
    {"changing_total": True},
])
def test_unconfirmed_or_large_gap_still_fails(kwargs):
    with pytest.raises(RuntimeError, match="ended at"):
        run_pull(**kwargs)


def test_failed_confirmation_still_fails():
    with pytest.raises(RuntimeError, match="HTTP 503"):
        run_pull(failure=True)


def test_explicit_cap_does_not_trigger_discrepancy_recheck():
    items, calls = run_pull(max_items=5)
    assert len(items) == 5 and len(calls) == 1
    assert "pull_quality" not in items[0].metadata
