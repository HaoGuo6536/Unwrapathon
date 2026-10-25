"""Offline PLAN-012 change 9; TRAIN development now, one-shot E8 after rebuild."""

import argparse
import hashlib
import json
import os
import sqlite3
from collections import Counter
from pathlib import Path
from time import time
from types import SimpleNamespace
from unicodedata import category

# The detector memo was produced with one CPU compute thread. No direct torch import.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

import numpy as np
import sklearn
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import KFold, StratifiedKFold

from unwrapathon.contracts import EvidenceRecord
from unwrapathon.embed.model import ENCODING_SCHEME, Embedder
from unwrapathon.embed.stage import embedding_sha256
from unwrapathon.ingest.split import (
    POOL_LIMIT,
    POOLED_VERSION,
    STRONG_VERSION,
    GapFeatures,
    boundary_counts,
    boundary_probabilities,
    choose_margin,
    cut_offsets,
    cut_parts,
    feature_arrays,
    features_from_arrays,
    fit_boundary,
    fit_polarity,
    fit_strong_boundary,
    gap_features,
    pooled_gap_features,
    pooled_gaps,
    predict_polarity,
    select_offsets,
    strong_gap_features,
    strong_projections,
    student_gaps,
    teacher_boundaries,
    token_states,
    word_spans,
)
from unwrapathon.ingest.split_stage import (
    SPACE_RULE,
    V2_DATASETS,
    V2_SOURCES,
    SplitCache,
    feature_source_hashes,
    load_group_inputs,
    load_params,
    space_payload,
)
from unwrapathon.io import read_jsonl, write_bytes_atomic, write_json_atomic
from unwrapathon.themes.groups import grouping_algorithm, union_theme

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/cache/splitter"
GROUP_FILES = ("records.jsonl", "themes.jsonl", "labels.jsonl", "block_embeddings.npy",
               "block_ids.txt", "embed_stats.json", "groups.jsonl", "group_stats.json")
POLARITIES = ("mixed", "negative", "neutral", "positive")
GRID = [i / 40 for i in range(-80, 81)]
THRESHOLDS = [i / 10 for i in range(3, 10)]  # Exploratory nested CV only.
FEATURES = {
    "version": "9bc_v2",
    "boundary": ["9a separate-half CLS different-group gain", "cosine of left/right token means",
                 "32 train-only full-SVD PCA components of first right-word token"],
    "polarity": "canonical raw teacher-span CLS plus review stars; mixed is a fourth class",
    "mapping": "normalise raw prefix/suffix; next-span start; reject non-word boundaries",
    "cut": "p >= 0.5 and gain >= m; greedy descending-p suppression within 2 words; earlier-offset ties",
    "margin": "smallest i/40, i=-80..80 with random/train single-point review FSR <= 0.05",
    "candidate": "9a top8; expand 16,32,all only if TRAIN oracle optimistic F1 < 0.7",
    "cv": "5 shuffled review-level KFold, seed42; fold-local PCA/scalers/LR/m",
    "logistic": {"C": 1, "solver": "lbfgs", "max_iter": 2000, "tol": 1e-6,
                 "boundary_class_weight": "balanced", "polarity_class_weight": None},
    "synthetic": "100 SHA256([42,left_id,right_id])-ranked different-group ordered test pairs; both separators",
    "bars": {"boundary_f1": .7, "false_split_rate": .05, "synthetic_recall": .8},
}
NAMED = (("thank you to the devs for the help. app is working once again", False),
         ("nice songs but too much adds", True))
STRONG_GRID = [{"max_leaf_nodes": leaves, "l2_regularization": penalty}
               for leaves in (7, 15, 31) for penalty in (1, 10)]
STRONG_THRESHOLDS = [i / 10 for i in range(2, 9)]
STRONG_FEATURES = {"version": STRONG_VERSION, "candidate": "all word gaps",
                   "target": "next-span start +/-1 word; one-to-one scoring",
                   "model_grid": STRONG_GRID, "threshold_grid": STRONG_THRESHOLDS,
                   "selection": "4-fold inner OOF F1; OOF random-single FSR <= .05; frozen m",
                   "cut": "p >= threshold and gain >= m; qualify then suppress within 2 words",
                   "registration": "docs/records/2026-10-21-eval-e8-splitting.md: Change 16, attempt 1"}
V2_FEATURES = {**STRONG_FEATURES, "version": POOLED_VERSION,
               "candidate": "9a fast score over represented gaps; k=8; suppress within two words",
               "selection": "source-stratified nested CV; inner OOF random-single FSR <= .035",
               "registration": "docs/records/2026-10-21-eval-e8-v2.md: Attempt 2: successor pre-registration"}
