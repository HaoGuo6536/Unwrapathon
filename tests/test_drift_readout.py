"""Frozen-model readout, exact-span evidence and additive temporal integration."""

import hashlib
import json
from dataclasses import replace
from uuid import UUID

import numpy as np
import pytest

from unwrapathon import io, paths
from unwrapathon.config import Settings
from unwrapathon.contracts import Block, EvidenceRecord, Provenance, Theme, ThemeLabel
from unwrapathon.ingest.near_dupe import is_countable
from unwrapathon.ingest.normalise import normalise
from unwrapathon.log import drain_fallbacks
from unwrapathon.temporal import drift_readout as drift
from unwrapathon.temporal import stage
from unwrapathon.temporal.buckets import bucketise
from unwrapathon.temporal.centroids import build_centroid_series
from unwrapathon.temporal.vector_gate import initial_params, run_vector_gate
from unwrapathon.verify.verifier import verify


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    records, vectors, members = [], [], [[], []]
    for t in range(19):
        for i in range(2):
            for j in range(6):
                rid = str(UUID(int=len(records) + 1))
                raw = "Ignored preamble.\n\n" + "Cafe\u0301 playback keeps stopping on my phone. " * 8
                content = normalise(raw)
                start = content.index("Café")
                block = Block(block_id=f"{rid}:0", record_id=rid, ordinal=0,
                              char_start=start, char_end=len(content), text=content[start:])
                # Four countable records at t=15/18 for the shifting theme.
                dupe = j == 5 or (i == 0 and t in (15, 18) and j == 4)
                records.append(EvidenceRecord(
                    record_id=rid, source_type="app_store", source_uri="https://example.org/review",
                    content=content, content_raw=raw, content_hash=hashlib.sha256(content.encode()).hexdigest(),
                    timestamp_source=t * 86400 + 1, timestamp_ingested=20 * 86400,
                    provenance=Provenance(adapter="toy", adapter_version="1", fetched_at=0, external_id=rid),
                    blocks=[block], near_duplicate_of="duplicate" if dupe else None))
                vectors.append([1., 0.] if i == 0 and t < 14 else [0., 1.])
                members[i].append(rid)
    themes = [Theme(theme_id=name, member_record_ids=members[i],
                    member_block_ids=[f"{rid}:0" for rid in members[i]])
              for i, name in enumerate(("shift", "control"))]
    themes.append(themes[0].model_copy(update={"theme_id": "child", "parent_theme_id": "shift"}))
    themes.append(Theme(theme_id="undefined", member_record_ids=[], member_block_ids=[]))
    embeddings = np.array(vectors, dtype=np.float32)
    ids = [r.blocks[0].block_id for r in records]
    buckets = bucketise(themes, records, "app_store", Settings())
    params = replace(initial_params(2, rank=0), theta=.1)
    directory = paths.processed_dir("toy")
    io.write_json_atomic(directory / "dataset.json", {"source_type": "app_store"})
    io.write_jsonl_atomic(directory / "records.jsonl", records)
    io.write_jsonl_atomic(directory / "themes.jsonl", themes)
    np.save(directory / "block_embeddings.npy", embeddings)
    (directory / "block_ids.txt").write_text("\n".join(ids), encoding="utf-8")
    model = paths.cache_dir("drift") / "v2/vector_params.json"
    io.write_json_atomic(model, {"models": {"vector": {"params": params.to_dict()}}})
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    monkeypatch.setattr(drift, "MODEL_SHA256", digest)
    drain_fallbacks()
    yield directory, themes, records, embeddings, ids, buckets, params, digest
    drain_fallbacks()


