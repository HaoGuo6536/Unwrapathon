"""Two-pass orchestration, provenance and offline fake-client integration."""

import json
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from test_run_artifact import load_script, make_dataset

from unwrapathon.config import Settings
from unwrapathon.contracts import RawItem, Theme
from unwrapathon.embed.model import ENCODING_SCHEME
from unwrapathon.embed.stage import embedding_sha256
from unwrapathon.ingest import split_stage
from unwrapathon.ingest.ingest import ingest
from unwrapathon.ingest.segment import segment
from unwrapathon.ingest.split import GapFeatures, fit_boundary, fit_polarity
from unwrapathon.io import read_jsonl, write_json_atomic, write_jsonl_atomic
from unwrapathon.paths import processed_dir
from unwrapathon.themes.groups import ThemeGroup, group_inputs, grouping_algorithm


class Encoder:
    model_name = "toy"
    encoding_scheme = ENCODING_SCHEME
    dim = 32

    def __init__(self):
        self.calls = []

    def load(self):
        pass

    def encode(self, texts):
        self.calls.extend(texts)
        rows = []
        for text in texts:
            first = sum(w.strip(".,") in {"songs", "melodies", "music"} for w in text.split())
            second = sum(w.strip(".,") in {"crashes", "freezes", "broken"} for w in text.split())
            row = np.zeros(32, dtype=np.float32)
            row[:2] = [first or int(not second), second]
            rows.append(row / np.linalg.norm(row))
        return np.asarray(rows, dtype=np.float32).reshape(len(texts), 32)


def fixture_params(path):
    rng = np.random.default_rng(42)
    gains = np.tile([-.5, -.25, 0., .5, .75, 1.], 32)
    features = GapFeatures(np.arange(len(gains)), gains, np.zeros(len(gains)),
                           rng.normal(size=(len(gains), 32)))
    params = {"features": {"version": "9bc_v2"}, "identity": {"model_name": "toy", "encoding_scheme": ENCODING_SCHEME},
              "boundary": fit_boundary(features, (gains >= .5).astype(int)),
              "polarity": fit_polarity(rng.normal(size=(80, 32)), np.tile([1., 5.], 40),
                                       np.tile(["negative", "positive"], 40)),
              "candidate_limit": 8, "m": .28, "membership_snapshot": "fixture"}
    write_json_atomic(path, params)
    return params, split_stage.file_hash(path)


@pytest.fixture
def split_data(tmp_path, monkeypatch):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    directory = processed_dir("split_test")
    texts = ["songs melodies music crashes freezes broken",
             "thank you to the devs for the help. app is working once again",
             "songs melodies music songs melodies music", "crashes freezes broken crashes freezes broken"]
    raw = [RawItem(source_type="app_store", source_uri=f"https://example.test/{i}", external_id=str(i),
                   author_hash="a", text=text, source_timestamp=i,
                   metadata={"score": 5, "adapter_version": "1", "fetched_at": 0})
           for i, text in enumerate(texts)]
    records = ingest(raw).records
    for record in records:
        record.blocks = segment(record)
    write_jsonl_atomic(directory / "records.jsonl", records)
    encoder = Encoder()
    ids = [r.blocks[0].block_id for r in records]
    # Zero corpus mean, orthogonal directions, so the fitted toy gain is analytic.
    emb = np.zeros((4, 32), dtype=np.float32)
    emb[:, :2] = [[-1, 0], [0, -1], [1, 0], [0, 1]]
    np.save(directory / "block_embeddings.npy", emb)
    (directory / "block_ids.txt").write_text("\n".join(ids) + "\n", encoding="utf-8")
    themes = [Theme(theme_id=f"t{i}", member_block_ids=[ids[i + 2]], member_record_ids=[records[i + 2].record_id])
              for i in range(2)]
    groups = [ThemeGroup(group_id=f"g{i}", theme_ids=[f"t{i}"]) for i in range(2)]
    write_jsonl_atomic(directory / "themes.jsonl", themes)
    write_jsonl_atomic(directory / "labels.jsonl", [])
    write_jsonl_atomic(directory / "groups.jsonl", groups)
    write_json_atomic(directory / "group_stats.json", {"inputs": group_inputs(directory),
                                                       "algorithm": grouping_algorithm()})
    write_json_atomic(directory / "embed_stats.json", {"model_used": "toy", "encoding_scheme": ENCODING_SCHEME,
                                                       "embedding_sha256": embedding_sha256(emb, ids)})
    write_json_atomic(directory / "ratings.json", {r.record_id: 5 for r in records})
    write_json_atomic(directory / "dataset.json", {"source_type": "app_store"})
    path = tmp_path / "params.json"
    params, pin = fixture_params(path)
    from unwrapathon.ingest.split import TokenStates, word_spans
    monkeypatch.setattr(split_stage, "token_states", lambda text, _: TokenStates(
        np.array(word_spans(text)), encoder.encode([text[a:b] for a, b in word_spans(text)])))
    return SimpleNamespace(directory=directory, records=records, params=params, path=path, pin=pin, encoder=encoder)


