"""Corpus-referenced, dual-view topic groups with an every-founder merge guard."""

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
from unwrapathon.themes.group_overrides import OWNER_GROUP_OVERRIDES

# Attempt 2: development margin [.51, .55]; confirmatory two-pass run still pending.
# See docs/records/2026-10-21-eval-e7-real-data.md for the selection and limitations.
TAU_GROUP = 0.53
TITLE_WEIGHT = 0.75
GROUP_ALGORITHM = "corpus_dual_view_guarded_centroid"
GROUP_VERSION = 2


def grouping_algorithm() -> dict:
    return {"name": GROUP_ALGORITHM, "version": GROUP_VERSION,
            "parameters": {"tau_group": TAU_GROUP, "title_weight": TITLE_WEIGHT,
                           "full_label_weight": 1 - TITLE_WEIGHT,
                           "reference": "mean_unit_all_block_embeddings",
                           "linkage": "centroid", "guard": "every_founder_at_tau",
                           "cut_metric": "cosine_similarity"}}


class ThemeGroup(BaseModel):
    group_id: str
    theme_ids: list[str]
    label: ThemeLabel | None = None
    verification: VerificationResult | None = None
    bucket_counts: dict[int, int] = Field(default_factory=dict)
    state: TemporalState | None = None
    label_attempts: list[LabelAttempt] = Field(default_factory=list)
    # PLAN-020 D2: merged by the topic cap (its label is a member's, re-verified on the
    # union, with no model call), or set aside beyond the cap (kept, shown under "Other topics").
    merged_by_cap: bool = False
    set_aside: bool = False


def group_inputs(directory: Path) -> dict[str, str | None]:
    """Pin memberships, final labels and the all-block centring reference."""
    def digest(name: str) -> str | None:
        path = directory / name
        return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None

    return {"themes_sha256": digest("themes.jsonl"), "labels_sha256": digest("labels.jsonl"),
            "block_embeddings_sha256": digest("block_embeddings.npy")}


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


def _unit(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=-1, keepdims=True)
    return np.divide(vectors, norms, out=np.zeros_like(vectors), where=norms > 1e-12)


def _centroid_groups(vectors: np.ndarray, tau: float) -> list[list[int]]:
    """One vote per founding theme; a veto must not hide another admissible pair.

    Recomputes every centre per merge (about O(n^3 d)); fine for the tens of top-level
    themes a run labels, not for thousands.
    """
    groups = [[i] for i in range(len(vectors))]
    while len(groups) > 1:
        centers = _unit(np.asarray([vectors[members].mean(axis=0) for members in groups]))
        similarities = centers @ centers.T
        candidates = sorted(((float(similarities[i, j]), i, j)
                             for i in range(len(groups)) for j in range(i + 1, len(groups))
                             if similarities[i, j] >= tau), key=lambda pair: (-pair[0], pair[1], pair[2]))
        for _, i, j in candidates:
            members = sorted(groups[i] + groups[j])
            center = _unit(vectors[members].mean(axis=0))
            if np.all(vectors[members] @ center >= tau):
                groups[i] = members
                del groups[j]
                groups.sort()
                break
        else:
            break
    return groups


def label_vectors(themes: Sequence[Theme], embedder, corpus_embeddings: np.ndarray) -> tuple:
    """Centred dual-view label vectors and a mask of rows with a usable direction."""
    corpus = np.asarray(corpus_embeddings, dtype=np.float64)
    if (corpus.ndim != 2 or not len(corpus) or not corpus.shape[1]
            or not np.isfinite(corpus).all() or np.any(np.linalg.norm(corpus, axis=1) <= 1e-12)):
        raise ValueError("corpus vectors (block_embeddings.npy) must be finite, nonzero and nonempty")
    reference = _unit(corpus).mean(axis=0)
    titles = [theme.label.label for theme in themes]
    full = [theme.label.label + ". " + theme.label.summary for theme in themes]
    views, has_direction = [], np.ones(len(themes), dtype=bool)
    encode_views = getattr(embedder, "encode_views", None)
    encoded = (encode_views(titles, full) if callable(encode_views)
               else (embedder.encode(texts) for texts in (titles, full)))
    for rows in encoded:
        vectors = np.asarray(rows, dtype=np.float64)
        if vectors.shape != (len(themes), corpus.shape[1]) or not np.isfinite(vectors).all():
            raise ValueError("label vectors must be finite and row-aligned with the corpus dimension")
        raw_norms = np.linalg.norm(vectors, axis=1)
        centered = _unit(vectors) - reference
        has_direction &= (raw_norms > 1e-12) & (np.linalg.norm(centered, axis=1) > 1e-12)
        views.append(_unit(centered))
    return np.column_stack([math.sqrt(TITLE_WEIGHT) * views[0],
                            math.sqrt(1 - TITLE_WEIGHT) * views[1]]), has_direction


