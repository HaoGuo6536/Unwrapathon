"""Detector 9a plumbing; these stubs do not claim learned-splitter E8 performance."""

import ast
from pathlib import Path

import numpy as np
import pytest

from unwrapathon.contracts import Theme
from unwrapathon.ingest.split import (
    MARGIN,
    GroupSpace,
    build_group_space,
    candidate_gaps,
    detect_review,
    word_spans,
)
from unwrapathon.themes.groups import ThemeGroup


class TopicEncoder:
    """Planted orthogonal semantic axes, without a network/model dependency."""

    def __init__(self):
        self.calls = []

    def encode(self, texts):
        self.calls.extend(texts)
        vectors = []
        for text in texts:
            tokens = [token.strip(".,!?").lower() for token in text.split()]
            first = sum(token in {"songs", "melodies", "music", "sound", "listening",
                                  "beautiful", "sounds", "wonderful"} for token in tokens)
            second = sum(token in {"crashes", "freezes", "broken", "bug", "restart"} for token in tokens)
            vectors.append([first or int(not second), second])
        return np.asarray(vectors, dtype=float)


@pytest.fixture
def space():
    return GroupSpace(np.zeros(2), np.eye(2), ("music", "crash"))


@pytest.mark.parametrize("separator", [". ", " "])
@pytest.mark.parametrize("left,right", [
    ("songs melodies music", "crashes freezes broken"),
    ("the music and sound are beautiful", "the crashes and freezes require restart"),
    ("listening to music sounds wonderful", "a broken restart causes crashes"),
])
def test_synthetic_joins_near_true_boundary(space, separator, left, right):
    text = left + separator + right
    encoder = TopicEncoder()
    result = detect_review(text, encoder, space)
    true_join = len(left + separator)
    boundaries = [start for start, _ in word_spans(text)]
    assert result.flagged and result.gain >= MARGIN
    assert abs(boundaries.index(result.best_gap) - boundaries.index(true_join)) <= 1
    assert result.group_pair == ("music", "crash")
    assert text[:result.best_gap] + text[result.best_gap:] == text
    assert len(encoder.calls) == 1 + 2 * result.candidate_count
    assert encoder.calls[0] == text
    assert detect_review(text, TopicEncoder(), space) == result


@pytest.mark.parametrize("text", [
    "songs melodies music. sound music listening",
    "crashes freezes broken. crashes require restart",
    "the music and sound are beautiful",
    "thank you to the devs for the help. app is working once again",
])
def test_same_topic_single_sentence_and_named_no_cut(space, text):
    result = detect_review(text, TopicEncoder(), space)
    assert result.gain < MARGIN and not result.flagged


def test_candidates_are_word_boundaries_with_fixed_prior():
    text = "one two three four five six seven eight nine ten eleven twelve. next"
    candidates = candidate_gaps(text)
    assert len(candidates) == 8
    assert candidates[0] == text.index("next")
    assert all(text[q - 1].isspace() and not text[q].isspace() for q in candidates)
    assert candidate_gaps(text) == candidates
    assert word_spans("  a\t b\ncc  ") == [(2, 3), (5, 6), (7, 9)]


def test_no_gap_returns_explicit_unscored(space):
    result = detect_review("single", TopicEncoder(), space)
    assert result.best_gap is None and result.gain is None and not result.flagged


def test_different_groups_are_mandatory_even_if_one_group_wins_both(space):
    result = detect_review("music music music music", TopicEncoder(), space)
    assert result.gain == pytest.approx(-.5)
    assert result.group_pair[0] != result.group_pair[1]


def test_union_mean_centers_once_and_deduplicates_blocks():
    themes = [Theme(theme_id="a", member_block_ids=["a", "b"], member_record_ids=[]),
              Theme(theme_id="b", member_block_ids=["b"], member_record_ids=[]),
              Theme(theme_id="c", member_block_ids=["c"], member_record_ids=[])]
    groups = [ThemeGroup(group_id="ab", theme_ids=["a", "b"]),
              ThemeGroup(group_id="c", theme_ids=["c"])]
    matrix = np.array([[3., 0], [0, 2], [-4, 0], [0, -5]])
    result = build_group_space(groups, themes, ["a", "b", "c", "noise"], matrix)
    np.testing.assert_allclose(result.corpus_mean, [0, 0])
    np.testing.assert_allclose(result.vectors, [[1 / np.sqrt(2), 1 / np.sqrt(2)], [-1, 0]])
    again = build_group_space(groups[::-1], themes[::-1], ["a", "b", "c", "noise"], matrix)
    np.testing.assert_array_equal(again.vectors, result.vectors)
    with pytest.raises(ValueError):
        build_group_space(groups[:1], themes, ["a", "b", "c", "noise"], matrix)
    with pytest.raises(ValueError):
        build_group_space(groups, themes, ["a", "a", "c", "noise"], matrix)


def test_gain_matches_explicit_pair_objective(space):
    encoder = TopicEncoder()
    text = "songs music crashes freezes"
    result = detect_review(text, encoder, space)
    assert result.gain == pytest.approx(1 - 1 / np.sqrt(2))
    assert result.best_gap == text.index("crashes")


def test_detector_has_no_word_list_operations():
    path = Path(__file__).resolve().parents[1] / "src/unwrapathon/ingest/split.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            assert not (isinstance(node, ast.ImportFrom) and node.module == "re")
            assert all(alias.name != "re" for alias in node.names)
        if isinstance(node, ast.Compare) and any(isinstance(op, (ast.In, ast.Eq)) for op in node.ops):
            assert not any(isinstance(part, ast.Constant) and isinstance(part.value, str)
                           for part in [node.left, *node.comparators])
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in {"split", "startswith", "find", "replace"}):
            assert not any(isinstance(arg, ast.Constant) and isinstance(arg.value, str)
                           for arg in node.args)
