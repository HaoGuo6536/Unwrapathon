"""V2 source isolation, cost controls and receipt guards; no real TEST access."""
import ast
import hashlib
import inspect
import json
import shutil
import sqlite3
from itertools import pairwise
from types import SimpleNamespace as NS

import numpy as np
import pytest
from test_pipeline import Encoder, split_data  # noqa: F401
from test_split_strong import fitted_strong  # noqa: F401
from test_train_splitter import development_fixture, trainer

from unwrapathon.config import Settings
from unwrapathon.ingest import split, split_stage
from unwrapathon.io import write_json_atomic, write_jsonl_atomic
from unwrapathon.themes.groups import grouping_algorithm


def v2_params(data, boundary):
    space = split_stage.load_group_inputs(data.directory)[-1]
    digest = split_stage.digest(split_stage.space_payload(space))
    return data.params | {
        "features": trainer.V2_FEATURES, "boundary": boundary, "candidate_limit": split.POOL_LIMIT,
        "promoted": True, "rating_policy": {"rule": "missing-train-mean-v1", "fallback_value": 2.5},
        "space_policy": {"rule": split_stage.SPACE_RULE, "dimension": 32,
                         "grouping_algorithm": grouping_algorithm(),
                         "training_spaces": {s: digest for s in split_stage.V2_SOURCES},
                         "accepted_datasets": list(split_stage.V2_DATASETS),
                         "loso": {s: {"false_splits": 1, "single_reviews": 20,
                                      "boundary": {"tp": 1, "fp": 1, "fn": 2}}
                                  for s in split_stage.V2_SOURCES}},
    }


@pytest.fixture
def two_sources(split_data, tmp_path):  # noqa: F811
    sources = []
    for i, name in enumerate(("one", "two")):
        space = tmp_path / name
        shutil.copytree(split_data.directory, space)
        aspects = tmp_path / "aspects_v2" / name
        rows = []
        for record in split_data.records[i * 2:i * 2 + 2]:
            rows.append({"record_id": record.record_id, "split": "train", "selection_half": "random",
                         "status": "accepted", "points": [{"char_start": 0, "char_end": len(record.content_raw),
                                                              "span": record.content_raw, "polarity": "positive"}]})
        write_jsonl_atomic(aspects / "teacher.jsonl", rows)
        write_jsonl_atomic(aspects / "selection.jsonl", rows)
        sources.append([name, str(aspects), str(space), str(space / "ratings.json")])
    return trainer.source_specs(sources)


def test_multisource_loading_identity_and_each_source_space(two_sources, tmp_path, monkeypatch):
    sources = two_sources
    original = trainer.source_fingerprints(sources)
    assert set(original["sources"]) == {"one", "two"}
    loaded = trainer.load_sources(sources)
    assert [len(s.rows) for s in loaded] == [2, 2]
    calls = []

    def extract(reviews, memo, space, limit, identity, output, **kwargs):
        assert all(r["split"] == "train" for r in reviews)
        calls.append((reviews[0]["source"], space, identity))
        return reviews, 0

    monkeypatch.setattr(trainer, "extract", extract)
    examples, _ = trainer.extract_sources(loaded, "train", None, original, tmp_path)
    assert len(examples) == 4
    for call, source in zip(calls, loaded, strict=True):
        assert call[0] == source.spec.name and call[1] is source.space
        assert call[2][1] == source.spec.name
    for source in sources:
        for path in [source.ratings, source.aspects_dir / "teacher.jsonl", source.aspects_dir / "selection.jsonl",
                     *(source.space_dir / name for name in trainer.GROUP_FILES)]:
            payload = path.read_bytes()
            path.write_bytes(payload + b"\n")
            changed = trainer.source_fingerprints(sources)
            assert changed != original
            other = "one" if source.name == "two" else "two"
            assert changed["sources"][other] == original["sources"][other]
            path.write_bytes(payload)


def test_multisource_duplicate_selection_and_model_mismatch_refused(two_sources):
    first, second = two_sources
    for filename in ("selection.jsonl", "teacher.jsonl"):
        shutil.copyfile(first.aspects_dir / filename, second.aspects_dir / filename)
    with pytest.raises(ValueError, match="Duplicate"):
        trainer.load_sources(two_sources)
    stats = json.loads((second.space_dir / "embed_stats.json").read_text())
    write_json_atomic(second.space_dir / "embed_stats.json", stats | {"model_used": "other"})
    with pytest.raises(ValueError, match="one embedding model"):
        trainer.source_fingerprints(two_sources)


