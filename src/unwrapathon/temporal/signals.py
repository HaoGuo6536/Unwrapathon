"""Shared temporal scores and flags, vectorised over (K,T) arrays."""

import numpy as np
from numpy.typing import ArrayLike, NDArray

from unwrapathon.config import Settings


def matrix(value: ArrayLike) -> NDArray[np.float64]:
    """Validate a finite nonempty (K,T) numeric matrix."""
    result = np.asarray(value, dtype=float)
    if result.ndim != 2 or 0 in result.shape or not np.isfinite(result).all():
        raise ValueError("expected a finite nonempty (K,T) matrix")
    return result


def emerging_score(x: ArrayLike, s: ArrayLike, eps: float = 1e-3) -> NDArray:
    """(x_t-s_previous)/(s_previous+eps); s_-1=x_0, hence e_0=0."""
    x, s = matrix(x), matrix(s)
    if x.shape != s.shape or np.any(x < 0) or np.any(s < 0) or not 0 < eps < np.inf:
        raise ValueError("matching nonnegative x/s and positive finite eps required")
    previous = np.concatenate((x[:, :1], s[:, :-1]), axis=1)
    return (x - previous) / (previous + eps)


def emerging_flags(e: ArrayLike, n: ArrayLike, settings: Settings | None = None) -> NDArray:
    """True only after persist consecutive qualifying buckets, including current.

    Gate/EMA pass e; the z-score baseline passes z. Both score and n must pass
    at EACH bucket; insufficient history never qualifies. Defaults: e>=1, n>=5,
    persist=2. Settings overrides use the same rule for every method.
    """
    settings = settings if settings is not None else Settings()
    e, n = matrix(e), matrix(n)
    persist = settings.emerging_persist
    if e.shape != n.shape or np.any(n < 0) or persist < 1:
        raise ValueError("matching e/n, nonnegative counts, positive persistence required")
    return persist_flags((e >= settings.emerging_threshold) & (n >= settings.emerging_min_n), persist)


def persist_flags(qualified: NDArray[np.bool_], persist: int) -> NDArray[np.bool_]:
    """True where the current and previous persist-1 buckets all qualify."""
    flags = qualified.copy()
    for lag in range(1, min(persist, qualified.shape[1])):
        flags[:, lag:] &= qualified[:, :-lag]
    flags[:, :persist - 1] = False
    return flags


def fading_flags(s: ArrayLike, settings: Settings | None = None) -> NDArray:
    """Strictly below fading_frac times the inclusive historical maximum."""
    settings = settings if settings is not None else Settings()
    s = matrix(s)
    if np.any(s < 0):
        raise ValueError("states must be nonnegative")
    return s < settings.fading_frac * np.maximum.accumulate(s, axis=1)


def display_multiple(e: ArrayLike) -> NDArray:
    """Return e+1 = (x+eps)/(s_previous+eps), NOT exactly x/s when eps>0."""
    return matrix(e) + 1
