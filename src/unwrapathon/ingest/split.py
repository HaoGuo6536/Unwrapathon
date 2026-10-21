"""PLAN-012 detector 9a and learned boundary/polarity students.

Formula and candidate prior: docs/records/2026-10-21-teacher-set.md.
Offsets index content, not content_raw. There are deliberately no word lists.
"""

from dataclasses import dataclass
from itertools import pairwise
from unicodedata import category

import numpy as np

from unwrapathon.ingest.normalise import normalise
from unwrapathon.themes.groups import union_theme

MARGIN = 0.15
TOP_GAPS = 8
PUNCTUATION_CATEGORY = "P"
DETECTOR_VERSION = "9a_punctuation_balance_v1"


def word_spans(content: str) -> list[tuple[int, int]]:
    spans, start = [], None
    for index, char in enumerate(content):
        if char.isspace():
            if start is not None:
                spans.append((start, index))
                start = None
        elif start is None:
            start = index
    if start is not None:
        spans.append((start, len(content)))
    return spans


def candidate_gaps(content: str) -> list[int]:
    """Top eight word starts by punctuation prior + word-count balance."""
    words = word_spans(content)
    ranked = []
    for k in range(1, len(words)):
        punctuation = category(content[words[k - 1][1] - 1])[0] == PUNCTUATION_CATEGORY
        score = int(punctuation) + min(k, len(words) - k) / len(words)
        ranked.append((-score, words[k][0]))
    return [offset for _, offset in sorted(ranked)[:TOP_GAPS]]


def _unit(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=-1, keepdims=True)
    return np.divide(vectors, norms, out=np.zeros_like(vectors), where=norms > 1e-12)


@dataclass(frozen=True)
class GroupSpace:
    corpus_mean: np.ndarray
    vectors: np.ndarray
    group_ids: tuple[str, ...]

    def __post_init__(self):
        if (self.vectors.ndim != 2 or len(self.vectors) < 2
                or self.corpus_mean.shape != (self.vectors.shape[1],)
                or len(self.group_ids) != len(self.vectors)
                or len(set(self.group_ids)) != len(self.group_ids)
                or not np.isfinite(self.vectors).all()
                or not np.isfinite(self.corpus_mean).all()
                or not np.allclose(np.linalg.norm(self.vectors, axis=1), 1)):
            raise ValueError("At least two distinct, finite unit group directions are required")


def build_group_space(groups, themes, block_ids, embeddings) -> GroupSpace:
    """Unit(mean(unit union member blocks) - mean(unit ALL corpus blocks))."""
    matrix = np.asarray(embeddings, dtype=np.float64)
    if (matrix.ndim != 2 or not len(matrix) or not matrix.shape[1]
            or len(block_ids) != len(matrix) or len(set(block_ids)) != len(block_ids)
            or not np.isfinite(matrix).all() or np.any(np.linalg.norm(matrix, axis=1) <= 1e-12)):
        raise ValueError("Block vectors must be finite, nonzero, unique and row-aligned")
    unit = _unit(matrix)
    mean = unit.mean(axis=0)
    index = {bid: i for i, bid in enumerate(block_ids)}
    by_id = {theme.theme_id: theme for theme in themes}
    vectors, ids = [], []
    for group in sorted(groups, key=lambda group: group.group_id):
        members = union_theme(group, by_id).member_block_ids
        if not members:
            continue
        center = unit[[index[bid] for bid in members]].mean(axis=0) - mean
        if np.linalg.norm(center) > 1e-12:
            vectors.append(_unit(center))
            ids.append(group.group_id)
    return GroupSpace(mean, np.asarray(vectors), tuple(ids))


@dataclass(frozen=True)
class Detection:
    best_gap: int | None
    gain: float | None
    flagged: bool
    candidate_count: int
    group_pair: tuple[str, str] | None = None


