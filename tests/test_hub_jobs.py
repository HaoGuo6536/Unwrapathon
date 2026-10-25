"""H3 validation and H4 subprocess lifecycle, always using isolated fake builds."""

import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from test_hub_app import URL, hub_for, no_outbound  # noqa: F401 -- shared network guard.

from unwrapathon.hub.jobs import ACTIVE, CACHED_HINT, STAGES, BuildRequest
from unwrapathon.paths import raw_path

FAKE = Path(__file__).parent / "fixtures/fake_hub_build.py"


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    return tmp_path / "processed", tmp_path / "cache/labels", tmp_path / "cache/builds"


def fake_command(setup, mode="success", answers=0, delay=0.12):
    root, labels, _ = setup
    return [sys.executable, str(FAKE), "--processed-root", str(root), "--labels-cache", str(labels),
            "--mode", mode, "--answers", str(answers), "--delay", str(delay)]


def make_hub(setup, **kwargs):
    from unwrapathon.hub.app import create_hub
    root, labels, builds = setup
    return create_hub(root, labels_cache=labels, builds_root=builds,
                      build_command=kwargs.pop("build_command", fake_command(setup)),
                      rehearsal_command=kwargs.pop("rehearsal_command", fake_command(setup, "rehearse", 2)),
                      **kwargs)


def start(client, **kwargs):
    response = client.post("/builds", json={"source": "steam", "app_id": "10", "rehearse_c8": False, **kwargs})
    assert response.status_code == 202, response.text
    return response.json()["job_id"]


