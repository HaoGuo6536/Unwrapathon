"""TRAIN/test isolation, receipts and caches; all data fixtures are temporary."""

import importlib.util
import json
import socket
import sqlite3
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

from unwrapathon.ingest.split import GapFeatures, fit_polarity, predict_polarity

SPEC = importlib.util.spec_from_file_location(
    "train_splitter", Path(__file__).resolve().parents[1] / "scripts/train_splitter.py")
trainer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(trainer)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("network forbidden")
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)


def test_receipt_exclusive_and_cli_refuses_before_reading_inputs(tmp_path):
    trainer.claim_test_receipt(tmp_path, {"params_sha256": "fixture"})
    original = (tmp_path / "test.started.json").read_bytes()
    with pytest.raises(FileExistsError):
        trainer.claim_test_receipt(tmp_path, {"params_sha256": "second"})
    for mode in ("--score-test", "--train"):
        with pytest.raises(FileExistsError):
            trainer.main([mode, "--output-dir", str(tmp_path), "--input-dir", str(tmp_path / "missing")])
    assert (tmp_path / "test.started.json").read_bytes() == original


def test_read_only_detector_memo_reused_and_missing_vectors_go_to_overlay(tmp_path):
    class Encoder:
        model_name, encoding_scheme, dim = "fixture", "single_text_v1", 2

        def __init__(self):
            self.calls = []

        def encode(self, texts):
            self.calls.extend(texts)
            return np.array([[0., 1.] for _ in texts], dtype=np.float32)

    db_path = tmp_path / "detector.sqlite"
    with sqlite3.connect(db_path) as db:
        db.execute("CREATE TABLE vectors (key TEXT PRIMARY KEY, value BLOB NOT NULL)")
        db.execute("INSERT INTO vectors VALUES (?, ?)",
                   (trainer.digest(["fixture", "single_text_v1", "cached"]), np.array([1., 0.], dtype=np.float32).tobytes()))
    before = db_path.read_bytes()
    encoder = Encoder()
    memo = trainer.VectorMemo(encoder, db_path, tmp_path)
    try:
        np.testing.assert_array_equal(memo.encode(["cached", "new", "new"]), [[1, 0], [0, 1], [0, 1]])
        memo.encode(["cached", "new"])
        assert encoder.calls == ["new"]
        assert memo.stats["detector_hits"] == 2
        assert memo.stats["overlay_hits"] == 1
        with pytest.raises(sqlite3.OperationalError):
            memo.base.execute("CREATE TABLE forbidden (value TEXT)")
    finally:
        memo.close()
    assert db_path.read_bytes() == before


def test_candidate_expansion_is_train_oracle_only_and_registered_first(tmp_path):
    text = " ".join(f"w{i}" for i in range(100))
    reviews = [{"content": text, "boundaries": [text.index("w1 ")]}]
    limit, measured = trainer.register_candidates(reviews, {"fixture": True}, tmp_path)
    assert measured[0]["coverage"] == 0
    assert limit is None
    assert measured[-1]["coverage"] == 1
    saved = json.loads((tmp_path / "candidate_registration.json").read_text())
    assert saved["selected_limit"] is None
    assert saved["measurements"] == measured


def test_star_join_mapping_and_failed_exclusion(tmp_path):
    raw = "Cafe\u0301  songs.\r\n bad crashes"
    content = trainer.teacher_boundaries.__globals__["normalise"](raw)
    start = raw.index("bad")
    record = NS(content=content, content_raw=raw, provenance=NS(external_id="external"))
    points = [{"char_start": 0, "char_end": raw.index(".") + 1,
               "span": raw[:raw.index(".") + 1], "polarity": "positive"},
              {"char_start": start, "char_end": len(raw), "span": raw[start:], "polarity": "negative"}]
    rows = [{"record_id": "r", "split": "train", "selection_half": "random", "status": "accepted", "points": points},
            {"record_id": "failed", "split": "train", "selection_half": "random", "status": "failed", "points": []},
            {"record_id": "held", "split": "test", "selection_half": "random", "status": "accepted", "points": []}]
    ratings = tmp_path / "raw.jsonl"
    ratings.write_text(json.dumps({"external_id": "external", "metadata": {"score": 4}}), encoding="utf-8")
    reviews, stats = trainer.load_reviews(rows, {"r": record}, ratings, "train")
    assert len(reviews) == 1 and reviews[0]["rating"] == 4
    assert reviews[0]["boundaries"] == [content.index("bad")]
    assert stats["mapped_boundaries"] == 1 and stats["unmapped_boundaries_excluded"] == 0
    assert stats["polarity_change_share"] == 1
    ratings.write_text(json.dumps({"external_id": "wrong", "metadata": {"score": 4}}), encoding="utf-8")
    with pytest.raises(ValueError, match="Missing star"):
        trainer.load_reviews(rows, {"r": record}, ratings, "train")