def group_themes(themes: Sequence[Theme], embedder, *, corpus_embeddings: np.ndarray,
                 tau: float = TAU_GROUP) -> list[ThemeGroup]:
    """Group only labelled roots; canonical input order also fixes linkage ties.

    The all-block mean does not change with the number or wording of theme labels.
    Titles anchor the topic; the full-label view retains supporting detail. This
    is measured wording robustness, not invariance to arbitrary generated text.
    The injected embedder must use the run's model and canonical single_text_v1 encoding.
    """
    if len({theme.theme_id for theme in themes}) != len(themes):
        raise ValueError("theme IDs must be unique")
    if not math.isfinite(tau) or not 0 < tau <= 1:
        raise ValueError("group similarity cut must be in (0, 1]")
    roots = sorted((theme for theme in themes if theme.parent_theme_id is None),
                   key=lambda theme: theme.theme_id)
    eligible = [theme for theme in roots if theme.label is not None
                and theme.verification is not None
                and theme.verification.verdict in {Verdict.VERIFIED, Verdict.PARTIAL}]
    memberships = [[theme.theme_id] for theme in roots if theme not in eligible]
    if len(eligible) < 2:
        memberships.extend([theme.theme_id] for theme in eligible)
    else:
        vectors, has_direction = label_vectors(eligible, embedder, corpus_embeddings)
        usable = np.flatnonzero(has_direction)
        memberships.extend([eligible[i].theme_id] for i in np.flatnonzero(~has_direction))
        memberships.extend([eligible[usable[i]].theme_id for i in members]
                           for members in _centroid_groups(vectors[usable], tau))
    by_id = {theme.theme_id: theme for theme in roots}
    result = []
    for members in memberships:
        members = sorted(members)
        singleton = by_id[members[0]] if len(members) == 1 else None
        result.append(ThemeGroup(group_id=group_id_for(members), theme_ids=members,
                                 label=singleton.label if singleton else None,
                                 verification=singleton.verification if singleton else None))
    return sorted(result, key=lambda group: group.group_id)


