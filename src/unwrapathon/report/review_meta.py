"""Source/external-ID review metadata join; no reviewer identity is retained."""

import json
import math
from pathlib import Path

from unwrapathon.contracts import EvidenceRecord, SourceType
from unwrapathon.io import read_jsonl, write_bytes_atomic

FIELDS = ("stars", "recommended", "helpful_votes", "app_version", "playtime_hours")


def _nonnegative(value):
    return value if type(value) in (int, float) and math.isfinite(value) and value >= 0 else None


def _metadata(source, metadata):
    result = dict.fromkeys(FIELDS)
    if source == SourceType.APP_STORE:
        stars = metadata.get("score")
        result["stars"] = stars if type(stars) is int and 1 <= stars <= 5 else None
        votes = metadata.get("thumbsUpCount")
        version = metadata.get("appVersion")
        result["app_version"] = version if isinstance(version, str) and version.strip() else None
    elif source == SourceType.STEAM:
        recommended = metadata.get("voted_up")
        result["recommended"] = recommended if type(recommended) is bool else None
        votes = metadata.get("votes_up")
        minutes = _nonnegative(metadata.get("playtime_at_review"))
        result["playtime_hours"] = minutes / 60 if minutes is not None else None
    else:
        return result
    result["helpful_votes"] = votes if type(votes) is int and votes >= 0 else None
    return result


def polarity(source: SourceType | str, metadata: dict) -> str:
    """A1's source-specific rule; Steam recommendations never become stars."""
    if source == SourceType.APP_STORE:
        stars = metadata.get("stars")
        if type(stars) is int and 1 <= stars <= 5:
            return "negative" if stars <= 2 else "positive" if stars >= 4 else "neutral"
    elif source == SourceType.STEAM:
        recommended = metadata.get("recommended")
        if type(recommended) is bool:
            return "positive" if recommended else "negative"
    return "unrated"


def raw_paths(directory: str | Path) -> list[Path]:
    directory = Path(directory)
    manifest = json.loads((directory / "dataset.json").read_text(encoding="utf-8"))
    # Ingest stores absolute paths; relative fixture paths are manifest-relative.
    return sorted({path if path.is_absolute() else directory / path
                   for path in map(Path, manifest["raw_files"])}, key=str)


def build_review_meta(directory: str | Path) -> dict:
    """Join all retained records exactly by source and external ID, like ratings.

    Conflicts become null per field, including conflicts with invalid values.
    An absent raw key preserves a previous sidecar entry on incremental ingestion.
    Near-duplicates retain metadata but consumers must count with is_countable.
    """
    directory = Path(directory)
    records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    previous_path = directory / "review_meta.json"
    previous = (json.loads(previous_path.read_text(encoding="utf-8"))
                if previous_path.exists() else {})
    joined = {}
    for path in raw_paths(directory):
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                if not line.strip():
                    continue
                item = json.loads(line)
                key = item["source_type"], item["external_id"]
                values = _metadata(item["source_type"], item.get("metadata", {}))
                if key in joined:
                    values = {field: value if joined[key][field] == value else None
                              for field, value in values.items()}
                joined[key] = values
    return {record.record_id: joined.get(
        (record.source_type.value, record.provenance.external_id),
        {field: previous.get(record.record_id, {}).get(field) for field in FIELDS})
        for record in sorted(records, key=lambda record: record.record_id)}


def review_meta_bytes(metadata: dict) -> bytes:
    return (json.dumps(metadata, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")


def write_review_meta(metadata: dict, path: str | Path) -> None:
    """Publish to an explicit path; building never writes beside the inputs."""
    payload = review_meta_bytes(metadata)
    write_bytes_atomic(path, lambda stream: stream.write(payload))
