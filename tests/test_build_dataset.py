"""Offline CLI-contract tests: no real pulls, models, pipelines or servers."""

import importlib.util
import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest

from unwrapathon.contracts import RawItem
from unwrapathon.io import read_jsonl
from unwrapathon.paths import processed_dir, raw_path

ROOT = Path(__file__).resolve().parents[1]


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def fake_report(dataset):
    directory = processed_dir(dataset)
    write_json(directory / "run.json", {
        "meta": {"counts": {"records": 12, "themes": 1},
                 "fallbacks": ["FALLBACK: split: --no-split requested", "FALLBACK: gate: EMA"]},
        "themes": [{"verification": {"verdict": "VERIFIED"}},
                   {"verification": {"verdict": "PARTIAL"}},
                   {"verification": {"verdict": "REJECTED"}}, {"verification": None}],
        "topics": [{"topic_id": "test"}],
    })
    write_json(directory / "label_stats.json", {"api_calls": 3, "cache_hits": 2})
    write_json(directory / "group_stats.json", {"api_calls": 1, "cache_hits": 0})


@pytest.fixture
def cli(tmp_path, monkeypatch):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")
    monkeypatch.setenv("AUTHOR_HASH_SALT", "test-only-salt")
    spec = importlib.util.spec_from_file_location("build_dataset", ROOT / "scripts/build_dataset.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # conftest blanks the key; test_live_build_stops_without_openai_key restores the real check.
    monkeypatch.setattr(module, "require_openai_key", lambda: None)
    monkeypatch.setattr(module.socket.socket, "connect",
                        lambda *a, **kw: pytest.fail("Network is forbidden in build tests"))
    calls = []

    def run(command, **kwargs):
        calls.append((command, kwargs))
        assert kwargs["check"] is True
        assert kwargs["cwd"] == ROOT
        assert kwargs["env"]["UNWRAPATHON_DATA_DIR"]
        script = Path(command[1]).name
        if script in {"pull_steam.py", "pull_reviews.py"}:
            source = "steam" if script == "pull_steam.py" else "app_store"
            app = command[command.index("--app-id") + 1]
            day = command[command.index("--date") + 1]
            path = raw_path(source, day, app=app)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('{"text": "Stub raw review for mocked pipeline"}\n', encoding="utf-8")
        else:
            assert script == "run_pipeline.py"
            fake_report(command[command.index("--dataset") + 1])
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(module.subprocess, "run", run)
    monkeypatch.setattr(module.subprocess, "Popen", lambda *a, **kw: pytest.fail("Unexpected server"))
    module.calls = calls
    return module


def cache(source="steam", app="1091500", day=None):
    path = raw_path(source, day or datetime.now(UTC).date(), app=app)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"text": "Stub cached review for mocked pipeline"}\n', encoding="utf-8")
    return path


@pytest.mark.parametrize("source,apps,expected", [
    ("steam", ["1091500"], "steam_1091500"),
    ("steam", ["1091500", "570", "730"], "steam_1091500_plus2"),
    ("app_store", ["com.Example-app"], "gplay_com_example_app"),
    ("app_store", ["com.x", "com.y"], "gplay_com_x_plus1"),
])
def test_name_derivation(cli, source, apps, expected):
    assert cli.dataset_name(source, apps) == expected
    option = "--steam" if source == "steam" else "--gplay"
    args = [item for app in apps for item in (option, app)]
    assert cli.main([*args, "--no-serve"]) == 0
    command = cli.calls[-1][0]
    assert command[command.index("--dataset") + 1] == expected


@pytest.mark.parametrize("args", [[], ["--steam", "1", "--gplay", "com.x"],
                                       ["--steam", "1", "--country", "us"],
                                       ["--steam", "1", "--days", "-1"],
                                       ["--steam", "1", "--max-items", "-1"],
                                       ["--steam", "1", "--port", "0"]])
def test_argparse_refusals(cli, args):
    with pytest.raises(SystemExit) as exc:
        cli.main(args)
    assert exc.value.code == 2
    assert cli.calls == []


@pytest.mark.parametrize("name", ["spotify_90d", "spotify_6w", "gplay_apps", "steam_games"])
@pytest.mark.parametrize("rebuild", [False, True])
def test_protected_names(cli, capsys, name, rebuild):
    assert cli.main(["--steam", "1", "--dataset", name, *(["--rebuild"] if rebuild else [])]) == 1
    assert "Protected dataset" in capsys.readouterr().err
    assert cli.calls == []
    assert not processed_dir(name).exists()


@pytest.mark.parametrize("args", [
    ["--gplay", "../com.x"], ["--gplay", "com/x"], ["--gplay", "com x"],
    ["--gplay", "CON"], ["--gplay", "com.x."], ["--gplay", "é.app"],
    ["--gplay", "a" * 129], ["--steam", "0"], ["--steam", "-1"],
    ["--steam", "1.0"], ["--steam", "01"],
    ["--steam", "1", "--steam", "1"],
    ["--steam", "1", "--dataset", "../unsafe"], ["--steam", "1", "--dataset", "Upper"],
    ["--steam", "1", "--dataset", "con"], ["--steam", "1", "--dataset", "a" * 129],
])
def test_nonportable_inputs(cli, args):
    assert cli.main([*args, "--no-serve"]) == 1
    assert cli.calls == []


