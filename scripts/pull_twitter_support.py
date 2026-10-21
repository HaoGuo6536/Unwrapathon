"""Download Kaggle Customer Support on Twitter once, then cache inbound tweets."""

import argparse
import shutil
import subprocess
import sys
from datetime import UTC, date, datetime
from pathlib import Path

from unwrapathon.config import load_env
from unwrapathon.ingest.adapters.base import load_salt
from unwrapathon.ingest.adapters.twitter_support import TwitterSupportAdapter
from unwrapathon.ingest.cache import write_raw_cache
from unwrapathon.log import get_logger
from unwrapathon.paths import raw_path


def main(argv=None, client_factory=None) -> int:
    """client_factory is a subprocess.run-compatible injectable Kaggle runner."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--date", type=date.fromisoformat)
    args = parser.parse_args(argv)
    load_env()
    day = args.date or datetime.now(UTC).date()
    target = raw_path("twitter_support", day)
    if target.exists():
        get_logger(__name__).info("cache exists, not fetching")
        return 0
    salt = load_salt()
    csv_path = args.csv
    if csv_path is None:
        download = target.parent / "_download"
        csv_path = next(download.rglob("twcs.csv"), None)
        if csv_path is None:
            download.mkdir(parents=True, exist_ok=True)
            # Calling .venv/Scripts/python directly does not activate its Scripts
            # directory on PATH. Prefer that interpreter's installed Kaggle CLI.
            executable = shutil.which("kaggle", path=str(Path(sys.executable).parent)) or "kaggle"
            (client_factory or subprocess.run)([
                executable, "datasets", "download", "-d",
                "thoughtvector/customer-support-on-twitter", "-p", str(download), "--unzip",
            ], check=True)
            csv_path = next(download.rglob("twcs.csv"), None)
            if csv_path is None:
                raise FileNotFoundError("Kaggle download did not produce twcs.csv")
    adapter = TwitterSupportAdapter(salt)
    write_raw_cache("twitter_support", adapter.fetch(csv_path), day)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
