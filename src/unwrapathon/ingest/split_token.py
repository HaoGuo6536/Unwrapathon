"""Change 19: offline, fully fine-tuned word-gap transformer, separate from legacy students."""

import hashlib
import io
import json
import random
import sqlite3
from bisect import bisect_left, bisect_right
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter, process_time

import numpy as np

from unwrapathon.ingest.split import GapFeatures, select_offsets, word_spans

TOKEN_VERSION = "19_token_v1"
ENCODER = "sentence-transformers/all-MiniLM-L6-v2"
RECIPE = {"encoder": ENCODER, "max_length": 128, "overlap": 32, "epochs": 8,
          "learning_rate": 3e-5, "batch_size": 8, "seed": 42, "threads": 4,
          "pos_weight": 3., "dropout": .1, "weight_decay": .01, "clip_norm": 1.}
FEATURES = {"version": TOKEN_VERSION, "candidate": "all represented word gaps; overlapping token windows",
            "target": "next-span start +/-1 word; one-to-one scoring",
            "selection": "4 source-stratified inner OOF folds; maximum F1 at random-single FSR <= .035",
            "cut": "p >= threshold; qualify then suppress within 2 words; earlier-offset ties",
            "probability": "float64 sigmoid of float32 logits; float64 storage and comparison",
            "thresholds": "i/100 i=5..100; i/1000 i=981..999; 1-m*10**(-k) m=5,2,1 k=3..7; no-cut nextafter(1,+inf)",
            "registration": "docs/records/2026-10-21-eval-e8-v3.md"}


def configure(recipe):
    import torch

    random.seed(recipe["seed"])
    np.random.seed(recipe["seed"])
    torch.manual_seed(recipe["seed"])
    torch.set_num_threads(recipe["threads"])
    torch.use_deterministic_algorithms(True)


@contextmanager
def inference_state(recipe):
    """Use registered CPU settings without changing the caller's torch state."""
    import torch

    threads = torch.get_num_threads()
    deterministic = torch.are_deterministic_algorithms_enabled()
    warn_only = torch.is_deterministic_algorithms_warn_only_enabled()
    rng = torch.get_rng_state()
    try:
        torch.set_num_threads(recipe["threads"])
        torch.use_deterministic_algorithms(True)
        yield
    finally:
        torch.set_rng_state(rng)
        torch.use_deterministic_algorithms(deterministic, warn_only=warn_only)
        torch.set_num_threads(threads)


def tokenizer_for(recipe):
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(recipe["encoder"], local_files_only=True)


def tokenizer_hash(tokenizer):
    values = json.loads(tokenizer.backend_tokenizer.to_str())
    # These are per-call backend state, not the vocabulary/normalizer/postprocessor.
    values.pop("truncation", None)
    values.pop("padding", None)
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def encoder_hash():
    from transformers.utils.hub import cached_file

    for name in ("model.safetensors", "pytorch_model.bin"):
        path = cached_file(ENCODER, name, local_files_only=True, _raise_exceptions_for_missing_entries=False)
        if path is not None:
            with Path(path).open("rb") as stream:
                return hashlib.file_digest(stream, "sha256").hexdigest()
    raise ValueError("Registered initial encoder weights are not cached")


def gap_labels(content, gaps, boundaries):
    indices = {start: i for i, (start, _) in enumerate(word_spans(content))}
    return np.asarray([any(abs(indices[q] - indices[b]) <= 1 for b in boundaries)
                       for q in gaps], dtype=np.float32)


@dataclass
class Window:
    ids: list[int]
    gaps: list[int]
    left: list[int]
    right: list[int]


def windows(content, tokenizer, recipe):
    """Each represented gap belongs to exactly one maximum-context window; never truncate."""
    encoded = tokenizer(content, add_special_tokens=False, return_offsets_mapping=True, truncation=False)
    ids, offsets = encoded["input_ids"], encoded["offset_mapping"]
    capacity = recipe["max_length"] - 2
    overlap = recipe["overlap"]
    if not 2 <= capacity or not 1 <= overlap < capacity:
        raise ValueError("Invalid token window/overlap")
    ranges = []
    start = 0
    while start < len(ids):
        end = min(start + capacity, len(ids))
        ranges.append((start, end))
        if end == len(ids):
            break
        start = end - overlap
    output = [Window([tokenizer.cls_token_id, *ids[a:b], tokenizer.sep_token_id], [], [], [])
              for a, b in ranges]
    excluded = 0
    words = word_spans(content)
    represented = [i for i, (a, b) in enumerate(offsets) if a < b]
    starts = [offsets[i][0] for i in represented]
    ends = [offsets[i][1] for i in represented]
    range_starts, range_ends = [a for a, _ in ranges], [b for _, b in ranges]
    for gap, word_end in words[1:]:
        left = bisect_right(ends, gap) - 1
        right = bisect_left(starts, gap)
        choices = []
        if left >= 0 and right < len(starts) and starts[right] < word_end:
            l, r = represented[left], represented[right]
            if l < r:
                choices = [(min(l - ranges[j][0], ranges[j][1] - 1 - r), -j, j)
                           for j in range(bisect_right(range_ends, r), bisect_right(range_starts, l))]
        if not choices:
            excluded += 1
            continue
        j = max(choices)[2]
        output[j].gaps.append(gap)
        output[j].left.append(l - ranges[j][0] + 1)
        output[j].right.append(r - ranges[j][0] + 1)
    return [window for window in output if window.gaps], excluded


