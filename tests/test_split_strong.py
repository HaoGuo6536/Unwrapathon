"""Change-16 feature, export, isolation and deployment checks; synthetic data only."""
import json
from dataclasses import replace
from types import SimpleNamespace as NS

import numpy as np
import pytest
from test_pipeline import Encoder, do_split, split_data  # noqa: F401
from test_train_splitter import development_fixture, trainer

from unwrapathon.ingest import split_stage
from unwrapathon.ingest.split import (
    NUMERIC_DIM,
    STRONG_VERSION,
    GroupSpace,
    StrongGapFeatures,
    TokenStates,
    boundary_probabilities,
    cut_offsets,
    feature_arrays,
    fit_strong_boundary,
    strong_gap_features,
    validate_strong_boundary,
    word_spans,
)
from unwrapathon.io import write_json_atomic


def toy_features(text):
    encoder = Encoder()
    space = GroupSpace(np.zeros(32), np.eye(32)[:2], ("a", "b"))
    tokens = TokenStates(np.asarray(word_spans(text)), encoder.encode([text[a:b] for a, b in word_spans(text)]))
    return strong_gap_features(text, encoder, space, tokens)


@pytest.fixture(scope="module")
def fitted_strong():
    # Plumbing fixture, NOT on either named real case: labels are gains > .28, so
    # the learned trees reproduce a gain threshold. It exercises fitting, export and
    # inference; it says nothing about real boundary quality.
    texts = ["songs melodies music" + separator + "crashes freezes broken" for separator in (". ", " ")]
    texts += ["songs melodies music songs melodies music", "crashes freezes broken crashes freezes broken"]
    reviews = [{"features": toy_features(text)} for text in texts * 24]
    features = trainer.merge_features(reviews)
    return fit_strong_boundary(features, (features.gains > .28).astype(int), trainer.STRONG_GRID[0])


@pytest.mark.parametrize("separator", [". ", " "])
def test_multiscale_join_and_deterministic_features(fitted_strong, separator):
    text = "songs melodies music" + separator + "crashes freezes broken"
    features = toy_features(text)
    assert features.numeric.shape == (5, NUMERIC_DIM)
    assert features.context.shape == (5, 4, 32) and features.encodings.shape == (5, 6, 32)
    assert features.excluded == 0
    for name, array in feature_arrays(features).items():
        np.testing.assert_array_equal(array, feature_arrays(toy_features(text))[name])
    assert cut_offsets(text, features, fitted_strong, -2) == [len("songs melodies music" + separator)]
    np.testing.assert_array_equal(boundary_probabilities(features, fitted_strong),
                                  boundary_probabilities(features, json.loads(json.dumps(fitted_strong))))


@pytest.mark.parametrize("text", ["thank you to the devs for the help. app is working once again",
                                 "songs melodies music. songs melodies music", "songs melodies music"])
def test_strong_named_and_single_topic_veto_is_not_the_gain_gate(fitted_strong, text):
    features = toy_features(text)
    # All gains pass this deliberately permissive gate. The fitted toy learner,
    # trained on semantic joins/same-topic negatives above, must supply the veto.
    # This asserts plumbing, not production-model quality on these real words.
    assert np.all(features.gains >= -2)
    assert np.all(boundary_probabilities(features, fitted_strong) < .5)
    assert cut_offsets(text, features, fitted_strong, -2) == []


def test_boosting_fit_determinism_empty_and_invalid_tree():
    rng = np.random.default_rng(42)
    n, dim = 80, 4
    features = StrongGapFeatures(np.arange(n), rng.normal(size=n), np.zeros(n), rng.normal(size=(n, dim)),
                                 context=rng.normal(size=(n, 4, dim)), encodings=rng.normal(size=(n, 6, dim)),
                                 numeric=rng.normal(size=(n, NUMERIC_DIM)))
    labels = (features.gains > 0).astype(int)
    first = fit_strong_boundary(features, labels, trainer.STRONG_GRID[0])
    assert first == fit_strong_boundary(features, labels, trainer.STRONG_GRID[0])
    empty = replace(features, **{k: v[:0] for k, v in feature_arrays(features).items() if k != "excluded"})
    assert cut_offsets("single", empty, first, -2) == []
    corrupt = json.loads(json.dumps(first))
    corrupt["trees"][0]["left"][0] = 0
    with pytest.raises(ValueError, match="cyclic"):
        validate_strong_boundary(corrupt)
    corrupt = json.loads(json.dumps(first))
    corrupt["projections"]["context"]["components"][0][0] = float("nan")
    with pytest.raises(ValueError, match="projection"):
        validate_strong_boundary(corrupt)


