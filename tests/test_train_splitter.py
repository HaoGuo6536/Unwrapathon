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
    points = [{"char_start": 0, "char_end": raw.index(". ") if ". " in raw else raw.index(".") + 1,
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