def test_steam_missing_rule_training_runtime_and_polarity_share_policy(two_sources):
    loaded = trainer.load_sources(two_sources)[0]
    rid = loaded.rows[0]["record_id"]
    loaded.records[rid] = loaded.records[rid].model_copy(update={"source_type":
        type(loaded.records[rid].source_type)("steam")})
    loaded.ratings[rid] = 5  # Even a stray number must not reinterpret a Steam vote.
    reviews, mapping = trainer.source_reviews(loaded, "train")
    assert mapping["selected_reviews"] == 2 and mapping["failed_excluded"] == 0
    assert next(r for r in reviews if r["record_id"] == rid)["rating"] is None
    reviews[1]["rating"] = 2
    policy = trainer.training_rating_policy(reviews)
    assert policy["fallback_value"] == 2
    expected = trainer.impute_reviews(reviews, policy)
    values, stats = split_stage.rating_values(list(loaded.records.values()), loaded.ratings,
                                              {"rating_policy": policy, "polarity": {"mean": [4.]}})
    assert values[rid] == expected[0]["rating"] == 2
    assert stats["missing"] >= 1
    from unwrapathon.themes import polarity
    assert polarity.rating_values is split_stage.rating_values
    assert trainer.training_rating_policy([r | {"rating": None} for r in reviews])["fallback_value"] == 3
    with pytest.raises(ValueError, match="TRAIN-only"):
        trainer.training_rating_policy([reviews[0] | {"split": "test"}])


@pytest.mark.parametrize("dataset", split_stage.V2_DATASETS)
def test_v2_space_acceptance_seen_and_unseen_logged(split_data, fitted_strong, dataset):  # noqa: F811
    params = v2_params(split_data, fitted_strong)
    seen = dataset == "spotify_90d"
    if not seen:
        params["space_policy"]["training_spaces"] = {s: "0" * 64 for s in split_stage.V2_SOURCES}
    write_json_atomic(split_data.path, params)
    result = split_stage.run_stage(dataset, Settings(), directory=split_data.directory,
                                   params_path=split_data.path, params_sha256=split_stage.file_hash(split_data.path),
                                   embedder=split_data.encoder)
    assert result["enabled"]
    assert result["group_space"]["seen_in_training"] is seen
    assert result["group_space"]["accepted"]
    stored = json.loads((split_data.directory / "split_stats.json").read_text())
    assert stored["group_space"] == result["group_space"]
    assert len(stored["group_space"]["group_space_sha256"]) == 64


def test_v2_transfer_failure_and_unknown_runtime_space_refused(split_data, fitted_strong):  # noqa: F811
    params = v2_params(split_data, fitted_strong)
    params["space_policy"]["loso"]["steam_games"]["false_splits"] = 2
    write_json_atomic(split_data.path, params)
    with pytest.raises(ValueError, match="transfer"):
        split_stage.load_params(split_data.path, split_stage.file_hash(split_data.path))
    params = v2_params(split_data, fitted_strong)
    write_json_atomic(split_data.path, params)
    result = split_stage.run_stage("unregistered", Settings(), directory=split_data.directory,
                                   params_path=split_data.path, params_sha256=split_stage.file_hash(split_data.path),
                                   embedder=split_data.encoder)
    assert not result["enabled"] and not result["group_space"]["accepted"]
    assert not split_data.encoder.calls


def test_pool_is_deterministic_bounded_nonlexical_and_coverage_aware():
    rng = np.random.default_rng(42)
    text = " ".join(f"word{i}" + ("." if i % 7 == 0 else "") for i in range(50))
    tokens = split.TokenStates(np.array(split.word_spans(text)), rng.normal(size=(50, 8)).astype(np.float32))
    first, excluded = split.pooled_gaps(text, tokens)
    assert len(first) == split.POOL_LIMIT == 8 and excluded == 0
    assert split.POOLED_VERSION == "18e_fast8sp_float32_v1"
    assert split.pooled_gaps(text, tokens) == (first, excluded)
    indices = {q: i for i, (q, _) in enumerate(split.word_spans(text))}
    assert all(indices[b] - indices[a] > 2 for a, b in pairwise(first))
    truncated = split.TokenStates(tokens.offsets[:5], tokens.vectors[:5])
    assert split.pooled_gaps(text, truncated)[1] == 45
    # Recover the unchanged student ranking by successive top-k set differences.
    ranked, previous = [], set()
    for k in range(1, len(tokens.offsets)):
        current = set(split.student_gaps(text, k))
        ranked.extend(current - previous)
        previous = current
    expected = []
    for gap in ranked:
        if len(expected) < 8 and all(abs(indices[gap] - indices[q]) > 2 for q in expected):
            expected.append(gap)
    assert first == sorted(expected)
    assert split.pooled_gaps(text, split.TokenStates(tokens.offsets, -tokens.vectors)) == (first, excluded)
    assert all(q < tokens.offsets[5, 0] for q in split.pooled_gaps(text, truncated)[0])