def wait_job(client, job_id, predicate=lambda j: j["state"] not in ACTIVE, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get("/builds/" + job_id)
        assert response.status_code == 200
        job = response.json()
        if predicate(job):
            return job
        time.sleep(0.03)
    pytest.fail(f"job did not reach expected state: {job}")


BAD_INPUTS = [
    {"app_id": "--rebuild"}, {"app_id": "-1"}, {"app_id": "0"}, {"app_id": "01"},
    {"app_id": "abc"}, {"app_id": "12;whoami"}, {"app_id": "12&dir"}, {"app_id": "$(id)"},
    {"app_id": "../10"}, {"app_id": "C:\\10"}, {"app_id": "CON"}, {"app_id": "1" * 151},
    {"app_id": "1" * 60}, {"app_id": 10}, {"app_id": "10\n"}, {"app_id": "１２"},
    {"source": "gplay", "app_id": "com.x;dir"}, {"source": "gplay", "app_id": "com/x"},
    {"source": "gplay", "app_id": "CON.app"}, {"source": "gplay", "app_id": "com.example-app"},
    {"source": "gplay", "app_id": "com." + "x" * 148}, {"source": "gplay", "app_id": "1com.x"},
    {"source": "gplay", "app_id": "com.x.."}, {"source": "youtube"},
    {"days": 0}, {"days": 366}, {"days": "90"}, {"days": True},
    {"max_items": 99}, {"max_items": 50001}, {"max_items": 10.5},
    {"language": "en-US"}, {"language": "e"}, {"language": "a" * 21}, {"language": "english\n"},
    {"lang": "english"}, {"lang": "en-us"}, {"lang": "EN"}, {"country": "USA"}, {"country": "u;"},
    {"title": "x" * 121}, {"dataset": "custom"}, {"offline": "true"}, {"rebuild": 1},
]


@pytest.mark.parametrize("bad", BAD_INPUTS)
def test_h3_invalid_inputs_never_spawn(setup, monkeypatch, bad):
    spawn = Mock(side_effect=AssertionError("must not spawn"))
    monkeypatch.setattr("unwrapathon.hub.jobs.subprocess.Popen", spawn)
    with TestClient(make_hub(setup), base_url=URL) as client:
        response = client.post("/builds", json={"source": "steam", "app_id": "10", **bad})
        assert response.status_code == 422, response.text
        spawn.assert_not_called()
        assert client.get("/builds").json() == []


@pytest.mark.parametrize("source,app", [("steam", "1145360"), ("steam", "2246340"),
                                         ("gplay", "com.google.android.youtube")])
@pytest.mark.parametrize("rebuild", [False, True])
def test_h3_protected_never_spawn(setup, monkeypatch, source, app, rebuild):
    spawn = Mock(side_effect=AssertionError("must not spawn"))
    monkeypatch.setattr("unwrapathon.hub.jobs.subprocess.Popen", spawn)
    with TestClient(make_hub(setup), base_url=URL) as client:
        assert client.post("/builds", json={"source": source, "app_id": app, "rebuild": rebuild}).status_code == 403
        spawn.assert_not_called()


def test_h3_exists_and_incomplete_rebuild_never_spawn(setup, monkeypatch):
    (setup[0] / "steam_10").mkdir(parents=True)
    spawn = Mock(side_effect=AssertionError("must not spawn"))
    monkeypatch.setattr("unwrapathon.hub.jobs.subprocess.Popen", spawn)
    with TestClient(make_hub(setup), base_url=URL) as client:
        response = client.post("/builds", json={"source": "steam", "app_id": "10"})
        assert response.status_code == 409 and response.json() == {"exists": True, "slug": "steam_10"}
        assert client.post("/builds", json={"source": "steam", "app_id": "10", "rebuild": True}).status_code == 422
        spawn.assert_not_called()


def test_h3_argv_is_list_and_title_never_enters_command():
    request = BuildRequest(source="gplay", app_id="com.Example_app", lang="en-US", country="gb",
                           title='; $(whoami) " --rebuild', rebuild=True, offline=True)
    assert request.argv(["python", "fake.py"]) == ["python", "fake.py", "--gplay", "com.Example_app",
        "--no-serve", "--ui", "none", "--days", "90", "--max-items", "10000",
        "--chunk-days", "30", "--min-topics", "5", "--lang", "en-US",
        "--country", "gb", "--rebuild", "--offline"]


def test_h4_success_stages_catalog_open_and_durable_log(setup):
    hub = make_hub(setup, build_command=fake_command(setup, answers=2))
    with TestClient(hub, base_url=URL) as client:
        job_id = start(client, title="Fixture game")
        progress = []
        job = wait_job(client, job_id, predicate=lambda j: progress.append(j) or j["state"] not in ACTIVE)
        assert job["state"] == "succeeded", job
        assert job["stages_done"] == list(STAGES[:-1])
        assert [len(j["stages_done"]) for j in progress] == sorted(len(j["stages_done"]) for j in progress)
        assert all(j["stages_done"] == list(STAGES[:len(j["stages_done"])]) for j in progress)
        assert job["gemini_answers"] == 2 and job["raw"]["records"] == 12
        assert job["summary"]["topics"] == 2 and job["summary"]["verdicts"]["VERIFIED"] == 1
        assert job["elapsed_s"] > 0
        assert client.get("/datasets").json()[0]["title"] == "Fixture game"
        assert client.get("/d/steam_10/topics").status_code == 200
        saved = json.loads((setup[2] / job_id / "job.json").read_text())
        assert saved == job
        log = (setup[2] / job_id / "log.txt").read_text()
        assert "ingest: 0.123s" in log and "unwrapped: 0.123s" in log
        assert client.get("/builds").json()[0] == {k: v for k, v in job.items() if k != "log_tail"}


@pytest.mark.parametrize("mode,state,error,hint", [
    ("fail", "failed", "FAILED pipeline: fixture failure", "cluster floor"),
    ("zero", "failed", "FAILED pull: 0 reviews", "widen the window or check the language"),
    ("quota", "quota_stopped", "FAILED pipeline: exit 2", "resume after the daily reset"),
    ("exit2", "failed", "FAILED pipeline: not a quota failure", ""),
    ("tiny", "succeeded", None, "cluster floor"),
    ("store_down", "failed", "FAILED pull steam app 10: exit 1", ""),
])
def test_h4_failure_quota_and_small_pull_hints(setup, mode, state, error, hint):
    with TestClient(make_hub(setup, build_command=fake_command(setup, mode)), base_url=URL) as client:
        job = wait_job(client, start(client))
        assert job["state"] == state, job
        if error:
            assert any(error in line for line in job["log_tail"])
            if mode == "store_down":
                # The popup leads with the outage, not the exit code.
                assert job["error"].startswith("Could not fetch reviews: Steam is not responding")
                assert error.removeprefix("FAILED ") in job["error"]
            else:
                assert error in job["error"]
            assert not (setup[0] / "steam_10/display.json").exists()
        assert hint in (job["hint"] or "")


def test_h4_cap_and_resume_cache_hits(setup):
    hub = make_hub(setup, call_cap=3, build_command=fake_command(setup, answers=5, delay=0.3))
    with TestClient(hub, base_url=URL) as client:
        first = wait_job(client, start(client))
        assert first["state"] == "capped" and first["gemini_answers"] >= 3
        assert "resume to continue" in first["hint"]
        second = wait_job(client, start(client, rebuild=True))
        assert second["state"] == "succeeded", second
        assert second["gemini_answers"] <= 2
        assert any("cache hit:" in line for line in second["log_tail"])
        assert client.get("/builds").json()[0]["job_id"] == second["job_id"]


def test_h4_cap_stops_grandchild_within_five_seconds(setup):
    hub = make_hub(setup, call_cap=3, build_command=fake_command(setup, "tree", delay=0.15))
    with TestClient(hub, base_url=URL) as client:
        job_id = start(client)
        deadline = time.monotonic() + 5
        while len(list(setup[1].glob("grandchild-*.json"))) < 3 and time.monotonic() < deadline:
            time.sleep(0.02)
        assert (setup[1] / "grandchild.pid").exists()
        cap_time = time.monotonic()
        job = wait_job(client, job_id, timeout=5)
        assert job["state"] == "capped", job
        assert time.monotonic() - cap_time < 5
        before = {p.name for p in setup[1].glob("grandchild-*.json")}
        time.sleep(0.5)
        assert {p.name for p in setup[1].glob("grandchild-*.json")} == before
        # On Windows, prove the grandchild handle is signalled, not just that it paused writing.
        if os.name == "nt":
            import ctypes
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.OpenProcess.restype = ctypes.c_void_p
            kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            kernel.CloseHandle.argtypes = [ctypes.c_void_p]
            pid = int((setup[1] / "grandchild.pid").read_text())
            handle = kernel.OpenProcess(0x100000, False, pid)
            if handle:
                try:
                    assert kernel.WaitForSingleObject(handle, 0) == 0
                finally:
                    kernel.CloseHandle(handle)


def test_h4_cancel_and_single_flight_conflict(setup, monkeypatch):
    import unwrapathon.hub.jobs as module
    original = module.subprocess.Popen
    calls = []
    def spawn(command, **kwargs):
        calls.append(command)
        assert isinstance(command, list) and not kwargs.get("shell", False)
        return original(command, **kwargs)
    monkeypatch.setattr(module.subprocess, "Popen", spawn)
    with TestClient(make_hub(setup, build_command=fake_command(setup, "sleep")), base_url=URL) as client:
        job_id = start(client)
        wait_job(client, job_id, lambda j: j["raw"]["records"] == 12)
        assert client.post("/builds", json={"source": "steam", "app_id": "20"}).status_code == 409
        assert len(calls) == 1
        response = client.request("DELETE", "/builds/" + job_id, json={})
        assert response.status_code == 200 and response.json()["state"] == "cancelled"
        assert client.request("DELETE", "/builds/" + job_id, json={}).json()["state"] == "cancelled"
        assert client.request("DELETE", "/builds/missing", json={}).status_code == 404


def test_h4_restart_marks_running_job_interrupted(setup):
    with TestClient(make_hub(setup), base_url=URL) as client:
        job = wait_job(client, start(client))
    target = setup[2] / job["job_id"] / "job.json"
    job["state"] = "running"
    target.write_text(json.dumps(job))
    with TestClient(make_hub(setup), base_url=URL) as restarted:
        actual = restarted.get("/builds/" + job["job_id"]).json()
        assert actual["state"] == "interrupted" and "hub stopped" in actual["hint"]
        assert restarted.get("/builds").json()[0] == {k: v for k, v in actual.items() if k != "log_tail"}
        assert json.loads(target.read_text())["state"] == "interrupted"


def test_h4_cached_pull_rebuild_503_and_eviction(setup):
    hub = make_hub(setup)
    with TestClient(hub, base_url=URL) as client:
        wait_job(client, start(client))
        assert client.get("/d/steam_10/themes").status_code == 200
        old = hub.apps["steam_10"]
        path = raw_path("steam", datetime.now(UTC).date(), app="10")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fake cached pull\n")
        hub.jobs.build_command = fake_command(setup, answers=2, delay=0.3)
        job_id = start(client, rebuild=True)
        running = wait_job(client, job_id, lambda j: j["state"] == "running")
        assert running["raw"]["cached_today"] and running["hint"] == CACHED_HINT
        assert client.get("/d/steam_10/themes").status_code == 503
        assert client.get("/themes").status_code == 503
        job = wait_job(client, job_id)
        assert job["state"] == "succeeded" and job["hint"] == CACHED_HINT
        assert "steam_10" not in hub.apps
        assert client.get("/d/steam_10/topics").status_code == 200
        assert hub.apps["steam_10"] is not old


def test_h4_rehearsal_command_and_answers_counted(setup):
    hub = make_hub(setup, build_command=fake_command(setup, answers=2))
    with TestClient(hub, base_url=URL) as client:
        job = wait_job(client, start(client, rehearse_c8=True))
        assert job["state"] == "succeeded", job
        assert job["stages_done"] == list(STAGES) and job["gemini_answers"] == 4
        assert "attempts=2" in (setup[2] / job["job_id"] / "log.txt").read_text()


def test_h4_rehearsal_budget_reserved_without_misclassifying_as_capped(setup):
    with TestClient(make_hub(setup, call_cap=2, build_command=fake_command(setup, answers=1)), base_url=URL) as client:
        job = wait_job(client, start(client, rehearse_c8=True))
        assert job["state"] == "succeeded" and job["gemini_answers"] == 1
        assert "the note card was not rehearsed; it stays withheld" in job["hint"]
        assert not (setup[0] / "steam_10/ransom_rehearsals.jsonl").exists()


def test_h5_offline_build_no_rehearsal_or_answers(setup):
    hub = make_hub(setup, offline=True, build_command=fake_command(setup, answers=3))
    with TestClient(hub, base_url=URL) as client:
        job = wait_job(client, start(client, offline=True, rehearse_c8=True))
        assert job["state"] == "succeeded" and job["gemini_answers"] == 0
        assert "rehearse" not in job["stages_done"]
        assert not (setup[0] / "steam_10/ransom_rehearsals.jsonl").exists()


def test_h4_log_tail_bounded(setup):
    with TestClient(make_hub(setup, build_command=fake_command(setup, "verbose")), base_url=URL) as client:
        job = wait_job(client, start(client), timeout=20)
        assert job["state"] == "succeeded" and len(job["log_tail"]) == 200
        assert len((setup[2] / job["job_id"] / "log.txt").read_text().splitlines()) > 250


def test_h4_shutdown_cancels_owned_build(setup):
    hub = make_hub(setup, build_command=fake_command(setup, "sleep"))
    with TestClient(hub, base_url=URL) as client:
        job_id = start(client)
        wait_job(client, job_id, lambda j: j["raw"]["records"] == 12)
    assert hub.jobs.get(job_id)["state"] == "cancelled"
    assert not hub.jobs.thread.is_alive()


def test_h4_watchdog_does_not_wait_for_catalog_lock(setup):
    hub = make_hub(setup, call_cap=3, build_command=fake_command(setup, "tree", delay=0.15))
    with TestClient(hub, base_url=URL) as client:
        job_id = start(client)
        deadline = time.monotonic() + 5
        while not (setup[1] / "grandchild.pid").exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert (setup[1] / "grandchild.pid").exists()
        with hub.lock:  # Simulate a slow create_app while the child keeps producing answers.
            time.sleep(1)
            count = len(list(setup[1].glob("grandchild-*.json")))
            time.sleep(0.4)
            assert len(list(setup[1].glob("grandchild-*.json"))) == count
        assert wait_job(client, job_id)["state"] == "capped"


def test_h4_process_cleanup_failure_disables_further_builds(setup, monkeypatch):
    import unwrapathon.hub.jobs as module
    original = module.stop_tree
    def failed_cleanup(child):
        original(child)  # Still clean up the real fixture process; simulate an uncertain result.
        raise OSError("fixture cleanup failure")
    monkeypatch.setattr(module, "stop_tree", failed_cleanup)
    hub = make_hub(setup, call_cap=2, build_command=fake_command(setup, answers=5, delay=0.2))
    with TestClient(hub, base_url=URL) as client:
        job = wait_job(client, start(client))
        assert job["state"] == "failed"
        assert "cleanup failed" in job["error"]
        assert client.post("/builds", json={"source": "steam", "app_id": "20"}).status_code == 503


def test_h4_exact_cap_exit_zero_succeeds_when_watchdog_did_not_stop_child(setup):
    hub = make_hub(setup, call_cap=3, build_command=fake_command(setup, answers=1))
    with TestClient(hub, base_url=URL) as client:
        job = wait_job(client, start(client, rehearse_c8=True))
        assert job["state"] == "succeeded" and job["gemini_answers"] == 3
        assert (setup[0] / "steam_10/display.json").exists()


def test_h4_spawn_failure_is_durable(setup):
    with TestClient(make_hub(setup, build_command=["nonexistent-fixture-executable"]), base_url=URL) as client:
        job = wait_job(client, start(client))
        assert job["state"] == "failed" and "FAILED runner: FileNotFoundError" in job["error"]
        assert json.loads((setup[2] / job["job_id"] / "job.json").read_text())["state"] == "failed"


def test_h4_cached_pull_detected_from_stdout(setup):
    with TestClient(make_hub(setup, build_command=fake_command(setup, "cached")), base_url=URL) as client:
        job = wait_job(client, start(client))
        assert job["state"] == "succeeded"
        assert job["raw"]["cached_today"] and CACHED_HINT in job["hint"]


@pytest.mark.parametrize("mode", ["rehearse1", "rehearse2"])
def test_h4_rehearsal_failure_keeps_built_dataset_succeeded(setup, mode):
    hub = make_hub(setup, rehearsal_command=fake_command(setup, mode))
    with TestClient(hub, base_url=URL) as client:
        job = wait_job(client, start(client, rehearse_c8=True, title="Keep this title"))
        assert job["state"] == "succeeded", job
        assert "the note card was not rehearsed; it stays withheld" in job["hint"]
        assert "daily reset" not in job["hint"]
        assert job["error"] is None
        assert client.get("/datasets").json()[0]["title"] == "Keep this title"


@pytest.mark.parametrize("mode,state", [("fail", "failed"), ("quota", "quota_stopped"),
                                        ("tree", "capped"), ("sleep", "cancelled")])
def test_h4_every_terminal_rebuild_evicts_loaded_app(setup, mode, state):
    hub = make_hub(setup, call_cap=3)
    with TestClient(hub, base_url=URL) as client:
        wait_job(client, start(client))
        assert client.get("/d/steam_10/themes").status_code == 200
        old = hub.apps["steam_10"]
        hub.jobs.build_command = fake_command(setup, mode)
        job_id = start(client, rebuild=True)
        if mode == "sleep":
            wait_job(client, job_id, lambda j: j["raw"]["records"] == 12)
            client.request("DELETE", "/builds/" + job_id, json={})
        assert wait_job(client, job_id)["state"] == state
        assert "steam_10" not in hub.apps
        assert client.get("/d/steam_10/themes").status_code == 200
        assert hub.apps["steam_10"] is not old


@pytest.mark.parametrize("offline", [False, True])
@pytest.mark.parametrize("inherited", [False, True])
def test_child_environment_uses_pre_embedder_snapshot(setup, monkeypatch, offline, inherited):
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"):
        if inherited:
            monkeypatch.setenv(key, "0")
        else:
            monkeypatch.delenv(key, raising=False)
    hub = make_hub(setup, build_command=fake_command(setup, "environment"))
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")
    with TestClient(hub, base_url=URL) as client:
        job = wait_job(client, start(client, offline=offline))
        assert job["state"] == "succeeded"
        environment = json.loads(next(line.removeprefix("ENVIRONMENT: ") for line in job["log_tail"]
                                      if line.startswith("ENVIRONMENT: ")))
        expected = ("0" if inherited else None)
        assert environment == dict.fromkeys(("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"), expected)


def test_resume_without_title_preserves_display_title(setup):
    hub = make_hub(setup)
    with TestClient(hub, base_url=URL) as client:
        wait_job(client, start(client, title="Original title"))
        assert wait_job(client, start(client, rebuild=True))["state"] == "succeeded"
        assert client.get("/datasets").json()[0]["title"] == "Original title"


@pytest.mark.parametrize("line,zero", [("game: 0 non-empty raw records", True),
    ("FAILED pull: 0 reviews in fixture", True), ("FAILED pull: 10 reviews in fixture", False),
    ("10 reviews are fine", False), ("note: quota stop", False)])
def test_log_hints_match_exact_build_signals(setup, line, zero):
    manager = make_hub(setup).jobs
    job = {"job_id": "parser", "state": "running", "started_at": time.time(), "stage": "pull",
           "stages_done": [], "hint": None, "log_tail": [], "raw": {"records": None}, "summary": {}}
    manager._line(job, line)
    assert job["hint"] == ("widen the window or check the language" if zero else None)


def test_incomplete_early_build_has_regenerable_hint(setup):
    (setup[0] / "steam_10").mkdir(parents=True)
    with TestClient(make_hub(setup), base_url=URL) as client:
        response = client.post("/builds", json={"source": "steam", "app_id": "10", "rebuild": True})
        assert response.status_code == 422
        assert response.json()["detail"] == (
            "an earlier build stopped before ingest; delete data/processed/steam_10 to start again (it is regenerable)")


def test_job_persistence_throttles_lines_but_flushes_state_changes(setup, monkeypatch):
    import unwrapathon.hub.jobs as module
    manager = make_hub(setup).jobs
    writes = []
    original = module.write_json_atomic
    def track(path, job):
        writes.append((time.monotonic(), job["state"]))
        original(path, job)
    monkeypatch.setattr(module, "write_json_atomic", track)
    job = {"job_id": "throttle", "state": "running", "started_at": time.time(), "hint": None,
           "log_tail": [], "raw": {}, "summary": {}}
    manager._save(job)
    for _ in range(250):
        manager._line(job, "fixture line")
    assert len(writes) == 1
    time.sleep(1.02)
    manager._line(job, "fixture later")
    assert len(writes) == 2
    job["state"] = "failed"
    manager._save(job)
    assert len(writes) == 3 and writes[-1][1] == "failed"


def test_interrupted_elapsed_time_freezes_at_restart(setup):
    target = setup[2] / "stale/job.json"
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps({"job_id": "stale", "slug": "steam_10", "state": "running",
                                  "started_at": time.time() - 20, "elapsed_s": 3, "log_tail": []}))
    first = make_hub(setup).jobs.get("stale")
    time.sleep(0.05)
    second = make_hub(setup).jobs.get("stale")
    # The hub was down for most of those 20 s: keep the last measured time, not wall time.
    assert first["state"] == "interrupted" and first["elapsed_s"] == 3
    assert first["elapsed_s"] == second["elapsed_s"]