def do_split(data):
    return split_stage.run_stage("split_test", Settings(), params_path=data.path,
                                 params_sha256=data.pin, embedder=data.encoder)


def test_pass_names_and_ranges():
    runner = load_script("run_pipeline")
    assert runner.STAGES == ("ingest", "embed", "themes", "label", "group", "split", "embed2", "themes2",
                             "temporal", "label2", "purity", "group2", "report", "unwrapped")
    assert runner.SINGLE_STAGES[-2:] == ("report", "unwrapped")
    assert runner.stage_range("group", "themes2") == ("group", "split", "embed2", "themes2")
    assert runner.stage_range("temporal", "report") == ("temporal", "label2", "purity", "group2", "report")
    assert runner.stage_range("themes2", "label2", no_split=True) == ("themes", "temporal", "label")
    with pytest.raises(ValueError):
        runner.stage_range("themes2", "themes")


@pytest.mark.parametrize("reason", ["disabled", "missing", "mismatch"])
def test_runner_single_pass_fallback(tmp_path, monkeypatch, reason):
    directory = make_dataset(tmp_path, monkeypatch)
    runner = load_script("run_pipeline")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    calls = []
    monkeypatch.setattr(runner, "run_one", lambda stage, *a, **kw: calls.append(stage))
    options = ["--no-split"] if reason == "disabled" else ["--split-params", str(tmp_path / "missing.json")]
    if reason == "mismatch":
        path = tmp_path / "wrong.json"
        path.write_text("{}", encoding="utf-8")
        options = ["--split-params", str(path)]
    assert runner.main(["--dataset", "fixture", "--offline", *options]) == 0
    assert calls == list(runner.SINGLE_STAGES)
    from unwrapathon.report.run_artifact import build_run
    fallbacks = build_run("fixture").meta.fallbacks
    assert any("FALLBACK: split:" in message and "single-pass" in message for message in fallbacks)
    if reason == "disabled":
        assert any("--no-split" in message for message in fallbacks)
    assert not (directory / "pass1").exists()


def test_runner_default_sequence_and_cross_pass_resume(split_data, monkeypatch):
    runner = load_script("run_pipeline")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    calls = []
    monkeypatch.setattr(runner, "run_one", lambda stage, *a, **kw: calls.append(stage) or {"enabled": True})
    options = ["--dataset", "split_test", "--offline", "--split-params", str(split_data.path),
               "--split-params-sha256", split_data.pin]
    assert runner.main(options) == 0
    assert calls == list(runner.STAGES)
    calls.clear()
    assert runner.main([*options, "--from", "group", "--until", "themes2"]) == 0
    assert calls == ["group", "split", "embed2", "themes2"]
    calls.clear()
    write_json_atomic(split_data.directory / "split_stats.json", {"enabled": True})
    assert runner.main([*options, "--from", "themes2", "--until", "group2"]) == 0
    assert calls == ["themes2", "temporal", "label2", "purity", "group2"]


