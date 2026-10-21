"""Training-only BCE optimisation and explicit held-out event/bucket metrics."""

from dataclasses import asdict, dataclass, replace
from typing import Any

import numpy as np
from scipy.optimize import minimize

from unwrapathon.config import Settings
from unwrapathon.temporal.baselines import run_ema, run_zscore
from unwrapathon.temporal.detector import detect, head_features, head_flags, head_logits
from unwrapathon.temporal.gate import GateParams, HeadParams, fit_scaling, run_gate
from unwrapathon.temporal.signals import emerging_flags
from unwrapathon.temporal.synthetic import SyntheticSet


@dataclass(frozen=True)
class TrainingResult:
    params: GateParams
    initial_loss: float
    final_loss: float
    optimizer_success: bool
    message: str
    nfev: int
    nit: int
    optimizer: str = "Nelder-Mead"

    def diagnostics(self) -> dict[str, Any]:
        result = asdict(self)
        result.pop("params")
        result["optimizer"] = self.optimizer
        result["improved"] = self.final_loss < self.initial_loss - 1e-9
        # [assumed] Near-zero means max absolute STANDARDISED weight <=1e-6.
        result["near_zero_w"] = bool(np.max(np.abs(self.params.w)) <= 1e-6)
        return result


def train_gate(
    training: SyntheticSet, settings: Settings | None = None, *, maxiter: int = 1500,
) -> TrainingResult:
    """Minimise mean BCE(sigmoid(e-2), labels), with no held-out input.

    No weighting, regularisation, flags surrogate, or held-out selection. Stable
    BCE uses logaddexp(0,logit)-label*logit over ALL (K,T) buckets. Initial w=0,
    b=Settings.gate_bias_init; Settings.emerging_ratio is 2 by default.
    """
    settings = settings if settings is not None else Settings()
    if maxiter < 1 or training.labels.shape != training.n.shape:
        raise ValueError("positive maxiter and labels matching n required")
    scaling = fit_scaling(training.n, training.N, settings)

    def parameters(theta: np.ndarray) -> GateParams:
        return GateParams(theta[:5], theta[5], scaling.mu, scaling.sigma)

    def objective(theta: np.ndarray) -> float:
        series = run_gate(training.n, training.N, parameters(theta), settings)
        logits = series.e - settings.emerging_ratio
        return float(np.mean(np.logaddexp(0, logits) - training.labels * logits))

    initial = np.array([0.0] * 5 + [settings.gate_bias_init])
    initial_loss = objective(initial)
    # [assumed] A .25-coordinate simplex in standardised feature space avoids
    # scipy's tiny .00025 zero-weight steps; one deterministic run, no restarts.
    simplex = np.vstack((initial, initial + 0.25 * np.eye(6)))
    result = minimize(objective, initial, method="Nelder-Mead", options={
        "initial_simplex": simplex, "maxiter": maxiter, "maxfev": 2 * maxiter,
        "xatol": 1e-5, "fatol": 1e-8,
    })
    # Retain the starting point if the optimiser supplies no finite improvement.
    improved = np.isfinite(result.fun) and result.fun < initial_loss
    params = parameters(result.x) if improved else scaling
    return TrainingResult(params, initial_loss, float(result.fun) if improved else initial_loss,
                          bool(result.success), str(result.message), int(result.nfev), int(result.nit))