def test_restart_kills_matching_live_child_tree(setup):
    import unwrapathon.hub.jobs as module
    options = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
               else {"start_new_session": True})
    child = subprocess.Popen(fake_command(setup, "tree", delay=0.05) + ["--steam", "10"], **options)
    try:
        deadline = time.monotonic() + 5
        while not (setup[1] / "grandchild.pid").exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        assert (setup[1] / "grandchild.pid").exists()
        created = module.process_created(child.pid)
        target = setup[2] / "orphan/job.json"
        target.parent.mkdir(parents=True)
        target.write_text(json.dumps({"job_id": "orphan", "slug": "steam_10", "state": "running",
            "started_at": time.time() - 5, "elapsed_s": 0, "log_tail": [],
            "child_pid": child.pid, "child_created_at": created}))
        hub = make_hub(setup)
        assert child.wait(timeout=3) is not None
        assert hub.jobs.get("orphan")["state"] == "interrupted"
        before = set(setup[1].glob("grandchild-*.json"))
        time.sleep(0.2)
        assert set(setup[1].glob("grandchild-*.json")) == before
        assert "WARNING" in (target.parent / "log.txt").read_text()
    finally:
        if child.poll() is None:
            module.stop_tree(child)


def test_restart_never_kills_reused_pid(setup, monkeypatch):
    import unwrapathon.hub.jobs as module
    target = setup[2] / "reused/job.json"
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps({"job_id": "reused", "slug": "steam_10", "state": "running",
        "started_at": time.time(), "elapsed_s": 0, "log_tail": [],
        "child_pid": os.getpid(), "child_created_at": "not this process"}))
    monkeypatch.setattr(module, "stop_pid_tree", Mock(side_effect=AssertionError("PID was reused")))
    assert make_hub(setup).jobs.get("reused")["state"] == "interrupted"


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object kill-on-close contract")
def test_windows_job_object_kills_tree_when_hub_owner_is_hard_killed(setup):
    import unwrapathon.hub.jobs as module
    root, labels, builds = setup
    script = (
        "import time\n"
        "from unwrapathon.hub.jobs import JobManager, BuildRequest\n"
        f"manager = JobManager({str(root)!r}, labels_cache={str(labels)!r}, builds_root={str(builds)!r}, "
        f"build_command={fake_command(setup, 'tree', delay=0.05)!r}, call_cap=10000)\n"
        "manager.submit(BuildRequest(source='steam', app_id='10', rehearse_c8=False))\n"
        "while True: time.sleep(0.1)\n"
    )
    owner = subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    child_pid = None
    try:
        deadline = time.monotonic() + 10
        while not (labels / "grandchild.pid").exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        assert (labels / "grandchild.pid").exists()
        job = json.loads(next(builds.glob("*/job.json")).read_text())
        child_pid = job["child_pid"]
        assert job["child_created_at"] == module.process_created(child_pid)
        owner.kill()  # Deliberately kill ONLY the owner, not its /T tree.
        owner.wait(timeout=3)
        grandchild = int((labels / "grandchild.pid").read_text())
        deadline = time.monotonic() + 5
        while (module.process_created(child_pid) or module.process_created(grandchild)) and time.monotonic() < deadline:
            time.sleep(0.02)
        assert module.process_created(child_pid) is None
        assert module.process_created(grandchild) is None
    finally:
        if owner.poll() is None:
            module.stop_tree(owner)
        if child_pid and module.process_created(child_pid):
            module.stop_pid_tree(child_pid)
        owner.stdout.close()


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object fallback")
def test_windows_job_assignment_failure_logs_pid_fallback(setup, monkeypatch):
    import unwrapathon.hub.jobs as module
    monkeypatch.setattr(module, "_WindowsJob", Mock(side_effect=OSError("fixture assignment failure")))
    with TestClient(make_hub(setup), base_url=URL) as client:
        job = wait_job(client, start(client))
        assert job["state"] == "succeeded"
        assert isinstance(job["child_pid"], int) and isinstance(job["child_created_at"], int)
        assert any("Job Object assignment failed" in line and "PID identity recovery" in line
                   for line in job["log_tail"])


