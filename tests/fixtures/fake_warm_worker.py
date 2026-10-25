"""Offline stand-in for unwrapathon.hub.worker: warm up, read one build, run the fake build."""

import importlib.util
import json
import sys
import time
from pathlib import Path

FAKE_BUILD = Path(__file__).with_name("fake_hub_build.py")


def main():
    time.sleep(0.2)  # "Warm-up": nothing may reach stdout before a build is attached.
    line = sys.stdin.readline()
    if not line.strip():
        return 0
    argv = json.loads(line)["argv"]
    labels = Path(argv[argv.index("--labels-cache") + 1])
    labels.mkdir(parents=True, exist_ok=True)
    # The venv launcher may run the interpreter as a child PID, so the file name is fixed.
    (labels / "worker.argv").write_text(json.dumps(argv), encoding="utf-8")
    spec = importlib.util.spec_from_file_location("fake_hub_build", FAKE_BUILD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sys.argv = [str(FAKE_BUILD), *argv]
    return module.main()


if __name__ == "__main__":
    raise SystemExit(main())
