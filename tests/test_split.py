"""Detector 9a plumbing; these stubs do not claim learned-splitter E8 performance."""

import ast
from pathlib import Path

import numpy as np
import pytest

from unwrapathon.contracts import Theme
from unwrapathon.ingest.normalise import normalise
from unwrapathon.ingest.split import (
    MARGIN,
    GapFeatures,
    GroupSpace,
    TokenStates,
    boundary_counts,
    boundary_probabilities,
    build_group_space,
    candidate_gaps,
    choose_margin,
    cut_offsets,
    cut_parts,
    detect_review,
    fit_boundary,
    gap_features,
    student_gaps,
    teacher_boundaries,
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


@pytest.fixture
def fitted_boundary():
    rng = np.random.default_rng(42)
    gains = np.tile([-.5, -.25, 0., .5, .75, 1.], 32)
    features = GapFeatures(np.arange(len(gains)), gains, np.zeros(len(gains)),
                           rng.normal(size=(len(gains), 32)))
    return fit_boundary(features, (gains >= .5).astype(int))


def stub_tokens(text):
    words = word_spans(text)
    vectors = TopicEncoder().encode([text[a:b] for a, b in words])
    return TokenStates(np.asarray(words), np.pad(vectors, ((0, 0), (0, 30))))


@pytest.mark.parametrize("separator", [". ", " "])
def test_learned_join_exact_cut_and_lossless_parts(space, fitted_boundary, separator):
    text = "songs melodies music" + separator + "crashes freezes broken"
    features = gap_features(text, TopicEncoder(), space, stub_tokens(text))
    cuts = cut_offsets(features, fitted_boundary, .28)
    assert cuts == [len("songs melodies music" + separator)]
    parts = cut_parts(text, cuts)
    assert len(parts) == 2
    assert "".join(part["text"] for part in parts) == text
    for part in parts:
        assert text[part["char_start"]:part["char_end"]] == part["text"]
    assert cut_offsets(features, fitted_boundary, .28) == cuts
    for cut in features.gaps:
        assert "".join(part["text"] for part in cut_parts(text, [int(cut)])) == text


def test_learned_named_no_cut_and_same_topic(space, fitted_boundary):
    for text in ("thank you to the devs for the help. app is working once again",
                 "songs melodies music. sound music listening", "the music and sound are beautiful"):
        features = gap_features(text, TopicEncoder(), space, stub_tokens(text))
        assert cut_offsets(features, fitted_boundary, .25) == []


def test_gain_feature_matches_detector_with_nonzero_centre():
    space = GroupSpace(np.array([.1, .2]), np.eye(2), ("a", "b"))
    text = "songs melodies music crashes freezes broken"
    features = gap_features(text, TopicEncoder(), space, stub_tokens(text))
    detected = detect_review(text, TopicEncoder(), space)
    assert features.gains.max() == pytest.approx(detected.gain)
    assert features.gaps[features.gains.argmax()] == detected.best_gap
    np.testing.assert_array_equal(features.gains, gap_features(text, TopicEncoder(), space, stub_tokens(text)).gains)


@pytest.mark.parametrize("raw", [
    "good songs. bad crashes", "  Cafe\u0301\u200b  songs.\r\n\tbad crashes  ",
    "good songs.\n\n\n unannotated words here \n\n bad crashes",
])
def test_teacher_mapping_uses_normalised_content_and_next_span_start(raw):
    content = normalise(raw)
    second = raw.index("bad")
    first_end = raw.index("songs.") + len("songs.")
    points = [{"char_start": 0, "char_end": first_end, "span": raw[:first_end]},
              {"char_start": second, "char_end": len(raw), "span": raw[second:]}]
    boundaries, excluded = teacher_boundaries(raw, content, points)
    assert excluded == 0
    assert boundaries == [content.index("bad")]
    assert content[boundaries[0]:].startswith("bad")
    assert teacher_boundaries(raw, content, points[:1]) == ([], 0)


def test_teacher_mapping_rejects_midword_and_wrong_content():
    raw = "great music badcrash"
    points = [{"char_start": 0, "char_end": 11, "span": raw[:11]},
              {"char_start": 15, "char_end": len(raw), "span": raw[15:]}]
    assert teacher_boundaries(raw, raw, points) == ([], 1)
    assert teacher_boundaries(raw, "unrelated content", points) == ([], 1)


def test_one_to_one_hits_do_not_reward_repeated_nearby_cuts():
    text = "a b c d e f"
    assert boundary_counts(text, [2, 4, 6], [4]) == (1, 2, 0)
    assert boundary_counts(text, [2, 4], [4, 6]) == (2, 0, 0)
    assert student_gaps(text) == sorted(candidate_gaps(text))
    assert student_gaps(text, None) == [2, 4, 6, 8, 10]


def test_margin_uses_smallest_qualifying_grid_value_inclusive():
    singles = [(np.array([.5]), np.array([.1])) for _ in range(19)]
    singles.append((np.array([.9]), np.array([.3])))
    margin, curve = choose_margin(singles, [.4, .1, .2, .3])
    assert margin == .2
    assert curve[0]["rate"] == 1
    assert curve[1]["rate"] == .05
    assert curve[2]["rate"] == .05
    with pytest.raises(ValueError):
        choose_margin(singles, [.1])
    with pytest.raises(ValueError):
        choose_margin([], [.5])


def test_student_fit_is_deterministic_and_handles_empty_features(fitted_boundary):
    rng = np.random.default_rng(8)
    features = GapFeatures(np.arange(80), rng.normal(size=80), rng.normal(size=80), rng.normal(size=(80, 32)))
    labels = np.arange(80) % 2
    first, second = fit_boundary(features, labels), fit_boundary(features, labels)
    assert first == second
    np.testing.assert_array_equal(boundary_probabilities(features, first), boundary_probabilities(features, second))
    empty = GapFeatures(np.array([], dtype=int), np.array([]), np.array([]), np.empty((0, 32)))
    assert cut_offsets(empty, fitted_boundary, .25) == []
