"""Offline teacher selection; explicit --live for cached Gemini aspect annotation.

All writes stay in data/cache/aspects by default. No pipeline stages are run.
--load-env is live-only, opt-in, and never logs credentials or SDK error bodies.
"""

import argparse
import hashlib
import json
import os
import random
import sqlite3
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
from threading import local
from time import monotonic, perf_counter, sleep, time_ns

import numpy as np

from unwrapathon import config
from unwrapathon.contracts import EvidenceRecord, Theme
from unwrapathon.embed.model import ENCODING_SCHEME, Embedder
from unwrapathon.ingest.near_dupe import is_countable
from unwrapathon.ingest.split import (
    DETECTOR_VERSION,
    MARGIN,
    build_group_space,
    detect_review,
    word_spans,
)
from unwrapathon.io import (
    read_jsonl,
    write_bytes_atomic,
    write_json_atomic,
    write_jsonl_atomic,
)
from unwrapathon.label.aspect_guidelines import GUIDELINES, get_guideline
from unwrapathon.label.cache import cache_key
from unwrapathon.label.models import LabelAttempt
from unwrapathon.label.prompt import build_aspect_prompt
from unwrapathon.label.schema import ASPECT_BATCH_SCHEMA
from unwrapathon.themes.groups import group_themes
from unwrapathon.verify.matching import match_normalise
from unwrapathon.verify.verifier import verify

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data/processed/spotify_90d"
DEFAULT_OUTPUT = ROOT / "data/cache/aspects"
SEED = 42
BATCH_SIZE = 25
POLARITIES = {"positive", "negative", "neutral", "mixed"}
INPUT_FILES = ("records.jsonl", "themes.jsonl", "labels.jsonl", "block_embeddings.npy",
               "block_ids.txt", "embed_stats.json")


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def eligible(record: EvidenceRecord) -> bool:
    return is_countable(record) and len(record.content) >= 20 and len(word_spans(record.content)) >= 4