def test_existing_directory_requires_rebuild(cli, capsys):
    directory = processed_dir("steam_1")
    directory.mkdir(parents=True)
    sentinel = directory / "untouched.txt"
    sentinel.write_text("original", encoding="utf-8")
    write_json(directory / "dataset.json", {"source_type": "steam"})
    assert cli.main(["--steam", "1", "--no-serve"]) == 1
    assert "use --rebuild" in capsys.readouterr().err
    assert sentinel.read_text(encoding="utf-8") == "original"
    assert cli.calls == []


@pytest.mark.parametrize("manifest", [{"source_type": "app_store"}, {}, None, "malformed"])
def test_rebuild_refuses_unknown_or_foreign_source(cli, manifest):
    path = processed_dir("steam_1") / "dataset.json"
    path.parent.mkdir(parents=True)
    if manifest == "malformed":
        path.write_text("{broken", encoding="utf-8")
    elif manifest is not None:
        write_json(path, manifest)
    assert cli.main(["--steam", "1", "--rebuild", "--no-serve"]) == 1
    assert cli.calls == []


def test_same_source_explicit_rebuild(cli):
    write_json(processed_dir("custom") / "dataset.json", {
        "source_type": "steam", "raw_files": [str(raw_path("steam", "2026-10-21", app="1"))],
    })
    assert cli.main(["--steam", "1", "--dataset", "custom", "--rebuild", "--no-serve"]) == 0


@pytest.mark.parametrize("source,option,app,language", [
    ("steam", "--steam", "1091500", "--language"),
    ("app_store", "--gplay", "com.Example-app", "--lang"),
])
def test_exact_pull_and_pipeline_commands(cli, capsys, source, option, app, language):
    extra = ["--country", "gb"] if source == "app_store" else []
    value = "french" if source == "steam" else "fr"
    assert cli.main([option, app, "--days", "14", "--max-items", "50", language, value,
                     *extra, "--no-serve"]) == 0
    pull, pipeline = [call[0] for call in cli.calls]
    day = datetime.now(UTC).date()
    script = "pull_steam.py" if source == "steam" else "pull_reviews.py"
    windows = ["--sample", "--windows", "4"] if source == "steam" else []
    assert pull == [sys.executable, str(ROOT / "scripts" / script), "--app-id", app, "--per-app",
                    "--date", day.isoformat(), "--days", "14", "--max-items", "50",
                    language, value, *extra, *windows]
    dataset = cli.dataset_name(source, [app])
    assert pipeline == [sys.executable, str(ROOT / "scripts/run_pipeline.py"), "--dataset", dataset,
                        "--raw", str(raw_path(source, day, app=app)), "--no-split"]
    output = capsys.readouterr().out
    assert "Labelling and purity checks: LIVE" in output and f"{app}: pulled" in output
    assert output.index("Stages:") < output.index(f"{app}: pulled")


def test_printed_stages_match_the_single_pass_runner(cli):
    spec = importlib.util.spec_from_file_location("run_pipeline", ROOT / "scripts/run_pipeline.py")
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    assert cli.STAGES == " -> ".join(runner.SINGLE_STAGES)
    assert runner.SINGLE_STAGES[-2:] == ("report", "unwrapped")


@pytest.mark.parametrize("skip", [False, True])
def test_unwrapped_default_and_opt_out(cli, capsys, skip):
    cache(app="1")
    options = ["--no-unwrapped"] if skip else []
    assert cli.parse_args(["--steam", "1", *options]).no_unwrapped is skip
    assert cli.main(["--steam", "1", "--offline", "--no-serve", *options]) == 0
    command = cli.calls[0][0]
    if skip:
        assert command[command.index("--until") + 1] == "report"
    else:
        assert "--until" not in command  # Runner's default is the entire pipeline.
    stages = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("Stages:"))
    assert (" -> unwrapped" in stages) is not skip


def test_absent_passthroughs_keep_pull_defaults(cli):
    assert cli.main(["--gplay", "com.x", "--no-serve"]) == 0
    pull = cli.calls[0][0]
    assert not {"--days", "--max-items", "--lang", "--country"} & set(pull)


def test_multi_app_cached_and_pulled(cli, capsys):
    first = cache(app="1")
    assert cli.main(["--steam", "1", "--steam", "2", "--no-serve"]) == 0
    pull, pipeline = [call[0] for call in cli.calls]
    assert pull[pull.index("--app-id") + 1] == "2"
    assert pipeline == [sys.executable, str(ROOT / "scripts/run_pipeline.py"),
                        "--dataset", "steam_1_plus1", "--raw", str(first),
                        "--raw", str(raw_path("steam", datetime.now(UTC).date(), app="2")), "--no-split"]
    output = capsys.readouterr().out
    assert "1: cached" in output and "2: pulled" in output


def test_live_build_stops_without_openai_key(cli, monkeypatch):
    from unwrapathon.config import require_openai_key

    monkeypatch.setattr(cli, "require_openai_key", require_openai_key)
    monkeypatch.setenv("OPENAI_API_KEY", "")
    with pytest.raises(SystemExit, match="OPENAI_API_KEY is not set"):
        cli.main(["--steam", "1", "--no-serve"])
    assert cli.calls == []  # Stopped before any pull.
    cache(app="1")
    assert cli.main(["--steam", "1", "--offline", "--no-serve"]) == 0  # Offline replays need no key.


