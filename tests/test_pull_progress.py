"""Parallel pulls retain completed windows and expose progress before publication."""

from threading import Barrier, RLock
from types import SimpleNamespace

import pytest

from unwrapathon.contracts import RawItem
from unwrapathon.hub.jobs import JobManager
from unwrapathon.ingest.pull_window import fetch_windows


def item(stamp):
    return RawItem(source_type="steam", source_uri="https://example.test/review",
                   external_id=str(stamp), text="An example review", author_hash="",
                   source_timestamp=stamp, metadata={})


def test_all_windows_run_concurrently_and_completed_windows_are_reused(tmp_path):
    barrier = Barrier(4, timeout=5)
    calls = []

    def fetch(start, end):
        calls.append((start, end))
        barrier.wait()
        if start == 0:
            raise RuntimeError("interrupted oldest window")
        return [item(start + 1)]

    with pytest.raises(RuntimeError, match="interrupted"):
        fetch_windows(fetch, 0, 40 * 86400, 4, 100, checkpoint_dir=tmp_path)
    assert len(calls) == 4 and len(list(tmp_path.glob('*.jsonl'))) == 3
    retried = []

    def resume(start, end):
        retried.append((start, end))
        return [item(start + 1)]

    rows = fetch_windows(resume, 1, 40 * 86400, 4, 100, checkpoint_dir=tmp_path)
    assert retried == [(1, 10 * 86400)]  # only the changed/unfinished edge
    assert len(rows) == len({r.external_id for r in rows}) == 4
    assert [r.source_timestamp for r in rows] == sorted((r.source_timestamp for r in rows), reverse=True)


def test_checkpoints_keep_cap_identity_and_never_publish_failed_generator(tmp_path):
    def broken(start, end):
        yield item(start)
        raise RuntimeError("missing page")
    with pytest.raises(RuntimeError, match="missing page"):
        fetch_windows(broken, 0, 100, 1, 10, checkpoint_dir=tmp_path)
    assert not list(tmp_path.glob('*.jsonl'))
    calls = []
    def fetch(start, end):
        calls.append((start, end))
        return [item(5), item(6)]
    fetch_windows(fetch, 0, 100, 1, 10, checkpoint_dir=tmp_path)
    fetch_windows(fetch, 0, 100, 1, 10, checkpoint_dir=tmp_path)
    fetch_windows(fetch, 0, 100, 1, 20, checkpoint_dir=tmp_path)
    assert len(calls) == 2


def test_progress_aggregates_windows_without_finishing_pull_or_double_counting():
    manager = SimpleNamespace(lock=RLock(), _save=lambda job: None)
    job = {"raw": {"records": None}, "log_tail": [], "hint": None, "stage": "pull"}
    for line in ["INFO adapter: Steam fetch window 1:2: 1000 reviews; 10 pages",
                 "INFO adapter: Steam fetch window 2:3: 500 reviews; 5 pages",
                 "INFO adapter: Steam fetch window 1:2: 100 reviews; 11 pages"]:
        JobManager._line(manager, job, line)
    assert job["raw"]["fetched_reviews"] == 1500
    assert job["raw"]["fetched_pages"] == 16
    assert job["raw"]["records"] is None and job["stage"] == "pull"


def test_one_global_budget_stops_before_older_windows():
    calls = []
    def limited(start, end, budget):
        calls.append((start, end, budget))
        return [item(stamp) for stamp in range(int(end), int(start), -1)][:budget]
    rows = fetch_windows(lambda *_: pytest.fail("unbudgeted pull"), 0, 400, 4, 125,
                         fetch_limited=limited)
    assert calls == [(300, 400, 125), (200, 300, 25)]
    assert len(rows) == 125
    assert [row.source_timestamp for row in rows] == list(range(400, 275, -1))


def test_boundary_duplicates_do_not_spend_the_remaining_budget():
    calls = []
    def limited(start, end, budget):
        calls.append((start, end, budget))
        return [item(stamp) for stamp in range(int(end), int(start) - 1, -1)][:budget]
    rows = fetch_windows(lambda *_: pytest.fail("unbudgeted pull"), 0, 40, 4, 15,
                         fetch_limited=limited)
    assert calls == [(30, 40, 15), (20, 30, 5)]
    assert [row.source_timestamp for row in rows] == list(range(40, 25, -1))


def test_larger_completed_checkpoint_satisfies_smaller_remaining_budget(tmp_path):
    def full(start, end):
        return [item(stamp) for stamp in range(int(end), int(start), -1)]
    fetch_windows(full, 0, 400, 4, 125, checkpoint_dir=tmp_path)
    rows = fetch_windows(lambda *_: pytest.fail("unexpected fetch"), 0, 400, 4, 125,
                         checkpoint_dir=tmp_path,
                         fetch_limited=lambda *_: pytest.fail("cached data must suffice"))
    assert len(rows) == 125 and rows[-1].source_timestamp == 276


def test_exhausted_windows_pass_only_the_unfilled_budget_onward():
    budgets = []
    def limited(start, end, budget):
        budgets.append(budget)
        return [item(end - 1)]
    rows = fetch_windows(lambda *_: pytest.fail("unbudgeted pull"), 0, 400, 4, 100,
                         fetch_limited=limited)
    assert budgets == [100, 99, 98, 97] and len(rows) == 4