def train_detector(
    training: SyntheticSet, settings: Settings | None = None, *,
    fixed_ema: bool = False, maxiter: int = 1500,
) -> TrainingResult:
    """Seed-1-only joint BCE fit; fixed_ema learns only the identical head.

    Pre-registered before new seed-2 evaluation. [assumed] One deterministic
    L-BFGS-B run, forward numeric gradients (eps=1e-6), maxiter=1500,
    maxfun=30*maxiter, ftol=1e-10, gtol=1e-6; no bounds/restarts/selection.
    [assumed] Unweighted mean BCE over ALL buckets, without a flag surrogate.
    L2=.001 on v, and on w and b-2 for the joint fit, controls scale/separation
    and discourages saturated retention; c is unpenalised for class prevalence.
    [assumed] Both scalings freeze population mean/std from the TRAINING initial
    EMA (w=0,b=2); std<=1e-12 becomes 1. Head init v=0, c=logit(prevalence),
    clipped to [1e-6,1-1e-6] only to handle single-class small test fixtures.
    The control's alpha=1-sigmoid(2), NOT the literal baseline's alpha=.12.
    """
    settings = settings if settings is not None else Settings()
    if maxiter < 1 or training.labels.shape != training.n.shape:
        raise ValueError("positive maxiter and labels matching n required")
    scaling = replace(fit_scaling(training.n, training.N, settings), b=2.0)
    initial_series = run_gate(training.n, training.N, scaling, settings)
    features = head_features(initial_series, training.n, training.N)
    mu, sigma = features.mean(axis=(0, 1)), features.std(axis=(0, 1))
    sigma = np.where(sigma > 1e-12, sigma, 1.0)
    prevalence = np.clip(training.labels.mean(), 1e-6, 1 - 1e-6)
    initial = np.array([0.0] * 5 + [np.log(prevalence / (1 - prevalence))])
    if not fixed_ema:
        initial = np.concatenate(([0.0] * 5 + [2.0], initial))

    def parameters(theta: np.ndarray) -> GateParams:
        head = HeadParams(theta[-6:-1], theta[-1], mu, sigma)
        return replace(scaling, head=head) if fixed_ema else replace(
            scaling, w=theta[:5], b=theta[5], head=head)

    def objective(theta: np.ndarray) -> float:
        params = parameters(theta)
        inputs = features if fixed_ema else head_features(
            run_gate(training.n, training.N, params, settings), training.n, training.N)
        logits = head_logits(inputs, params.head)
        bce = np.mean(np.logaddexp(0, logits) - training.labels * logits)
        penalty = np.sum(np.square(params.head.v))
        if not fixed_ema:
            penalty += np.sum(np.square(params.w)) + (params.b - 2.0) ** 2
        return float(bce + 1e-3 * penalty)

    initial_loss = objective(initial)
    result = minimize(objective, initial, method="L-BFGS-B", options={
        "maxiter": maxiter, "maxfun": 30 * maxiter, "eps": 1e-6,
        "ftol": 1e-10, "gtol": 1e-6,
    })
    improved = np.isfinite(result.fun) and result.fun < initial_loss
    # [assumed] Retain init if no finite improvement, and expose optimiser failure.
    return TrainingResult(parameters(result.x if improved else initial), initial_loss,
                          float(result.fun) if improved else initial_loss,
                          bool(result.success), str(result.message), int(result.nfev),
                          int(result.nit), "L-BFGS-B")


def detectable_events(data: SyntheticSet, settings: Settings | None = None) -> np.ndarray:
    """Event-aligned eligibility: persistent and rate*N>=min_n at onset AND +1.

    Uses true early ramp rates, not peak amplitude or observed Poisson counts.
    This expected-count subset is NOT a guarantee that observed counts qualify.
    """
    settings = settings if settings is not None else Settings()
    return np.array([
        event.kind != "blip" and event.onset + 1 < event.end
        and bool(np.all(data.rate[event.theme, event.onset:event.onset + 2]
                        * data.N[event.onset:event.onset + 2] >= settings.emerging_min_n))
        for event in data.events
    ], dtype=bool)


