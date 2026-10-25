"""Chronological best-match/root semantics and real-model E1 fixture check."""

import hashlib
from pathlib import Path

import numpy as np
import pytest

from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord, Provenance, SourceType
from unwrapathon.embed.stage import run_stage
from unwrapathon.ingest.near_dupe import is_countable, mark_near_duplicates
from unwrapathon.ingest.stage import run_stage as ingest_stage
from unwrapathon.io import read_jsonl, write_jsonl_atomic
from unwrapathon.paths import processed_dir

FIXTURE = Path(__file__).parent / "fixtures" / "raw_sample.jsonl"


@pytest.fixture(autouse=True)
def isolated_data(monkeypatch, tmp_path):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))


def record(identity, timestamp):
    content = f"A complete review with identity {identity}."
    return EvidenceRecord(
        record_id=identity, source_type=SourceType.APP_STORE, source_uri="https://example.com",
        content=content, content_raw=content,
        content_hash=hashlib.sha256(content.encode("utf-8")).hexdigest(),
        timestamp_source=timestamp, timestamp_ingested=99,
        provenance=Provenance(adapter="fixture", adapter_version="1", fetched_at=99, external_id=identity),
    )


def test_near_duplicate_counted_out():
    records = [record("a", 1), record("b", 2)]
    marked = mark_near_duplicates(records, np.array([[1, 0], [1, 0]]))
    assert marked == {"b": "a"}
    assert is_countable(records[0]) and not is_countable(records[1])
    path = processed_dir("counts") / "records.jsonl"
    write_jsonl_atomic(path, records)
    loaded = read_jsonl(path, EvidenceRecord)
    assert len(loaded) == 2 and not is_countable(loaded[1])


def test_chronological_ties_and_roots():
    # a -> b -> c forms a chain: c is below threshold with a, but closest to b.
    records = [record("c", 3), record("b", 2), record("a", 1), record("d", 4)]
    angles = np.array([.4, .2, 0, .2])
    vectors = np.column_stack((np.cos(angles), np.sin(angles)))
    assert mark_near_duplicates(records, vectors) == {"b": "a", "c": "a", "d": "a"}
    assert [r.record_id for r in records] == ["c", "b", "a", "d"]
    tied = [record("z", 1), record("a", 1), record("later", 2)]
    assert mark_near_duplicates(tied, np.ones((3, 1))) == {"z": "a", "later": "a"}


def test_best_match_not_first_qualifying_match():
    # a and b are separate roots; c qualifies against both but is closer to b.
    vectors = np.array([[.8, .6], [.8, -.6], [.8, -.6]], dtype=np.float32)
    records = [record("a", 1), record("b", 2), record("c", 3)]
    assert mark_near_duplicates(records, vectors, threshold=.25) == {"b": "a", "c": "a"}
    assert mark_near_duplicates(records, vectors, threshold=.5) == {"c": "b"}


def test_recompute_clears_stale_markers_and_includes_threshold():
    records = [record("a", 1), record("b", 2)]
    records[0].near_duplicate_of = "stale"
    records[1].near_duplicate_of = "stale"
    assert mark_near_duplicates(records, np.eye(2), threshold=0) == {"b": "a"}
    assert mark_near_duplicates(records, np.eye(2)) == {}
    assert all(is_countable(r) for r in records)


def test_chunk_boundary_and_empty():
    records = [record(f"r{i:04}", i) for i in range(1026)]
    marked = mark_near_duplicates(records, np.ones((1026, 1)))
    assert len(marked) == 1025 and set(marked.values()) == {"r0000"}
    assert mark_near_duplicates([], np.empty((0, 384))) == {}


def test_invalid_alignment():
    with pytest.raises(ValueError, match="row-aligned"):
        mark_near_duplicates([record("a", 1)], np.empty((0, 384)))


