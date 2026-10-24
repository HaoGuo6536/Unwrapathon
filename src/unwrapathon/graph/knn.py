"""Exact chunked cosine kNN with optional mutual-edge pruning."""

import numpy as np
from scipy.sparse import csr_matrix


def knn_graph(
    emb: np.ndarray, k: int = 15, min_sim: float = 0.5,
    mutual: bool = False, chunk: int = 1024,
) -> csr_matrix:
    """Build a symmetric cosine graph, normalising even rounded source rows."""
    vectors = np.asarray(emb, dtype=np.float32)
    if vectors.ndim != 2 or not np.isfinite(vectors).all():
        raise ValueError("emb must be a finite two-dimensional array")
    if k < 0 or chunk <= 0:
        raise ValueError("k must be non-negative and chunk must be positive")
    if not np.isfinite(min_sim) or not -1 <= min_sim <= 1:
        raise ValueError("min_sim must be a cosine in [-1, 1]")
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    vectors = np.divide(vectors, norms, out=np.zeros_like(vectors), where=norms > 0)
    n = len(vectors)
    count = min(k, max(0, n - 1))
    if count == 0:
        return csr_matrix((n, n), dtype=np.float32)
    rows, cols, weights = [], [], []
    for start in range(0, n, chunk):
        similarities = vectors[start:start + chunk] @ vectors.T
        for offset, scores in enumerate(similarities):
            row = start + offset
            scores[row] = -np.inf
            candidates = np.argpartition(scores, n - count)[n - count:]
            # Resolve cutoff ties by row id, not argpartition's unspecified order.
            cutoff = scores[candidates].min()
            better = np.flatnonzero(scores > cutoff)
            tied = np.flatnonzero(scores == cutoff)[:count - len(better)]
            neighbours = np.concatenate((better, tied))
            neighbours = neighbours[scores[neighbours] >= min_sim]
            rows.extend([row] * len(neighbours))
            cols.extend(neighbours.tolist())
            weights.extend(scores[neighbours].tolist())
    graph = csr_matrix((weights, (rows, cols)), shape=(n, n), dtype=np.float32)
    graph = graph.minimum(graph.T) if mutual else graph.maximum(graph.T)
    graph.setdiag(0)
    graph.eliminate_zeros()
    graph.sort_indices()
    return graph.tocsr()