def test_runner_skips_second_clustering_after_group_fallback(split_data, monkeypatch):
    runner = load_script("run_pipeline")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    calls = []
    def run(stage, *a, **kw):
        calls.append(stage)
        if stage == "split":
            (split_data.directory / "groups.jsonl").unlink()
            return do_split(split_data)
    monkeypatch.setattr(runner, "run_one", run)
    assert runner.main(["--dataset", "split_test", "--from", "split", "--offline",
                        "--split-params", str(split_data.path), "--split-params-sha256", split_data.pin]) == 0
    assert calls == ["split", "temporal", "label2", "purity", "group2", "report", "unwrapped"]


def test_snapshot_and_replay(split_data):
    before = {name: (split_data.directory / name).read_bytes() for name in split_stage.PROVENANCE
              if (split_data.directory / name).exists()}
    first = do_split(split_data)
    assert first["enabled"] and first["cuts"] == 1
    for name, payload in before.items():
        assert (split_data.directory / "pass1" / name).read_bytes() == payload
    calls = list(split_data.encoder.calls)
    assert do_split(split_data) == first
    assert split_data.encoder.calls == calls
    split_stage.prepare_pass1(split_data.directory, Settings())
    assert not (split_data.directory / "split_manifest.json").exists()
    second = do_split(split_data)
    assert second["cuts"] == first["cuts"]
    assert second["cache"]["feature_hits"] == len(split_data.records)
    assert split_data.encoder.calls == calls


@pytest.mark.parametrize("name", ["groups.jsonl", "labels.jsonl", "group_stats.json"])
def test_missing_group_inputs_are_nonmutating_fallback(split_data, name):
    (split_data.directory / name).unlink()
    original = (split_data.directory / "records.jsonl").read_bytes()
    stats = do_split(split_data)
    assert not stats["enabled"] and stats["fallbacks"]
    assert (split_data.directory / "records.jsonl").read_bytes() == original
    assert not (split_data.directory / "pass1").exists()


@pytest.mark.parametrize("change", ["missing", "name", "version", "parameters", "corpus"])
def test_split_refuses_foreign_group_algorithm_without_cutting(split_data, change):
    directory = split_data.directory
    stats = json.loads((directory / "group_stats.json").read_text())
    if change == "missing":
        del stats["algorithm"]
    elif change == "parameters":
        stats["algorithm"]["parameters"]["tau_group"] = .74
    elif change == "corpus":
        matrix = np.load(directory / "block_embeddings.npy", allow_pickle=False)
        matrix[0] *= -1
        np.save(directory / "block_embeddings.npy", matrix)
    else:
        stats["algorithm"][change] = "another_algorithm_generation"
    write_json_atomic(directory / "group_stats.json", stats)
    original = (directory / "records.jsonl").read_bytes()
    with pytest.raises(ValueError, match="mismatch"):
        split_stage.load_group_inputs(directory)
    result = do_split(split_data)
    assert not result["enabled"]
    assert any("FALLBACK: split:" in message and "single-pass" in message for message in result["fallbacks"])
    assert (directory / "records.jsonl").read_bytes() == original
    assert not (directory / "pass1").exists() and not split_data.encoder.calls


def test_split_rejects_hash_mismatch(split_data):
    stats = json.loads((split_data.directory / "embed_stats.json").read_text())
    stats["embedding_sha256"] = "0" * 64
    write_json_atomic(split_data.directory / "embed_stats.json", stats)
    with pytest.raises(ValueError, match="embedding_sha256 mismatch"):
        do_split(split_data)


