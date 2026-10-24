"""Robust, offline daily-count profile; no detector output or labels enter the fit."""

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.stats import theilslopes


def _hash(value: dict) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True)
class GateProfile:
    """NB2 variance = mean + dispersion*mean**2; jitter is uniform half-width.

    Coverage is a summed top-level record-share budget, not unique-record or
    block coverage (multi-topic records may belong to more than one theme).
    """

    K: int
    T: int
    N_median: float
    weekly_amplitude: float
    jitter: float
    zipf_exponent: float
    coverage: float
    dispersion: float
    source_dataset: str
    source_sha256: str
    version: int = 1
    rank_shares: tuple[float, ...] = ()
    poisson_floor: float = 0.0
    poisson_floor_p95: float = 0.0
    # False when no theme was dense enough to estimate dispersion; it is then Poisson (0).
    dispersion_estimated: bool = True
    # "pooled" when daily medians left a rank at zero share (sparse data); see fit_profile.
    rank_statistic: str = "median"

    def __post_init__(self) -> None:
        values = (self.N_median, self.weekly_amplitude, self.jitter,
                  self.zipf_exponent, self.coverage, self.dispersion)
        if (self.version not in (1, 2) or not isinstance(self.K, int) or not isinstance(self.T, int)
                or self.K < 4 or self.T < 16 or not np.isfinite(values).all()
                or min(values) < 0 or self.N_median <= 0 or self.coverage <= 0
                or self.weekly_amplitude + self.jitter >= 1):
            raise ValueError("invalid daily gate profile")
        object.__setattr__(self, "rank_shares", tuple(self.rank_shares))
        if self.version == 2 and (len(self.rank_shares) != self.K
                or not np.isfinite(self.rank_shares).all() or min(self.rank_shares) < 0
                or sum(self.rank_shares) <= 0
                or not np.isfinite([self.poisson_floor, self.poisson_floor_p95]).all()
                or min(self.poisson_floor, self.poisson_floor_p95) < 0):
            raise ValueError("invalid empirical rank curve or Poisson floor")
        if not self.dispersion_estimated and (self.dispersion or self.poisson_floor
                                              or self.poisson_floor_p95):
            raise ValueError("an unestimated dispersion must be Poisson")
        if self.rank_statistic not in ("median", "pooled"):
            raise ValueError("unknown rank statistic")

    def _fields(self) -> dict:
        fields = asdict(self)
        if self.version == 1:
            for key in ("rank_shares", "poisson_floor", "poisson_floor_p95"):
                fields.pop(key)
        # Omitted at their defaults so profiles written before the fields keep their hashes.
        if self.dispersion_estimated:
            fields.pop("dispersion_estimated")
        if self.rank_statistic == "median":
            fields.pop("rank_statistic")
        return fields

    @property
    def content_hash(self) -> str:
        return _hash(self._fields())

    def to_dict(self) -> dict:
        return {**self._fields(), "content_hash": self.content_hash}

    @classmethod
    def from_dict(cls, value: dict) -> "GateProfile":
        fields = dict(value)
        expected = fields.pop("content_hash")
        result = cls(**fields)
        if result.content_hash != expected:
            raise ValueError("profile content hash mismatch")
        return result


class SparseCountsError(ValueError):
    """No theme has enough counts per bucket for a dispersion estimate."""


def _dispersion(n: np.ndarray, N: np.ndarray, full: np.ndarray) -> float:
    """Plain count-residual MoM around a leave-centre-out share median.

    Unlike MAD, ordinary variance retains heavy count tails, including high-N
    days. The median-noise correction is approximate; its floor is measured.
    """
    windows = sliding_window_view(n / N, 7, axis=1)
    valid = sliding_window_view(full, 7).all(axis=1)
    if not valid.any():
        raise ValueError("profile needs a contiguous full seven-bucket window")
    local = np.median(windows[:, valid][:, :, [0, 1, 2, 4, 5, 6]], axis=-1)
    traffic = N[3:-3][valid]
    local = local * traffic
    errors = n[:, 3:-3][:, valid] - local
    variance = errors.var(axis=1) / (1 + np.pi / 12)
    mean = np.median(local, axis=1)
    reliable = mean >= 5
    if not reliable.any():
        raise SparseCountsError("no themes have enough counts to estimate dispersion")
    alpha = (variance - mean) / np.maximum(mean ** 2, 1e-15)
    return float(np.median(np.maximum(0, alpha[reliable])))


