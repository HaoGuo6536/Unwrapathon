"""Training-only BCE optimisation and explicit held-out event/bucket metrics."""

from dataclasses import asdict, dataclass, replace
from typing import Any

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from unwrapathon.config import Settings
from unwrapathon.temporal.baselines import run_ema, run_zscore
from unwrapathon.temporal.detector import (
    DetectorParams,
    detect,
    features_for_params,
    head_flags,
    head_logits,
    load_detector_params,
)
from unwrapathon.temporal.gate import (
    GateParams,
    HeadParams,
    TemporalSeries,
    gaps,
    run_gate,
)
from unwrapathon.temporal.signals import emerging_flags, emerging_score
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
    """Single-panel compatibility entry point for the bounded, L2 literal fit."""
    return train_panels([training], settings, method="gate", maxiter=maxiter)


def train_detector(
    training: SyntheticSet, settings: Settings | None = None, *,
    fixed_ema: bool = False, maxiter: int = 1500,
) -> TrainingResult:
    """Single-panel v2 fit; calibration is a separate validation-only operation."""
    return train_panels([training], settings, method="EMA+head" if fixed_ema else "gate+head",
                        maxiter=maxiter)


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
    delays, eligible_delays, observed_delays = [], [], []
    eligible = detectable_events(data, settings)
    observed = observed_events(data, settings)
    for event, is_eligible, is_observed in zip(data.events, eligible, observed, strict=True):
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
                if is_observed:
                    observed_delays.append(int(hits[0]))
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
        "observed_events": int(observed.sum()),
        "observed_detected_events": len(observed_delays),
        "observed_missed_events": int(observed.sum()) - len(observed_delays),
        "observed_recall": len(observed_delays) / int(observed.sum()) if observed.any() else None,
        "observed_mean_delay": float(np.mean(observed_delays)) if observed_delays else None,
        "observed_max_delay": max(observed_delays) if observed_delays else None,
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


def e3_verdicts(
    metrics: dict[str, dict[str, Any]], *, original: bool = False,
) -> dict[str, bool]:
    """Observed eligibility per 4caefef; delay is redundant with timely recall.

    Expected-count (historical detectable_*) and all-event recalls are reported,
    not substituted for the amended denominator. Neither bar requires no misses.
    """
    gate = metrics.get("gate+head", metrics["gate"])
    scope = "all" if original else "guard_eligible"
    recall = gate["persistent_recall" if original else "observed_recall"]
    delay = gate["max_delay" if original else "observed_max_delay"]
    recall_ok = recall is not None and recall >= 0.9
    return {
        f"recall_{scope}_ge_0.9": recall_ok,
        "blip_fpr_le_0.1": gate["blip_fpr"] is not None and gate["blip_fpr"] <= 0.1,
        f"max_delay_{scope}_le_1": delay is not None and delay <= 1
        and recall_ok,
        "bucket_f1_gt_ema": gate["bucket_f1"] > metrics["EMA"]["bucket_f1"],
    }


def artifact_settings(payload: dict[str, Any]) -> Settings:
    """Load historical settings without rewriting the unprofiled artifact."""
    values = dict(payload.get("settings", {}))
    if "emerging_ratio" in values:
        old = values.pop("emerging_ratio")
        if "emerging_threshold" in values and values["emerging_threshold"] != old:
            raise ValueError("conflicting emerging threshold keys")
        values["emerging_threshold"] = old
    return Settings(**values)


def score_bars(data: SyntheticSet, payload: dict[str, Any]) -> dict[str, Any]:
    """Re-score fixed parameters under both bars, without fitting or selection."""
    settings = artifact_settings(payload)
    results = {}
    for name, threshold in (("amended", 1.0), ("original", 2.0)):
        metrics = evaluate(
            data, GateParams.from_dict(payload["controls"]["literal gate"]["params"]),
            replace(settings, emerging_threshold=threshold),
            head_params=load_detector_params(payload),
            ema_head_params=load_detector_params(payload["controls"]["EMA+head"]["params"]),
        )
        checks = e3_verdicts(metrics, original=name == "original")
        results[name] = {"threshold": threshold, "metrics": metrics,
                         "e3": checks, "passed": all(checks.values())}
    return results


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


def observed_events(data: SyntheticSet, settings: Settings | None = None) -> np.ndarray:
    settings = settings if settings is not None else Settings()
    return np.array([
        e.kind != "blip" and e.onset + 1 < e.end
        and bool(np.all(data.n[e.theme, e.onset:e.onset + 2] >= settings.emerging_min_n))
        for e in data.events
    ], dtype=bool)


