"""Centred topic groups followed by the PLAN-012 change-17 duplicate merge."""

import hashlib
import json
import math
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np
from pydantic import BaseModel, Field

from unwrapathon.contracts import (
    EvidenceRecord,
    TemporalState,
    Theme,
    ThemeLabel,
    Verdict,
    VerificationResult,
)
from unwrapathon.ingest.near_dupe import is_countable
from unwrapathon.label.models import LabelAttempt

# The overlap probe's cuts are SIMILARITIES; scipy takes distance = 1 - similarity.
TAU_GROUP = 0.45
# Change 17's raw-label second pass, fixed on the style corpus and spotify_6w before 90d
# scoring; 90d passes only for 0.733 < cut <= 0.771 (docs/records/2026-10-21-eval-e7-real-data.md).
TAU_GROUP_RAW = 0.74


class ThemeGroup(BaseModel):
    group_id: str
    theme_ids: list[str]
    label: ThemeLabel | None = None
    verification: VerificationResult | None = None
    bucket_counts: dict[int, int] = Field(default_factory=dict)
    state: TemporalState | None = None
    label_attempts: list[LabelAttempt] = Field(default_factory=list)


def group_inputs(directory: Path) -> dict[str, str | None]:
    """Hash the theme and final-label files a groups.jsonl was built from."""
    def digest(name: str) -> str | None:
        path = directory / name
        return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None

    return {"themes_sha256": digest("themes.jsonl"), "labels_sha256": digest("labels.jsonl")}


def temporal_pin(meta: Mapping) -> str | None:
    """Hash the temporal grid, traffic and gate params that group states are computed on."""
    if meta.get("N") is None:
        return None
    keys = ("bucket_seconds", "origin", "N", "gate_params")
    payload = json.dumps({key: meta.get(key) for key in keys}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def group_id_for(theme_ids: Sequence[str]) -> str:
    encoded = json.dumps(sorted(set(theme_ids)), ensure_ascii=False, separators=(",", ":"))
    return "grp_" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:16]


def _merge_raw_groups(memberships: list[list[int]], similarities: np.ndarray,
                      tau: float = TAU_GROUP_RAW) -> list[list[int]]:
    """Average all cross-theme pairs, not equally weighted seed-group centroids."""
    groups = sorted(sorted(members) for members in memberships)
    while len(groups) > 1:
        candidates = [(float(similarities[np.ix_(left, right)].mean()), i, j)
                      for i, left in enumerate(groups) for j, right in enumerate(groups) if i < j]
        similarity, i, j = max(candidates, key=lambda pair: (pair[0], -pair[1], -pair[2]))
        if similarity < tau:
            break
        groups[i] = sorted(groups[i] + groups[j])
        del groups[j]
        groups.sort()
    return groups


