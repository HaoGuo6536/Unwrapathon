"""Change-19 window/label, fitting, artifact and v2-receipt regressions; offline only."""

import ast
import copy
import hashlib
import inspect
import json
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest
from test_pipeline import split_data  # noqa: F401
from test_train_splitter import trainer
from test_train_splitter_v2 import two_sources, v2_params  # noqa: F401

from unwrapathon.config import Settings
from unwrapathon.ingest import split, split_stage
from unwrapathon.ingest import split_token as token
from unwrapathon.ingest import split_token_train as training
from unwrapathon.io import write_json_atomic


@pytest.fixture(scope="module")
def tokenizer():
    return token.tokenizer_for(token.RECIPE)


@pytest.mark.parametrize("text", ["Café  music.\nThe crashes never stop!", " ".join(["unbelievably"] * 400),
                                 "single", "", "a\tbb\u2003ccc\n😀! next"])
def test_windows_roundtrip_complete_unique_gaps_and_bounded_tokens(tokenizer, text):
    parts, excluded = token.windows(text, tokenizer, token.RECIPE)
    gaps = [q for part in parts for q in part.gaps]
    expected = [q for q, _ in split.word_spans(text)[1:]]
    assert sorted(gaps) == expected and len(gaps) == len(set(gaps)) and excluded == 0
    assert all(len(part.ids) <= token.RECIPE["max_length"] for part in parts)
    assert all(0 < l < r < len(part.ids) - 1 for part in parts for l, r in zip(part.left, part.right, strict=True))
    encoded = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True, truncation=False)
    for part in parts:
        for gap, left, right in zip(part.gaps, part.left, part.right, strict=True):
            before = [i for i, (a, b) in enumerate(encoded["offset_mapping"]) if a < b <= gap][-1]
            after = next(i for i, (a, b) in enumerate(encoded["offset_mapping"]) if gap <= a < b)
            assert part.ids[left] == encoded["input_ids"][before]
            assert part.ids[right] == encoded["input_ids"][after]
    assert parts == token.windows(text, tokenizer, token.RECIPE)[0]
    assert "".join(p["text"] for p in split.cut_parts(text, sorted(gaps))) == text


def test_labels_are_full_word_indices_next_span_plus_minus_one():
    text = "one two three four five six seven"
    gaps = [a for a, _ in split.word_spans(text)[1:]]
    np.testing.assert_array_equal(token.gap_labels(text, gaps, [gaps[2]]), [0, 1, 1, 1, 0, 0])
    np.testing.assert_array_equal(token.gap_labels(text, gaps, []), np.zeros(6))
    raw = "one two   three four"
    points = [{"char_start": 0, "char_end": 7, "span": raw[:7]},
              {"char_start": 10, "char_end": len(raw), "span": raw[10:]}]
    mapped, excluded = split.teacher_boundaries(raw, "one two three four", points)
    assert mapped == [8] and excluded == 0


def test_token_qualification_then_two_word_suppression():
    text = "a b c d e f g h"
    features = token.probability_features([2, 4, 6, 10, 12], [.5, .7, .9, .8, .8])
    assert token.token_cuts(text, features, {"threshold": .75}) == [6, 12]
    assert token.token_cuts(text, features, {"threshold": .95}) == []
    saturated = token.probability_features([2], [1.])
    assert token.token_cuts(text, saturated, {"threshold": float(np.nextafter(1., np.inf))}) == []


def scored_review(i, *, multi=False, probability=.5):
    return {"record_id": str(i), "source": "a", "split": "train", "content": "one two three four",
            "points": [{}, {}] if multi else [{}], "boundaries": [8] if multi else [],
            "selection_half": "random", "features": token.probability_features([8], [probability])}


