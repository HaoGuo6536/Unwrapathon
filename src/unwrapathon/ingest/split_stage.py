"""Hash-pinned two-pass splitting; no teacher/test labels or production vector cache.

The default pin is attempt 2 in docs/records/2026-10-21-eval-e8-splitting.md.
A replacement artifact requires an explicit SHA-256 supplied by its operator.
"""

import hashlib
import io
import json
import shutil
import sqlite3
from collections import Counter
from pathlib import Path

import numpy as np

from unwrapathon.contracts import Block, EvidenceRecord, Theme
from unwrapathon.embed.model import ENCODING_SCHEME, Embedder
from unwrapathon.embed.stage import embedding_sha256
from unwrapathon.ingest.near_dupe import is_countable
from unwrapathon.ingest.segment import segment
from unwrapathon.ingest.split import (
    NUMERIC_DIM,
    POOL_LIMIT,
    POOLED_VERSION,
    STRONG_VERSION,
    GapFeatures,
    StrongGapFeatures,
    TextMemo,
    build_group_space,
    cut_offsets,
    cut_parts,
    feature_arrays,
    features_from_arrays,
    gap_features,
    pooled_gap_features,
    project_features,
    strong_gap_features,
    token_states,
    validate_strong_boundary,
)
from unwrapathon.ingest.split_token import TOKEN_VERSION
from unwrapathon.io import (
    read_jsonl,
    write_bytes_atomic,
    write_json_atomic,
    write_jsonl_atomic,
)
from unwrapathon.log import drain_fallbacks, get_logger, log_fallback
from unwrapathon.paths import cache_dir, processed_dir
from unwrapathon.themes.groups import ThemeGroup, group_inputs, grouping_algorithm

PARAMS_SHA256 = "5026fc380f565e5d6f4bd8c8260f01d774ff40e77ca44a2f5ed5047f543a3765"
V2_SOURCES = ("gplay_apps", "spotify_90d", "steam_games")
V2_DATASETS = (*V2_SOURCES, "spotify_6w")
SPACE_RULE = "same-encoder-grouping-loso-v1"
PROVENANCE = ("records.jsonl", "ratings.json", "themes.jsonl", "labels.jsonl", "groups.jsonl",
              "block_embeddings.npy", "block_ids.txt", "dataset.json", "ingest_stats.json",
              "embed_stats.json", "themes_meta.json", "label_stats.json", "group_stats.json",
              "pipeline_timings.json", "pipeline_pass_timings.json")
logger = get_logger(__name__)