def test_readout_matches_vector_gate_and_pooled_top_level_export(inputs):
    directory, themes, records, embeddings, ids, buckets, params, digest = inputs
    drifts, meta = drift.load_readout(directory, themes, records, buckets)
    top = [0, 1, 3]
    arrays = build_centroid_series([themes[i] for i in top], records, embeddings, ids,
                                  replace(buckets, n=buckets.n[top], theme_ids=[themes[i].theme_id for i in top]))
    out = run_vector_gate(arrays["c"], arrays["n"], arrays["N"], params, defined=arrays["defined"])
    np.testing.assert_allclose(arrays["centre"], [.5, .5])
    for i, name in enumerate(("shift", "control")):
        t = np.flatnonzero(out["defined"][i])[-1]
        row = drifts[name]
        assert row["bucket"] == t
        assert row["delta"] == out["delta"][i, t] and row["p"] == out["p"][i, t]
        assert row["shifting"] == out["shifting"][i, t]
        assert row["shifting_buckets"] == np.flatnonzero(out["shifting"][i]).tolist()
        assert row["model_sha256"] == digest and row["threshold_source"] == "synthetic_e10"
    assert drifts["shift"]["bucket"] == 17  # trailing n<5 does not erase readout
    assert drifts["shift"]["shifting_buckets"] == [16, 17]  # gap carries qualification
    assert drifts["child"] is drifts["undefined"] is None
    assert meta["shifting_themes"] == 1
    assert meta["defined_theme_buckets"] == int(out["defined"].sum())
    assert meta["flagged_share"] == out["shifting"].sum() / out["defined"].sum()
    assert not drain_fallbacks()


@pytest.mark.parametrize("end,expected", [(15, False), (17, True)])
def test_latest_shifting_requires_two_defined_scores(inputs, end, expected):
    _, themes, records, embeddings, ids, buckets, params, digest = inputs
    keep = [j for j, record in enumerate(records) if record.timestamp_source < end * 86400]
    records = [records[j] for j in keep]
    ids = [ids[j] for j in keep]
    record_ids = {r.record_id for r in records}
    themes = [t.model_copy(update={"member_record_ids": [r for r in t.member_record_ids if r in record_ids],
                                   "member_block_ids": [b for b in t.member_block_ids if b in ids]}) for t in themes]
    buckets = bucketise(themes, records, "app_store", Settings())
    rows, _ = drift.build_readout(themes, records, embeddings[keep], ids, buckets, params, digest)
    assert rows["shift"]["shifting"] is expected
    assert rows["shift"]["quotes"] == []
    if expected:
        # The 18 post-shift blocks are under a quarter of the theme's 102, so all are its
        # loosest members: Shifting is reported, with nothing quotable that day.
        assert rows["shift"]["loose_blocks"] == rows["shift"]["day_blocks"] == 5
    else:
        assert rows["shift"]["day_blocks"] is rows["shift"]["loose_blocks"] is None


def test_latest_low_score_clears_shifting_but_keeps_history(inputs):
    _, themes, records, embeddings, ids, buckets, params, digest = inputs
    for j, record in enumerate(records):
        if record.record_id in themes[0].member_record_ids and 17 * 86400 <= record.timestamp_source < 18 * 86400:
            embeddings[j] = [1, 0]
    rows, _ = drift.build_readout(themes, records, embeddings, ids, buckets, params, digest)
    assert rows["shift"]["p"] < .5 and not rows["shift"]["shifting"]
    assert rows["shift"]["shifting_buckets"] == [16] and rows["shift"]["quotes"] == []


@pytest.mark.parametrize("theta,expected", [(2., True), (2.01, False)])
def test_probability_half_is_inclusive(inputs, theta, expected):
    _, themes, records, embeddings, ids, buckets, params, digest = inputs
    rows, _ = drift.build_readout(themes, records, embeddings, ids, buckets,
                                  replace(params, theta=theta), digest)
    assert rows["shift"]["shifting"] is expected
    if expected:
        assert rows["shift"]["p"] == .5


