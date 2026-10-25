"""API reads use only the validated fixture snapshot, including failures and children."""

import builtins
import io
import json
import socket
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from test_ransom import (
    QUESTION,
    FakeClient,
    FakeEmbedder,
    good_payload,
    make_ransom_dataset,
    offline_ransom,  # noqa: F401 -- autouse offline guard shared by the endpoint tests.
)

from unwrapathon.config import Settings
from unwrapathon.report import ransom
from unwrapathon.report.api import create_app

FIXTURE = Path(__file__).parent / "fixtures/run_fixture.json"


@pytest.fixture
def client():
    with TestClient(create_app(FIXTURE)) as client:
        yield client


def test_themes_sorted_by_rank(client):
    payload = client.get("/themes").json()
    assert [t["theme_id"] for t in payload["themes"]] == ["partial", "verified", "rejected"]
    assert payload["meta"]["embedding_model"] == "actual-embed"
    assert all("centroid" not in t and "member_block_ids" not in t for t in payload["themes"])
    assert {t["verification"]["verdict"] for t in payload["themes"]} == {"VERIFIED", "PARTIAL", "REJECTED"}


@pytest.mark.parametrize("url", ["/themes", "/topics", "/emerging", "/emerging?all=true"])
def test_list_meta_carries_served_dataset(client, url):
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    response = client.get(url)
    assert response.status_code == 200
    meta = response.json()["meta"]
    assert meta["dataset"] == fixture["dataset"]
    assert {key: meta[key] for key in fixture["meta"] if key != "fallbacks"} == {
        key: value for key, value in fixture["meta"].items() if key != "fallbacks"}
    assert meta["fallbacks"] == [*fixture["meta"]["fallbacks"],
                                "FALLBACK: unwrapped: missing or invalid artifact/input; artifact dropped",
                                "FALLBACK: fragments: missing or invalid artifact/input; pool dropped"]


def test_theme_detail_and_404(client):
    theme = client.get("/themes/verified").json()
    assert theme["centroid"] == [1, 0] and theme["member_block_ids"]
    assert [child["theme_id"] for child in theme["children"]] == ["unlabelled"]
    assert "centroid" not in theme["children"][0]
    child = client.get("/themes/unlabelled").json()
    assert child["label"] is None and child["verification"] is None and child["children"] == []
    assert client.get("/themes/unknown").status_code == 404


def test_drift_is_unchanged_on_every_theme_endpoint(client, tmp_path):
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    expected = payload["themes"][0]["drift"]
    assert expected["shifting"] and expected["quotes"]
    assert client.get("/themes/verified").json()["drift"] == expected
    for url in ("/themes", "/emerging?all=true"):
        rows = client.get(url).json()["themes"]
        assert next(row for row in rows if row["theme_id"] == "verified")["drift"] == expected
    payload["themes"][0]["state"]["emerging"] = True
    target = tmp_path / "run.json"
    target.write_text(json.dumps(payload), encoding="utf-8")
    with TestClient(create_app(target)) as active:
        assert next(row for row in active.get("/emerging").json()["themes"]
                    if row["theme_id"] == "verified")["drift"] == expected
    for theme in payload["themes"]:
        del theme["drift"]
    target.write_text(json.dumps(payload), encoding="utf-8")
    with TestClient(create_app(target)) as legacy:
        assert legacy.get("/themes/verified").json()["drift"] is None
        assert all(row["drift"] is None for row in legacy.get("/themes").json()["themes"])


def test_emerging_filter(client):
    assert [t["theme_id"] for t in client.get("/emerging").json()["themes"]] == ["partial"]
    assert [t["theme_id"] for t in client.get("/emerging?all=true").json()["themes"]] == [
        "verified", "partial", "rejected"]
    assert client.get("/emerging?all=false").json() == client.get("/emerging").json()


