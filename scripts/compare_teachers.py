"""Compare free Nous Portal models, and a fresh Gemini re-run, with the cached Gemini teacher.

Diagnostic only: nothing here changes teacher.jsonl or any splitter artifact. Only TRAIN rows
of the frozen selection are ever put in a prompt; TEST rows stay sealed. Every response is
cached under data/cache/teacher_compare/<annotator>/, so a rerun never re-pays.

Nous models are reached through the local `hermes proxy start --provider nous`, an
OpenAI-compatible server that attaches the Portal credential itself; this script never sees a
key. The Gemini re-run uses scripts/annotate_aspects.py's client and needs --load-env.
"""

import argparse
import hashlib
import importlib.util
import json
import math
import random
import re
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter, sleep

from unwrapathon import config
from unwrapathon.contracts import EvidenceRecord
from unwrapathon.ingest.split import boundary_counts, teacher_boundaries, word_spans
from unwrapathon.io import read_jsonl, write_json_atomic, write_jsonl_atomic
from unwrapathon.label.prompt import ASPECT_SYSTEM_PROMPT, build_aspect_prompt
from unwrapathon.label.schema import ASPECT_BATCH_SCHEMA

ROOT = Path(__file__).resolve().parents[1]
ASPECTS = ROOT / "data/cache/aspects"
# The teacher was frozen against the pre-rebuild records; the hash below is checked.
RECORDS = ROOT / "data/cache/prebuild-2026-10-21/spotify_90d/records.jsonl"
OUTPUT = ROOT / "data/cache/teacher_compare"
PROXY = "http://127.0.0.1:8645/v1"
SEED = 42
BATCH = 20
TEACHER = "gemini-teacher"
# A second run of the teacher's own model is a replicate, not an independent annotator.
REPLICATES = {"gemini-rerun"}

# Free Nous Portal models on 2026-10-21 (zero prompt and completion price), with the request
# options each one lists in its model card.
NOUS_MODELS = {
    "upstage/solar-mini4:free": {"structured": True, "effort": "low", "max_tokens": 32000},
    "stepfun/step-3.7-flash:free": {"structured": True, "effort": "low", "max_tokens": 32000},
    "reflection/beam-1.0-501b-a23b:free": {"structured": True, "effort": "low", "max_tokens": 32000},
    "ornith/ornith-1.5-122b:free": {"structured": False, "effort": "low", "max_tokens": 32000},
    # meituan/longcat-2.0:free is listed but returned HTTP 404 on every request (2026-10-21).
    "meituan/longcat-2.5-preview:free": {"structured": False, "effort": None, "max_tokens": 32000},
    "poolside/laguna-s-2.1:free": {"structured": False, "effort": None, "max_tokens": 32000},
    "poolside/laguna-xs-2.1:free": {"structured": False, "effort": None, "max_tokens": 30000},
}


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


annotator = load_script("annotate_aspects")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def slug(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)


