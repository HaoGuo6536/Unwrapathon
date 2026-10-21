"""PLAN-012 change 10: a simultaneous, split-span-only membership post-pass."""

import hashlib
import json
from collections import Counter

import numpy as np

from unwrapathon.contracts import EvidenceRecord, Theme
from unwrapathon.ingest.split import predict_polarity
from unwrapathon.ingest.split_stage import file_hash, load_params, rating_values
from unwrapathon.io import read_jsonl
from unwrapathon.themes.build import block_records
from unwrapathon.themes.rounds import (
    centroid,
    consolidation_embeddings,
    unit_embeddings,
)


def polarity_summary(themes, predictions):
    """Opposite means positive vs negative, not neutral/mixed vs another class.

    Membership correction uses any differing class; E8's opposite-polarity metric
    has a direction only for positive/negative majorities. Report all classes and
    unconstrained themes too, so neutral/mixed cannot silently disappear.
    """
    rows = {}
    opposite = {"positive": "negative", "negative": "positive"}
    for theme in themes:
        counts = Counter(predictions[bid] for bid in theme.member_block_ids)
        majority, n = max(counts.items(), key=lambda item: (item[1], item[0])) if counts else (None, 0)
        total = sum(counts.values())
        polarity = majority if total and n / total >= .6 else None
        share = counts.get(opposite.get(polarity), 0) / total if total else 0.0
        rows[theme.theme_id] = {"polarity": polarity, "counts": dict(counts),
                                "opposite_share": share, "mixed": share >= .3}
    return {"themes": rows, "mixed_themes": sum(row["mixed"] for row in rows.values()),
            "mixed_top_level_themes": sum(rows[t.theme_id]["mixed"] for t in themes if t.parent_theme_id is None)}


def enforce_polarity(themes, emb, ids, records, predictions, split_ids, settings):
    """Freeze majority/centroids before moving; ID-order breaks equal-score ties.

    Keep D3 centroids in raw unit space. Children lose departed members and gain
    none (incoming spans are adopted by a parent, not retroactive founders).
    Nonempty themes that become weak are retained: dropping them would move
    unsplit blocks to noise, contrary to this post-pass's contract.
    """
    index = {bid: i for i, bid in enumerate(ids)}
    mapping = block_records(records)
    if set(ids) != set(mapping) or len(index) != len(ids) or set(predictions) != set(ids):
        raise ValueError("Polarity inputs must describe exactly the embedding rows")
    before = polarity_summary(themes, predictions)
    parents = sorted((t for t in themes if t.parent_theme_id is None), key=lambda t: t.theme_id)
    memberships = {t.theme_id: set(t.member_block_ids) for t in parents}
    assigned = [bid for t in parents for bid in t.member_block_ids]
    if len(set(assigned)) != len(assigned):
        raise ValueError("Top-level themes must have disjoint block membership")
    # The same space and τ_adopt bar as consolidation's adoption step (S5.2).
    centered = consolidation_embeddings(emb, settings.consolidation_space)
    centers = {t.theme_id: centroid(centered[[index[b] for b in t.member_block_ids]]) for t in parents}
    polarities = {tid: row["polarity"] for tid, row in before["themes"].items()}
    moves = []
    for theme in parents:
        source = theme.theme_id
        if polarities[source] is None:
            continue
        for bid in sorted(set(theme.member_block_ids) & set(split_ids)):
            predicted = predictions[bid]
            if predicted == polarities[source]:
                continue
            vector = centered[index[bid]]
            candidates = [(float(vector @ centers[t.theme_id]), t.theme_id) for t in parents
                          if t.theme_id != source and polarities[t.theme_id] == predicted
                          and np.linalg.norm(centers[t.theme_id]) > 1e-12
                          and np.linalg.norm(vector) > 1e-12]
            score, target = min(candidates, key=lambda pair: (-pair[0], pair[1])) if candidates else (None, None)
            if score is None or score < settings.tau_adopt:
                target = None
            memberships[source].remove(bid)
            if target is not None:
                memberships[target].add(bid)
            moves.append({"block_id": bid, "from": source, "to": target,
                          "polarity": predicted, "source_polarity": polarities[source], "cosine": score})
    unit = unit_embeddings(emb)
    output = []
    for theme in themes:
        members = (memberships[theme.theme_id] if theme.parent_theme_id is None
                   else set(theme.member_block_ids) & memberships[theme.parent_theme_id])
        if not members:
            continue
        output.append(theme.model_copy(update={
            "member_block_ids": sorted(members),
            "member_record_ids": sorted({mapping[b].record_id for b in members}),
            "centroid": centroid(unit[[index[b] for b in sorted(members)]]).tolist(),
        }))
    return output, {"moves": moves, "moved_to_theme": sum(m["to"] is not None for m in moves),
                    "moved_to_noise": sum(m["to"] is None for m in moves),
                    "tau_adopt": settings.tau_adopt, "space": settings.consolidation_space,
                    "before": before, "after": polarity_summary(output, predictions)}


def run_postpass(directory, themes, emb, ids, records):
    """Read frozen split generation and ratings, never fit or load a model."""
    manifest = json.loads((directory / "split_manifest.json").read_text(encoding="utf-8"))
    if manifest.get("status") != "complete":
        raise ValueError("Split publication is incomplete")
    params_path = directory / "pass1" / "split_params.json"
    params, pin = load_params(params_path, manifest["params_sha256"])
    if manifest["records_sha256"] != file_hash(directory / "records.jsonl"):
        raise ValueError("Split records changed before polarity post-pass")
    stats = json.loads((directory / "embed_stats.json").read_text(encoding="utf-8"))
    if (stats["model_used"] != params["identity"]["model_name"]
            or stats["encoding_scheme"] != params["identity"]["encoding_scheme"]):
        raise ValueError("Polarity student embedding model/encoding mismatch")
    blocks = {b.block_id: b for r in records for b in r.blocks}
    for bid, expected in manifest["split_blocks"].items():
        block = blocks[bid]
        actual = {"record_id": block.record_id, "char_start": block.char_start, "char_end": block.char_end,
                  "text_sha256": hashlib.sha256(block.text.encode()).hexdigest()}
        if actual != expected:
            raise ValueError("Split-span provenance mismatch")
    path = directory / "ratings.json"
    ratings = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    values, rating_stats = rating_values(records, ratings, params)
    predictions = dict(zip(ids, predict_polarity(emb, np.array([values[blocks[b].record_id] for b in ids]),
                                                params["polarity"]).tolist(), strict=True))
    # Pass 1 is scored with the identical student/rating policy, on its own rows.
    first = directory / "pass1"
    for name, expected in manifest["pass1"].items():
        if file_hash(first / name) != expected:
            raise ValueError("Pass-1 provenance hash mismatch")
    old_records = read_jsonl(first / "records.jsonl", EvidenceRecord)
    old_blocks = {b.block_id: b for r in old_records for b in r.blocks}
    old_ids = (first / "block_ids.txt").read_text(encoding="utf-8").splitlines()
    old_emb = np.load(first / "block_embeddings.npy", allow_pickle=False)
    old_predictions = dict(zip(old_ids, predict_polarity(
        old_emb, np.array([values[old_blocks[b].record_id] for b in old_ids]), params["polarity"]).tolist(), strict=True))
    return predictions, set(manifest["split_blocks"]), {
        "params_sha256": pin, "ratings": rating_stats,
        "pass1": polarity_summary(read_jsonl(first / "themes.jsonl", Theme), old_predictions),
    }
