"""Offline PLAN-012 change 9; TRAIN development now, one-shot E8 after rebuild."""

import argparse
import hashlib
import json
import os
import sqlite3
from collections import Counter
from pathlib import Path
from time import time
from unicodedata import category

# The detector memo was produced with one CPU compute thread. No direct torch import.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

import numpy as np
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import KFold

from unwrapathon.contracts import EvidenceRecord, Theme
from unwrapathon.embed.model import ENCODING_SCHEME, Embedder
from unwrapathon.ingest.split import (
    GapFeatures,
    boundary_counts,
    boundary_probabilities,
    build_group_space,
    choose_margin,
    cut_offsets,
    cut_parts,
    fit_boundary,
    fit_polarity,
    gap_features,
    predict_polarity,
    select_offsets,
    student_gaps,
    teacher_boundaries,
    token_states,
    word_spans,
)
from unwrapathon.io import read_jsonl, write_bytes_atomic, write_json_atomic
from unwrapathon.label.models import LabelAttempt
from unwrapathon.themes.groups import group_themes, union_theme
from unwrapathon.verify.verifier import verify

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/cache/splitter"
GROUP_FILES = ("records.jsonl", "themes.jsonl", "labels.jsonl", "block_embeddings.npy",
               "block_ids.txt", "embed_stats.json")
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
    model = json.loads((args.input_dir / "embed_stats.json").read_text(encoding="utf-8"))["model_used"]
    sources = ("src/unwrapathon/ingest/split.py", "scripts/train_splitter.py",
               "src/unwrapathon/embed/model.py", "src/unwrapathon/ingest/normalise.py",
               "src/unwrapathon/verify/verifier.py", "src/unwrapathon/ingest/spans.py",
               "src/unwrapathon/themes/groups.py")
    sources += tuple(path.relative_to(ROOT).as_posix()
                     for path in sorted((ROOT / "src/unwrapathon/group").rglob("*.py")))
    return {"groups": {name: file_hash(args.input_dir / name) for name in GROUP_FILES},
            "teacher.jsonl": file_hash(args.aspects_dir / "teacher.jsonl"),
            "selection.jsonl": file_hash(args.aspects_dir / "selection.jsonl"),
            "ratings": file_hash(args.ratings), "model_name": model,
            "model_name_sha256": hashlib.sha256(model.encode("utf-8")).hexdigest(),
            "encoding_scheme": ENCODING_SCHEME,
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


def load_reviews(rows, records, ratings_path, split):
    selected = [r for r in rows if r["split"] == split and r["status"] == "accepted"]
    wanted = {records[r["record_id"]].provenance.external_id for r in selected}
    ratings = {}
    for row in jsonl(ratings_path):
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
        if record.provenance.external_id not in ratings:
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
                              "rating": ratings[record.provenance.external_id]})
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
    themes = read_jsonl(args.input_dir / "themes.jsonl", Theme)
    finals = {a.theme_id: a for a in read_jsonl(args.input_dir / "labels.jsonl", LabelAttempt)}
    raw = {rid: record.content_raw for rid, record in records.items()}
    for theme in themes:
        final = finals.get(theme.theme_id)
        theme.label = final.label if final else None
        theme.verification = (verify(final.label, theme.member_record_ids, raw)
                              if final and final.label else final.verification if final else None)
    groups = group_themes(themes, memo)
    matrix = np.load(args.input_dir / "block_embeddings.npy", allow_pickle=False)
    block_ids = (args.input_dir / "block_ids.txt").read_text(encoding="utf-8").splitlines()
    space = build_group_space(groups, themes, block_ids, matrix)
    memberships = {}
    by_id = {theme.theme_id: theme for theme in themes}
    for group in groups:
        if group.group_id in space.group_ids:
            for rid in union_theme(group, by_id).member_record_ids:
                memberships.setdefault(rid, set()).add(group.group_id)
    return space, memberships