class CanonicalPool:
    """Independent model per worker; every forward still contains exactly one text."""

    encoding_scheme = ENCODING_SCHEME

    def __init__(self, model_name, workers=4):
        self.model_name, self.workers = model_name, workers
        self.pool, self.state = ThreadPoolExecutor(max_workers=workers), local()

    def _encode(self, texts):
        if not hasattr(self.state, "embedder"):
            self.state.embedder = Embedder(model_name=self.model_name, fallback=None, batch_size=1)
        return self.state.embedder.encode(texts)

    def encode(self, texts):
        if not texts:
            return np.empty((0, 384), dtype=np.float32)
        size = max(1, (len(texts) + self.workers - 1) // self.workers)
        chunks = [texts[i:i + size] for i in range(0, len(texts), size)]
        return np.concatenate(list(self.pool.map(self._encode, chunks)), axis=0)

    def close(self):
        self.pool.shutdown(wait=True)


class MemoEmbedder:
    """Exact-text memoisation isolated from the production embedding cache."""

    def __init__(self, embedder, db):
        self.embedder, self.db = embedder, db
        self.model_name, self.encoding_scheme = embedder.model_name, embedder.encoding_scheme
        self.forward_texts = 0
        db.execute("CREATE TABLE IF NOT EXISTS vectors (key TEXT PRIMARY KEY, value BLOB NOT NULL)")

    def encode(self, texts):
        keys = [digest([self.model_name, self.encoding_scheme, text]) for text in texts]
        found, missing = {}, {}
        for key, text in zip(keys, texts, strict=True):
            if key in found or key in missing:
                continue
            row = self.db.execute("SELECT value FROM vectors WHERE key=?", (key,)).fetchone()
            if row is None:
                missing[key] = text
            else:
                found[key] = np.frombuffer(row[0], dtype=np.float32).copy()
        if missing:
            encoded = self.embedder.encode(list(missing.values()))
            for key, vector in zip(missing, encoded, strict=True):
                vector = np.asarray(vector, dtype=np.float32)
                found[key] = vector
                self.db.execute("INSERT INTO vectors VALUES (?, ?)", (key, vector.tobytes()))
            self.forward_texts += len(missing)
        return np.asarray([found[key] for key in keys], dtype=np.float32)


def selection_options(per_half, test_per_half, max_chars, exclusions):
    options = {"selection": f"random_first_{per_half}_{per_half}_test{test_per_half}_min20chars_4words_v1"}
    if max_chars is not None:
        options["max_chars"] = max_chars
    if exclusions:
        options["exclusions"] = exclusions
    return options


def load_exclusions(exclude_paths=(), exclude_test_paths=()):
    """Hash exact file bytes; TEST-only JSONL exclusions use TRAIN rows only."""
    excluded, test_excluded, files = set(), set(), []
    for kind, paths, target in (("pool", exclude_paths, excluded),
                                ("test", exclude_test_paths, test_excluded)):
        for path in paths:
            path = Path(path)
            blob = path.read_bytes()
            if kind == "pool":
                data = json.loads(blob)
                ids = data.get("record_ids") if isinstance(data, dict) else data
            else:
                rows = [json.loads(line) for line in blob.decode("utf-8").split("\n") if line.strip()]
                if any(not isinstance(row, dict) for row in rows):
                    raise ValueError("TEST exclusion JSONL must contain objects")
                ids = [row.get("record_id") for row in rows if row.get("split") == "train"]
            if not isinstance(ids, list) or any(not isinstance(rid, str) or not rid for rid in ids):
                raise ValueError("Exclusions must contain a list of nonempty record IDs")
            target.update(ids)
            files.append({"kind": kind, "path": str(path.resolve()),
                          "sha256": hashlib.sha256(blob).hexdigest(),
                          "count": len(ids), "unique_count": len(set(ids))})
    return excluded, test_excluded, files


def in_selection_pool(record, exclude_ids, max_chars):
    return (eligible(record) and record.record_id not in exclude_ids
            and (max_chars is None or len(record.content) <= max_chars))


def select_reviews(records, detections, *, seed=SEED, per_half=650, test_per_half=150,
                   exclude_ids=frozenset(), exclude_test_ids=frozenset(), max_chars=None):
    """Random first, disjoint detector second; stratify without using teacher outcomes."""
    pool = sorted(r.record_id for r in records if in_selection_pool(r, exclude_ids, max_chars))
    if len(pool) != len(set(pool)) or len(pool) < 2 * per_half:
        raise ValueError("Need enough unique eligible reviews for both selection halves")
    if not 0 < test_per_half < per_half:
        raise ValueError("Each half needs train and test records")
    rng = random.Random(seed)
    random_ids = rng.sample(pool, per_half)
    random_set = set(random_ids)
    remaining = [rid for rid in pool if rid not in random_set]
    flagged = [rid for rid in remaining if detections[rid]["flagged"]]
    chosen = rng.sample(flagged, min(per_half, len(flagged)))
    top_up = per_half - len(chosen)
    if top_up:
        chosen_set = set(chosen)
        ranked = sorted((rid for rid in remaining if rid not in chosen_set),
                        key=lambda rid: (-detections[rid]["gain"], rid))
        chosen.extend(ranked[:top_up])
    rows = []
    for half, ids in (("random", random_ids), ("detector", chosen)):
        rng.shuffle(ids)
        test_ids = [rid for rid in ids if rid not in exclude_test_ids][:test_per_half]
        if len(test_ids) < test_per_half:
            raise ValueError(f"Not enough TEST-eligible reviews in {half} half; choose another --output-dir")
        test_ids = set(test_ids)
        for rid in ids:
            rows.append({"record_id": rid, "split": "test" if rid in test_ids else "train",
                         "selection_half": half})
    rng.shuffle(rows)
    return rows, {"eligible": len(pool), "flagged_pool": sum(detections[rid]["flagged"] for rid in pool),
                  "flagged_after_random": len(flagged), "detector_top_up": top_up,
                  "strata": dict(Counter(f'{r["selection_half"]}/{r["split"]}' for r in rows))}


def prepare(input_dir, output_dir, *, seed=SEED, threads=1, workers=4,
            per_half=650, test_per_half=150, exclude_paths=(), exclude_test_paths=(), max_chars=None):
    """Fingerprint inputs, resume detector computation, and freeze the selection."""
    started = perf_counter()
    if per_half < 1 or not 0 < test_per_half < per_half or (max_chars is not None and max_chars < 1):
        raise ValueError("Selection sizes and max-chars must be positive, with test-per-half < per-half")
    excluded, test_excluded, exclusions = load_exclusions(exclude_paths, exclude_test_paths)
    options = selection_options(per_half, test_per_half, max_chars, exclusions)
    selection_path, meta_path = output_dir / "selection.jsonl", output_dir / "selection_meta.json"
    previous = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else None
    if previous and selection_path.exists():
        # Annotation needs only the frozen rows and their texts, so a later rebuild or a
        # split.py edit must not block resuming a quota-interrupted live run.
        records_hash = hashlib.sha256((input_dir / "records.jsonl").read_bytes()).hexdigest()
        if records_hash != previous["identity"]["inputs"]["records.jsonl"]:
            raise ValueError("records.jsonl changed since the selection was frozen; choose another --output-dir")
        old = previous["identity"]
        defaults = selection_options(650, 150, None, [])
        if (old.get("seed", SEED) != seed
                or any(old.get(key, defaults.get(key)) != options.get(key)
                       for key in ("selection", "max_chars", "exclusions"))):
            raise ValueError("Frozen selection options changed; preserve this cache and choose another --output-dir")
        records = read_jsonl(input_dir / "records.jsonl", EvidenceRecord)
        rows = [json.loads(line) for line in selection_path.read_text(encoding="utf-8").splitlines()]
        if digest(rows) != previous["selection_hash"]:
            raise ValueError("Frozen selection hash mismatch")
        return {r.record_id: r for r in records}, rows, previous["stats"] | {"detector_cache_reused": True}
    fingerprints = {name: hashlib.sha256((input_dir / name).read_bytes()).hexdigest()
                    for name in INPUT_FILES}
    identity = {"inputs": fingerprints, "detector": DETECTOR_VERSION, "seed": seed,
                "margin": MARGIN, "encoding_scheme": ENCODING_SCHEME,
                **options,
                "detector_source": hashlib.sha256(
                    (ROOT / "src/unwrapathon/ingest/split.py").read_bytes()).hexdigest()}
    if previous and previous["identity"] != identity:
        raise ValueError("Frozen selection inputs changed; preserve this cache and choose another --output-dir")
    records = read_jsonl(input_dir / "records.jsonl", EvidenceRecord)
    by_id = {r.record_id: r for r in records}
    if len(by_id) != len(records):
        raise ValueError("Record IDs must be unique")
    output_dir.mkdir(parents=True, exist_ok=True)
    embed_stats = json.loads((input_dir / "embed_stats.json").read_text(encoding="utf-8"))
    # Persist identity before the expensive scan, including on an interrupted first run.
    if previous is None:
        write_json_atomic(meta_path, {"identity": identity})
    themes = read_jsonl(input_dir / "themes.jsonl", Theme)
    finals = {a.theme_id: a for a in read_jsonl(input_dir / "labels.jsonl", LabelAttempt)}
    raw = {rid: r.content_raw for rid, r in by_id.items()}
    for theme in themes:
        final = finals.get(theme.theme_id)
        theme.label = final.label if final else None
        theme.verification = (verify(final.label, theme.member_record_ids, raw)
                              if final and final.label else final.verification if final else None)
    matrix = np.load(input_dir / "block_embeddings.npy", allow_pickle=False)
    block_ids = (input_dir / "block_ids.txt").read_text(encoding="utf-8").splitlines()
    import torch
    torch.set_num_threads(threads)
    embedder = CanonicalPool(embed_stats["model_used"], workers=workers)
    signature = digest(identity)
    detections = {}
    db = sqlite3.connect(output_dir / "detector.sqlite")
    try:
        memo = MemoEmbedder(embedder, db)
        groups = group_themes(themes, memo, corpus_embeddings=matrix)
        space = build_group_space(groups, themes, block_ids, matrix)
        db.execute("CREATE TABLE IF NOT EXISTS detections (signature TEXT, rid TEXT, value TEXT, "
                   "PRIMARY KEY (signature, rid))")
        for index, record in enumerate(sorted(records, key=lambda r: r.record_id)):
            if not in_selection_pool(record, excluded, max_chars):
                result = {"best_gap": None, "gain": None, "flagged": False,
                          "candidate_count": 0, "group_pair": None, "status": "excluded"}
            else:
                cached = db.execute("SELECT value FROM detections WHERE signature=? AND rid=?",
                                    (signature, record.record_id)).fetchone()
                if cached:
                    result = json.loads(cached[0])
                else:
                    result = asdict(detect_review(record.content, memo, space)) | {"status": "scored"}
                    db.execute("INSERT INTO detections VALUES (?, ?, ?)",
                               (signature, record.record_id, json.dumps(result)))
            detections[record.record_id] = result
            if (index + 1) % 250 == 0:
                db.commit()
                print(f"detector {index + 1}/{len(records)}; new text encodings {memo.forward_texts}", flush=True)
        db.commit()
    finally:
        db.close()
        embedder.close()
    # Do not publish a selection from inputs another process changed during the scan.
    if any(hashlib.sha256((input_dir / name).read_bytes()).hexdigest() != value
           for name, value in fingerprints.items()):
        raise ValueError("Inputs changed during detector scan; no selection published")
    if load_exclusions(exclude_paths, exclude_test_paths)[2] != exclusions:
        raise ValueError("Exclusions changed during detector scan; no selection published")
    rows, stats = select_reviews(records, detections, seed=seed, per_half=per_half,
                                 test_per_half=test_per_half, exclude_ids=excluded,
                                 exclude_test_ids=test_excluded, max_chars=max_chars)
    if exclusions or max_chars is not None:
        stats.update({"exclusion_files": exclusions, "excluded_ids": len(excluded),
                      "test_excluded_ids": len(test_excluded),
                      "excluded_by_ids": sum(eligible(r) and r.record_id in excluded for r in records),
                      "excluded_by_max_chars": sum(eligible(r) and r.record_id not in excluded
                                                   and max_chars is not None and len(r.content) > max_chars
                                                   for r in records),
                      "test_excluded_in_pool": sum(r.record_id in test_excluded for r in records
                                                   if in_selection_pool(r, excluded, max_chars))})
    gains = [d["gain"] for d in detections.values() if d["gain"] is not None]
    stats.update({"records": len(records), "excluded": len(records) - stats["eligible"],
                  "groups": len(groups), "usable_groups": len(space.group_ids),
                  "membership_snapshot": "pre-rebuild", "model": embedder.model_name,
                  "encoding_scheme": ENCODING_SCHEME, "margin": MARGIN, "seed": seed,
                  "gain_quantiles": dict(zip(("min", "p05", "p25", "p50", "p75", "p95", "max"),
                                             np.quantile(gains, [0, .05, .25, .5, .75, .95, 1]).tolist())),
                  "new_text_encodings": memo.forward_texts, "detector_seconds": perf_counter() - started,
                  "detector_cache_reused": False})
    write_jsonl_atomic(output_dir / "detector.jsonl",
                       ({"record_id": rid} | result for rid, result in sorted(detections.items())))
    write_json_atomic(output_dir / "detector_stats.json", stats)
    write_jsonl_atomic(selection_path, rows)
    write_json_atomic(meta_path, {"identity": identity, "selection_hash": digest(rows), "stats": stats})
    return by_id, rows, stats


def check_points(raw: str, points) -> list[dict]:
    """Validate verbatim spans and recover exact raw Unicode code-point offsets.

    Prefix lengths supply candidate offset mappings, not a second normaliser.
    Every proposed raw slice is checked with the imported verifier function;
    composition, repeated whitespace and curly quotes cannot bypass round-tripping.
    """
    if not isinstance(points, list) or not points:
        raise ValueError("points must be a nonempty array")
    normal = match_normalise(raw)
    boundaries = defaultdict(list)
    for index in range(len(raw) + 1):
        boundaries[len(match_normalise(raw[:index]))].append(index)
    checked, cursor = [], 0
    for point in points:
        required, offsets = {"span", "polarity", "gist"}, {"char_start", "char_end"}
        if (not isinstance(point, dict) or set(point) not in (required, required | offsets)
                or not isinstance(point.get("span"), str) or not point["span"].strip()
                or not isinstance(point.get("polarity"), str) or point["polarity"] not in POLARITIES
                or not isinstance(point.get("gist"), str) or not point["gist"].strip()):
            raise ValueError("point properties do not match schema")
        wanted = match_normalise(point["span"])
        found = None
        if offsets <= point.keys():
            start, end = point["char_start"], point["char_end"]
            if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(raw)
                    or start < cursor or match_normalise(raw[start:end]) != wanted):
                raise ValueError("offsets out of range, overlapping, or not verbatim")
            found = (start, end)
        else:
            position = normal.find(wanted)
            while position >= 0 and found is None:
                for start in boundaries[position]:
                    if start < cursor:
                        continue
                    for end in boundaries[position + len(wanted)]:
                        if end > start and match_normalise(raw[start:end]) == wanted:
                            found = (start, end)
                            break
                    if found:
                        break
                position = normal.find(wanted, position + 1)
        if found is None:
            raise ValueError("span not verbatim or overlaps/out of textual order")
        start, end = found
        checked.append({"span": raw[start:end], "char_start": start, "char_end": end,
                        "polarity": point["polarity"], "gist": point["gist"]})
        cursor = end
    return checked