def test_pass2_real_embed_cache_and_polarity_stage(split_data, monkeypatch):
    from unwrapathon.embed import stage as embed
    from unwrapathon.themes import stage as themes
    monkeypatch.setattr(embed, "Embedder", lambda **_: split_data.encoder)
    settings = replace(Settings(), min_records=1)
    # Warm production cache for the original block texts without altering the
    # analytic pass-1 vectors used by this fitted splitter fixture.
    from unwrapathon.embed.cache import EmbeddingCache
    cache = EmbeddingCache("toy")
    record_emb = cache.get_or_encode([r.content for r in split_data.records], split_data.encoder)
    from unwrapathon.ingest.near_dupe import mark_near_duplicates
    mark_near_duplicates(split_data.records, record_emb)
    write_jsonl_atomic(split_data.directory / "records.jsonl", split_data.records)
    assert do_split(split_data)["cuts"] == 1
    split_data.encoder.calls.clear()
    result = embed.run_stage("split_test", settings, embed_model="toy")
    assert result["new_vectors"] == 2
    assert len(split_data.encoder.calls) == 2
    monkeypatch.setattr(themes, "cluster_round0", lambda emb, *a, **kw: np.arange(len(emb)))
    meta = themes.run_stage("split_test", settings, polarity_postpass=True)
    assert "pass1" in meta["polarity"] and "after" in meta["polarity"]
    assert meta["embedding_sha256"] == result["embedding_sha256"]
    assert not any("--no-split" in m for m in meta["fallbacks"])
    assert read_jsonl(split_data.directory / "themes.jsonl", Theme)


def test_report_mismatch_still_fails(tmp_path, monkeypatch):
    directory = make_dataset(tmp_path, monkeypatch)
    write_json_atomic(directory / "embed_stats.json", {"embedding_sha256": "a" * 64})
    write_json_atomic(directory / "themes_meta.json", {"embedding_sha256": "b" * 64})
    from unwrapathon.report.stage import run_stage
    with pytest.raises(ValueError, match="embedding_sha256 mismatch"):
        run_stage("fixture")
    assert not (directory / "run.json").exists()


def test_pipeline_label_to_report_with_fake_client(split_data, monkeypatch):
    import re

    from test_label import Fake, gemini

    from unwrapathon.embed import stage as embed
    from unwrapathon.embed.cache import EmbeddingCache
    from unwrapathon.ingest.near_dupe import mark_near_duplicates
    from unwrapathon.report.run_artifact import RunArtifact
    from unwrapathon.themes import stage as themes

    class Client(Fake):
        def take(self, route, kwargs):
            self.calls.append((route, kwargs))
            text = kwargs["contents"]
            citations = [{"record_id": rid, "quote": quote} for rid, quote in
                         re.findall(r'<record id="([^"]+)">(.*?)</record>', text, flags=re.DOTALL)]
            label = "crashes" if citations and "crashes" in citations[0]["quote"] else "music"
            return gemini({"label": label, "summary": label, "citations": citations[:3], "confidence": .5})

    fake = Client()
    runner = load_script("run_pipeline")
    settings = replace(Settings(), min_records=1, theme_purity_rule="off")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    monkeypatch.setattr(embed, "Embedder", lambda **_: split_data.encoder)
    monkeypatch.setattr(themes, "cluster_round0", lambda emb, *a, **kw: (emb[:, 0] < emb[:, 1]).astype(int))
    cache = EmbeddingCache("toy")
    vectors = cache.get_or_encode([r.content for r in split_data.records], split_data.encoder)
    mark_near_duplicates(split_data.records, vectors)
    write_jsonl_atomic(split_data.directory / "records.jsonl", split_data.records)
    original = runner.run_one
    seen = []
    def with_fake(stage, args, _settings, **kwargs):
        seen.append(stage)
        base = stage.removesuffix("2")
        if base in {"label", "group"}:
            module = runner.importlib.import_module(f"unwrapathon.{base}.stage")
            extra = {"embedder": split_data.encoder} if base == "group" else {}
            return module.run_stage(args.dataset, settings, client=fake, **extra)
        if stage == "split":
            return do_split(split_data)
        return original(stage, args, settings, **kwargs)
    monkeypatch.setattr(runner, "run_one", with_fake)
    assert runner.main(["--dataset", "split_test", "--from", "label", "--embed-model", "toy", "--offline",
                        "--theme-purity-rule", "off",
                        "--split-params", str(split_data.path), "--split-params-sha256", split_data.pin]) == 0
    assert seen == list(runner.stage_range("label", "unwrapped"))
    assert fake.calls  # Actual SDK parsing, label retries, group and report stages ran.
    run = RunArtifact.model_validate_json((split_data.directory / "run.json").read_text(encoding="utf-8"))
    assert run.topics and run.meta.embedding_sha256
    assert (split_data.directory / "pass1" / "labels.jsonl").exists()
    meta = json.loads((split_data.directory / "themes_meta.json").read_text())
    assert "polarity" in meta


