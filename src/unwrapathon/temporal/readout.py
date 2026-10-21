"""S6.3 ranking and deterministic Emerging ordering over supplied themes."""

import numpy as np
from numpy.typing import ArrayLike, NDArray

from unwrapathon.config import Settings


def rank_scores(s_T: ArrayLike, e_T: ArrayLike, settings: Settings) -> NDArray[np.float64]:
    """Stable softmax; callers supply top-level themes only."""
    s, e = np.asarray(s_T, dtype=float), np.asarray(e_T, dtype=float)
    if s.ndim != 1 or s.shape != e.shape:
        raise ValueError("s_T and e_T must be matching vectors")
    if not np.isfinite(s).all() or not np.isfinite(e).all() or np.any(s < 0):
        raise ValueError("finite scores and nonnegative state required")
    if not s.size:
        return np.empty(0, dtype=float)
    logits = np.log1p(s) + settings.readout_lambda * np.maximum(0, e)
    weights = np.exp(logits - logits.max())
    return weights / weights.sum()


def emerging_list(theme_ids: list[str], emerging_T: ArrayLike, e_T: ArrayLike) -> list[str]:
    """Flagged IDs by descending emerging score, ties by ID."""
    flags, scores = np.asarray(emerging_T, dtype=bool), np.asarray(e_T, dtype=float)
    if flags.shape != (len(theme_ids),) or scores.shape != flags.shape:
        raise ValueError("IDs, flags and scores must have matching lengths")
    return sorted((theme_id for theme_id, flag in zip(theme_ids, flags, strict=True) if flag),
                  key=lambda theme_id: (-scores[theme_ids.index(theme_id)], theme_id))