def test_offline_uses_latest_per_app_cache_and_never_pulls(cli, capsys):
    day = datetime.now(UTC).date()
    cache(day=day - timedelta(days=3))
    latest = cache(day=day - timedelta(days=1))
    (latest.parent / "not-a-date.jsonl").write_text("", encoding="utf-8")
    assert cli.main(["--steam", "1091500", "--offline", "--no-serve"]) == 0
    assert len(cli.calls) == 1
    command, kwargs = cli.calls[0]
    assert command == [sys.executable, str(ROOT / "scripts/run_pipeline.py"), "--dataset", "steam_1091500",
                       "--raw", str(latest), "--no-split", "--offline"]
    assert kwargs["env"]["HF_HUB_OFFLINE"] == "1"
    assert kwargs["env"]["TRANSFORMERS_OFFLINE"] == "1"
    assert "offline; no live calls" in capsys.readouterr().out


def test_offline_today_preferred(cli):
    today = cache()
    assert cli.find_raw("steam", "1091500", datetime.now(UTC).date(), True) == today


def test_offline_missing_cache_stops_before_any_step(cli, capsys):
    cache(app="1")
    assert cli.main(["--steam", "1", "--steam", "2", "--offline", "--no-serve"]) == 1
    assert "Offline raw cache missing" in capsys.readouterr().err
    assert cli.calls == []


def test_offline_cache_disappearing_never_triggers_a_pull(cli, monkeypatch, capsys):
    missing = raw_path("steam", datetime.now(UTC).date(), app="1")
    monkeypatch.setattr(cli, "find_raw", lambda *a: missing)
    assert cli.main(["--steam", "1", "--offline", "--no-serve"]) == 1
    assert "Offline raw cache disappeared" in capsys.readouterr().err
    assert cli.calls == []


@pytest.mark.parametrize("step,code", [("pull", 7), ("pipeline", 9)])
def test_failed_step_preserves_exit_code(cli, monkeypatch, capsys, step, code):
    if step == "pipeline":
        cache(app="1")
    calls = []

    def fail(command, **kwargs):
        calls.append(command)
        print("original child stderr", file=sys.stderr)
        raise subprocess.CalledProcessError(code, command)

    monkeypatch.setattr(cli.subprocess, "run", fail)
    assert cli.main(["--steam", "1", "--no-serve"]) == code
    assert len(calls) == 1
    assert Path(calls[0][1]).name == ("pull_steam.py" if step == "pull" else "run_pipeline.py")
    output = capsys.readouterr().err
    assert f"FAILED {step}" in output and "original child stderr" in output
    if step == "pipeline":
        for hint in ("cluster floor", "--max-items/--days", "per app per day", "delete"):
            assert hint in output


def test_successful_pull_must_publish_expected_raw(cli, monkeypatch, capsys):
    monkeypatch.setattr(cli.subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess(a[0], 0))
    assert cli.main(["--steam", "1", "--no-serve"]) == 1
    assert "expected raw file is missing" in capsys.readouterr().err


def test_report_summary(cli, capsys):
    fake_report("tiny")
    cli.print_report(processed_dir("tiny"))
    captured = capsys.readouterr()
    output = captured.out
    for expected in ("Records: 12; themes: 1; topics: 1",
                     "VERIFIED=1, PARTIAL=1, REJECTED=1, UNLABELLED=1",
                     "Labels: API calls=3; cache hits=2", "Group labels: API calls=1; cache hits=0",
                     "FALLBACK: split: --no-split requested", "FALLBACK: gate: EMA",
                     "WARNING: fewer than 2 themes", "cluster floor"):
        assert expected in output
    assert "per app per day" in captured.err and "new dataset name alone reuses it" in captured.err


def test_missing_report_is_named_failure(cli, monkeypatch, capsys):
    cache(app="1")
    monkeypatch.setattr(cli.subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess(a[0], 0))
    assert cli.main(["--steam", "1", "--no-serve"]) == 1
    assert "FAILED report" in capsys.readouterr().err


@pytest.fixture
def servers(cli, monkeypatch):
    launches = []
    children = []
    ready = []
    stopped = []
    wait_for_ui = cli.wait_for_ui

    def popen(command, **kwargs):
        child = MagicMock(pid=12345, returncode=None)
        child.poll.return_value = None
        launches.append((command, kwargs))
        children.append(child)
        return child

    monkeypatch.setattr(cli.subprocess, "Popen", popen)
    monkeypatch.setattr(cli.socket, "socket", MagicMock())
    monkeypatch.setattr(cli, "wait_for_api", lambda *a: ready.append(a))
    monkeypatch.setattr(cli, "wait_for_ui", lambda *a: None)
    monkeypatch.setattr(cli, "stop_children", lambda items: stopped.extend(items))
    monkeypatch.setattr(cli.shutil, "which", lambda name: "C:/Node/npm.cmd")

    def interrupt(_):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli.time, "sleep", interrupt)
    return SimpleNamespace(launches=launches, children=children, ready=ready, stopped=stopped,
                           wait_for_ui=wait_for_ui)


