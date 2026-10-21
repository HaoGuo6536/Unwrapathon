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

HEAD_THRESHOLD = 0.5  # Legacy default; v2 stores its validation-selected threshold.
SCALE_FREE_NAMES = ["log_ratio", "log_share", "log1p_n", "gap", "reserved_zero"]


@dataclass(frozen=True)
class DetectorParams(GateParams):
    """Versioned extension without changing the legacy gate artifact contract."""

    feature_version: int = 3
    probability_threshold: float = HEAD_THRESHOLD
    feature_eps: float = 1e-3

    def __post_init__(self) -> None:
        super().__post_init__()
        if (self.feature_version not in (2, 3) or not 0 < self.probability_threshold < 1
                or not np.isfinite(self.feature_eps) or self.feature_eps <= 0):
            raise ValueError("unsupported features or invalid threshold/epsilon")

    def to_dict(self) -> dict:
        return {**super().to_dict(), "feature_version": self.feature_version,
                "probability_threshold": self.probability_threshold,
                "feature_eps": self.feature_eps}


def load_detector_params(payload: dict) -> GateParams:
    version = payload.get("feature_version", 1)
    if version == 1:
        return GateParams.from_dict(payload)
    if version not in (2, 3):
        raise ValueError(f"unsupported feature_version: {version}")
    legacy = GateParams.from_dict(payload)
    return DetectorParams(legacy.w, legacy.b, legacy.mu, legacy.sigma, legacy.head,
                          version, payload["probability_threshold"], payload["feature_eps"])


def features_for_params(series: TemporalSeries, n: ArrayLike, N: ArrayLike,
                        params: GateParams) -> NDArray:
    """Version dispatch; head_features retains its original signature AND values."""
    if not isinstance(params, DetectorParams):
        return head_features(series, n, N)
    previous = np.concatenate((series.x[:, :1], series.s[:, :-1]), axis=1)
    log_share = np.log(series.x + params.feature_eps)
    ratio = log_share - np.log(previous + params.feature_eps)
    lag = (np.concatenate((np.zeros_like(ratio[:, :1]), ratio[:, :-1]), axis=1)
           if params.feature_version == 2 else np.zeros_like(ratio))
    return np.stack((ratio, log_share, np.log1p(n), gaps(n), lag), axis=-1)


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


def head_flags(p: ArrayLike, n: ArrayLike, settings: Settings | None = None,
               *, threshold: float = HEAD_THRESHOLD) -> NDArray:
    """Probability replaces ONLY the score test; count/persistence stay S6.2."""
    settings = settings if settings is not None else Settings()
    p, n = matrix(p), matrix(n)
    persist = settings.emerging_persist
    if (p.shape != n.shape or np.any(n < 0) or not np.isfinite(p).all()
            or np.any((p < 0) | (p > 1)) or persist < 1 or not 0 < threshold < 1):
        raise ValueError("matching probabilities/counts and positive persistence required")
    return persist_flags((p >= threshold) & (n >= settings.emerging_min_n), persist)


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
        p = expit(head_logits(features_for_params(series, n, N, params), params.head))
        emerging = head_flags(p, n, settings,
                              threshold=getattr(params, "probability_threshold", HEAD_THRESHOLD))
    return DetectorOutput(series.x, series.s, series.a, series.e, p, emerging,
                          fading_flags(series.s, settings))