def mid_word_edge(raw: str, point: dict) -> bool:
    """A span edge between two word characters; counted for change 9, not rejected."""
    start, end = point["char_start"], point["char_end"]
    return ((start > 0 and raw[start - 1].isalnum() and raw[start].isalnum())
            or (end < len(raw) and raw[end - 1].isalnum() and raw[end].isalnum()))


def validate_batch(text, records):
    try:
        data = json.loads(text)
        if not isinstance(data, dict) or set(data) != {"reviews"} or not isinstance(data["reviews"], list):
            raise ValueError
        expected = {r.record_id for r in records}
        entries = defaultdict(list)
        for row in data["reviews"]:
            # An unknown or malformed entry is dropped: it cannot fail a review it does not name.
            if isinstance(row, dict) and isinstance(row.get("record_id"), str) and row["record_id"] in expected:
                entries[row["record_id"]].append(row)
    except (ValueError, TypeError):
        return {}, {r.record_id: "invalid JSON or schema" for r in records}
    valid, failures = {}, {}
    for record in records:
        matches = entries[record.record_id]
        if len(matches) != 1:
            failures[record.record_id] = "record ID missing or repeated"
            continue
        if set(matches[0]) != {"record_id", "points"}:
            failures[record.record_id] = "review entry properties do not match schema"
            continue
        try:
            valid[record.record_id] = check_points(record.content_raw, matches[0]["points"])
        except ValueError as exc:
            failures[record.record_id] = str(exc)  # Only our fixed local messages, never SDK text.
    return valid, failures