def detect_review(content: str, embedder, space: GroupSpace) -> Detection:
    gaps = sorted(candidate_gaps(content))
    if not gaps:
        return Detection(None, None, False, 0)
    texts = [content]
    for gap in gaps:
        texts.extend((content[:gap].strip(), content[gap:].strip()))
    # Embedder's single_text_v1 performs one forward pass for each separate text.
    encoded = np.asarray(embedder.encode(texts), dtype=np.float64)
    if (encoded.shape != (len(texts), len(space.corpus_mean))
            or not np.isfinite(encoded).all()):
        raise ValueError("Encoder vectors must be finite and row-aligned")
    similarities = _unit(_unit(encoded) - space.corpus_mean) @ space.vectors.T
    whole_best = float(similarities[0].max())
    best_gain, best_gap, best_pair = -np.inf, None, None
    for i, gap in enumerate(gaps):
        pair = (similarities[1 + 2 * i, :, None] + similarities[2 + 2 * i, None, :]) / 2
        np.fill_diagonal(pair, -np.inf)  # Two DIFFERENT topic groups, even on ties.
        left, right = np.unravel_index(np.argmax(pair), pair.shape)
        gain = float(pair[left, right] - whole_best)
        if gain > best_gain:  # Ascending offset order fixes exact gain ties.
            best_gain, best_gap = gain, gap
            best_pair = (space.group_ids[left], space.group_ids[right])
    return Detection(best_gap, best_gain, best_gain >= MARGIN, len(gaps), best_pair)


def student_gaps(content: str, limit: int | None = TOP_GAPS) -> list[int]:
    """The frozen 9a prior, optionally expanded by the TRAIN-only oracle rule."""
    if limit == TOP_GAPS:
        return sorted(candidate_gaps(content))
    words = word_spans(content)
    ranked = []
    for k in range(1, len(words)):
        punctuation = category(content[words[k - 1][1] - 1])[0] == PUNCTUATION_CATEGORY
        score = int(punctuation) + min(k, len(words) - k) / len(words)
        ranked.append((-score, words[k][0]))
    return sorted(offset for _, offset in sorted(ranked)[:limit])


def teacher_boundaries(raw: str, content: str, points: list[dict]) -> tuple[list[int], int]:
    """Map next-span starts through ingestion normalisation; never snap mid-word."""
    boundaries, excluded = [], 0
    starts = {start for start, _ in word_spans(content)[1:]}
    whole_matches = normalise(raw) == content
    for previous, point in pairwise(points):
        start, end = point["char_start"], point["char_end"]
        valid = (type(start) is int and type(end) is int
                 and 0 <= previous["char_start"] < previous["char_end"] <= start < end <= len(raw)
                 and raw[start:end] == point["span"]
                 and raw[previous["char_start"]:previous["char_end"]] == previous["span"])
        if not whole_matches or not valid:
            excluded += 1
            continue
        suffix = normalise(raw[start:])
        offset = len(content) - len(suffix)
        if (offset not in starts or content[offset:] != suffix
                or normalise(content[:offset]) != normalise(raw[:start])):
            excluded += 1
            continue
        boundaries.append(offset)
    return boundaries, excluded


def boundary_counts(content: str, cuts: list[int], boundaries: list[int]) -> tuple[int, int, int]:
    """Maximum one-to-one matching on a line at word-index distance <= 1."""
    index = {start: i for i, (start, _) in enumerate(word_spans(content))}
    predicted, truth = sorted(index[q] for q in cuts), sorted(index[q] for q in boundaries)
    i, j, hits = 0, 0, 0
    while i < len(predicted) and j < len(truth):
        if predicted[i] < truth[j] - 1:
            i += 1
        elif truth[j] < predicted[i] - 1:
            j += 1
        else:
            hits += 1
            i, j = i + 1, j + 1
    return hits, len(predicted) - hits, len(truth) - hits


@dataclass(frozen=True)
class TokenStates:
    offsets: np.ndarray
    vectors: np.ndarray


