"""UTF-8 JSON and JSONL persistence with atomic replacement."""

import json
import os
import tempfile
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any, BinaryIO, TypeVar

import numpy as np
from pydantic import BaseModel

Model = TypeVar("Model", bound=BaseModel)


def read_jsonl(path: str | Path, model: type[Model]) -> list[Model]:
    with Path(path).open(encoding="utf-8") as stream:
        return [model.model_validate_json(line) for line in stream if line.strip()]


def _default(value: Any) -> Any:
    # Stage stats routinely hold models, numpy scalars/arrays and paths.
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _json(obj: BaseModel | dict[str, Any]) -> str:
    value = obj.model_dump(mode="json") if isinstance(obj, BaseModel) else obj
    return json.dumps(value, ensure_ascii=False, default=_default)


def _replace(source: Path, target: Path, attempts: int = 5) -> None:
    # On Windows os.replace fails while a reader (API server, editor) holds the target open.
    for attempt in range(attempts):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.1 * (attempt + 1))


def _write_atomic(path: str | Path, chunks: Iterable[str]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=target.parent,
            prefix=f".{target.name}.", suffix=".tmp", delete=False,
        ) as stream:
            temporary = Path(stream.name)
            for chunk in chunks:
                stream.write(chunk)
            stream.flush()
            os.fsync(stream.fileno())
        _replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def write_jsonl_atomic(path: str | Path, items: Iterable[BaseModel | dict[str, Any]]) -> None:
    _write_atomic(path, (_json(item) + "\n" for item in items))


def write_json_atomic(path: str | Path, obj: BaseModel | dict[str, Any]) -> None:
    _write_atomic(path, (_json(obj) + "\n",))


def write_bytes_atomic(path: str | Path, write: Callable[[BinaryIO], None]) -> None:
    """Write binary data durably, then replace with the Windows sharing retry."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=target.parent, prefix=f".{target.name}.", suffix=".tmp", delete=False,
        ) as stream:
            temporary = Path(stream.name)
            write(stream)
            stream.flush()
            os.fsync(stream.fileno())
        _replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