def test_emerging_excludes_flagged_high_score_children_and_breaks_ties(tmp_path):
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for theme in payload["themes"]:
        theme["state"].update(emerging=True, emerging_score=100 if theme["parent_theme_id"] else 2)
    target = tmp_path / "run.json"
    target.write_text(json.dumps(payload), encoding="utf-8")
    with TestClient(create_app(target)) as client:
        for url in ("/emerging", "/emerging?all=true"):
            assert [t["theme_id"] for t in client.get(url).json()["themes"]] == [
                "partial", "rejected", "verified"]
        assert client.get("/themes/unlabelled").json()["state"]["emerging_score"] == 100


def test_list_and_child_summaries_are_light_but_details_remain_full(client):
    snapshot = json.loads(FIXTURE.read_text(encoding="utf-8"))
    full = {t["theme_id"]: t for t in snapshot["themes"]}
    parent = client.get("/themes/verified").json()
    summaries = list(parent["children"])
    for url in ("/themes", "/emerging", "/emerging?all=true"):
        summaries.extend(client.get(url).json()["themes"])
    for theme in summaries:
        original = full[theme["theme_id"]]
        assert not {"centroid", "member_block_ids", "label_attempts"} & theme.keys()
        assert theme["state"] == {k: v for k, v in original["state"].items() if k not in {"a", "e"}}
        assert theme["state"]["s"] == original["state"]["s"]
    for theme_id, original in full.items():
        detail = client.get(f"/themes/{theme_id}").json()
        assert {k: v for k, v in detail.items() if k != "children"} == original


def test_api_import_does_not_load_model_or_llm_libraries():
    code = "import sys, json; import unwrapathon.report.api; print(json.dumps(sorted(sys.modules)))"
    result = subprocess.run([sys.executable, "-c", code], cwd=FIXTURE.resolve().parents[2],
                            capture_output=True, text=True, timeout=30, check=False)
    assert result.returncode == 0, result.stderr
    loaded = json.loads(result.stdout)
    forbidden = ("google.genai", "anthropic", "sentence_transformers", "umap")
    assert not any(n == prefix or n.startswith(prefix + ".") for n in loaded for prefix in forbidden)


def test_records_by_id_and_404(client):
    record_id = "00000000-0000-0000-0000-000000000001"
    response = client.get(f"/records/{record_id}")
    assert response.status_code == 200
    assert response.json() == {
        "record_id": record_id, "source_type": "app_store", "source_uri": "https://example.org/reviews/0",
        "content_raw": "Review 0: downloads stop playing when the phone screen locks.", "timestamp_source": 0,
        # The fixture has no star ratings, so the Overview's polarity is unrated.
        "sentiment": "unrated",
    }
    assert client.get("/records/unknown").status_code == 404


def test_ask_without_live_dependencies_is_503(client):
    # PLAN-010 replaced the 501 stub; without a client or embedder only rehearsed answers work.
    response = client.post("/ask", json={"question": "What changed?"})
    assert response.status_code == 503
    assert response.json() == {"error": "live questions need the network; try a rehearsed question"}


def test_api_does_no_io_after_start(tmp_path, monkeypatch):
    target = tmp_path / "run.json"
    target.write_bytes(FIXTURE.read_bytes())
    app = create_app(target)
    target.unlink()  # Requests cannot quietly reload the artifact.
    with TestClient(app) as client:
        def forbidden(*args, **kwargs):
            raise AssertionError("Request-time I/O")
        monkeypatch.setattr(builtins, "open", forbidden)
        monkeypatch.setattr(io, "open", forbidden)
        monkeypatch.setattr(socket.socket, "connect", forbidden)
        for url in ("/themes", "/themes/verified", "/themes/unlabelled", "/emerging", "/emerging?all=true",
                    "/topics", "/records/00000000-0000-0000-0000-000000000001"):
            assert client.get(url).status_code == 200
        topic_id = client.get("/topics").json()["topics"][0]["topic_id"]
        assert client.get(f"/topics/{topic_id}").status_code == 200
        assert client.get("/themes/unknown").status_code == 404
        assert client.get("/records/unknown").status_code == 404
        assert client.post("/ask").status_code == 422
        assert client.post("/ask", json={"question": "What changed?"}).status_code == 503