def test_threshold_uses_inner_cap_and_lower_threshold_tie():
    rows = [scored_review(i, probability=.4) for i in range(29)]
    rows += [scored_review(29, probability=.8), scored_review(30, multi=True, probability=.9)]
    chosen, curve = training.choose_threshold(trainer, rows)
    assert chosen == .81
    best = next(row for row in curve if row["threshold"] == chosen)
    assert best["false_splits"] == 0 and best["single_reviews"] == 30
    assert next(row for row in curve if row["threshold"] == .41)["false_splits"] == 1
    assert best["false_split_rate"] <= .035 and best["boundary"]["f1"] > 0
    with pytest.raises(ValueError, match="No random single"):
        training.choose_threshold(trainer, [scored_review(0, multi=True)])
    with pytest.raises(ValueError, match="TRAIN-only"):
        training.choose_threshold(trainer, [rows[0] | {"split": "test"}])


def test_nested_source_cv_isolates_every_fit_and_calibration(monkeypatch):
    rows = [scored_review(i, multi=i % 2 == 0, probability=.8 if i % 2 == 0 else .1)
            | {"source": "a" if i < 40 else "b"} for i in range(80)]
    fitting, calibration = [], []
    def fit(examples, recipe):
        fitting.append([r["record_id"] for r in examples])
        return None, {"fixture": True}
    actual = training.choose_threshold
    def choose(api, examples):
        calibration.append([r["record_id"] for r in examples])
        return actual(api, examples)
    monkeypatch.setattr(token, "fit", fit)
    monkeypatch.setattr(training, "predictions", lambda held, model: held)
    monkeypatch.setattr(training, "choose_threshold", choose)
    result = training.cross_validate(trainer, rows, token.RECIPE)
    assert len(fitting) == 25 and len(calibration) == 5
    for i, fold in enumerate(result["folds"]):
        outer_fit = set(fold["fit_review_ids"])
        assert outer_fit.isdisjoint(fold["held_review_ids"])
        assert calibration[i] == fold["fit_review_ids"] == fitting[i * 5 + 4]
        for j, inner in enumerate(fold["inner"]["folds"]):
            assert set(inner["fit_review_ids"]).isdisjoint(inner["held_review_ids"])
            assert set(inner["fit_review_ids"] + inner["held_review_ids"]) == outer_fit
            assert fitting[i * 5 + j] == inner["fit_review_ids"]
    assert result["boundary"]["f1"] == 1 and result["false_split_rate"] == 0


@pytest.fixture(scope="module")
def model_artifact(tmp_path_factory, tokenizer):
    root = tmp_path_factory.mktemp("token-artifact")
    token.configure(token.RECIPE)
    model = token.make_model(token.RECIPE)
    predictor = token.Predictor(model, tokenizer, token.RECIPE)
    boundary = token.artifact_boundary(predictor, root / "weights.safetensors", .9)
    return root, boundary, predictor


def promoted_fixture(data, boundary):
    params = v2_params(data, boundary)
    params["identity"] = params["identity"] | token.library_versions()
    params.update(features=token.FEATURES, candidate_limit=None, m=0,
                  promotion_cv={"boundary": {"tp": 7, "fp": 3, "fn": 3},
                                "single_reviews": 20, "false_splits": 1})
    return params


def test_loading_roundtrip_and_unpromoted_hash_refusal(split_data, model_artifact):  # noqa: F811
    root, boundary, predictor = model_artifact
    path = root / "params.json"
    params = promoted_fixture(split_data, boundary)
    write_json_atomic(path, params)
    loaded, _ = split_stage.load_params(path, split_stage.file_hash(path))
    assert loaded == json.loads(json.dumps(params))
    replay = token.load_predictor(path, loaded["boundary"])
    for text in ("Songs stop. Crashes repeat!", "word " * 200):
        first, second = predictor.probabilities(text), replay.probabilities(text)
        assert first[0].tobytes() == second[0].tobytes() and first[1].tobytes() == second[1].tobytes()
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        split_stage.load_params(path, "0" * 64)
    for promoted in (False, 1, "true", None):
        write_json_atomic(path, params | {"promoted": promoted})
        with pytest.raises(ValueError, match="unpromoted"):
            split_stage.load_params(path, split_stage.file_hash(path))
    bad = copy.deepcopy(params)
    bad["boundary"]["weights_sha256"] = "0" * 64
    write_json_atomic(path, bad)
    with pytest.raises(ValueError, match="weights SHA-256 mismatch"):
        split_stage.load_params(path, split_stage.file_hash(path))


