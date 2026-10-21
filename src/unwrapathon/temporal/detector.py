"""S6.4 learned head, distinct from the literal S6.2 emerging rule."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.special import expit

from unwrapathon.config import Settings
from unwrapathon.temporal.gate import (
    GateParams,
    HeadParams,
    TemporalSeries,
    gaps,
    run_gate,
)
from unwrapathon.temporal.signals import (
    emerging_flags,
    fading_flags,
    matrix,
    persist_flags,
)

HEAD_THRESHOLD = 0.5  # Fixed by the experiment, never fitted or loaded from JSON.


@dataclass(frozen=True)
class DetectorOutput(TemporalSeries):
    """All arrays (K,T); p is NaN when no probabilistic head exists."""

    p: NDArray[np.float64]
    emerging: NDArray[np.bool_]
    fading: NDArray[np.bool_]


def head_features(series: TemporalSeries, n: ArrayLike, N: ArrayLike) -> NDArray:
    """Unscaled [x_t, s_(t-1), e_t, log1p(N_t), gap_t], shape (K,T,5)."""
    previous = np.concatenate((series.x[:, :1], series.s[:, :-1]), axis=1)
    return np.stack((series.x, previous, series.e,
                     np.broadcast_to(np.log1p(N), series.x.shape), gaps(n)), axis=-1)


def head_logits(features: NDArray, head: HeadParams) -> NDArray:
    return np.sum((features - head.mu) / head.sigma * head.v, axis=-1) + head.c


def head_flags(p: ArrayLike, n: ArrayLike, settings: Settings | None = None) -> NDArray:
    """Fixed p>=0.5 replaces ONLY the score test; count/persistence stay S6.2."""
    settings = settings if settings is not None else Settings()
    p, n = matrix(p), matrix(n)
    persist = settings.emerging_persist
    if p.shape != n.shape or np.any(n < 0) or np.any((p < 0) | (p > 1)) or persist < 1:
        raise ValueError("matching probabilities/counts and positive persistence required")
    return persist_flags((p >= HEAD_THRESHOLD) & (n >= settings.emerging_min_n), persist)


def detect(
    n: ArrayLike, N: ArrayLike, params: GateParams | None = None,
    settings: Settings | None = None,
) -> DetectorOutput:
    """Causal real-data entry point; never fits scaling or reads future buckets."""
    settings = settings if settings is not None else Settings()
    params = params if params is not None else GateParams(b=settings.gate_bias_init)
    series = run_gate(n, N, params, settings)
    if params.head is None:
        # [assumed] NaN explicitly denotes no probability model, not confidence 0.
        p = np.full_like(series.x, np.nan)
        emerging = emerging_flags(series.e, n, settings)
    else:
        p = expit(head_logits(head_features(series, n, N), params.head))
        emerging = head_flags(p, n, settings)
    return DetectorOutput(series.x, series.s, series.a, series.e, p, emerging,
                          fading_flags(series.s, settings))
