"""Amendment-1 regressions for precision, model-free validation and shared deployment."""

import copy
import json
import random
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace as NS

import numpy as np
import pytest
from test_pipeline import split_data  # noqa: F401
from test_split_token import model_artifact, promoted_fixture, tokenizer  # noqa: F401

from unwrapathon.config import Settings
from unwrapathon.ingest import split, split_stage
from unwrapathon.ingest import split_token as token
from unwrapathon.ingest import split_token_train as training
from unwrapathon.io import write_json_atomic


def reference_windows(text, tokenizer, recipe):  # noqa: F811
    encoded = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True, truncation=False)
    ids, offsets = encoded["input_ids"], encoded["offset_mapping"]
    capacity = recipe["max_length"] - 2
    ranges, start = [], 0
    while start < len(ids):
        end = min(start + capacity, len(ids))
        ranges.append((start, end))
        if end == len(ids):
            break
        start = end - recipe["overlap"]
    parts = [token.Window([tokenizer.cls_token_id, *ids[a:b], tokenizer.sep_token_id], [], [], [])
             for a, b in ranges]
    excluded = 0
    for gap, word_end in split.word_spans(text)[1:]:
        left = [i for i, (a, b) in enumerate(offsets) if a < b <= gap]
        right = [i for i, (a, b) in enumerate(offsets) if gap <= a < b and a < word_end]
        choices = []
        if left and right:
            l, r = left[-1], right[0]
            choices = [(min(l - a, b - 1 - r), -j, j) for j, (a, b) in enumerate(ranges) if a <= l < r < b]
        if not choices:
            excluded += 1
            continue
        j = max(choices)[2]
        parts[j].gaps.append(gap)
        parts[j].left.append(l - ranges[j][0] + 1)
        parts[j].right.append(r - ranges[j][0] + 1)
    return [part for part in parts if part.gaps], excluded


def test_bisect_windows_match_old_algorithm_on_long_mixed_text(tokenizer):  # noqa: F811
    text = "Café 😀! unbelievably a\u200bb \u200b e\u0301lan\tnaïve\n東京 " * 500
    assert len(split.word_spans(text)) == 4000
    for recipe in (token.RECIPE, token.RECIPE | {"max_length": 32, "overlap": 15}):
        assert token.windows(text, tokenizer, recipe) == reference_windows(text, tokenizer, recipe)


def test_float64_sigmoid_cache_and_threshold_survive_float32_saturation(tokenizer, tmp_path):  # noqa: F811
    import torch

    class Logits(torch.nn.Module):
        def forward(self, *args):
            return torch.tensor([17., 18., 19.])
    assert torch.sigmoid(torch.tensor([17., 18., 19.])).tolist() == [1., 1., 1.]
    predictor = token.Predictor(Logits(), tokenizer, token.RECIPE)
    cache = token.TokenCache(predictor, tmp_path, "precision")
    text = "one two three four"
    try:
        cold, warm = cache.features(text), cache.features(text)
        assert cold.similarities.dtype == warm.similarities.dtype == np.float64
        assert cold.similarities.tobytes() == warm.similarities.tobytes()
        assert np.all(cold.similarities < 1) and len(set(cold.similarities)) == 3
        threshold = 1 - 1e-8
        assert token.token_cuts(text, cold, {"threshold": threshold}) == [14]
        assert token.token_cuts(text, warm, {"threshold": threshold}) == [14]
        assert token.token_cuts(text, cold, {"threshold": training.THRESHOLDS[-1]}) == []
    finally:
        cache.close()


def test_high_region_candidates_resolve_cap_and_keep_lower_ties():
    from test_split_token import scored_review
    from test_train_splitter import trainer

    rows = [scored_review(i, probability=.99) for i in range(30)]
    rows.append(scored_review(30, multi=True, probability=.995))
    chosen, curve = training.choose_threshold(trainer, rows)
    assert chosen == .991
    assert next(r for r in curve if r["threshold"] == chosen)["boundary"]["f1"] == 1
    assert curve[-1]["false_split_rate"] == 0
    rows = [scored_review(i, probability=1.) for i in range(30)]
    assert training.choose_threshold(trainer, rows)[0] == training.THRESHOLDS[-1]


def test_load_params_does_not_construct_transformer(split_data, model_artifact, monkeypatch):  # noqa: F811
    root, boundary, _ = model_artifact
    path = root / "cheap.json"
    params = promoted_fixture(split_data, boundary)
    write_json_atomic(path, params)
    monkeypatch.setattr(token, "make_model", lambda *a, **k: pytest.fail("validation constructed model"))
    monkeypatch.setattr(token, "load_predictor", lambda *a, **k: pytest.fail("validation loaded predictor"))
    assert split_stage.load_params(path, split_stage.file_hash(path))[0] == json.loads(json.dumps(params))


@pytest.mark.parametrize("field", ["torch_version", "transformers_version"])
def test_load_params_refuses_library_drift(split_data, model_artifact, field):  # noqa: F811
    root, boundary, _ = model_artifact
    path = root / "version.json"
    params = promoted_fixture(split_data, boundary)
    params["identity"][field] = "different"
    write_json_atomic(path, params)
    with pytest.raises(ValueError, match="library version"):
        split_stage.load_params(path, split_stage.file_hash(path))


