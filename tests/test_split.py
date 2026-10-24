"""Detector 9a plumbing; these stubs do not claim learned-splitter E8 performance."""

import ast
import os
from pathlib import Path

import numpy as np
import pytest
from test_pipeline import do_split, split_data  # noqa: F401 -- shared fitted stage fixture

from unwrapathon.contracts import Theme
from unwrapathon.embed.model import Embedder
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
    token_states,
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
    cuts = cut_offsets(text, features, fitted_boundary, .28)
    assert cuts == [len("songs melodies music" + separator)]
    parts = cut_parts(text, cuts)
    assert len(parts) == 2
    assert "".join(part["text"] for part in parts) == text
    for part in parts:
        assert text[part["char_start"]:part["char_end"]] == part["text"]
    assert cut_offsets(text, features, fitted_boundary, .28) == cuts
    for cut in features.gaps:
        assert "".join(part["text"] for part in cut_parts(text, [int(cut)])) == text


def test_learned_named_no_cut_and_same_topic(space, fitted_boundary):
    for text in ("thank you to the devs for the help. app is working once again",
                 "songs melodies music. sound music listening", "the music and sound are beautiful"):
        features = gap_features(text, TopicEncoder(), space, stub_tokens(text))
        # Deliberately permissive toy m: gain alone WOULD cut, so this checks the
        # fitted student's veto, not the stub encoder's no-topic-change shortcut.
        # This is a gate regression, not a real-model semantic accuracy claim.
        margin = -.5
        assert np.any(features.gains >= margin)
        assert np.all(boundary_probabilities(features, fitted_boundary)[features.gains >= margin] < .5)
        assert cut_offsets(text, features, fitted_boundary, margin) == []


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
    def single(probability, gain):
        return ("a b", GapFeatures(np.array([2]), np.array([gain]), np.zeros(1), np.zeros((1, 32))),
                np.array([probability]))

    singles = [single(.5, .1) for _ in range(19)]
    singles.append(single(.9, .3))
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
    assert cut_offsets("single", empty, fitted_boundary, .25) == []


@pytest.mark.parametrize("indices,probability,gains,expected", [
    ([1, 2, 3, 5, 6, 8, 9], [.7, .9, .8, .5, .5, .99, .49], [.2] * 5 + [0, .2], [2, 5]),
    ([4, 1], [.8, .8], [.2, .2], [1, 4]),  # Full word distance, not candidate rank.
    ([6, 5], [.8, .8], [.2, .2], [5]),  # Earlier offset wins even in reversed input order.
    ([5, 3, 1], [.7, .8, .9], [.2] * 3, [1, 5]),  # Suppressed gaps do not suppress others.
    ([3, 5], [.99, .8], [0, .2], [5]),  # Qualify first: a high-p, low-gain gap suppresses nothing.
])
def test_cuts_suppress_adjacent_duplicates_highest_probability_first(monkeypatch, indices, probability, gains, expected):
    from unwrapathon.ingest import split

    text = "aa bbbbb c ddd e fffff g h i j"
    starts = np.array([a for a, _ in word_spans(text)])
    features = GapFeatures(starts[indices], np.array(gains), np.zeros(len(indices)), np.zeros((len(indices), 32)))
    monkeypatch.setattr(split, "boundary_probabilities", lambda *_: np.array(probability))
    assert cut_offsets(text, features, {}, .2) == starts[expected].tolist()


@pytest.mark.slow
def test_canonical_token_states_offsets_special_tokens_and_bitwise_repeatability(space):
    assert os.environ["HF_HUB_OFFLINE"] == "1"
    embedder = Embedder(model_name="BAAI/bge-small-en-v1.5", fallback=None)
    for text in ("Songs stop. Ads repeat!", "  Unbelievably good music\tplays again.", "Café music sounds wonderful"):
        first, second = token_states(text, embedder), token_states(text, embedder)
        assert first.offsets.tobytes() == second.offsets.tobytes()
        assert first.vectors.tobytes() == second.vectors.tobytes()
        encoded = embedder._model[0].preprocess([text], processing_kwargs={"text": {
            "return_offsets_mapping": True, "return_special_tokens_mask": True}})
        offsets = encoded["offset_mapping"][0].detach().cpu().numpy()
        special = encoded["special_tokens_mask"][0].detach().cpu().numpy().astype(bool)
        assert special.any() and np.all(offsets[special] == 0)
        np.testing.assert_array_equal(first.offsets, offsets[~special])
        assert first.vectors.shape == (len(first.offsets), 384)
        assert np.all(first.offsets[:, 1] > first.offsets[:, 0])
        assert all(text[a:b] and not text[a:b].isspace() for a, b in first.offsets)
        features = gap_features(text, TopicEncoder(), space, first, limit=None)
        assert features.excluded == 0
        np.testing.assert_array_equal(features.gaps, student_gaps(text, None))
        for gap, state in zip(features.gaps, features.states, strict=True):
            right = np.flatnonzero(first.offsets[:, 0] >= gap)[0]
            assert first.offsets[right, 0] == gap
            assert np.any(first.offsets[:, 1] <= gap)
            np.testing.assert_array_equal(state, first.vectors[right])


