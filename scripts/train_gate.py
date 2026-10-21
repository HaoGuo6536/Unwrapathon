"""Train on seed 1, evaluate once on seed 2, persist parameters and honest E3 results."""

import argparse
import json
import subprocess
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from unwrapathon import io, paths
from unwrapathon.config import Settings
from unwrapathon.temporal.detector import HEAD_THRESHOLD, detect
from unwrapathon.temporal.gate import GateParams, run_gate
from unwrapathon.temporal.synthetic import make_series
from unwrapathon.temporal.train import (
    diagnosis,
    e3_verdicts,
    evaluate,
    metrics_table,
    train_detector,
    train_gate,
)


def commit_id() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=Path(__file__).resolve().parents[1],
            check=True, capture_output=True, text=True, timeout=5,
        ).stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--themes", type=int, default=50)
    parser.add_argument("--buckets", type=int, default=120)
    parser.add_argument("--train-seed", type=int, default=1)
    parser.add_argument("--heldout-seed", type=int, default=2)
    parser.add_argument("--maxiter", type=int, default=1500)
    args = parser.parse_args(argv)
    if args.themes < 4 or args.buckets < 16 or args.maxiter < 1:
        parser.error("need themes >=4, buckets >=16, maxiter >=1")
    if min(args.train_seed, args.heldout_seed) < 0 or args.train_seed == args.heldout_seed:
        parser.error("train/heldout seeds must be nonnegative and distinct")
    settings = Settings()
    training = make_series(args.themes, args.buckets, args.train_seed)
    literal = train_gate(training, settings, maxiter=args.maxiter)
    ema = train_detector(training, settings, fixed_ema=True, maxiter=args.maxiter)
    fit = train_detector(training, settings, maxiter=args.maxiter)
    # Construct held-out data only AFTER all fitting; never select on its metrics.
    heldout = make_series(args.themes, args.buckets, args.heldout_seed)
    metrics = evaluate(heldout, literal.params, settings,
                       head_params=fit.params, ema_head_params=ema.params)
    verdicts = e3_verdicts(metrics)
    diagnosed = diagnosis(heldout, settings)
    diagnosed["retention_gt_0.99_fraction"] = {
        name: float(np.mean(run_gate(heldout.n, heldout.N, result.params, settings).a > 0.99))
        for name, result in (("literal gate", literal), ("gate+head", fit))
    }
    payload = {
        **fit.params.to_dict(), "seeds": {"train": args.train_seed, "heldout": args.heldout_seed},
        "trained_at": datetime.now(UTC).isoformat(), "commit": commit_id(),
        "generator": {"version": 1, "K": args.themes, "T": args.buckets, "bucket_days": 1},
        "settings": {key: value for key, value in asdict(settings).items() if key in {
            "gate_bias_init", "ema_alpha", "emerging_ratio", "emerging_min_n",
            "emerging_persist", "fading_frac", "eps",
        }},
        "training": {**fit.diagnostics(), "maxiter": args.maxiter},
        "controls": {
            "literal gate": {"params": literal.params.to_dict(), "training": literal.diagnostics()},
            "EMA+head": {"params": {**ema.params.to_dict(), "detector": "EMA+head"},
                         "training": ema.diagnostics()},
        },
        "protocol": {
            "head_threshold": HEAD_THRESHOLD, "head_l2": 1e-3,
            "objective": "unweighted mean BCE + L2(v,w,b-2); c unpenalised",
            "scaling": "training-only initial EMA population mean/std; frozen",
            "eligibility": "persistent; rate*N >= min_n at onset and onset+1",
            "head_features": ["x", "previous_s", "e", "log1p_N", "gap"],
            "ema_head_memory": "w=0,b=2 fixed; alpha=1-sigmoid(2)",
        },
        "diagnosis": diagnosed,
        "metrics": metrics, "e3": verdicts, "e3_passed": all(verdicts.values()),
        "metric_window": "[onset,onset+1] inclusive; delays conditional on timely hits",
    }
    target = paths.cache_dir("gate") / "gate_params.json"
    io.write_json_atomic(target, payload)
    restored_payload = json.loads(target.read_text(encoding="utf-8"))
    if restored_payload != payload:
        raise RuntimeError("artifact read-back mismatch")
    restored = GateParams.from_dict(restored_payload)
    if restored != fit.params:
        raise RuntimeError("parameter round-trip mismatch")
    expected = detect(heldout.n, heldout.N, fit.params, settings)
    actual = detect(heldout.n, heldout.N, restored, settings)
    for field in ("x", "s", "a", "e", "p", "emerging", "fading"):
        np.testing.assert_array_equal(getattr(actual, field), getattr(expected, field))
    print(metrics_table(metrics))
    print("Delays: all / detectable, conditional on timely hits in [onset,onset+1].")
    print("Misses are not zero delay; count eligibility uses expectation, not observed counts.")
    print("Head methods use S6.4, NOT the literal S6.2 score rule; p threshold is fixed at 0.5.")
    print("Literal EMA alpha=0.12; EMA+head fixes w=0,b=2 (alpha=1-sigmoid(2)).")
    for name in ("amplitude_lt_3", "ramps", "expected_count_below_min_in_first_two", "detectable"):
        fraction = diagnosed["fractions"][name]
        share = "n/a" if fraction is None else f"{fraction:.4%}"
        print(f"Diagnosis {name}: {diagnosed[name]}/{diagnosed['persistent_events']} ({share})")
    print("Diagnosis detail: " + json.dumps(diagnosed, sort_keys=True))
    print("e>=2 requires x>=3*s_previous+2*eps; noisy observed memory can fall below true base.")
    for name, fraction in diagnosed["retention_gt_0.99_fraction"].items():
        print(f"{name}: retention a>0.99 in {fraction:.2%} of held-out theme-buckets.")
    if diagnosed["retention_gt_0.99_fraction"]["literal gate"] > 0.5:
        print("The literal gate's F1 edge over literal EMA comes from frozen memory, not a learned "
              "update rule; its Fading flags are not meaningful.")
    for name, result in (("literal gate", literal), ("EMA+head", ema), ("gate+head", fit)):
        objective = "BCE" if name == "literal gate" else "BCE+L2"
        print(f"{name} training {objective}: {result.initial_loss:.8f} -> {result.final_loss:.8f}")
        print(f"{result.optimizer}: success={result.optimizer_success}, "
              f"nfev={result.nfev}, nit={result.nit}; {result.message}")
        parameters = result.params.to_dict()
        if name == "EMA+head":
            parameters["detector"] = name
        print(f"{name} params: " + json.dumps(parameters))
    for name, passed in verdicts.items():
        print(f"E3 {name}: {'PASS' if passed else 'FAIL'}")
    if fit.diagnostics()["near_zero_w"]:
        print("Near-zero w: constant-retention EMA, not a learned feature-gate win.")
    if not fit.diagnostics()["improved"]:
        print("Training did not improve BCE+L2; retained initial parameters.")
    difference = metrics["gate+head"]["bucket_f1"] - metrics["EMA+head"]["bucket_f1"]
    print(f"Gate contribution vs EMA+head: bucket F1 delta={difference:+.8f}.")
    if difference <= 0:
        print("The learned gate adds no measured bucket-F1 benefit over EMA+head.")
    print("One held-out seed is not a statistical-significance claim.")
    print(f"E3 overall: {'PASS' if payload['e3_passed'] else 'FAIL'}")
    print(f"Wrote and read-back verified {target}")
    return 0  # A failed scientific hypothesis is reported, not a failed artifact write.


if __name__ == "__main__":
    raise SystemExit(main())