@pytest.mark.parametrize("field,value", [("threshold", float("nan")), ("threshold", True),
                                          ("weights_file", "../weights.safetensors"),
                                          ("tokenizer_sha256", "bad")])
def test_strict_new_boundary_schema(split_data, model_artifact, field, value):  # noqa: F811
    root, boundary, _ = model_artifact
    params = promoted_fixture(split_data, copy.deepcopy(boundary))
    params["boundary"][field] = value
    path = root / "bad-params.json"
    write_json_atomic(path, params)
    with pytest.raises((ValueError, TypeError)):
        split_stage.load_params(path, split_stage.file_hash(path))


def test_failed_cv_and_config_are_refused_before_weights(split_data, model_artifact, monkeypatch):  # noqa: F811
    root, boundary, _ = model_artifact
    params = promoted_fixture(split_data, boundary)
    params["promotion_cv"]["boundary"]["tp"] = 1
    path = root / "failed-cv.json"
    write_json_atomic(path, params)
    with pytest.raises(ValueError, match="CV gates"):
        split_stage.load_params(path, split_stage.file_hash(path))
    bad = copy.deepcopy(boundary)
    bad["config"]["num_hidden_layers"] = 999
    monkeypatch.setattr(token, "make_model", lambda *a, **k: pytest.fail("must reject before allocation"))
    with pytest.raises(ValueError, match="configuration"):
        token.load_predictor(path, bad)


def test_inference_cache_and_stage_snapshot_weights(split_data, model_artifact, monkeypatch):  # noqa: F811
    root, boundary, _ = model_artifact
    params = promoted_fixture(split_data, boundary)
    path = root / "stage-params.json"
    write_json_atomic(path, params)
    pin = split_stage.file_hash(path)
    result = split_stage.run_stage("spotify_90d", Settings(), directory=split_data.directory,
                                   params_path=path, params_sha256=pin, embedder=split_data.encoder)
    assert result["enabled"] and result["group_space"]["accepted"]
    snapshot = split_data.directory / "pass1/split_params.json"
    assert split_stage.load_params(snapshot, pin)[0] == json.loads(json.dumps(params))
    assert token.weight_path(snapshot, boundary).read_bytes() == token.weight_path(path, boundary).read_bytes()
    split_stage.prepare_pass1(split_data.directory, Settings())
    replay = split_stage.run_stage("spotify_90d", Settings(), directory=split_data.directory,
                                   params_path=path, params_sha256=pin, embedder=split_data.encoder)
    assert replay["cuts_by_record"] == result["cuts_by_record"] and replay["cache"]["feature_hits"] > 0


def test_deterministic_fine_tuning_updates_encoder_and_identical_serialized_weights(tokenizer):
    rows = [scored_review(i, multi=i % 2 == 0) for i in range(8)]
    recipe = token.RECIPE | {"epochs": 1}
    first, stats = token.fit(rows, recipe)
    second, _ = token.fit(rows, recipe)
    assert token.weights_bytes(first.model) == token.weights_bytes(second.model)
    assert stats["deterministic"] and stats["threads"] == recipe["threads"]
    baseline = token.make_model(recipe)
    name = "embeddings.word_embeddings.weight"
    assert not np.array_equal(first.model.encoder.state_dict()[name].numpy(), baseline.encoder.state_dict()[name].numpy())
    with pytest.raises(ValueError, match="TRAIN-only"):
        token.fit([rows[0] | {"split": "test"}], recipe)


def test_fingerprint_covers_new_modules(two_sources):  # noqa: F811
    fingerprint = training.identity(trainer, two_sources)
    for name in ("split_token.py", "split_token_train.py"):
        path = Path(token.__file__).with_name(name)
        assert fingerprint["feature_sources"][name] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert fingerprint["token_recipe"] == token.RECIPE and len(fingerprint["initial_encoder_sha256"]) == 64


