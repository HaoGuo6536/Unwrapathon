"""Local browser-smoke hub. All artifacts and fake commands are isolated in a temp dir."""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

import uvicorn

from unwrapathon.hub.app import create_hub
from unwrapathon.hub.jobs import contain_hub_process

ROOT = Path(__file__).resolve().parents[2]
FAKE = ROOT / "tests/fixtures/fake_hub_build.py"


def fixture_hub(directory: Path, port: int, mode="success"):
    processed = directory / "processed"
    labels = directory / "cache/labels"
    os.environ["UNWRAPATHON_DATA_DIR"] = str(directory)
    for slug, title, source in (("steam_10", "Fixture game", "steam"),
                                 ("gplay_com_fixture_app", "Fixture app", "app_store")):
        target = processed / slug
        target.mkdir(parents=True)
        payload = json.loads((ROOT / "tests/fixtures/run_fixture.json").read_text(encoding="utf-8"))
        payload.update(dataset=slug, source_type=source)
        (target / "run.json").write_text(json.dumps(payload), encoding="utf-8")
        (target / "dataset.json").write_text(json.dumps({"created_at": 1, "window_days": 90}), encoding="utf-8")
        (target / "display.json").write_text(json.dumps({"title": title}), encoding="utf-8")
    command = [sys.executable, str(FAKE), "--processed-root", str(processed),
               "--labels-cache", str(labels)]
    return create_hub(processed, offline=True, no_ask_model=True, port=port,
                      default_dataset="steam_10", labels_cache=labels, builds_root=directory / "cache/builds",
                      build_command=[*command, "--mode", mode],
                      rehearsal_command=[*command, "--mode", "rehearse"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--mode", choices=("success", "fail"), default="success")
    args = parser.parse_args()
    # No dotenv, providers, model loading, store search, or real build command.
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "PYTHON_DOTENV_DISABLED"):
        os.environ[key] = "1"
    _custody = contain_hub_process()
    with tempfile.TemporaryDirectory(prefix="unwrap-hub-fixture-") as directory:
        uvicorn.run(fixture_hub(Path(directory), args.port, args.mode), host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