def test_v2_runtime_projection_is_float32_deterministic_and_no_disk_cls(split_data, fitted_strong, tmp_path):  # noqa: F811
    space = split_stage.load_group_inputs(split_data.directory)[-1]
    text = split_data.records[0].content
    cache = split_stage.SplitCache(split_data.encoder, tmp_path / "runtime")
    projection = split_stage.digest([split.POOL_LIMIT, split_stage.space_payload(space), fitted_strong])
    try:
        first = cache.features(text, space, split.POOL_LIMIT, ["fixture"], split.POOLED_VERSION, fitted_strong,
                               projection_sha256=projection)
        assert first.matrix.dtype == np.float32 and first.gains.dtype == np.float32
        assert cache.db.execute("SELECT count(*) FROM vectors").fetchone()[0] == 0
        calls = list(split_data.encoder.calls)
        second = cache.features(text, space, split.POOL_LIMIT, ["fixture"], split.POOLED_VERSION, fitted_strong,
                                projection_sha256=projection)
        assert split_data.encoder.calls == calls
        for name, value in split.feature_arrays(first).items():
            np.testing.assert_array_equal(value, split.feature_arrays(second)[name])
        tokens = split_stage.token_states(text, split_data.encoder)
        full = split.pooled_gap_features(text, split.TextMemo(split_data.encoder), space, tokens)
        np.testing.assert_array_equal(split.boundary_probabilities(full, fitted_strong),
                                      split.boundary_probabilities(first, fitted_strong))
        changed = fitted_strong | {"threshold": .7}
        cache.features(text, space, split.POOL_LIMIT, ["fixture"], split.POOLED_VERSION, changed,
                       projection_sha256=split_stage.digest([split.POOL_LIMIT, split_stage.space_payload(space), changed]))
        assert cache.stats["token_forward_passes"] == 2
    finally:
        cache.close()
    with sqlite3.connect(tmp_path / "runtime/encodings.sqlite") as db:
        assert db.execute("SELECT count(*) FROM features").fetchone()[0] == 2


def test_v2_receipt_refuses_all_labels_train_and_score_without_touching_v1(tmp_path, monkeypatch):
    monkeypatch.setattr(trainer, "OUTPUT", tmp_path)
    args = NS(output_dir=tmp_path, label="one", params=tmp_path / "p.json", params_sha256="0" * 64)
    params = {"features": trainer.V2_FEATURES, "identity": {},
              "test_receipt": (tmp_path / trainer.V2_RECEIPT).resolve().as_posix()}
    monkeypatch.setattr(trainer, "load_params", lambda *a: (params, "0" * 64))
    def interrupted(*a):
        assert (tmp_path / trainer.V2_RECEIPT).exists()
        raise RuntimeError("interrupted before TEST extraction")
    monkeypatch.setattr(trainer, "extract_sources", interrupted)
    with pytest.raises(RuntimeError, match="interrupted"):
        trainer.score_sources(args, [], {}, [], None)
    original = (tmp_path / trainer.V2_RECEIPT).read_bytes()
    for mode in ("--train", "--score-test"):
        with pytest.raises(FileExistsError, match="receipt"):
            trainer.main([mode, "--label", "another", "--output-dir", str(tmp_path),
                          "--source", "missing", "missing", "missing", "missing"])
    with pytest.raises(FileExistsError):
        trainer.claim_v2_receipt(tmp_path, {})
    assert (tmp_path / trainer.V2_RECEIPT).read_bytes() == original
    assert not (tmp_path / "test.started.json").exists()


