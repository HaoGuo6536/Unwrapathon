"""Causal gated EMA. All series arrays are (K,T); total traffic N is (T,)."""

from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.special import expit

from unwrapathon.config import Settings
from unwrapathon.temporal.signals import emerging_score, matrix

# Idea borrowed from UT-DOM src/memory/fgdn/fgdn_config.py:137 (decay_bias_init = 2.0) and fgdn_core.py:181–196 (retention-biased sigmoid decay).


@dataclass(frozen=True)
class HeadParams:
    """Logistic head on standardised [x, previous s, e, log1p(N), gap]."""

    v: tuple[float, ...] = (0.0,) * 5
    c: float = 0.0
    mu: tuple[float, ...] = (0.0,) * 5
    sigma: tuple[float, ...] = (1.0,) * 5

    def __post_init__(self) -> None:
        for name in ("v", "mu", "sigma"):
            values = np.asarray(getattr(self, name), dtype=float)
            if values.shape != (5,) or not np.isfinite(values).all():
                raise ValueError(f"head {name} must contain five finite values")
            object.__setattr__(self, name, tuple(float(v) for v in values))
        if min(self.sigma) <= 0 or not np.isfinite(self.c):
            raise ValueError("head sigma must be positive and c finite")
        object.__setattr__(self, "c", float(self.c))

    def to_dict(self) -> dict[str, Any]:
        return {"v": list(self.v), "c": self.c, "mu": list(self.mu), "sigma": list(self.sigma)}

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "HeadParams":
        return cls(value["v"], value["c"], value["mu"], value["sigma"])


@dataclass(frozen=True)
class GateParams:
    """Five weights in [x, previous s, x-previous s, log1p(N), gap] order.

    The gate uses (f-mu)/sigma; defaults leave features unscaled. JSON methods
    allow loading a complete trainer artifact, ignoring its provenance fields.
    """

    w: tuple[float, ...] = (0.0,) * 5
    b: float = 2.0
    mu: tuple[float, ...] = (0.0,) * 5
    sigma: tuple[float, ...] = (1.0,) * 5
    head: HeadParams | None = None

    def __post_init__(self) -> None:
        for name in ("w", "mu", "sigma"):
            values = np.asarray(getattr(self, name), dtype=float)
            if values.shape != (5,) or not np.isfinite(values).all():
                raise ValueError(f"{name} must contain five finite values")
            object.__setattr__(self, name, tuple(float(v) for v in values))
        if min(self.sigma) <= 0 or not np.isfinite(self.b):
            raise ValueError("sigma must be positive and b finite")
        object.__setattr__(self, "b", float(self.b))
        if self.head is not None and not isinstance(self.head, HeadParams):
            raise ValueError("head must be HeadParams or None")

    def to_dict(self) -> dict[str, Any]:
        result = {"w": list(self.w), "b": self.b, "mu": list(self.mu), "sigma": list(self.sigma)}
        if self.head is not None:
            result.update(head=self.head.to_dict(), detector="gate+head")
        return result

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "GateParams":
        if ("mu" in value) != ("sigma" in value):
            raise ValueError("mu and sigma must be supplied together")
        head = value.get("head")
        if value.get("detector") in {"gate+head", "EMA+head"} and head is None:
            raise ValueError("learned detector artifact requires a head")
        return cls(value["w"], value["b"], value.get("mu", (0.0,) * 5),
                   value.get("sigma", (1.0,) * 5),
                   HeadParams.from_dict(head) if head is not None else None)


@dataclass(frozen=True)
class TemporalSeries:
    """Observed share x, updated state s, retention a, pre-update score e: (K,T)."""

    x: NDArray[np.float64]
    s: NDArray[np.float64]
    a: NDArray[np.float64]
    e: NDArray[np.float64]


def shares(n: ArrayLike, N: ArrayLike) -> NDArray:
    """n: (K,T), N: (T,); N=0 produces x=0, never NaN/inf."""
    n, N = matrix(n), np.asarray(N, dtype=float)
    if N.shape != (n.shape[1],) or not np.isfinite(N).all() or np.any(N < 0) or np.any(n < 0):
        raise ValueError("nonnegative counts and finite nonnegative N of shape (T,) required")
    return np.divide(n, N, out=np.zeros_like(n), where=N > 0)


def gaps(n: ArrayLike) -> NDArray:
    """Buckets since last nonzero BEFORE t, shape (K,T).

    [assumed] No prior observation means gap=t (zero at t=0); a nonzero at
    t-1 means gap=1. Current n cannot reset its own gap feature.
    """
    n = matrix(n)
    last = np.full(n.shape[0], -1)
    result = np.empty_like(n)
    for t in range(n.shape[1]):
        result[:, t] = np.where(last < 0, t, t - last)
        last = np.where(n[:, t] > 0, t, last)
    return result


def run_gate(
    n: ArrayLike, N: ArrayLike, params: GateParams | None = None,
    settings: Settings | None = None,
) -> TemporalSeries:
    """Loop over time only; vectorised across themes with s_-1=x_0.

    [assumed] Scaling is fixed, fitted on a training-only initial-EMA rollout;
    never recomputed during optimisation or inference. Zero w remains EXACTLY
    the EMA alpha=1-sigmoid(b), regardless of mu/sigma. Linear dependence of
    x, previous s and their difference makes individual weights non-identifiable.
    """
    settings = settings if settings is not None else Settings()
    params = params if params is not None else GateParams(b=settings.gate_bias_init)
    x = shares(n, N)
    gap = gaps(n)
    # Algebraically equivalent to w @ ((f-mu)/sigma) + b, avoiding (K,5)
    # temporary matrices at every recurrent step.
    w = np.asarray(params.w) / params.sigma
    bias = params.b - np.dot(w, params.mu)
    external = w[3] * np.log1p(np.asarray(N)) + w[4] * gap + bias
    s, a = np.empty_like(x), np.empty_like(x)
    previous = x[:, 0]
    for t in range(x.shape[1]):
        a[:, t] = expit((w[0] + w[2]) * x[:, t] + (w[1] - w[2]) * previous + external[:, t])
        s[:, t] = a[:, t] * previous + (1 - a[:, t]) * x[:, t]
        previous = s[:, t]
    return TemporalSeries(x, s, a, emerging_score(x, s, settings.eps))


def fit_scaling(n: ArrayLike, N: ArrayLike, settings: Settings | None = None) -> GateParams:
    """Training-only population mean/std of (K,T,5) initial-EMA features."""
    settings = settings if settings is not None else Settings()
    initial = run_gate(n, N, settings=settings)
    previous = np.concatenate((initial.x[:, :1], initial.s[:, :-1]), axis=1)
    features = np.stack((initial.x, previous, initial.x - previous,
                         np.broadcast_to(np.log1p(N), initial.x.shape), gaps(n)), axis=-1)
    mu, sigma = features.mean(axis=(0, 1)), features.std(axis=(0, 1))
    # [assumed] Constant columns use unit scale, not division by (near) zero.
    sigma = np.where(sigma > 1e-12, sigma, 1.0)
    return GateParams(b=settings.gate_bias_init, mu=mu, sigma=sigma)