def make_model(recipe, *, pretrained=True, config=None):
    import torch
    from torch import nn
    from transformers import AutoConfig, AutoModel

    class GapTransformer(nn.Module):
        def __init__(self):
            super().__init__()
            if pretrained:
                self.encoder = AutoModel.from_pretrained(recipe["encoder"], local_files_only=True,
                                                        attn_implementation="eager")
            else:
                values = dict(config)
                kind = values.pop("model_type")
                cfg = AutoConfig.for_model(kind, **values)
                cfg._attn_implementation = "eager"
                self.encoder = AutoModel.from_config(cfg)
            self.dropout = nn.Dropout(recipe["dropout"])
            self.head = nn.Linear(2 * self.encoder.config.hidden_size, 1)

        def forward(self, ids, mask, row, left, right):
            hidden = self.encoder(input_ids=ids, attention_mask=mask).last_hidden_state
            pairs = torch.cat((hidden[row, left], hidden[row, right]), dim=-1)
            return self.head(self.dropout(pairs)).squeeze(-1)

    return GapTransformer().cpu()


def batch_tensors(batch, pad_id):
    import torch

    length = max(len(w.ids) for w in batch)
    ids = torch.full((len(batch), length), pad_id, dtype=torch.long)
    mask = torch.zeros_like(ids)
    row, left, right = [], [], []
    for i, window in enumerate(batch):
        ids[i, :len(window.ids)] = torch.tensor(window.ids)
        mask[i, :len(window.ids)] = 1
        row.extend([i] * len(window.gaps))
        left.extend(window.left)
        right.extend(window.right)
    return ids, mask, torch.tensor(row), torch.tensor(left), torch.tensor(right)


def weights_bytes(model):
    from safetensors.torch import save

    return save({name: value.detach().cpu().contiguous() for name, value in sorted(model.state_dict().items())})


