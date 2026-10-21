"""Rank-two per-channel decay, causal scoring and NumPy reverse-mode BCE fit."""

from dataclasses import dataclass, replace

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from unwrapathon.temporal.centroids import BURN_IN
from unwrapathon.temporal.gate import gaps

# Idea borrowed from UT-DOM src/memory/fgdn/fgdn_core.py (FGDNLayer, fine-grained per-channel decay) and fgdn_config.py:137 (decay_bias_init = 2.0); re-implemented, not imported.


@dataclass(frozen=True)
class VectorParams:
    U: np.ndarray
    V: np.ndarray
    b: np.ndarray
    theta: float = .5
    log_k: float = float(np.log(4))
    mu: tuple = (0.,) * 8
    sigma: tuple = (1.,) * 8
    method: str = "vector"

    def __post_init__(self):
        if (self.U.ndim != 2 or self.V.shape != (self.U.shape[1], 8)
                or self.b.shape != (self.U.shape[0],) or len(self.mu) != 8
                or len(self.sigma) != 8 or min(self.sigma) <= 0
                or not all(np.isfinite(v).all() for v in
                           (self.U, self.V, self.b, self.mu, self.sigma,
                            [self.theta, self.log_k]))
                or self.method not in {"vector", "ema", "no_memory"}):
            raise ValueError("invalid vector gate parameters")

    def to_dict(self):
        return {"U": self.U.tolist(), "V": self.V.tolist(), "b": self.b.tolist(),
                "theta": self.theta, "log_k": self.log_k, "mu": list(self.mu),
                "sigma": list(self.sigma), "method": self.method, "rank": self.U.shape[1]}

    @classmethod
    def from_dict(cls, data):
        return cls(np.asarray(data["U"], float).reshape(len(data["b"]), data["rank"]),
                   np.asarray(data["V"], float).reshape(data["rank"], 8),
                   np.asarray(data["b"], float), data["theta"], data["log_k"],
                   tuple(data["mu"]), tuple(data["sigma"]), data["method"])


def initial_params(dim=384, rank=2, method="vector", init_scale=.1):
    if not np.isfinite(init_scale) or init_scale < 0:
        raise ValueError("initialisation scale must be finite and nonnegative")
    rng = np.random.default_rng(91)
    return VectorParams(rng.normal(0, init_scale, (dim, rank)),
                        rng.normal(0, init_scale, (rank, 8)), np.full(dim, 2.), method=method)


def cosine_delta(c, m):
    """Zero-vector pairs are uninformative, delta=0 and derivative=0."""
    cn, mn = np.linalg.norm(c, axis=-1), np.linalg.norm(m, axis=-1)
    valid = (cn > 1e-12) & (mn > 1e-12)
    denom = np.maximum(cn * mn, 1e-24)
    cosine = np.clip(np.sum(c * m, axis=-1) / denom, -1, 1)
    delta = np.where(valid, 1 - cosine, 0)
    grad = -c / denom[..., None] + cosine[..., None] * m / np.maximum(mn[..., None] ** 2, 1e-24)
    return delta, np.where(valid[..., None], grad, 0)


def prepare(c, n, N, defined=None, burn_in=BURN_IN):
    c, n = np.asarray(c, float), np.asarray(n, float)
    if c.ndim != 3 or n.shape != c.shape[:2] or 0 in c.shape or burn_in < 0:
        raise ValueError("expected nonempty (K,T,D) centroids and (K,T) counts")
    traffic = np.broadcast_to(np.asarray(N, float), n.shape)
    if not np.isfinite(n).all() or not np.isfinite(traffic).all() or np.any(n < 0) or np.any(traffic < 0):
        raise ValueError("finite nonnegative counts and traffic required")
    valid = (n >= 5) & np.isfinite(c).all(axis=-1)
    if defined is not None:
        if np.shape(defined) != n.shape:
            raise ValueError("defined mask must match counts")
        valid &= np.asarray(defined, bool)
    c = np.where(valid[..., None], c, 0)
    x = np.divide(n, traffic, out=np.zeros_like(n), where=traffic > 0)
    f = np.zeros((*n.shape, 8))
    f[..., 0], f[..., 3], f[..., 4] = x, np.log1p(traffic), gaps(n)
    f[..., 7] = np.log(np.maximum(n, 1))
    scalar, previous = x[:, 0].copy(), np.zeros_like(c[:, 0])
    seen = np.zeros(len(n), bool)
    for t in range(n.shape[1]):
        f[:, t, 1], f[:, t, 2] = scalar, x[:, t] - scalar
        scalar = .88 * scalar + .12 * x[:, t]
        f[:, t, 6] = np.where(seen & valid[:, t], cosine_delta(c[:, t], previous)[0], 0)
        previous = np.where(valid[:, t, None], c[:, t], previous)
        seen |= valid[:, t]
    return c, n, valid, f, burn_in