def diagnosis(data: SyntheticSet, settings: Settings | None = None) -> dict[str, Any]:
    """Structural diagnostics, not an impossibility theorem about noisy memory."""
    settings = settings if settings is not None else Settings()
    persistent = [event for event in data.events if event.kind != "blip"]
    # [assumed] Injection amplitude is max(rate/base) over the labelled event;
    # for ramps this is its plateau, while eligibility uses actual early rates.
    low_amplitude = sum(float(np.max(data.rate[e.theme, e.onset:e.end]
                                    / data.base[e.theme, e.onset:e.end])) < 3
                        for e in persistent)
    eligible = detectable_events(data, settings)
    # p=1 is a count-only oracle: a hard upper bound for ANY guarded detector
    # on these OBSERVED counts, including a possible flag at onset using onset-1.
    oracle = head_flags(np.ones_like(data.n), data.n, settings)
    oracle_metrics = event_metrics(data, oracle, settings)
    total = len(persistent)
    counts = {
        "amplitude_lt_3": int(low_amplitude),
        "ramps": sum(e.kind == "ramp" for e in persistent),
        "expected_count_below_min_in_first_two": total - int(eligible.sum()),
        "detectable": int(eligible.sum()),
    }
    return {"persistent_events": total, **counts,
            "fractions": {key: count / total if total else None for key, count in counts.items()},
            "observed_count_oracle_recall": oracle_metrics["persistent_recall"],
            "observed_count_oracle_missed": oracle_metrics["missed_events"],
            "detectable_observed_count_oracle_recall": oracle_metrics["detectable_recall"]}


def event_metrics(
    data: SyntheticSet, flags: np.ndarray, settings: Settings | None = None,
) -> dict[str, Any]:
    """Timely event recall/FPR and micro bucket F1, with explicit denominators.

    A persistent (step/ramp) event is detected ONLY if any flag fires in the
    inclusive window [onset,onset+1]. Ramp onset is its first true >=2x-base
    bucket. Later flags cannot rescue recall. A blip is a false positive if a
    flag fires in that SAME window (including next-bucket persistence leakage).
    Delays are first-hit minus onset, CONDITIONAL on timely detected persistent
    events. Undetected events are counted separately, not given zero delay.
    Empty event denominators/delay samples yield None; bucket F1 includes every
    theme/bucket, including controls and warm-up. Zero F1 denominator yields 0.
    """
    flags = np.asarray(flags, dtype=bool)
    if flags.shape != data.labels.shape:
        raise ValueError("flags must match labels (K,T)")
    persistent = blips = false_blips = 0
    delays, eligible_delays = [], []
    eligible = detectable_events(data, settings)
    for event, is_eligible in zip(data.events, eligible, strict=True):
        hits = np.flatnonzero(flags[event.theme, event.onset:event.onset + 2])
        if event.kind == "blip":
            blips += 1
            false_blips += int(bool(hits.size))
        else:
            persistent += 1
            if hits.size:
                delays.append(int(hits[0]))
                if is_eligible:
                    eligible_delays.append(int(hits[0]))
    tp = int(np.count_nonzero(flags & data.labels))
    fp = int(np.count_nonzero(flags & ~data.labels))
    fn = int(np.count_nonzero(~flags & data.labels))
    return {
        "persistent_recall": len(delays) / persistent if persistent else None,
        "blip_fpr": false_blips / blips if blips else None,
        "mean_delay": float(np.mean(delays)) if delays else None,
        "max_delay": max(delays) if delays else None,
        "bucket_f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        "bucket_precision": tp / (tp + fp) if tp + fp else 0.0,
        "bucket_recall": tp / (tp + fn) if tp + fn else 0.0,
        "persistent_events": persistent, "detected_events": len(delays),
        "missed_events": persistent - len(delays), "blip_events": blips,
        "false_blip_events": false_blips, "tp": tp, "fp": fp, "fn": fn,
        "detectable_events": int(eligible.sum()),
        "detectable_detected_events": len(eligible_delays),
        "detectable_missed_events": int(eligible.sum()) - len(eligible_delays),
        "detectable_recall": len(eligible_delays) / int(eligible.sum()) if eligible.any() else None,
        "detectable_mean_delay": float(np.mean(eligible_delays)) if eligible_delays else None,
        "detectable_max_delay": max(eligible_delays) if eligible_delays else None,
    }