def test_labels_preserve_artifacts_and_v1_test_is_retired(tmp_path, monkeypatch):
    # Isolated from the production root, whose real v2 receipt would raise first.
    monkeypatch.setattr(trainer, "OUTPUT", tmp_path)
    args = NS(output_dir=tmp_path, label="fresh")
    paths = trainer.v2_artifacts(args)
    trainer.exclusive_json(paths[0], {"keep": True})
    original = paths[0].read_bytes()
    with pytest.raises(FileExistsError):
        trainer.v2_artifacts(args)
    with pytest.raises(FileExistsError):
        trainer.exclusive_json(paths[0], {"keep": False})
    assert paths[0].read_bytes() == original
    for label in ("../escape", "", "a/b", "é"):
        with pytest.raises(ValueError, match="label"):
            trainer.v2_artifacts(NS(output_dir=tmp_path, label=label))
    with pytest.raises(ValueError, match="retired"):
        trainer.main(["--score-test", "--output-dir", str(tmp_path)])


def test_source_folds_loso_and_stricter_inner_calibration(monkeypatch):
    reviews = [r | {"source": "one" if i < 30 else "two"} for i, r in enumerate(development_fixture())]
    for train, held in trainer.source_folds(reviews, 5):
        assert set(train).isdisjoint(held)
        assert {reviews[i]["source"] for i in train} == {"one", "two"}
        assert {reviews[i]["source"] for i in held} == {"one", "two"}
    actual = trainer.choose_margin
    caps, fits = [], []
    monkeypatch.setattr(trainer, "STRONG_GRID", trainer.STRONG_GRID[:1])
    monkeypatch.setattr(trainer, "STRONG_THRESHOLDS", [.5])
    monkeypatch.setattr(trainer, "strong_projections", lambda f: {})
    monkeypatch.setattr(trainer, "fit_strong_boundary", lambda *a, **k: {})
    monkeypatch.setattr(trainer, "predict_reviews", lambda rows, model: [r["labels"] * .8 + .1 for r in rows])
    def margin(*a, **k):
        caps.append(k["max_rate"])
        return actual(*a, **k)
    def fit(rows, recipe):
        fits.append({r["source"] for r in rows})
        return {}
    monkeypatch.setattr(trainer, "choose_margin", margin)
    monkeypatch.setattr(trainer, "fit_recipe", fit)
    result = trainer.loso_cv(reviews)
    assert fits == [{"two"}, {"one"}] and caps == [.035, .035]
    for row in result.values():
        assert row["boundary"]["recall"] == 1 and row["cut_share"] == .5
        assert row["cut_reviews"] * 2 == row["held_reviews"] and row["passed"]
        assert set(row["fit_review_ids"]).isdisjoint(row["held_review_ids"])
        for inner in row["inner"]["folds"]:
            assert set(inner["fit_review_ids"] + inner["held_review_ids"]) == set(row["fit_review_ids"])
    with pytest.raises(ValueError, match="TRAIN-only"):
        trainer.source_folds([reviews[0] | {"split": "test"}], 4)
    monkeypatch.setattr(trainer, "predict_reviews", lambda rows, model: [np.zeros(len(r["labels"])) for r in rows])
    for row in trainer.loso_cv(reviews).values():
        assert row["boundary"]["recall"] == row["cut_share"] == row["false_split_rate"] == 0
        assert not row["passed"]


@pytest.mark.parametrize("hit", [False, True])
def test_ceiling_is_registered_before_features_and_stops_early(tmp_path, monkeypatch, hit):
    text = " ".join(f"w{i}" for i in range(80))
    words = split.word_spans(text)
    review = {"split": "train", "content": text, "boundaries": [words[40 if hit else 1][0]]}
    monkeypatch.setattr(trainer, "OUTPUT", tmp_path)
    monkeypatch.setattr(trainer, "source_reviews", lambda *a: ([review], {}))
    monkeypatch.setattr(trainer, "token_states", lambda *a: split.TokenStates(np.array(words), np.zeros((80, 2))))
    args = NS(output_dir=tmp_path, label="ceiling")
    path = tmp_path / "candidate_registration_v2_ceiling.json"
    def extraction(*a):
        assert json.loads(path.read_text())["passed"] is True
        raise RuntimeError("features reached only after registration")
    monkeypatch.setattr(trainer, "extract_sources", extraction)
    with pytest.raises(RuntimeError if hit else ValueError, match="registration" if hit else "before feature extraction"):
        trainer.train_sources(args, [], {}, [None], NS(embedder=None))
    assert json.loads(path.read_text())["passed"] is hit
    assert not (tmp_path / "params_v2_ceiling.json").exists()
    with pytest.raises(FileExistsError):
        trainer.train_sources(args, [], {}, [None], NS(embedder=None))
    with pytest.raises(ValueError, match="TRAIN-only"):
        trainer.pool_ceiling([review | {"split": "test"}], None)


