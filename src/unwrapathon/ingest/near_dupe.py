"""Deterministic record-level near-duplicate marking without discarding evidence."""

import numpy as np

from unwrapathon.contracts import EvidenceRecord


def is_countable(record: EvidenceRecord) -> bool:
    """Single count-exclusion helper for PLAN-005, PLAN-006, and PLAN-009.

    Near-duplicates remain available as evidence, but never inflate record counts.
    """
    return record.near_duplicate_of is None


def mark_near_duplicates(
    records: list[EvidenceRecord], record_emb: np.ndarray, threshold: float = 0.97,
) -> dict[str, str]:
    """Choose the highest-cosine earlier match at or above threshold; ties go earliest.

    Earlier means (timestamp_source, record_id), independent of input row order.
    A matching near-duplicate resolves to its transitive root, not necessarily
    the earliest record that directly meets the threshold.
    Embedding rows must be L2-normalised and aligned with the input records.
    """
    emb = np.asarray(record_emb, dtype=np.float32)
    if emb.ndim != 2 or len(emb) != len(records) or not np.isfinite(emb).all():
        raise ValueError("record_emb must contain finite, row-aligned vectors")
    if not np.isfinite(threshold) or not -1 <= threshold <= 1:
        raise ValueError("threshold must be a cosine in [-1, 1]")
    order = sorted(range(len(records)), key=lambda i: (records[i].timestamp_source, records[i].record_id))
    ordered = emb[order]
    marked: dict[str, str] = {}
    for record in records:
        record.near_duplicate_of = None
    for start in range(0, len(records), 1024):
        stop = min(start + 1024, len(records))
        similarities = ordered[start:stop] @ ordered[:stop].T
        for offset, row in enumerate(similarities):
            index = start + offset
            if index == 0:
                continue
            best = int(np.argmax(row[:index]))
            if row[best] >= threshold:
                record = records[order[index]]
                match = records[order[best]]
                root = marked.get(match.record_id, match.record_id)
                record.near_duplicate_of = root
                marked[record.record_id] = root
    return marked