def test_api_validates_at_creation(tmp_path):
    with pytest.raises(FileNotFoundError):
        create_app(tmp_path / "absent.json")
    target = tmp_path / "bad.json"
    target.write_text('{"schema_version": 99}', encoding="utf-8")
    with pytest.raises(ValidationError):
        create_app(target)


def test_topics_shape_ranking_detail_and_unknown(client):
    response = client.get("/topics")
    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == {"meta", "topics"} and payload["meta"]["dataset"] == "fixture"
    topics = payload["topics"]
    assert {tuple(topic["theme_ids"]) for topic in topics} == {("partial", "verified"), ("rejected",)}
    # Most supporting reviews first (each card's own count); the trend score breaks ties.
    assert topics == sorted(topics, key=lambda topic: (-sum(topic["state"]["n"]), -topic["state"]["rank_score"],
                                                       topic["topic_id"]))
    for topic in topics:
        assert set(topic) == {"topic_id", "label", "verification", "theme_ids", "bucket_counts", "state", "trust",
                              "merged_by_cap", "set_aside", "sentiment"}
        # Sentiment counts the union of the topic's themes' members, each review once.
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        members = set().union(*(theme["member_record_ids"] for theme in fixture["themes"]
                                if theme["theme_id"] in topic["theme_ids"]))
        assert set(topic["sentiment"]) == {"positive", "neutral", "negative", "unrated"}
        assert sum(topic["sentiment"].values()) == len(members)
        assert topic["state"] is not None
        assert client.get(f"/topics/{topic['topic_id']}").json() == topic
    assert client.get("/topics/unknown").status_code == 404


def test_topics_without_states_rank_by_bucket_counts_or_members(tmp_path):
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for theme in payload["themes"]:
        theme["state"] = None
    for topic in payload["topics"]:
        topic["state"] = None
    target = tmp_path / "run.json"
    target.write_text(json.dumps(payload), encoding="utf-8")
    with TestClient(create_app(target)) as client:
        topics = client.get("/topics").json()["topics"]
        assert [t["theme_ids"] for t in topics] == [["partial", "verified"], ["rejected"]]  # 5 reviews, then 3
    for topic in payload["topics"]:
        topic["bucket_counts"] = {}
    target.write_text(json.dumps(payload), encoding="utf-8")
    with TestClient(create_app(target)) as client:
        members = {theme["theme_id"]: set(theme["member_record_ids"]) for theme in payload["themes"]}
        size = lambda topic: len(set().union(*(members[tid] for tid in topic["theme_ids"])))
        topics = client.get("/topics").json()["topics"]
        assert [size(t) for t in topics] == sorted((size(t) for t in topics), reverse=True)


@pytest.mark.parametrize("scores,counts,expected", [
    # A smaller topic's higher trend score no longer lifts it over a bigger one.
    ((.01, .99), None, [["partial", "verified"], ["rejected"]]),
    # With equal support the trend score decides, then the topic id.
    ((.01, .99), "equal", [["rejected"], ["partial", "verified"]]),
    ((.5, .5), "equal", None),
    ((.01, "legacy"), None, [["partial", "verified"], ["rejected"]]),
    (None, None, [["partial", "verified"], ["rejected"]]),
])
def test_topics_rank_by_supporting_reviews_then_trend_score(tmp_path, scores, counts, expected):
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    multi, single = sorted(payload["topics"], key=lambda topic: -len(topic["theme_ids"]))
    if counts == "equal":
        single["state"]["n"] = list(multi["state"]["n"])
    for i, topic in enumerate((multi, single)):
        if scores is None:
            del topic["state"]  # Old run.json need not have this key either.
        elif scores[i] == "legacy":
            topic["state"] = None
        else:
            topic["state"]["rank_score"] = scores[i]
    target = tmp_path / "run.json"
    target.write_text(json.dumps(payload), encoding="utf-8")
    with TestClient(create_app(target)) as client:
        topics = client.get("/topics").json()["topics"]
        if expected is None:
            assert [topic["topic_id"] for topic in topics] == sorted(topic["topic_id"] for topic in topics)
        else:
            assert [topic["theme_ids"] for topic in topics] == expected
        assert [theme["theme_id"] for theme in client.get("/themes").json()["themes"]] == [
            "partial", "verified", "rejected"]