def test_synthetic_generator_is_deterministic_different_group_and_test_only():
    reviews = [{"record_id": str(i), "split": "test", "points": [{}], "content": f"topic {i}."}
               for i in range(5)]
    memberships = {"0": {"a"}, "1": {"a"}, "2": {"b"}, "3": {"a", "b"}}
    cases, stats = trainer.synthetic_joins(reviews, memberships)
    assert stats == {"single_reviews": 5, "eligible": 3, "excluded": 2, "available_pairs": 4}
    assert len(cases) == 8
    assert trainer.synthetic_joins(reviews[::-1], memberships) == (cases, stats)
    for case in cases:
        assert memberships[case["left_id"]] != memberships[case["right_id"]]
        assert case["content"][case["join"]:].startswith("topic")
        assert (". " in case["content"]) == case["punctuation"]
    with pytest.raises(ValueError):
        trainer.synthetic_joins([reviews[0] | {"split": "train"}], memberships)


def development_fixture():
    rng = np.random.default_rng(42)
    reviews = []
    for i in range(50):
        multi = i % 2
        gains = np.array([-.5, .5 if multi else -.4, -.3])
        features = GapFeatures(np.array([2, 4, 6]), gains, np.zeros(3), rng.normal(size=(3, 32)))
        labels = np.array([multi, multi, multi])
        polarity = trainer.POLARITIES[i % 4]
        points = [{"polarity": polarity}] * (2 if multi else 1)
        vectors = np.tile(np.eye(4)[i % 4], (len(points), 1))
        reviews.append({"record_id": str(i), "split": "train", "selection_half": "random",
                        "content": "a b c d", "boundaries": [4] if multi else [], "points": points,
                        "rating": i % 5 + 1, "features": features, "labels": labels, "span_vectors": vectors})
    return reviews


def test_actual_cv_keeps_reviews_together_and_fits_pca_per_fold(monkeypatch):
    reviews = development_fixture()
    seen = []
    actual = trainer.fit_boundary

    def tracked(features, labels):
        seen.append(features.states.copy())
        return actual(features, labels)

    monkeypatch.setattr(trainer, "fit_boundary", tracked)
    result = trainer.cross_validate(reviews)
    assert len(seen) == 5
    held_ids = []
    for fitted, fold in zip(seen, result["folds"], strict=True):
        assert set(fold["fit_review_ids"]).isdisjoint(fold["held_review_ids"])
        fitting = [r for r in reviews if r["record_id"] in fold["fit_review_ids"]]
        np.testing.assert_array_equal(fitted, np.concatenate([r["features"].states for r in fitting]))
        held_ids.extend(fold["held_review_ids"])
    assert sorted(held_ids) == sorted(r["record_id"] for r in reviews)
    assert result["polarity_accuracy"] == 1
    with pytest.raises(ValueError, match="TRAIN-only"):
        trainer.fit_models([reviews[0] | {"split": "test"}])


def test_polarity_four_classes_including_mixed_round_trip():
    vectors, ratings, labels = trainer.polarity_data(development_fixture())
    first, second = fit_polarity(vectors, ratings, labels), fit_polarity(vectors, ratings, labels)
    assert first == second
    assert first["classes"] == list(trainer.POLARITIES)
    assert len(first["weights"][0]) == vectors.shape[1] + 1
    np.testing.assert_array_equal(predict_polarity(vectors, ratings, json.loads(json.dumps(first))), labels)


def test_test_guard_checks_identity_and_rebuild_before_receipt(tmp_path):
    args = NS(output_dir=tmp_path)
    identity = {"fixture": True}
    with pytest.raises(ValueError, match="inputs changed"):
        trainer.score_test(args, {"identity": {}}, identity, None, None, None, None, None)
    with pytest.raises(ValueError, match="Pre-rebuild"):
        trainer.score_test(args, {"identity": identity, "membership_snapshot": "pre-rebuild"},
                           identity, None, None, None, None, None)
    assert not (tmp_path / "test.started.json").exists()


