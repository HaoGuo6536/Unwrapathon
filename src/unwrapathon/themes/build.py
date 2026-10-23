"""Strong themes and a two-level founding-cluster hierarchy."""

import numpy as np

from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord, Theme
from unwrapathon.ingest.near_dupe import is_countable
from unwrapathon.themes.identity import theme_id_for
from unwrapathon.themes.rounds import (
    RoundsResult,
    centroid,
    checked_labels,
    unit_embeddings,
)


def block_records(records: list[EvidenceRecord]) -> dict[str, EvidenceRecord]:
    mapping = {}
    seen = set()
    for record in records:
        if record.record_id in seen:
            raise ValueError(f"Duplicate record id: {record.record_id}")
        seen.add(record.record_id)
        for block in record.blocks:
            if block.record_id != record.record_id or block.block_id in mapping:
                raise ValueError(f"Ambiguous block ownership: {block.block_id}")
            mapping[block.block_id] = record
    return mapping


def build_themes(
    emb: np.ndarray, block_ids: list[str], records: list[EvidenceRecord],
    labels0: np.ndarray, result: RoundsResult, settings: Settings,
) -> list[Theme]:
    """[assumed] Drop weak parents and children; retain duplicate evidence in strong ones.

    Children contain only their round-0 membership. Adopted rows belong exclusively
    to their top-level theme. A zero-mean cluster has a zero (not NaN) centroid.
    Semantic purity runs separately, after verified labels exist.
    """
    emb = unit_embeddings(emb)
    labels0 = checked_labels(labels0, len(emb))
    labels = checked_labels(result.labels, len(emb))
    mapping = block_records(records)
    if (len(block_ids) != len(emb) or len(set(block_ids)) != len(block_ids)
            or set(block_ids) != set(mapping)):
        raise ValueError("Embeddings require exactly one row per unique record block")
    if set(result.groups) != set(labels[labels >= 0]):
        raise ValueError("groups must describe every final cluster")
    founders = set()
    for label, group in result.groups.items():
        if not group or founders.intersection(group):
            raise ValueError("founding groups must be nonempty and disjoint")
        founders.update(group)
        if not np.all(labels[np.isin(labels0, list(group))] == label):
            raise ValueError("founding members must remain in their final cluster")
    if founders != set(labels0[labels0 >= 0]):
        raise ValueError("groups must account for all round-0 clusters")

    def make(rows: np.ndarray, founding: np.ndarray, parent: str | None = None) -> Theme | None:
        members = sorted(block_ids[i] for i in rows)
        countable = {mapping[b].record_id for b in members if is_countable(mapping[b])}
        if len(countable) < settings.min_records:
            return None
        return Theme(
            theme_id=theme_id_for(block_ids[i] for i in founding),
            member_block_ids=members,
            member_record_ids=sorted({mapping[b].record_id for b in members}),
            centroid=centroid(emb[rows]).tolist(), parent_theme_id=parent,
            bucket_counts={}, state=None, label=None, verification=None,
        )

    parents, children = [], []
    for label, group in sorted(result.groups.items()):
        founding = np.flatnonzero(np.isin(labels0, sorted(group)))
        parent = make(np.flatnonzero(labels == label), founding)
        if parent is None:
            continue
        parents.append(parent)
        if len(group) > 1:
            for initial in sorted(group):
                rows = np.flatnonzero(labels0 == initial)
                child = make(rows, rows, parent.theme_id)
                if child is not None:
                    children.append(child)
    return sorted(parents, key=lambda t: t.theme_id) + sorted(children, key=lambda t: t.theme_id)
