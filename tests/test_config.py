"""Settings, paths, persistence, logging, and live-test gate checks."""

import json
import logging
from dataclasses import FrozenInstanceError, asdict
from datetime import date, datetime
from pathlib import Path
from unittest.mock import Mock

import conftest
import pytest

from unwrapathon import config, io, paths
from unwrapathon.contracts import Citation, SourceType
from unwrapathon.log import FALLBACKS, drain_fallbacks, get_logger, log_fallback


def test_settings_match_spec() -> None:
    settings = config.Settings()
    assert asdict(settings) == {
        "min_record_chars": 20, "single_block_max_chars": 280,
        "block_min_chars": 40, "block_max_chars": 300, "near_dupe_cosine": 0.97,
        "near_dupe_non_latin_max": 0.5, "embedding_grid": 1e-4,
        "embed_model": "text-embedding-3-small",
        "embed_fallback": "sentence-transformers/all-MiniLM-L6-v2",
        "knn_k": 15, "knn_min_sim": 0.5, "knn_mutual": False,
        "umap_n_components": 10, "umap_n_neighbors": 15, "umap_metric": "cosine",
        "round0_exact_knn": True, "round0_max_cluster_share": 0.1,  # owner decision R3
        "min_cluster_floor": 8, "min_cluster_frac": 0.005, "min_samples": 5,
        "labelprop_sample_frac": 0.20, "tau_merge": 0.85, "tau_adopt": 0.6,
        "consolidation_space": "centered", "centered_tau_merge": 0.6,
        "max_rounds": 5, "churn_stop": 0.01, "min_records": 10,
        "theme_purity_rule": "llm_judge", "theme_purity_percent": 25.0,
        "theme_purity_batch_size": 40, "theme_purity_reask_percent": 0.0,
        "theme_purity_seed": 42, "theme_purity_min_interval": 0.0, "theme_purity_concurrency": 64,
        "bucket_days": {"reddit": 1, "youtube": 1, "app_store": 1, "twitter_support": 1,
                        "steam": 1},
        "gate_bias_init": 2.0, "ema_alpha": 0.12, "emerging_threshold": 1.0,
        "emerging_min_n": 5, "emerging_persist": 2, "fading_frac": 0.25,
        "readout_lambda": 0.5, "eps": 1e-3,
        "label_model": "claude-opus-5-5", "label_bulk_model": "claude-haiku-5-5",
        "label_effort": "medium", "label_top_n": 25, "label_prompt_tokens": 6000,
        "label_concurrency": 32, "label_max_output_tokens": 4096,
        "theme_purity_max_output_tokens": 4096, "citations_min": 3, "citations_max": 5,
        "quote_min_chars": 25, "label_max_words": 8, "summary_max_words": 60,
        "label_provider": "openai", "openai_label_model": "gpt-6-luna",
        "openai_reasoning_effort": "low", "gemini_label_model": "gemini-3.8-flash",
        "gemini_bulk_model": "gemini-3.5-flash-lite", "gemini_thinking_level": "low",
        "topic_cap": 10, "topic_merge_floor": 0.40,
        "source_reliability": {
            "twitter_support": 0.8, "app_store": 0.7, "steam": 0.7, "reddit": 0.6,
            "youtube": 0.5,
        },
        "freshness_days": 30, "corroboration_scale": 20,
        "trust_weights": (0.15, 0.15, 0.2, 0.3, 0.1, 0.1),
        "e6_budget_s": 60, "e6_blocks": 20000,
    }
    assert sum(settings.trust_weights) == 1.0
    assert config.SEED == 42
    with pytest.raises(FrozenInstanceError):
        settings.knn_k = 99
    other = config.Settings()
    settings.bucket_days["reddit"] = 99
    settings.source_reliability["reddit"] = 0.0
    assert other.bucket_days["reddit"] == 1
    assert other.source_reliability["reddit"] == 0.6


def test_load_env_is_explicit_and_non_overriding(monkeypatch: pytest.MonkeyPatch) -> None:
    loader = Mock()
    monkeypatch.setattr(config.dotenv, "load_dotenv", loader)
    config.load_env()
    loader.assert_called_once_with(
        Path(__file__).resolve().parents[1] / ".env", override=False,
    )


def test_paths_are_lazy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("UNWRAPATHON_DATA_DIR", raising=False)
    assert paths.data_dir() == Path(__file__).resolve().parents[1] / "data"
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    assert paths.data_dir() == tmp_path.resolve()
    expected = tmp_path / "raw" / "app_store" / "2026-10-21.jsonl"
    assert paths.raw_path("app_store", "2026-10-21") == expected
    assert paths.raw_path(SourceType.APP_STORE, date(2026, 10, 21)) == expected
    assert paths.cache_dir("embeddings/model") == tmp_path / "cache/embeddings/model"
    assert paths.processed_dir("reviews_2026") == tmp_path / "processed/reviews_2026"
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path / "second"))
    assert paths.processed_dir("reviews") == tmp_path / "second/processed/reviews"


@pytest.mark.parametrize("slug", ["", "../escape", "a/b", "a\\b", "Upper", "a-b", "a b", "a\n", "é"])
def test_invalid_dataset_slug(slug: str) -> None:
    with pytest.raises(ValueError, match="Invalid dataset slug"):
        paths.processed_dir(slug)