def test_interrupted_split_is_fenced_until_explicit_restart(split_data, monkeypatch):
    original = split_stage.write_jsonl_atomic
    def interrupted(path, rows):
        if path == split_data.directory / "records.jsonl":
            raise OSError("simulated interruption")
        return original(path, rows)
    with monkeypatch.context() as patch:
        patch.setattr(split_stage, "write_jsonl_atomic", interrupted)
        with pytest.raises(OSError, match="simulated interruption"):
            do_split(split_data)
    assert json.loads((split_data.directory / "split_manifest.json").read_text())["status"] == "pending"
    with pytest.raises(ValueError, match="Interrupted split publication"):
        do_split(split_data)
    split_stage.prepare_pass1(split_data.directory, Settings())
    assert do_split(split_data)["cuts"] == 1


def test_split_detects_input_drift_before_publication(split_data, monkeypatch):
    original = split_stage.SplitCache.features
    before = (split_data.directory / "records.jsonl").read_bytes()
    def change_ratings(cache, *args):
        write_json_atomic(split_data.directory / "ratings.json", {})
        return original(cache, *args)
    monkeypatch.setattr(split_stage.SplitCache, "features", change_ratings)
    with pytest.raises(ValueError, match="Pass-1 inputs changed"):
        do_split(split_data)
    assert (split_data.directory / "records.jsonl").read_bytes() == before
    assert not (split_data.directory / "split_manifest.json").exists()


def test_partial_pass1_drops_stale_temporal_state(split_data, monkeypatch):
    runner = load_script("run_pipeline")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    path = split_data.directory / "temporal.json"
    write_json_atomic(path, {"old_final_run": True})
    def check(stage, *args, **kwargs):
        assert not path.exists()
    monkeypatch.setattr(runner, "run_one", check)
    pinned = ["--split-params", str(split_data.path), "--split-params-sha256", split_data.pin]
    # A pass-1 relabel alone would destroy the final run's temporal state: refuse.
    with pytest.raises(SystemExit):
        runner.main(["--dataset", "split_test", "--from", "label", "--until", "group", *pinned])
    assert path.exists()
    # Rebuilding pass-1 themes makes that state stale, so it is dropped.
    assert runner.main(["--dataset", "split_test", "--from", "themes", "--until", "group", *pinned]) == 0


def test_split_dataset_refuses_pass1_and_no_split_resumes(split_data, monkeypatch):
    runner = load_script("run_pipeline")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    calls = []
    monkeypatch.setattr(runner, "run_one", lambda stage, *a, **kw: calls.append(stage) or {"enabled": True})
    assert do_split(split_data)["cuts"] == 1
    temporal = split_data.directory / "temporal.json"
    write_json_atomic(temporal, {"final_run": True})
    stats = (split_data.directory / "split_stats.json").read_bytes()
    pinned = ["--split-params", str(split_data.path), "--split-params-sha256", split_data.pin]
    for options in (["--from", "label", "--until", "label"], ["--from", "group", "--until", "themes2"],
                    ["--from", "themes", "--until", "report"], ["--no-split", "--from", "report"],
                    ["--no-split", "--from", "label", "--until", "group"]):
        with pytest.raises(SystemExit):
            runner.main(["--dataset", "split_test", *options, *pinned])
    assert calls == [] and temporal.exists()
    assert (split_data.directory / "split_stats.json").read_bytes() == stats
    # Final-pass names still work on the split dataset.
    assert runner.main(["--dataset", "split_test", "--from", "label2", "--until", "report", *pinned]) == 0
    assert calls == ["label2", "purity", "group2", "report"] and temporal.exists()
    # An explicit restart is the way back to a single pass, and drops the old snapshot.
    calls.clear()
    assert runner.main(["--dataset", "split_test", "--no-split", "--from", "embed", "--until", "themes"]) == 0
    assert calls == ["embed", "themes"]
    assert not (split_data.directory / "split_manifest.json").exists()
    assert not (split_data.directory / "pass1").exists()
    assert "--no-split" in json.loads((split_data.directory / "split_stats.json").read_text())["fallbacks"][0]