def test_react_launch_and_api_target(cli, servers, capsys):
    cache(app="1")
    assert cli.main(["--steam", "1", "--offline", "--port", "8123"]) == 0
    api, ui = servers.launches
    assert api[0] == [sys.executable, str(ROOT / "scripts/serve.py"), "--dataset", "steam_1",
                      "--port", "8123", "--offline"]
    assert api[1]["cwd"] == ROOT
    assert ui[0] == ["C:/Node/npm.cmd", "run", "dev"]
    assert ui[1]["cwd"] == ROOT / "web"
    assert ui[1]["env"]["API_TARGET"] == "http://127.0.0.1:8123"
    assert api[1]["env"]["TRANSFORMERS_OFFLINE"] == "1"
    assert servers.ready == [(servers.children[0], "http://127.0.0.1:8123", "steam_1")]
    assert len(servers.stopped) == 2
    for _, kwargs in servers.launches:
        assert not kwargs.get("shell", False)
    assert "Open http://127.0.0.1:5173" in capsys.readouterr().out


def test_streamlit_launch(cli, servers, capsys):
    assert cli.main(["--gplay", "com.x", "--ui", "streamlit", "--port", "8124"]) == 0
    assert servers.launches[0][0][-2:] == ["--port", "8124"]
    assert servers.launches[1][0] == [
        sys.executable, "-m", "streamlit", "run", str(ROOT / "scripts/streamlit_app.py"),
        "--server.address", "127.0.0.1", "--server.port", "8501", "--server.headless", "true",
        "--", "--api", "http://127.0.0.1:8124",
    ]
    assert "Open http://127.0.0.1:8501" in capsys.readouterr().out


@pytest.mark.parametrize("ui", ["none", "react"])
def test_api_only_and_missing_npm(cli, servers, monkeypatch, capsys, ui):
    monkeypatch.setattr(cli.shutil, "which", lambda name: None)
    assert cli.main(["--steam", "1", "--ui", ui]) == 0
    assert len(servers.launches) == 1
    output = capsys.readouterr().out
    assert "API ready: http://127.0.0.1:8000/docs" in output
    if ui == "react":
        assert "npm not found" in output
        assert "API_TARGET=http://127.0.0.1:8000 npm run dev" in output


def test_api_readiness_failure_cleans_up(cli, servers, monkeypatch, capsys):
    def fail(*args):
        raise RuntimeError("not ready")

    monkeypatch.setattr(cli, "wait_for_api", fail)
    assert cli.main(["--steam", "1"]) == 1
    assert "FAILED serve API: not ready" in capsys.readouterr().err
    assert len(servers.launches) == len(servers.stopped) == 1


def test_ui_failure_cleans_up_api(cli, servers, monkeypatch, capsys):
    original = cli.subprocess.Popen

    def fail_ui(command, **kwargs):
        if command[0].endswith("npm.cmd"):
            raise OSError("cannot launch UI")
        return original(command, **kwargs)

    monkeypatch.setattr(cli.subprocess, "Popen", fail_ui)
    assert cli.main(["--steam", "1"]) == 1
    assert "FAILED serve React UI" in capsys.readouterr().err
    assert len(servers.stopped) == 1


def test_exited_child_is_a_failed_step(cli, servers, monkeypatch, capsys):
    def exited(_):
        servers.children[-1].poll.return_value = 4

    monkeypatch.setattr(cli.time, "sleep", exited)
    assert cli.main(["--steam", "1"]) == 1
    assert "FAILED serve React UI: child exited unexpectedly (exit 4; port 5173)" in capsys.readouterr().err
    assert len(servers.stopped) == 2


@pytest.mark.parametrize("failure", [False, True])
@pytest.mark.parametrize("platform", ["nt", "posix"])
def test_terminate_then_kill_on_timeout(cli, monkeypatch, failure, platform):
    monkeypatch.setattr(cli, "os", SimpleNamespace(name=platform, killpg=MagicMock()))
    monkeypatch.setattr(cli, "signal", SimpleNamespace(SIGTERM=15, SIGKILL=9))
    child = MagicMock(pid=12345)
    child.poll.return_value = None
    if failure:
        child.wait.side_effect = [subprocess.TimeoutExpired("child", 5), 0]
    runs = []
    monkeypatch.setattr(cli.subprocess, "run", lambda command, **kw: runs.append(command))
    cli.stop_children([("test", child)])
    if platform == "nt":
        child.terminate.assert_not_called()  # Force-kill the whole tree before waiting.
        child.kill.assert_not_called()
        assert runs == [["taskkill", "/PID", "12345", "/T", "/F"]] * (2 if failure else 1)
    else:
        child.terminate.assert_called_once()
        if failure:
            child.kill.assert_called_once()
        else:
            child.kill.assert_not_called()


def test_wait_for_matching_api_and_retry(cli, monkeypatch):
    child = MagicMock(returncode=None)
    child.poll.return_value = None
    client = MagicMock()
    client.get.side_effect = [httpx.ConnectError("starting"),
                              httpx.Response(200, json={"meta": {"dataset": "other"}}),
                              httpx.Response(200, json={"meta": {"dataset": "ours"}})]
    factory = MagicMock()
    factory.return_value.__enter__.return_value = client
    monkeypatch.setattr(cli.httpx, "Client", factory)
    monkeypatch.setattr(cli.time, "sleep", lambda _: None)
    cli.wait_for_api(child, "http://127.0.0.1:8123", "ours")
    factory.assert_called_once_with(timeout=1, trust_env=False)
    assert client.get.call_count == 3
    client.get.assert_called_with("http://127.0.0.1:8123/themes")


def test_wait_for_api_exit_and_timeout(cli):
    child = MagicMock(returncode=8)
    child.poll.return_value = 8
    with pytest.raises(RuntimeError, match="exit 8"):
        cli.wait_for_api(child, "http://127.0.0.1:8123", "ours")
    with pytest.raises(RuntimeError, match="did not become ready"):
        cli.wait_for_api(child, "http://127.0.0.1:8123", "ours", timeout=0)