def extract(reviews, memo, space, limit, identity, output):
    folder = output / "features"
    folder.mkdir(exist_ok=True)
    extracted = []
    token_passes = 0
    for i, review in enumerate(reviews):
        key = digest([identity, limit, review["content"]])
        path = folder / f"{key}.npz"
        if path.exists():
            with np.load(path, allow_pickle=False) as cached:
                features = GapFeatures(*(cached[k].copy() for k in ("gaps", "gains", "similarities", "states")),
                                       int(cached["excluded"]))
        else:
            tokens = token_states(review["content"], memo.embedder)
            features = gap_features(review["content"], memo, space, tokens, limit)
            write_bytes_atomic(path, lambda stream, features=features: np.savez_compressed(
                stream, gaps=features.gaps, gains=features.gains, similarities=features.similarities,
                states=features.states, excluded=features.excluded))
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
    return GapFeatures(*(np.concatenate([getattr(value, name) for value in values])
                         for name in ("gaps", "gains", "similarities", "states")))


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
    if params["identity"] != identity:
        raise ValueError("Params inputs changed; retrain before scoring")
    if params["membership_snapshot"] == "pre-rebuild":
        raise ValueError("Pre-rebuild params cannot score E8; rebuild and retrain first")
    claim_test_receipt(args.output_dir, {"started_unix": time(), "params_sha256": file_hash(args.output_dir / "params.json"),
                                         "identity": identity})
    reviews, mapping = load_reviews(rows, records, args.ratings, "test")
    examples, _ = extract(reviews, memo, space, params["candidate_limit"], identity, args.output_dir)
    result = evaluate(examples, params["boundary"], params["polarity"], params["m"])
    cases, generator = synthetic_joins(reviews, memberships)
    for case in cases:
        features = gap_features(case["content"], memo, space, token_states(case["content"], memo.embedder),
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
        features = gap_features(text, memo, space, token_states(text, memo.embedder), params["candidate_limit"])
        cuts = cut_offsets(text, features, params["boundary"], params["m"])
        named.append({"content": text, "cuts": cuts, "parts": cut_parts(text, cuts),
                      "expected_cut": expected_cut, "passed": bool(cuts) == expected_cut})
    result.update(mapping=mapping, synthetic=synthetic, generator=generator, synthetic_cases=cases,
                  named=named, mixed_themes="PENDING change 10", attribution="PENDING change 11")
    if fingerprints(args) != identity:
        raise ValueError("Inputs changed during scoring; receipt retained, results not published")
    write_json_atomic(args.output_dir / "test_results.json", result)
    print(json.dumps(result, indent=2))


def train(args, identity, rows, records, memo, space):
    preserve_attempt_one(args.output_dir)
    reviews, mapping = load_reviews(rows, records, args.ratings, "train")
    summary = teacher_summary([r for r in rows if r["split"] == "train"], records) | {"scope": "TRAIN only"}
    print("TRAIN teacher counts: " + json.dumps(summary), flush=True)
    print("TRAIN mapping and balance: " + json.dumps(mapping), flush=True)
    limit, ceilings = register_candidates(reviews, identity, args.output_dir)
    examples, token_passes = extract(reviews, memo, space, limit, identity, args.output_dir)
    development = cross_validate(examples)
    diagnostics = owner_diagnostics(examples, records)
    boundary, polarity, margin, curve = fit_models(examples)
    fitted = evaluate(examples, boundary, polarity, margin)
    baseline = args.output_dir / "pre_rebuild_groups.json"
    if not baseline.exists():
        # Frozen on this first, explicitly pre-rebuild execution; never overwritten on retrain.
        with baseline.open("x", encoding="utf-8") as stream:
            json.dump(identity["groups"], stream, sort_keys=True)
    old_groups = json.loads(baseline.read_text(encoding="utf-8"))
    snapshot = "pre-rebuild" if old_groups == identity["groups"] else "changed-since-pre-rebuild"
    params = {"identity": identity, "membership_snapshot": snapshot, "features": FEATURES,
              "candidate_limit": limit, "m": margin, "grid": GRID,
              "boundary": boundary, "polarity": polarity,
              "group_space": {"corpus_mean": space.corpus_mean.tolist(), "vectors": space.vectors.tolist(),
                              "group_ids": list(space.group_ids)}}
    stats = {"kind": "development, NOT E8", "attempt": 2, "identity": identity,
             "teacher": summary, "train": mapping, "diagnostics": diagnostics,
             "oracle": ceilings, "candidate_limit": limit, "m": margin,
             "cv": development, "train_false_splits": fitted["false_splits"],
             "train_single_reviews": fitted["single_reviews"], "train_false_split_rate": fitted["false_split_rate"],
             "margin_curve": curve, "excluded_token_candidates": sum(r["features"].excluded for r in examples),
             "memo": dict(memo.stats), "token_forward_passes": token_passes,
             "membership_snapshot": snapshot, "test": "PENDING after rebuild and retrain",
             "mixed_themes": "PENDING change 10", "attribution": "PENDING change 11"}
    if fingerprints(args) != identity:
        raise ValueError("Inputs changed during training; params not published")
    write_json_atomic(args.output_dir / "params.json", params)
    write_json_atomic(args.output_dir / "development.json", stats)
    printable = {k: v for k, v in stats.items() if k not in {"margin_curve", "cv", "diagnostics", "identity"}}
    printable["cv"] = {k: v for k, v in development.items() if k != "folds"}
    print(json.dumps(printable, indent=2), flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--train", action="store_true")
    mode.add_argument("--score-test", action="store_true")
    parser.add_argument("--input-dir", type=Path, default=ROOT / "data/processed/spotify_90d")
    parser.add_argument("--aspects-dir", type=Path, default=ROOT / "data/cache/aspects")
    parser.add_argument("--ratings", type=Path, default=ROOT / "data/raw/app_store/2026-10-21.jsonl")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    args = parser.parse_args(argv)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if (args.output_dir / "test.started.json").exists():
        raise FileExistsError("Test receipt exists: neither re-scoring nor refitting is permitted")
    identity = fingerprints(args)
    records = {r.record_id: r for r in read_jsonl(args.input_dir / "records.jsonl", EvidenceRecord)}
    rows = load_teacher(args, records)
    memo = VectorMemo(Embedder(model_name=identity["model_name"], fallback=None),
                      args.aspects_dir / "detector.sqlite", args.output_dir)
    try:
        space, memberships = load_space(args, records, memo)
        if args.train:
            train(args, identity, rows, records, memo, space)
        else:
            params = json.loads((args.output_dir / "params.json").read_text(encoding="utf-8"))
            score_test(args, params, identity, rows, records, memo, space, memberships)
    finally:
        memo.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