def test_split_slice_without_params_runs_the_single_pass_tail(split_data, monkeypatch, tmp_path):
    runner = load_script("run_pipeline")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    calls = []
    monkeypatch.setattr(runner, "run_one", lambda stage, *a, **kw: calls.append(stage))
    missing = ["--split-params", str(tmp_path / "missing.json")]
    assert runner.main(["--dataset", "split_test", "--from", "split", *missing]) == 0
    assert calls == ["temporal", "label", "purity", "group", "report", "unwrapped"]
    assert not json.loads((split_data.directory / "split_stats.json").read_text())["enabled"]
    calls.clear()
    assert runner.main(["--dataset", "split_test", "--from", "split", "--until", "split", *missing]) == 0
    assert calls == []


def test_pass2_without_a_split_generation_is_a_clear_error(split_data, monkeypatch):
    runner = load_script("run_pipeline")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    monkeypatch.setattr(runner, "run_one", lambda *a, **kw: pytest.fail("no stage may run"))
    for first in ("embed2", "themes2"):
        with pytest.raises(SystemExit):
            runner.main(["--dataset", "split_test", "--from", first])


def test_split_refuses_params_trained_on_another_group_space(split_data):
    _, _, _, _, space = split_stage.load_group_inputs(split_data.directory)
    actual = {"corpus_mean": space.corpus_mean.tolist(), "vectors": space.vectors.tolist(),
              "group_ids": list(space.group_ids)}
    for group_space, enabled in ((actual, True), ({**actual, "group_ids": ["stale"]}, False)):
        path = split_data.path.with_name(f"params_{enabled}.json")
        write_json_atomic(path, {**split_data.params, "group_space": group_space})
        split_stage.prepare_pass1(split_data.directory, Settings())
        stats = split_stage.run_stage("split_test", Settings(), params_path=path,
                                      params_sha256=split_stage.file_hash(path), embedder=split_data.encoder)
        assert stats["enabled"] is enabled
        if not enabled:
            assert "different group space" in stats["fallbacks"][0]


@pytest.mark.parametrize("no_split", [False, True])
@pytest.mark.parametrize("first,last,expected", [
    ("report", "report", ["report"]),
    ("unwrapped", "unwrapped", ["unwrapped"]),
    ("report", None, ["report", "unwrapped"]),
])
def test_unwrapped_runner_slices(tmp_path, monkeypatch, no_split, first, last, expected):
    make_dataset(tmp_path, monkeypatch)
    runner = load_script("run_pipeline")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    calls = []
    monkeypatch.setattr(runner, "run_one", lambda stage, *a, **kw: calls.append(stage))
    options = ["--no-split"] if no_split else []
    if last is not None:
        options.extend(["--until", last])
    assert runner.main(["--dataset", "fixture", "--from", first, "--offline", *options]) == 0
    assert calls == expected
    assert runner.stage_range(first, last or "unwrapped", no_split=no_split) == tuple(expected)