def test_old_run_keeps_frontend_themes_fallback(tmp_path):
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    del payload["topics"]
    target = tmp_path / "run.json"
    target.write_text(json.dumps(payload), encoding="utf-8")
    with TestClient(create_app(target)) as client:
        assert client.get("/topics").status_code == 404
        assert client.get("/themes").status_code == 200


def test_unwrapped_200_snapshot_no_request_io(tmp_path, monkeypatch):
    from unwrapathon.verify.fragments import verify_fragments

    directory, run, _, _ = make_ransom_dataset(tmp_path)
    expected = json.loads((directory / "unwrapped.json").read_text(encoding="utf-8"))
    c8 = next(c for c in expected["cards"] if c["card_id"] == "C8")
    c8["withheld"] = "No valid rehearsal for the fixed question (missing, or dropped at startup as stale)."
    expected["fallbacks"] = [f for f in expected["fallbacks"] if not f.startswith("FALLBACK: unwrapped C8:")]
    expected["fallbacks"].append("FALLBACK: unwrapped C8: withheld; No valid rehearsal for the fixed question (missing, or dropped at startup as stale).")
    c8["verification"] = verify_fragments([], [], {}, {}).model_dump(mode="json")
    app = create_app(directory / "run.json")
    with TestClient(app) as client:
        assert client.get("/themes").json()["meta"]["fallbacks"] == run.meta.fallbacks
        (directory / "unwrapped.json").unlink()
        def forbidden(*args, **kwargs):
            raise AssertionError("request I/O")
        monkeypatch.setattr(builtins, "open", forbidden)
        monkeypatch.setattr(io, "open", forbidden)
        response = client.get("/unwrapped")
        assert response.status_code == 200 and response.json() == expected


@pytest.mark.parametrize("name", ["absent", "invalid", "records.jsonl", "themes.jsonl", "groups.jsonl",
                                  "labels.jsonl", "review_meta.json", "run.json", "dataset.json", "raw.jsonl",
                                  "embed_stats.json", "block_ids.txt", "block_embeddings.npy"])
def test_unwrapped_404_absent_invalid_or_any_stale_pin(tmp_path, name):
    directory, _, _, _ = make_ransom_dataset(tmp_path)
    artifact = directory / "unwrapped.json"
    if name == "absent":
        artifact.unlink()
    elif name == "invalid":
        artifact.write_text("{}", encoding="utf-8")
    else:
        path = directory / name
        path.write_bytes(path.read_bytes() + b"\n")
    with TestClient(create_app(directory / "run.json")) as client:
        assert client.get("/unwrapped").status_code == 404
        fallbacks = client.get("/themes").json()["meta"]["fallbacks"]
        assert any("FALLBACK: unwrapped:" in f for f in fallbacks)


def test_ransom_live_cache_and_explicit_offline_lucky_dip(tmp_path):
    directory, run, pool, matrix = make_ransom_dataset(tmp_path)
    entry = ransom.rehearse_question(QUESTION, run, pool, matrix, FakeEmbedder(),
                                     FakeClient([good_payload(run)]), Settings())
    custom = directory / "custom-ransom.json"
    ransom.save_ransom_cache(custom, {QUESTION: entry})
    fake, embedder = FakeClient([good_payload(run)]), FakeEmbedder()
    app = create_app(directory / "run.json", embedder=embedder, client=fake, ransom_cache_path=custom)
    with TestClient(app) as client:
        response = client.post("/ransom", json={"question": "  WHAT changed ABOUT playback? "})
        assert response.status_code == 200 and response.json()["source"] == "cache"
        assert not fake.calls and not embedder.calls
        response = client.post("/ransom", json={"question": "Another question"})
        assert response.status_code == 200 and response.json()["source"] == "live" and len(fake.calls) == 1
        app.state.ask_client = None
        response = client.post("/ransom", json={"question": "Not rehearsed"})
        assert response.status_code == 503 and "try a rehearsed question" in response.json()["error"]
        response = client.post("/ransom", json={"question": QUESTION, "mode": "lucky_dip"})
        assert response.status_code == 200 and response.json()["source"] == "lucky_dip"
        assert len(response.json()["fragments"]) == 4 and len(fake.calls) == 1
    assert not (directory / "ransom_cache.json").exists()
    assert ransom.load_ransom_cache(custom)[QUESTION.casefold()].answer.source == "live"