def token_states(content: str, embedder) -> TokenStates:
    """Canonical single-text contextual states; no direct Torch dependency.

    Use the model's own preprocessing for offset mapping, not a second tokenizer
    configuration. encode owns eval/inference mode and executes one text only.
    """
    embedder.load()
    model = embedder._model
    features = model[0].preprocess(
        [content], processing_kwargs={"text": {"return_offsets_mapping": True}})
    offsets = features["offset_mapping"][0].detach().cpu().numpy()
    vectors = model.encode([content], batch_size=1, output_value="token_embeddings",
                           show_progress_bar=False)[0].detach().cpu().numpy()
    if (offsets.shape != (len(vectors), 2) or vectors.ndim != 2
            or not np.isfinite(vectors).all()):
        raise ValueError("Token offsets and states must be finite and aligned")
    real = offsets[:, 1] > offsets[:, 0]
    return TokenStates(offsets[real], vectors[real])


@dataclass(frozen=True)
class GapFeatures:
    gaps: np.ndarray
    gains: np.ndarray
    similarities: np.ndarray
    states: np.ndarray
    excluded: int = 0


def gap_features(content: str, embedder, space: GroupSpace, tokens: TokenStates,
                 limit: int | None = TOP_GAPS) -> GapFeatures:
    """9a's exact pair objective plus contextual features, before fitted PCA."""
    requested = student_gaps(content, limit)
    gaps, similarities, states = [], [], []
    words = dict(word_spans(content))
    for gap in requested:
        left = tokens.vectors[tokens.offsets[:, 1] <= gap]
        right_indices = np.flatnonzero(tokens.offsets[:, 0] >= gap)
        if not len(left) or not len(right_indices):
            continue
        first = right_indices[0]
        if tokens.offsets[first, 0] >= words[gap]:
            continue  # Truncated or unrepresented right-hand word.
        right = tokens.vectors[right_indices]
        gaps.append(gap)
        similarities.append(float(_unit(left.mean(axis=0)) @ _unit(right.mean(axis=0))))
        states.append(tokens.vectors[first])
    gains = []
    if gaps:
        texts = [content]
        for gap in gaps:
            texts.extend((content[:gap].strip(), content[gap:].strip()))
        encoded = np.asarray(embedder.encode(texts), dtype=np.float64)
        if (encoded.shape != (len(texts), len(space.corpus_mean))
                or not np.isfinite(encoded).all()):
            raise ValueError("Encoder vectors must be finite and row-aligned")
        scores = _unit(_unit(encoded) - space.corpus_mean) @ space.vectors.T
        for i in range(len(gaps)):
            pair = (scores[1 + 2 * i, :, None] + scores[2 + 2 * i, None, :]) / 2
            np.fill_diagonal(pair, -np.inf)
            gains.append(float(pair.max() - scores[0].max()))
    return GapFeatures(np.asarray(gaps, dtype=int), np.asarray(gains),
                       np.asarray(similarities),
                       np.asarray(states).reshape(len(gaps), tokens.vectors.shape[1]),
                       len(requested) - len(gaps))


def _fit_logistic(features, labels, balanced=False) -> dict:
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    scaler = StandardScaler().fit(features)
    classifier = LogisticRegression(C=1, class_weight="balanced" if balanced else None,
                                    solver="lbfgs", max_iter=2000, tol=1e-6, random_state=42)
    classifier.fit(scaler.transform(features), labels)
    if np.any(classifier.n_iter_ >= classifier.max_iter):
        raise ValueError("Student did not converge")
    return {"mean": scaler.mean_.tolist(), "scale": scaler.scale_.tolist(),
            "weights": classifier.coef_.tolist(), "intercept": classifier.intercept_.tolist(),
            "classes": classifier.classes_.tolist()}