@pytest.mark.parametrize("cached", [False, True])
@pytest.mark.parametrize("content", ["", "\n  \n\t\n"])
def test_empty_raw_stops_before_pipeline(cli, monkeypatch, capsys, cached, content):
    path = raw_path("steam", datetime.now(UTC).date(), app="1")
    if cached:
        path.parent.mkdir(parents=True)
        path.write_text(content, encoding="utf-8")
    else:
        def empty_pull(command, **kwargs):
            assert Path(command[1]).name == "pull_steam.py"
            path.parent.mkdir(parents=True)
            path.write_text(content, encoding="utf-8")
        monkeypatch.setattr(cli.subprocess, "run", empty_pull)
    assert cli.main(["--steam", "1", "--no-serve"]) == 1
    error = capsys.readouterr().err
    assert "FAILED pull steam app 1: 0 reviews" in error
    assert str(path) in error and "delete that file to re-pull" in error
    assert path.read_text(encoding="utf-8") == content
    assert not processed_dir("steam_1").exists()
    assert cli.calls == []


def test_count_ignores_blank_lines(cli, capsys):
    path = cache(app="1")
    path.write_text('\n  \n{"text": "one"}\n\t\n{"text": "two"}\n', encoding="utf-8")
    assert cli.main(["--steam", "1", "--no-serve"]) == 0
    assert "1: 2 non-empty raw records" in capsys.readouterr().out


@pytest.mark.parametrize("rebuild", [False, True])
def test_incomplete_build_explains_manual_recovery(cli, capsys, rebuild):
    directory = processed_dir("steam_1")
    directory.mkdir(parents=True)
    sentinel = directory / "split_stats.json"
    sentinel.write_text("{}", encoding="utf-8")
    assert cli.main(["--steam", "1", "--no-serve", *(["--rebuild"] if rebuild else [])]) == 1
    error = capsys.readouterr().err
    assert "Incomplete earlier build" in error and "dataset.json" in error
    assert f"delete {directory} manually" in error and "regenerable" in error
    assert sentinel.read_text(encoding="utf-8") == "{}"
    assert cli.calls == []


@pytest.mark.parametrize("requested", [["2"], ["1"], ["1", "3"], ["1", "2", "3"]])
def test_rebuild_refuses_changed_app_set(cli, capsys, requested):
    manifest = processed_dir("custom") / "dataset.json"
    write_json(manifest, {"source_type": "steam", "raw_files": [
        str(raw_path("steam", "2026-10-20", app="1")),
        str(raw_path("steam", "2026-10-21", app="2")),
    ]})
    before = manifest.read_bytes()
    argv = [item for app in requested for item in ("--steam", app)]
    assert cli.main([*argv, "--dataset", "custom", "--rebuild", "--no-serve"]) == 1
    assert "requires the same app set" in capsys.readouterr().err
    assert cli.calls == [] and manifest.read_bytes() == before


@pytest.mark.parametrize("source,option,apps", [
    ("steam", "--steam", ["2", "1"]),
    ("app_store", "--gplay", ["com.X", "com.y"]),
])
def test_rebuild_accepts_same_apps_across_days_and_order(cli, source, option, apps):
    write_json(processed_dir("custom") / "dataset.json", {
        "source_type": source, "raw_files": [str(raw_path(source, day, app=app.lower()))
            for app in reversed(apps) for day in ("2026-10-20", "2026-10-21")],
    })
    argv = [item for app in apps for item in (option, app)]
    assert cli.main([*argv, "--dataset", "custom", "--rebuild", "--no-serve"]) == 0


@pytest.mark.parametrize("raw_files", [None, [], "not-a-list", ["unknown.jsonl"]])
def test_rebuild_refuses_unidentifiable_apps(cli, raw_files):
    write_json(processed_dir("custom") / "dataset.json", {
        "source_type": "steam", "raw_files": raw_files,
    })
    assert cli.main(["--steam", "1", "--dataset", "custom", "--rebuild", "--no-serve"]) == 1
    assert cli.calls == []


@pytest.mark.parametrize("argv,expected", [
    (["--steam", "1", "--lang", "fr"], "--lang is Google Play only"),
    (["--gplay", "com.x", "--language", "french"], "--language is Steam only"),
])
def test_wrong_source_language_refused(cli, capsys, argv, expected):
    with pytest.raises(SystemExit) as exc:
        cli.main([*argv, "--no-serve"])
    assert exc.value.code == 2
    assert expected in capsys.readouterr().err and cli.calls == []


def test_google_play_case_only_duplicates_refused(cli, capsys):
    assert cli.main(["--gplay", "com.X", "--gplay", "com.x", "--no-serve"]) == 1
    assert "Duplicate app IDs" in capsys.readouterr().err and cli.calls == []


@pytest.mark.parametrize("name", ["con", "a" * 129, "Upper"])
def test_dataset_error_names_dataset_not_app(cli, capsys, name):
    assert cli.main(["--steam", "1", "--dataset", name, "--no-serve"]) == 1
    assert "Invalid dataset name" in capsys.readouterr().err


