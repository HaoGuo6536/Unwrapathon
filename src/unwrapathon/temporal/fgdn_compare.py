"""Offline, one-shot comparison of exported FGDN scores with saved E10 results."""

import argparse
import hashlib
import json
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from unwrapathon.paths import cache_dir
from unwrapathon.temporal.centroids import BURN_IN
from unwrapathon.temporal.drift_synthetic import (
    HELDOUT_SEEDS,
    VALIDATION_SEEDS,
    calibrate,
    make_panel,
    metric_counts,
    pooled,
    summarise,
)
from unwrapathon.temporal.vector_gate import (
    VectorParams,
    run_vector_gate,
    shifting_flags,
)

# Frozen training readout from the supplied score log, not a comparison fit.
SCORES_SHA256 = "5244f6f1e704cdceab011437bd77effdc01c8f08def1c27ba16662f2fa486c38"
PREREGISTRATION_SHA256 = "c82d9fece8785489488e8b8cd2f5af65e539464497880764621b22d93c6197db"
LABEL_KEYS = ("labels", "kinds", "starts", "lengths", "midpoints", "ends")
REAL_DATASETS = ("spotify_90d", "spotify_6w")


@dataclass(frozen=True)
class Readout:
    theta: float = 0.5511525869369507
    log_k: float = float(np.log(3.8438565731048584))


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_new_json(path, payload):
    """Never replace an experimental artifact, including a failed-run receipt."""
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(payload, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def claim_score(directory, payload):
    write_new_json(Path(directory) / "heldout.started.json", payload)


def score_flags(scores, threshold):
    """Adjacent defined observations qualify across gaps; NaNs never flag."""
    scores = np.asarray(scores, dtype=float)
    if scores.ndim != 2:
        raise ValueError("scores must have shape (K,T)")
    defined = np.isfinite(scores)
    return shifting_flags((scores >= threshold).astype(float), defined)


def calibrate_novelty(panel, novelty, readout=None):
    # Float64 preserves threshold equality consistently with score_flags.
    return calibrate(panel, np.asarray(novelty, dtype=float), readout or Readout())


def verify_score_split(scores, exports, benchmark, split, expected_seeds):
    """Check ordered identities, masks and shapes against the actual v2 export."""
    schema = exports["schema"]
    expected_shape = tuple(schema[f"{split}_defined"])
    for key in ("nu", "p"):
        value = scores[f"{split}_{key}"]
        if value.shape != expected_shape:
            raise ValueError(f"{split}_{key} shape mismatch against exports.json")
    for key in ("seed", "timestamps"):
        name = f"{split}_{key}"
        if (list(scores[name].shape) != schema[name]
                or not np.array_equal(scores[name], benchmark[name])):
            raise ValueError(f"{name} shape or identity mismatch against exports.json/benchmark")
    seeds = scores[f"{split}_seed"]
    if not np.array_equal(seeds, expected_seeds):
        raise ValueError(f"{split} seed mismatch")
    valid = benchmark[f"{split}_defined"] & (benchmark[f"{split}_n"] >= 5)
    if valid.shape != expected_shape:
        raise ValueError(f"{split} exported mask shape mismatch")
    valid[..., :BURN_IN] = False
    for key in ("nu", "p"):
        value = scores[f"{split}_{key}"]
        if (not np.array_equal(np.isfinite(value), valid)
                or not np.isnan(value[~valid]).all()):
            raise ValueError(f"{split}_{key} undefined/burn-in mask mismatch")
        upper = 2.000001 if key == "nu" else 1.
        if np.any((value[valid] < 0) | (value[valid] > upper)):
            raise ValueError(f"{split}_{key} outside score range")


def input_provenance(cache, scores_path):
    root = Path(__file__).resolve().parents[3]
    inputs = {name: sha256(cache / name) for name in (
        "exports.json", "development.json", "development.npz", "template_encodings.npz",
        "drift_benchmark.npz", "centroid_series.npz", "vector_params.json", "heldout.json")}
    sources = {name: sha256(root / name) for name in (
        "src/unwrapathon/temporal/fgdn_compare.py",
        "src/unwrapathon/temporal/drift_synthetic.py",
        "src/unwrapathon/temporal/vector_gate.py", "src/unwrapathon/temporal/centroids.py",
        "src/unwrapathon/temporal/train.py", "tests/fixtures/synthetic_topics.py")}
    return {"inputs": inputs, "sources": sources, "scores_sha256": sha256(scores_path),
            "preregistration_sha256": sha256(cache / "fgdn/preregistration.md"),
            "head": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()}


def validate_inputs(cache, scores, provenance):
    if provenance["scores_sha256"] != SCORES_SHA256:
        raise ValueError("scores do not match the registered artifact/readout")
    if provenance["preregistration_sha256"] != PREREGISTRATION_SHA256:
        raise ValueError("pre-registration changed or missing")
    exports, development = read_json(cache / "exports.json"), read_json(cache / "development.json")
    if (not exports["heldout_included"]
            or exports["drift_benchmark_sha256"] != provenance["inputs"]["drift_benchmark.npz"]
            or development["sha256"] != provenance["inputs"]["development.npz"]
            or development["template_sha256"] != provenance["inputs"]["template_encodings.npz"]):
        raise ValueError("v2 benchmark/development hash mismatch")
    if (scores["schema_version"].item() != 1 or scores["input_schema_version"].item() != 2
            or scores["burn_in"].item() != BURN_IN):
        raise ValueError("expected runner schema 1 over benchmark schema 2 with burn-in 14")
    return exports


def freeze_calibration(cache, scores, exports, provenance):
    directory = cache / "fgdn"
    target = directory / "calibration.json"
    if target.exists():
        frozen = read_json(target)
        if frozen["provenance"] != provenance:
            raise ValueError("frozen calibration input/source/HEAD mismatch")
        return frozen
    with np.load(cache / "development.npz", allow_pickle=False) as development:
        verify_score_split(scores, exports, development, "validation", VALIDATION_SEEDS)
        panel = {key: np.concatenate(development[f"validation_{key}"]) for key in LABEL_KEYS}
    novelty = scores["validation_nu"].reshape(panel["labels"].shape)
    params, calibration = calibrate_novelty(panel, novelty)
    fixed_p = summarise(metric_counts(panel, score_flags(
        scores["validation_p"].reshape(panel["labels"].shape), .5)))
    frozen = {"provenance": provenance, "at": datetime.now(UTC).isoformat(),
              "theta": params.theta, "calibration": calibration, "runner_p": fixed_p}
    write_new_json(target, frozen)
    return frozen


def e10_checks(row, baselines):
    return {"full_recall_ge_0_8": row["full_recall"]["value"] >= .8,
            "partial_recall_reported": row["partial_recall"]["value"] is not None,
            "blip_fpr_le_0_1": row["blip_fpr"]["value"] <= .1,
            "hits_in_window": row["full_recall"]["value"] >= .8
            and row["max_delay"] is not None and row["max_delay"] <= 2,
            "f1_beats_both": all(row["bucket_f1"] > baselines[m]["pooled"]["bucket_f1"]
                                 for m in ("ema", "no_memory"))}


def score_heldout(cache, scores, exports, frozen):
    directory = cache / "fgdn"
    # This is before identities are opened or make_panel can be called.
    claim_score(directory, {"provenance": frozen["provenance"],
                            "at": datetime.now(UTC).isoformat(), "seeds": HELDOUT_SEEDS,
                            "calibration_sha256": sha256(directory / "calibration.json")})
    rows = {"fgdn_nu": [], "fgdn_p": []}
    predictions_differ = False
    with (np.load(cache / "drift_benchmark.npz", allow_pickle=False) as benchmark,
          np.load(cache / "template_encodings.npz", allow_pickle=False) as templates):
        if benchmark["schema_version"].item() != 2 or benchmark["burn_in"].item() != BURN_IN:
            raise ValueError("wrong benchmark schema/burn-in")
        verify_score_split(scores, exports, benchmark, "heldout", HELDOUT_SEEDS)
        bank = templates["vectors"]
        # Reuse one exported centroid tensor; labels are generated once per panel.
        exported = {key: benchmark[f"heldout_{key}"] for key in
                    ("c", "n", "N", "defined", "seed", "timestamps")}
        nu, probabilities = scores["heldout_nu"], scores["heldout_p"]
        for i, seed in enumerate(HELDOUT_SEEDS):
            panel = make_panel(bank, seed)
            for key, values in exported.items():
                if not np.array_equal(panel[key], values[i], equal_nan=True):
                    raise ValueError(f"regenerated {key} mismatch for panel {i}")
            flags = {"fgdn_nu": score_flags(nu[i], frozen["theta"]),
                     "fgdn_p": score_flags(probabilities[i], .5)}
            predictions_differ |= not np.array_equal(flags["fgdn_nu"], flags["fgdn_p"])
            for name, counts in rows.items():
                counts.append(metric_counts(panel, flags[name]))
    baselines = read_json(cache / "heldout.json")["results"]
    results = {name: {"pooled": pooled(counts), "per_panel": counts}
               for name, counts in rows.items()}
    checks = {name: e10_checks(result["pooled"], baselines) for name, result in results.items()}
    result = {"results": results, "baseline_results": baselines, "checks": checks,
              "verdicts": {name: "PASS" if all(values.values()) else "FAIL"
                           for name, values in checks.items()},
              "predictions_differ": predictions_differ, "theta": frozen["theta"],
              "provenance": frozen["provenance"],
              "calibration_sha256": sha256(directory / "calibration.json")}
    write_new_json(directory / "heldout.json", result)
    return result


def flag_share(flags, defined):
    post = np.asarray(defined, bool).copy()
    post[:, :BURN_IN] = False
    total = int(post.sum())
    all_total = int(np.count_nonzero(defined))
    count = int(flags.sum())
    return {"flagged": count, "defined_post_burn_in": total,
            "share_post_burn_in": count / total if total else None,
            "defined_all": all_total, "share_all_defined": count / all_total if all_total else None,
            "latest_shifting": int(flags[:, -1].sum()), "themes": len(flags)}


def real_comparison(cache, scores, theta):
    params = VectorParams.from_dict(read_json(cache / "vector_params.json")["models"]["vector"]["params"])
    results = {}
    with np.load(cache / "centroid_series.npz", allow_pickle=False) as real:
        for dataset in REAL_DATASETS:
            arrays = {key[len(dataset) + 1:]: real[key] for key in real.files
                      if key.startswith(dataset + "_")}
            if arrays["schema_version"].item() != 2 or arrays["theme_scope"].item() != "top_level":
                raise ValueError("expected top-level v2 real export")
            for key in ("theme_ids", "origin", "bucket_seconds", "burn_in"):
                if not np.array_equal(scores[f"{dataset}_{key}"], arrays[key]):
                    raise ValueError(f"{dataset} {key} identity mismatch")
            valid = arrays["defined"] & (arrays["n"] >= 5)
            valid[:, :BURN_IN] = False
            methods = {}
            for name, suffix, threshold in (("fgdn_nu", "nu", theta), ("fgdn_p", "p", .5)):
                value = scores[f"{dataset}_{suffix}"]
                if value.shape != valid.shape or not np.array_equal(np.isfinite(value), valid):
                    raise ValueError(f"{dataset} score shape/mask mismatch")
                methods[name] = flag_share(score_flags(value, threshold), arrays["defined"])
            vector = run_vector_gate(arrays["c"], arrays["n"], arrays["N"], params,
                                     defined=arrays["defined"])
            methods["vector"] = flag_share(vector["shifting"], arrays["defined"])
            results[dataset] = methods
    return results


def comparison_table(result):
    rows = [("FGDN (nu)", result["results"]["fgdn_nu"]["pooled"])]
    if result["predictions_differ"]:
        rows.append(("FGDN (p, fixed .5)", result["results"]["fgdn_p"]["pooled"]))
    rows += [(label, result["baseline_results"][name]["pooled"])
             for label, name in (("vector gate", "vector"), ("EMA", "ema"), ("no-memory", "no_memory"))]
    lines = ["| Method | Full recall | Partial | Within | Blip FPR | Control FPR | Bucket F1 |",
             "|---|---|---|---|---|---|---|"]
    for name, row in rows:
        cells = []
        for key in ("full_recall", "partial_recall", "within_recall", "blip_fpr", "control_fpr"):
            value = row[key]
            lo, hi = value["wilson95"]
            cells.append(f"{value['hits']}/{value['total']} [{lo:.6f},{hi:.6f}]")
        lines.append(f"| {name} | " + " | ".join(cells) + f" | {row['bucket_f1']:.9f} |")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores", type=Path)
    parser.add_argument("--calibrate-only", action="store_true")
    args = parser.parse_args(argv)
    cache = cache_dir("drift") / "v2"
    directory = cache / "fgdn"
    scores_path = args.scores or directory / "fgdn_scores.npz"
    if not args.calibrate_only and (directory / "heldout.started.json").exists():
        raise FileExistsError("held-out receipt exists; refusing a second scoring")
    provenance = input_provenance(cache, scores_path)
    with np.load(scores_path, allow_pickle=False) as scores:
        exports = validate_inputs(cache, scores, provenance)
        frozen = freeze_calibration(cache, scores, exports, provenance)
        print("PREREGISTRATION sha256=" + provenance["preregistration_sha256"], flush=True)
        print("CALIBRATION " + json.dumps({"theta": frozen["theta"],
              "margin_target_met": frozen["calibration"]["feasible"],
              "selected": frozen["calibration"]["selected"]}, sort_keys=True), flush=True)
        print("VALIDATION runner_p_fixed_0.5 " + json.dumps(frozen["runner_p"], sort_keys=True), flush=True)
        print("FROZEN calibration.json sha256=" + sha256(directory / "calibration.json"), flush=True)
        if args.calibrate_only:
            return 0
        result = score_heldout(cache, scores, exports, frozen)
        for name, row in result["results"].items():
            print("HELDOUT " + name + " " + json.dumps(row["pooled"], sort_keys=True), flush=True)
            print("E10 " + name + " " + result["verdicts"][name] + " "
                  + json.dumps(result["checks"][name], sort_keys=True), flush=True)
        print(comparison_table(result), flush=True)
        real = real_comparison(cache, scores, frozen["theta"])
        write_new_json(directory / "real.json", real)
        print("REAL " + json.dumps(real, sort_keys=True), flush=True)
        if input_provenance(cache, scores_path) != provenance:
            raise RuntimeError("comparison inputs/sources changed during execution")
        print("VERIFIED input/source hashes unchanged; synthetic thresholds are not real-data thresholds.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