def test_quote_scores_use_preupdate_memory_not_postupdate(inputs):
    _, themes, records, embeddings, ids, buckets, params, digest = inputs
    for j, record in enumerate(records):
        if record.record_id in themes[0].member_record_ids and record.timestamp_source >= 14 * 86400:
            embeddings[j] = [.6, .8]
    rows, _ = drift.build_readout(themes, records, embeddings, ids, buckets, params, digest)
    arrays = build_centroid_series(themes[:2], records, embeddings, ids,
                                  replace(buckets, n=buckets.n[:2], theme_ids=["shift", "control"]))
    out = run_vector_gate(arrays["c"], arrays["n"], arrays["N"], params)
    assert rows["shift"]["quotes"]
    for quote in rows["shift"]["quotes"]:
        vector = embeddings[ids.index(quote["block_id"])] - arrays["centre"]
        cosine = lambda a, b: np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
        near = cosine(vector, arrays["c"][0, 17])
        assert quote["score"] == pytest.approx(near - cosine(vector, out["m"][0, 16]))
        assert quote["score"] != pytest.approx(near - cosine(vector, out["m"][0, 17]))


def test_quotes_skip_the_themes_loosest_members_without_changing_the_flag(inputs, monkeypatch):
    _, themes, records, embeddings, ids, buckets, params, digest = inputs
    before, _ = drift.build_readout(themes, records, embeddings, ids, buckets, params, digest)
    # The 30 post-shift blocks are 26% of the theme and its loosest in centred space,
    # so a 30th-percentile floor excludes every readout-day candidate.
    monkeypatch.setattr(drift, "QUOTE_FLOOR_PERCENTILE", 30)
    after, _ = drift.build_readout(themes, records, embeddings, ids, buckets, params, digest)
    assert before["shift"]["quotes"] and after["shift"]["quotes"] == []
    assert before["shift"]["loose_blocks"] == 0
    assert after["shift"]["loose_blocks"] == after["shift"]["day_blocks"] == before["shift"]["day_blocks"]
    for key in ("delta", "p", "shifting", "shifting_buckets", "bucket"):
        assert after["shift"][key] == before["shift"][key]


def test_a_quote_space_failure_keeps_the_flags_and_logs_one_fallback(inputs, caplog):
    directory, themes, records, embeddings, ids, buckets, params, digest = inputs
    good, _ = drift.build_readout(themes, records, embeddings, ids, buckets, params, digest)
    # Through load_readout too, so the space argument is shown to be forwarded.
    for rows, _ in (drift.build_readout(themes, records, embeddings, ids, buckets, params, digest, "bogus"),
                    drift.load_readout(directory, themes, records, buckets, "bogus")):
        assert rows["shift"]["shifting"] and rows["shift"]["quotes"] == []
        assert rows["shift"]["day_blocks"] is rows["shift"]["loose_blocks"] is None
        for key in ("delta", "p", "shifting_buckets", "bucket"):
            assert rows["shift"][key] == good["shift"][key]
    fallbacks = drain_fallbacks()
    assert len(fallbacks) == 2 and all("temporal drift quotes" in item for item in fallbacks)


def test_stage_reads_the_space_the_themes_were_built_in(tmp_path):
    settings = Settings()
    assert stage._theme_space(tmp_path, settings) == settings.consolidation_space
    (tmp_path / "themes_meta.json").write_text("[]", encoding="utf-8")
    assert stage._theme_space(tmp_path, settings) == settings.consolidation_space
    (tmp_path / "themes_meta.json").write_text('{"consolidation_space": "raw"}', encoding="utf-8")
    assert stage._theme_space(tmp_path, settings) == "raw"


def test_typical_keeps_the_tighter_three_quarters_in_the_consolidation_space():
    vectors = np.array([[1., 0., 0.], [.9, .1, 0.], [.95, 0., .05], [0., 0., 1.],
                        [0., 1., 0.], [0., .9, .1]])
    members = ["a:0", "b:0", "c:0", "d:0"]
    theme = Theme(theme_id="t", member_record_ids=[m[0] for m in members], member_block_ids=members)
    positions = {block: i for i, block in enumerate(members + ["e:0", "f:0"])}
    for space in ("centered", "raw"):
        typical = drift._typical(theme, drift.consolidation_embeddings(vectors, space), positions)
        assert typical == {"a:0", "b:0", "c:0"}  # the off-axis "d:0" is the loose quarter