@pytest.mark.parametrize("ui,busy,expected", [
    ("react", 8123, [8123]), ("react", 5173, [8123, 5173]),
    ("streamlit", 8501, [8123, 8501]), ("none", 8123, [8123]),
])
def test_ports_prechecked_before_pull_or_pipeline(cli, monkeypatch, capsys, ui, busy, expected):
    probes = []
    def bind(address):
        probes.append(address[1])
        if address[1] == busy:
            raise OSError("occupied")
    socket = MagicMock()
    socket.return_value.__enter__.return_value.bind.side_effect = bind
    monkeypatch.setattr(cli.socket, "socket", socket)
    assert cli.main(["--steam", "1", "--port", "8123", "--ui", ui]) == 1
    assert f"FAILED port precheck: Port {busy} is unavailable" in capsys.readouterr().err
    assert probes == expected and cli.calls == []
    assert not processed_dir("steam_1").exists()


def test_no_serve_skips_port_checks(cli, monkeypatch):
    monkeypatch.setattr(cli.socket, "socket", lambda: pytest.fail("No ports needed"))
    assert cli.main(["--steam", "1", "--no-serve"]) == 0


@pytest.mark.parametrize("ui,port", [("react", "5173"), ("streamlit", "8501")])
def test_api_and_ui_cannot_share_port(cli, capsys, ui, port):
    assert cli.main(["--steam", "1", "--ui", ui, "--port", port]) == 1
    assert f"Port {port} is requested for both API and UI" in capsys.readouterr().err
    assert cli.calls == []


@pytest.mark.parametrize("step", ["pull", "pipeline"])
def test_interrupted_build_returns_130(cli, monkeypatch, capsys, step):
    if step == "pipeline":
        cache(app="1")
    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt
    monkeypatch.setattr(cli.subprocess, "run", interrupt)
    assert cli.main(["--steam", "1", "--no-serve"]) == 130
    error = capsys.readouterr().err
    assert f"FAILED {step}" in error and "interrupted" in error
    if step == "pull":
        assert ".jsonl.lock" in error and "no other pull is running" in error


@pytest.mark.parametrize("platform", ["nt", "posix"])
@pytest.mark.parametrize("failure", [KeyboardInterrupt, OSError, subprocess.TimeoutExpired])
def test_cleanup_failure_never_skips_other_child(cli, monkeypatch, platform, failure):
    monkeypatch.setattr(cli, "os", SimpleNamespace(name=platform, killpg=MagicMock()))
    monkeypatch.setattr(cli, "signal", SimpleNamespace(SIGTERM=15, SIGKILL=9))
    error = failure("child", 5) if failure is subprocess.TimeoutExpired else failure()
    first, second = MagicMock(pid=11), MagicMock(pid=22)
    second.wait.side_effect = error  # Both the normal wait and fallback wait fail.
    calls = []
    monkeypatch.setattr(cli.subprocess, "run", lambda command, **kw: calls.append(command))
    with pytest.raises(failure):
        cli.stop_children([("api", first), ("ui", second)])
    first.wait.assert_called_once_with(timeout=5)
    if platform == "nt":
        assert calls[-1] == ["taskkill", "/PID", "11", "/T", "/F"]
    else:
        assert cli.os.killpg.call_args_list[-1].args == (11, 15)


def test_taskkill_failure_does_not_skip_api(cli, monkeypatch):
    monkeypatch.setattr(cli, "os", SimpleNamespace(name="nt"))
    api, ui = MagicMock(pid=11), MagicMock(pid=22)
    calls = []
    def kill(command, **kwargs):
        calls.append(command)
        assert kwargs == {"check": False, "stdout": subprocess.DEVNULL,
                          "stderr": subprocess.DEVNULL, "timeout": 5}
        if command[2] == "22":
            raise subprocess.TimeoutExpired(command, 5)
    monkeypatch.setattr(cli.subprocess, "run", kill)
    with pytest.raises(subprocess.TimeoutExpired):
        cli.stop_children([("api", api), ("ui", ui)])
    assert calls == [["taskkill", "/PID", pid, "/T", "/F"] for pid in ("22", "22", "11")]
    api.wait.assert_called_once_with(timeout=5)


@pytest.mark.parametrize("ui,port", [("react", 5173), ("streamlit", 8501)])
def test_ui_early_exit_names_port(cli, servers, monkeypatch, capsys, ui, port):
    def fail(child, url):
        assert url == f"http://127.0.0.1:{port}"
        child.poll.return_value = child.returncode = 4
        servers.wait_for_ui(child, url)
    monkeypatch.setattr(cli, "wait_for_ui", fail)
    assert cli.main(["--steam", "1", "--ui", ui]) == 1
    captured = capsys.readouterr()
    error = captured.err
    assert f"127.0.0.1:{port}" in error and "exit 4" in error
    assert len(servers.stopped) == 2
    assert "Open http://" not in captured.out


def test_wait_for_ui_retries_then_ready(cli, monkeypatch):
    child = MagicMock()
    child.poll.return_value = None
    client = MagicMock()
    client.get.side_effect = [httpx.ConnectError("starting"), httpx.Response(503), httpx.Response(200)]
    factory = MagicMock()
    factory.return_value.__enter__.return_value = client
    monkeypatch.setattr(cli.httpx, "Client", factory)
    monkeypatch.setattr(cli.time, "sleep", lambda _: None)
    cli.wait_for_ui(child, "http://127.0.0.1:5173")
    assert client.get.call_count == 3
    factory.assert_called_once_with(timeout=1, trust_env=False)
    with pytest.raises(RuntimeError, match="5173"):
        cli.wait_for_ui(child, "http://127.0.0.1:5173", timeout=0)


