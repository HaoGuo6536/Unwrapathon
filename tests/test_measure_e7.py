import importlib.util
import sys
from collections import Counter
from pathlib import Path

import pytest
from test_groups import Vectors
from test_label import no_network  # noqa: F401 -- Shared network guard fixture.
from test_run_artifact import make_dataset

from unwrapathon.contracts import Theme
from unwrapathon.io import read_jsonl, write_jsonl_atomic
from unwrapathon.themes.groups import ThemeGroup, group_id_for, grouping_algorithm

ROOT = Path(__file__).resolve().parents[1]


def load_script():
    spec = importlib.util.spec_from_file_location("measure_e7", ROOT / "scripts" / "measure_e7.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_fixtures_load_without_path_edits():
    before = list(sys.path)
    make_corpus, topics = load_script().load_fixtures()
    assert sys.path == before
    rows = make_corpus()
    assert len(rows) == 480 and len(topics) == 8
    assert set(Counter((row.topic, row.style) for row in rows).values()) == {20}


def test_live_without_key_is_blocked_before_any_call(monkeypatch, tmp_path, capsys):
    script = load_script()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    def forbidden(*args, **kwargs):
        raise AssertionError("client created without a key")

    monkeypatch.setattr("unwrapathon.label.client.make_sync_client", forbidden)
    assert script.live(tmp_path, None) == 2
    assert "BLOCKED" in capsys.readouterr().out


def test_real_report_is_offline_read_only_and_lists_members(monkeypatch, tmp_path):
    script = load_script()
    directory = make_dataset(tmp_path, monkeypatch)
    themes = read_jsonl(directory / "themes.jsonl", Theme)
    before = [ThemeGroup(group_id=group_id_for([t.theme_id]), theme_ids=[t.theme_id])
              for t in themes if t.parent_theme_id is None]
    write_jsonl_atomic(directory / "groups.jsonl", before)
    snapshot = {p.name: p.read_bytes() for p in directory.iterdir()}

    def forbidden(*args, **kwargs):
        raise AssertionError("offline measurement must not load secrets or label groups")

    monkeypatch.setattr("unwrapathon.config.load_env", forbidden)
    monkeypatch.setattr("unwrapathon.label.run.label_groups", forbidden)
    output = tmp_path / "result"
    result = script.measure_real(directory, output, embedder=Vectors([[0, 1], [0, 1]]))
    assert snapshot == {p.name: p.read_bytes() for p in directory.iterdir()}
    assert result["api_calls"] == 0 and result["status"] == "OWNER_REVIEW_REQUIRED"
    assert result["algorithm"] == grouping_algorithm()
    assert result["inputs"]["block_embeddings_sha256"]
    assert len(result["before"]) == 3 and len(result["after"]) == 2
    merged = next(g for g in result["after"] if len(g["members"]) > 1)
    assert [m["label"] for m in merged["members"]] == ["Partial downloads", "Verified downloads"]
    assert merged["label"] is None and merged["verdict"] is None
    assert result["new_group_labels_required"] == [merged["group_id"]]
    groups = read_jsonl(output / "groups.jsonl", ThemeGroup)
    assert len(groups) == 2 and all(not g.label_attempts for g in groups)
    assert all(not g.bucket_counts and g.state is None for g in groups)
    with pytest.raises(ValueError, match="overwrite"):
        script.measure_real(directory, output, embedder=Vectors([]))


@pytest.mark.parametrize("location", ["same", "child", "parent", "repo_data"])
def test_real_report_rejects_input_overlap_and_repo_data(tmp_path, location):
    script = load_script()
    directory = tmp_path / "source"
    output = {"same": directory, "child": directory / "out", "parent": tmp_path,
              "repo_data": ROOT / "data" / "forbidden-e7-output"}[location]
    with pytest.raises(ValueError, match="outside data/"):
        script.measure_real(directory, output)


@pytest.mark.parametrize("flag", ["--live", "--score", "--load-env"])
def test_real_cli_rejects_live_and_secret_loading(tmp_path, monkeypatch, flag):
    script = load_script()

    def forbidden(*args, **kwargs):
        raise AssertionError("conflicting mode must be refused before execution")

    monkeypatch.setattr(script, "measure_real", forbidden)
    monkeypatch.setattr("unwrapathon.config.load_env", forbidden)
    with pytest.raises(SystemExit) as error:
        script.main(["--real-data", str(tmp_path / "source"), "--output-dir", str(tmp_path / "out"), flag])
    assert error.value.code == 2


def test_real_cli_routes_without_preparing_or_changing_data_root(monkeypatch, tmp_path):
    script = load_script()
    calls = []
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", "unchanged")
    monkeypatch.setattr(script, "measure_real", lambda *args: calls.append(args))
    assert script.main(["--real-data", str(tmp_path / "source"), "--output-dir", str(tmp_path / "out")]) == 0
    assert calls == [(tmp_path / "source", tmp_path / "out")]
    assert script.os.environ["UNWRAPATHON_DATA_DIR"] == "unchanged"