def group_themes(themes: Sequence[Theme], embedder) -> list[ThemeGroup]:
    """Group only labelled roots; canonical input order also fixes linkage ties.

    Centred average linkage seeds a raw-label average-linkage second pass: frequent
    topics lose their shared component when it contributes to the centring mean.
    Zero raw vectors stay singleton; zero centred vectors can join in the raw pass.
    The injected embedder must use the run's model and canonical single_text_v1 encoding.
    """
    if len({theme.theme_id for theme in themes}) != len(themes):
        raise ValueError("theme IDs must be unique")
    roots = sorted((theme for theme in themes if theme.parent_theme_id is None),
                   key=lambda theme: theme.theme_id)
    eligible = [theme for theme in roots if theme.label is not None
                and theme.verification is not None
                and theme.verification.verdict in {Verdict.VERIFIED, Verdict.PARTIAL}]
    memberships = [[theme.theme_id] for theme in roots if theme not in eligible]
    if len(eligible) < 2:
        memberships.extend([theme.theme_id] for theme in eligible)
    else:
        from scipy.cluster.hierarchy import fcluster, linkage
        from scipy.spatial.distance import pdist

        vectors = np.asarray(embedder.encode([
            theme.label.label + ". " + theme.label.summary for theme in eligible
        ]), dtype=np.float64)
        if (vectors.ndim != 2 or len(vectors) != len(eligible) or vectors.shape[1] == 0
                or not np.isfinite(vectors).all()):
            raise ValueError("label vectors must be finite and row-aligned")
        raw_norms = np.linalg.norm(vectors, axis=1)
        raw_unit = np.divide(vectors, raw_norms[:, None], out=np.zeros_like(vectors),
                             where=raw_norms[:, None] > 1e-12)
        vectors = vectors - vectors.mean(axis=0)
        norms = np.linalg.norm(vectors, axis=1)
        has_direction = (norms > 1e-12) & (raw_norms > 1e-12)
        usable = np.flatnonzero(has_direction)
        memberships.extend([eligible[i].theme_id] for i in np.flatnonzero(~has_direction))
        if len(usable) < 2:
            memberships.extend([eligible[i].theme_id] for i in usable)
        else:
            distances = np.clip(pdist(vectors[usable], metric="cosine"), 0, 2)
            labels = fcluster(linkage(distances, method="average"),
                              t=1 - TAU_GROUP, criterion="distance")
            for label in sorted(set(labels)):
                memberships.append([eligible[i].theme_id
                                    for i, cluster in zip(usable, labels, strict=True) if cluster == label])
        indices = {theme.theme_id: i for i, theme in enumerate(eligible) if raw_norms[i] > 1e-12}
        seeds = [[indices[tid] for tid in members] for members in memberships
                 if all(tid in indices for tid in members)]
        memberships = [members for members in memberships if any(tid not in indices for tid in members)]
        similarities = np.clip(raw_unit @ raw_unit.T, -1, 1)
        memberships.extend([eligible[i].theme_id for i in members]
                           for members in _merge_raw_groups(seeds, similarities))
    by_id = {theme.theme_id: theme for theme in roots}
    result = []
    for members in memberships:
        members = sorted(members)
        singleton = by_id[members[0]] if len(members) == 1 else None
        result.append(ThemeGroup(group_id=group_id_for(members), theme_ids=members,
                                 label=singleton.label if singleton else None,
                                 verification=singleton.verification if singleton else None))
    return sorted(result, key=lambda group: group.group_id)


def union_theme(group: ThemeGroup, themes: Mapping[str, Theme],
                block_embeddings: Mapping[str, np.ndarray] | None = None) -> Theme:
    """A union, not a sum: shared records/blocks contribute only once to S9."""
    members = [themes[tid] for tid in group.theme_ids]
    block_ids = sorted({bid for theme in members for bid in theme.member_block_ids})
    centroid = []
    if block_ids and block_embeddings:
        vectors = np.asarray([block_embeddings[bid] for bid in block_ids], dtype=float)
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        unit = np.divide(vectors, norms, out=np.zeros_like(vectors), where=norms > 0)
        center = unit.mean(axis=0)
        norm = np.linalg.norm(center)
        centroid = (center / norm if norm else center).tolist()
    return Theme(theme_id=group.group_id, member_block_ids=block_ids,
                 member_record_ids=sorted({rid for theme in members for rid in theme.member_record_ids}),
                 centroid=centroid, label=group.label, verification=group.verification)


def group_bucket_counts(member_ids: Sequence[str], records: Mapping[str, EvidenceRecord],
                        bucket_seconds: int, origin: float) -> dict[int, int]:
    """Use the theme time grid and record membership; summing theme counts double-counts."""
    if bucket_seconds <= 0 or not math.isfinite(origin):
        raise ValueError("Invalid topic bucket grid")
    counts = Counter()
    for rid in sorted(set(member_ids)):
        record = records[rid]
        if is_countable(record):
            index = math.floor((record.timestamp_source - origin) / bucket_seconds)
            if index < 0:
                raise ValueError("Topic record predates the bucket origin")
            counts[index] += 1
    return dict(sorted(counts.items()))
