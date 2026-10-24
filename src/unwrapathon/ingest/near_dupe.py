"""Deterministic record-level near-duplicate marking without discarding evidence."""

import unicodedata

import numpy as np

from unwrapathon.contracts import EvidenceRecord


def is_countable(record: EvidenceRecord) -> bool:
    """Single count-exclusion helper for PLAN-005, PLAN-006, and PLAN-009.

    Near-duplicates remain available as evidence, but never inflate record counts.
    """
    return record.near_duplicate_of is None


def non_latin_share(text: str) -> float:
    """Share of letters whose Unicode name lacks LATIN; no letters means zero."""
    letters = [character for character in text if character.isalpha()]
    return (sum("LATIN" not in unicodedata.name(character, "") for character in letters)
            / len(letters) if letters else 0.0)


def mark_near_duplicates(
    records: list[EvidenceRecord], record_emb: np.ndarray, threshold: float = 0.97,
    *, non_latin_max: float = 0.5,
) -> dict[str, str]:
    """Choose the highest-cosine earlier match at or above threshold; ties go earliest.

    Earlier means (timestamp_source, record_id), independent of input row order.
    A matching near-duplicate resolves to its transitive root, not necessarily
    the earliest record that directly meets the threshold.
    Rows are normalised here, including rounded source vectors. Mostly non-Latin
    texts cannot match either side of a candidate pair (S1's exact dedupe is separate).
    """
    emb = np.asarray(record_emb, dtype=np.float32)
    if emb.ndim != 2 or len(emb) != len(records) or not np.isfinite(emb).all():
        raise ValueError("record_emb must contain finite, row-aligned vectors")
    if not np.isfinite(threshold) or not -1 <= threshold <= 1:
        raise ValueError("threshold must be a cosine in [-1, 1]")
    if not np.isfinite(non_latin_max) or not 0 <= non_latin_max <= 1:
        raise ValueError("non_latin_max must be in [0, 1]")
    norms = np.linalg.norm(emb, axis=1, keepdims=True)
    emb = np.divide(emb, norms, out=np.zeros_like(emb), where=norms > 0)
    order = sorted(range(len(records)), key=lambda i: (records[i].timestamp_source, records[i].record_id))
    ordered = emb[order]
    eligible = np.array([non_latin_share(records[i].content) <= non_latin_max for i in order])
    marked: dict[str, str] = {}
    for record in records:
        record.near_duplicate_of = None
    for start in range(0, len(records), 1024):
        stop = min(start + 1024, len(records))
        similarities = ordered[start:stop] @ ordered[:stop].T
        for offset, row in enumerate(similarities):
            index = start + offset
            if index == 0 or not eligible[index]:
                continue
            # Exclude ineligible candidates BEFORE argmax: a valid second-best match counts.
            row[:index][~eligible[:index]] = -np.inf
            best = int(np.argmax(row[:index]))
            if row[best] >= threshold:
                record = records[order[index]]
                match = records[order[best]]
                root = marked.get(match.record_id, match.record_id)
                record.near_duplicate_of = root
                marked[record.record_id] = root
    return marked