@pytest.mark.parametrize("end", [10, 14])
def test_burn_in_without_scores_is_null(inputs, end):
    _, themes, records, embeddings, ids, buckets, params, digest = inputs
    # Set all observations after this prefix undefined without changing the record grid.
    counts = buckets.n.copy()
    counts[:, end:] = 0
    rows, meta = drift.build_readout(themes, records, embeddings, ids,
                                     replace(buckets, n=counts), params, digest)
    assert all(row is None for row in rows.values())
    assert meta["flagged_share"] is None and meta["defined_theme_buckets"] == 0


@pytest.mark.parametrize("problem", ["model_missing", "model_mismatch", "block_embeddings.npy", "block_ids.txt",
                                     "weekly_grid"])
def test_optional_inputs_fail_closed_with_fallback(inputs, problem, caplog):
    directory, themes, records, _, _, buckets, _, digest = inputs
    model = paths.cache_dir("drift") / "v2/vector_params.json"
    if problem == "model_missing":
        model.unlink()
    elif problem == "model_mismatch":
        model.write_bytes(model.read_bytes() + b" ")
    elif problem == "weekly_grid":
        buckets = replace(buckets, bucket_seconds=7 * 86400)
    else:
        (directory / problem).unlink()
    rows, meta = drift.load_readout(directory, themes, records, buckets)
    assert all(row is None for row in rows.values())
    assert meta["model_sha256"] == (None if problem.startswith("model_") else digest)
    assert meta["flagged_share"] is None
    assert "FALLBACK: temporal drift:" in caplog.text
    assert len(drain_fallbacks()) == 1


