"""Reduce change 18b's cached summaries and write its one-time selection receipt.

No transports or credentials: this reads data/cache/teacher_compare/ only. --select applies the
registered rule (docs/records/2026-10-21-teacher-guideline-v2.md) and refuses to overwrite an
existing guideline_selection.json.
"""

import argparse
import hashlib
import importlib.util
import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/cache/teacher_compare"
CANDIDATES = ("v2-aspect", "v2-claim")  # Registered order, the last tie-break.
spec = importlib.util.spec_from_file_location("comparison", ROOT / "scripts/compare_teachers.py")
comparison = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparison)


def summaries(cache=CACHE):
    """Latest summary per (dataset, seed, guideline); names carry time_ns, so sorted order is time."""
    found = {}
    for path in sorted(cache.glob("summary_*.json")):
        summary = json.loads(path.read_text(encoding="utf-8"))
        if "guideline" in summary:
            found[(summary["dataset"], summary["seed"], summary["guideline"])] = (path, summary)
    return found


def rank(candidates):
    """Eligible candidates by mean pairwise F1, then kappa (undefined last), then registered order."""
    eligible = [(path, row) for path, row in candidates if row["selection"]["eligible"]]

    def key(item):
        selection = item[1]["selection"]
        kappa = selection["mean_multi_point_kappa"]
        return (-selection["mean_pairwise_f1"], -(kappa if kappa is not None else float("-inf")),
                CANDIDATES.index(item[1]["guideline"]))
    return sorted(eligible, key=key)


def select(found, cache=CACHE):
    ranked = rank([found[("train", 42, name)] for name in CANDIDATES])
    if ranked:
        path, row = ranked[0]
        receipt = {"selected": row["guideline"], "selection": row["selection"], "dev_summary": path.name,
                   "dev_summary_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    else:
        receipt = {"selected": None, "reason": "No revised guideline passes the registered constraints",
                   "dev_summaries": {name: found[("train", 42, name)][0].name for name in CANDIDATES}}
    receipt["utc"] = datetime.now(UTC).isoformat()
    with (cache / "guideline_selection.json").open("x", encoding="utf-8") as stream:
        json.dump(receipt, stream, indent=2)
    return receipt


def audit(found):
    for key, (path, summary) in sorted(found.items()):
        score = summary["selection"]
        print("\nSUMMARY", key, path.name)
        print("score / kappa / eligible", score["mean_pairwise_f1"], score["mean_multi_point_kappa"], score["eligible"])
        for pair in score["pairs"]:
            print("PAIR", pair["a"], pair["b"], "n", pair["reviews"], "TP/FP/FN",
                  pair["hits"], pair["false_pos"], pair["false_neg"], "F1", pair["f1"], "kappa", pair["multi_point_kappa"])
        for name in comparison.VOTERS:
            print("VOTER", name, json.dumps(summary["annotators"][name]))
    original = json.loads((CACHE / "guideline_original_cache_hashes.json").read_text(encoding="utf-8"))
    if any(hashlib.sha256((CACHE / name).read_bytes()).hexdigest() != value for name, value in original.items()):
        raise AssertionError("an original comparison cache file changed")
    print("Original caches byte-identical:", len(original))
    usage = json.loads((CACHE / "guideline_dev_ids.json").read_text(encoding="utf-8"))
    if set(usage["record_ids"]) != {rid for ids in usage["groups"].values() for rid in ids}:
        raise AssertionError("record_ids is not the union of its groups")
    if set(usage["groups"]["train_seed42"]) & set(usage["groups"]["train_seed43"]):
        raise AssertionError("dev and confirmation samples overlap")
    print("Usage groups:", {name: len(ids) for name, ids in usage["groups"].items()}, "union", len(usage["record_ids"]))
    teacher = [json.loads(line) for line in
               (comparison.ASPECTS / "teacher.jsonl").read_text(encoding="utf-8").splitlines() if line]
    if {r["record_id"] for r in teacher if r["split"] == "test"} & set(usage["record_ids"]):
        raise AssertionError("a TEST id was used")
    for name in ("gplay_apps", "steam_games"):
        if {r["record_id"] for r in teacher} & set(usage["groups"].get(name + "_seed44", ())):
            raise AssertionError("domain sample overlaps the existing teacher")
    print("No TEST ID used; domain samples disjoint from entire existing teacher")
    # The manifest was written on Windows with backslash separators.
    known = {name.replace("\\", "/") for name in original}
    new = [path for path in CACHE.rglob("response_*.json") if path.relative_to(CACHE).as_posix() not in known]
    costs = {str(json.loads(path.read_text(encoding="utf-8"))["response"].get("usage", {}).get("cost")) for path in new}
    print("New successful response envelopes:", len(new), "reported costs:", sorted(costs))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--select", action="store_true", help="write the one-time selection receipt")
    args = parser.parse_args(argv)
    found = summaries()
    if args.select:
        print("SELECTION RECEIPT", json.dumps(select(found)))
    audit(found)


if __name__ == "__main__":
    main()