@pytest.mark.parametrize("promoted", [False, 1, "true", None])
def test_v2_requires_literal_true_promotion(split_data, fitted_strong, promoted):  # noqa: F811
    params = v2_params(split_data, fitted_strong) | {"promoted": promoted}
    write_json_atomic(split_data.path, params)
    with pytest.raises(ValueError, match="transfer"):
        split_stage.load_params(split_data.path, split_stage.file_hash(split_data.path))


@pytest.mark.parametrize("version,limit,accepted", [
    ("9bc_v2", 6, False), ("9bc_v2", 8, True), ("9bc_v2", 16, True), ("9bc_v2", 32, True),
    ("9bc_v2", None, True), (split.STRONG_VERSION, 6, False), (split.STRONG_VERSION, 8, False),
    (split.STRONG_VERSION, None, True), (split.POOLED_VERSION, 6, False),
    (split.POOLED_VERSION, None, False), (split.POOLED_VERSION, 16, False), (split.POOLED_VERSION, 8, True)])
def test_candidate_limits_are_version_specific(split_data, fitted_strong, version, limit, accepted):  # noqa: F811
    params = v2_params(split_data, fitted_strong)
    space = split_stage.space_payload(split_stage.load_group_inputs(split_data.directory)[-1])
    params.update(features={"version": version}, candidate_limit=limit,
                  group_space=space, group_space_sha256=split_stage.digest(space))
    if version == "9bc_v2":
        params["boundary"] = split_data.params["boundary"]
    write_json_atomic(split_data.path, params)
    if accepted:
        assert split_stage.load_params(split_data.path, split_stage.file_hash(split_data.path))[0] == params
    else:
        with pytest.raises(ValueError):
            split_stage.load_params(split_data.path, split_stage.file_hash(split_data.path))


@pytest.mark.parametrize("version", ["9bc_v2", split.STRONG_VERSION])
def test_extra_policy_cannot_bypass_legacy_exact_space(split_data, fitted_strong, version):  # noqa: F811
    params = v2_params(split_data, fitted_strong)
    space = split_stage.load_group_inputs(split_data.directory)[-1]
    params.update(features={"version": version}, group_space={"different": True})
    result = split_stage.check_group_space(params, space, "spotify_90d")
    assert result["rule"] == "legacy-exact-space" and not result["accepted"]


@pytest.mark.parametrize("bad", [{"tp": 0, "fp": 0, "fn": 10, "recall": 1},
                                  {"tp": 1.5, "fp": 0, "fn": 1}, {"tp": True, "fp": 0, "fn": 1}])
def test_loso_validation_recomputes_positive_recall(split_data, fitted_strong, bad):  # noqa: F811
    params = v2_params(split_data, fitted_strong)
    params["space_policy"]["loso"]["steam_games"]["boundary"] = bad
    write_json_atomic(split_data.path, params)
    with pytest.raises(ValueError, match="transfer"):
        split_stage.load_params(split_data.path, split_stage.file_hash(split_data.path))


def test_production_receipt_fences_scratch_and_scoring_requires_production(tmp_path, monkeypatch):
    production = tmp_path / "production"
    production.mkdir()
    monkeypatch.setattr(trainer, "OUTPUT", production)
    args = NS(output_dir=tmp_path)
    with pytest.raises(ValueError, match="production"):
        trainer.score_sources(args, [], {}, [], None)
    command = ["--label", "scratch", "--output-dir", str(tmp_path), "--source", "a", "a", "a", "a"]
    with pytest.raises(ValueError, match="production"):
        trainer.main(["--score-test", *command])
    trainer.claim_v2_receipt(production, {"keep": True})
    for mode in ("--score-test", "--train"):
        with pytest.raises(FileExistsError, match="receipt"):
            trainer.main([mode, *command])
        with pytest.raises(FileExistsError, match="receipt"):
            trainer.main([mode, "--output-dir", str(tmp_path)])
    assert not (tmp_path / trainer.V2_RECEIPT).exists()
    assert not (tmp_path / "v2.active.json").exists()