def test_posix_restart_uses_process_group(setup, monkeypatch):
    from types import SimpleNamespace

    import unwrapathon.hub.jobs as module
    killpg = Mock()
    monkeypatch.setattr(module, "os", SimpleNamespace(name="posix", killpg=killpg))
    monkeypatch.setattr(module, "signal", SimpleNamespace(SIGKILL=9))
    module.stop_pid_tree(1234)
    killpg.assert_called_once_with(1234, module.signal.SIGKILL)


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object containment")
def test_contained_hub_kills_builds_that_escape_their_own_job(tmp_path):
    """A child joins its own job only after Popen; a contained hub covers that window."""
    import unwrapathon.hub.jobs as module
    marker = tmp_path / "interpreter.pid"
    # The owner contains itself, then starts a build through the venv launcher with a delay
    # before its per-build assignment would happen, and the build starts a grandchild.
    grandchild = f"import os, time; open({str(marker)!r}, 'w').write(str(os.getpid())); time.sleep(60)"
    build = f"import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', {grandchild!r}]); time.sleep(60)"
    owner_script = (
        "import subprocess, sys, time\n"
        "from unwrapathon.hub.jobs import _WindowsJob, contain_hub_process\n"
        "custody = contain_hub_process()\n"
        f"child = subprocess.Popen([sys.executable, '-c', {build!r}])\n"
        "time.sleep(0.2)\n"
        "nested = _WindowsJob(int(child._handle))  # A nested per-build job still assigns.\n"
        "print('nested ok', flush=True)\n"
        "time.sleep(60)\n"
    )
    owner = subprocess.Popen([sys.executable, "-c", owner_script], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True)
    pid = None
    try:
        deadline = time.monotonic() + 15
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        assert marker.exists()
        assert owner.stdout.readline().strip() == "nested ok"
        pid = int(marker.read_text())
        assert module.process_created(pid) is not None
        owner.kill()  # Only the owner: no /T, as when the hub is ended from Task Manager.
        owner.wait(timeout=3)
        deadline = time.monotonic() + 5
        while module.process_created(pid) is not None and time.monotonic() < deadline:
            time.sleep(0.02)
        assert module.process_created(pid) is None
    finally:
        if owner.poll() is None:
            module.stop_tree(owner)
        if pid and module.process_created(pid) is not None:
            module.stop_pid_tree(pid)
        owner.stdout.close()


