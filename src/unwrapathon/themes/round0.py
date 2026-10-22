"""Seeded UMAP/HDBSCAN and sampled-HDBSCAN graph propagation."""

from math import ceil

import numpy as np
from scipy.sparse import csr_matrix

from unwrapathon.config import SEED, Settings
from unwrapathon.log import get_logger, log_fallback
from unwrapathon.themes.rounds import unit_embeddings


def min_cluster_size(n: int, settings: Settings) -> int:
    return max(settings.min_cluster_floor, ceil(settings.min_cluster_frac * n))


def _rescue_over_cap(clusterer, labels: np.ndarray, cap: int, meta: dict) -> np.ndarray:
    """Keep bottom-most over-cap nodes without selected/rescued descendants (R6).

    With hdbscan 0.8.44 EOM an under-cap leaf is always covered by a selection, so the
    rescued nodes are exactly the over-cap leaves; a rescued cluster has no upper size
    bound (E9's collapse guard is the backstop). ``_select_clusters`` is the library's
    private plotting helper, derived from the fitted labels: it may name a descendant
    of a selected node, which still blocks every node that could be rescued.
    """
    condensed = clusterer.condensed_tree_
    tree = condensed.to_numpy()
    root = int(tree["parent"].min())
    children, points, parents, sizes = {}, {}, {}, {}
    for row in tree:
        parent, child = int(row["parent"]), int(row["child"])
        if row["child_size"] > 1:
            children.setdefault(parent, []).append(child)
            parents[child] = parent
            sizes[child] = int(row["child_size"])
        else:
            points.setdefault(parent, []).append(child)
    # Reverse a parent-before-child walk, without relying on library node numbering.
    order, depth, pending = [], {root: 0}, [root]
    while pending:
        node = pending.pop()
        order.append(node)
        for child in children.get(node, []):
            depth[child] = depth[node] + 1
            pending.append(child)
    selection = getattr(condensed, "_select_clusters", None)
    if callable(selection):
        selected = set(selection())
        meta["cap_selection_source"] = "condensed_tree._select_clusters"
    else:
        # The selected node is the LCA of its labelled points' tree parents.
        # Unlike a minimum-id shortcut this also handles renumbered/deep trees.
        by_label = {}
        for node, members in points.items():
            for label in np.unique(labels[members]):
                if label < 0:
                    continue
                left, right = by_label.get(label, node), node
                while left != right:
                    if depth[left] >= depth[right]:
                        left = parents[left]
                    else:
                        right = parents[right]
                by_label[label] = left
        selected = set(by_label.values())
        meta["cap_selection_source"] = "labels_tree_lca"
    occupied, rescued = {}, []
    for node in reversed(order):
        blocked = node in selected or any(occupied[c] for c in children.get(node, []))
        rescue = node != root and sizes[node] > cap and not blocked
        occupied[node] = blocked or rescue
        if rescue:
            rescued.append(node)
    next_label = int(labels.max()) + 1
    for node in sorted(rescued):
        members, pending = [], [node]
        while pending:
            descendant = pending.pop()
            members.extend(points.get(descendant, []))
            pending.extend(children.get(descendant, []))
        # Raise, not assert: python -O must not let a broken invariant relabel clusters.
        if len(members) != sizes[node]:
            raise RuntimeError("cap rescue member count differs from the condensed tree")
        if not np.all(labels[members] == -1):
            raise RuntimeError("cap rescue must only relabel noise")
        labels[members] = next_label
        next_label += 1
        meta["cap_rescued"].append(len(members))
    return labels


def _hdbscan(emb: np.ndarray, settings: Settings, meta: dict, *,
             max_cluster_share: float | None = None) -> np.ndarray:
    size = min_cluster_size(len(emb), settings)
    if max_cluster_share is not None and not 0 < max_cluster_share <= 1:
        raise ValueError("round0_max_cluster_share must be in (0, 1] or None")
    cap = max(1, int(len(emb) * max_cluster_share)) if max_cluster_share is not None else None
    if cap is not None and cap < size:
        # A cap below the cluster floor forbids every cluster (n < 80 at the 10%
        # default), so it cannot mitigate a collapse there. Leave it off.
        meta["max_cluster_cap_skipped"] = f"cap {cap} < min_cluster_size {size}"
        cap = None
    meta.update(max_cluster_size=cap, max_cluster_share=max_cluster_share,
                cap_guard="not_applied", cap_rescued=[])
    try:
        from hdbscan import HDBSCAN
        kwargs = {"core_dist_n_jobs": 1}
        meta["hdbscan_impl"] = "hdbscan"
    except ImportError:
        from sklearn.cluster import HDBSCAN
        kwargs = {"n_jobs": 1}
        meta["hdbscan_impl"] = "sklearn"
        log_fallback(get_logger(__name__), "HDBSCAN", "using sklearn.cluster.HDBSCAN")
        if cap is not None:
            meta["cap_guard"] = "unavailable_sklearn"
            log_fallback(get_logger(__name__), "HDBSCAN cap guard", "unavailable_sklearn")
    if len(emb) < max(size, settings.min_samples + 1):
        return np.full(len(emb), -1, dtype=np.int64)
    # hdbscan's no-cap default is 0; sklearn's is None. Omit the argument
    # when disabled to retain each backend's original semantics (EOM only).
    if cap is not None:
        kwargs["max_cluster_size"] = cap
    clusterer = HDBSCAN(min_cluster_size=size, min_samples=settings.min_samples,
                        metric="euclidean", **kwargs).fit(emb)
    labels = clusterer.labels_.astype(np.int64)
    if cap is not None and meta["hdbscan_impl"] == "hdbscan":
        meta["cap_guard"] = "rescue_unselected_over_cap_v1"
        labels = _rescue_over_cap(clusterer, labels, cap, meta)
    return labels


