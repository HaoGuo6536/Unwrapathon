"""Source contract and fail-closed author pseudonymisation."""

import hashlib
import hmac
import os
from collections.abc import Iterator
from typing import Any, Protocol

from unwrapathon.contracts import RawItem, SourceType


class SourceAdapter(Protocol):
    source_type: SourceType
    adapter_version: str

    def fetch(self, **params: Any) -> Iterator[RawItem]: ...


def load_salt() -> bytes:
    salt = os.environ.get("AUTHOR_HASH_SALT", "")
    if not salt.strip():
        raise ValueError("AUTHOR_HASH_SALT must be non-empty and fixed across pulls")
    return salt.encode("utf-8")


def hash_author(name: str | None, salt: bytes) -> str:
    if not salt:
        raise ValueError("Author hash salt must be non-empty")
    if name in (None, "", "[deleted]", "[removed]", "A Google user"):
        return ""
    return hmac.new(salt, name.encode("utf-8"), hashlib.sha256).hexdigest()