def file_hash(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def load_params(path=None, expected_sha256=None):
    path = Path(path) if path is not None else cache_dir("splitter") / "params.json"
    expected = expected_sha256 or PARAMS_SHA256
    if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
        raise ValueError("split params SHA-256 must be 64 lowercase hex characters")
    payload = path.read_bytes()
    actual = hashlib.sha256(payload).hexdigest()
    if actual != expected:
        raise ValueError("split params SHA-256 mismatch")
    params = json.loads(payload)
    version = params["features"]["version"]
    if version == TOKEN_VERSION:
        from unwrapathon.ingest.split_token import validate_params
        if params["identity"]["encoding_scheme"] != ENCODING_SCHEME:
            raise ValueError("split params feature/encoding mismatch")
        validate_params(params, path)
        return params, actual
    if (version not in ("9bc_v2", STRONG_VERSION, POOLED_VERSION)
            or params["identity"]["encoding_scheme"] != ENCODING_SCHEME):
        raise ValueError("split params feature/encoding mismatch")
    # Exercise both exported students on one row, validating shapes and finiteness.
    dim = len(params["polarity"]["mean"]) - 1
    from unwrapathon.ingest.split import boundary_probabilities, predict_polarity
    features = GapFeatures(np.array([1]), np.zeros(1), np.zeros(1), np.zeros((1, dim)))
    models = [params["polarity"]]
    if version in (STRONG_VERSION, POOLED_VERSION):
        validate_strong_boundary(params["boundary"])
        features = StrongGapFeatures(features.gaps, features.gains, features.similarities, features.states,
                                     context=np.zeros((1, 4, dim)), encodings=np.zeros((1, 6, dim)),
                                     numeric=np.zeros((1, NUMERIC_DIM)))
        if version == POOLED_VERSION:
            validate_v2_params(params, dim)
        elif params["candidate_limit"] is not None or digest(params["group_space"]) != params["group_space_sha256"]:
            raise ValueError("strong params candidate/group-space mismatch")
    else:
        models.append(params["boundary"]["logistic"])
    probabilities = boundary_probabilities(features, params["boundary"])
    predict_polarity(np.zeros((1, dim)), np.array([3.]), params["polarity"])
    for model in models:
        if (any(not np.isfinite(model[key]).all() for key in ("mean", "scale", "weights", "intercept"))
                or np.any(np.asarray(model["scale"]) <= 0)):
            raise ValueError("nonfinite or invalid student parameters")
    if not np.isfinite(probabilities).all():
        raise ValueError("nonfinite boundary parameters")
    limits = {"9bc_v2": (8, 16, 32, None), STRONG_VERSION: (None,), POOLED_VERSION: (POOL_LIMIT,)}
    if (not np.isfinite(params["m"]) or not 1 <= params["polarity"]["mean"][-1] <= 5
            or params["candidate_limit"] not in limits[version]):
        raise ValueError("invalid split params")
    return params, actual


def rating_values(records, ratings, params):
    """Use the fitted scaler's last mean: TRAIN span-weighted review stars."""
    policy = params.get("rating_policy")
    mean = float(policy["fallback_value"] if policy else params["polarity"]["mean"][-1])
    values, missing = {}, 0
    for record in records:
        rating = ratings.get(record.record_id)
        if policy and record.source_type.value == "steam":
            rating = None
        if type(rating) not in (int, float) or not np.isfinite(rating) or not 1 <= rating <= 5:
            rating = mean
            missing += 1
        values[record.record_id] = rating
    stats = {"missing": missing, "records": len(records),
             "missing_share": missing / len(records) if records else 0.0,
             "fallback_value": mean, "fallback_source": "polarity.mean[-1] (TRAIN span-weighted stars)"}
    if policy:
        stats["fallback_source"] = "rating_policy.fallback_value (observed TRAIN span-weighted stars)"
        stats["policy"] = policy["rule"]
    logger.info("Missing star ratings: %d/%d (%.2f%%); training mean %.6f",
                missing, len(records), 100 * stats["missing_share"], mean)
    if missing:
        log_fallback(logger, "split ratings", f"{missing}/{len(records)} missing; TRAIN mean {mean:.6f}")
    return values, stats


def space_payload(space):
    return {"corpus_mean": space.corpus_mean.tolist(), "vectors": space.vectors.tolist(),
            "group_ids": list(space.group_ids)}


def validate_v2_params(params, dim):
    policy = params["space_policy"]
    transfer = policy["loso"]
    if (params["candidate_limit"] != POOL_LIMIT or params["promoted"] is not True
            or policy["rule"] != SPACE_RULE or policy["dimension"] != dim
            or policy["grouping_algorithm"] != grouping_algorithm()
            or set(policy["accepted_datasets"]) != set(V2_DATASETS)
            or set(policy["training_spaces"]) != set(V2_SOURCES)
            or set(transfer) != set(V2_SOURCES)
            or any(type(row["single_reviews"]) is not int or row["single_reviews"] <= 0
                   or type(row["false_splits"]) is not int
                   or not 0 <= row["false_splits"] / row["single_reviews"] <= .05
                   or any(type(row["boundary"][key]) is not int or row["boundary"][key] < 0
                          for key in ("tp", "fp", "fn"))
                   or row["boundary"]["tp"] <= 0
                   for row in transfer.values())):
        raise ValueError("v2 params lack passing production-source transfer evidence")
    rating = params["rating_policy"]
    if (rating["rule"] != "missing-train-mean-v1"
            or not np.isfinite(rating["fallback_value"]) or not 1 <= rating["fallback_value"] <= 5):
        raise ValueError("invalid v2 rating policy")


def check_group_space(params, space, dataset):
    actual = digest(space_payload(space))
    if params["features"]["version"] in (POOLED_VERSION, TOKEN_VERSION):
        policy = params["space_policy"]
        seen = actual in policy["training_spaces"].values()
        accepted = (dataset in policy["accepted_datasets"] and policy["rule"] == SPACE_RULE
                    and len(space.corpus_mean) == policy["dimension"]
                    and policy["grouping_algorithm"] == grouping_algorithm())
        rule = policy["rule"]
    else:
        trained = params.get("group_space")
        seen = trained is not None and actual == digest(trained)
        accepted, rule = trained is None or seen, "legacy-exact-space"
    return {"group_space_sha256": actual, "seen_in_training": seen,
            "accepted": accepted, "rule": rule}


class SplitCache:
    """Text CLS and reduced token/gap features, exclusively under cache/split.

    Feature keys include the full group space, model, encoding, limit and feature
    source hash. Caching reduced contextual features avoids multi-GB token arrays.
    Each completed block is committed so interrupted scans reuse their work.
    """

    def __init__(self, embedder, root):
        self.embedder = embedder
        self.model_name, self.encoding_scheme = embedder.model_name, embedder.encoding_scheme
        root.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(root / "encodings.sqlite", timeout=60)
        for table in ("vectors", "features"):
            self.db.execute(f"CREATE TABLE IF NOT EXISTS {table} (key TEXT PRIMARY KEY, value BLOB NOT NULL)")
        self.stats = Counter()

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
                self.stats["cls_hits"] += 1
        if missing:
            # Encode outside the SQLite write transaction; single_text_v1 still
            # uses one forward pass per text, even when several are requested.
            vectors = np.asarray(self.embedder.encode(list(missing.values())), dtype=np.float32)
            if vectors.shape != (len(missing), self.embedder.dim) or not np.isfinite(vectors).all():
                raise ValueError("Invalid split encoder vector")
            for key, vector in zip(missing, vectors, strict=True):
                found[key] = vector
                self.db.execute("INSERT OR IGNORE INTO vectors VALUES (?, ?)", (key, vector.tobytes()))
            self.db.commit()
            self.stats["new_cls_texts"] += len(missing)
        rows = np.asarray([found[key] for key in keys], dtype=np.float32).reshape(len(texts), self.embedder.dim)
        if not np.isfinite(rows).all():
            raise ValueError("Invalid split cache vector")
        return rows

    def features(self, text, space, limit, identity, version="9bc_v2", boundary=None, *, projection_sha256=None):
        key = digest([identity, version, text])
        if version == POOLED_VERSION:
            if projection_sha256 is None:
                raise ValueError("Pooled cache requires the run's space/model digest")
            key = digest([key, projection_sha256])
        row = self.db.execute("SELECT value FROM features WHERE key=?", (key,)).fetchone()
        if row is not None:
            self.stats["feature_hits"] += 1
            with np.load(io.BytesIO(row[0]), allow_pickle=False) as data:
                return features_from_arrays(data)
        if version == POOLED_VERSION:
            memo = TextMemo(self.embedder)
            result = pooled_gap_features(text, memo, space, token_states(text, self.embedder), limit)
            result = project_features(result, boundary)
            self.stats["new_cls_texts"] += memo.calls
        else:
            extractor = strong_gap_features if version == STRONG_VERSION else gap_features
            result = extractor(text, self, space, token_states(text, self.embedder), limit)
        stream = io.BytesIO()
        np.savez_compressed(stream, **feature_arrays(result))
        self.db.execute("INSERT OR IGNORE INTO features VALUES (?, ?)", (key, stream.getvalue()))
        self.db.commit()
        self.stats["token_forward_passes"] += 1
        return result

    def close(self):
        self.db.close()


def snapshot_pass1(directory):
    hashes = {}
    for name in PROVENANCE:
        source, target = directory / name, directory / "pass1" / name
        if source.exists():
            payload = source.read_bytes()
            write_bytes_atomic(target, lambda stream, payload=payload: stream.write(payload))
            hashes[name] = hashlib.sha256(payload).hexdigest()
        else:
            target.unlink(missing_ok=True)
    write_json_atomic(directory / "pass1" / "manifest.json", hashes)
    return hashes


def prepare_pass1(directory, settings):
    """Explicit upstream restart: remove learned cuts before embedding pass 1.

    Ingest preserves existing blocks, so leaving split IDs here would let a second
    full run split already-split spans. Standalone split reruns instead replay.
    """
    manifest = directory / "split_manifest.json"
    if manifest.exists():
        records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
        for record in records:
            record.blocks = segment(record, settings)
        write_jsonl_atomic(directory / "records.jsonl", records)
        manifest.unlink()
    (directory / "split_stats.json").unlink(missing_ok=True)
    # A superseded generation's snapshot must never sit beside fresh outputs.
    shutil.rmtree(directory / "pass1", ignore_errors=True)


def no_split(directory, reason):
    log_fallback(logger, "split", reason + "; single-pass")
    stats = {"enabled": False, "records_cut": 0, "cuts": 0, "cut_share": 0.0,
             "fallbacks": drain_fallbacks()}
    write_json_atomic(directory / "split_stats.json", stats)
    return stats


def load_group_inputs(directory):
    """Shared training/production loader: stored span-verified grouping, never regroup."""
    directory = Path(directory)
    groups = read_jsonl(directory / "groups.jsonl", ThemeGroup)
    stats = json.loads((directory / "group_stats.json").read_text(encoding="utf-8"))
    if stats.get("algorithm") != grouping_algorithm():
        raise ValueError("pass-1 grouping algorithm/version/parameters mismatch; rerun group")
    if not (directory / "labels.jsonl").exists() or stats["inputs"] != group_inputs(directory):
        raise ValueError("pass-1 groups/labels mismatch")
    themes = read_jsonl(directory / "themes.jsonl", Theme)
    roots = {t.theme_id for t in themes if t.parent_theme_id is None}
    members = [tid for group in groups for tid in group.theme_ids]
    if set(members) != roots or len(set(members)) != len(members):
        raise ValueError("pass-1 groups must partition top-level themes")
    matrix = np.load(directory / "block_embeddings.npy", allow_pickle=False)
    ids = (directory / "block_ids.txt").read_text(encoding="utf-8").splitlines()
    return groups, themes, matrix, ids, build_group_space(groups, themes, ids, matrix)


def feature_source_hashes():
    """Include encoder and stage code; a deployment-pin edit does not change features."""
    module = Path(__file__)
    stage = module.read_text(encoding="utf-8").replace(PARAMS_SHA256, "DEPLOYMENT_PIN")
    return {"split.py": file_hash(module.with_name("split.py")),
            "split_token.py": file_hash(module.with_name("split_token.py")),
            "split_token_train.py": file_hash(module.with_name("split_token_train.py")),
            "embed/model.py": file_hash(module.parents[1] / "embed/model.py"),
            "split_stage.py": digest(stage)}


def run_stage(dataset, settings, *, params_path=None, params_sha256=None, directory=None, embedder=None):
    directory = Path(directory) if directory is not None else processed_dir(dataset)
    source = Path(params_path) if params_path is not None else cache_dir("splitter") / "params.json"
    try:
        params, pin = load_params(params_path, params_sha256)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        return no_split(directory, f"params unavailable or mismatched ({type(exc).__name__}: {exc})")
    manifest_path = directory / "split_manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("status") != "complete":
            raise ValueError("Interrupted split publication; restart from ingest or embed")
        if (manifest["params_sha256"] == pin
                and manifest["records_sha256"] == file_hash(directory / "records.jsonl")):
            return json.loads((directory / "split_stats.json").read_text(encoding="utf-8"))
        raise ValueError("Split inputs changed after cutting; restart from ingest or embed")
    try:
        stats = json.loads((directory / "embed_stats.json").read_text(encoding="utf-8"))
        if (stats["model_used"] != params["identity"]["model_name"]
                or stats.get("encoding_scheme", ENCODING_SCHEME) != params["identity"]["encoding_scheme"]):
            raise ValueError("params embedding model/encoding mismatch")
        _, _, matrix, ids, space = load_group_inputs(directory)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        logger.warning("Split inputs unusable: %s", exc)
        return no_split(directory, f"groups or params incompatible ({type(exc).__name__})")
    if stats.get("embedding_sha256") is not None and stats["embedding_sha256"] != embedding_sha256(matrix, ids):
        raise ValueError("embedding_sha256 mismatch: split inputs")
    input_pins = {name: file_hash(directory / name) for name in PROVENANCE if (directory / name).exists()}
    records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    if ids != [b.block_id for r in records for b in r.blocks]:
        raise ValueError("Split records and embedding rows are not aligned")
    ratings_path = directory / "ratings.json"
    ratings = json.loads(ratings_path.read_text(encoding="utf-8")) if ratings_path.exists() else {}
    _, rating_stats = rating_values(records, ratings, params)
    embedder = embedder or Embedder(model_name=stats["model_used"], fallback=None)
    if (embedder.model_name != stats["model_used"] or embedder.encoding_scheme != ENCODING_SCHEME
            or embedder.dim != matrix.shape[1]):
        raise ValueError("Split encoder differs from pass 1")
    payload = space_payload(space)
    space_check = check_group_space(params, space, dataset)
    logger.info("Split group space: %s", space_check)
    if not space_check["accepted"]:
        # Gain features and the margin m are calibrated on the training groups.
        result = no_split(directory, "params trained on a different group space; retrain on this pass 1")
        result["group_space"] = space_check
        write_json_atomic(directory / "split_stats.json", result)
        return result
    identity = [stats["model_used"], ENCODING_SCHEME, params["candidate_limit"],
                payload, feature_source_hashes()]
    options = {}
    if params["features"]["version"] == POOLED_VERSION:
        identity = digest(identity)
        options = {"boundary": params["boundary"],
                   "projection_sha256": digest([params["candidate_limit"], payload, params["boundary"]])}
    cutter = cut_offsets
    if params["features"]["version"] == TOKEN_VERSION:
        from unwrapathon.ingest.split_token import (
            TokenCache,
            inference_identity,
            load_predictor,
            token_cuts,
        )
        cache = TokenCache(load_predictor(source, params["boundary"]), cache_dir("split"), inference_identity(pin))
        cutter = token_cuts
    else:
        cache = SplitCache(embedder, cache_dir("split"))
    cuts_by_record, split_blocks, excluded = {}, {}, 0
    try:
        for i, record in enumerate(records):
            if not is_countable(record):
                continue
            blocks, count = [], 0
            for block in record.blocks:
                if record.content[block.char_start:block.char_end] != block.text:
                    raise ValueError("Split block offsets do not round-trip")
                features = cache.features(block.text, space, params["candidate_limit"], identity,
                                          params["features"]["version"], **options)
                excluded += features.excluded
                cuts = cutter(block.text, features, params["boundary"], params["m"])
                count += len(cuts)
                for part in cut_parts(block.text, cuts):
                    start, end = block.char_start + part["char_start"], block.char_start + part["char_end"]
                    # Like segment(): omit boundary whitespace, allowing raw-span mapping
                    # through ingestion normalisation without changing the verifier.
                    while start < end and record.content[start].isspace():
                        start += 1
                    while end > start and record.content[end - 1].isspace():
                        end -= 1
                    ordinal = len(blocks)
                    new = Block(block_id=f"{record.record_id}:{ordinal}", record_id=record.record_id,
                                ordinal=ordinal, char_start=start, char_end=end, text=record.content[start:end])
                    blocks.append(new)
                    if cuts:
                        split_blocks[new.block_id] = {"record_id": record.record_id,
                                                     "char_start": start, "char_end": end,
                                                     "text_sha256": hashlib.sha256(new.text.encode()).hexdigest()}
            if count:
                record.blocks = blocks
            cuts_by_record[record.record_id] = count
            if (i + 1) % 1000 == 0:
                logger.info("Split scan %d/%d records", i + 1, len(records))
        cache_stats = dict(cache.stats)
    finally:
        cache.close()
    if input_pins != {name: file_hash(directory / name) for name in PROVENANCE if (directory / name).exists()}:
        raise ValueError("Pass-1 inputs changed during split scan")
    provenance = snapshot_pass1(directory)
    payload = source.read_bytes()
    if hashlib.sha256(payload).hexdigest() != pin:
        raise ValueError("Split params changed during scan")
    if params["features"]["version"] == TOKEN_VERSION:
        from unwrapathon.ingest.split_token import weight_path
        weights = weight_path(source, params["boundary"]).read_bytes()
        if hashlib.sha256(weights).hexdigest() != params["boundary"]["weights_sha256"]:
            raise ValueError("Token weights changed during scan")
        target = weight_path(directory / "pass1" / "split_params.json", params["boundary"])
        write_bytes_atomic(target, lambda stream: stream.write(weights))
    write_bytes_atomic(directory / "pass1" / "split_params.json", lambda stream: stream.write(payload))
    # Fence an interrupted multi-file publication before records are overwritten.
    write_json_atomic(manifest_path, {"status": "pending", "params_sha256": pin})
    write_jsonl_atomic(directory / "records.jsonl", records)
    manifest = {"status": "complete", "params_sha256": pin, "records_sha256": file_hash(directory / "records.jsonl"),
                "split_blocks": split_blocks, "pass1": provenance}
    stats = {"enabled": True, "params_sha256": pin,
             "membership_snapshot": params.get("membership_snapshot"), "group_space_sha256": space_check["group_space_sha256"],
             "countable_records": len(cuts_by_record), "records_cut": sum(n > 0 for n in cuts_by_record.values()),
             "cuts": sum(cuts_by_record.values()),
             "cuts_per_record": {str(k): v for k, v in sorted(Counter(cuts_by_record.values()).items())},
             "cut_share": sum(n > 0 for n in cuts_by_record.values()) / len(cuts_by_record) if cuts_by_record else 0.0,
             "cuts_by_record": cuts_by_record, "excluded_token_candidates": excluded,
             "ratings": rating_stats, "cache": cache_stats, "fallbacks": drain_fallbacks(),
             "group_space": space_check}
    write_json_atomic(directory / "split_stats.json", stats)
    write_json_atomic(manifest_path, manifest)
    return stats