def exact_umap_knn(emb: np.ndarray, k: int, *, chunk: int = 1024) -> tuple:
    """S4 exact cosine neighbours before thresholding/symmetrizing, for UMAP.

    ``emb`` is already unit-normalized. Like graph.knn_graph, use chunked dot
    products and canonical row-id cutoff ties. UMAP 0.5.12 counts self among k
    neighbours (umap_.py, precomputed_knn contract); keep self first at zero.
    The persisted S4 adjacency cannot recover dropped edges or directed ranks.
    """
    n = len(emb)
    if not 1 < k < n or chunk <= 0:
        raise ValueError("exact UMAP kNN requires 1 < k < n and a positive chunk")
    indices = np.empty((n, k), dtype=np.int64)
    distances = np.empty((n, k), dtype=np.float32)
    indices[:, 0], distances[:, 0] = np.arange(n), 0
    for start in range(0, n, chunk):
        similarities = emb[start:start + chunk] @ emb.T
        for offset, scores in enumerate(similarities):
            row = start + offset
            scores[row] = -np.inf
            # S4's k non-self candidates; UMAP retains k-1 alongside self.
            candidates = np.argpartition(scores, n - k)[n - k:]
            cutoff = scores[candidates].min()
            better = np.flatnonzero(scores > cutoff)
            tied = np.flatnonzero(scores == cutoff)[:k - len(better)]
            neighbours = np.concatenate((better, tied))
            neighbours = neighbours[np.lexsort((neighbours, -scores[neighbours]))][:k - 1]
            indices[row, 1:] = neighbours
            distances[row, 1:] = np.clip(1 - scores[neighbours], 0, 2)
    return indices, distances, None


def round0(
    emb: np.ndarray, settings: Settings, csr: csr_matrix | None = None,
    *, meta: dict | None = None, precomputed_exact: bool | None = None,
) -> np.ndarray:
    """Return labels; an optional caller-owned dict records the actual backend.

    [assumed] n_jobs=1 explicitly, including numba's neighbor search, prioritizes
    repeatability over parallel UMAP. Tiny inputs below HDBSCAN's floor are noise;
    otherwise clamp spectral dimensions/neighbors only when required by n.
    """
    emb = unit_embeddings(emb)
    meta = {} if meta is None else meta
    if precomputed_exact is None:
        precomputed_exact = settings.round0_exact_knn
    try:
        import umap
    except ImportError:
        if csr is None:
            raise ValueError("UMAP unavailable: label propagation requires knn.npz") from None
        return round0_labelprop(emb, csr, settings, meta=meta)
    meta.update(round0_path="umap_hdbscan", min_cluster_size=min_cluster_size(len(emb), settings),
                umap_knn="precomputed_exact" if precomputed_exact else "internal")
    if len(emb) < max(min_cluster_size(len(emb), settings), settings.min_samples + 1):
        meta["umap_knn"] = "not_fitted"  # Too few rows: all noise, nothing fitted.
        return _hdbscan(emb, settings, meta, max_cluster_share=settings.round0_max_cluster_share)
    from numba import get_num_threads, set_num_threads

    threads = get_num_threads()
    try:
        set_num_threads(1)
        neighbours = min(settings.umap_n_neighbors, len(emb) - 1)
        kwargs = {}
        if precomputed_exact:
            if settings.umap_metric != "cosine":
                raise ValueError("precomputed exact kNN requires the cosine metric")
            kwargs["precomputed_knn"] = exact_umap_knn(emb, neighbours)
        reduced = umap.UMAP(
            n_components=min(settings.umap_n_components, len(emb) - 2),
            n_neighbors=neighbours,
            metric=settings.umap_metric, random_state=SEED, n_jobs=1, **kwargs,
        ).fit_transform(emb)
    finally:
        set_num_threads(threads)
    return _hdbscan(reduced, settings, meta,
                    max_cluster_share=settings.round0_max_cluster_share)


def round0_labelprop(
    emb: np.ndarray, csr: csr_matrix, settings: Settings, *, meta: dict | None = None,
) -> np.ndarray:
    """Frozen seeds; synchronous weighted votes fill noise for at most 20 steps.

    [assumed] Fit HDBSCAN directly in the unit-sphere sample's Euclidean space,
    using the sample-sized cluster floor. No UMAP dependency on this fallback.
    R3 caps only the measured UMAP path, not these sampled seeds: propagation
    can grow labels beyond any seed cap, and this alternative was not adopted.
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
    meta.update(round0_path="labelprop", umap_knn="not_used",
                min_cluster_size=min_cluster_size(len(emb), settings),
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
