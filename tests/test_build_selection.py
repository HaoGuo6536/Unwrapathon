"""The requested window and cap apply to cached rebuilds as well as fresh pulls."""

import json
from datetime import UTC, date, datetime

import pytest
from test_build_dataset import cli  # noqa: F401 -- reuse the isolated CLI fixture

from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord, RawItem
from unwrapathon.hub.jobs import BuildRequest
from unwrapathon.ingest.cache import write_coverage
from unwrapathon.ingest.pull_window import plan
from unwrapathon.ingest.stage import run_stage
from unwrapathon.io import read_jsonl, write_jsonl_atomic
from unwrapathon.paths import processed_dir, raw_path

END = 1_790_000_000
DAY = 86400


@pytest.fixture
def reviews(tmp_path, monkeypatch):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    path = raw_path("steam", datetime.now(UTC).date(), app="1")
    rows = [RawItem(source_type="steam", source_uri=f"https://example.test/{i}",
                    external_id=str(i), author_hash="", source_timestamp=END - age * DAY,
                    text=f"Unique detailed customer review number {i} about the application.",
                    metadata={"adapter_version": "1", "fetched_at": END, "app_id": 1})
            for i, age in enumerate([0, 1, 7, 20, 60, 100])]
    write_jsonl_atomic(path, rows)
    write_coverage(path, END - 120 * DAY, 120)
    return path, rows


def select(path, days, limit):
    stats = run_stage("steam_1", Settings(), [str(path)], window_days=days,
                      selection_end=END, max_items=limit, replace_records=True)
    directory = processed_dir("steam_1")
    records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    manifest = json.loads((directory / "dataset.json").read_text())
    return stats, {r.provenance.external_id for r in records}, manifest


def test_cached_rebuild_shrinks_and_expands_both_selectors(reviews):
    path, _ = reviews
    before = path.read_bytes()
    assert select(path, 90, 2)[1] == {"0", "1"}
    assert select(path, 14, 100)[1] == {"0", "1", "2"}
    stats, ids, manifest = select(path, 90, 100_000)
    assert ids == {"0", "1", "2", "3", "4"}
    assert stats["selected_reviews"] == 5 and stats["outside_window"] == 1
    assert manifest["window_days"] == 90
    assert manifest["selection"]["source_exhausted"] is True
    assert path.read_bytes() == before


def test_limit_reached_and_unknown_coverage_do_not_claim_exhaustion(reviews):
    path, _ = reviews
    assert select(path, 90, 2)[2]["selection"]["source_exhausted"] is False
    path.with_suffix(".window.json").unlink()
    assert select(path, 90, 100)[2]["selection"]["source_exhausted"] is False


def test_empty_selection_keeps_previous_records(reviews):
    path, _ = reviews
    select(path, 90, 5)
    records = processed_dir("steam_1") / "records.jsonl"
    before = records.read_bytes()
    with pytest.raises(ValueError, match="0 reviews in the selected window"):
        run_stage("steam_1", Settings(), [str(path)], window_days=1,
                  selection_end=END + 10 * DAY, max_items=5, replace_records=True)
    assert records.read_bytes() == before


def test_cap_increase_fetches_past_cached_steam_boundary(reviews):
    path, rows = reviews
    write_jsonl_atomic(path, rows[:2])
    write_coverage(path, rows[1].source_timestamp, 90)
    since, until, budget = plan(path, 90, END, True, 3)
    assert since == END - 90 * DAY and until == rows[1].source_timestamp
    assert budget == 2  # cached inclusive boundary plus one additional review


def test_legacy_cache_with_unknown_coverage_is_refetched(reviews):
    path, _ = reviews
    path.with_suffix(".window.json").unlink()
    assert plan(path, 90, END, True, 100_000) == (END - 90 * DAY, END, 100_000)


@pytest.mark.parametrize("source", ["steam", "gplay"])
@pytest.mark.parametrize("count", [1, 200])
def test_source_exhaustion_ends_below_requested_cap(source, count):
    import httpx
    from test_adapters import SALT, play_token, review, steam_review

    from unwrapathon.ingest.adapters.app_store import GooglePlayAdapter
    from unwrapathon.ingest.adapters.steam import SteamAdapter

    calls = []
    if source == "gplay":
        def fetch(*args, **kwargs):
            calls.append(kwargs)
            assert len(calls) <= 2
            return [review(str(i)) for i in range(count)], play_token()
        items = list(GooglePlayAdapter(SALT, fetch, sleep_fn=lambda _: None).fetch(
            "com.example", 0, max_items=100_000))
    else:
        def fetch(request):
            calls.append(request)
            assert len(calls) <= 2
            rows = [steam_review(str(i)) for i in range(count)] if len(calls) == 1 else []
            return httpx.Response(200, json={"response": {
                "reviews": rows, "cursor": "end", "total_matching": count}})
        with httpx.Client(transport=httpx.MockTransport(fetch)) as client:
            items = list(SteamAdapter(SALT, client, sleep_fn=lambda _: None).fetch(
                1, 0, max_items=100_000))
    assert len(items) == count and len(calls) == 2


