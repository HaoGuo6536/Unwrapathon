"""EMA and causal trailing-window z-score; use signals for shared flag rules."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

from unwrapathon.config import Settings
from unwrapathon.temporal.gate import TemporalSeries, shares
from unwrapathon.temporal.signals import emerging_score


def run_ema(
    n: ArrayLike, N: ArrayLike, settings: Settings | None = None, *, alpha: float | None = None,
) -> TemporalSeries:
    """Independent reference recurrence with s_-1=x_0; every output is (K,T)."""
    settings = settings if settings is not None else Settings()
    alpha = settings.ema_alpha if alpha is None else alpha
    if not 0 <= alpha <= 1:
        raise ValueError("alpha must be in [0,1]")
    x = shares(n, N)
    s = np.empty_like(x)
    previous = x[:, 0]
    for t in range(x.shape[1]):
        s[:, t] = (1 - alpha) * previous + alpha * x[:, t]
        previous = s[:, t]
    return TemporalSeries(x, s, np.full_like(x, 1 - alpha), emerging_score(x, s, settings.eps))


@dataclass(frozen=True)
class ZScoreSeries:
    """(K,T) shares, inclusive rolling state s (for Fading), and causal score z.

    z is deliberately NOT named e: it is not the relative emerging score and
    must not be displayed as e+1. Pass z to the shared emerging_flags function.
    """

    x: NDArray[np.float64]
    s: NDArray[np.float64]
    z: NDArray[np.float64]


def run_zscore(
    n: ArrayLike, N: ArrayLike, settings: Settings | None = None, *, window: int = 7,
) -> ZScoreSeries:
    """z_t uses only x[max(0,t-window):t], never current/future observations.

    [assumed] Window 7, population std (ddof=0), truncated warm-up, z_0=0.
    The inclusive rolling mean s supplies the same Fading rule as other methods.
    """
    settings = settings if settings is not None else Settings()
    if window < 1:
        raise ValueError("window must be positive")
    x = shares(n, N)
    s, z = np.empty_like(x), np.zeros_like(x)
    for t in range(x.shape[1]):
        s[:, t] = x[:, max(0, t - window + 1):t + 1].mean(axis=1)
        if t:
            history = x[:, max(0, t - window):t]
            z[:, t] = (x[:, t] - history.mean(axis=1)) / (history.std(axis=1) + settings.eps)
    return ZScoreSeries(x, s, z)