def test_utf8_round_trip(tmp_path: Path) -> None:
    text = "‘Curly’ “quotes”, café, emoji 🧪 and zero\u200bwidth\u200dcharacters."
    item = Citation(record_id="review-1", quote=text)
    target = tmp_path / "nested" / "citations.jsonl"
    io.write_jsonl_atomic(target, [item, item.model_dump(mode="json")])
    payload = target.read_bytes()
    assert text.encode("utf-8") in payload
    assert b"\r" not in payload and payload.endswith(b"\n")
    with target.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write("\n \t\n")
    restored = io.read_jsonl(target, Citation)
    assert restored == [item, item]
    assert restored[0].quote.encode("utf-8") == text.encode("utf-8")


def test_json_atomic_replaces_and_serializes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "nested" / "citation.json"
    replace = Mock(wraps=io.os.replace)
    monkeypatch.setattr(io.os, "replace", replace)
    item = Citation(record_id="review-1", quote="“Original” 🧪")
    for obj in ({"quote": "old"}, item):
        io.write_json_atomic(target, obj)
    assert json.loads(target.read_text(encoding="utf-8")) == item.model_dump(mode="json")
    assert item.quote.encode("utf-8") in target.read_bytes()
    assert b"\r" not in target.read_bytes()
    assert replace.call_count == 2
    for call in replace.call_args_list:
        assert call.args[0].parent == target.parent
        assert call.args[1] == target
    assert list(target.parent.iterdir()) == [target]


@pytest.mark.parametrize("failure", ["serialization", "replace"])
def test_atomic_failure_preserves_target(
    failure: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "records.jsonl"
    io.write_jsonl_atomic(target, [{"status": "original"}])
    original = target.read_bytes()
    if failure == "replace":
        monkeypatch.setattr(io.os, "replace", Mock(side_effect=OSError("replace failed")))
        items = [{"status": "new"}]
        error = OSError
    else:
        items = [{"status": "new"}, {"bad": object()}]
        error = TypeError
    with pytest.raises(error):
        io.write_jsonl_atomic(target, items)
    assert target.read_bytes() == original
    assert list(tmp_path.iterdir()) == [target]


def test_empty_jsonl(tmp_path: Path) -> None:
    target = tmp_path / "empty.jsonl"
    io.write_jsonl_atomic(target, [])
    assert target.read_bytes() == b""
    assert io.read_jsonl(target, Citation) == []


def test_log_fallback(caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("UNWRAPATHON_LOG_LEVEL", raising=False)
    drain_fallbacks()
    logger = get_logger("unwrapathon.tests.fallback")
    assert logger.level == logging.INFO
    handlers = logger.handlers.copy()
    assert get_logger(logger.name).handlers == handlers
    with caplog.at_level(logging.WARNING, logger=logger.name):
        log_fallback(logger, "embedding", "using cached fallback")
    message = "FALLBACK: embedding: using cached fallback"
    assert message in caplog.text
    assert caplog.records[-1].levelno == logging.WARNING
    assert FALLBACKS == [message]
    assert drain_fallbacks() == [message]
    assert FALLBACKS == [] and drain_fallbacks() == []
    monkeypatch.setenv("UNWRAPATHON_LOG_LEVEL", "debug")
    assert get_logger(logger.name).level == logging.DEBUG
    logger.setLevel(logging.INFO)


@pytest.mark.parametrize("enabled", [None, "0", "true", "1"])
def test_live_marker_gate(enabled: str | None, monkeypatch: pytest.MonkeyPatch) -> None:
    if enabled is None:
        monkeypatch.delenv("RUN_LIVE_TESTS", raising=False)
    else:
        monkeypatch.setenv("RUN_LIVE_TESTS", enabled)
    live = Mock()
    live.get_closest_marker.return_value = pytest.mark.live
    ordinary = Mock()
    ordinary.get_closest_marker.return_value = None
    conftest.pytest_collection_modifyitems([live, ordinary])
    ordinary.add_marker.assert_not_called()
    if enabled == "1":
        live.add_marker.assert_not_called()
    else:
        assert live.add_marker.call_args.args[0].name == "skip"


def test_raw_path_accepts_datetime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    path = paths.raw_path("app_store", datetime(2026, 10, 21, 12, 30))
    assert path.name == "2026-10-21.jsonl"


def test_parent_and_child_logger_emit_once() -> None:
    parent = get_logger("unwrapathon")
    child = get_logger("unwrapathon.tests.once")
    seen: list[logging.LogRecord] = []
    counter = logging.Handler()
    counter.emit = seen.append  # type: ignore[method-assign]
    parent.addHandler(counter)
    try:
        child.info("printed once")
    finally:
        parent.removeHandler(counter)
    assert [r.getMessage() for r in seen] == ["printed once"]
    assert get_logger("pull_reviews").name == "unwrapathon.pull_reviews"
    assert not child.handlers and len(parent.handlers) == 1


def test_invalid_log_level_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNWRAPATHON_LOG_LEVEL", "verbose")
    assert get_logger("unwrapathon.tests.level").level == logging.INFO


def test_json_default_handles_numpy_and_models(tmp_path: Path) -> None:
    import numpy as np

    target = tmp_path / "stats.json"
    io.write_json_atomic(target, {
        "n": np.int64(3), "x": np.float32(0.5), "v": np.arange(2),
        "c": Citation(record_id="r", quote="q"), "p": tmp_path,
    })
    data = json.loads(target.read_text(encoding="utf-8"))
    assert data["n"] == 3 and data["x"] == 0.5 and data["v"] == [0, 1]
    assert data["c"] == {"record_id": "r", "quote": "q"} and data["p"] == str(tmp_path)