def test_unwrapped_stage_writes_three_identical_sidecars_in_builder_order(tmp_path, monkeypatch):
    import socket

    from test_unwrapped import make_dataset as make_unwrapped_dataset

    from unwrapathon.report import unwrapped_stage as stage

    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    directory, _, _ = make_unwrapped_dataset(processed_dir("fixture"))
    monkeypatch.setattr(socket.socket, "connect", lambda *a: pytest.fail("network forbidden"))
    expected = tmp_path / "expected"
    names = ("review_meta.json", "fragments.json", "unwrapped.json")
    builders = (stage.build_review_meta, stage.build_fragment_pool, stage.build_unwrapped)
    writers = (stage.write_review_meta, stage.write_fragment_pool, stage.write_unwrapped)
    for name, builder, writer in zip(names, builders, writers, strict=True):
        writer(builder(directory), expected / name)
    order = []
    for name, builder in zip(names, builders, strict=True):
        def tracked(path, builder=builder, name=name):
            order.append(name)
            return builder(path)
        monkeypatch.setattr(stage, builder.__name__, tracked)
    before = (directory / "run.json").read_bytes()
    runner = load_script("run_pipeline")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    for _ in range(2):
        assert runner.main(["--dataset", "fixture", "--from", "unwrapped",
                            "--until", "unwrapped", "--offline"]) == 0
        assert all((directory / name).read_bytes() == (expected / name).read_bytes() for name in names)
    assert order == list(names) * 2
    assert (directory / "run.json").read_bytes() == before


def test_rehearsal_starts_after_fragments_and_reports_after_unwrapped(tmp_path, monkeypatch, capsys):
    from test_unwrapped import make_dataset as make_unwrapped_dataset

    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    directory, _, _ = make_unwrapped_dataset(processed_dir("fixture"))
    seen = []

    def rehearsal(dataset):
        # PLAN-020 D6: starts from the published fragment pool, beside the recap build.
        seen.append((dataset, (directory / "fragments.json").exists()))
        return ["rehearse: 0.001s"]

    runner = load_script("run_pipeline")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    assert runner.main(["--dataset", "fixture", "--from", "unwrapped", "--until", "unwrapped",
                        "--offline"], rehearsal=rehearsal) == 0
    lines = capsys.readouterr().out.splitlines()
    assert seen == [("fixture", True)]
    assert [line.split(":")[0] for line in lines if line.endswith("s")][-2:] == ["unwrapped", "rehearse"]


def test_rehearsal_without_fragment_pool_is_a_hint(tmp_path, monkeypatch, capsys):
    from unwrapathon.report import unwrapped_stage as stage

    runner = load_script("run_pipeline")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    monkeypatch.setattr(stage, "run_stage", lambda *a, **kw: {"written": [], "fallbacks": []})
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    processed_dir("fixture").mkdir(parents=True)
    assert runner.main(["--dataset", "fixture", "--from", "unwrapped", "--until", "unwrapped",
                        "--offline"], rehearsal=lambda dataset: pytest.fail("must not start")) == 0
    assert "HINT: the note card was not rehearsed; it stays withheld" in capsys.readouterr().out


@pytest.mark.parametrize("missing", ["block_embeddings.npy", "records.jsonl", "run.json", "raw.jsonl"])
def test_unwrapped_stage_missing_inputs_are_visible_fallbacks(tmp_path, monkeypatch, caplog, missing):
    from test_unwrapped import make_dataset as make_unwrapped_dataset

    from unwrapathon.report.unwrapped import load_fragment_pool, load_unwrapped

    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    directory, _, _ = make_unwrapped_dataset(processed_dir("fixture"))
    (directory / missing).unlink()
    runner = load_script("run_pipeline")
    monkeypatch.setattr(runner.config, "load_env", lambda: None)
    assert runner.main(["--dataset", "fixture", "--from", "unwrapped",
                        "--until", "unwrapped", "--offline"]) == 0
    assert "FALLBACK: unwrapped" in caplog.text
    if missing == "block_embeddings.npy":
        assert "missing matrix or row IDs" in caplog.text
        assert load_unwrapped(directory / "unwrapped.json", directory)[0] is not None
        assert load_fragment_pool(directory / "fragments.json", directory)[0] is not None
    else:
        assert not (directory / "unwrapped.json").exists()
        assert not (directory / "fragments.json").exists()

