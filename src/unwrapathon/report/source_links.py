"""Read repaired Steam permalinks without changing immutable evidence artifacts."""

import json
import re
from pathlib import Path
from urllib.parse import urlsplit

_LISTING = re.compile(r"/app/([1-9][0-9]*)/reviews/?")
_REVIEW = re.compile(r"/profiles/([0-9]{17})/recommended/([1-9][0-9]*)/?")
SIDECAR = "steam_review_links.json"


def steam_listing_app(uri: str) -> int | None:
    try:
        url = urlsplit(uri)
        match = _LISTING.fullmatch(url.path)
        if url.scheme == "https" and url.netloc == "steamcommunity.com" and match:
            return int(match[1])
    except ValueError:
        pass
    return None


def load_source_links(directory: Path, *, shared_directory: Path | None = None) -> dict[str, str]:
    result = {}
    for folder in (shared_directory, directory):
        if folder is None:
            continue
        try:
            links = json.loads((folder / SIDECAR).read_text(encoding="utf-8"))
            if isinstance(links, dict):
                result.update({key: value for key, value in links.items() if isinstance(value, str)})
        except (OSError, ValueError):
            pass
    return result


def review_source_uri(record_id: str, record, links: dict[str, str]) -> str:
    """Return a specific review URL; a game's general list is not that review's source."""
    app_id = steam_listing_app(record.source_uri) if record.source_type == "steam" else None
    candidate = links.get(record_id)
    if app_id is not None and candidate:
        try:
            url = urlsplit(candidate)
            match = _REVIEW.fullmatch(url.path)
            if (url.scheme == "https" and url.netloc == "steamcommunity.com"
                    and match and int(match[2]) == app_id and not url.query and not url.fragment):
                return candidate
        except ValueError:
            pass
    return "" if app_id is not None else record.source_uri