def test_hub_cli_contains_itself_before_serving(monkeypatch):
    import runpy

    calls = []
    namespace = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/hub.py"), run_name="hub_cli")
    monkeypatch.setitem(namespace["main"].__globals__, "contain_hub_process", lambda: calls.append("contain"))
    monkeypatch.setitem(namespace["main"].__globals__, "create_hub", lambda *a, **k: calls.append("create"))
    monkeypatch.setattr(namespace["uvicorn"], "run", lambda *a, **k: calls.append("serve"))
    assert namespace["main"](["--ui", "none", "--offline", "--no-ask-model", "--port", "8799"]) == 0
    assert calls == ["contain", "create", "serve"]


def test_hub_cli_stops_without_openai_key_before_starting_anything(monkeypatch):
    import runpy

    calls = []
    namespace = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/hub.py"), run_name="hub_cli")
    for name in ("contain_hub_process", "create_hub", "check_port", "start_child"):
        monkeypatch.setitem(namespace["main"].__globals__, name, lambda *a, _name=name, **k: calls.append(_name))
    monkeypatch.setattr(namespace["uvicorn"], "run", lambda *a, **k: calls.append("serve"))
    monkeypatch.setenv("OPENAI_API_KEY", "")
    for ui in ("none", "react"):
        with pytest.raises(SystemExit, match="OPENAI_API_KEY is not set"):
            namespace["main"](["--ui", ui, "--port", "8799"])
    assert calls == []


