"""Offline PLAN-013 Part B: prepare, train, one-shot score, and real checks."""

import argparse
import hashlib
import json
import shutil
import subprocess
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np

from unwrapathon import io
from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord, Theme
from unwrapathon.embed.openai_model import MODEL as OPENAI_MODEL
from unwrapathon.temporal.buckets import bucketise
from unwrapathon.temporal.centroids import export_dataset
from unwrapathon.temporal.detector import detect, load_detector_params
from unwrapathon.temporal.drift_synthetic import (
    BGE_MODEL,
    HELDOUT_SEEDS,
    OPENAI_HELDOUT_SEEDS,
    TRAIN_SEEDS,
    VALIDATION_SEEDS,
    calibrate,
    encoded_templates,
    export_benchmark,
    join_panels,
    make_panel,
    metric_counts,
    pooled,
)
from unwrapathon.temporal.stage import run_stage
from unwrapathon.temporal.vector_gate import (
    VectorParams,
    fit_vector_gate,
    run_vector_gate,
)

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/cache/drift/v2"
PREREGISTRATION_SHA256 = "6b458783d0799ea9af69776dd9ff1612126734958c78c3530fdf36cd4e385bea"
EMBED_MODEL = BGE_MODEL
# PLAN-022: attempt 2 replicated per embedding space, each with its own directory,
# pre-registration and held-out seeds. main() selects one; the default is BGE/v2.
SPACES = {
    BGE_MODEL: ("v2", PREREGISTRATION_SHA256, HELDOUT_SEEDS),
    OPENAI_MODEL: ("openai_v1", "85b4e771dfcbed41bdfb840c47d1a07b64d2cb89d265707908735f70d833eabc",
                   OPENAI_HELDOUT_SEEDS),
}
VECTOR_CANDIDATES = ((.1, .001), (.1, .0001), (.3, .001), (.3, .0001))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def provenance():
    sources = {p.relative_to(ROOT).as_posix(): sha256(p)
               for p in sorted((ROOT / "src/unwrapathon/temporal").glob("*.py"))}
    return {"commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                "temporal_sources": sources,
                "temporal_sha256": hashlib.sha256(json.dumps(sources, sort_keys=True,
                                                        separators=(",", ":")).encode()).hexdigest(),
                "script_sha256": sha256(__file__),
                "scoped_status": subprocess.check_output(["git", "status", "--short", "--",
                    "src/unwrapathon/temporal", "scripts/train_vector_gate.py", "tests/test_drift.py",
                    "tests/test_temporal.py"], cwd=ROOT, text=True),
                "at": datetime.now(UTC).isoformat()}


def panels(bank, seeds):
    return [make_panel(bank, seed) for seed in seeds]


def predict(panel, params):
    return run_vector_gate(panel["c"], panel["n"], panel["N"], params, defined=panel["defined"])


def check_preregistration():
    digest = sha256(CACHE / "preregistration.md")
    if digest != PREREGISTRATION_SHA256:
        raise ValueError("pre-registration changed; experiment blocked")
    return digest


def prepare_experiment():
    design_hash = check_preregistration()
    if (CACHE / "development.npz").exists():
        raise FileExistsError("development panels already exist; preserved")
    bank, meta = encoded_templates(CACHE, EMBED_MODEL)
    training, validation = panels(bank, TRAIN_SEEDS), panels(bank, VALIDATION_SEEDS)
    schema = export_benchmark(CACHE / "development.npz", {"train": training, "validation": validation})
    io.write_json_atomic(CACHE / "development.json", {"provenance": provenance(), "encoding": meta,
        "schema": schema, "sha256": sha256(CACHE / "development.npz"),
        "design_sha256": design_hash, "template_sha256": sha256(CACHE / "template_encodings.npz")})
    # A validation STOP still leaves usable Part C development inputs, not test data.
    shutil.copyfile(CACHE / "development.npz", CACHE / "drift_benchmark.npz")
    io.write_json_atomic(CACHE / "exports.json", {"schema": schema,
        "heldout_included": False, "drift_benchmark_sha256": sha256(CACHE / "drift_benchmark.npz")})
    print(json.dumps({"action": "prepare", "training_panels": len(training),
                     "validation_panels": len(validation), "validation_blips": sum(
                         int((p["kinds"] == "blip").sum()) for p in validation)}, sort_keys=True))


def load_development():
    with np.load(CACHE / "development.npz", allow_pickle=False) as archive:
        result = {}
        for split in ("train", "validation"):
            keys = [key for key in archive.files if key.startswith(split + "_")]
            arrays = {key[len(split) + 1:]: archive[key] for key in keys}
            result[split] = [{key: array[i] for key, array in arrays.items()}
                             for i in range(len(arrays["seed"]))]
    return result