def apply_group_overrides(groups: list[ThemeGroup], themes: Sequence[Theme], dataset: str, *,
                          enabled: bool = True) -> tuple[list[ThemeGroup], dict]:
    """Extract exact owner-named sets; leave every unnamed residual group intact.

    This is an explicit granularity decision, not an embedding distinctness test.
    Validate all entries before changing anything. Changed groups cannot inherit
    a label, verification, counts or state from a different membership.
    """
    policy = OWNER_GROUP_OVERRIDES.get(dataset) if enabled else None
    stats = {"name": "owner_topic_granularity", "version": 1, "enabled": enabled,
             "dataset": dataset, "decision": None, "parameters": None,
             "policy_sha256": None, "changed": False,
             "removed_group_ids": [], "added_group_ids": []}
    if policy is None:
        return groups, stats  # Exact compatibility path, including order and derived fields.
    roots = {theme.theme_id: theme for theme in themes if theme.parent_theme_id is None}
    if set(policy) != {"decision", "split", "merge"} or not isinstance(policy["decision"], str) or not policy["decision"]:
        raise ValueError("Invalid owner group override decision/schema")
    entries, named = [], set()
    for operation in ("split", "merge"):
        if not isinstance(policy[operation], list):
            raise TypeError("Owner group override entries must be lists")
        for entry in policy[operation]:
            if (not isinstance(entry, list) or len(entry) < (2 if operation == "merge" else 1)
                    or any(not isinstance(tid, str) or not tid for tid in entry)):
                raise ValueError("Invalid owner group override member set")
            members = set(entry)
            if len(members) != len(entry) or named & members:
                raise ValueError("Owner group override member sets must be disjoint and unique")
            missing = members - roots.keys()
            if missing:
                raise ValueError(f"Owner group override {dataset}: missing root theme IDs {sorted(missing)}; "
                                 f"themes were rebuilt, so update themes/group_overrides.py ({policy['decision']})")
            named.update(members)
            entries.append(sorted(members))
    flattened = [tid for group in groups for tid in group.theme_ids]
    if len(flattened) != len(set(flattened)) or set(flattened) != roots.keys():
        raise ValueError("Owner group overrides require a partition of all root themes")
    memberships = [sorted(set(group.theme_ids) - named) for group in groups]
    memberships = [members for members in memberships if members] + entries
    prior = {tuple(sorted(group.theme_ids)): group for group in groups}
    result = []
    for members in memberships:
        if tuple(members) in prior:
            result.append(prior[tuple(members)])
            continue
        singleton = roots[members[0]] if len(members) == 1 else None
        result.append(ThemeGroup(group_id=group_id_for(members), theme_ids=members,
                                 label=singleton.label if singleton else None,
                                 verification=singleton.verification if singleton else None))
    before_ids, after_ids = {g.group_id for g in groups}, {g.group_id for g in result}
    stats.update(decision=policy["decision"], parameters={key: policy[key] for key in ("split", "merge")},
                 policy_sha256=hashlib.sha256(json.dumps(policy, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
                 changed=before_ids != after_ids, removed_group_ids=sorted(before_ids - after_ids),
                 added_group_ids=sorted(after_ids - before_ids))
    return sorted(result, key=lambda group: group.group_id), stats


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


def cap_topics(groups: Sequence[ThemeGroup], themes: Sequence[Theme], records: Mapping[str, EvidenceRecord],
               embedder, *, corpus_embeddings: np.ndarray, cap: int, floor: float) -> tuple[list, dict]:
    """Merge the most similar labelled topics until `cap` remain, then set the rest aside.

    PLAN-020 D2, model-free so it stays well under a few seconds: groups merge on the same
    centred dual-view label vectors, at `floor` instead of TAU_GROUP, and only when every
    founding theme stays within `floor` of the union centre. The merged topic keeps a
    member's label (VERIFIED first, then the larger topic's) that verifies against the
    union; otherwise the pair is skipped. Topics still beyond the cap are set aside
    (unverified first, then the smallest), never dropped.
    """
    from unwrapathon.ingest.spans import build_member_spans
    from unwrapathon.verify.verifier import verify

    stats = {"cap": cap, "floor": floor, "before": len(groups), "merged": [], "set_aside": []}
    groups = [group.model_copy(deep=True) for group in groups]
    if cap < 1 or len(groups) <= cap:
        stats["after"] = len(groups)
        return groups, stats
    by_id = {theme.theme_id: theme for theme in themes}
    raw = {rid: record.content_raw for rid, record in records.items()}
    labelled = {Verdict.VERIFIED, Verdict.PARTIAL}

    def mergeable(group):
        return (group.label is not None and group.verification is not None
                and group.verification.verdict in labelled
                and all(by_id[tid].label is not None for tid in group.theme_ids))

    def size(group):
        return sum(is_countable(records[rid]) for rid in union_theme(group, by_id).member_record_ids
                   if rid in records)

    founders = sorted({tid for group in groups if mergeable(group) for tid in group.theme_ids})
    vectors, usable = (label_vectors([by_id[tid] for tid in founders], embedder, corpus_embeddings)
                       if founders else (np.zeros((0, 0)), np.zeros(0, dtype=bool)))
    row = {tid: index for index, tid in enumerate(founders) if usable[index]}
    skipped = set()
    while len(groups) > cap:
        best = None
        candidates = [group for group in groups
                      if mergeable(group) and all(tid in row for tid in group.theme_ids)]
        centres = {group.group_id: _unit(vectors[[row[t] for t in group.theme_ids]].mean(axis=0))
                   for group in candidates}
        for index, first in enumerate(candidates):
            for second in candidates[index + 1:]:
                pair = tuple(sorted((first.group_id, second.group_id)))
                similarity = float(centres[first.group_id] @ centres[second.group_id])
                if pair in skipped or similarity < floor:
                    continue
                members = [row[t] for t in first.theme_ids + second.theme_ids]
                if not np.all(vectors[members] @ _unit(vectors[members].mean(axis=0)) >= floor):
                    continue  # Every founding theme keeps a vote, as in group_themes.
                key = (-similarity, pair)
                if best is None or key < best[0]:
                    best = key, first, second
        if best is None:
            break
        _, first, second = best
        merged = ThemeGroup(group_id=group_id_for(first.theme_ids + second.theme_ids),
                            theme_ids=sorted(first.theme_ids + second.theme_ids), merged_by_cap=True)
        union = union_theme(merged, by_id)
        spans = build_member_spans(union, records)
        keep = verification = None
        # A VERIFIED member label first, then the larger topic's; it must verify on the union.
        for option in sorted((first, second), key=lambda group: (
                group.verification.verdict is Verdict.VERIFIED, size(group), group.group_id), reverse=True):
            result = verify(option.label, union.member_record_ids, raw, member_spans=spans)
            if result.verdict is Verdict.VERIFIED:
                keep, verification = option, result
                break
        if keep is None:
            skipped.add(tuple(sorted((first.group_id, second.group_id))))
            continue
        merged.label, merged.verification = keep.label, verification
        stats["merged"].append({"group_id": merged.group_id, "from": [first.group_id, second.group_id],
                                "similarity": -best[0][0], "label_from": keep.group_id})
        groups = [group for group in groups if group.group_id not in {first.group_id, second.group_id}]
        groups.append(merged)
    if len(groups) > cap:
        ranked = sorted(groups, key=lambda group: (
            not (group.verification is not None and group.verification.verdict in labelled),
            -size(group), group.group_id))
        for group in ranked[cap:]:
            group.set_aside = True
            stats["set_aside"].append(group.group_id)
    stats["after"] = sum(not group.set_aside for group in groups)
    return sorted(groups, key=lambda group: group.group_id), stats