def load_inputs(sample_size, seed):
    meta = json.loads((ASPECTS / "selection_meta.json").read_text(encoding="utf-8"))
    if hashlib.sha256(RECORDS.read_bytes()).hexdigest() != meta["identity"]["inputs"]["records.jsonl"]:
        raise ValueError("records.jsonl does not match the frozen teacher selection")
    records = {r.record_id: r for r in read_jsonl(RECORDS, EvidenceRecord)}
    lines = (ASPECTS / "teacher.jsonl").read_text(encoding="utf-8").splitlines()
    teacher = [row for row in map(json.loads, filter(None, lines))
               if row["split"] == "train" and row["status"] == "accepted"]
    rng = random.Random(seed)
    sample = []
    for half in ("detector", "random"):
        pool = sorted((row for row in teacher if row["selection_half"] == half), key=lambda r: r["record_id"])
        sample.extend(rng.sample(pool, sample_size // 2))
    if any(row["split"] != "train" for row in sample):
        raise AssertionError("TEST rows must never reach a prompt")
    return records, sorted(sample, key=lambda r: r["record_id"])


def extract_json(text):
    """Structured models return bare JSON; others may wrap it in a fence or prose."""
    if text is None:
        return None
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence:
        return fence.group(1)
    start, end = text.find("{"), text.rfind("}")
    return text[start:end + 1] if 0 <= start < end else text


def nous_request(model, options, user, timeout=900):
    body = {"model": model, "max_tokens": options["max_tokens"],
            "messages": [{"role": "system", "content": ASPECT_SYSTEM_PROMPT},
                         {"role": "user", "content": user}]}
    if options["structured"]:
        body["response_format"] = {"type": "json_schema", "json_schema": {
            "name": "aspect_batch", "strict": True, "schema": ASPECT_BATCH_SCHEMA}}
    if options["effort"]:
        body["reasoning"] = {"effort": options["effort"]}
    request = urllib.request.Request(f"{PROXY}/chat/completions", data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json",
                                              "Authorization": "Bearer local-proxy"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
            choice = (data.get("choices") or [{}])[0]
            usage = data.get("usage") or {}
            return {"text": (choice.get("message") or {}).get("content"),
                    "complete": choice.get("finish_reason") == "stop", "error": None,
                    "finish_reason": choice.get("finish_reason"), "model_served": data.get("model"),
                    "usage": {k: usage.get(k) for k in ("prompt_tokens", "completion_tokens", "cost")}}
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 500, 502, 503, 504) and attempt < 3:
                sleep(20 * (attempt + 1))
                continue
            return {"text": None, "complete": False, "error": f"HTTP {exc.code}"}
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if attempt < 3:
                sleep(20 * (attempt + 1))
                continue
            return {"text": None, "complete": False, "error": type(exc).__name__}
    return {"text": None, "complete": False, "error": "retries exhausted"}


def gemini_request(client, model, user):
    result = annotator.request_aspects(client, model, user)
    if result["error"] == "quota" and result.get("retry_delay") is not None:
        sleep(result["retry_delay"])
        result = annotator.request_aspects(client, model, user)
    return result


def annotate(name, call, records, sample, identity, *, cached_only=False):
    """Same prompt, batches and one feedback retry as the Gemini teacher received."""
    directory = OUTPUT / slug(name)
    directory.mkdir(parents=True, exist_ok=True)
    results, pending, calls, seconds = {}, [(row["record_id"], None) for row in sample], 0, 0.0
    for attempt in (1, 2):
        retry = []
        for i in range(0, len(pending), BATCH):
            chunk = pending[i:i + BATCH]
            batch = [records[rid] for rid, _ in chunk]
            failures = {rid: error for rid, error in chunk if error}
            prompt = build_aspect_prompt(batch, failures)
            key = digest({"annotator": name, "identity": identity, "system": ASPECT_SYSTEM_PROMPT,
                          "schema": ASPECT_BATCH_SCHEMA, "prompt": prompt})
            path = directory / f"response_{key}.json"
            if path.exists():
                envelope = json.loads(path.read_text(encoding="utf-8"))
            elif cached_only:
                envelope = {"response": {"text": None, "complete": False, "error": "not cached"}}
            else:
                started = perf_counter()
                response = call(prompt)
                calls += 1
                elapsed = perf_counter() - started
                seconds += elapsed
                envelope = {"key": key, "prompt": prompt, "response": response, "seconds": elapsed}
                if response["error"]:
                    write_json_atomic(directory / f"failure_{key}.json", envelope)
                else:
                    write_json_atomic(path, envelope)
            response = envelope["response"]
            text = extract_json(response.get("text")) if response.get("text") else None
            valid, failed = annotator.validate_batch(text, batch) if text else (
                {}, {r.record_id: response.get("error") or "empty or truncated response" for r in batch})
            for rid, points in valid.items():
                results[rid] = {"status": "accepted", "points": points, "attempts": attempt}
            for rid, error in failed.items():
                results[rid] = {"status": "failed", "points": [], "attempts": attempt, "error": error}
                # Only span-check failures are model feedback; an API error is resent as is.
                retry.append((rid, None if response.get("error") else error))
        pending = retry
        if not pending:
            break
    rows = [{"record_id": row["record_id"], **results[row["record_id"]]} for row in sample]
    write_jsonl_atomic(directory / "annotations.jsonl", rows)
    return {"name": name, "rows": rows, "new_calls": calls, "seconds": round(seconds, 1)}


def boundaries(record, points):
    found, _ = teacher_boundaries(record.content_raw, record.content, points)
    return found


def f1(hits, false_pos, false_neg):
    precision = hits / (hits + false_pos) if hits + false_pos else None
    recall = hits / (hits + false_neg) if hits + false_neg else None
    score = 2 * hits / (2 * hits + false_pos + false_neg) if hits + false_pos + false_neg else None
    return precision, recall, score


def kappa(pairs):
    """Cohen's kappa on 'more than one point' between two annotators."""
    n = len(pairs)
    if not n:
        return None
    observed = sum(a == b for a, b in pairs) / n
    pa, pb = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n
    expected = pa * pb + (1 - pa) * (1 - pb)
    return None if expected == 1 else (observed - expected) / (1 - expected)


def compare(records, truth_rows, test_rows):
    """test_rows scored against truth_rows on reviews both annotated; ±1-word E8 matching."""
    truth = {r["record_id"]: r for r in truth_rows if r["status"] == "accepted"}
    hits = false_pos = false_neg = 0
    multi, reviews = [], 0
    for row in test_rows:
        reference = truth.get(row["record_id"])
        if row["status"] != "accepted" or reference is None:
            continue
        record = records[row["record_id"]]
        h, fp, fn = boundary_counts(record.content, boundaries(record, row["points"]),
                                    boundaries(record, reference["points"]))
        hits, false_pos, false_neg, reviews = hits + h, false_pos + fp, false_neg + fn, reviews + 1
        multi.append((len(row["points"]) > 1, len(reference["points"]) > 1))
    precision, recall, score = f1(hits, false_pos, false_neg)
    return {"reviews": reviews, "hits": hits, "false_pos": false_pos, "false_neg": false_neg,
            "precision": precision, "recall": recall, "f1": score,
            "multi_point_agreement": sum(a == b for a, b in multi) / len(multi) if multi else None,
            "multi_point_kappa": kappa(multi)}


def word_index(record, offsets):
    index = {start: i for i, (start, _) in enumerate(word_spans(record.content))}
    return sorted(index[q] for q in offsets)


def consensus(records, panel, held_out):
    """Leave-one-out majority boundaries: a word gap that most other annotators cut within ±1."""
    others = {name: {r["record_id"]: r for r in rows if r["status"] == "accepted"}
              for name, rows in panel.items() if name != held_out}
    result = []
    for rid in sorted(set.intersection(*(set(rows) for rows in others.values()))):
        record = records[rid]
        votes = [word_index(record, boundaries(record, rows[rid]["points"])) for rows in others.values()]
        need = len(votes) // 2 + 1
        candidates = sorted({w for vote in votes for w in vote})
        support = {c: sum(any(abs(c - w) <= 1 for w in vote) for vote in votes) for c in candidates}
        chosen = []
        for c in sorted(candidates, key=lambda c: (-support[c], c)):
            if support[c] >= need and all(abs(c - k) > 1 for k in chosen):
                chosen.append(c)
        starts = [start for start, _ in word_spans(record.content)]
        result.append({"record_id": rid, "status": "accepted", "consensus_offsets": [starts[c] for c in chosen]})
    return result


def compare_to_consensus(records, consensus_rows, rows):
    by_id = {r["record_id"]: r for r in rows if r["status"] == "accepted"}
    hits = false_pos = false_neg = reviews = 0
    for row in consensus_rows:
        mine = by_id.get(row["record_id"])
        if mine is None:
            continue
        record = records[row["record_id"]]
        h, fp, fn = boundary_counts(record.content, boundaries(record, mine["points"]), row["consensus_offsets"])
        hits, false_pos, false_neg, reviews = hits + h, false_pos + fp, false_neg + fn, reviews + 1
    precision, recall, score = f1(hits, false_pos, false_neg)
    return {"reviews": reviews, "precision": precision, "recall": recall, "f1": score}


def describe(records, rows):
    accepted = [r for r in rows if r["status"] == "accepted"]
    points = [len(r["points"]) for r in accepted]
    return {"accepted": len(accepted), "failed": len(rows) - len(accepted),
            "mean_points": sum(points) / len(points) if points else None,
            "multi_point_share": sum(p > 1 for p in points) / len(points) if points else None,
            "boundaries": sum(len(boundaries(records[r["record_id"]], r["points"])) for r in accepted),
            "errors": dict(Counter(r.get("error") for r in rows if r["status"] != "accepted"))}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=int, default=100, help="TRAIN reviews, half per selection half")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--models", nargs="*", default=list(NOUS_MODELS))
    parser.add_argument("--gemini-rerun", action="store_true", help="one fresh Gemini pass (live, cached)")
    parser.add_argument("--load-env", action="store_true", help="read GEMINI_API_KEY for --gemini-rerun")
    parser.add_argument("--cached-only", action="store_true", help="score cached responses; make no API call")
    args = parser.parse_args(argv)
    if args.sample < 2 or args.sample % 2:
        parser.error("--sample must be an even number of at least 2")
    records, sample = load_inputs(args.sample, args.seed)
    identity = {"sample": [r["record_id"] for r in sample], "seed": args.seed, "batch": BATCH}
    jobs = {}
    for model in args.models:
        options = NOUS_MODELS[model]
        jobs[model] = (lambda prompt, m=model, o=options: nous_request(m, o, prompt))
    gemini_client = None
    if args.gemini_rerun and args.cached_only:
        jobs["gemini-rerun"] = None
    elif args.gemini_rerun:
        if args.load_env:
            config.load_env()
        gemini_client = annotator.make_aspect_client()
        gemini_model = config.Settings().gemini_label_model
        jobs["gemini-rerun"] = (lambda prompt: gemini_request(gemini_client, gemini_model, prompt))
    try:
        with ThreadPoolExecutor(max_workers=len(jobs) or 1) as pool:
            runs = list(pool.map(lambda item: annotate(item[0], item[1], records, sample, identity,
                                                       cached_only=args.cached_only), jobs.items()))
    finally:
        if gemini_client is not None:
            gemini_client.close()
    teacher = [{"record_id": r["record_id"], "status": "accepted", "points": r["points"]} for r in sample]
    panel = {TEACHER: teacher} | {run["name"]: run["rows"] for run in runs}
    # Majority voters: independent annotators that answered at least 75% of the sample.
    voters = {name: rows for name, rows in panel.items() if name not in REPLICATES
              and sum(r["status"] == "accepted" for r in rows) >= 0.75 * len(sample)}
    summary = {"sample": len(sample), "seed": args.seed, "split": "train only",
               "matching": "one-to-one boundary matching within one word (E8)",
               "majority_voters": sorted(voters), "annotators": {}}
    for name, rows in panel.items():
        entry = describe(records, rows)
        if name != TEACHER:
            entry["vs_gemini_teacher"] = compare(records, teacher, rows)
            run = next(r for r in runs if r["name"] == name)
            entry["new_calls"], entry["seconds"] = run["new_calls"], run["seconds"]
        if len(voters) >= 4:
            entry["vs_leave_one_out_majority"] = compare_to_consensus(records, consensus(records, voters, name), rows)
        summary["annotators"][name] = entry
    names = list(panel)
    summary["pairwise_f1"] = {a: {b: compare(records, panel[a], panel[b])["f1"] for b in names if b != a}
                              for a in names}
    write_json_atomic(OUTPUT / "summary.json", summary)
    print(f"{'annotator':38} {'ok':>4} {'pts':>5} {'multi':>6} {'P':>6} {'R':>6} {'F1':>6} {'kappa':>6} {'F1maj':>6}")
    for name, entry in summary["annotators"].items():
        vs = entry.get("vs_gemini_teacher", {})
        maj = entry.get("vs_leave_one_out_majority", {})

        def fmt(value):
            return "  -   " if value is None or (isinstance(value, float) and math.isnan(value)) else f"{value:6.3f}"
        print(f"{name:38} {entry['accepted']:>4} {entry['mean_points'] or 0:5.2f} "
              f"{entry['multi_point_share'] or 0:6.2f} {fmt(vs.get('precision'))} {fmt(vs.get('recall'))} "
              f"{fmt(vs.get('f1'))} {fmt(vs.get('multi_point_kappa'))} {fmt(maj.get('f1'))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