def test_ransom_drops_stale_and_failed_cache_with_meta_fallback(tmp_path):
    directory, run, pool, matrix = make_ransom_dataset(tmp_path)
    entry = ransom.rehearse_question(QUESTION, run, pool, matrix, FakeEmbedder(),
                                     FakeClient([good_payload(run)]), Settings())
    entry.answer.pool_ids.reverse()
    ransom.save_ransom_cache(directory / "ransom_cache.json", {QUESTION: entry})
    with TestClient(create_app(directory / "run.json")) as client:
        assert client.post("/ransom", json={"question": QUESTION}).status_code == 503
        assert any("FALLBACK: ransom cache: dropped 1" in f
                   for f in client.get("/themes").json()["meta"]["fallbacks"])


@pytest.mark.parametrize("payload,status,error", [({"fragments": []}, 200, "NO_FRAGMENTS"),
                                                 ("malformed", 503, "MALFORMED_OUTPUT")])
def test_ransom_empty_and_malformed_endpoint(tmp_path, payload, status, error):
    directory, _, _, _ = make_ransom_dataset(tmp_path)
    fake = FakeClient([payload])
    with TestClient(create_app(directory / "run.json", embedder=FakeEmbedder(), client=fake)) as client:
        response = client.post("/ransom", json={"question": QUESTION})
        assert response.status_code == status and response.json()["error"] == error
    assert len(fake.calls) == 1


def test_ransom_missing_pool_returns_nearest_topics_without_call(tmp_path):
    directory, _, _, _ = make_ransom_dataset(tmp_path)
    (directory / "fragments.json").unlink()
    fake = FakeClient()
    with TestClient(create_app(directory / "run.json", embedder=FakeEmbedder(), client=fake)) as client:
        response = client.post("/ransom", json={"question": QUESTION})
        assert response.status_code == 200 and response.json()["error"] == "NO_FRAGMENTS"
        assert response.json()["topic_ids"] == ["topic-a"]
    assert not fake.calls


@pytest.mark.parametrize("question", ["", "  ", "x" * 501, None, 123])
def test_ransom_request_validation(client, question):
    assert client.post("/ransom", json={"question": question}).status_code == 422
    assert client.post("/ransom", json={"question": "ok", "mode": "invent"}).status_code == 422


def test_ransom_lucky_dip_loads_local_only_without_changing_ask(tmp_path, monkeypatch):
    directory, run, _, _ = make_ransom_dataset(tmp_path)
    loads = []
    monkeypatch.setattr(ransom, "load_local_embedder", lambda name: loads.append(name) or FakeEmbedder())
    app = create_app(directory / "run.json")
    with TestClient(app) as client:
        for _ in range(2):
            assert client.post("/ransom", json={"question": QUESTION, "mode": "lucky_dip"}).status_code == 200
        assert client.post("/ask", json={"question": QUESTION}).status_code == 503
    assert loads == [run.meta.embedding_model] and app.state.ask_embedder is None


def test_ransom_no_local_weights_loading_and_no_question_model(tmp_path):
    directory, _, _, _ = make_ransom_dataset(tmp_path)
    app = create_app(directory / "run.json", client=FakeClient())
    with TestClient(app) as client:
        response = client.post("/ransom", json={"question": QUESTION, "mode": "lucky_dip"})
        assert response.status_code == 503 and "cached question model" in response.json()["error"]
        response = client.post("/ransom", json={"question": QUESTION})
        assert response.status_code == 503 and "no question model" in response.json()["error"]
        app.state.ask_model_loading = True
        response = client.post("/ransom", json={"question": QUESTION})
        assert response.status_code == 503 and response.json()["error"] == "question model still loading"


