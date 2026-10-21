import importlib.util
import sys
from collections import Counter
from pathlib import Path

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
