"""Seeded UMAP/HDBSCAN and sampled-HDBSCAN graph propagation."""

from math import ceil

import numpy as np
from scipy.sparse import csr_matrix

from unwrapathon.config import SEED, Settings
from unwrapathon.log import get_logger, log_fallback
from unwrapathon.themes.rounds import unit_embeddings


def min_cluster_size(n: int, settings: Settings) -> int:
    return max(settings.min_cluster_floor, ceil(settings.min_cluster_frac * n))


def _hdbscan(emb: np.ndarray, settings: Settings, meta: dict) -> np.ndarray:
    size = min_cluster_size(len(emb), settings)
    try:
        from hdbscan import HDBSCAN
        kwargs = {"core_dist_n_jobs": 1}
        meta["hdbscan_impl"] = "hdbscan"
    except ImportError:
        from sklearn.cluster import HDBSCAN
        kwargs = {"n_jobs": 1}
        meta["hdbscan_impl"] = "sklearn"
        log_fallback(get_logger(__name__), "HDBSCAN", "using sklearn.cluster.HDBSCAN")
    if len(emb) < max(size, settings.min_samples + 1):
        return np.full(len(emb), -1, dtype=np.int64)
    return HDBSCAN(min_cluster_size=size, min_samples=settings.min_samples,
                   metric="euclidean", **kwargs).fit_predict(emb).astype(np.int64)


def round0(
    emb: np.ndarray, settings: Settings, csr: csr_matrix | None = None,
    *, meta: dict | None = None,
) -> np.ndarray:
    """Return labels; an optional caller-owned dict records the actual backend.

    [assumed] n_jobs=1 explicitly, including numba's neighbor search, prioritizes
    repeatability over parallel UMAP. Tiny inputs below HDBSCAN's floor are noise;
    otherwise clamp spectral dimensions/neighbors only when required by n.
    """
    emb = unit_embeddings(emb)
    meta = {} if meta is None else meta
    try:
        import umap
    except ImportError:
        if csr is None:
            raise ValueError("UMAP unavailable: label propagation requires knn.npz") from None
        return round0_labelprop(emb, csr, settings, meta=meta)
    meta.update(round0_path="umap_hdbscan", min_cluster_size=min_cluster_size(len(emb), settings))
    if len(emb) < max(min_cluster_size(len(emb), settings), settings.min_samples + 1):
        return _hdbscan(emb, settings, meta)
    from numba import get_num_threads, set_num_threads

    threads = get_num_threads()
    try:
        set_num_threads(1)
        reduced = umap.UMAP(
            n_components=min(settings.umap_n_components, len(emb) - 2),
            n_neighbors=min(settings.umap_n_neighbors, len(emb) - 1),
            metric=settings.umap_metric, random_state=SEED, n_jobs=1,
        ).fit_transform(emb)
    finally:
        set_num_threads(threads)
    return _hdbscan(reduced, settings, meta)


def round0_labelprop(
    emb: np.ndarray, csr: csr_matrix, settings: Settings, *, meta: dict | None = None,
) -> np.ndarray:
    """Frozen seeds; synchronous weighted votes fill noise for at most 20 steps.

    [assumed] Fit HDBSCAN directly in the unit-sphere sample's Euclidean space,
    using the sample-sized cluster floor. No UMAP dependency on this fallback.
    Label ties go to the smallest id; adopted labels become fixed on the next step.
    """
    emb = unit_embeddings(emb)
    graph = csr_matrix(csr, dtype=np.float64)
    if graph.shape != (len(emb), len(emb)) or not np.isfinite(graph.data).all():
        raise ValueError("graph must be finite and row-aligned with embeddings")
    if np.any(graph.data < 0):
        raise ValueError("label propagation requires nonnegative edge weights")
    if not 0 < settings.labelprop_sample_frac <= 1:
        raise ValueError("labelprop_sample_frac must be in (0, 1]")
    meta = {} if meta is None else meta
    log_fallback(get_logger(__name__), "round0 label propagation", "seeded HDBSCAN sample")
    sample = np.sort(np.random.default_rng(SEED).choice(
        len(emb), size=ceil(len(emb) * settings.labelprop_sample_frac), replace=False,
    ))
    meta.update(round0_path="labelprop", min_cluster_size=min_cluster_size(len(emb), settings),
                sample_min_cluster_size=min_cluster_size(len(sample), settings))
    labels = np.full(len(emb), -1, dtype=np.int64)
    labels[sample] = _hdbscan(emb[sample], settings, meta)
    ids = np.unique(labels[labels >= 0])
    if not len(ids):
        return labels
    for _ in range(20):
        known = np.flatnonzero(labels >= 0)
        membership = csr_matrix((np.ones(len(known)), (known, np.searchsorted(ids, labels[known]))),
                                shape=(len(emb), len(ids)))
        votes = (graph @ membership).tocsr()
        updated = labels.copy()
        for row in np.flatnonzero(labels == -1):
            start, stop = votes.indptr[row:row + 2]
            scores = votes.data[start:stop]
            if len(scores) and scores.max() > 0:
                candidates = votes.indices[start:stop][scores == scores.max()]
                updated[row] = ids[candidates.min()]
        if np.array_equal(updated, labels):
            break
        labels = updated
    return labels