def logistic_probabilities(features, params: dict) -> np.ndarray:
    from scipy.special import expit, softmax

    scaled = (np.asarray(features) - params["mean"]) / params["scale"]
    logits = scaled @ np.asarray(params["weights"]).T + params["intercept"]
    if logits.shape[1] == 1:
        positive = expit(logits[:, 0])
        return np.column_stack((1 - positive, positive))
    return softmax(logits, axis=1)


def boundary_matrix(features: GapFeatures, pca: dict) -> np.ndarray:
    projected = (features.states - pca["mean"]) @ np.asarray(pca["components"]).T
    return np.column_stack((features.gains, features.similarities, projected))


def fit_boundary(features: GapFeatures, labels: np.ndarray, *, balanced=True) -> dict:
    from sklearn.decomposition import PCA

    pca = PCA(n_components=32, svd_solver="full", whiten=False).fit(features.states)
    projection = {"mean": pca.mean_.tolist(), "components": pca.components_.tolist()}
    return {"pca": projection,
            "logistic": _fit_logistic(boundary_matrix(features, projection), labels, balanced=balanced)}


def boundary_probabilities(features: GapFeatures, params: dict) -> np.ndarray:
    return logistic_probabilities(boundary_matrix(features, params["pca"]), params["logistic"])[:, 1]


def fit_polarity(vectors: np.ndarray, ratings: np.ndarray, labels: np.ndarray) -> dict:
    return _fit_logistic(np.column_stack((vectors, ratings)), labels)


def predict_polarity(vectors: np.ndarray, ratings: np.ndarray, params: dict) -> np.ndarray:
    probabilities = logistic_probabilities(np.column_stack((vectors, ratings)), params)
    return np.asarray(params["classes"])[probabilities.argmax(axis=1)]


def select_offsets(content: str, features: GapFeatures, probability: np.ndarray,
                   margin: float, *, threshold: float = .5) -> list[int]:
    """Qualify first, then greedily suppress within two FULL word-list indices."""
    eligible = np.flatnonzero((probability >= threshold) & (features.gains >= margin))
    indices = {start: i for i, (start, _) in enumerate(word_spans(content))}
    kept = []
    for i in sorted(eligible, key=lambda i: (-probability[i], features.gaps[i])):
        gap = int(features.gaps[i])
        if all(abs(indices[gap] - indices[other]) > 2 for other in kept):
            kept.append(gap)
    return sorted(kept)


def choose_margin(single_reviews: list[tuple[str, GapFeatures, np.ndarray]], grid,
                  *, threshold: float = .5) -> tuple[float, list]:
    """Only callers with RANDOM/TRAIN single-point reviews may calibrate m."""
    if not single_reviews:
        raise ValueError("No random training single-point reviews for calibration")
    values = sorted({float(value) for value in grid})
    if not values or not np.isfinite(values).all():
        raise ValueError("Margin grid must be nonempty and finite")
    curve = []
    for margin in values:
        false = sum(bool(select_offsets(content, features, probability, margin, threshold=threshold))
                    for content, features, probability in single_reviews)
        curve.append({"m": margin, "false_splits": false, "reviews": len(single_reviews),
                      "rate": false / len(single_reviews)})
    for row in curve:
        if row["rate"] <= .05:
            return row["m"], curve
    raise ValueError("No registered margin meets the false-split bar")


def cut_offsets(content: str, features: GapFeatures, params: dict, margin: float) -> list[int]:
    probability = boundary_probabilities(features, params)
    return select_offsets(content, features, probability, margin)


def cut_parts(content: str, cuts: list[int]) -> list[dict]:
    """Lossless D2 content slices; every cut is a non-first word start."""
    starts = {start for start, _ in word_spans(content)[1:]}
    if len(set(cuts)) != len(cuts) or any(q not in starts for q in cuts):
        raise ValueError("Cuts must be distinct word boundaries into content")
    edges = [0, *sorted(cuts), len(content)]
    return [{"char_start": start, "char_end": end, "text": content[start:end]}
            for start, end in pairwise(edges)]