def shifting_flags(p, defined, burn_in=BURN_IN):
    """Two consecutive defined observations; undefined gaps carry qualification."""
    p, defined = np.asarray(p), np.asarray(defined, bool)
    if p.ndim != 2 or p.shape != defined.shape:
        raise ValueError("matching (K,T) probabilities and mask required")
    flags, previous = np.zeros_like(defined), np.zeros(len(p), bool)
    for t in range(burn_in, p.shape[1]):
        high = np.isfinite(p[:, t]) & (p[:, t] >= .5)
        flags[:, t] = defined[:, t] & high & previous
        previous = np.where(defined[:, t], high, previous)
    return flags


def rollout(prepared, params, *, tape=False):
    c, n, valid, external, burn_in = prepared
    if params.b.size != c.shape[-1]:
        raise ValueError("gate dimension differs from centroids")
    m = np.zeros_like(c[:, 0])
    seen = np.zeros(len(n), bool)
    delta = np.full(n.shape, np.nan)
    memories, retention = np.zeros_like(c), np.ones_like(c)
    active = np.zeros_like(valid)
    history = []
    for t in range(n.shape[1]):
        ok = valid[:, t] & seen & (t >= burn_in)
        d, derivative = cosine_delta(c[:, t], m)
        f = external[:, t].copy()
        f[:, 5] = d
        f = (f - params.mu) / params.sigma
        a = (expit((f @ params.V.T) @ params.U.T + params.b) if params.method == "vector"
             else np.full_like(m, .88 if params.method == "ema" else 0.))
        if tape:
            history.append((m.copy(), a, f, derivative, ok, valid[:, t] & ~ok))
        delta[:, t] = np.where(ok, d, np.nan)
        active[:, t] = ok
        m = np.where(ok[:, None], a * m + (1 - a) * c[:, t],
                     np.where(valid[:, t, None], c[:, t], m))
        memories[:, t], retention[:, t] = m, np.where(ok[:, None], a, 1)
        seen |= valid[:, t]
    p = expit(np.exp(params.log_k) * (delta - params.theta))
    return {"m": memories, "a": retention, "delta": delta, "p": p, "defined": active,
            "shifting": shifting_flags(p, active, burn_in), "history": history}


def run_vector_gate(c, n, N, params=None, *, defined=None, burn_in=BURN_IN):
    prepared = prepare(c, n, N, defined, burn_in)
    return rollout(prepared, params if params is not None else initial_params(prepared[0].shape[-1]))


def pack(params):
    if params.method != "vector":
        return np.array([params.theta, params.log_k])
    return np.concatenate((params.U.ravel(), params.V.ravel(), params.b,
                           [params.theta, params.log_k]))


def unpack(values, template):
    if template.method != "vector":
        return replace(template, theta=float(values[-2]), log_k=float(values[-1]))
    d, rank = template.U.shape
    return replace(template, U=values[:d * rank].reshape(d, rank),
                   V=values[d * rank:d * rank + rank * 8].reshape(rank, 8),
                   b=values[d * rank + rank * 8:-2],
                   theta=float(values[-2]), log_k=float(values[-1]))