@pytest.mark.parametrize("source,option,app,language", [
    ("steam", "--steam", "1145360", ["--language", "french"]),
    ("app_store", "--gplay", "com.Example-app", ["--lang", "fr", "--country", "ca"]),
])
def test_generated_command_with_real_pull_cli(cli, monkeypatch, source, option, app, language):
    args = cli.parse_args([option, app, "--days", "14", "--max-items", "1", *language])
    day = datetime.now(UTC).date()
    command = cli.pull_command(args, source, app, day)
    spec = importlib.util.spec_from_file_location("real_pull_contract", command[1])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "load_env", lambda: None)  # Never read .env.
    calls = []
    if source == "steam":
        def factory(**kwargs):
            def handler(request):
                calls.append(request)
                assert request.url.params["appid"] == app
                assert request.url.params["languages[0]"] == "french"
                return httpx.Response(200, json={"response": {"cursor": "*", "total_matching": 1,
                    "reviews": [{"recommendationid": "r1", "review": "Stub customer feedback",
                                 "timestamp_created": int(datetime.now(UTC).timestamp()) - 60}]}})
            return httpx.Client(transport=httpx.MockTransport(handler), **kwargs)
    else:
        from google_play_scraper import Sort
        from google_play_scraper.features.reviews import _ContinuationToken

        from unwrapathon.ingest.adapters.app_store import GooglePlayAdapter

        def reviews(app_id, **kwargs):
            calls.append((app_id, kwargs))
            assert app_id == app and kwargs["lang"] == "fr" and kwargs["country"] == "ca"
            return [{"reviewId": "r1", "content": "Stub customer feedback", "score": 4,
                     "at": datetime.now()}], _ContinuationToken(
                         None, "fr", "ca", Sort.NEWEST.value, 200, None, None)
        def factory(**kwargs):
            return GooglePlayAdapter(**kwargs, reviews_fn=reviews)
    assert module.main(command[2:], client_factory=factory) == 0
    expected = cli.find_raw(source, app, day, False)
    actual, = expected.parents[3].glob("raw/*/*/*.jsonl")
    assert actual == expected
    item, = read_jsonl(actual, RawItem)
    assert item.external_id == "r1" and item.source_type.value == source
    # Steam counts the window (1 review is not above --max-items 1, so no sampling), then
    # fetches 4 date sub-windows at once, one request each.
    assert len(calls) == (5 if source == "steam" else 1)


def test_steam_sub_windows_scale_with_the_window(cli):
    for days, windows in ((None, "4"), ("14", "4"), ("180", "6"), ("365", "8")):
        args = cli.parse_args(["--steam", "1"] + (["--days", days] if days else []))
        command = cli.pull_command(args, "steam", "1", datetime.now(UTC).date())
        assert command[-2:] == ["--windows", windows]
    args = cli.parse_args(["--gplay", "com.example"])
    assert "--windows" not in cli.pull_command(args, "app_store", "com.example", datetime.now(UTC).date())


def chunked(cli, monkeypatch, themes, topics):
    """Wrap the fake runner: pulls record their window; the runner reports counts."""
    from unwrapathon.ingest.cache import write_coverage
    themes, topics, real = iter(themes), iter(topics), cli.subprocess.run

    def run(command, **kwargs):
        result = real(command, **kwargs)
        script = Path(command[1]).name
        if script == "pull_steam.py":
            app, days = command[command.index("--app-id") + 1], int(command[command.index("--days") + 1])
            write_coverage(raw_path("steam", datetime.now(UTC).date(), app=app),
                           datetime.now(UTC).timestamp() - days * 86400, days)
        elif "--until" in command and command[command.index("--until") + 1] == "themes":
            write_json(processed_dir("steam_1") / "themes_meta.json", {"n_themes": next(themes)})
        else:
            run_json = json.loads((processed_dir("steam_1") / "run.json").read_text(encoding="utf-8"))
            run_json["topics"] = [{"topic_id": f"t{i}"} for i in range(next(topics))]
            write_json(processed_dir("steam_1") / "run.json", run_json)
        return result

    monkeypatch.setattr(cli.subprocess, "run", run)


def stage_of(command):
    return command[command.index("--until") + 1] if "--until" in command else (
        command[command.index("--from") + 1] if "--from" in command else "all")


def test_chunked_build_extends_before_spending_model_calls(cli, monkeypatch, capsys):
    chunked(cli, monkeypatch, themes=[2, 7], topics=[6])
    assert cli.main(["--steam", "1", "--chunk-days", "30", "--no-serve"]) == 0
    commands = [call[0] for call in cli.calls]
    pulls = [c for c in commands if Path(c[1]).name == "pull_steam.py"]
    assert [p[p.index("--days") + 1] for p in pulls] == ["30", "60"]
    assert "--extend" not in pulls[0] and "--extend" in pulls[1] and pulls[0][-2:] == ["--windows", "4"]
    # Only the themes check runs on the 30-day chunk; labels start once 60 days give 7 themes.
    assert [stage_of(c) for c in commands if Path(c[1]).name == "run_pipeline.py"] == [
        "themes", "themes", "temporal"]
    output = capsys.readouterr().out
    assert "HINT: 2 themes from the newest 30 days; adding the next 30 days (now 60 of 90)" in output
    assert "1: extended to 60 days" in output