def test_token_paths_share_production_v2_receipt_and_never_create_v1(tmp_path, monkeypatch):
    production = tmp_path / "production"
    production.mkdir()
    monkeypatch.setattr(trainer, "OUTPUT", production)
    trainer.claim_v2_receipt(production, {"fixture": True})
    original = (production / trainer.V2_RECEIPT).read_bytes()
    for command in ("--train", "--score-test"):
        with pytest.raises(FileExistsError, match="receipt"):
            trainer.main([command, "--boundary-model", "token-v3", "--label", "unused",
                          "--source", "a", "missing", "missing", "missing", "--output-dir", str(tmp_path)])
    assert (production / trainer.V2_RECEIPT).read_bytes() == original
    assert not (production / "test.started.json").exists()


def test_token_test_claims_receipt_before_extraction_and_keeps_interruption(tmp_path, monkeypatch):
    monkeypatch.setattr(trainer, "OUTPUT", tmp_path)
    params = {"features": token.FEATURES, "identity": {}, "boundary": {},
              "test_receipt": (tmp_path / trainer.V2_RECEIPT).resolve().as_posix()}
    monkeypatch.setattr(training, "load_params", lambda *a: (params, "pin"))
    monkeypatch.setattr(training, "identity", lambda *a: {})
    monkeypatch.setattr(trainer, "file_hash", lambda *a: "pin")
    monkeypatch.setattr(token, "load_predictor", lambda *a: None)
    def fail(*a):
        assert (tmp_path / trainer.V2_RECEIPT).exists()
        raise RuntimeError("interrupted before extraction")
    monkeypatch.setattr(training, "source_rows", fail)
    args = NS(output_dir=tmp_path, label="one", params=None, params_sha256=None)
    with pytest.raises(RuntimeError, match="interrupted"):
        training.score_test(trainer, args, [], {}, [], None)
    with pytest.raises(FileExistsError, match="receipt"):
        training.score_test(trainer, args, [], {}, [], None)
    assert not (tmp_path / "test.started.json").exists()


def test_no_word_list_operations_in_new_text_path():
    # Metadata schema validation compares version strings; the text path must not.
    for function in (token.windows, token.gap_labels, token.token_cuts, token.Predictor.probabilities):
        import textwrap
        tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
        for node in ast.walk(tree):
            if isinstance(node, ast.Compare) and any(isinstance(op, (ast.In, ast.Eq)) for op in node.ops):
                assert not any(isinstance(part, ast.Constant) and isinstance(part.value, str)
                               for part in [node.left, *node.comparators])
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and node.func.attr in {"split", "startswith", "find", "replace"}:
                assert not any(isinstance(arg, ast.Constant) and isinstance(arg.value, str) for arg in node.args)


def test_legacy_change16_and_18e_entire_numerical_module_is_unchanged():
    # Measured from the pre-edit split.py snapshot, including the v2 pool and trees.
    payload = ast.dump(ast.parse(inspect.getsource(split))).encode()
    assert hashlib.sha256(payload).hexdigest() == "b53d635cfcc59c88c9ed36858087d5d1cef21e87b11af83ef498f70055db4b2d"


def test_tokenizer_fingerprint_ignores_only_transient_padding_and_truncation(tokenizer):
    before = token.tokenizer_hash(tokenizer)
    tokenizer("word " * 300, truncation=True, max_length=16, padding="max_length")
    assert token.tokenizer_hash(tokenizer) == before
    tokenizer("one two", truncation=False, padding=False)
    assert token.tokenizer_hash(tokenizer) == before


def test_token_artifacts_are_labelled_and_exclusive(tmp_path):
    args = NS(output_dir=tmp_path, label="r9_test")
    paths = training.artifacts(trainer, args)
    trainer.exclusive_json(paths[1], {"keep": True})
    original = paths[1].read_bytes()
    with pytest.raises(FileExistsError, match="never overwritten"):
        training.artifacts(trainer, args)
    assert paths[1].read_bytes() == original
    with pytest.raises(ValueError, match="label"):
        training.artifacts(trainer, NS(output_dir=tmp_path, label="../bad"))