def fit(reviews, recipe=None):
    """Fit only TRAIN reviews. All encoder layers, including embeddings, are trainable."""
    import torch

    recipe = dict(RECIPE if recipe is None else recipe)
    if not reviews or any(r["split"] != "train" for r in reviews):
        raise ValueError("Token fitting is TRAIN-only")
    configure(recipe)
    tokenizer = tokenizer_for(recipe)
    model = make_model(recipe)
    examples, targets = [], []
    for review in reviews:
        parts, _ = windows(review["content"], tokenizer, recipe)
        for part in parts:
            examples.append(part)
            targets.append(gap_labels(review["content"], part.gaps, review["boundaries"]))
    if not examples or set(np.concatenate(targets)) != {0., 1.}:
        raise ValueError("Token fitting requires positive and negative gaps")
    optimizer = torch.optim.AdamW(model.parameters(), lr=recipe["learning_rate"],
                                 betas=(.9, .999), eps=1e-8, weight_decay=recipe["weight_decay"],
                                 foreach=False, fused=False)
    criterion = torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor(recipe["pos_weight"]))
    generator = np.random.default_rng(recipe["seed"])
    wall, cpu = perf_counter(), process_time()
    losses = []
    model.train()
    for epoch in range(recipe["epochs"]):
        order = generator.permutation(len(examples))
        total, count = 0., 0
        for start in range(0, len(order), recipe["batch_size"]):
            indices = order[start:start + recipe["batch_size"]]
            batch = [examples[i] for i in indices]
            labels = torch.from_numpy(np.concatenate([targets[i] for i in indices]))
            optimizer.zero_grad(set_to_none=True)
            logits = model(*batch_tensors(batch, tokenizer.pad_token_id))
            loss = criterion(logits, labels)
            if not torch.isfinite(loss):
                raise ValueError("Nonfinite token loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), recipe["clip_norm"], error_if_nonfinite=True)
            optimizer.step()
            total += loss.item() * len(labels)
            count += len(labels)
        losses.append(total / count)
        print(f"token epoch {epoch + 1}/{recipe['epochs']}: loss={losses[-1]:.6f}", flush=True)
    model.eval()
    stats = {"losses": losses, "wall_seconds": perf_counter() - wall, "cpu_seconds": process_time() - cpu,
             "reviews": len(reviews), "windows": len(examples), "gaps": sum(map(len, targets)),
             "threads": torch.get_num_threads(), "deterministic": torch.are_deterministic_algorithms_enabled()}
    return Predictor(model, tokenizer, recipe), stats


class Predictor:
    def __init__(self, model, tokenizer, recipe):
        self.model, self.tokenizer, self.recipe = model.eval(), tokenizer, recipe

    def probabilities(self, content):
        import torch

        parts, excluded = windows(content, self.tokenizer, self.recipe)
        gaps, probability = [], []
        # One window per forward makes inference independent of batch companions.
        with inference_state(self.recipe), torch.inference_mode():
            for part in parts:
                logits = self.model(*batch_tensors([part], self.tokenizer.pad_token_id))
                gaps.extend(part.gaps)
                probability.extend(torch.sigmoid(logits.to(torch.float64)).cpu().numpy().tolist())
        order = np.argsort(gaps)
        return (np.asarray(gaps, dtype=int)[order], np.asarray(probability, dtype=np.float64)[order], excluded)


def probability_features(gaps, probability, excluded=0):
    n = len(gaps)
    return GapFeatures(np.asarray(gaps, dtype=int), np.zeros(n), np.asarray(probability, dtype=np.float64),
                       np.empty((n, 0)), excluded)


def token_cuts(content, features, boundary, margin=0):
    if boundary["threshold"] > 1:
        return []  # Explicit no-cut sentinel, including any rounded probability of 1.
    return select_offsets(content, features, features.similarities, margin, threshold=boundary["threshold"])


def artifact_boundary(predictor, path, threshold):
    payload = weights_bytes(predictor.model)
    with Path(path).open("xb") as stream:
        stream.write(payload)
    return {"kind": TOKEN_VERSION, "recipe": predictor.recipe, "threshold": threshold,
            "config": predictor.model.encoder.config.to_dict(), "weights_file": Path(path).name,
            "weights_sha256": hashlib.sha256(payload).hexdigest(),
            "tokenizer_sha256": tokenizer_hash(predictor.tokenizer)}


def weight_path(params_path, boundary):
    name = boundary["weights_file"]
    if not isinstance(name, str) or Path(name).name != name or "/" in name or "\\" in name or not name.endswith(".safetensors"):
        raise ValueError("Token weights must be a sibling safetensors file")
    return Path(params_path).parent / name


def validate_weights(params_path, boundary):
    """Check pins and safetensors metadata without allocating a transformer."""
    from safetensors import safe_open
    from transformers import AutoConfig

    # Compare before constructing a model: config controls tensor sizes and execution.
    expected = AutoConfig.from_pretrained(ENCODER, local_files_only=True).to_dict() | {"dtype": "float32"}
    if json.dumps(boundary["config"], sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("Token encoder configuration mismatch")
    path = weight_path(params_path, boundary)
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != boundary["weights_sha256"]:
            raise ValueError("Token weights SHA-256 mismatch")
    tokenizer = tokenizer_for(boundary["recipe"])
    if tokenizer_hash(tokenizer) != boundary["tokenizer_sha256"]:
        raise ValueError("Token tokenizer SHA-256 mismatch")
    h, intermediate = expected["hidden_size"], expected["intermediate_size"]
    shapes = {"head.weight": [1, 2 * h], "head.bias": [1]}
    for name, size in (("word", expected["vocab_size"]), ("position", expected["max_position_embeddings"]),
                       ("token_type", expected["type_vocab_size"])):
        shapes[f"encoder.embeddings.{name}_embeddings.weight"] = [size, h]
    layers = {"embeddings.LayerNorm": (h,), "pooler.dense": (h, h)}
    for i in range(expected["num_hidden_layers"]):
        prefix = f"encoder.layer.{i}."
        layers.update({prefix + name: shape for name, shape in {
            **{f"attention.self.{name}": (h, h) for name in ("query", "key", "value")},
            "attention.output.dense": (h, h), "attention.output.LayerNorm": (h,),
            "intermediate.dense": (intermediate, h), "output.dense": (h, intermediate),
            "output.LayerNorm": (h,),
        }.items()})
    for name, shape in layers.items():
        shapes[f"encoder.{name}.weight"] = list(shape)
        shapes[f"encoder.{name}.bias"] = [shape[0]]
    with safe_open(path, framework="np") as state:
        if set(state.keys()) != set(shapes) or any(
                state.get_slice(name).get_shape() != shape or state.get_slice(name).get_dtype() != "F32"
                for name, shape in shapes.items()):
            raise ValueError("Token weight keys/shapes/dtypes mismatch")
    return tokenizer


def load_predictor(params_path, boundary):
    from safetensors.torch import load

    tokenizer = validate_weights(params_path, boundary)
    payload = weight_path(params_path, boundary).read_bytes()
    if hashlib.sha256(payload).hexdigest() != boundary["weights_sha256"]:
        raise ValueError("Token weights SHA-256 mismatch")
    with inference_state(boundary["recipe"]):
        model = make_model(boundary["recipe"], pretrained=False, config=boundary["config"])
        state = load(payload)
        if any(not value.isfinite().all() for value in state.values()):
            raise ValueError("Nonfinite token weights")
        try:
            model.load_state_dict(state, strict=True)
        except RuntimeError as exc:
            raise ValueError("Token weight keys/shapes mismatch") from exc
    return Predictor(model, tokenizer, boundary["recipe"])


def library_versions():
    import torch
    import transformers

    return {"torch_version": torch.__version__, "transformers_version": transformers.__version__}


def inference_identity(pin):
    from unwrapathon.ingest.split_stage import feature_source_hashes

    return [pin, {k: v for k, v in feature_source_hashes().items() if k != "split_token_train.py"}]


def validate_params(params, path):
    """Separate strict schema; never interpret an old artifact as token weights."""
    from unwrapathon.ingest.split import predict_polarity
    from unwrapathon.ingest.split_stage import POOL_LIMIT, validate_v2_params

    boundary = params["boundary"]
    expected = {"kind", "recipe", "threshold", "config", "weights_file", "weights_sha256", "tokenizer_sha256"}
    if (set(boundary) != expected or boundary["kind"] != TOKEN_VERSION
            or params["features"] != FEATURES
            or json.dumps(boundary["recipe"], sort_keys=True) != json.dumps(RECIPE, sort_keys=True)
            or params["candidate_limit"] is not None or params["m"] != 0
            or params["promoted"] is not True
            or type(boundary["threshold"]) not in (float, int)
            or not 0 <= boundary["threshold"] <= np.nextafter(1., np.inf)):
        raise ValueError("Invalid or unpromoted token params")
    for key in ("weights_sha256", "tokenizer_sha256"):
        value = boundary[key]
        if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("Invalid token hash")
    polarity = params["polarity"]
    dim = len(polarity["mean"]) - 1
    # Reuse only v2's transfer/rating checks; v3's all-gap limit was checked above.
    validate_v2_params(params | {"candidate_limit": POOL_LIMIT}, dim)
    cv = params["promotion_cv"]
    counts = cv["boundary"]
    if (any(type(counts[k]) is not int or counts[k] < 0 for k in ("tp", "fp", "fn"))
            or counts["tp"] <= 0 or 2 * counts["tp"] / (2 * counts["tp"] + counts["fp"] + counts["fn"]) < .7
            or type(cv["single_reviews"]) is not int or cv["single_reviews"] <= 0
            or type(cv["false_splits"]) is not int or not 0 <= cv["false_splits"] / cv["single_reviews"] <= .05):
        raise ValueError("Token promotion CV gates failed")
    if (any(not np.isfinite(polarity[key]).all() for key in ("mean", "scale", "weights", "intercept"))
            or np.any(np.asarray(polarity["scale"]) <= 0) or not 1 <= polarity["mean"][-1] <= 5):
        raise ValueError("Invalid token polarity student")
    predict_polarity(np.zeros((1, dim)), np.array([3.]), polarity)
    if any(params["identity"].get(key) != value for key, value in library_versions().items()):
        raise ValueError("Token library version mismatch")
    validate_weights(path, boundary)


class TokenCache:
    """Float64 probabilities, keyed by weights, inference code and library versions."""
    def __init__(self, predictor, root, identity):
        root.mkdir(parents=True, exist_ok=True)
        self.predictor, self.identity, self.stats = predictor, [identity, library_versions()], Counter()
        self.db = sqlite3.connect(root / "token_predictions.sqlite", timeout=60)
        self.db.execute("CREATE TABLE IF NOT EXISTS features (key TEXT PRIMARY KEY, value BLOB NOT NULL)")

    def features(self, text, *args, **kwargs):
        key = hashlib.sha256(json.dumps([self.identity, text], sort_keys=True).encode()).hexdigest()
        row = self.db.execute("SELECT value FROM features WHERE key=?", (key,)).fetchone()
        if row is not None:
            self.stats["feature_hits"] += 1
            with np.load(io.BytesIO(row[0]), allow_pickle=False) as data:
                return probability_features(data["gaps"], data["probability"], int(data["excluded"]))
        gaps, probability, excluded = self.predictor.probabilities(text)
        stream = io.BytesIO()
        np.savez_compressed(stream, gaps=gaps, probability=probability, excluded=excluded)
        self.db.execute("INSERT OR IGNORE INTO features VALUES (?, ?)", (key, stream.getvalue()))
        self.db.commit()
        self.stats["new_texts"] += 1
        return probability_features(gaps, probability, excluded)

    def close(self):
        self.db.close()
