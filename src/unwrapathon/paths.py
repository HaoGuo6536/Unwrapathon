"""Repository data paths with a lazily resolved environment override."""

import os
import re
from datetime import date as Date
from datetime import datetime
from pathlib import Path

# Default only: call data_dir() so the UNWRAPATHON_DATA_DIR override is honoured.
DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def data_dir() -> Path:
    return Path(os.environ.get("UNWRAPATHON_DATA_DIR", str(DATA_DIR))).expanduser().resolve()


def raw_path(source: str, date: Date | str) -> Path:
    if isinstance(date, str):
        day = Date.fromisoformat(date)
    elif isinstance(date, datetime):
        day = date.date()  # a datetime's isoformat() has ':' (invalid in Windows file names)
    else:
        day = date
    return data_dir() / "raw" / source / f"{day.isoformat()}.jsonl"


def cache_dir(name: str) -> Path:
    return data_dir() / "cache" / name


def processed_dir(dataset: str) -> Path:
    if re.fullmatch(r"[a-z0-9_]+", dataset) is None:
        raise ValueError(f"Invalid dataset slug: {dataset!r}")
    return data_dir() / "processed" / dataset
