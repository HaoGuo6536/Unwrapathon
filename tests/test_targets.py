"""Shared B1 source rules and the newly frozen evaluation datasets."""

import importlib.util
from pathlib import Path

import pytest

from unwrapathon.ingest.targets import (
    PROTECTED,
    dataset_name,
    valid_gplay_package,
    valid_steam_id,
)


@pytest.mark.parametrize("value,valid", [("1", True), ("1145360", True), ("0", False),
                                          ("01", False), ("-1", False), ("--rebuild", False),
                                          ("1;dir", False), ("１２", False), ("1\n", False)])
def test_steam_id(value, valid):
    assert valid_steam_id(value) is valid


@pytest.mark.parametrize("value,valid", [("com.Example_2.app", True), ("com.example-app", False),
                                          ("com", False), ("com.x.", False), ("../com.x", False),
                                          ("a." + "b" * 148, True), ("a." + "b" * 149, False)])
def test_google_play_package(value, valid):
    assert valid_gplay_package(value) is valid


@pytest.mark.parametrize("option,app,slug", [("--steam", "1145360", "steam_1145360"),
    ("--steam", "2246340", "steam_2246340"),
    ("--gplay", "com.google.android.youtube", "gplay_com_google_android_youtube")])
@pytest.mark.parametrize("rebuild", [False, True])
def test_new_protected_datasets_refused_by_cli(tmp_path, monkeypatch, capsys, option, app, slug, rebuild):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    spec = importlib.util.spec_from_file_location("target_cli", Path(__file__).parents[1] / "scripts/build_dataset.py")
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    monkeypatch.setattr(cli, "require_openai_key", lambda: None)  # conftest blanks the key.
    monkeypatch.setattr(cli.subprocess, "run", lambda *a, **kw: pytest.fail("No child may start"))
    monkeypatch.setattr(cli.subprocess, "Popen", lambda *a, **kw: pytest.fail("No child may start"))
    assert slug in PROTECTED
    assert dataset_name("steam" if option == "--steam" else "gplay", [app]) == slug
    assert cli.main([option, app, "--no-serve", *(["--rebuild"] if rebuild else [])]) == 1
    assert f"Protected dataset: {slug}; never rebuilt by this command" in capsys.readouterr().err
