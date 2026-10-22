"""Repository data paths with a lazily resolved environment override."""

import os
import re
from datetime import date as Date
from datetime import datetime
from pathlib import Path

# Default only: call data_dir() so the UNWRAPATHON_DATA_DIR override is honoured.
DATA_DIR = Path(__file__).resolve().parents[2] / "data"
# Windows device names, also with any extension (CON.json); they are not portable folders.
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def _valid_app(app: str) -> bool:
    # A leading dot hides the folder from ingest's */ globs; Windows drops a trailing dot.
    return (re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", app) is not None
            and not app.endswith(".") and app.split(".")[0].upper() not in _RESERVED)


def data_dir() -> Path:
    return Path(os.environ.get("UNWRAPATHON_DATA_DIR", str(DATA_DIR))).expanduser().resolve()


def raw_path(source: str, date: Date | str, app: str | None = None) -> Path:
    if app is not None and not _valid_app(app):
        raise ValueError(f"Invalid app slug: {app!r}")
    if isinstance(date, str):
        day = Date.fromisoformat(date)
    elif isinstance(date, datetime):
        day = date.date()  # a datetime's isoformat() has ':' (invalid in Windows file names)
    else:
        day = date
    directory = data_dir() / "raw" / source
    if app is not None:
        directory /= app
    return directory / f"{day.isoformat()}.jsonl"


def cache_dir(name: str) -> Path:
    return data_dir() / "cache" / name


def processed_dir(dataset: str) -> Path:
    if re.fullmatch(r"[a-z0-9_]+", dataset) is None:
        raise ValueError(f"Invalid dataset slug: {dataset!r}")
    return data_dir() / "processed" / dataset
