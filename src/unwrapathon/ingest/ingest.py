"""Deterministic evidence identities and exact content deduplication."""

import hashlib
import time
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord, Provenance, RawItem, SourceType
from unwrapathon.ingest.normalise import normalise
from unwrapathon.log import get_logger

# Fixed project namespace for Unwrapathon evidence record identities.
NS = uuid.UUID("523e3792-a8dd-4ae4-91f1-7b5eea1c39ab")
logger = get_logger(__name__)


@dataclass
class IngestResult:
    records: list[EvidenceRecord]
    duplicates: list[dict[str, str]]
    stats: dict[str, Any]


def record_id_for(source_type: SourceType, external_id: str) -> str:
    return str(uuid.uuid5(NS, f"{source_type.value}:{external_id}"))


def ingest(
    raw_items: Iterable[RawItem],
    existing: Iterable[EvidenceRecord] = (),
    settings: Settings | None = None,
) -> IngestResult:
    if settings is None:
        settings = Settings()
    records = sorted(existing, key=lambda record: (record.timestamp_source, record.record_id))
    ids = {record.record_id for record in records}
    hashes: dict[str, str] = {}
    # An existing record wins even over an earlier-timestamped new item with the
    # same hash, keeping evidence ids stable across incremental runs.
    for record in records:
        hashes.setdefault(record.content_hash, record.record_id)
    duplicates: list[dict[str, str]] = []
    stats = {"raw_items": 0, "too_short": 0, "exact_duplicates": 0,
             "skipped_existing": 0, "new_records": 0}
    for item in sorted(raw_items, key=lambda item: (item.source_timestamp, item.external_id)):
        stats["raw_items"] += 1
        record_id = record_id_for(item.source_type, item.external_id)
        if record_id in ids:
            stats["skipped_existing"] += 1
            logger.info("Skipping existing record %s (%s)", record_id, item.external_id)
            continue
        content = normalise(item.text)
        if len(content) < settings.min_record_chars:
            stats["too_short"] += 1
            continue
        # Idea borrowed from UT-DOM src/knowledge/egks/ingestion.py:87–109 (sha256 content hash + duplicate check).
        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
        if content_hash in hashes:
            duplicates.append({
                "external_id": item.external_id, "source_uri": item.source_uri,
                "content_hash": content_hash, "duplicate_of": hashes[content_hash],
            })
            stats["exact_duplicates"] += 1
            continue
        record = EvidenceRecord(
            record_id=record_id, source_type=item.source_type, source_uri=item.source_uri,
            content=content, content_raw=item.text, content_hash=content_hash,
            timestamp_source=item.source_timestamp, timestamp_ingested=time.time(),
            provenance=Provenance(
                adapter=item.source_type.value,
                adapter_version=item.metadata["adapter_version"],
                fetched_at=item.metadata["fetched_at"], external_id=item.external_id,
            ),
        )
        records.append(record)
        ids.add(record_id)
        hashes[content_hash] = record_id
        stats["new_records"] += 1
    records.sort(key=lambda record: (record.timestamp_source, record.record_id))
    return IngestResult(records, duplicates, stats)