def loss_gradient(values, template, prepared, labels, weights, l2=.001, readout_l2=.001):
    """Reverse recurrence includes delta's dependence on the previous memory."""
    params = unpack(values, template)
    out = rollout(prepared, params, tape=True)
    c = prepared[0]
    k = np.exp(params.log_k)
    delta = np.nan_to_num(out["delta"])
    logits = k * (delta - params.theta)
    loss = np.sum(weights * (np.logaddexp(0, logits) - labels * logits))
    g = weights * (expit(logits) - labels)
    gtheta, glogk = -k * g.sum(), np.sum(g * logits) + 2 * readout_l2 * params.log_k
    loss += readout_l2 * params.log_k ** 2
    if params.method != "vector":
        return float(loss), np.array([gtheta, glogk])
    dU, dV, db = np.zeros_like(params.U), np.zeros_like(params.V), np.zeros_like(params.b)
    adjoint = np.zeros_like(c[:, 0])
    for t in range(c.shape[1] - 1, -1, -1):
        previous, a, f, derivative, ok, initialised = out["history"][t]
        gate_grad = adjoint * (previous - c[:, t]) * a * (1 - a) * ok[:, None]
        hidden = f @ params.V.T
        dU += gate_grad.T @ hidden
        hidden_grad = gate_grad @ params.U
        dV += hidden_grad.T @ f
        db += gate_grad.sum(axis=0)
        delta_grad = k * g[:, t] + (hidden_grad @ params.V)[:, 5] / params.sigma[5]
        adjoint = np.where(ok[:, None], adjoint * a + delta_grad[:, None] * derivative,
                           np.where(initialised[:, None], 0, adjoint))
    loss += l2 * (np.square(params.U).sum() + np.square(params.V).sum()
                  + np.square(params.b - 2).sum())
    gradient = np.concatenate(((dU + 2 * l2 * params.U).ravel(),
                               (dV + 2 * l2 * params.V).ravel(),
                               db + 2 * l2 * (params.b - 2), [gtheta, glogk]))
    return float(loss), gradient


def fit_vector_gate(c, n, N, labels, *, method="vector", maxiter=350, burn_in=BURN_IN,
                    init_scale=.1, l2=.001):
    if not np.isfinite(l2) or l2 < 0:
        raise ValueError("gate L2 must be finite and nonnegative")
    prepared = prepare(c, n, N, burn_in=burn_in)
    initial = initial_params(prepared[0].shape[-1], method=method, init_scale=init_scale)
    first = rollout(prepared, initial)
    features = prepared[3].copy()
    features[..., 5] = np.nan_to_num(first["delta"])
    valid = first["defined"]
    labels = np.asarray(labels, bool)
    if labels.shape != n.shape or not valid.any():
        raise ValueError("aligned labels and defined post-burn-in data required")
    mu, sigma = features[valid].mean(axis=0), features[valid].std(axis=0)
    initial = replace(initial, mu=tuple(mu), sigma=tuple(np.where(sigma > 1e-12, sigma, 1)))
    weights = np.zeros_like(n, dtype=float)
    for value in (False, True):
        mask = valid & (labels == value)
        if not mask.any():
            raise ValueError("training needs both label classes")
        weights[mask] = .5 / mask.sum()
    values = pack(initial)
    objective = lambda v: loss_gradient(v, initial, prepared, labels, weights, l2=l2)
    initial_loss = objective(values)[0]
    # No bounds on gate weights/bias or theta. Only slope conditioning is bounded.
    bounds = [(None, None)] * (len(values) - 1) + [(-6., 6.)]
    result = minimize(objective, values, jac=True, method="L-BFGS-B", bounds=bounds,
                      options={"maxiter": maxiter, "ftol": 1e-10, "gtol": 1e-6, "maxls": 30})
    if not np.isfinite(result.fun) or result.fun > initial_loss:
        raise RuntimeError("vector fit failed to improve a finite objective")
    return unpack(result.x, initial), {"initial_loss": initial_loss, "final_loss": float(result.fun),
        "success": bool(result.success), "message": str(result.message), "nit": int(result.nit),
        "nfev": int(result.nfev), "parameters": len(values), "optimizer": "L-BFGS-B",
        "init_scale": init_scale, "gate_l2": l2, "readout_l2": .001}