def test_quotes_are_countable_member_spans_and_ranked_against_previous_memory(inputs):
    directory, themes, records, embeddings, ids, buckets, params, _ = inputs
    rows, _ = drift.load_readout(directory, themes, records, buckets)
    quotes = rows["shift"]["quotes"]
    assert len(quotes) == 3
    assert rows["shift"]["day_blocks"] == 5 and rows["shift"]["loose_blocks"] == 0  # one duplicate
    assert rows["control"]["day_blocks"] is rows["control"]["loose_blocks"] is None
    by_id = {r.record_id: r for r in records}
    arrays = build_centroid_series(themes[:2], records, embeddings, ids,
                                  replace(buckets, n=buckets.n[:2], theme_ids=["shift", "control"]))
    out = run_vector_gate(arrays["c"], arrays["n"], arrays["N"], params)
    for item in quotes:
        record = by_id[item["record_id"]]
        assert is_countable(record) and item["block_id"] in themes[0].member_block_ids
        assert int(record.timestamp_source // 86400) == rows["shift"]["bucket"]
        assert item["quote"] in record.content_raw and len(item["quote"]) <= 240
        assert item["quote"].startswith("Cafe\u0301") and "Ignored preamble" not in item["quote"]
        assert item["quote"].endswith(".") or record.content_raw.split(item["quote"], 1)[1][0].isspace()
        vector = embeddings[ids.index(item["block_id"])] - arrays["centre"]
        cosine = lambda a, b: np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
        expected = cosine(vector, arrays["c"][0, 17]) - cosine(vector, out["m"][0, 16])
        assert item["score"] == pytest.approx(expected)
    label = ThemeLabel(label="Test", summary="Test", confidence=0, citations=quotes)
    verdict = verify(label, themes[0].member_record_ids, {r.record_id: r.content_raw for r in records})
    assert not verdict.failures and verdict.passed == len(quotes)
    assert quotes == sorted(quotes, key=lambda q: (-q["score"], q["block_id"]))


@pytest.mark.parametrize("raw", [
    "  Café  playback\tkeeps stopping on this phone.\r\n\r\nCafe\u0301 playback keeps stopping on this phone.",
    "same playback keeps stopping on this phone.\n\nsame playback keeps stopping on this phone.",
    "Prefix 👩\u200d💻.\n\nReview 👩\u200d💻 playback keeps stopping on this phone.",
    "Prefix.\n\n가 playback keeps stopping on this phone.",
])
def test_raw_mapping_preserves_exact_occurrence(inputs, raw):
    record = inputs[2][0].model_copy(deep=True)
    record.content_raw, record.content = raw, normalise(raw)
    block = record.blocks[0]
    block.char_start, block.char_end = record.content.index("\n\n") + 2, len(record.content)
    block.text = record.content[block.char_start:]
    quote = drift.block_quote(record, block)
    assert quote == raw.split("\n\n")[-1] if "\n\n" in raw else quote == raw.split("\r\n\r\n")[-1]
    assert quote in raw


def test_bad_offsets_and_unbroken_long_words_do_not_fabricate_quotes(inputs):
    record = inputs[2][0].model_copy(deep=True)
    block = record.blocks[0]
    block.char_start += 1
    assert drift.block_quote(record, block) is None
    record.content_raw = record.content = "x" * 300
    block.char_start, block.char_end, block.text = 0, 300, record.content
    assert drift.block_quote(record, block) is None


def test_stage_is_additive_and_scalar_states_byte_identical(inputs, monkeypatch):
    directory, themes, _, _, _, _, _, _ = inputs
    # A no-op diagnostic baseline exercises the identical scalar stage path.
    with monkeypatch.context() as baseline:
        baseline.setattr(stage, "load_readout", lambda *args: ({t.theme_id: None for t in themes}, {}))
        baseline.setattr(stage, "perf_counter", lambda: 10.)
        stage.run_stage("toy")
        before = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(stage, "perf_counter", lambda: 10.)
    stage.run_stage("toy")
    after = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))
    assert after["meta"]["drift"]["shifting_themes"] == 1
    assert after["themes"]["shift"]["drift"]["quotes"]
    for payload in (before, after):
        del payload["meta"]["drift"]
        for row in payload["themes"].values():
            del row["drift"]
    assert json.dumps(after).encode() == json.dumps(before).encode()
    assert after["meta"]["gate_source"] == "ema_baseline"  # PLAN-016 A1 default
    # The integration, not only the loader, preserves scalar states on missing inputs.
    (directory / "block_ids.txt").unlink()
    stage.run_stage("toy")
    missing = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))
    assert all(row["drift"] is None for row in missing["themes"].values())
    assert [r["state"] for r in missing["themes"].values()] == [r["state"] for r in after["themes"].values()]
    assert any("FALLBACK: temporal drift:" in line for line in missing["fallbacks"])


def test_explicit_legacy_option_is_identical_to_frozen_gate(inputs):
    from unwrapathon.temporal.drift_rule import LEGACY_RULE, DriftRule

    directory, themes, records, embeddings, ids, buckets, params, _ = inputs
    legacy, meta = drift.load_readout(directory, themes, records, buckets, rule=LEGACY_RULE)
    strict, _ = drift.load_readout(directory, themes, records, buckets, rule=DriftRule(min_n=8))
    arrays = build_centroid_series(themes[:2], records, embeddings, ids,
                                  replace(buckets, n=buckets.n[:2], theme_ids=["shift", "control"]))
    out = run_vector_gate(arrays["c"], arrays["n"], arrays["N"], params)
    for i, name in enumerate(("shift", "control")):
        t = np.flatnonzero(out["defined"][i])[-1]
        assert legacy[name]["shifting_buckets"] == np.flatnonzero(out["shifting"][i]).tolist()
        assert legacy[name]["shifting"] == out["shifting"][i, t]
        for key in ("delta", "p", "bucket", "model_sha256"):
            assert strict[name][key] == legacy[name][key]
    assert legacy["shift"]["shifting"] and not strict["shift"]["shifting"]
    assert meta["rule"] == LEGACY_RULE.to_dict()


