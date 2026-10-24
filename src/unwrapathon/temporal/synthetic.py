"""Fixed, seeded daily-review benchmark; no detector-dependent generation."""

import logging
from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from unwrapathon.config import SEED
from unwrapathon.temporal.profile import GateProfile


@dataclass(frozen=True)
class Event:
    """One injection; onset is first true >=2x-base bucket, end is exclusive."""

    theme: int
    kind: Literal["step", "ramp", "blip"]
    onset: int
    end: int


@dataclass(frozen=True)
class SyntheticSet:
    """n/labels/base/rate: (K,T); N: (T,); rates are shares, not counts."""

    n: NDArray[np.int64]
    N: NDArray[np.int64]
    labels: NDArray[np.bool_]
    events: tuple[Event, ...]
    base: NDArray[np.float64]
    rate: NDArray[np.float64]
    seed: int
    cap_themes: int = 0
    cap_max_scale: float = 1.0


def persistent_labels(rate: NDArray, base: NDArray) -> NDArray[np.bool_]:
    """Label EVERY bucket in a true >=2x-base run of length >=2, including onset."""
    # A zero-rate theme is never a spike (0 >= 2*0 would label it everywhere).
    high = (np.asarray(rate) >= 2 * np.asarray(base)) & (np.asarray(rate) > 0)
    adjacent = np.zeros_like(high)
    adjacent[:, 1:] |= high[:, :-1]
    adjacent[:, :-1] |= high[:, 1:]
    return high & adjacent


def make_series(
    K: int = 50, T: int = 120, seed: int = SEED, *, profile: GateProfile | None = None,
    inject_events: bool = True,
) -> SyntheticSet:
    """Generate counts without clipping noise or consulting any detector.

    Defaults are daily buckets, not the real-data weekly-bucket decision.
    Every theme has at most one injection; controls have none. Ramp onset is
    the first >=2x bucket, NOT the earlier start of its gradual increase.
    Independent Poisson theme counts need not sum exactly to observed N.
    A profile overrides K/T, traffic and initial shares, and uses NB2 counts;
    v2 uses empirical ranks and caps individual theme rates, not overlapping
    total membership. v1 profiles retain the historical total cap. No-profile
    RNG calls and arithmetic are deliberately unchanged for byte reproducibility.
    """
    if profile is not None:
        K, T = profile.K, profile.T
    if not inject_events and (profile is None or profile.version != 2):
        raise ValueError("profile-only round trips require a v2 profile")
    if K < 4 or T < 16:
        raise ValueError("synthetic benchmark needs K >= 4 and T >= 16")
    rng = np.random.default_rng(seed)
    # [assumed] 590/day, weekly +/-35% cycle plus +/-10% daily jitter.
    amplitude, volume, jitter = (0.35, 590, 0.1) if profile is None else (
        profile.weekly_amplitude, profile.N_median, profile.jitter)
    traffic = 1 + amplitude * np.sin(2 * np.pi * np.arange(T) / 7)
    N = np.rint(volume * (traffic + rng.uniform(-jitter, jitter, T))).astype(np.int64)
    if profile is not None:
        N = np.maximum(N, 1)
    # [assumed] Zipf exponent 1.15, lognormal jitter .2, initial share budget .5;
    # one mid-series background shift in [.8,1.2] gives piecewise-constant bases.
    weights = np.arange(1, K + 1, dtype=float) ** -(1.15 if profile is None else profile.zipf_exponent)
    if profile is not None and profile.version == 2:
        weights = np.array(profile.rank_shares)
    if profile is None:
        weights *= rng.lognormal(0, 0.2, K)
    rng.shuffle(weights)
    coverage = 0.5 if profile is None else profile.coverage
    base = np.repeat((coverage * weights / weights.sum())[:, None], T, axis=1)
    base[:, T // 2:] *= rng.uniform(0.8, 1.2, (K, 1))
    multiplier = np.ones((K, T))
    events = []
    # [assumed] Balanced step/ramp/blip/control allocation, amplitudes U[2,6),
    # start in middle half, duration 8..20 days (shortened for small unit tests),
    # ramp rise 4..8 days followed by a plateau; all fixed before held-out use.
    kinds = rng.permutation(np.arange(K) % 4)
    if not inject_events:
        kinds[:] = 3
    for theme, kind in enumerate(kinds):
        if kind == 3:
            continue
        start = int(rng.integers(T // 4, 3 * T // 4))
        duration = int(rng.integers(min(8, T // 4), min(20, T // 3) + 1))
        end = min(start + duration, T - 1)
        amplitude = rng.uniform(2, 6)
        name = ("step", "ramp", "blip")[kind]
        if name == "blip":
            end = start + 1
        multiplier[theme, start:end] = amplitude
        if name == "ramp":
            rise = min(int(rng.integers(4, 9)), end - start - 1)
            multiplier[theme, start:start + rise] = np.linspace(1, amplitude, rise + 1)[1:]
        onset = start + int(np.flatnonzero(multiplier[theme, start:end] >= 2)[0])
        events.append(Event(theme, name, onset, end))
    rate = base * multiplier
    # [assumed] Uniformly rescale base AND rate only if peak total exceeds .95;
    # preserves all multipliers and leaves background/unassigned review mass.
    if profile is not None and profile.version == 2:
        scale = np.maximum(1.0, rate.max(axis=1, keepdims=True) / .95)
    else:
        scale = max(1.0, float(rate.sum(axis=0).max()) / 0.95)
    capped = int(np.count_nonzero(np.asarray(scale) > 1))
    if capped and profile is not None:
        logging.getLogger(__name__).warning(
            "peak-share cap seed=%s profile_version=%s affected=%s max_scale=%.6f",
            seed, profile.version, capped, float(np.max(scale)))
    base /= scale
    rate /= scale
    if profile is None or profile.dispersion == 0:
        n = rng.poisson(rate * N).astype(np.int64)
    else:
        size = 1 / profile.dispersion
        n = rng.negative_binomial(size, size / (size + rate * N)).astype(np.int64)
    return SyntheticSet(n, N, persistent_labels(rate, base), tuple(events), base, rate, seed,
                        capped, float(np.max(scale)))