def test_interrupted_scoring_keeps_receipt_and_second_attempt_refuses(tmp_path, monkeypatch):
    args = NS(output_dir=tmp_path, ratings=tmp_path / "unused")
    params = {"identity": {}, "membership_snapshot": "changed-since-pre-rebuild"}
    (tmp_path / "params.json").write_text(json.dumps(params))

    def interrupted(*args):
        assert (tmp_path / "test.started.json").exists()
        raise RuntimeError("interrupted after claim, before feature extraction")

    monkeypatch.setattr(trainer, "load_reviews", interrupted)
    with pytest.raises(RuntimeError):
        trainer.score_test(args, params, {}, None, None, None, None, None)
    with pytest.raises(FileExistsError):
        trainer.score_test(args, params, {}, None, None, None, None, None)


def test_fingerprint_covers_group_space_sources(tmp_path, monkeypatch):
    (tmp_path / "embed_stats.json").write_text(json.dumps({"model_used": "fixture"}))
    args = NS(input_dir=tmp_path, aspects_dir=tmp_path, ratings=tmp_path / "ratings.jsonl")
    monkeypatch.setattr(trainer, "file_hash", lambda path: str(path))
    sources = trainer.fingerprints(args)["source"]
    required = {"src/unwrapathon/verify/verifier.py", "src/unwrapathon/ingest/spans.py",
                "src/unwrapathon/themes/groups.py", "src/unwrapathon/group/__init__.py",
                "src/unwrapathon/group/stage.py"}
    assert required <= sources.keys()
    for name in required:
        monkeypatch.setattr(trainer, "file_hash", lambda path, name=name:
                            "changed" if Path(path) == trainer.ROOT / name else str(path))
        changed = trainer.fingerprints(args)["source"]
        assert {key for key in sources if sources[key] != changed[key]} == {name}


def test_polarity_only_labels_and_scores_use_same_mapped_boundaries():
    raw = "Cafe\u0301  songs. more praise.\n bad crashes. still broken. mixedview"
    starts = [0, raw.index("more"), raw.index("bad"), raw.index("still"), raw.index("view")]
    points = [{"char_start": a, "char_end": b, "span": raw[a:b], "polarity": polarity}
              for a, b, polarity in zip(starts, starts[1:] + [len(raw)],
                                       ["positive", "positive", "negative", "negative", "mixed"], strict=True)]
    content = trainer.teacher_boundaries.__globals__["normalise"](raw)
    gaps = np.array(trainer.student_gaps(content, None))
    features = GapFeatures(gaps, np.ones(len(gaps)), np.zeros(len(gaps)), np.zeros((len(gaps), 32)))
    review = {"record_id": "r", "split": "train", "selection_half": "random", "content": content,
              "points": points, "features": features, "boundaries": [], "labels": np.zeros(len(gaps))}
    target, mapping = trainer.polarity_boundary_reviews([review], {"r": NS(content_raw=raw)})
    assert mapping == {"teacher_boundaries": 2, "mapped_boundaries": 1, "unmapped_boundaries_excluded": 1}
    assert target[0]["boundaries"] == [content.index("bad")]
    indices = {q: i for i, (q, _) in enumerate(trainer.word_spans(content))}
    expected = [int(abs(indices[q] - indices[content.index("bad")]) <= 1) for q in gaps]
    np.testing.assert_array_equal(target[0]["labels"], expected)
    probability = np.array([.9 if q == content.index("bad") else 0 for q in gaps])
    counts, false, singles = trainer.diagnostic_score(target, [probability], .5, 0)
    np.testing.assert_array_equal(counts, [1, 0, 0])
    assert false == singles == 0  # Original multi-point review is NOT a calibration single.
    assert review["boundaries"] == [] and target[0]["points"] is points
    with pytest.raises(ValueError, match="TRAIN-only"):
        trainer.polarity_boundary_reviews([review | {"split": "test"}], {})