def fit_profile(
    source: str | Path | None = None, *, n=None, N=None, coverage_days=None,
    source_dataset: str = "array", bucket_indices=None,
) -> GateProfile:
    """Fit either a read-only processed directory or explicit daily count arrays.

    [assumed] Median traffic; first weekly harmonic of weekday medians; jitter
    = 2*MAD of residual fractional traffic (uniform-noise convention). Zipf slope
    is Theil-Sen on sorted positive median shares. Coverage = median sum(n/N).
    Rank weights are median sorted shares across full days. NB2 uses ordinary
    residual variance, not MAD. Poisson floor: 32 constant-share Poisson panels
    (seeds 800..831) at the real calendar and traffic, fitted identically.
    """
    if source is not None:
        if any(v is not None for v in (n, N, coverage_days, bucket_indices)):
            raise ValueError("supply a source directory OR count arrays")
        directory = Path(source)
        temporal_bytes = (directory / "temporal.json").read_bytes()
        theme_bytes = (directory / "themes.jsonl").read_bytes()
        temporal = json.loads(temporal_bytes)
        meta = temporal["meta"]
        if meta["bucket_seconds"] != 86400:
            raise ValueError("profile requires daily buckets")
        themes = [json.loads(line) for line in theme_bytes.decode("utf-8").splitlines()
                  if line.strip()]
        top = sorted(t["theme_id"] for t in themes if t["parent_theme_id"] is None)
        n = [temporal["themes"][key]["state"]["n"] for key in top]
        N = meta["N"]
        coverage_days = np.ones(len(N))
        coverage_days[0] = meta["first_bucket_coverage_days"]
        coverage_days[-1] = meta["latest_bucket_coverage_days"]
        source_dataset = meta["dataset"]
        source_hash = _hash({"temporal.json": hashlib.sha256(temporal_bytes).hexdigest(),
                             "themes.jsonl": hashlib.sha256(theme_bytes).hexdigest()})
    else:
        source_hash = None
    n, N = np.asarray(n, dtype=float), np.asarray(N, dtype=float)
    if (n.ndim != 2 or N.shape != (n.shape[1],) or not np.isfinite(n).all()
            or not np.isfinite(N).all() or np.any(n < 0) or np.any(N <= 0)):
        raise ValueError("finite nonnegative (K,T) counts and positive (T,) traffic required")
    days = np.ones(N.size) if coverage_days is None else np.asarray(coverage_days, dtype=float)
    indices = np.arange(N.size) if bucket_indices is None else np.asarray(bucket_indices)
    if (days.shape != N.shape or indices.shape != N.shape or not np.isfinite(days).all()
            or np.any(days < 0) or np.any(days > 1)
            or not np.array_equal(indices, indices.astype(int)) or np.any(np.diff(indices) != 1)):
        raise ValueError("daily coverage and consecutive integer bucket indices required")
    if source_hash is None:
        source_hash = _hash({"n": n.tolist(), "N": N.tolist(), "days": days.tolist(),
                             "indices": indices.tolist()})
    full = days >= 0.9
    if full.sum() < 16 or n.shape[0] < 4:
        raise ValueError("profile needs >=16 full buckets and >=4 top-level themes")
    traffic, counts, times = N[full], n[:, full], indices[full]
    median = float(np.median(traffic))
    phase = times % 7
    if any(not np.any(phase == day) for day in range(7)):
        raise ValueError("full buckets must cover every weekly phase")
    cycle = np.array([np.median(traffic[phase == day]) / median - 1 for day in range(7)])
    angle = 2 * np.pi * np.arange(7) / 7
    sine, cosine = 2 / 7 * np.dot(cycle, np.sin(angle)), 2 / 7 * np.dot(cycle, np.cos(angle))
    residual = traffic / median - (sine * np.sin(angle[phase]) + cosine * np.cos(angle[phase]))
    jitter = 2 * float(np.median(np.abs(residual - np.median(residual))))
    shares = counts / traffic
    med_shares = np.sort(np.median(shares, axis=1))[::-1]
    positive = med_shares[med_shares > 0]
    if positive.size < 2:
        raise ValueError("at least two themes need positive median share")
    exponent = max(0.0, -float(theilslopes(np.log(positive), np.log(np.arange(1, len(positive) + 1)))[0]))
    curve = np.median(np.sort(shares, axis=0)[::-1], axis=1)
    rank_statistic = "median"
    if np.any(curve == 0):
        # PLAN-016: at ~14 records a day most themes are absent most days, so daily medians give
        # zero-rate synthetic themes. Each theme's pooled share over full days keeps every rank live.
        curve = np.sort(counts.sum(axis=1) / traffic.sum())[::-1]
        rank_statistic = "pooled"
    try:
        dispersion = _dispersion(n, N, full)
    except SparseCountsError:
        # PLAN-016: at low volume (Hades, ~14 records a day) dispersion is not identifiable, and
        # Poisson noise dominates NB2's mean + dispersion*mean**2 anyway. Record it, never guess.
        dispersion, floor, estimated = 0.0, [0.0], False
    else:
        floor = [_dispersion(np.random.default_rng(seed).poisson(curve[:, None] * N), N, full)
                 for seed in range(800, 832)]
        estimated = True
    return GateProfile(n.shape[0], int(full.sum()), median, float(np.hypot(sine, cosine)),
                       jitter, exponent, float(np.median(shares.sum(axis=0))),
                       dispersion, source_dataset, source_hash, version=2,
                       rank_shares=tuple(curve), poisson_floor=float(np.median(floor)),
                       poisson_floor_p95=float(np.quantile(floor, .95)),
                       dispersion_estimated=estimated, rank_statistic=rank_statistic)