def validation_decision(models):
    rows = {name: model["calibration"]["selected"] for name, model in models.items()}
    vector = rows["vector"]
    checks = {"full_recall_ge_0_85": vector["full_recall"]["value"] >= .85,
              "blip_fpr_le_0_06": vector["blip_fpr"]["value"] <= .06,
              "blip_wilson_upper_le_0_08": vector["blip_fpr"]["wilson95"][1] <= .08,
              "f1_margin_ema_ge_0_01": vector["bucket_f1"] >= rows["ema"]["bucket_f1"] + .01,
              "f1_margin_no_memory_ge_0_01":
                  vector["bucket_f1"] >= rows["no_memory"]["bucket_f1"] + .01}
    return {"checks": checks, "passed": all(checks.values()),
            "decision": "GO" if all(checks.values()) else "STOP: E10 FAIL on validation"}


def train_experiment():
    design_hash = check_preregistration()
    if (CACHE / "vector_params.json").exists() or (CACHE / "heldout.started.json").exists():
        raise FileExistsError("frozen experiment exists; refusing overwrite/retraining")
    prepared = json.loads((CACHE / "development.json").read_text(encoding="utf-8"))
    if (prepared["design_sha256"] != design_hash
            or prepared["sha256"] != sha256(CACHE / "development.npz")
            or prepared["template_sha256"] != sha256(CACHE / "template_encodings.npz")
            or prepared["provenance"]["temporal_sha256"] != provenance()["temporal_sha256"]):
        raise ValueError("prepared source/input hash mismatch")
    with (CACHE / "training.started.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump({"provenance": provenance(), "design_sha256": design_hash}, stream, sort_keys=True)
    development = load_development()
    training = join_panels(development["train"])
    # Calibration needs labels/events/counts, not a second copy of all centroids.
    validation = {key: np.concatenate([p[key] for p in development["validation"]])
                  for key in ("labels", "kinds", "starts", "lengths", "midpoints", "ends")}
    candidates, models = [], {}
    jobs = [("vector", scale, penalty) for scale, penalty in VECTOR_CANDIDATES]
    jobs += [("ema", .1, .001), ("no_memory", .1, .001)]
    for index, (method, scale, penalty) in enumerate(jobs):
        print(f"FIT {index + 1}/{len(jobs)} {method} init_scale={scale} gate_l2={penalty}", flush=True)
        params, fit = fit_vector_gate(training["c"], training["n"], training["N"],
                                      training["labels"], method=method, init_scale=scale, l2=penalty)
        delta = np.concatenate([predict(p, params)["delta"] for p in development["validation"]])
        params, calibration = calibrate(validation, delta, params)
        model = {"params": params.to_dict(), "fit": fit, "calibration": calibration}
        if method == "vector":
            candidates.append(model)
        else:
            models[method] = model
        io.write_json_atomic(CACHE / f"candidate_{index + 1}.json", model)
        print(json.dumps({"candidate": index + 1, "method": method, "fit": fit,
                          "validation": calibration["selected"],
                          "margin_target_met": calibration["feasible"]}, sort_keys=True), flush=True)
    selected = max(range(len(candidates)), key=lambda i: candidates[i]["calibration"]["selected"]["bucket_f1"])
    models["vector"] = candidates[selected]
    decision = validation_decision(models)
    io.write_json_atomic(CACHE / "vector_params.json", {"models": models, "provenance": provenance(),
        "selected_candidate": selected + 1, "vector_candidates": candidates,
        "validation_stop_rule": decision, "design_sha256": design_hash,
        "development_sha256": sha256(CACHE / "development.npz"),
        "template_sha256": sha256(CACHE / "template_encodings.npz"),
        "seeds": {"train": TRAIN_SEEDS, "validation": VALIDATION_SEEDS, "heldout": HELDOUT_SEEDS}})
    print("FROZEN vector_params.json sha256=" + sha256(CACHE / "vector_params.json"), flush=True)
    print("VALIDATION method theta full partial within blip control bucket_F1", flush=True)
    for method in ("vector", "ema", "no_memory"):
        row = models[method]["calibration"]["selected"]
        values = [f"{row[key]['hits']}/{row[key]['total']}" for key in
                  ("full_recall", "partial_recall", "within_recall", "blip_fpr", "control_fpr")]
        print(f"VALIDATION {method} {row['theta']:.9f} {' '.join(values)} {row['bucket_f1']:.9f}", flush=True)
    print("VALIDATION STOP RULE " + json.dumps(decision, sort_keys=True), flush=True)


def claim_score(directory, payload):
    # Exclusive receipt is kept even if execution fails. No automatic retries.
    with (directory / "heldout.started.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(payload, stream, sort_keys=True, indent=2)


def score_experiment():
    model_path = CACHE / "vector_params.json"
    payload = json.loads(model_path.read_text(encoding="utf-8"))
    decision = validation_decision(payload["models"])
    if not decision["passed"]:
        raise RuntimeError("validation STOP: E10 FAIL; held-out seeds remain unspent")
    if payload["validation_stop_rule"] != decision:
        raise ValueError("frozen validation decision mismatch")
    if payload["design_sha256"] != check_preregistration():
        raise ValueError("frozen pre-registration mismatch")
    if payload["seeds"] != {"train": TRAIN_SEEDS, "validation": VALIDATION_SEEDS, "heldout": HELDOUT_SEEDS}:
        raise ValueError("frozen seeds mismatch")
    measured = provenance()
    if any(measured[key] != payload["provenance"][key]
           for key in ("temporal_sha256", "script_sha256", "commit")):
        raise ValueError("sources/HEAD changed since training; held-out blocked")
    for key, name in (("development_sha256", "development.npz"),
                      ("template_sha256", "template_encodings.npz")):
        if payload[key] != sha256(CACHE / name):
            raise ValueError("frozen input hash mismatch")
    claim_score(CACHE, {"provenance": measured, "model_sha256": sha256(model_path), "seeds": HELDOUT_SEEDS})
    bank, _ = encoded_templates(CACHE, EMBED_MODEL)
    heldout = panels(bank, HELDOUT_SEEDS)
    results = {}
    for method, model in payload["models"].items():
        params = VectorParams.from_dict(model["params"])
        rows = [metric_counts(p, predict(p, params)["shifting"]) for p in heldout]
        results[method] = {"pooled": pooled(rows), "per_panel": rows}
        print("HELDOUT " + method + " " + json.dumps(results[method]["pooled"], sort_keys=True), flush=True)
    vector = results["vector"]["pooled"]
    checks = {"full_recall_ge_0_8": vector["full_recall"]["value"] >= .8,
                  "partial_recall_reported": vector["partial_recall"]["value"] is not None,
                  "blip_fpr_le_0_1": vector["blip_fpr"]["value"] <= .1,
                  "hits_in_window": vector["full_recall"]["value"] >= .8
                  and vector["max_delay"] is not None and vector["max_delay"] <= 2,
                  "f1_beats_both": all(vector["bucket_f1"] > results[m]["pooled"]["bucket_f1"]
                                    for m in ("ema", "no_memory"))}
    verdict = "PASS" if all(checks.values()) else "FAIL"
    print("E10 " + verdict + " " + json.dumps(checks, sort_keys=True), flush=True)
    # Save the measured result before the potentially slower export; never rescore to recover it.
    result = {"results": results, "checks": checks, "verdict": verdict, "provenance": measured,
              "model_sha256": sha256(model_path)}
    io.write_json_atomic(CACHE / "heldout.json", result)
    development = load_development()
    schema = export_benchmark(CACHE / "drift_benchmark.npz", {**development, "heldout": heldout})
    io.write_json_atomic(CACHE / "exports.json", {"schema": schema,
        "heldout_included": True, "drift_benchmark_sha256": sha256(CACHE / "drift_benchmark.npz")})
    print("EXPORT drift_benchmark.npz sha256=" + sha256(CACHE / "drift_benchmark.npz"), flush=True)


def real_checks():
    artifacts = {"legacy": ROOT / "data/cache/gate/gate_params.json",
                 "part_a_v3": ROOT / "data/cache/gate/gate_params_profiled_v2.json"}
    hashes = {key: sha256(path) for key, path in artifacts.items()}
    results, combined = {}, {}
    for dataset in ("spotify_90d", "spotify_6w"):
        directory = ROOT / "data/processed" / dataset
        input_names = ("records.jsonl", "themes.jsonl", "labels.jsonl", "block_embeddings.npy",
                       "block_ids.txt", "embed_stats.json", "dataset.json")
        inputs = {name: sha256(directory / name) for name in input_names}
        deployed_hash = sha256(directory / "temporal.json")
        deployed = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))
        legacy_params = load_detector_params(json.loads(artifacts["legacy"].read_text(encoding="utf-8")))
        if deployed["meta"]["gate_params"] != legacy_params.to_dict():
            raise RuntimeError("deployed gate differs from default; refusing to change artifact")
        records = io.read_jsonl(directory / "records.jsonl", EvidenceRecord)
        themes = io.read_jsonl(directory / "themes.jsonl", Theme)
        buckets = bucketise(themes, records, "app_store", Settings(), "day")
        labels = {}
        for line in (directory / "labels.jsonl").read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row.get("label"):
                labels[row["theme_id"]] = row["label"]["label"]
        results[dataset] = {"inputs": inputs, "artifacts": {}}
        for name, artifact in artifacts.items():
            # The default is A1's EMA since PLAN-016, so the legacy gate is loaded explicitly too.
            stats = run_stage(dataset, bucket="day", at=date(2026, 10, 16), artifact=artifact, write=False)
            if stats["gate_source"] != "trained":
                raise RuntimeError("requested artifact was not loaded")
            flags = stats["top_level_flag_days"]
            widgets = {key: labels[key] for key in flags if "widget" in labels.get(key, "").lower()}
            widget_flags = {key: "2026-10-16" in flags[key]["dates"] for key in widgets}
            outside = {key: sum(not "2026-10-14" <= day <= "2026-10-18" for day in row["dates"])
                       for key, row in flags.items()}
            feature_range = stats["feature_range"]
            checks = {"frozen_lt_0_1": stats["retention_gt_0.99_fraction"] < .1,
                          "no_e_range_fallback": not any(key in feature_range["fallback_features"]
                                                     for key in ("e", "log_ratio")),
                          "widget_flags_oct16": bool(widgets) and all(widget_flags.values()),
                          "outside_flag_days_le_3": all(value <= 3 for value in outside.values())}
            # Actual prefix replay, not merely looking up full-window score arrays.
            ids, n = buckets.theme_ids, buckets.n
            t = stats["at"]["bucket"]
            prefix = detect(n[:, :t + 1], np.asarray(stats["N"][:t + 1]),
                            load_detector_params(json.loads(artifact.read_text())), Settings())
            if not all(bool(prefix.emerging[ids.index(key), -1]) == value
                       for key, value in widget_flags.items()):
                raise RuntimeError("Oct 16 prefix replay differs from full-window flags")
            row = {"frozen": stats["retention_gt_0.99_fraction"],
                   "out_of_range": stats["out_of_range_fraction"], "feature_range": feature_range,
                   "widgets": widgets, "widget_flags": widget_flags, "outside_flag_days": outside,
                   "top_level_flag_days": flags, "labels": {key: labels.get(key) for key in flags},
                   "fallbacks": stats["fallbacks"], "checks": checks,
                   "verdict": "PASS" if all(checks.values()) else "FAIL"}
            results[dataset]["artifacts"][name] = row
            print("REAL " + dataset + " " + name + " " + json.dumps({key: row[key] for key in
                ("frozen", "out_of_range", "widgets", "widget_flags", "outside_flag_days", "checks", "verdict")},
                sort_keys=True), flush=True)
        if (inputs != {name: sha256(directory / name) for name in input_names}
                or sha256(directory / "temporal.json") != deployed_hash):
            raise RuntimeError("CONCURRENT-WRITER-HARD-STOP: real inputs/deployment changed during replay")
        # Restore the default latest readout exactly once, never persist the Oct 16 replay.
        run_stage(dataset, bucket="day")
        restored = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))
        if "at" in restored["meta"] or restored["meta"]["gate_params"] != deployed["meta"]["gate_params"]:
            raise RuntimeError("default deployment restoration failed")
        results[dataset]["restoration"] = {"no_meta_at": True, "gate_unchanged": True,
                                           "replay_nonwriting": True}
        arrays = export_dataset(directory)
        combined.update({dataset + "_" + key: value for key, value in arrays.items()})
        results[dataset]["temporal_sha256"] = sha256(directory / "temporal.json")
        results[dataset]["centroid_sha256"] = sha256(directory / "centroid_series.npz")
        if inputs != {name: sha256(directory / name) for name in input_names}:
            raise RuntimeError("CONCURRENT-WRITER-HARD-STOP: real inputs changed during checks")
    if hashes != {key: sha256(path) for key, path in artifacts.items()}:
        raise RuntimeError("scalar artifacts changed during checks")
    np.savez_compressed(CACHE / "centroid_series.npz", **combined)
    io.write_json_atomic(CACHE / "real_checks.json", {"results": results, "provenance": provenance(),
        "artifact_hashes": hashes, "centroid_sha256": sha256(CACHE / "centroid_series.npz"),
        "centroid_schema": {key: list(value.shape) for key, value in combined.items()}})
    print("DEPLOYMENT unchanged: A1 EMA (PLAN-016); legacy and v3 evaluated in memory. Pre-rebuild old embeddings.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "train", "score", "real"))
    parser.add_argument("--embed-model", choices=sorted(SPACES), default=BGE_MODEL)
    args = parser.parse_args(argv)
    if args.action == "real" and args.embed_model != BGE_MODEL:
        parser.error("real checks use the BGE-embedded spotify datasets only")
    global CACHE, EMBED_MODEL, HELDOUT_SEEDS, PREREGISTRATION_SHA256
    directory, PREREGISTRATION_SHA256, HELDOUT_SEEDS = SPACES[args.embed_model]
    CACHE, EMBED_MODEL = ROOT / "data/cache/drift" / directory, args.embed_model
    CACHE.mkdir(parents=True, exist_ok=True)
    {"prepare": prepare_experiment, "train": train_experiment,
     "score": score_experiment, "real": real_checks}[args.action]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