def make_aspect_client():
    """Unlike make_sync_client, this NEVER implicitly reads .env."""
    from google import genai
    from google.genai import types
    if not os.environ.get("GEMINI_API_KEY"):
        raise ValueError("GEMINI_API_KEY is not set; use --live --load-env")
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                        http_options=types.HttpOptions(timeout=300_000,
                                                       retry_options=types.HttpRetryOptions(attempts=1)))


def request_aspects(client, model, user, *, max_tokens=16000, guideline="v1"):
    """Single synchronous SDK request; no SDK retry. Cache raw model text.

    Temperature stays at the Gemini 3 default, as in label/client.py: lower values can loop.
    """
    from google.genai import types
    try:
        response = client.models.generate_content(
            model=model, contents=user,
            config=types.GenerateContentConfig(
                system_instruction=get_guideline(guideline), response_mime_type="application/json",
                response_json_schema=ASPECT_BATCH_SCHEMA,
                thinking_config=types.ThinkingConfig(thinking_level="low"),
                max_output_tokens=max_tokens))
    except Exception as exc:  # noqa: BLE001 -- Never expose a provider exception body or credentials.
        from unwrapathon.label.client import _retry_delay
        code = getattr(exc, "code", getattr(exc, "status_code", None))
        code = code if type(code) is int else None
        # Inspect but never persist/log the body; some quota errors arrive without HTTP 429.
        quota = code == 429 or any(word in str(exc).lower() for word in ("quota", "resource_exhausted"))
        return {"text": None, "complete": False, "error": "quota" if quota else "API error",
                "status_code": code,
                "retry_delay": _retry_delay(getattr(exc, "details", None)) if quota else None}
    try:
        candidates = response.candidates or []
        finish = getattr(candidates[0].finish_reason, "value", candidates[0].finish_reason) if candidates else None
        blocked = getattr(getattr(response, "prompt_feedback", None), "block_reason", None)
        return {"text": response.text, "complete": bool(not blocked and finish == "STOP"),
                "error": None, "model_served": getattr(response, "model_version", None)}
    except Exception:  # noqa: BLE001 -- The call was paid: cache it as unreadable, never re-pay.
        return {"text": None, "complete": False, "error": None, "unreadable": True, "model_served": None}


