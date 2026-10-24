"""Deterministic, mean-centred centroid linkage and noise-only adoption.

Merge and adopt similarities are computed after subtracting the full corpus mean
from unit blocks and re-normalising (bge-small is anisotropic: on one-app reviews
raw centroid cosines sit near 0.8, so raw union-find at 0.85 chained everything
into one theme). Merging is greedy highest-first with centroid recomputation, and
a merged centroid must stay >= tau_merge to every founding round-0 centroid, so
single-link chains cannot form. D3 stored centroids and round 0 stay in the
original space. Explicit raw mode retains the SPEC-001 0.85 bar.

Threshold history (proposed SPEC-001 S5.2 amendment, 2026-10-21): the
pre-registered centred tau_merge = 1/sqrt(2) failed E2 (3/8 recovered, under-
consolidation). The default is the single post-hoc alternative tried, centred
tau_merge = tau_adopt = 0.6 (one similarity bar for "belongs together"); it is
evaluation-informed, not pre-registered. See docs/records/2026-10-21-eval-e2-clustering.md.
"""

from dataclasses import dataclass

import numpy as np

from unwrapathon.config import Settings


def unit_embeddings(emb: np.ndarray) -> np.ndarray:
    vectors = np.asarray(emb, dtype=np.float32)
    if vectors.ndim != 2 or vectors.shape[1] == 0 or not np.isfinite(vectors).all():
        raise ValueError("emb must be a finite matrix with a nonempty feature dimension")
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    if np.any(norms == 0):
        raise ValueError("emb contains a zero vector")
    return vectors / norms


def checked_labels(labels: np.ndarray, n: int) -> np.ndarray:
    labels = np.asarray(labels)
    if labels.shape != (n,) or labels.dtype.kind not in "iu" or np.any(labels < -1):
        raise ValueError("labels must be row-aligned integers >= -1")
    return labels.astype(np.int64, copy=True)


def centroid(emb: np.ndarray) -> np.ndarray:
    mean = emb.mean(axis=0, dtype=np.float64)
    norm = np.linalg.norm(mean)
    return mean / norm if norm else np.zeros(emb.shape[1], dtype=np.float64)


def centroids(emb: np.ndarray, labels: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    ids = np.unique(labels[labels >= 0])
    means = np.asarray([centroid(emb[labels == label]) for label in ids])
    return ids, means.reshape(len(ids), emb.shape[1])


def consolidation_embeddings(emb: np.ndarray, space: str) -> np.ndarray:
    """Fixed corpus transform; zero residuals have no directional evidence."""
    vectors = unit_embeddings(emb)
    if space == "raw":
        return vectors
    if space != "centered":
        raise ValueError("consolidation_space must be 'centered' or 'raw'")
    if not len(vectors):
        return vectors
    residuals = vectors - vectors.mean(axis=0, dtype=np.float64)
    norms = np.linalg.norm(residuals, axis=1, keepdims=True)
    # [assumed] 1e-12 is only a numerical-zero guard, not a semantic threshold.
    return np.divide(residuals, norms, out=np.zeros_like(residuals), where=norms > 1e-12)


def _merge(
    emb: np.ndarray, labels: np.ndarray, groups: dict[int, set[int]],
    founders: dict[int, np.ndarray], threshold: float,
) -> dict[int, set[int]]:
    """Highest cosine first; recompute after each merge, never transitive closure.

    The proposed parent must remain within the threshold cone of EVERY founding
    centroid. This guards cumulative drift across rounds, not just one pair.
    Cluster sums preserve block weighting, rather than averaging unit centroids.
    """
    ids, means = centroids(emb, labels)
    sums = np.asarray([emb[labels == i].sum(axis=0, dtype=np.float64) for i in ids])
    active = np.ones(len(ids), dtype=bool)
    merged = {i: group.copy() for i, group in groups.items()}
    roots = {i: i for i in groups}
    scores = means @ means.T
    scores[np.tril_indices(len(ids))] = -np.inf
    valid = np.linalg.norm(means, axis=1) > 1e-12
    scores[~valid, :] = scores[:, ~valid] = -np.inf
    while scores.size:
        a, b = np.unravel_index(scores.argmax(), scores.shape)
        if scores[a, b] < threshold:
            break
        left, right = int(ids[a]), int(ids[b])
        combined = sums[a] + sums[b]
        norm = np.linalg.norm(combined)
        candidate = combined / norm if norm > 1e-12 else np.zeros(emb.shape[1])
        group = merged[left] | merged[right]
        if norm <= 1e-12 or any(
            np.linalg.norm(founders[i]) <= 1e-12 or candidate @ founders[i] < threshold
            for i in sorted(group)
        ):
            scores[a, b] = -np.inf
            continue
        merged[left] = group
        del merged[right]
        roots[right] = left
        sums[a], means[a] = combined, candidate
        active[b] = False
        scores[b, :] = scores[:, b] = -np.inf
        # Reconsider rejected pairs involving the changed centroid only.
        for c in np.flatnonzero(active):
            if c != a and valid[c]:
                scores[min(a, c), max(a, c)] = means[a] @ means[c]
    previous = labels.copy()
    for label in ids:
        target = int(label)
        while roots[target] != target:
            target = roots[target]
        labels[previous == label] = target
    return merged


@dataclass
class RoundsResult:
    labels: np.ndarray
    groups: dict[int, set[int]]
    history: list[dict[str, int | float]]


def consolidate(emb: np.ndarray, labels0: np.ndarray, settings: Settings) -> RoundsResult:
    """Merge cohesive centroids, then adopt only previously unlabelled rows.

    [assumed] Roots/ties use the smallest cluster id. Churn includes merged rows;
    merges counts eliminated clusters, not qualifying pairwise edges. Recompute
    centroids after merging so adoption targets the actual merged theme.
    """
    emb = consolidation_embeddings(emb, settings.consolidation_space)
    labels = checked_labels(labels0, len(emb))
    threshold = (settings.centered_tau_merge if settings.consolidation_space == "centered"
                 else settings.tau_merge)
    if not (0 <= threshold <= 1 and 0 <= settings.tau_adopt <= 1):
        raise ValueError("merge and adoption thresholds must be in [0, 1]")
    groups = {int(i): {int(i)} for i in np.unique(labels) if i >= 0}
    ids0, means0 = centroids(emb, labels)
    founders = dict(zip(ids0, means0))
    history = []
    for _ in range(settings.max_rounds):
        previous = labels.copy()
        merged = _merge(emb, labels, groups, founders, threshold)
        merges = len(groups) - len(merged)
        groups = merged
        adopted = 0
        if groups:
            ids, means = centroids(emb, labels)
            noise = np.flatnonzero(labels == -1)
            # Bound the temporary cosine matrix, including on large noisy corpora.
            for start in range(0, len(noise), 1024):
                rows = noise[start:start + 1024]
                scores = emb[rows] @ means.T
                scores[:, np.linalg.norm(means, axis=1) <= 1e-12] = -np.inf
                best = scores.argmax(axis=1)
                keep = ((scores[np.arange(len(rows)), best] >= settings.tau_adopt)
                        & (np.linalg.norm(emb[rows], axis=1) > 1e-12))
                labels[rows[keep]] = ids[best[keep]]
                adopted += int(keep.sum())
        churn = float(np.count_nonzero(labels != previous) / len(labels)) if len(labels) else 0.0
        history.append({"n_clusters": len(groups), "merges": merges,
                        "adopted": adopted, "churn": churn})
        if merges == 0 and churn < settings.churn_stop:
            break
    return RoundsResult(labels, groups, history)