def test_split_stage_roundtrips_ids_and_named_no_cut(split_data):  # noqa: F811
    from unwrapathon.contracts import EvidenceRecord
    from unwrapathon.ingest.spans import block_raw_span
    from unwrapathon.io import read_jsonl

    stats = do_split(split_data)
    assert stats["records_cut"] == stats["cuts"] == 1
    records = read_jsonl(split_data.directory / "records.jsonl", EvidenceRecord)
    assert len(records[0].blocks) == 2  # Exactly one synthetic join.
    assert [b.text for b in records[0].blocks] == ["songs melodies music", "crashes freezes broken"]
    assert len(records[1].blocks) == 1  # Named no-cut, using a fitted boundary LR.
    for record in records:
        for ordinal, block in enumerate(record.blocks):
            assert block.block_id == f"{record.record_id}:{ordinal}"
            assert block.ordinal == ordinal
            assert record.content[block.char_start:block.char_end] == block.text
            assert block_raw_span(record, block) == block.text


@pytest.mark.parametrize("split,threshold,target", [(True, .6, "negative"), (True, 1., None), (False, .6, "positive")])
def test_polarity_mismatch_moves_span_or_becomes_noise_but_never_unsplit(split, threshold, target):
    from dataclasses import replace

    from test_themes import directions, records_for

    from unwrapathon.config import Settings
    from unwrapathon.themes.polarity import enforce_polarity

    # Large common component makes raw cosines misleading. The destination is
    # close only in the actual centred residual space, and not exactly identical.
    emb = np.column_stack((np.full(8, 3.), directions([0, 0, 0, 40, 50, 180, 220, 230])))
    records = records_for(8)
    ids = [f"b{i}" for i in range(8)]
    themes = [Theme(theme_id="positive", member_block_ids=ids[:4], member_record_ids=[f"r{i}" for i in range(4)]),
              Theme(theme_id="negative", member_block_ids=["b4"], member_record_ids=["r4"]),
              Theme(theme_id="child", parent_theme_id="positive", member_block_ids=["b3"], member_record_ids=["r3"])]
    predicted = dict(zip(ids, ["positive"] * 3 + ["negative"] * 5))
    output, stats = enforce_polarity(themes, emb, ids, records, predicted, {"b3"} if split else set(),
                                     replace(Settings(), tau_adopt=threshold))
    owner = next((t.theme_id for t in output if t.parent_theme_id is None and "b3" in t.member_block_ids), None)
    assert owner == target
    assert stats["moved_to_theme"] == int(split and target is not None)
    assert stats["moved_to_noise"] == int(split and target is None)
    assert (any(t.theme_id == "child" for t in output)) == (not split)
    # Other (unsplit) blocks keep their original owners, and inputs are immutable.
    assert next(t for t in output if t.theme_id == "positive").member_block_ids[:3] == ids[:3]
    assert themes[0].member_block_ids == ids[:4]


def test_polarity_majority_and_e8_exact_thresholds():
    from unwrapathon.themes.polarity import polarity_summary

    themes = [Theme(theme_id="t", member_block_ids=[str(i) for i in range(10)], member_record_ids=[])]
    predictions = dict(zip(themes[0].member_block_ids, ["positive"] * 6 + ["negative"] * 3 + ["neutral"]))
    summary = polarity_summary(themes, predictions)
    assert summary["themes"]["t"]["polarity"] == "positive"
    assert summary["mixed_themes"] == summary["mixed_top_level_themes"] == 1
    predictions["0"] = "neutral"
    assert polarity_summary(themes, predictions)["themes"]["t"]["polarity"] is None
