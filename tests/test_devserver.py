"""Extracted helper contracts and loopback-only hub CLI orchestration."""

import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest

from unwrapathon import devserver


@pytest.mark.parametrize("platform", ["nt", "posix"])
def test_start_child_group_and_stop_tree(monkeypatch, tmp_path, platform):
    fake_os = SimpleNamespace(name=platform, killpg=MagicMock())
    monkeypatch.setattr(devserver, "os", fake_os)
    popen, run = MagicMock(), MagicMock()
    monkeypatch.setattr(devserver.subprocess, "Popen", popen)
    monkeypatch.setattr(devserver.subprocess, "run", run)
    child = devserver.start_child(["fake", "arg"], cwd=tmp_path, env={"X": "y"})
    options = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if platform == "nt" else {"start_new_session": True}
    popen.assert_called_once_with(["fake", "arg"], cwd=tmp_path, env={"X": "y"}, **options)
    child.pid = 12345
    child.poll.return_value = None
    devserver.stop_children([("owned", child)])
    if platform == "nt":
        assert run.call_args.args[0] == ["taskkill", "/PID", "12345", "/T", "/F"]
    else:
        fake_os.killpg.assert_called_once_with(12345, devserver.signal.SIGTERM)


def test_port_and_readiness_helpers(monkeypatch):
    sock = MagicMock()
    monkeypatch.setattr(devserver.socket, "socket", sock)
    devserver.check_port(8123)
    sock.return_value.__enter__.return_value.bind.assert_called_once_with(("127.0.0.1", 8123))
    sock.return_value.__enter__.return_value.bind.side_effect = OSError("busy")
    with pytest.raises(OSError, match="Port 8123 is unavailable"):
        devserver.check_port(8123)
    child = MagicMock()
    child.poll.return_value = None
    factory = MagicMock()
    factory.return_value.__enter__.return_value.get.side_effect = [httpx.ConnectError("starting"), httpx.Response(200)]
    monkeypatch.setattr(devserver.httpx, "Client", factory)
    monkeypatch.setattr(devserver.time, "sleep", lambda _: None)
    devserver.wait_for_ui(child, "http://127.0.0.1:5173")
    factory.assert_called_once_with(timeout=1, trust_env=False)


@pytest.fixture
def cli(monkeypatch):
    spec = importlib.util.spec_from_file_location("hub_cli", Path(__file__).parents[1] / "scripts/hub.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "load_env", lambda: pytest.fail("No credentials may be read"))
    return module


def test_h5_cli_binds_loopback_only(cli, monkeypatch, tmp_path):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    run = MagicMock()
    monkeypatch.setattr(cli.uvicorn, "run", run)
    assert cli.main(["--offline", "--no-ask-model", "--ui", "none", "--port", "8123"]) == 0
    assert run.call_args.kwargs == {"host": "127.0.0.1", "port": 8123}
    assert run.call_args.args[0].port == 8123
    assert run.call_args.args[0].client is None


@pytest.mark.parametrize("ui", ["react", "streamlit"])
def test_hub_cli_starts_and_stops_only_owned_children(cli, monkeypatch, ui):
    launches, stopped = [], []
    def start(command, **kwargs):
        child = MagicMock()
        child.poll.return_value = None
        launches.append((command, kwargs, child))
        return child
    def interrupt(_):
        raise KeyboardInterrupt
    monkeypatch.setattr(cli, "start_child", start)
    monkeypatch.setattr(cli, "stop_children", lambda children: stopped.extend(children))
    monkeypatch.setattr(cli, "check_port", lambda port: None)
    monkeypatch.setattr(cli, "wait_for_ui", lambda *args: None)
    monkeypatch.setattr(cli.shutil, "which", lambda name: "npm.cmd")
    monkeypatch.setattr(cli.time, "sleep", interrupt)
    assert cli.main(["--offline", "--no-ask-model", "--ui", ui, "--port", "8123"]) == 0
    assert len(launches) == len(stopped) == 2
    assert [child for _, child in stopped] == [entry[2] for entry in launches]
    assert "--ui" in launches[0][0] and "--offline" in launches[0][0]
    if ui == "react":
        assert launches[1][0] == ["npm.cmd", "run", "dev"]
        assert launches[1][1]["env"]["API_TARGET"] == "http://127.0.0.1:8123"
        assert launches[1][1]["cwd"] == cli.ROOT / "web"
    else:
        assert "--server.address" in launches[1][0] and "127.0.0.1" in launches[1][0]


@pytest.mark.parametrize("args", [["--port", "0"], ["--port", "65536"], ["--max-loaded", "0"],
                                   ["--call-cap", "0"], ["--host", "0.0.0.0"]])
def test_cli_invalid_options(cli, args):
    with pytest.raises(SystemExit):
        cli.parse_args(args)