WARM = Path(__file__).parent / "fixtures/fake_warm_worker.py"


def warm_hub(setup, **kwargs):
    return make_hub(setup, warm_worker=True, worker_command=[sys.executable, str(WARM)], **kwargs)


def alive(pid):
    from unwrapathon.hub.jobs import process_created
    return process_created(pid) is not None


def test_warm_worker_ready_at_start_runs_the_build_and_is_replaced(setup):
    hub = warm_hub(setup, build_command=fake_command(setup, answers=2))
    with TestClient(hub, base_url=URL) as client:
        first = json.loads((setup[2] / "spare.json").read_text())["pid"]
        assert alive(first)  # PLAN-020 D5: warming before any build is requested.
        job = wait_job(client, start(client, rehearse_c8=True))
        assert job["state"] == "succeeded" and job["child_pid"] == first, job
        argv = json.loads((setup[1] / "worker.argv").read_text())
        # In-process: the rehearsal runs inside the build, with the cap for its reservation.
        assert "--in-process" in argv and argv[argv.index("--call-cap") + 1] == "400"
        assert "--rehearse-question" in argv and job["gemini_answers"] == 2
        assert "attempts=" not in (setup[2] / job["job_id"] / "log.txt").read_text()
        second = json.loads((setup[2] / "spare.json").read_text())["pid"]
        assert second != first and alive(second)
    deadline = time.monotonic() + 5
    while alive(second) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not alive(second)  # Hub shutdown stops the idle spare.