V2_RECEIPT = "test_v2.started.json"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def file_hash(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def jsonl(path):
    with Path(path).open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def fingerprints(args):
    directory = getattr(args, "space_dir", args.input_dir)
    model = json.loads((directory / "embed_stats.json").read_text(encoding="utf-8"))["model_used"]
    sources = ("src/unwrapathon/ingest/split.py", "scripts/train_splitter.py",
               "src/unwrapathon/embed/model.py", "src/unwrapathon/ingest/normalise.py",
               "src/unwrapathon/verify/verifier.py", "src/unwrapathon/ingest/spans.py",
               "src/unwrapathon/themes/groups.py", "src/unwrapathon/contracts.py",
               "src/unwrapathon/io.py", "src/unwrapathon/embed/stage.py")
    sources += tuple(path.relative_to(ROOT).as_posix()
                     for folder in ("group", "label", "verify")
                     for path in sorted((ROOT / f"src/unwrapathon/{folder}").rglob("*.py")))
    return {"groups": {name: file_hash(directory / name) for name in GROUP_FILES},
            "records": file_hash(args.input_dir / "records.jsonl"),
            "space_dir": directory.resolve().as_posix(), "feature_sources": feature_source_hashes(),
            "teacher.jsonl": file_hash(args.aspects_dir / "teacher.jsonl"),
            "selection.jsonl": file_hash(args.aspects_dir / "selection.jsonl"),
            "ratings": file_hash(args.ratings), "model_name": model,
            "model_name_sha256": hashlib.sha256(model.encode("utf-8")).hexdigest(),
            "encoding_scheme": ENCODING_SCHEME, "sklearn_version": sklearn.__version__,
            "source": {name: file_hash(ROOT / name) for name in sources}}


class VectorMemo:
    """Read-only detector memo plus a writable splitter-local exact-text overlay."""

    def __init__(self, embedder, detector_path, output):
        self.embedder = embedder
        self.model_name, self.encoding_scheme = embedder.model_name, embedder.encoding_scheme
        self.base = sqlite3.connect(Path(detector_path).resolve().as_uri() + "?mode=ro", uri=True)
        self.db = sqlite3.connect(output / "vectors.sqlite")
        self.db.execute("CREATE TABLE IF NOT EXISTS vectors (key TEXT PRIMARY KEY, value BLOB NOT NULL)")
        self.stats = Counter()

    def encode(self, texts):
        keys = [digest([self.model_name, self.encoding_scheme, text]) for text in texts]
        found, missing = {}, {}
        for key, text in zip(keys, texts, strict=True):
            if key in found or key in missing:
                continue
            row = self.db.execute("SELECT value FROM vectors WHERE key=?", (key,)).fetchone()
            if row is not None:
                self.stats["overlay_hits"] += 1
            else:
                row = self.base.execute("SELECT value FROM vectors WHERE key=?", (key,)).fetchone()
                if row is not None:
                    self.stats["detector_hits"] += 1
            if row is None:
                missing[key] = text
            else:
                found[key] = np.frombuffer(row[0], dtype=np.float32).copy()
        if missing:
            for key, vector in zip(missing, self.embedder.encode(list(missing.values())), strict=True):
                found[key] = np.asarray(vector, dtype=np.float32)
                self.db.execute("INSERT INTO vectors VALUES (?, ?)", (key, found[key].tobytes()))
            self.stats["new_cls_texts"] += len(missing)
            self.db.commit()
        if not texts:
            return np.empty((0, self.embedder.dim), dtype=np.float32)
        vectors = np.asarray([found[key] for key in keys], dtype=np.float32)
        if vectors.shape != (len(texts), self.embedder.dim) or not np.isfinite(vectors).all():
            raise ValueError("Invalid exact-text memo vector")
        return vectors

    def close(self):
        self.db.close()
        self.base.close()


def load_teacher(args, records):
    rows, selection = jsonl(args.aspects_dir / "teacher.jsonl"), jsonl(args.aspects_dir / "selection.jsonl")
    frozen = {row["record_id"]: row for row in selection}
    if (len(frozen) != len(selection) or len(rows) != len(selection)
            or len({r["record_id"] for r in rows}) != len(rows)):
        raise ValueError("Teacher and selection must have unique matching records")
    for row in rows:
        rid = row["record_id"]
        if (rid not in frozen or rid not in records
                or any(row[key] != frozen[rid][key] for key in ("split", "selection_half"))
                or row["split"] not in {"train", "test"}
                or row["selection_half"] not in {"random", "detector"}
                or row["status"] not in {"accepted", "failed"}):
            raise ValueError("Teacher does not match frozen selection or is unfinished")
        if row["status"] == "accepted" and not row["points"]:
            raise ValueError("Accepted annotation must have points")
    return sorted(rows, key=lambda row: row["record_id"])


def teacher_summary(rows, records):
    accepted = [row for row in rows if row["status"] == "accepted"]
    pairs = [(a, b) for row in accepted for a, b in zip(row["points"], row["points"][1:])]
    changed = sum(a["polarity"] != b["polarity"] for a, b in pairs)
    return {"selected": len(rows), "accepted": len(accepted), "failed_excluded": len(rows) - len(accepted),
            "teacher_boundaries": len(pairs), "polarity_changes": changed,
            "polarity_change_share": changed / len(pairs) if pairs else None,
            "raw_content_differ": sum(records[r["record_id"]].content_raw != records[r["record_id"]].content
                                      for r in rows)}


def load_reviews(rows, records, ratings_path, split, *, rating_map=None):
    selected = [r for r in rows if r["split"] == split and r["status"] == "accepted"]
    wanted = {records[r["record_id"]].provenance.external_id for r in selected}
    ratings = {}
    for row in jsonl(ratings_path) if rating_map is None else []:
        external = row["external_id"]
        if external not in wanted:
            continue
        score = row["metadata"].get("score")
        if (type(score) is not int or not 1 <= score <= 5
                or (external in ratings and ratings[external] != score)):
            raise ValueError("Missing, invalid or conflicting star rating")
        ratings[external] = score
    reviews, excluded, changes = [], 0, 0
    for row in selected:
        record = records[row["record_id"]]
        if rating_map is None and record.provenance.external_id not in ratings:
            raise ValueError("Missing star rating")
        previous_end = 0
        for point in row["points"]:
            start, end = point["char_start"], point["char_end"]
            if (type(start) is not int or type(end) is not int
                    or not previous_end <= start < end <= len(record.content_raw)
                    or record.content_raw[start:end] != point["span"]
                    or point["polarity"] not in POLARITIES):
                raise ValueError("Invalid accepted teacher span")
            previous_end = end
        boundaries, missing = teacher_boundaries(record.content_raw, record.content, row["points"])
        excluded += missing
        changes += sum(a["polarity"] != b["polarity"] for a, b in zip(row["points"], row["points"][1:]))
        reviews.append(row | {"content": record.content, "boundaries": boundaries,
                              "rating": ratings[record.provenance.external_id] if rating_map is None
                              else rating_map.get(row["record_id"])})
    total = sum(len(r["points"]) - 1 for r in reviews)
    return reviews, {"accepted_reviews": len(reviews), "teacher_boundaries": total,
                     "mapped_boundaries": total - excluded, "unmapped_boundaries_excluded": excluded,
                     "polarity_changes": changes, "polarity_change_share": changes / total if total else None,
                     "polarity_class_balance": dict(Counter(p["polarity"] for r in reviews for p in r["points"]))}


def oracle(reviews, limit):
    covered, matched, total = 0, 0, 0
    for review in reviews:
        content, boundaries = review["content"], review["boundaries"]
        gaps = student_gaps(content, limit)
        indices = {q: i for i, (q, _) in enumerate(word_spans(content))}
        covered += sum(any(abs(indices[q] - indices[b]) <= 1 for q in gaps) for b in boundaries)
        matched += boundary_counts(content, gaps, boundaries)[0]
        total += len(boundaries)
    recall = covered / total if total else 0
    matching_recall = matched / total if total else 0
    return {"limit": limit, "boundaries": total, "covered": covered, "coverage": recall,
            "matched": matched, "matching_coverage": matching_recall,
            "optimistic_f1_ceiling": 2 * recall / (1 + recall),
            "matching_f1_ceiling": 2 * matching_recall / (1 + matching_recall)}


def register_candidates(reviews, identity, output):
    measured = []
    for limit in (8, 16, 32, None):
        measured.append(oracle(reviews, limit))
        if min(measured[-1]["optimistic_f1_ceiling"], measured[-1]["matching_f1_ceiling"]) >= .7:
            break
    else:
        raise ValueError("Even all word gaps cannot reach the E8 oracle bar")
    registration = {"identity": identity, "measurements": measured, "selected_limit": limit,
                    "reason": "retain top8" if limit == 8 else "top8 TRAIN oracle makes F1 >= 0.7 unreachable"}
    # This precedes all feature extraction and model fitting. Test labels never enter it.
    write_json_atomic(output / "candidate_registration.json", registration)
    print("TRAIN oracle registration: " + json.dumps({k: v for k, v in registration.items() if k != "identity"}), flush=True)
    return limit, measured


def load_space(args, records, memo):
    directory = getattr(args, "space_dir", args.input_dir)
    groups, themes, matrix, block_ids, space = load_group_inputs(directory)
    stats = json.loads((directory / "embed_stats.json").read_text(encoding="utf-8"))
    if (stats.get("encoding_scheme", ENCODING_SCHEME) != ENCODING_SCHEME
            or (stats.get("embedding_sha256") is not None
                and stats["embedding_sha256"] != embedding_sha256(matrix, block_ids))):
        raise ValueError("Group-space embedding hash/encoding mismatch")
    stored_records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    if block_ids != [b.block_id for r in stored_records for b in r.blocks]:
        raise ValueError("Group-space records/embedding rows mismatch")
    memberships = {}
    by_id = {theme.theme_id: theme for theme in themes}
    for group in groups:
        if group.group_id in space.group_ids:
            for rid in union_theme(group, by_id).member_record_ids:
                memberships.setdefault(rid, set()).add(group.group_id)
    return space, memberships


def extract(reviews, memo, space, limit, identity, output, *, version="9bc_v2"):
    folder = output / "features"
    folder.mkdir(exist_ok=True)
    extracted = []
    token_passes = 0
    for i, review in enumerate(reviews):
        key = digest([identity, version, limit, review["content"]])
        path = folder / f"{key}.npz"
        if path.exists():
            with np.load(path, allow_pickle=False) as cached:
                features = features_from_arrays(cached)
        else:
            tokens = token_states(review["content"], memo.embedder)
            extractor = (pooled_gap_features if version == POOLED_VERSION else
                         strong_gap_features if version == STRONG_VERSION else gap_features)
            features = extractor(review["content"], memo, space, tokens, limit)
            write_bytes_atomic(path, lambda stream, features=features: np.savez_compressed(
                stream, **feature_arrays(features)))
            token_passes += 1
        indices = {q: k for k, (q, _) in enumerate(word_spans(review["content"]))}
        labels = np.array([int(any(abs(indices[q] - indices[b]) <= 1 for b in review["boundaries"]))
                           for q in features.gaps])
        spans = memo.encode([point["span"] for point in review["points"]])
        extracted.append(review | {"features": features, "labels": labels, "span_vectors": spans})
        if (i + 1) % 100 == 0:
            print(f"{review['split']} features {i + 1}/{len(reviews)}", flush=True)
    return extracted, token_passes


def merge_features(reviews):
    values = [review["features"] for review in reviews]
    arrays = {name: np.concatenate([getattr(value, name) for value in values])
              for name in feature_arrays(values[0]) if name != "excluded"}
    return features_from_arrays(arrays | {"excluded": sum(value.excluded for value in values)})


def polarity_data(reviews):
    return (np.concatenate([r["span_vectors"] for r in reviews]),
            np.array([r["rating"] for r in reviews for _ in r["points"]]),
            np.array([p["polarity"] for r in reviews for p in r["points"]]))


def random_singles(reviews):
    return [r for r in reviews if r["selection_half"] == "random" and len(r["points"]) == 1]


def margin_inputs(reviews, boundary):
    return [(r["content"], r["features"], boundary_probabilities(r["features"], boundary))
            for r in random_singles(reviews)]


def fit_models(reviews):
    if any(r["split"] != "train" for r in reviews):
        raise ValueError("Fitting is TRAIN-only")
    boundary = fit_boundary(merge_features(reviews), np.concatenate([r["labels"] for r in reviews]))
    polarity = fit_polarity(*polarity_data(reviews))
    margin, curve = choose_margin(margin_inputs(reviews, boundary), GRID)
    return boundary, polarity, margin, curve


def counts_metrics(counts):
    tp, fp, fn = (int(value) for value in counts)
    return {"tp": tp, "fp": fp, "fn": fn, "precision": tp / (tp + fp) if tp + fp else 0,
            "recall": tp / (tp + fn) if tp + fn else 0,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0}


def evaluate(reviews, boundary, polarity, margin):
    counts, ungated = np.zeros(3, dtype=int), np.zeros(3, dtype=int)
    false, singles, outcomes = 0, 0, []
    for review in reviews:
        features = review["features"]
        cuts = cut_offsets(review["content"], features, boundary, margin)
        counts += boundary_counts(review["content"], cuts, review["boundaries"])
        raw_cuts = cut_offsets(review["content"], features, boundary, -np.inf)
        ungated += boundary_counts(review["content"], raw_cuts, review["boundaries"])
        if review["selection_half"] == "random" and len(review["points"]) == 1:
            singles += 1
            false += bool(cuts)
        outcomes.append({"record_id": review["record_id"], "cuts": cuts})
    vectors, ratings, truth = polarity_data(reviews)
    predicted = predict_polarity(vectors, ratings, polarity)
    return {"boundary": counts_metrics(counts), "ungated_boundary": counts_metrics(ungated),
            "false_splits": false, "single_reviews": singles,
            "false_split_rate": false / singles if singles else None,
            "polarity_accuracy": float(accuracy_score(truth, predicted)),
            "polarity_macro_f1": float(f1_score(truth, predicted, labels=POLARITIES, average="macro", zero_division=0)),
            "polarity_truth": truth.tolist(), "polarity_predicted": predicted.tolist(), "outcomes": outcomes}


def cross_validate(reviews):
    folds, truths, predictions = [], [], []
    counts, ungated = np.zeros(3, dtype=int), np.zeros(3, dtype=int)
    false, singles = 0, 0
    for fold, (train, valid) in enumerate(KFold(5, shuffle=True, random_state=42).split(reviews), 1):
        fitting, held = [reviews[i] for i in train], [reviews[i] for i in valid]
        boundary, polarity, margin, _ = fit_models(fitting)
        result = evaluate(held, boundary, polarity, margin)
        truths.extend(result.pop("polarity_truth"))
        predictions.extend(result.pop("polarity_predicted"))
        result.pop("outcomes")
        counts += [result["boundary"][key] for key in ("tp", "fp", "fn")]
        ungated += [result["ungated_boundary"][key] for key in ("tp", "fp", "fn")]
        false += result["false_splits"]
        singles += result["single_reviews"]
        folds.append({"fold": fold, "m": margin, "fit_review_ids": [r["record_id"] for r in fitting],
                      "held_review_ids": [r["record_id"] for r in held], **result})
        print(f"development fold {fold}: F1={result['boundary']['f1']:.6f}, m={margin}", flush=True)
    return {"boundary": counts_metrics(counts), "ungated_boundary": counts_metrics(ungated),
            "polarity_accuracy": float(accuracy_score(truths, predictions)),
            "polarity_macro_f1": float(f1_score(truths, predictions, labels=POLARITIES, average="macro", zero_division=0)),
            "false_splits": false, "single_reviews": singles, "false_split_rate": false / singles,
            "folds": folds}


def polarity_boundary_reviews(reviews, records):
    """Diagnostic target only; preserve original points for the single-review gate."""
    relabelled, excluded, total = [], 0, 0
    for review in reviews:
        if review["split"] != "train":
            raise ValueError("Diagnostics are TRAIN-only")
        raw = records[review["record_id"]].content_raw
        boundaries = []
        for left, right in zip(review["points"], review["points"][1:]):
            if left["polarity"] != right["polarity"]:
                mapped, missing = teacher_boundaries(raw, review["content"], [left, right])
                boundaries.extend(mapped)
                excluded += missing
                total += 1
        indices = {q: i for i, (q, _) in enumerate(word_spans(review["content"]))}
        labels = np.array([int(any(abs(indices[q] - indices[b]) <= 1 for b in boundaries))
                           for q in review["features"].gaps])
        relabelled.append(review | {"boundaries": boundaries, "labels": labels})
    return relabelled, {"teacher_boundaries": total, "mapped_boundaries": total - excluded,
                        "unmapped_boundaries_excluded": excluded}


def fit_diagnostic(reviews, *, balanced):
    if any(r["split"] != "train" for r in reviews):
        raise ValueError("Diagnostics are TRAIN-only")
    return fit_boundary(merge_features(reviews), np.concatenate([r["labels"] for r in reviews]),
                        balanced=balanced)


def diagnostic_score(reviews, probabilities, threshold, margin):
    counts = np.zeros(3, dtype=int)
    false, singles = 0, 0
    for review, probability in zip(reviews, probabilities, strict=True):
        cuts = select_offsets(review["content"], review["features"], probability, margin, threshold=threshold)
        counts += boundary_counts(review["content"], cuts, review["boundaries"])
        if review["selection_half"] == "random" and len(review["points"]) == 1:
            singles += 1
            false += bool(cuts)
    return counts, false, singles


def nested_threshold(reviews):
    """Four inner folds; outer-held reviews never reach this function."""
    cached, folds = [], []
    for train, valid in KFold(4, shuffle=True, random_state=42).split(reviews):
        fitting, held = [reviews[i] for i in train], [reviews[i] for i in valid]
        boundary = fit_diagnostic(fitting, balanced=False)
        cached.append((margin_inputs(fitting, boundary), held,
                       [boundary_probabilities(r["features"], boundary) for r in held]))
        folds.append({"fit_review_ids": [r["record_id"] for r in fitting],
                      "held_review_ids": [r["record_id"] for r in held]})
    curve = []
    for threshold in THRESHOLDS:
        counts = np.zeros(3, dtype=int)
        margins = []
        for singles, held, probabilities in cached:
            margin, _ = choose_margin(singles, GRID, threshold=threshold)
            counts += diagnostic_score(held, probabilities, threshold, margin)[0]
            margins.append(margin)
        curve.append({"threshold": threshold, "margins": margins, **counts_metrics(counts)})
    chosen = max(curve, key=lambda row: (row["f1"], -row["threshold"]))["threshold"]
    return chosen, {"folds": folds, "curve": curve}


def diagnostic_cv(reviews, *, balanced, nested):
    if any(r["split"] != "train" for r in reviews):
        raise ValueError("Diagnostics are TRAIN-only")
    counts = np.zeros(3, dtype=int)
    false, singles, folds = 0, 0, []
    for train, valid in KFold(5, shuffle=True, random_state=42).split(reviews):
        fitting, held = [reviews[i] for i in train], [reviews[i] for i in valid]
        threshold, inner = nested_threshold(fitting) if nested else (.5, None)
        boundary = fit_diagnostic(fitting, balanced=balanced)
        margin, _ = choose_margin(margin_inputs(fitting, boundary), GRID, threshold=threshold)
        result, fp, n = diagnostic_score(
            held, [boundary_probabilities(r["features"], boundary) for r in held], threshold, margin)
        counts += result
        false += fp
        singles += n
        folds.append({"fit_review_ids": [r["record_id"] for r in fitting],
                      "held_review_ids": [r["record_id"] for r in held], "threshold": threshold,
                      "m": margin, "inner": inner, "boundary": counts_metrics(result),
                      "false_splits": fp, "single_reviews": n})
    return {"boundary": counts_metrics(counts), "false_splits": false, "single_reviews": singles,
            "false_split_rate": false / singles if singles else None, "folds": folds}


def owner_diagnostics(reviews, records):
    polarity_only, mapping = polarity_boundary_reviews(reviews, records)
    results = {"kind": "exploratory TRAIN CV, not the registered rule", "polarity_mapping": mapping,
               "false_split_population": "original random-half single-point reviews", "variants": {}}
    for name, target, balanced, nested in (
            ("a_unweighted_nested", reviews, False, True),
            ("b_polarity_change", polarity_only, True, False),
            ("c_polarity_change_unweighted_nested", polarity_only, False, True)):
        result = diagnostic_cv(target, balanced=balanced, nested=nested)
        results["variants"][name] = result
        print(f"diagnostic {name}: " + json.dumps({k: v for k, v in result.items() if k != "folds"}), flush=True)
    return results


def preserve_attempt_one(output):
    path = output / "params.json"
    if not path.exists() or json.loads(path.read_text(encoding="utf-8"))["features"]["version"] != "9bc_v1":
        return
    for name in ("params", "development"):
        original = (output / f"{name}.json").read_bytes()
        target = output / f"{name}_attempt1.json"
        if target.exists():
            if target.read_bytes() != original:
                raise ValueError("Attempt-1 archive differs; refusing to overwrite history")
        else:
            with target.open("xb") as stream:
                stream.write(original)


def claim_test_receipt(output, payload):
    output.mkdir(parents=True, exist_ok=True)
    # Exclusive creation is the lock; even a partial receipt is never automatically removed.
    with (output / "test.started.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(payload, stream, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def join_text(text):
    start, end = 0, len(text)
    while start < end and (text[start].isspace() or category(text[start]).startswith("P")):
        start += 1
    while end > start and (text[end - 1].isspace() or category(text[end - 1]).startswith("P")):
        end -= 1
    return text[start:end]


def synthetic_joins(reviews, memberships):
    if any(r["split"] != "test" for r in reviews):
        raise ValueError("Synthetic generator is TEST-only")
    singles = [r for r in reviews if len(r["points"]) == 1]
    eligible = [r for r in singles if len(memberships.get(r["record_id"], set())) == 1
                and join_text(r["content"])]
    pairs = [(a, b) for a in eligible for b in eligible
             if memberships[a["record_id"]] != memberships[b["record_id"]]]
    pairs.sort(key=lambda pair: (digest([42, pair[0]["record_id"], pair[1]["record_id"]]),
                                 pair[0]["record_id"], pair[1]["record_id"]))
    cases = []
    for a, b in pairs[:100]:
        for separator in (". ", " "):
            left, right = join_text(a["content"]), join_text(b["content"])
            cases.append({"left_id": a["record_id"], "right_id": b["record_id"],
                          "punctuation": separator == ". ", "content": left + separator + right,
                          "join": len(left + separator)})
    return cases, {"single_reviews": len(singles), "eligible": len(eligible),
                   "excluded": len(singles) - len(eligible), "available_pairs": len(pairs)}


def score_test(args, params, identity, rows, records, memo, space, memberships):
    """Retired v1 scorer, retained only for historical guard regressions; unreachable from CLI."""
    if params["identity"] != identity:
        raise ValueError("Params inputs changed; retrain before scoring")
    if params["membership_snapshot"] == "pre-rebuild":
        raise ValueError("Pre-rebuild params cannot score E8; rebuild and retrain first")
    if params.get("features", {}).get("version") == STRONG_VERSION and not params.get("promoted"):
        raise ValueError("Unpromoted change-16 artifact cannot score E8")
    claim_test_receipt(args.output_dir, {"started_unix": time(), "params_sha256": file_hash(args.output_dir / "params.json"),
                                         "identity": identity})
    reviews, mapping = load_reviews(rows, records, args.ratings, "test")
    version = params["features"]["version"]
    extractor = strong_gap_features if version == STRONG_VERSION else gap_features
    examples, _ = extract(reviews, memo, space, params["candidate_limit"], identity, args.output_dir, version=version)
    result = evaluate(examples, params["boundary"], params["polarity"], params["m"])
    cases, generator = synthetic_joins(reviews, memberships)
    for case in cases:
        features = extractor(case["content"], memo, space, token_states(case["content"], memo.embedder),
                             params["candidate_limit"])
        cuts = cut_offsets(case["content"], features, params["boundary"], params["m"])
        hit, extras, _ = boundary_counts(case["content"], cuts, [case["join"]])
        case.update(cuts=cuts, hit=bool(hit), extra_cuts=extras)
    synthetic = {}
    for label, subset in (("all", cases), ("punctuation", [c for c in cases if c["punctuation"]]),
                          ("no_punctuation", [c for c in cases if not c["punctuation"]])):
        hits = sum(c["hit"] for c in subset)
        synthetic[label] = {"hits": hits, "cases": len(subset), "recall": hits / len(subset) if subset else None}
    named = []
    for text, expected_cut in NAMED:
        features = extractor(text, memo, space, token_states(text, memo.embedder), params["candidate_limit"])
        cuts = cut_offsets(text, features, params["boundary"], params["m"])
        named.append({"content": text, "cuts": cuts, "parts": cut_parts(text, cuts),
                      "expected_cut": expected_cut, "passed": bool(cuts) == expected_cut})
    result.update(mapping=mapping, synthetic=synthetic, generator=generator, synthetic_cases=cases,
                  named=named, mixed_themes="PENDING change 10", attribution="PENDING change 11")
    if fingerprints(args) != identity:
        raise ValueError("Inputs changed during scoring; receipt retained, results not published")
    write_json_atomic(args.output_dir / "test_results.json", result)
    print(json.dumps(result, indent=2))


def preserve_attempt_two(output):
    path = output / "params.json"
    if not path.exists() or json.loads(path.read_text(encoding="utf-8"))["features"]["version"] != "9bc_v2":
        return
    for name in ("params", "development"):
        target = output / f"{name}_attempt2.json"
        if target.exists():
            continue  # development.json may already describe change 16; never overwrite history.
        with target.open("xb") as stream:
            stream.write((output / f"{name}.json").read_bytes())


def require_train(reviews):
    if not reviews or any(r["split"] != "train" for r in reviews):
        raise ValueError("Strong student fitting/selection is TRAIN-only")


def predict_reviews(reviews, boundary):
    probability = boundary_probabilities(merge_features(reviews), boundary)
    edges = np.cumsum([len(r["features"].gaps) for r in reviews])
    return np.split(probability, edges[:-1])


def strong_selection(reviews, *, source_aware=False):
    """Only inner OOF scores select a recipe; no outer-held row enters here."""
    require_train(reviews)
    folds, probabilities = [], [[None] * len(reviews) for _ in STRONG_GRID]
    splits = (source_folds(reviews, 4) if source_aware else
              KFold(4, shuffle=True, random_state=42).split(reviews))
    for train_ids, held_ids in splits:
        fitting, held = [reviews[i] for i in train_ids], [reviews[i] for i in held_ids]
        features = merge_features(fitting)
        projections = strong_projections(features)
        labels = np.concatenate([r["labels"] for r in fitting])
        folds.append({"fit_review_ids": [r["record_id"] for r in fitting],
                      "held_review_ids": [r["record_id"] for r in held]})
        for i, configuration in enumerate(STRONG_GRID):
            model = fit_strong_boundary(features, labels, configuration, projections=projections)
            for index, values in zip(held_ids, predict_reviews(held, model), strict=True):
                probabilities[i][index] = values
    curve = []
    for i, values in enumerate(probabilities):
        singles = [(r["content"], r["features"], p) for r, p in zip(reviews, values, strict=True)
                   if r["selection_half"] == "random" and len(r["points"]) == 1]
        for threshold in STRONG_THRESHOLDS:
            margin, _ = choose_margin(singles, GRID, threshold=threshold,
                                      max_rate=.035 if source_aware else .05)
            counts, false, n = diagnostic_score(reviews, values, threshold, margin)
            curve.append({"configuration_index": i, "threshold": threshold, "m": margin,
                          "false_splits": false, "single_reviews": n, **counts_metrics(counts)})
    chosen = max(curve, key=lambda r: (r["f1"], -r["threshold"], -r["configuration_index"]))
    recipe = {"configuration": STRONG_GRID[chosen["configuration_index"]],
              "threshold": chosen["threshold"], "m": chosen["m"]}
    return recipe, {"folds": folds, "curve": curve}


def fit_recipe(reviews, recipe):
    require_train(reviews)
    boundary = fit_strong_boundary(merge_features(reviews), np.concatenate([r["labels"] for r in reviews]),
                                   recipe["configuration"])
    boundary["threshold"] = recipe["threshold"]
    return boundary


def strong_cv(reviews, *, source_aware=False):
    require_train(reviews)
    counts, false, singles, folds = np.zeros(3, dtype=int), 0, 0, []
    splits = (source_folds(reviews, 5) if source_aware else
              KFold(5, shuffle=True, random_state=42).split(reviews))
    for number, (train_ids, held_ids) in enumerate(splits, 1):
        fitting, held = [reviews[i] for i in train_ids], [reviews[i] for i in held_ids]
        recipe, inner = strong_selection(fitting, source_aware=True) if source_aware else strong_selection(fitting)
        boundary = fit_recipe(fitting, recipe)
        result, fp, n = diagnostic_score(held, predict_reviews(held, boundary), recipe["threshold"], recipe["m"])
        counts += result
        false, singles = false + fp, singles + n
        folds.append({"fit_review_ids": [r["record_id"] for r in fitting],
                      "held_review_ids": [r["record_id"] for r in held], "recipe": recipe,
                      "inner": inner, "boundary": counts_metrics(result), "false_splits": fp, "single_reviews": n})
        print(f"change16 outer fold {number}: " + json.dumps({"boundary": counts_metrics(result),
              "false_splits": fp, "single_reviews": n, "recipe": recipe}), flush=True)
    return {"boundary": counts_metrics(counts), "false_splits": false, "single_reviews": singles,
            "false_split_rate": false / singles, "folds": folds}


def reference_reviews(examples):
    """Attempt-2 features on the new space, with its original top-eight pool."""
    output = []
    for review in examples:
        f = review["features"]
        keep = np.flatnonzero(np.isin(f.gaps, student_gaps(review["content"], 8)))
        legacy = GapFeatures(*(getattr(f, name)[keep] for name in ("gaps", "gains", "similarities", "states")))
        output.append(review | {"features": legacy, "labels": review["labels"][keep]})
    return output


def named_cases(memo, space, boundary, margin):
    result = []
    for text, expected in NAMED:
        features = strong_gap_features(text, memo, space, token_states(text, memo.embedder))
        cuts = cut_offsets(text, features, boundary, margin)
        result.append({"content": text, "cuts": cuts, "parts": cut_parts(text, cuts),
                       "expected_cut": expected, "passed": bool(cuts) == expected})
    return result


def retrain_recipe(path, identity):
    params = json.loads(Path(path).read_text(encoding="utf-8"))
    if params["features"] != STRONG_FEATURES or not params["promoted"]:
        raise ValueError("Only the promoted unchanged change-16 recipe may be retrained")
    for key in ("source", "feature_sources", "teacher.jsonl", "selection.jsonl", "ratings", "model_name", "encoding_scheme"):
        if identity[key] != params["identity"][key]:
            raise ValueError(f"Recipe training identity changed: {key}")
    return params


def artifact_names(args):
    """Labelled change-16 outputs; a finished attempt is never overwritten."""
    label = getattr(args, "label", None) or (
        "retrained" if getattr(args, "retrain_recipe", None) else "attempt1")
    names = (f"params_change16_{label}.json", f"development_change16_{label}.json")
    if any((args.output_dir / name).exists() for name in names):
        raise FileExistsError(f"change-16 artifacts labelled {label!r} exist; pass a new --label")
    return names


def train(args, identity, rows, records, memo, space):
    params_name, development_name = artifact_names(args)
    reviews, mapping = load_reviews(rows, records, args.ratings, "train")
    summary = teacher_summary([r for r in rows if r["split"] == "train"], records) | {"scope": "TRAIN only"}
    preserve_attempt_two(args.output_dir)
    prior = retrain_recipe(args.retrain_recipe, identity) if args.retrain_recipe else None
    print("TRAIN teacher counts: " + json.dumps(summary), flush=True)
    print("TRAIN mapping and balance: " + json.dumps(mapping), flush=True)
    ceiling = oracle(reviews, None)
    write_json_atomic(args.output_dir / "candidate_registration_change16.json", {"identity": identity, "oracle": ceiling})
    print("TRAIN all-gap oracle: " + json.dumps(ceiling), flush=True)
    examples, token_passes = extract(reviews, memo, space, None, identity, args.output_dir, version=STRONG_VERSION)
    if prior is None:
        reference = cross_validate(reference_reviews(examples))
        development = strong_cv(examples)
        recipe, selection = strong_selection(examples)
        promoted = development["boundary"]["f1"] >= .7 and development["false_split_rate"] <= .05
    else:
        reference, development, selection = None, prior["promotion_cv"], None
        recipe, promoted = prior["recipe"], True
    boundary = fit_recipe(examples, recipe)
    polarity = fit_polarity(*polarity_data(examples))
    named = named_cases(memo, space, boundary, recipe["m"])
    old_groups = json.loads((args.output_dir / "pre_rebuild_groups.json").read_text(encoding="utf-8"))
    # Added groups/group_stats keys are NOT proof of a rebuilt embedding/theme generation.
    snapshot = ("pre-rebuild" if all(identity["groups"].get(k) == v for k, v in old_groups.items())
                else "changed-since-pre-rebuild")
    if prior is not None and snapshot == "pre-rebuild":
        raise ValueError("Frozen recipe retrain requires rebuilt pass-1 inputs")
    payload = {"corpus_mean": space.corpus_mean.tolist(), "vectors": space.vectors.tolist(),
               "group_ids": list(space.group_ids)}
    params = {"identity": identity, "membership_snapshot": snapshot, "features": STRONG_FEATURES,
              "candidate_limit": None, "m": recipe["m"], "grid": GRID, "recipe": recipe,
              "boundary": boundary, "polarity": polarity, "group_space": payload,
              "space_dir": identity["space_dir"], "group_space_sha256": digest(payload),
              "promoted": promoted, "promotion_cv": {k: v for k, v in development.items() if k != "folds"}}
    stats = {"kind": "TRAIN development, NOT E8", "change": 16, "attempt": 1, "identity": identity,
             "teacher": summary, "train": mapping, "oracle": ceiling, "cv": development,
             "attempt2_new_space_reference": reference, "final_selection": selection, "recipe": recipe,
             "promoted": promoted, "named_train_fit": named, "group_space_sha256": digest(payload),
             "space_dir": identity["space_dir"], "membership_snapshot": snapshot,
             "token_forward_passes": token_passes, "memo": dict(memo.stats),
             "excluded_token_candidates": sum(r["features"].excluded for r in examples),
             "test": "PENDING after rebuild and frozen-recipe retrain"}
    if fingerprints(args) != identity:
        raise ValueError("Inputs changed during training; params not published")
    artifact_names(args)  # Re-check just before writing: another run may have finished.
    exclusive_json(args.output_dir / params_name, params)
    exclusive_json(args.output_dir / development_name, stats)
    print("CHANGE16 RESULT: " + json.dumps({"cv": params["promotion_cv"], "recipe": recipe, "promoted": promoted,
          "space_dir": params["space_dir"], "group_space_sha256": params["group_space_sha256"],
          "reference": {k: v for k, v in reference.items() if k != "folds"} if reference else None,
          "named_train_fit": named}), flush=True)


def source_folds(reviews, count):
    require_train(reviews)
    sources = [r["source"] for r in reviews]
    if min(Counter(sources).values()) < count:
        raise ValueError("Each source needs enough reviews for source-stratified folds")
    return StratifiedKFold(count, shuffle=True, random_state=42).split(reviews, sources)


def source_specs(values):
    sources = [SimpleNamespace(name=name, aspects_dir=Path(aspects), input_dir=Path(space),
                               space_dir=Path(space), ratings=Path(ratings))
               for name, aspects, space, ratings in values]
    if len(sources) < 2 or len({s.name for s in sources}) != len(sources):
        raise ValueError("Multi-source training needs at least two uniquely named sources")
    return sorted(sources, key=lambda source: source.name)


def source_fingerprints(sources):
    inputs, models = {}, set()
    for source in sources:
        stats = json.loads((source.space_dir / "embed_stats.json").read_text(encoding="utf-8"))
        if stats.get("encoding_scheme", ENCODING_SCHEME) != ENCODING_SCHEME:
            raise ValueError("Source encoding mismatch")
        models.add(stats["model_used"])
        inputs[source.name] = {
            "space_dir": source.space_dir.resolve().as_posix(),
            "aspects_dir": source.aspects_dir.resolve().as_posix(),
            "groups": {name: file_hash(source.space_dir / name) for name in GROUP_FILES},
            "ratings_path": source.ratings.resolve().as_posix(), "ratings": file_hash(source.ratings),
            **{name: file_hash(source.aspects_dir / name) for name in ("teacher.jsonl", "selection.jsonl")}}
    if len(models) != 1:
        raise ValueError("All sources must share one embedding model")
    names = ("scripts/train_splitter.py", "src/unwrapathon/ingest/normalise.py",
             "src/unwrapathon/ingest/split.py", "src/unwrapathon/embed/model.py",
             "src/unwrapathon/verify/verifier.py", "src/unwrapathon/ingest/spans.py",
             "src/unwrapathon/themes/groups.py", "src/unwrapathon/contracts.py",
             "src/unwrapathon/io.py", "src/unwrapathon/embed/stage.py")
    names += tuple(path.relative_to(ROOT).as_posix()
                   for folder in ("group", "label", "verify")
                   for path in sorted((ROOT / f"src/unwrapathon/{folder}").rglob("*.py")))
    return {"sources": inputs, "model_name": models.pop(), "encoding_scheme": ENCODING_SCHEME,
            "sklearn_version": sklearn.__version__, "feature_sources": feature_source_hashes(),
            "source": {name: file_hash(ROOT / name) for name in names}, "features": V2_FEATURES}


def load_sources(sources):
    loaded, ids, texts = [], set(), set()
    for source in sources:
        records = {r.record_id: r for r in read_jsonl(source.input_dir / "records.jsonl", EvidenceRecord)}
        rows = load_teacher(source, records)
        selected_ids = {r["record_id"] for r in rows}
        selected_texts = [records[r["record_id"]].content for r in rows]
        if ids & selected_ids or texts.intersection(selected_texts) or len(set(selected_texts)) != len(selected_texts):
            raise ValueError("Duplicate review ID or content across the frozen source selections")
        ids.update(selected_ids)
        texts.update(selected_texts)
        space, memberships = load_space(source, records, None)
        ratings = json.loads(source.ratings.read_text(encoding="utf-8"))
        if not isinstance(ratings, dict):
            raise TypeError("Multi-source ratings must be a record-ID keyed ratings.json sidecar")
        loaded.append(SimpleNamespace(spec=source, records=records, rows=rows, space=space,
                                       memberships=memberships, ratings=ratings))
    if len({len(s.space.corpus_mean) for s in loaded}) != 1:
        raise ValueError("Source embedding dimensions differ")
    return loaded


def source_reviews(source, split):
    ratings = {}
    for rid, record in source.records.items():
        value = source.ratings.get(rid)
        ratings[rid] = (value if record.source_type.value != "steam"
                        and type(value) in (int, float) and np.isfinite(value) and 1 <= value <= 5 else None)
    reviews, mapping = load_reviews(source.rows, source.records, None, split, rating_map=ratings)
    selected = [row for row in source.rows if row["split"] == split]
    mapping.update(selected_reviews=len(selected), failed_excluded=sum(row["status"] == "failed" for row in selected))
    return [r | {"source": source.spec.name} for r in reviews], mapping


def training_rating_policy(reviews):
    require_train(reviews)
    observed = [r["rating"] for r in reviews for _ in r["points"] if r["rating"] is not None]
    return {"rule": "missing-train-mean-v1", "fallback_value": float(np.mean(observed)) if observed else 3.,
            "observed_train_spans": len(observed), "steam": "missing; voted_up ignored"}


def impute_reviews(reviews, policy):
    return [r | {"rating": r["rating"] if r["rating"] is not None else policy["fallback_value"]} for r in reviews]


def exclusive_json(path, payload):
    """No replacement, including after a partial write or interrupted evaluation."""
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(payload, stream, sort_keys=True, ensure_ascii=False, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def v2_label(label):
    if not label or len(label) > 80 or any(not (c.isascii() and (c.isalnum() or c in "_-")) for c in label):
        raise ValueError("v2 requires a portable --label (ASCII letters/digits, underscore or hyphen)")
    return label


def v2_artifacts(args):
    label = v2_label(args.label)
    names = [args.output_dir / f"{kind}_v2_{label}.json" for kind in ("params", "development")]
    if any(path.exists() for path in names):
        raise FileExistsError("v2 label already exists; artifacts are never overwritten")
    return names


def check_v2_receipt(output):
    if any((root / V2_RECEIPT).exists() for root in (OUTPUT, output)):
        raise FileExistsError("v2 TEST receipt exists: neither re-scoring nor refitting is permitted")


def claim_v2_receipt(output, payload):
    exclusive_json(output / V2_RECEIPT, payload)


def pool_ceiling(reviews, embedder):
    """Token coverage and candidate selection only: no CLS features or fitted model."""
    require_train(reviews)
    total = hits = candidates = excluded = 0
    for review in reviews:
        gaps, missing = pooled_gaps(review["content"], token_states(review["content"], embedder))
        hits += boundary_counts(review["content"], gaps, review["boundaries"])[0]
        total += len(review["boundaries"])
        candidates += len(gaps)
        excluded += missing
    recall = hits / total if total else 0.
    return {"reviews": len(reviews), "candidates": candidates, "excluded_token_gaps": excluded,
            "boundaries": total, "matched": hits, "matching_coverage": recall,
            "matching_f1_ceiling": 2 * recall / (1 + recall)}


def loso_cv(examples):
    require_train(examples)
    results = {}
    for source in sorted({r["source"] for r in examples}):
        fitting = [r for r in examples if r["source"] != source]
        held = [r for r in examples if r["source"] == source]
        recipe, inner = strong_selection(fitting, source_aware=True)
        boundary = fit_recipe(fitting, recipe)
        probabilities = predict_reviews(held, boundary)
        counts, false, n = diagnostic_score(held, probabilities, recipe["threshold"], recipe["m"])
        cut_reviews = sum(bool(select_offsets(r["content"], r["features"], p, recipe["m"],
                                             threshold=recipe["threshold"]))
                          for r, p in zip(held, probabilities, strict=True))
        results[source] = {"boundary": counts_metrics(counts), "false_splits": false, "single_reviews": n,
                           "false_split_rate": false / n if n else None,
                           "held_reviews": len(held), "cut_reviews": cut_reviews, "cut_share": cut_reviews / len(held),
                           "passed": bool(n > 0 and false / n <= .05 and counts[0] > 0),
                           "fit_review_ids": [r["record_id"] for r in fitting],
                           "held_review_ids": [r["record_id"] for r in held], "recipe": recipe, "inner": inner}
        print("v2 LOSO " + source + ": " + json.dumps({k: results[source][k] for k in
              ("boundary", "false_splits", "single_reviews", "cut_reviews", "held_reviews", "cut_share", "passed")}), flush=True)
    return results


def extract_sources(loaded, split, memo, identity, output):
    examples, mapping = [], {}
    for source in loaded:
        reviews, mapping[source.spec.name] = source_reviews(source, split)
        if not reviews:
            raise ValueError(f"No accepted {split} reviews for {source.spec.name}")
        rows, _ = extract(reviews, memo, source.space, POOL_LIMIT,
                          [identity, source.spec.name, digest(space_payload(source.space))], output,
                          version=POOLED_VERSION)
        examples.extend(rows)
    return examples, mapping


def train_sources(args, sources, identity, loaded, memo):
    check_v2_receipt(args.output_dir)
    params_path, development_path = v2_artifacts(args)
    reviews = [r for source in loaded for r in source_reviews(source, "train")[0]]
    ceiling = pool_ceiling(reviews, memo.embedder)
    registration_path = args.output_dir / f"candidate_registration_v2_{args.label}.json"
    exclusive_json(registration_path, {"identity": identity, "features": V2_FEATURES, "oracle": ceiling,
                                       "passed": ceiling["matching_f1_ceiling"] >= .7})
    if ceiling["matching_f1_ceiling"] < .7:
        raise ValueError(f"TRAIN pool ceiling below 0.7; stopped before feature extraction: {registration_path}")
    examples, mapping = extract_sources(loaded, "train", memo, identity, args.output_dir)
    development = strong_cv(examples, source_aware=True)
    transfer = loso_cv(examples)
    recipe, selection = strong_selection(examples, source_aware=True)
    boundary = fit_recipe(examples, recipe)
    policy = training_rating_policy(examples)
    polarity = fit_polarity(*polarity_data(impute_reviews(examples, policy)))
    promoted = ({s.spec.name for s in loaded} == set(V2_SOURCES)
                and ceiling["matching_f1_ceiling"] >= .7 and development["boundary"]["f1"] >= .7
                and development["false_split_rate"] <= .05 and all(r["passed"] for r in transfer.values()))
    space_rule = {"rule": SPACE_RULE, "dimension": len(loaded[0].space.corpus_mean),
                  "accepted_datasets": list(V2_DATASETS), "grouping_algorithm": grouping_algorithm(),
                  "training_spaces": {s.spec.name: digest(space_payload(s.space)) for s in loaded},
                  "loso": {name: {k: row[k] for k in ("boundary", "false_splits", "single_reviews", "passed",
                                                     "cut_reviews", "held_reviews", "cut_share")}
                           for name, row in transfer.items()}}
    params = {"identity": identity, "features": V2_FEATURES, "candidate_limit": POOL_LIMIT,
              "boundary": boundary, "polarity": polarity, "m": recipe["m"], "recipe": recipe,
              "grid": GRID, "rating_policy": policy, "space_policy": space_rule, "promoted": promoted,
              "test_receipt": (args.output_dir / V2_RECEIPT).resolve().as_posix(),
              "membership_snapshot": "multi-source-pass1", "v1_test": "retired; never scored"}
    stats = {"kind": "TRAIN development, NOT E8", "identity": identity, "train": mapping,
             "oracle": ceiling, "cv": development, "loso": transfer, "final_selection": selection,
             "recipe": recipe, "rating_policy": policy, "promoted": promoted, "memo": dict(memo.stats),
             "test": "NOT SCORED"}
    if source_fingerprints(sources) != identity:
        raise ValueError("Source inputs changed during training; no artifacts published")
    check_v2_receipt(args.output_dir)
    v2_artifacts(args)
    exclusive_json(development_path, stats)
    exclusive_json(params_path, params)
    print("V2 TRAIN RESULT: " + json.dumps({"promoted": promoted, "oracle": ceiling,
          "cv": {k: v for k, v in development.items() if k != "folds"}, "params": str(params_path)}), flush=True)
    return params, stats


def score_sources(args, sources, identity, loaded, memo):
    check_v2_receipt(args.output_dir)
    if args.output_dir.resolve() != OUTPUT.resolve():
        raise ValueError("v2 TEST scoring requires production data/cache/splitter output root")
    v2_label(args.label)
    params, pin = load_params(args.params, args.params_sha256)
    if (params["features"] != V2_FEATURES or params["identity"] != identity
            or params["test_receipt"] != (args.output_dir / V2_RECEIPT).resolve().as_posix()):
        raise ValueError("v2 params inputs or experiment receipt path changed")
    result_path = args.output_dir / f"test_results_v2_{args.label}.json"
    if result_path.exists():
        raise FileExistsError("v2 test results already exist")
    claim_v2_receipt(args.output_dir, {"started_unix": time(), "params_sha256": pin, "identity": identity})
    examples, mapping = extract_sources(loaded, "test", memo, identity, args.output_dir)
    examples = impute_reviews(examples, params["rating_policy"])
    result = evaluate(examples, params["boundary"], params["polarity"], params["m"])
    per_source, synthetic, named = {}, [], []
    for source in loaded:
        rows = [r for r in examples if r["source"] == source.spec.name]
        per_source[source.spec.name] = evaluate(rows, params["boundary"], params["polarity"], params["m"])
        cases, generator = synthetic_joins(rows, source.memberships)
        per_source[source.spec.name]["synthetic_generator"] = generator
        for case in cases:
            text = case["content"]
            features = pooled_gap_features(text, memo, source.space, token_states(text, memo.embedder))
            cuts = cut_offsets(text, features, params["boundary"], params["m"])
            hits, extras, _ = boundary_counts(text, cuts, [case["join"]])
            synthetic.append(case | {"source": source.spec.name, "cuts": cuts, "hit": bool(hits), "extras": extras})
        for text, expected in NAMED:
            features = pooled_gap_features(text, memo, source.space, token_states(text, memo.embedder))
            cuts = cut_offsets(text, features, params["boundary"], params["m"])
            named.append({"source": source.spec.name, "content": text, "cuts": cuts, "parts": cut_parts(text, cuts),
                          "expected_cut": expected, "passed": bool(cuts) == expected})
    subsets = {"pooled": synthetic, "punctuation": [c for c in synthetic if c["punctuation"]],
               "no_punctuation": [c for c in synthetic if not c["punctuation"]]}
    subsets.update({s.spec.name: [c for c in synthetic if c["source"] == s.spec.name] for s in loaded})
    summaries = {key: {"cases": len(cases), "hits": sum(c["hit"] for c in cases),
                       "recall": sum(c["hit"] for c in cases) / len(cases) if cases else None}
                 for key, cases in subsets.items()}
    passed = (result["boundary"]["f1"] >= .7 and result["single_reviews"] > 0 and result["false_split_rate"] <= .05
              and summaries["pooled"]["cases"] > 0 and summaries["pooled"]["recall"] >= .8)
    result.update(per_source=per_source, mapping=mapping, synthetic=summaries, synthetic_cases=synthetic, named=named,
                  pooled_boundary_checks_passed=passed, full_e8="PENDING mixed themes and final attribution")
    if source_fingerprints(sources) != identity or file_hash(args.params) != pin:
        raise ValueError("Inputs changed during scoring; receipt retained, results not published")
    exclusive_json(result_path, result)
    return result


def multisource_main(args):
    check_v2_receipt(args.output_dir)
    if args.score_test and args.output_dir.resolve() != OUTPUT.resolve():
        raise ValueError("v2 TEST scoring requires production data/cache/splitter output root")
    if args.retrain_recipe:
        raise ValueError("v2 uses its registered nested selection, not a change-16 recipe")
    if args.train:
        v2_artifacts(args)
    elif not args.params or not args.params_sha256 or not args.label:
        raise ValueError("v2 scoring requires --params, --params-sha256 and --label")
    # Training and scoring share an exclusive process guard, separate from the permanent receipt.
    lock = args.output_dir / "v2.active.json"
    exclusive_json(lock, {"pid": os.getpid(), "mode": "train" if args.train else "score-test"})
    memo = None
    try:
        check_v2_receipt(args.output_dir)
        sources = source_specs(args.source)
        identity = source_fingerprints(sources)
        loaded = load_sources(sources)
        memo = SplitCache(Embedder(model_name=identity["model_name"], fallback=None, batch_size=1), args.output_dir / "v2_cache")
        if args.train:
            train_sources(args, sources, identity, loaded, memo)
        else:
            score_sources(args, sources, identity, loaded, memo)
    finally:
        if memo is not None:
            memo.close()
        lock.unlink()
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--train", action="store_true")
    mode.add_argument("--score-test", action="store_true")
    parser.add_argument("--input-dir", type=Path)
    parser.add_argument("--space-dir", type=Path)
    parser.add_argument("--retrain-recipe", type=Path, help="refit a promoted recipe on rebuilt space; no selection")
    parser.add_argument("--label", help="change-16 artifact label (default attempt1, or retrained); never overwritten")
    parser.add_argument("--aspects-dir", type=Path)
    parser.add_argument("--ratings", type=Path)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--source", action="append", nargs=4,
                        metavar=("NAME", "ASPECTS_DIR", "SPACE_DIR", "RATINGS_JSON"),
                        help="repeat for v2 multi-source inputs; source space contains its records")
    parser.add_argument("--params", type=Path, help="explicit reviewed v2 artifact for one-shot scoring")
    parser.add_argument("--params-sha256", help="exact reviewed v2 artifact digest")
    parser.add_argument("--boundary-model", choices=("trees", "token-v3"), default="trees",
                        help="token-v3 uses the separately registered change-19 transformer")
    args = parser.parse_args(argv)
    if args.retrain_recipe and not args.train:
        parser.error("--retrain-recipe requires --train")
    if args.source and any(getattr(args, key) is not None for key in ("input_dir", "space_dir", "aspects_dir", "ratings")):
        parser.error("--source cannot be combined with --input-dir, --space-dir, --aspects-dir or --ratings")
    check_v2_receipt(args.output_dir)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.boundary_model == "token-v3":
        from unwrapathon.ingest.split_token_train import run
        return run(SimpleNamespace(**globals()), args)
    if args.source:
        return multisource_main(args)
    check_v2_receipt(args.output_dir)
    if (args.output_dir / "test.started.json").exists():
        raise FileExistsError("Test receipt exists: neither re-scoring nor refitting is permitted")
    if args.score_test:
        raise ValueError("v1 TEST is retired unscored; v2 scoring requires --source")
    args.input_dir = args.input_dir or ROOT / "data/processed/spotify_90d"
    args.space_dir = args.space_dir or ROOT / "data/processed/spotify_90d"
    args.aspects_dir = args.aspects_dir or ROOT / "data/cache/aspects"
    args.ratings = args.ratings or ROOT / "data/raw/app_store/2026-10-21.jsonl"
    identity = fingerprints(args)
    records = {r.record_id: r for r in read_jsonl(args.input_dir / "records.jsonl", EvidenceRecord)}
    rows = load_teacher(args, records)
    memo = VectorMemo(Embedder(model_name=identity["model_name"], fallback=None, batch_size=1),
                      args.aspects_dir / "detector.sqlite", args.output_dir)
    try:
        space, _ = load_space(args, records, memo)
        train(args, identity, rows, records, memo, space)
    finally:
        memo.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