def evaluate(
    data: SyntheticSet, params: GateParams, settings: Settings | None = None,
    *, head_params: GateParams | None = None, ema_head_params: GateParams | None = None,
) -> dict[str, dict[str, Any]]:
    """Preserve literal evaluation; optionally add both head methods, no fitting."""
    settings = settings if settings is not None else Settings()
    scores = {"gate": run_gate(data.n, data.N, params, settings).e,
              "EMA": run_ema(data.n, data.N, settings).e,
              "z-score": run_zscore(data.n, data.N, settings).z}
    metrics = {name: event_metrics(data, emerging_flags(score, data.n, settings), settings)
               for name, score in scores.items()}
    if (head_params is None) != (ema_head_params is None):
        raise ValueError("supply both head methods for a controlled comparison")
    if head_params is not None:
        for name, candidate in (("EMA+head", ema_head_params), ("gate+head", head_params)):
            if candidate.head is None:
                raise ValueError("head comparison requires trained head parameters")
            metrics[name] = event_metrics(
                data, detect(data.n, data.N, candidate, settings).emerging, settings)
    return metrics


def e3_verdicts(metrics: dict[str, dict[str, Any]]) -> dict[str, bool]:
    """[assumed] Delay bar is uncertified if ANY event is missed, not a vacuous
    pass from a <=1-only conditional sample. Recall separately permits 10% misses.
    """
    if "gate+head" in metrics:
        gate = metrics["gate+head"]
        return {
            "recall_all_ge_0.9": gate["persistent_recall"] is not None
            and gate["persistent_recall"] >= 0.9,
            "recall_detectable_ge_0.9": gate["detectable_recall"] is not None
            and gate["detectable_recall"] >= 0.9,
            "blip_fpr_all_le_0.1": gate["blip_fpr"] is not None and gate["blip_fpr"] <= 0.1,
            "max_delay_all_le_1_no_misses": gate["max_delay"] is not None
            and gate["max_delay"] <= 1 and gate["missed_events"] == 0,
            "max_delay_detectable_le_1_no_misses": gate["detectable_max_delay"] is not None
            and gate["detectable_max_delay"] <= 1 and gate["detectable_missed_events"] == 0,
            "bucket_f1_gt_literal_ema": gate["bucket_f1"] > metrics["EMA"]["bucket_f1"],
            "bucket_f1_gt_ema_head": gate["bucket_f1"] > metrics["EMA+head"]["bucket_f1"],
        }
    gate = metrics["gate"]
    return {
        "persistent_recall_ge_0.9": gate["persistent_recall"] is not None
        and gate["persistent_recall"] >= 0.9,
        "blip_fpr_le_0.1": gate["blip_fpr"] is not None and gate["blip_fpr"] <= 0.1,
        "max_delay_le_1_no_misses": gate["max_delay"] is not None
        and gate["max_delay"] <= 1 and gate["missed_events"] == 0,
        "bucket_f1_gt_ema": gate["bucket_f1"] > metrics["EMA"]["bucket_f1"],
    }


def metrics_table(metrics: dict[str, dict[str, Any]]) -> str:
    """One table; each delay cell is all / detectable, conditional on timely hits."""
    lines = [("| Method | Persistent recall (all) | Persistent recall (detectable) | Blip FPR | "
             "Mean delay (all / detectable) | Max delay (all / detectable) | Bucket F1 | "
             "Missed (all) | Missed (detectable) |"),
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]

    def number(value: float | None) -> str:
        return "n/a" if value is None else f"{value:.4f}"

    for name, row in metrics.items():
        label = f"literal S6.2 {name}" if name in {"gate", "EMA", "z-score"} else name
        values = [number(row[key]) for key in
                  ("persistent_recall", "detectable_recall", "blip_fpr")]
        values += [f"{number(row[key])} / {number(row['detectable_' + key])}"
                   for key in ("mean_delay", "max_delay")]
        values += [number(row["bucket_f1"]), str(row["missed_events"]),
                   str(row["detectable_missed_events"])]
        lines.append(f"| {label} | " + " | ".join(values) + " |")
    return "\n".join(lines)