def test_warm_worker_cancel_stops_it_and_next_build_gets_a_fresh_one(setup):
    hub = warm_hub(setup, build_command=fake_command(setup, "sleep"))
    with TestClient(hub, base_url=URL) as client:
        used = json.loads((setup[2] / "spare.json").read_text())["pid"]
        job_id = start(client)
        wait_job(client, job_id, lambda j: j["raw"]["records"] == 12 and j.get("child_pid") == used)
        assert client.request("DELETE", "/builds/" + job_id, json={}).json()["state"] == "cancelled"
        assert not alive(used)
        assert json.loads((setup[2] / "spare.json").read_text())["pid"] != used


def test_offline_warm_build_has_no_rehearsal_flags(setup):
    hub = warm_hub(setup, offline=True, build_command=fake_command(setup))
    with TestClient(hub, base_url=URL) as client:
        job = wait_job(client, start(client, offline=True, rehearse_c8=True))
        argv = json.loads((setup[1] / "worker.argv").read_text())
        assert job["state"] == "succeeded" and "--offline" in argv and "--rehearse-question" not in argv


def test_end_date_reaches_the_build_and_is_checked():
    request = BuildRequest(source="steam", app_id="10", days=7, end_date="2026-01-20")
    command = request.argv(["python", "fake.py"])
    assert command[command.index("--end-date") + 1] == "2026-01-20"
    for bad in ("2999-01-01", "2026-02-30", "20260120"):
        with pytest.raises(ValueError):
            BuildRequest(source="steam", app_id="10", end_date=bad)