def response_key(model, prompt, *, guideline="v1"):
    base = cache_key(provider="gemini", model=model, system=get_guideline(guideline),
                     schema=ASPECT_BATCH_SCHEMA, effort="medium", user=prompt,
                     max_tokens=16000, thinking_level="low")
    return digest({"label_cache_key": base, "aspect_response_version": 2})


def pending_rows(selection):
    return [row | {"points": [], "status": "pending", "attempts": 0, "errors": []} for row in selection]


def bind_annotation(output_dir, guideline):
    """Freeze annotation separately; legacy paid caches are implicitly v1."""
    annotation = {"guideline": guideline,
                  "system_sha256": hashlib.sha256(get_guideline(guideline).encode("utf-8")).hexdigest()}
    path = output_dir / "selection_meta.json"
    meta = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    previous = meta.get("annotation")
    if previous is None:
        paid = any(output_dir.glob("response_*.json")) or any(output_dir.glob("preflight_*.json"))
        teacher_path = output_dir / "teacher.jsonl"
        if teacher_path.exists():
            paid = paid or any(row.get("attempts", 0) or row.get("status") != "pending"
                               for row in (json.loads(line) for line in
                                           teacher_path.read_text(encoding="utf-8").split("\n")
                                           if line.strip()))
        if paid:
            previous = {"guideline": "v1", "system_sha256": hashlib.sha256(
                get_guideline("v1").encode("utf-8")).hexdigest()}
    if previous is not None and previous != annotation:
        raise ValueError("Annotation guideline changed; preserve this cache and choose another --output-dir")
    if meta.get("annotation") != annotation:
        output_dir.mkdir(parents=True, exist_ok=True)
        write_json_atomic(path, meta | {"annotation": annotation})