@pytest.mark.parametrize("mutation", ["keys", "shape", "dtype"])
def test_header_validation_refuses_malformed_weights(model_artifact, tmp_path, monkeypatch, mutation):  # noqa: F811
    from safetensors.torch import load_file, save_file

    root, boundary, _ = model_artifact
    state = load_file(str(token.weight_path(root / "params.json", boundary)))
    if mutation == "keys":
        state.pop("head.bias")
    elif mutation == "shape":
        state["head.bias"] = state["head.bias"].repeat(2)
    else:
        state["head.bias"] = state["head.bias"].double()
    path = tmp_path / "weights.safetensors"
    save_file(state, str(path))
    boundary = boundary | {"weights_sha256": split_stage.file_hash(path)}
    monkeypatch.setattr(token, "make_model", lambda *a, **k: pytest.fail("must reject before allocation"))
    with pytest.raises(ValueError, match="keys/shapes/dtypes"):
        token.validate_weights(tmp_path / "params.json", boundary)


def test_nonfinite_weights_deferred_to_predictor(model_artifact, tmp_path):  # noqa: F811
    from safetensors.torch import load_file, save_file

    root, boundary, _ = model_artifact
    state = load_file(str(token.weight_path(root / "params.json", boundary)))
    state["head.bias"][0] = float("nan")
    path = tmp_path / "weights.safetensors"
    save_file(state, str(path))
    boundary = boundary | {"weights_sha256": split_stage.file_hash(path)}
    token.validate_weights(tmp_path / "params.json", boundary)
    with pytest.raises(ValueError, match="Nonfinite"):
        token.load_predictor(tmp_path / "params.json", boundary)


def test_load_and_infer_restore_torch_and_other_rng_state(model_artifact, monkeypatch):  # noqa: F811
    import torch

    root, boundary, _ = model_artifact
    with token.inference_state(token.RECIPE):
        torch.set_num_threads(7)
        torch.use_deterministic_algorithms(False, warn_only=True)
        torch.manual_seed(123)
        before = torch.get_rng_state().clone()
        python_rng, numpy_rng = random.getstate(), copy.deepcopy(np.random.get_state())
        predictor = token.load_predictor(root / "params.json", boundary)
        predictor.probabilities("music stops and crashes repeat")
        def check():
            assert torch.get_num_threads() == 7
            assert not torch.are_deterministic_algorithms_enabled()
            assert torch.is_deterministic_algorithms_warn_only_enabled()
            assert torch.equal(torch.get_rng_state(), before)
            assert random.getstate() == python_rng
            for left, right in zip(np.random.get_state(), numpy_rng, strict=True):
                np.testing.assert_array_equal(left, right)
        check()
        def fail(*args, **kwargs):
            torch.rand(1)
            raise RuntimeError("injected")
        monkeypatch.setattr(predictor.model, "forward", fail)
        with pytest.raises(RuntimeError, match="injected"):
            predictor.probabilities("music stops again")
        check()
        monkeypatch.setattr(token, "make_model", fail)
        with pytest.raises(RuntimeError, match="injected"):
            token.load_predictor(root / "params.json", boundary)
        check()


def test_parallel_cache_misses_are_idempotent_and_wait_for_writers(tmp_path):
    barrier = Barrier(2)
    def predict(text):
        barrier.wait(timeout=10)
        return [4], np.array([.99999998], dtype=np.float64), 0
    def worker():
        cache = token.TokenCache(NS(probabilities=predict), tmp_path, "same")
        try:
            assert cache.db.execute("PRAGMA busy_timeout").fetchone()[0] == 60000
            return cache.features("one two").similarities.tobytes()
        finally:
            cache.close()
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker) for _ in range(2)]
        assert futures[0].result(timeout=30) == futures[1].result(timeout=30)
    cache = token.TokenCache(None, tmp_path, "same")
    try:
        assert cache.db.execute("SELECT COUNT(*) FROM features").fetchone()[0] == 1
        assert cache.features("one two").similarities[0] == .99999998
    finally:
        cache.close()


def test_cache_versions_and_training_only_code_identity(tmp_path, monkeypatch):
    hashes = {"split_token.py": "inference", "split_token_train.py": "training"}
    monkeypatch.setattr(split_stage, "feature_source_hashes", lambda: hashes)
    before = token.inference_identity("pin")
    hashes["split_token_train.py"] = "training-only-change"
    assert token.inference_identity("pin") == before
    calls = []
    def predict(text):
        calls.append(text)
        return [4], [.8], 0
    versions = token.library_versions()
    for field in (None, "torch_version", "transformers_version"):
        current = versions if field is None else versions | {field: "changed"}
        monkeypatch.setattr(token, "library_versions", lambda current=current: current)
        cache = token.TokenCache(NS(probabilities=predict), tmp_path, before)
        try:
            cache.features("one two")
            assert cache.stats["new_texts"] == 1
        finally:
            cache.close()
    assert len(calls) == 3


def test_stage_uses_resolved_default_path_and_restores_state(split_data, model_artifact, monkeypatch):  # noqa: F811
    import shutil

    import torch

    root, boundary, _ = model_artifact
    source = split_stage.cache_dir("splitter") / "params.json"
    params = promoted_fixture(split_data, boundary)
    write_json_atomic(source, params)
    shutil.copyfile(token.weight_path(root / "params.json", boundary), token.weight_path(source, boundary))
    monkeypatch.setattr(split_stage, "PARAMS_SHA256", split_stage.file_hash(source))
    actual, seen = token.load_predictor, []
    def load(path, boundary):
        seen.append(path)
        return actual(path, boundary)
    monkeypatch.setattr(token, "load_predictor", load)
    with token.inference_state(token.RECIPE):
        torch.set_num_threads(6)
        torch.use_deterministic_algorithms(False)
        state = torch.get_rng_state().clone()
        result = split_stage.run_stage("spotify_90d", Settings(), directory=split_data.directory,
                                       embedder=split_data.encoder)
        assert result["enabled"] and seen == [source]
        assert torch.get_num_threads() == 6 and not torch.are_deterministic_algorithms_enabled()
        assert torch.equal(state, torch.get_rng_state())