def test_ransom_centroid_fallback_survives_missing_matrix(tmp_path):
    directory, _, _, _ = make_ransom_dataset(tmp_path)
    (directory / "block_embeddings.npy").unlink()
    with TestClient(create_app(directory / "run.json", embedder=FakeEmbedder())) as client:
        response = client.post("/ransom", json={"question": QUESTION, "mode": "lucky_dip"})
        assert response.status_code == 200 and response.json()["fragments"]
        fallbacks = client.get("/themes").json()["meta"]["fallbacks"]
        assert any("using theme centroids" in f for f in fallbacks)
        assert client.get("/unwrapped").status_code == 404


@pytest.mark.parametrize("case", ["verified", "missing", "partial", "rejected", "no_fragments", "stale"])
def test_c8_startup_uses_only_validated_fixed_question_cache(tmp_path, monkeypatch, case):
    from unwrapathon.report.unwrapped import FIXED_QUESTION

    directory, run, pool, matrix = make_ransom_dataset(tmp_path)
    original = (directory / "unwrapped.json").read_bytes()
    baseline = json.loads(original)
    payload = good_payload(run, n=2 if case == "partial" else 3)
    if case == "rejected":
        for fragment in payload["fragments"]:
            fragment["quote"] = "Never actually said this"
    elif case == "no_fragments":
        payload = {"fragments": []}
    question = QUESTION if case == "missing" else "  " + FIXED_QUESTION.upper() + "  "
    entry = ransom.rehearse_question(question, run, pool, matrix, FakeEmbedder(), FakeClient([payload]), Settings())
    if case == "stale":
        entry.answer.pool_ids.reverse()
    target = directory / "fixture-rehearsals.json"
    ransom.save_ransom_cache(target, {question: entry})
    app = create_app(directory / "run.json", ransom_cache_path=target)
    assert (directory / "unwrapped.json").read_bytes() == original
    with TestClient(app) as client:
        fallbacks = client.get("/themes").json()["meta"]["fallbacks"]
        assert any("ransom cache: dropped" in f for f in fallbacks) is (case == "stale")
        def forbidden(*args, **kwargs):
            raise AssertionError("request-time I/O or model call")
        monkeypatch.setattr(builtins, "open", forbidden)
        monkeypatch.setattr(io, "open", forbidden)
        monkeypatch.setattr(ransom, "answer_ransom", forbidden)
        monkeypatch.setattr(ransom, "validated_cache", forbidden)
        response = client.get("/unwrapped")
        assert response.status_code == 200
        cards = response.json()["cards"]
        assert [c for c in cards if c["card_id"] != "C8"] == [c for c in baseline["cards"] if c["card_id"] != "C8"]
        c8 = next(c for c in cards if c["card_id"] == "C8")
        if case == "verified":
            assert c8["withheld"] is None
            assert c8["note"] == entry.answer.model_copy(update={"source": "cache"}).model_dump(mode="json")
            assert c8["verification"] == c8["note"]["verification"]
            assert c8["scope_record_ids"] == [f["record_id"] for f in c8["note"]["fragments"]]
        else:
            expected = {"missing": "No valid rehearsal for the fixed question (missing, or dropped at startup as stale).",
                        "stale": "No valid rehearsal for the fixed question (missing, or dropped at startup as stale).",
                        "partial": "The fixed-question rehearsal is PARTIAL, not VERIFIED.",
                        "rejected": "The fixed-question rehearsal is REJECTED, not VERIFIED.",
                        "no_fragments": "The reviews don't have the words for that (NO_FRAGMENTS)."}
            assert c8["withheld"] == expected[case]
            assert c8.get("note") is None and c8["scope_record_ids"] == [] and c8["quotes"] == []
        c8_fallbacks = [f for f in response.json()["fallbacks"] if f.startswith("FALLBACK: unwrapped C8:")]
        assert c8_fallbacks == ([] if case == "verified" else [f"FALLBACK: unwrapped C8: withheld; {expected[case]}"])
        cached = client.post("/ransom", json={"question": FIXED_QUESTION})
        if case in {"missing", "stale"}:
            assert cached.status_code == 503
        else:
            assert cached.status_code == 200 and cached.json()["source"] == "cache"
