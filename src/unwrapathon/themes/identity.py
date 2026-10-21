"""Content-addressed ids over founding (never adopted) block ids."""

from collections.abc import Iterable
from hashlib import sha256


def theme_id_for(block_ids: Iterable[str]) -> str:
    """PLAN-005 [assumed format]: th_ followed by sixteen SHA-256 hex digits."""
    return "th_" + sha256("\n".join(sorted(block_ids)).encode("utf-8")).hexdigest()[:16]