def annotate(records, selection, output_dir, *, model, batch_size=BATCH_SIZE, client=None,
             min_interval=0.0, wait=sleep, guideline="v1"):
    if batch_size < 1:
        raise ValueError("batch size must be positive")
    last_call = None

    def call(text, **kwargs):
        # Free-tier pacing: keep at least min_interval seconds between request starts.
        nonlocal last_call
        if last_call is not None and min_interval > 0:
            gap = min_interval - (monotonic() - last_call)
            if gap > 0:
                wait(gap)
        last_call = monotonic()
        return request_aspects(client, model, text, guideline=guideline, **kwargs)

    output_dir.mkdir(parents=True, exist_ok=True)
    bind_annotation(output_dir, guideline)
    rows = {row["record_id"]: row for row in pending_rows(selection)}
    queue = deque((row["record_id"], 1) for row in selection)
    stats = {"api_calls": 0, "batch_calls": 0, "preflight_calls": 0, "cache_hits": 0,
             "retry_reviews": 0, "quota_waits": 0, "mid_word_edge_points": 0, "blocked": None}
    owned, preflight_done = False, False
    try:
        while queue:
            batch = [queue.popleft() for _ in range(min(batch_size, len(queue)))]
            batch_records = [records[rid] for rid, _ in batch]
            feedback = {rid: rows[rid]["errors"][-1] for rid, attempt in batch if attempt == 2}
            prompt = build_aspect_prompt(batch_records, feedback)
            key = response_key(model, prompt, guideline=guideline)
            path = output_dir / f"response_{key}.json"
            if path.exists():
                envelope = json.loads(path.read_text(encoding="utf-8"))
                if envelope["key"] != key or envelope["batch_hash"] != digest(prompt):
                    raise ValueError("Aspect response cache identity mismatch")
                result = envelope["response"]
                stats["cache_hits"] += 1
            else:
                if client is None:
                    client, owned = make_aspect_client(), True
                if not preflight_done:
                    stats["api_calls"] += 1
                    stats["preflight_calls"] += 1
                    preflight_prompt = 'Connectivity check only. Return {"reviews": []}.'
                    check = call(preflight_prompt, max_tokens=256)
                    preflight_key = digest({"model": model, "system": get_guideline(guideline),
                                            "schema": ASPECT_BATCH_SCHEMA, "prompt": preflight_prompt,
                                            "max_tokens": 256, "thinking_level": "low"})
                    write_json_atomic(output_dir / f"preflight_{preflight_key}_{time_ns()}.json",
                                      {"key": preflight_key, "batch_hash": digest(preflight_prompt),
                                       "prompt": preflight_prompt, "response": check})
                    write_json_atomic(output_dir / "preflight.json", check)
                    try:
                        ready = check["complete"] and json.loads(check["text"]) == {"reviews": []}
                    except (ValueError, TypeError):
                        ready = False
                    if not ready:
                        stats["blocked"] = check["error"] or "connectivity check failed"
                        break
                    preflight_done = True
                stats["api_calls"] += 1
                stats["batch_calls"] += 1
                result = call(prompt)
                if result["error"] == "quota" and result.get("retry_delay") is not None:
                    # A per-minute limit names its delay: honour it once, then stop on a second 429.
                    wait(result["retry_delay"])
                    stats["api_calls"] += 1
                    stats["batch_calls"] += 1
                    stats["quota_waits"] += 1
                    result = call(prompt)
                envelope = {"key": key, "batch_hash": digest(prompt), "prompt": prompt, "response": result}
                if result["error"]:
                    # Preserve failures without poisoning the response cache: a later invocation may resume.
                    write_json_atomic(output_dir / f"api_failure_{key}_{time_ns()}.json", envelope)
                    stats["blocked"] = result["error"]
                    break
                write_json_atomic(path, envelope)
            valid, failures = validate_batch(result["text"] if result["complete"] else None, batch_records)
            retries = []
            for rid, attempt in batch:
                row = rows[rid]
                row["attempts"] = attempt
                if rid in valid:
                    row.update(points=valid[rid], status="accepted")
                    stats["mid_word_edge_points"] += sum(mid_word_edge(records[rid].content_raw, point)
                                                         for point in valid[rid])
                else:
                    row["errors"].append(failures[rid])
                    row["status"] = "failed" if attempt == 2 else "pending"
                    if attempt == 1:
                        retries.append((rid, 2))
                        stats["retry_reviews"] += 1
            queue.extendleft(reversed(retries))  # Retry in the very NEXT batch, before fresh records.
            write_jsonl_atomic(output_dir / "teacher.jsonl", rows.values())
    finally:
        if owned:
            client.close()
    result_rows = list(rows.values())
    stats["status_counts"] = dict(Counter(row["status"] for row in result_rows))
    write_jsonl_atomic(output_dir / "teacher.jsonl", result_rows)
    return result_rows, stats