def test_chunked_build_extends_when_topics_fall_short(cli, monkeypatch, capsys):
    chunked(cli, monkeypatch, themes=[9], topics=[3, 8])
    assert cli.main(["--steam", "1", "--chunk-days", "30", "--days", "60", "--no-serve"]) == 0
    stages = [stage_of(c[0]) for c in cli.calls if Path(c[0][1]).name == "run_pipeline.py"]
    # The window is then complete, so the last run is a single full pass.
    assert stages == ["themes", "temporal", "all"]
    assert "HINT: 3 topics from the newest 30 days" in capsys.readouterr().out


def test_chunk_at_least_the_window_is_one_whole_pull(cli):
    assert cli.main(["--steam", "1", "--days", "14", "--chunk-days", "30", "--no-serve"]) == 0
    pull, pipeline = [call[0] for call in cli.calls]
    assert pull[pull.index("--days") + 1] == "14" and "--extend" not in pull and stage_of(pipeline) == "all"
    assert pull[-2:] == ["--windows", "4"]  # Parallel Steam sub-windows help a whole pull too.


def test_in_process_steps_call_script_mains(cli, monkeypatch, capsys):
    calls = []

    def fake(name):
        def main(argv, **kwargs):
            calls.append((name, argv, sorted(kwargs)))
            if name in {"pull_steam", "pull_reviews"}:
                path = raw_path("steam", argv[argv.index("--date") + 1], app=argv[argv.index("--app-id") + 1])
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('{"text": "Stub raw review"}\n', encoding="utf-8")
            else:
                fake_report(argv[argv.index("--dataset") + 1])
            return 0
        return SimpleNamespace(main=main)

    monkeypatch.setattr(cli, "load_script", fake)
    monkeypatch.setattr(cli.subprocess, "run", lambda *a, **kw: pytest.fail("in-process builds spawn nothing"))
    assert cli.main(["--steam", "1", "--in-process", "--rehearse-question", "Q?", "--call-cap", "9",
                     "--no-serve"]) == 0
    assert [(name, kwargs) for name, _, kwargs in calls] == [("pull_steam", []), ("run_pipeline", ["rehearsal"])]
    assert "Records: 12" in capsys.readouterr().out


def test_in_process_failure_keeps_exit_code(cli, monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_script", lambda name: SimpleNamespace(main=lambda argv, **kw: 3))
    assert cli.main(["--steam", "1", "--in-process", "--no-serve"]) == 3
    assert "FAILED pull steam app 1: exit 3" in capsys.readouterr().err


def test_rehearsal_reserves_two_answers(cli, monkeypatch):
    args = cli.parse_args(["--steam", "1", "--in-process", "--rehearse-question", "Q?", "--call-cap", "1"])
    rehearse = cli.make_rehearsal(args, "steam_1")
    monkeypatch.setattr(cli, "load_script", lambda name: pytest.fail("no room: must not rehearse"))
    assert rehearse("steam_1") == [cli.REHEARSAL_HINT + " (needs room for up to 2 answers)"]
    args.call_cap = 5
    monkeypatch.setattr(cli, "load_script", lambda name: SimpleNamespace(main=lambda argv: 0))
    assert rehearse("steam_1")[0].startswith("rehearse: ")
    monkeypatch.setattr(cli, "load_script", lambda name: SimpleNamespace(main=lambda argv: 1))
    assert rehearse("steam_1") == [cli.REHEARSAL_HINT]


def test_rehearse_question_requires_in_process(cli):
    with pytest.raises(SystemExit):
        cli.parse_args(["--steam", "1", "--rehearse-question", "Q?"])


def test_end_date_caches_under_that_day_and_trims_ingest(cli):
    assert cli.main(["--steam", "1", "--days", "10", "--end-date", "2026-01-20", "--no-serve"]) == 0
    pull, pipeline = [call[0] for call in cli.calls]
    assert pull[pull.index("--date") + 1] == "2026-01-20" and pull[pull.index("--end-date") + 1] == "2026-01-20"
    assert pipeline[-4:] == ["--start-date", "2026-01-11", "--end-date", "2026-01-20"]
    assert pipeline[pipeline.index("--raw") + 1] == str(raw_path("steam", "2026-01-20", app="1"))


def test_end_date_rebuild_starts_again_only_for_another_range(cli, capsys):
    directory = processed_dir("steam_1")
    manifest = {"source_type": "steam", "raw_files": [str(raw_path("steam", "2026-01-20", app="1"))],
                "start_date": "2026-01-11", "end_date": "2026-01-20"}
    write_json(directory / "dataset.json", manifest)
    (directory / "records.jsonl").write_text("kept", encoding="utf-8")
    args = ["--steam", "1", "--days", "10", "--end-date", "2026-01-20", "--rebuild", "--no-serve"]
    assert cli.main(args) == 0 and (directory / "records.jsonl").read_text(encoding="utf-8") == "kept"
    assert cli.main([*args[:3], "5", *args[4:]]) == 0
    assert not (directory / "records.jsonl").exists()
    assert "a different range, so it starts again" in capsys.readouterr().out


def test_end_date_must_not_be_in_the_future(cli, capsys):
    with pytest.raises(SystemExit):
        cli.main(["--steam", "1", "--end-date", "2999-01-01", "--no-serve"])
    assert "--end-date must not be in the future" in capsys.readouterr().err