def test_nested_cv_fits_and_calibrates_only_inside_outer_fitting_folds(monkeypatch):
    reviews = development_fixture()
    fits, calibrations = [], []
    actual_fit, actual_margin = trainer.fit_diagnostic, trainer.choose_margin

    def fit(rows, *, balanced):
        fits.append([r["record_id"] for r in rows])
        assert balanced is False
        return actual_fit(rows, balanced=balanced)

    def margin(singles, grid, **kwargs):
        calibrations.append([id(features) for _, features, _ in singles])
        return actual_margin(singles, grid, **kwargs)

    monkeypatch.setattr(trainer, "fit_diagnostic", fit)
    monkeypatch.setattr(trainer, "choose_margin", margin)
    result = trainer.diagnostic_cv(reviews, balanced=False, nested=True)
    assert len(fits) == 25 and len(calibrations) == 145
    by_id = {r["record_id"]: r for r in reviews}
    for i, outer in enumerate(result["folds"]):
        outer_ids = set(outer["fit_review_ids"])
        assert outer_ids.isdisjoint(outer["held_review_ids"])
        assert fits[i * 5 + 4] == outer["fit_review_ids"]
        for j, inner in enumerate(outer["inner"]["folds"]):
            assert set(inner["fit_review_ids"]).isdisjoint(inner["held_review_ids"])
            assert set(inner["fit_review_ids"] + inner["held_review_ids"]) == outer_ids
            assert fits[i * 5 + j] == inner["fit_review_ids"]
        # Each threshold recalibrates on the corresponding INNER fitting singles.
        for j, ids in enumerate(calibrations[i * 29:(i + 1) * 29]):
            fitting_ids = (outer["inner"]["folds"][j % 4]["fit_review_ids"]
                           if j < 28 else outer["fit_review_ids"])
            expected = trainer.random_singles([by_id[rid] for rid in fitting_ids])
            assert ids == [id(r["features"]) for r in expected]
        curve = outer["inner"]["curve"]
        assert [r["threshold"] for r in curve] == trainer.THRESHOLDS
        assert outer["threshold"] == max(curve, key=lambda row: (row["f1"], -row["threshold"]))["threshold"]
    assert sorted(rid for fold in result["folds"] for rid in fold["held_review_ids"]) == sorted(by_id)
    with pytest.raises(ValueError, match="TRAIN-only"):
        trainer.diagnostic_cv([reviews[0] | {"split": "test"}], balanced=False, nested=True)


def test_attempt_one_artifacts_preserved_byte_for_byte(tmp_path):
    original = {"params": b'{"features": {"version": "9bc_v1"}}\n', "development": b'{"m": 0.075}\n'}
    for name, data in original.items():
        (tmp_path / f"{name}.json").write_bytes(data)
    trainer.preserve_attempt_one(tmp_path)
    trainer.preserve_attempt_one(tmp_path)
    for name, data in original.items():
        assert (tmp_path / f"{name}_attempt1.json").read_bytes() == data
    (tmp_path / "development.json").write_bytes(b"changed")
    with pytest.raises(ValueError, match="refusing to overwrite"):
        trainer.preserve_attempt_one(tmp_path)


def test_training_summary_excludes_test_rows_before_counting(tmp_path, monkeypatch):
    rows = [{"split": "train", "record_id": "fitting"}, {"split": "test", "record_id": "held"}]
    monkeypatch.setattr(trainer, "load_reviews", lambda *args: ([], {}))

    def summary(selected, records):
        assert selected == rows[:1]
        raise RuntimeError("stop before measurement")

    monkeypatch.setattr(trainer, "teacher_summary", summary)
    with pytest.raises(RuntimeError, match="stop before measurement"):
        trainer.train(NS(output_dir=tmp_path, ratings=None), {}, rows, {}, None, None)


def test_change16_artifacts_are_labelled_and_never_overwritten(tmp_path):
    args = NS(label=None, retrain_recipe=None, output_dir=tmp_path)
    assert trainer.artifact_names(args) == ("params_change16_attempt1.json", "development_change16_attempt1.json")
    (tmp_path / "development_change16_attempt1.json").write_text("{}", encoding="utf-8")
    with pytest.raises(FileExistsError, match="attempt1"):
        trainer.artifact_names(args)
    assert trainer.artifact_names(NS(label="attempt2", retrain_recipe=None, output_dir=tmp_path)) \
        == ("params_change16_attempt2.json", "development_change16_attempt2.json")
    assert trainer.artifact_names(NS(label=None, retrain_recipe=tmp_path / "r.json",
                                                  output_dir=tmp_path))[0] == "params_change16_retrained.json"