@pytest.mark.parametrize("flag", ["--input-dir", "--space-dir", "--aspects-dir", "--ratings"])
def test_source_rejects_single_source_flags(tmp_path, capsys, flag):
    with pytest.raises(SystemExit) as exc:
        trainer.main(["--train", "--source", "a", "a", "a", "a", flag, "ignored", "--output-dir", str(tmp_path)])
    assert exc.value.code == 2 and "cannot be combined" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())


def test_v2_fingerprint_covers_every_v1_module(two_sources):
    assert trainer.fingerprints(two_sources[0])["source"] == trainer.source_fingerprints(two_sources)["source"]


def test_runtime_hashes_space_and_model_once(split_data, fitted_strong, monkeypatch):  # noqa: F811
    params = v2_params(split_data, fitted_strong)
    write_json_atomic(split_data.path, params)
    original, calls = split_stage.digest, []
    def digest(value):
        if isinstance(value, list) and len(value) == 3 and value[-1] == params["boundary"]:
            calls.append(value)
        return original(value)
    monkeypatch.setattr(split_stage, "digest", digest)
    result = split_stage.run_stage("spotify_90d", Settings(), directory=split_data.directory,
                                   params_path=split_data.path, params_sha256=split_stage.file_hash(split_data.path),
                                   embedder=split_data.encoder)
    assert result["enabled"] and result["cache"]["token_forward_passes"] > 1 and len(calls) == 1


def test_named_cases_are_reported_per_source_never_gates(tmp_path, monkeypatch):
    monkeypatch.setattr(trainer, "OUTPUT", tmp_path)
    params = {"features": trainer.V2_FEATURES, "identity": {}, "boundary": {}, "polarity": {}, "m": 0,
              "rating_policy": {}, "test_receipt": (tmp_path / trainer.V2_RECEIPT).resolve().as_posix()}
    monkeypatch.setattr(trainer, "load_params", lambda *a: (params, "pin"))
    monkeypatch.setattr(trainer, "file_hash", lambda *a: "pin")
    monkeypatch.setattr(trainer, "source_fingerprints", lambda *a: {})
    monkeypatch.setattr(trainer, "extract_sources", lambda *a: ([{"source": s} for s in ("a", "b")], {}))
    monkeypatch.setattr(trainer, "impute_reviews", lambda rows, policy: rows)
    monkeypatch.setattr(trainer, "evaluate", lambda *a: {"boundary": {"f1": .7}, "single_reviews": 20,
                                                       "false_split_rate": .05})
    monkeypatch.setattr(trainer, "synthetic_joins", lambda *a: ([{"content": "one two", "join": 4,
                                                               "punctuation": False}], {}))
    monkeypatch.setattr(trainer, "token_states", lambda *a: None)
    monkeypatch.setattr(trainer, "pooled_gap_features", lambda *a: None)
    monkeypatch.setattr(trainer, "cut_offsets", lambda text, *a: [4] if text == "one two" else [])
    sources = [NS(spec=NS(name=s), space=None, memberships={}) for s in ("a", "b")]
    result = trainer.score_sources(NS(output_dir=tmp_path, label="report", params=None, params_sha256=None),
                                   [], {}, sources, NS(embedder=None))
    assert result["pooled_boundary_checks_passed"]
    assert len(result["named"]) == 4 and {r["source"] for r in result["named"]} == {"a", "b"}
    assert any(not r["passed"] for r in result["named"])


def test_legacy_pin_and_change16_numerical_implementations_are_identical():
    # Measured from the preserved attempt-1 baseline, before successor edits.
    tree = ast.parse(inspect.getsource(split))
    unchanged = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))
                 and node.name not in ("pooled_gaps", "pooled_gap_features")]
    payload = ast.dump(ast.Module(body=unchanged, type_ignores=[])).encode()
    assert hashlib.sha256(payload).hexdigest() == "c729290027eeb202d78b6e75fdf04a7fa8244e9e9b3c360f5730ba21aca2aeb6"
    assert split_stage.PARAMS_SHA256 == "5026fc380f565e5d6f4bd8c8260f01d774ff40e77ca44a2f5ed5047f543a3765"
    assert split.STRONG_VERSION == "16a_multiscale_v1"
