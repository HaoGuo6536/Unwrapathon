"""PLAN-012 detector 9a only: independent half encodings, not a learned cut.

Formula and candidate prior: docs/records/2026-10-21-teacher-set.md.
Offsets index content, not content_raw. There are deliberately no word lists.
"""

from dataclasses import dataclass
from unicodedata import category

import numpy as np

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