def test_large_day_window_stops_at_epoch_and_fully_covered_cache_skips(reviews):
    path, _ = reviews
    write_coverage(path, 0, 100_000)
    assert plan(path, 100_000, END, True, 100_000) is None
    new = path.parent / "new.jsonl"
    assert plan(new, 100_000, END, False, 100_000) == (0, END, 100_000)


@pytest.mark.parametrize("days,limit", [(730, 100_000), (1, 1)])
def test_request_values_reach_pull_and_pipeline_without_chunking(cli, days, limit):  # noqa: F811
    request = BuildRequest(source="steam", app_id="1", days=days, max_items=limit)
    assert request.chunk_days == 0
    assert cli.main(request.argv(["python", "build_dataset.py"])[2:]) == 0
    pull, pipeline = [row[0] for row in cli.calls]
    assert pull[pull.index("--days") + 1] == str(days)
    assert pull[pull.index("--max-items") + 1] == str(limit)
    assert pipeline[pipeline.index("--window-days") + 1] == str(days)
    assert pipeline[pipeline.index("--max-items") + 1] == str(limit)
    assert "--replace-records" in pipeline


def test_pipeline_cli_applies_selection_to_existing_records(cli, reviews, monkeypatch):  # noqa: F811
    path, _ = reviews
    select(path, 90, 100)
    runner = cli.load_script("run_pipeline")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    assert runner.main(["--dataset", "steam_1", "--raw", str(path), "--no-split",
                        "--until", "ingest", "--offline", "--replace-records",
                        "--window-days", "14", "--selection-end", str(END),
                        "--max-items", "2"]) == 0
    records = read_jsonl(processed_dir("steam_1") / "records.jsonl", EvidenceRecord)
    assert {r.provenance.external_id for r in records} == {"0", "1"}


def test_a_day_sample_never_claims_exhaustion(reviews):
    path, _ = reviews
    write_coverage(path, END - 120 * DAY, 120, sample={"rate": 0.5, "max_items": 100})
    assert select(path, 90, 100)[2]["selection"]["source_exhausted"] is False


def sampled_cache(days, max_items, day=None):
    path = raw_path("steam", day or datetime.now(UTC).date(), app="1")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"text": "Stub sampled review for mocked pipeline"}\n', encoding="utf-8")
    write_coverage(path, END - days * DAY, days, sample={"rate": 0.25, "max_items": max_items})
    return path


def steam_pulls(module):
    return [call[0] for call in module.calls if call[0][1].endswith("pull_steam.py")]


@pytest.mark.parametrize("request_args,day,why", [
    (["--days", "30", "--max-items", "10"], None, "it samples 90 days, not 30"),
    (["--days", "90", "--max-items", "20"], None, "it samples 10 reviews, not 20"),
    # That day's file was sampled up to its pull time, not up to the end date's midnight.
    (["--days", "90", "--max-items", "10", "--end-date", "2020-01-01"], date(2020, 1, 1),
     "it samples a window with a different end date"),
])
def test_a_sample_for_another_request_is_pulled_again(cli, capsys, request_args, day, why):  # noqa: F811
    path = sampled_cache(90, 10, day)
    assert cli.main(["--steam", "1", *request_args, "--no-serve"]) == 0
    pull, = steam_pulls(cli)
    assert "--extend" not in pull  # A fresh pull, never an extension of the old sample.
    assert f"cached raw is a day sample for another request ({why}); pulling again" in capsys.readouterr().out
    assert not path.with_suffix(".window.json").exists()  # Discarded; the fake pull writes none.


def test_the_same_sample_request_reuses_the_cache(cli, capsys):  # noqa: F811
    sampled_cache(90, 10)
    assert cli.main(["--steam", "1", "--days", "90", "--max-items", "10", "--no-serve"]) == 0
    assert steam_pulls(cli) == [] and "1: cached (" in capsys.readouterr().out


def test_offline_keeps_a_mismatched_sample_with_a_warning(cli, capsys):  # noqa: F811
    path = sampled_cache(90, 10)
    assert cli.main(["--steam", "1", "--days", "30", "--max-items", "10", "--offline", "--no-serve"]) == 0
    assert steam_pulls(cli) == [] and path.exists()
    assert "WARNING: 1: cached raw is a day sample for another request" in capsys.readouterr().out