def test_stage_records_and_applies_explicit_rule(inputs):
    from unwrapathon.temporal.drift_rule import LEGACY_RULE, DriftRule

    directory = inputs[0]
    for rule, expected in ((LEGACY_RULE, True), (DriftRule(loo_delta=True), True),
                           (DriftRule(min_n=8), False)):
        stage.run_stage("toy", drift_rule=rule)
        payload = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))
        assert payload["meta"]["drift"]["rule"] == rule.to_dict()
        row = payload["themes"]["shift"]["drift"]
        assert row["rule"] == rule.to_dict() and row["shifting"] is expected
        assert payload["themes"]["child"]["drift"] is None


def test_stage_default_is_the_selected_loo_support_rule(inputs):
    from unwrapathon.temporal.drift_rule import DriftRule

    directory = inputs[0]
    stage.run_stage("toy")
    payload = json.loads((directory / "temporal.json").read_text(encoding="utf-8"))
    assert drift.DEFAULT_RULE == DriftRule(support_share=.5)
    assert drift.DEFAULT_RULE.name == "loo_support_n5_p2_s0.5"
    assert payload["meta"]["drift"]["rule"] == drift.DEFAULT_RULE.to_dict()
    assert payload["themes"]["shift"]["drift"]["rule"] == drift.DEFAULT_RULE.to_dict()


def test_readout_post_rule_uses_countable_raw_blocks_not_quote_space(inputs):
    from unwrapathon.temporal.drift_rule import DriftRule

    directory, themes, records, _, _, buckets, _, _ = inputs
    rule = DriftRule(loo_delta=True, support_share=.5)
    centered, _ = drift.load_readout(directory, themes, records, buckets, "centered", rule)
    raw, _ = drift.load_readout(directory, themes, records, buckets, "raw", rule)
    assert centered["shift"]["shifting"]
    for name in ("shift", "control"):
        for key in ("shifting", "shifting_buckets", "delta", "p", "rule"):
            assert raw[name][key] == centered[name][key]


def test_detector_follows_the_runs_embedding_space(monkeypatch):
    from unwrapathon.embed.openai_model import ENCODING_SCHEME, MODEL

    monkeypatch.setattr(drift, "OPENAI_MODEL_SHA256", "openai-pin")
    assert drift.detector_for({}) == ("v2", drift.MODEL_SHA256)
    assert drift.detector_for({"model_used": "BAAI/bge-small-en-v1.5"}) == ("v2", drift.MODEL_SHA256)
    assert drift.detector_for({"model_used": MODEL, "encoding_scheme": ENCODING_SCHEME}) == ("openai_v1", "openai-pin")
    for stats in ({"model_used": MODEL, "encoding_scheme": "single_text_v1"},
                  {"model_used": "sentence-transformers/all-MiniLM-L6-v2"}):
        with pytest.raises(ValueError, match="no E10 drift model"):
            drift.detector_for(stats)


def test_openai_run_reads_only_its_own_pinned_detector(inputs, monkeypatch, caplog):
    from unwrapathon.embed.openai_model import ENCODING_SCHEME, MODEL

    directory, themes, records, _, _, buckets, params, bge_digest = inputs
    io.write_json_atomic(directory / "embed_stats.json", {"model_used": MODEL, "encoding_scheme": ENCODING_SCHEME})
    # Not deployed: the BGE detector beside it must never stand in.
    monkeypatch.setattr(drift, "OPENAI_MODEL_SHA256", None)
    drifts, meta = drift.load_readout(directory, themes, records, buckets)
    assert set(drifts.values()) == {None} and meta["model_sha256"] is None
    assert "not deployed" in caplog.text
    model = paths.cache_dir("drift") / "openai_v1/vector_params.json"
    io.write_json_atomic(model, {"models": {"vector": {"params": replace(params, theta=.2).to_dict()}}})
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    monkeypatch.setattr(drift, "OPENAI_MODEL_SHA256", digest)
    drifts, meta = drift.load_readout(directory, themes, records, buckets)
    assert digest != bge_digest and meta["model_sha256"] == digest and drifts["shift"] is not None