def spotcheck(rows, records, *, seed=SEED):
    rng = random.Random(seed)
    chosen = []
    for half in ("random", "detector"):
        for split, count in (("train", 11), ("test", 4)):
            pool = sorted((row for row in rows if row["selection_half"] == half and row["split"] == split),
                          key=lambda row: row["record_id"])
            chosen.extend(rng.sample(pool, min(count, len(pool))))
    lines = ["# Teacher annotations: batched owner sign-off", "",
             "Offsets are [start, end) Unicode code points in content_raw, NOT content.",
             "Accepted means mechanical span checks passed, not semantic owner approval.",
             "Pending rows are not annotations. Failed rows are not hidden.", ""]
    for row in chosen:
        lines.extend([f"## {row['record_id']} ({row['selection_half']}/{row['split']})",
                      f"Status: {row['status']}; owner decision: PENDING", "",
                      "Review (JSON string, lossless):", json.dumps(records[row["record_id"]].content_raw,
                                                                    ensure_ascii=False), "", "Points:"])
        lines.extend(json.dumps(point, ensure_ascii=False) for point in row["points"])
        if not row["points"]:
            lines.append("No accepted annotation.")
        lines.extend(["Errors: " + json.dumps(row["errors"], ensure_ascii=False), ""])
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--live", action="store_true")
    parser.add_argument("--load-env", action="store_true")
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--guideline", choices=GUIDELINES, default="v1")
    parser.add_argument("--exclude-ids", type=Path, action="append", default=[])
    parser.add_argument("--exclude-test-ids", type=Path, action="append", default=[])
    parser.add_argument("--per-half", type=int, default=650)
    parser.add_argument("--test-per-half", type=int, default=150)
    parser.add_argument("--max-chars", type=int)
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--model", default=config.Settings().gemini_label_model)
    parser.add_argument("--min-interval", type=float, default=6.0,
                        help="seconds between live request starts (free-tier pacing)")
    args = parser.parse_args(argv)
    if args.load_env and not args.live:
        parser.error("--load-env is permitted only with --live")
    if args.batch_size < 1 or args.threads < 1 or args.workers < 1 or args.min_interval < 0:
        parser.error("batch-size, threads and workers must be positive; min-interval non-negative")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    try:
        records, selection, detector_stats = prepare(args.input_dir, args.output_dir,
                                                    seed=args.seed, threads=args.threads, workers=args.workers,
                                                    per_half=args.per_half, test_per_half=args.test_per_half,
                                                    exclude_paths=args.exclude_ids,
                                                    exclude_test_paths=args.exclude_test_ids,
                                                    max_chars=args.max_chars)
        prompts = [build_aspect_prompt([records[r["record_id"]] for r in selection[i:i + args.batch_size]])
                   for i in range(0, len(selection), args.batch_size)]
        sizes = [len(get_guideline(args.guideline)) + len(p) for p in prompts]
        stats = {"mode": "dry-run" if args.dry_run else "live", "detector": detector_stats,
                 "selected": len(selection), "initial_batches": len(prompts), "model": args.model,
                 "prompt_chars": {"min": min(sizes), "median": float(np.median(sizes)), "max": max(sizes),
                                  "total": sum(sizes)},
                 "prompt_tokens_estimate_chars_div4": sum(sizes) / 4,
                 "api_calls": 0, "batch_calls": 0, "preflight_calls": 0, "cache_hits": 0}
        if args.dry_run:
            rows = pending_rows(selection)
            stats["status_counts"] = {"pending": len(rows)}
            write_json_atomic(args.output_dir / "dry_run_stats.json", stats)
            # A diagnostic dry run must never erase paid annotations or live stats.
            if not (args.output_dir / "teacher.jsonl").exists():
                write_jsonl_atomic(args.output_dir / "teacher.jsonl", rows)
                write_json_atomic(args.output_dir / "teacher_stats.json", stats)
                text = spotcheck(rows, records, seed=args.seed).encode("utf-8")
                write_bytes_atomic(args.output_dir / "spotcheck_30.md", lambda stream: stream.write(text))
        else:
            bind_annotation(args.output_dir, args.guideline)
            if args.load_env:
                config.load_env()
            rows, live_stats = annotate(records, selection, args.output_dir, model=args.model,
                                        batch_size=args.batch_size, min_interval=args.min_interval,
                                        guideline=args.guideline)
            stats.update(live_stats)
            write_json_atomic(args.output_dir / "teacher_stats.json", stats)
            text = spotcheck(rows, records, seed=args.seed).encode("utf-8")
            write_bytes_atomic(args.output_dir / "spotcheck_30.md", lambda stream: stream.write(text))
        print(json.dumps(stats, indent=2, ensure_ascii=True), flush=True)
        return 2 if stats.get("blocked") else 0
    except Exception as exc:  # noqa: BLE001 -- No traceback/body can disclose a key.
        # Plain ValueErrors carry this script's own fixed messages; other bodies are never logged.
        detail = f": {exc}" if type(exc) is ValueError else "; no exception body logged."
        print(f"BLOCKED: {type(exc).__name__}{detail}", flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