def test_stage_new_params_cache_roundtrip_and_wrong_pin(split_data, fitted_strong):  # noqa: F811
    _, _, _, _, space = split_stage.load_group_inputs(split_data.directory)
    payload = {"corpus_mean": space.corpus_mean.tolist(), "vectors": space.vectors.tolist(),
               "group_ids": list(space.group_ids)}
    params = split_data.params | {"features": {"version": STRONG_VERSION}, "candidate_limit": None,
                                  "boundary": fitted_strong, "m": -2, "group_space": payload,
                                  "group_space_sha256": split_stage.digest(payload)}
    write_json_atomic(split_data.path, params)
    split_data.pin = split_stage.file_hash(split_data.path)
    assert split_stage.load_params(split_data.path, split_data.pin)[0] == params
    original = (split_data.directory / "records.jsonl").read_bytes()
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        split_stage.load_params(split_data.path, "0" * 64)
    split_data.pin = "0" * 64
    failed = do_split(split_data)
    assert not failed["enabled"] and "SHA-256 mismatch" in failed["fallbacks"][0]
    assert (split_data.directory / "records.jsonl").read_bytes() == original
    split_data.pin = split_stage.file_hash(split_data.path)
    assert do_split(split_data)["cuts"] == 1
    split_stage.prepare_pass1(split_data.directory, None)
    replay = do_split(split_data)
    assert replay["cuts"] == 1 and replay["cache"]["feature_hits"] == 4


def test_training_and_stage_use_identical_stored_groups_and_checks(split_data):  # noqa: F811
    expected = split_stage.load_group_inputs(split_data.directory)[-1]
    actual, _ = trainer.load_space(NS(space_dir=split_data.directory, input_dir=split_data.directory), {}, None)
    assert actual.group_ids == expected.group_ids
    np.testing.assert_array_equal(actual.vectors, expected.vectors)
    (split_data.directory / "labels.jsonl").write_text("changed")
    with pytest.raises(ValueError, match="groups/labels mismatch"):
        trainer.load_space(NS(space_dir=split_data.directory, input_dir=split_data.directory), {}, None)


def test_nested_strong_selection_is_review_local_and_uses_inner_oof_calibration(monkeypatch):
    reviews = development_fixture()
    fits, calibrations = [], []
    monkeypatch.setattr(trainer, "STRONG_GRID", trainer.STRONG_GRID[:1])
    monkeypatch.setattr(trainer, "STRONG_THRESHOLDS", [.5])
    monkeypatch.setattr(trainer, "strong_projections", lambda features: {})
    def fit(features, labels, configuration, **kwargs):
        fits.append(features.states.copy())
        return {}
    def predict(held, model):
        return [r["labels"] * .8 + .1 for r in held]
    actual_margin = trainer.choose_margin
    def margin(singles, grid, **kwargs):
        calibrations.append([id(features) for _, features, _ in singles])
        return actual_margin(singles, grid, **kwargs)
    monkeypatch.setattr(trainer, "fit_strong_boundary", fit)
    monkeypatch.setattr(trainer, "predict_reviews", predict)
    monkeypatch.setattr(trainer, "choose_margin", margin)
    result = trainer.strong_cv(reviews)
    assert len(fits) == 25 and len(calibrations) == 5
    by_id = {r["record_id"]: r for r in reviews}
    for i, outer in enumerate(result["folds"]):
        allowed = set(outer["fit_review_ids"])
        assert allowed.isdisjoint(outer["held_review_ids"])
        for j, inner in enumerate(outer["inner"]["folds"]):
            assert set(inner["fit_review_ids"]).isdisjoint(inner["held_review_ids"])
            assert set(inner["fit_review_ids"] + inner["held_review_ids"]) == allowed
            expected = np.concatenate([by_id[rid]["features"].states for rid in inner["fit_review_ids"]])
            np.testing.assert_array_equal(fits[i * 5 + j], expected)
        assert calibrations[i] == [id(by_id[rid]["features"]) for rid in outer["fit_review_ids"]
                                   if len(by_id[rid]["points"]) == 1]
    with pytest.raises(ValueError, match="TRAIN-only"):
        trainer.strong_selection([reviews[0] | {"split": "test"}])


def test_preservation_and_unpromoted_retrain_test_guards(tmp_path):
    params = b'{"features":{"version":"9bc_v2"}}\n'
    development = b'{"attempt":2}\n'
    (tmp_path / "params.json").write_bytes(params)
    (tmp_path / "development.json").write_bytes(development)
    trainer.preserve_attempt_two(tmp_path)
    (tmp_path / "development.json").write_text('{"change":16}')
    trainer.preserve_attempt_two(tmp_path)
    assert (tmp_path / "params_attempt2.json").read_bytes() == params
    assert (tmp_path / "development_attempt2.json").read_bytes() == development
    unpromoted = {"features": trainer.STRONG_FEATURES, "promoted": False, "identity": {},
                  "membership_snapshot": "changed-since-pre-rebuild"}
    write_json_atomic(tmp_path / "recipe.json", unpromoted)
    with pytest.raises(ValueError, match="promoted"):
        trainer.retrain_recipe(tmp_path / "recipe.json", {})
    with pytest.raises(ValueError, match="Unpromoted"):
        trainer.score_test(NS(output_dir=tmp_path), unpromoted, {}, None, None, None, None, None)
    assert not (tmp_path / "test.started.json").exists()