def pool_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Micro-pool sufficient counts, never average panel recalls or F1."""
    result = {key: sum(row[key] for row in rows) for key in (
        "persistent_events", "detected_events", "missed_events", "blip_events",
        "false_blip_events", "tp", "fp", "fn", "detectable_events",
        "detectable_detected_events", "detectable_missed_events", "observed_events",
        "observed_detected_events", "observed_missed_events")}
    for prefix, total_key, hits_key, recall_key in (
        ("", "persistent_events", "detected_events", "persistent_recall"),
        ("detectable_", "detectable_events", "detectable_detected_events", "detectable_recall"),
        ("observed_", "observed_events", "observed_detected_events", "observed_recall"),
    ):
        total, hits = result[total_key], result[hits_key]
        result[recall_key] = hits / total if total else None
        result[prefix + "mean_delay"] = sum(
            (row[prefix + "mean_delay"] or 0) * row[hits_key] for row in rows
        ) / hits if hits else None
        result[prefix + "max_delay"] = max(
            (row[prefix + "max_delay"] for row in rows if row[hits_key]), default=None)
    tp, fp, fn = (result[key] for key in ("tp", "fp", "fn"))
    result.update(
        blip_fpr=result["false_blip_events"] / result["blip_events"] if result["blip_events"] else None,
        bucket_f1=2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.,
        bucket_precision=tp / (tp + fp) if tp + fp else 0.,
        bucket_recall=tp / (tp + fn) if tp + fn else 0.)
    return result


def wilson(hits: int, total: int) -> list[float] | None:
    if total == 0:
        return None
    z = 1.959963984540054
    p = hits / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * np.sqrt(p * (1 - p) / total + z * z / (4 * total ** 2)) / (1 + z * z / total)
    return [float(max(0, centre - half)), float(min(1, centre + half))]


def panel_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    pooled = pool_metrics(rows)
    intervals = {name: wilson(pooled[hits], pooled[total]) for name, hits, total in (
        ("observed_recall", "observed_detected_events", "observed_events"),
        ("expected_recall", "detectable_detected_events", "detectable_events"),
        ("all_recall", "detected_events", "persistent_events"),
        ("blip_fpr", "false_blip_events", "blip_events"))}
    intervals["bucket_precision"] = wilson(pooled["tp"], pooled["tp"] + pooled["fp"])
    intervals["bucket_recall"] = wilson(pooled["tp"], pooled["tp"] + pooled["fn"])
    distribution = {}
    for key in rows[0]:
        values = [row[key] for row in rows if row[key] is not None]
        distribution[key] = {"n": len(values), "missing": len(rows) - len(values),
                             "min_p05_median_p95_max": np.quantile(
                                 values, [0, .05, .5, .95, 1]).tolist() if values else None}
    return {"pooled": pooled, "wilson95": intervals, "per_panel": distribution}


# Raw x, previous_s, x-previous_s, log1p(N), gap coefficients. With the redundant
# difference term zero, all effective input coefficients are nonpositive. Since
# inputs are nonnegative, a <= sigmoid(raw intercept) <= .98 on ANY series.
GATE_BOUNDS = [(-20., 0.), (-20., 0.), (0., 0.), (-.5, 0.), (-1., 0.),
               (0., float(np.log(.98 / .02)))]


def train_panels(panels: list[SyntheticSet], settings: Settings | None = None, *,
                 method: str = "gate+head", maxiter: int = 500,
                 onset_weight: float = 8., l2: float = .001,
                 event_loss_weight: float = 0.) -> TrainingResult:
    """Training-only bounded S6.2 or class/event-weighted scale-free S6.4 fit.

    Independent panels are stacked along themes, never concatenated in time.
    The vectorised recurrence is algebraically identical to run_gate; traffic
    remains panel-specific. No labels enter features or inference.
    """
    if (not panels or method not in {"gate", "EMA+head", "gate+head"}
            or maxiter < 1 or onset_weight < 1 or l2 <= 0 or not 0 <= event_loss_weight <= 1):
        raise ValueError("valid panels, method, iterations and positive regularisation required")
    settings = settings if settings is not None else Settings()
    if event_loss_weight and settings.emerging_persist != 2:
        raise ValueError("event-window surrogate requires two-bucket persistence")
    n = np.concatenate([p.n for p in panels])
    traffic = np.concatenate([np.broadcast_to(p.N, p.n.shape) for p in panels])
    x, gap = n / traffic, gaps(n)
    labels = np.concatenate([p.labels for p in panels])
    weights = np.ones_like(x)
    event_rows, event_times, event_targets = [], [], []
    offset = 0
    for panel in panels:
        for event, eligible in zip(panel.events, observed_events(panel, settings), strict=True):
            if event.kind != "blip":
                weights[offset + event.theme, event.onset:event.onset + 2] = onset_weight
            if eligible or event.kind == "blip":
                event_rows.append(offset + event.theme)
                event_times.append(event.onset)
                event_targets.append(float(event.kind != "blip"))
        offset += panel.n.shape[0]
    # Equal total positive/negative mass after onset weighting.
    for label in (False, True):
        mask = labels == label
        if mask.any():
            weights[mask] /= weights[mask].sum()
    weights /= weights.sum()
    event_rows, event_times = np.asarray(event_rows, int), np.asarray(event_times, int)
    event_targets = np.asarray(event_targets)
    event_weights = np.ones_like(event_targets)
    for target in (0., 1.):
        mask = event_targets == target
        if mask.any():
            event_weights[mask] /= mask.sum()
    if event_weights.size:
        event_weights /= event_weights.sum()

    def rollout(params: GateParams) -> TemporalSeries:
        w = np.asarray(params.w) / params.sigma
        external = w[3] * np.log1p(traffic) + w[4] * gap + params.b - np.dot(w, params.mu)
        s, a = np.empty_like(x), np.empty_like(x)
        previous = x[:, 0]
        for t in range(x.shape[1]):
            a[:, t] = expit((w[0] + w[2]) * x[:, t]
                           + (w[1] - w[2]) * previous + external[:, t])
            s[:, t] = a[:, t] * previous + (1 - a[:, t]) * x[:, t]
            previous = s[:, t]
        return TemporalSeries(x, s, a, emerging_score(x, s, settings.eps))

    initial_gate = DetectorParams(feature_eps=settings.eps)
    features = features_for_params(rollout(initial_gate), n, traffic, initial_gate)
    mu, sigma = features.mean(axis=(0, 1)), features.std(axis=(0, 1))
    sigma = np.where(sigma > 1e-12, sigma, 1.)
    initial = np.array([0.] * 5 + [2.])
    bounds = GATE_BOUNDS.copy()
    if method != "gate":
        head_init = np.zeros(6)  # class-balanced prior is .5
        initial = head_init if method == "EMA+head" else np.concatenate((initial, head_init))
        bounds = [(None, None)] * 6 if method == "EMA+head" else bounds + [(None, None)] * 6

    def parameters(theta: np.ndarray) -> GateParams:
        if method == "gate":
            return GateParams(theta[:5], theta[5])
        head = HeadParams(theta[-6:-1], theta[-1], mu, sigma)
        return replace(initial_gate, head=head) if method == "EMA+head" else replace(
            initial_gate, w=theta[:5], b=theta[5], head=head)

    def objective(theta: np.ndarray) -> float:
        params = parameters(theta)
        series = rollout(params)
        logits = series.e - settings.emerging_threshold if method == "gate" else head_logits(
            features if method == "EMA+head" else features_for_params(series, n, traffic, params),
            params.head)
        # Literal gate keeps its all-bucket BCE; the head targets event windows.
        loss = np.logaddexp(0, logits) - labels * logits
        bce = loss.mean() if method == "gate" else np.sum(weights * loss)
        if method != "gate" and event_loss_weight and event_targets.size:
            # Differentiable OR of the two admissible two-bucket hits. Labels
            # appear only in the training loss, never in the causal head inputs.
            p = expit(logits) * (n >= settings.emerging_min_n)
            before = p[event_rows, np.maximum(event_times - 1, 0)] * (event_times > 0)
            onset, after = p[event_rows, event_times], p[event_rows, event_times + 1]
            hit = np.clip(onset * (1 - (1 - before) * (1 - after)), 1e-9, 1 - 1e-9)
            event_bce = -np.sum(event_weights * (event_targets * np.log(hit)
                                  + (1 - event_targets) * np.log1p(-hit)))
            bce = (1 - event_loss_weight) * bce + event_loss_weight * event_bce
        penalty = np.sum(np.square(params.w)) + (params.b - 2.) ** 2
        if params.head is not None:
            penalty += np.sum(np.square(params.head.v))
        return float(bce + l2 * penalty)

    initial_loss = objective(initial)
    result = minimize(objective, initial, method="L-BFGS-B", bounds=bounds, options={
        "maxiter": maxiter, "maxfun": 30 * maxiter, "eps": 1e-6,
        "ftol": 1e-10, "gtol": 1e-6})
    improved = np.isfinite(result.fun) and result.fun < initial_loss
    return TrainingResult(parameters(result.x if improved else initial), initial_loss,
                          float(result.fun) if improved else initial_loss,
                          bool(result.success), str(result.message), int(result.nfev),
                          int(result.nit), "L-BFGS-B")


def select_threshold(panels: list[SyntheticSet], params: DetectorParams,
                     settings: Settings | None = None) -> tuple[DetectorParams, dict]:
    """Fixed validation-only selection rule; caller must supply no held-out panels."""
    probabilities = [detect(p.n, p.N, params, settings).p for p in panels]
    candidates = []
    for step in range(1, 100):
        threshold = step / 100
        row = pool_metrics([event_metrics(p, head_flags(prob, p.n, settings, threshold=threshold),
                                          settings)
                            for p, prob in zip(panels, probabilities, strict=True)])
        candidates.append({"threshold": threshold, **row})
    safe = [r for r in candidates if r["blip_fpr"] is not None and r["blip_fpr"] <= .08]
    feasible = [r for r in safe if r["observed_recall"] is not None and r["observed_recall"] >= .92]
    if feasible:
        chosen = max(feasible, key=lambda r: (r["bucket_f1"], r["threshold"]))
    elif safe:
        chosen = max(safe, key=lambda r: (r["observed_recall"] or 0, r["bucket_f1"], r["threshold"]))
    else:
        raise ValueError("no validation threshold meets the pre-registered FPR constraint")
    return replace(params, probability_threshold=chosen["threshold"]), {
        "feasible": bool(feasible), "selected": chosen, "candidates": candidates}
