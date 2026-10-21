"""Offline E3 training; --experiment separates ceiling, training and one-shot scoring."""

import argparse
import hashlib
import json
import subprocess
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from unwrapathon import io, paths
from unwrapathon.config import Settings
from unwrapathon.temporal.detector import HEAD_THRESHOLD, detect, load_detector_params
from unwrapathon.temporal.gate import run_gate
from unwrapathon.temporal.profile import GateProfile, fit_profile
from unwrapathon.temporal.signals import persist_flags
from unwrapathon.temporal.synthetic import make_series
from unwrapathon.temporal.train import (
    diagnosis,
    e3_verdicts,
    evaluate,
    event_metrics,
    metrics_table,
    panel_summary,
    score_bars,
    select_threshold,
    train_detector,
    train_gate,
    train_panels,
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
    parser.add_argument("--rescore", type=Path, help="score an existing artifact; never retrain")
    parser.add_argument("--profile", nargs="?", const="spotify_90d", metavar="JSON",
                        help="fit spotify_90d (no argument), or load a hashed profile JSON")
    parser.add_argument("--experiment", choices=("ceiling", "train", "score"),
                        help="pre-registered multi-panel v2 experiment; separate irreversible score")
    args = parser.parse_args(argv)
    if args.experiment:
        return experiment(args.experiment, args.maxiter)
    if args.rescore:
        if args.profile:
            parser.error("--rescore uses the artifact's embedded profile, not --profile")
        payload = json.loads(args.rescore.read_text(encoding="utf-8"))
        generator = payload["generator"]
        profile = GateProfile.from_dict(payload["profile"]) if payload.get("profile") else None
        heldout = make_series(generator["K"], generator["T"], payload["seeds"]["heldout"],
                              profile=profile)
        bars = score_bars(heldout, payload)
        for name, result in bars.items():
            print(f"{name}: e>={result['threshold']:g}; E3 {'PASS' if result['passed'] else 'FAIL'}")
            print(metrics_table(result["metrics"]))
            print(json.dumps(result["e3"], sort_keys=True))
        print("Head methods retain p>=0.5, not the literal e threshold; no parameters changed.")
        target = args.rescore.with_name(args.rescore.stem + "_rescore.json")
        io.write_json_atomic(target, bars)
        print(f"Wrote {target}; source artifact unchanged.")
        return 0
    if args.themes < 4 or args.buckets < 16 or args.maxiter < 1:
        parser.error("need themes >=4, buckets >=16, maxiter >=1")
    if min(args.train_seed, args.heldout_seed) < 0 or args.train_seed == args.heldout_seed:
        parser.error("train/heldout seeds must be nonnegative and distinct")
    settings = Settings()
    profile = None
    if args.profile:
        if args.profile == "spotify_90d":
            profile = fit_profile(paths.data_dir() / "processed" / "spotify_90d")
            io.write_json_atomic(paths.cache_dir("gate") / "profile.json", profile.to_dict())
        else:
            profile = GateProfile.from_dict(json.loads(Path(args.profile).read_text(encoding="utf-8")))
        args.themes, args.buckets = profile.K, profile.T
        print("Profile: " + json.dumps(profile.to_dict(), sort_keys=True))
    training = make_series(args.themes, args.buckets, args.train_seed, profile=profile)
    literal = train_gate(training, settings, maxiter=args.maxiter)
    ema = train_detector(training, settings, fixed_ema=True, maxiter=args.maxiter)
    fit = train_detector(training, settings, maxiter=args.maxiter)
    # Construct held-out data only AFTER all fitting; never select on its metrics.
    heldout = make_series(args.themes, args.buckets, args.heldout_seed, profile=profile)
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
        "working_tree": working_tree(),
        "generator": {"version": 2 if profile else 1, "K": args.themes, "T": args.buckets,
                      "bucket_days": 1},
        "profile": profile.to_dict() if profile else None,
        "profile_hash": profile.content_hash if profile else None,
        "settings": {key: value for key, value in asdict(settings).items() if key in {
            "gate_bias_init", "ema_alpha", "emerging_threshold", "emerging_min_n",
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
            "objective": "class/event-weighted BCE + L2; bounded raw gate",
            "scaling": "training-only initial EMA population mean/std; frozen",
            "eligibility": "persistent; observed n >= min_n at onset and onset+1",
            "head_features": ["log_ratio", "log_share", "log1p_n", "gap", "reserved_zero"],
            "ema_head_memory": "w=0,b=2 fixed; alpha=1-sigmoid(2)",
        },
        "diagnosis": diagnosed,
        "metrics": metrics, "e3": verdicts, "e3_passed": all(verdicts.values()),
        "metric_window": "[onset,onset+1] inclusive; delays conditional on timely hits",
    }
    # Both readings use the SAME fitted parameters; no original-threshold retrain.
    payload["bars"] = score_bars(heldout, payload)
    target = paths.cache_dir("gate") / ("gate_params_profiled.json" if profile else "gate_params.json")
    io.write_json_atomic(target, payload)
    restored_payload = json.loads(target.read_text(encoding="utf-8"))
    if restored_payload != payload:
        raise RuntimeError("artifact read-back mismatch")
    restored = load_detector_params(restored_payload)
    if restored != fit.params:
        raise RuntimeError("parameter round-trip mismatch")
    expected = detect(heldout.n, heldout.N, fit.params, settings)
    actual = detect(heldout.n, heldout.N, restored, settings)
    for field in ("x", "s", "a", "e", "p", "emerging", "fading"):
        np.testing.assert_array_equal(getattr(actual, field), getattr(expected, field))
    print("Amended bar (e>=1, guard-eligible events):")
    print(metrics_table(metrics))
    print("Original context (e>=2, all events; same fitted parameters):")
    print(metrics_table(payload["bars"]["original"]["metrics"]))
    print("Original E3: " + json.dumps(payload["bars"]["original"]["e3"], sort_keys=True))
    print("Delays: all / detectable, conditional on timely hits in [onset,onset+1].")
    print("Pass eligibility uses observed counts; detectable_* reports expected counts.")
    print("The delay check is redundant with the timely hit window.")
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
        print("The literal gate's memory is largely frozen; do not interpret its scores as a "
              "learned adaptive update rule or its Fading flags as meaningful.")
    for name, result in (("literal gate", literal), ("EMA+head", ema), ("gate+head", fit)):
        objective = "BCE+L2" if name == "literal gate" else "class/event-weighted BCE+L2"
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


TRAIN_SEEDS = tuple(range(100, 164))
VALIDATION_SEEDS = tuple(range(3, 43))
HELDOUT_SEEDS = tuple(range(1000, 1064))


def working_tree() -> str:
    status = subprocess.run(["git", "status", "--porcelain"], check=True,
                            cwd=Path(__file__).resolve().parents[1], capture_output=True,
                            text=True, timeout=10).stdout
    return "uncommitted changes" if status else "clean"


def print_summary(label: str, summary: dict) -> None:
    row, ci = summary["pooled"], summary["wilson95"]
    print(f"{label}: " + json.dumps(row, sort_keys=True))
    print("  Wilson95: " + json.dumps(ci, sort_keys=True))
    keys = ("observed_recall", "detectable_recall", "persistent_recall", "blip_fpr",
            "bucket_f1", "mean_delay", "observed_mean_delay", "max_delay")
    print("  Panel [min,p05,median,p95,max]: " + json.dumps(
        {k: summary["per_panel"][k] for k in keys}, sort_keys=True))


def experiment(action: str, maxiter: int) -> int:
    """Frozen split; no held-out construction on the ceiling/training paths."""
    directory = paths.cache_dir("gate")
    profile_path = directory / "profile_v2.json"
    ceiling_path = directory / "ceiling_v2.json"
    model_path = directory / "gate_params_profiled_v2.json"
    result_path = directory / "heldout_v2.json"
    receipt = directory / "heldout_v2.started.json"
    settings = Settings()
    if action != "score" and receipt.exists():
        raise RuntimeError("held-out scoring has started; this generation is frozen")
    if action == "ceiling":
        profile = fit_profile(paths.data_dir() / "processed" / "spotify_90d")
        io.write_json_atomic(profile_path, profile.to_dict())
        print("Profile: " + json.dumps(profile.to_dict(), sort_keys=True))
        panels = [make_series(seed=s, profile=profile) for s in VALIDATION_SEEDS]
        rows = [event_metrics(p, persist_flags(p.labels & (p.n >= settings.emerging_min_n),
                                              settings.emerging_persist), settings) for p in panels]
        summary = panel_summary(rows)
        passed = (summary["pooled"]["observed_recall"] or 0) >= .95
        evidence = {"profile_hash": profile.content_hash, "seeds": VALIDATION_SEEDS,
                    "summary": summary, "passed": passed}
        io.write_json_atomic(ceiling_path, evidence)
        print_summary("Validation label-aware guarded ceiling", summary)
        print(f"Ceiling gate: {'PASS' if passed else 'STOP'}; cap_panels="
              f"{sum(p.cap_themes > 0 for p in panels)}/{len(panels)}")
        # Profile diagnostics are training/development seeds, not held-out seeds.
        sample = make_series(seed=700, profile=profile, inject_events=False)
        fitted = fit_profile(n=sample.n, N=sample.N)
        print("Profile-only round-trip seed=700 (injections off): " + json.dumps({
            "coverage": fitted.coverage, "target_coverage": profile.coverage,
            "top_share": fitted.rank_shares[0], "target_top_share": profile.rank_shares[0],
            "coverage_relative_error": abs(fitted.coverage / profile.coverage - 1),
            "top_relative_error": abs(fitted.rank_shares[0] / profile.rank_shares[0] - 1),
            "base_sum": float(sample.base[:, 0].sum()), "cap_themes": sample.cap_themes}, sort_keys=True))
        return 0 if passed else 2
    profile = GateProfile.from_dict(json.loads(profile_path.read_text(encoding="utf-8")))
    ceiling = json.loads(ceiling_path.read_text(encoding="utf-8"))
    if not ceiling["passed"] or ceiling["profile_hash"] != profile.content_hash:
        raise RuntimeError("matching passing validation ceiling required before fitting/scoring")
    if action == "train":
        panels = [make_series(seed=s, profile=profile) for s in TRAIN_SEEDS]
        validation = [make_series(seed=s, profile=profile) for s in VALIDATION_SEEDS]
        fits = {name: train_panels(panels, settings, method=name, maxiter=maxiter,
                                  event_loss_weight=.5)
                for name in ("gate", "EMA+head", "gate+head")}
        selection = {}
        for name in ("EMA+head", "gate+head"):
            params, selection[name] = select_threshold(validation, fits[name].params, settings)
            fits[name] = replace(fits[name], params=params)
        payload = {**fits["gate+head"].params.to_dict(), "commit": commit_id(),
                   "evaluation_base_commit": "4caefef",
                   "working_tree": working_tree(), "trained_at": datetime.now(UTC).isoformat(),
                   "profile": profile.to_dict(), "profile_hash": profile.content_hash,
                   "seeds": {"train": TRAIN_SEEDS, "validation": VALIDATION_SEEDS,
                             "heldout": HELDOUT_SEEDS},
                   "generator": {"version": 3, "K": profile.K, "T": profile.T, "bucket_days": 1},
                   "settings": {k: getattr(settings, k) for k in (
                       "emerging_threshold", "emerging_min_n", "emerging_persist", "eps")},
                   "controls": {"literal gate": {"params": fits["gate"].params.to_dict()},
                                "EMA+head": {"params": fits["EMA+head"].params.to_dict()}},
                   "training": {k: v.diagnostics() for k, v in fits.items()},
                   "selection": selection,
                   "protocol": {"onset_weight": 8, "class_balance": True, "l2": .001,
                                "event_loss_weight": .5,
                                "retention_upper_bound": .98, "maxiter": maxiter}}
        io.write_json_atomic(model_path, payload)
        restored = json.loads(model_path.read_text(encoding="utf-8"))
        assert load_detector_params(restored) == fits["gate+head"].params
        print(f"Final training: commit={payload['commit']} working_tree={payload['working_tree']}")
        print("Requested base=4caefef; protocol=" + json.dumps(payload["protocol"], sort_keys=True))
        print(f"Training seeds={TRAIN_SEEDS[0]}..{TRAIN_SEEDS[-1]}; validation="
              f"{VALIDATION_SEEDS[0]}..{VALIDATION_SEEDS[-1]}; held-out NOT generated")
        print(f"Profile hash={profile.content_hash}; cap_panels="
              f"{sum(p.cap_themes > 0 for p in panels)}/{len(panels)}")
        for name, fit in fits.items():
            print(name + " training: " + json.dumps(fit.diagnostics(), sort_keys=True))
            print(name + " params: " + json.dumps(fit.params.to_dict(), sort_keys=True))
            if name in selection:
                print(name + " validation selection: " + json.dumps(
                    {k: v for k, v in selection[name].items() if k != "candidates"}, sort_keys=True))
            retention = np.concatenate([run_gate(p.n, p.N, fit.params, settings).a.ravel()
                                        for p in validation])
            print(f"{name} validation retention_max={retention.max():.9f} "
                  f"fraction_gt_0.99={np.mean(retention > .99):.9f}")
        print("Artifact SHA256=" + hashlib.sha256(model_path.read_bytes()).hexdigest())
        return 0
    payload_bytes = model_path.read_bytes()
    payload = json.loads(payload_bytes)
    if payload["profile_hash"] != profile.content_hash or payload["seeds"]["heldout"] != list(HELDOUT_SEEDS):
        raise RuntimeError("frozen artifact/profile/split mismatch")
    # Claim exactly once BEFORE any held-out generation. A crash preserves this
    # receipt and requires an explicit successor decision, not a silent rerun.
    with receipt.open("x", encoding="utf-8") as stream:
        json.dump({"started_at": datetime.now(UTC).isoformat(), "seeds": HELDOUT_SEEDS,
                   "artifact_sha256": hashlib.sha256(payload_bytes).hexdigest()}, stream)
    per_panel = []
    for seed in HELDOUT_SEEDS:
        panel = make_series(seed=seed, profile=profile)
        per_panel.append({"seed": seed, "cap_themes": panel.cap_themes,
                          "bars": score_bars(panel, payload)})
    result = {"artifact_sha256": hashlib.sha256(payload_bytes).hexdigest(),
              "commit": commit_id(), "working_tree": working_tree(), "panels": per_panel,
              "summary": {}}
    for bar in ("amended", "original"):
        summaries = {name: panel_summary([p["bars"][bar]["metrics"][name] for p in per_panel])
                     for name in ("gate", "EMA", "z-score", "EMA+head", "gate+head")}
        verdict = e3_verdicts({k: v["pooled"] for k, v in summaries.items()}, original=bar == "original")
        result["summary"][bar] = {"methods": summaries, "e3": verdict, "passed": all(verdict.values())}
    io.write_json_atomic(result_path, result)
    assert json.loads(result_path.read_text(encoding="utf-8")) == result
    print(f"Held-out seeds=1000..1063 panels={len(per_panel)} "
          f"artifact_sha256={result['artifact_sha256']}")
    print(f"commit={result['commit']} working_tree={result['working_tree']} "
          f"cap_panels={sum(p['cap_themes'] > 0 for p in per_panel)}/{len(per_panel)}")
    for bar, summary in result["summary"].items():
        print(f"{bar}: E3 {'PASS' if summary['passed'] else 'FAIL'} "
              + json.dumps(summary["e3"], sort_keys=True))
        for name, row in summary["methods"].items():
            print_summary(name, row)
    print("Delay <=1 is redundant with the hit window; F1 has no binomial Wilson interval.")
    print("Learned heads keep their frozen p thresholds under both bars; e>=1/2 is literal only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
