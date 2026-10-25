"""Offline subprocess fixture: no pipeline imports, providers, models or network."""

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--processed-root", type=Path, required=True)
    parser.add_argument("--labels-cache", type=Path, required=True)
    parser.add_argument("--mode", default="success")
    parser.add_argument("--answers", type=int, default=0)
    parser.add_argument("--delay", type=float, default=0.12)
    parser.add_argument("--steam")
    parser.add_argument("--gplay")
    parser.add_argument("--dataset")
    parser.add_argument("--question")
    parser.add_argument("--offline", action="store_true")
    args, _ = parser.parse_known_args()
    args.labels_cache.mkdir(parents=True, exist_ok=True)
    if args.mode == "grandchild":
        (args.labels_cache / "grandchild.pid").write_text(str(os.getpid()))
        i = 0
        while True:
            (args.labels_cache / f"grandchild-{i}.json").write_text("{}")
            i += 1
            time.sleep(args.delay)
    slug = args.dataset or ("steam_" + args.steam if args.steam else "gplay_" + args.gplay.lower().replace(".", "_"))
    directory = args.processed_root / slug
    directory.mkdir(parents=True, exist_ok=True)
    source = "steam" if args.steam or slug.startswith("steam_") else "app_store"
    app_id = args.steam or args.gplay or slug.removeprefix("steam_")
    raw = args.processed_root.parent / "raw" / source / app_id / (datetime.now(UTC).date().isoformat() + ".jsonl")
    (directory / "dataset.json").write_text(json.dumps({"source_type": source, "raw_files": [str(raw)],
                                                       "created_at": time.time(), "window_days": 90}))
    if args.mode in {"rehearse1", "rehearse2"}:
        print("quota stop is not a build quota signal", flush=True)
        print("FAILED rehearsal: fixture failure", flush=True)
        return int(args.mode[-1])
    if args.mode == "environment":
        print("ENVIRONMENT: " + json.dumps({key: os.environ.get(key) for key in
              ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE")}), flush=True)
    if args.mode == "rehearse":
        assert args.question
        with (directory / "ransom_rehearsals.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"attempts": [{"fixture": True}] * args.answers}) + "\n")
        print(f"VERIFIED: FRAGMENTS; attempts={args.answers}; ranking=fixture; latency_s=0.001", flush=True)
        return 0
    if args.mode == "store_down":
        print(f"RuntimeError: Steam GetAppReviews request failed for app {app_id} after 0 pages (0 reviews)",
              file=sys.stderr, flush=True)
        print(f"FAILED pull steam app {app_id}: exit 1", file=sys.stderr, flush=True)
        return 1
    if args.mode == "cached":
        print(f"{app_id}: cached ({raw}); existing pull settings are unchanged", flush=True)
    else:
        print(f"{app_id}: pulled ({raw})", flush=True)
    print(f"{app_id}: {0 if args.mode == 'zero' else 12} non-empty raw records", flush=True)
    if args.mode == "zero":
        print("FAILED pull: 0 reviews in fixture", file=sys.stderr, flush=True)
        return 1
    if args.mode == "tree":
        command = [sys.executable, __file__, "--processed-root", str(args.processed_root),
                   "--labels-cache", str(args.labels_cache), "--mode", "grandchild", "--delay", str(args.delay)]
        subprocess.Popen(command)
    if args.mode in {"sleep", "tree"}:
        while True:
            time.sleep(0.1)
    for stage in ("ingest", "embed", "themes", "temporal", "label", "purity", "group", "report", "unwrapped"):
        if stage == "label" and not args.offline:
            for i in range(args.answers):
                path = args.labels_cache / f"label-{i}.json"
                if path.exists():
                    print(f"cache hit: {path.name}", flush=True)
                    continue
                path.write_text("{}")
                time.sleep(args.delay)
        if stage == "purity" and args.mode == "quota":
            print("purity: quota stop; resume --from purity (membership not published)", flush=True)
            print("FAILED pipeline: exit 2", file=sys.stderr, flush=True)
            return 2
        print(f"{stage}: 0.123s", flush=True)
        time.sleep(0.025)
    if args.mode == "exit2":
        print("FAILED pipeline: not a quota failure", file=sys.stderr, flush=True)
        return 2
    if args.mode == "fail":
        print("FAILED pipeline: fixture failure", file=sys.stderr, flush=True)
        print("HINT: small pulls can give no themes because of the cluster floor", file=sys.stderr, flush=True)
        return 1
    payload = json.loads((Path(__file__).parent / "run_fixture.json").read_text(encoding="utf-8"))
    payload.update(dataset=slug, source_type=source)
    (directory / "run.json").write_text(json.dumps(payload), encoding="utf-8")
    if args.mode == "tiny":
        print("WARNING: fewer than 2 themes. Small pulls may produce few or no clusters because of the cluster floor.")
    if args.mode == "verbose":
        for i in range(250):
            print(f"fixture log {i}")
    print("Records: 12; themes: 3; topics: 2", flush=True)
    print("Theme verdicts (including children): VERIFIED=1, PARTIAL=1, REJECTED=1, UNLABELLED=1", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
