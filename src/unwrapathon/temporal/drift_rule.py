"""Post-rules on frozen E10 outputs; never change the gate or its memory."""

from dataclasses import asdict, dataclass

import numpy as np

from unwrapathon.temporal.centroids import BURN_IN
from unwrapathon.temporal.vector_gate import cosine_delta


@dataclass(frozen=True)
class DriftRule:
    min_n: int = 5
    persistence: int = 2
    loo_delta: bool = False
    support_share: float = 0.

    def __post_init__(self):
        if (not isinstance(self.min_n, int) or self.min_n < 5
                or not isinstance(self.persistence, int) or self.persistence < 2
                or not isinstance(self.loo_delta, bool)
                or not np.isfinite(self.support_share) or not 0 <= self.support_share <= 1):
            raise ValueError("post-rule must tighten n>=5, persistence>=2 and support in [0,1]")

    @property
    def name(self):
        if self == LEGACY_RULE:
            return "legacy_e10"
        evidence = "loo_both" if self.loo_delta and self.support_share else (
            "loo_delta" if self.loo_delta else "loo_support" if self.support_share else "count_persist")
        return f"{evidence}_n{self.min_n}_p{self.persistence}_s{self.support_share:g}"

    def to_dict(self):
        return {"name": self.name, **asdict(self), "version": 1,
                "space": "pooled_burn_in", "probability_threshold": .5,
                "gap_policy": "carry_undefined_reset_rejected_defined"}


LEGACY_RULE = DriftRule()
# The deployed default lives in drift_readout.DEFAULT_RULE (PLAN-013 change 14).


def block_evidence(vectors, centre, previous):
    """Delete each block BEFORE raw-centroid normalisation and burn-in centring.

    Support compares a block with the OTHER blocks' centroid and pre-update
    memory. Using the whole day's centroid would let an outlier vote for itself.
    """
    vectors, centre, previous = (np.asarray(v, float) for v in (vectors, centre, previous))
    if (vectors.ndim != 2 or len(vectors) < 2 or centre.shape != vectors.shape[1:]
            or previous.shape != centre.shape
            or not all(np.isfinite(v).all() for v in (vectors, centre, previous))):
        raise ValueError("finite aligned blocks, pooled centre and prior memory required")
    sums = vectors.sum(axis=0) - vectors
    norms = np.linalg.norm(sums, axis=1)
    without = sums / np.maximum(norms[:, None], 1e-24) - centre
    centred = vectors - centre
    valid = ((norms > 1e-12) & (np.linalg.norm(without, axis=1) > 1e-12)
             & (np.linalg.norm(centred, axis=1) > 1e-12)
             & (np.linalg.norm(previous) > 1e-12))
    deltas = cosine_delta(without, previous)[0]
    support = cosine_delta(centred, previous)[0] - cosine_delta(centred, without)[0]
    return {"loo_delta": deltas, "loo_support": support,
            "valid": bool(valid.all()),
            "min_delta": float(deltas.min()) if valid.all() else float("nan"),
            "support_share": float(np.mean(support > 0)) if valid.all() else float("nan")}


def evidence_arrays(blocks, centre, out):
    """Compute once for a candidate grid. Only p>=.5 can qualify for any rule."""
    minimum = np.full(out["p"].shape, np.nan)
    support = np.full_like(minimum, np.nan)
    for i, t in np.argwhere(out["defined"] & (out["p"] >= .5)):
        if t == 0:
            continue
        row = block_evidence(blocks[i, t], centre, out["m"][i, t - 1])
        minimum[i, t], support[i, t] = row["min_delta"], row["support_share"]
    return {"min_delta": minimum, "support_share": support}


def apply_rule(out, n, rule, *, theta, evidence=None, burn_in=BURN_IN):
    """Consecutive original defined observations, not consecutive survivors.

    Undefined gaps carry qualification; a defined low-n or incoherent bucket
    resets it. Filtering cannot create a new flag or affect future gate scores.
    """
    p, defined, n = np.asarray(out["p"]), np.asarray(out["defined"], bool), np.asarray(n)
    if (p.ndim != 2 or defined.shape != p.shape or n.shape != p.shape
            or not np.isfinite(n).all() or np.any(n < 0) or not np.isfinite(theta)
            or burn_in < 0):
        raise ValueError("aligned probabilities, masks and nonnegative counts required")
    qualifies = defined & np.isfinite(p) & (p >= .5) & (n >= rule.min_n)
    for needed, key, threshold in ((rule.loo_delta, "min_delta", theta),
                                   (rule.support_share > 0, "support_share", rule.support_share)):
        if needed:
            if evidence is None or np.shape(evidence[key]) != p.shape:
                raise ValueError("aligned per-block evidence required by post-rule")
            qualifies &= np.isfinite(evidence[key]) & (evidence[key] >= threshold)
    streak = np.zeros(len(p), int)
    flags = np.zeros_like(defined)
    for t in range(burn_in, p.shape[1]):
        streak = np.where(defined[:, t], np.where(qualifies[:, t], streak + 1, 0), streak)
        flags[:, t] = qualifies[:, t] & (streak >= rule.persistence)
    return flags