@pytest.mark.parametrize("left,right,expected", [
    ("यह ऐप कई दिनों से ठीक से काम नहीं कर रहा है।", "इस ऐप में बहुत सारे विज्ञापन आते हैं।", False),
    ("The ads interrupt every song.", "The ads interrupt each song.", True),
    ("अआ", "Latin", False),
    ("Latin", "अआ", False),
    ("aअ", "bआ", True),  # Exactly half non-Latin: the rule says exceeds, not >=.
    ("aअआ", "Latin", False),
    ("abअ", "cdआ", True),
    ("café déjà vu", "naïve résumé", True),
    ("a\u0301अ", "b\u0301आ", True),  # Combining marks are not letters.
    ("123 !!!", "456 ???", True),  # No letters has share zero.
])
def test_script_rule_filters_both_sides(left, right, expected):
    records = [record("a", 1), record("b", 2)]
    records[0].content, records[1].content = left, right
    vectors = np.array([[1., 0.], [.99, np.sqrt(1 - .99 ** 2)]], dtype=np.float32)
    assert float(vectors[0] @ vectors[1]) > .97
    assert mark_near_duplicates(records, vectors) == ({"b": "a"} if expected else {})


def test_script_filter_selects_eligible_second_best_and_clears_stale():
    records = [record("hindi", 1), record("latin", 2), record("later", 3)]
    records[0].content = "इस ऐप में बहुत सारे विज्ञापन आते हैं।"
    records[0].near_duplicate_of = "stale"
    vectors = np.array([[1., 0.], [.99, np.sqrt(1 - .99 ** 2)], [1., 0.]])
    assert mark_near_duplicates(records, vectors) == {"later": "latin"}
    assert records[0].near_duplicate_of is None


def test_script_threshold_is_configurable():
    records = [record("a", 1), record("b", 2)]
    records[0].content = "abअ"
    assert mark_near_duplicates(records, np.ones((2, 1)), non_latin_max=.3) == {}
    assert mark_near_duplicates(records, np.ones((2, 1)), non_latin_max=.4) == {"b": "a"}
    with pytest.raises(ValueError, match="non_latin_max"):
        mark_near_duplicates(records, np.ones((2, 1)), non_latin_max=1.1)


def test_near_dupe_normalises_rounded_or_scaled_rows():
    records = [record("a", 1), record("b", 2)]
    vectors = np.array([[.1, 0], [.2, 0]], dtype=np.float32)
    original = vectors.copy()
    assert mark_near_duplicates(records, vectors) == {"b": "a"}
    np.testing.assert_array_equal(vectors, original)


@pytest.mark.slow
def test_paraphrase_marked(monkeypatch):
    # The 0.97 bar was set on the local model. On the OpenAI default this paraphrase scores
    # 0.9446 (measured 2026-10-24) and is not marked: unvalidated there (PLAN-021 §6).
    settings = Settings(embed_model="BAAI/bge-small-en-v1.5")
    ingest_stage("sample", settings, [str(FIXTURE)])
    stats = run_stage("sample", settings)
    records = read_jsonl(processed_dir("sample") / "records.jsonl", EvidenceRecord)
    by_external = {r.provenance.external_id: (i, r) for i, r in enumerate(records)}
    early_index, earlier = by_external["paraphrase-early"]
    late_index, later = by_external["paraphrase-late"]
    emb = np.load(processed_dir("sample") / "record_embeddings.npy")
    cosine = float(emb[early_index] @ emb[late_index])
    assert stats["model_used"] == settings.embed_model
    assert cosine >= settings.near_dupe_cosine, (
        f"Fixture paraphrase cosine={cosine:.9f} < {settings.near_dupe_cosine}; "
        "threshold and fixture left unchanged"
    )
    assert later.near_duplicate_of == earlier.record_id
    assert not is_countable(later) and len(records) == stats["n_records"]
    before = (processed_dir("sample") / "records.jsonl").read_bytes()
    assert ingest_stage("sample", settings, [str(FIXTURE)])["new_records"] == 0
    assert (processed_dir("sample") / "records.jsonl").read_bytes() == before
