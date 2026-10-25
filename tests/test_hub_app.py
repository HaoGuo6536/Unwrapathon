"""H1 faithful dataset dispatch and H5 safety, without outbound network."""

import gc
import json
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from unwrapathon.hub.app import create_hub
from unwrapathon.report.api import create_app

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/run_fixture.json"
REAL_SLUGS = ("spotify_90d", "steam_1145360", "steam_2246340", "gplay_com_google_android_youtube")
URL = "http://127.0.0.1:8000"


@pytest.fixture(autouse=True)
def no_outbound(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Outbound network is forbidden")
    # Do not patch socket.connect: TestClient needs its local event-loop socketpair.
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


def dataset(root, slug="steam_10", created=1):
    directory = root / slug
    directory.mkdir(parents=True, exist_ok=True)
    value = json.loads(FIXTURE.read_text(encoding="utf-8"))
    value["dataset"] = slug
    (directory / "run.json").write_text(json.dumps(value), encoding="utf-8")
    (directory / "dataset.json").write_text(json.dumps({"created_at": created, "window_days": 90}))
    return directory


def hub_for(root, tmp_path, **kwargs):
    return create_hub(root, builds_root=tmp_path / "cache/builds", labels_cache=tmp_path / "cache/labels", **kwargs)


@pytest.mark.parametrize("slug", REAL_SLUGS)
def test_h1_real_dataset_read_endpoints_identical(tmp_path, slug):
    root = ROOT / "data/processed"
    if not (root / slug / "run.json").is_file():
        pytest.skip(f"H1 real dataset absent: data/processed/{slug}/run.json (fresh clones have no local data)")
    hub = hub_for(root, tmp_path, default_dataset=slug, max_loaded=1, offline=True)
    with TestClient(create_app(root / slug / "run.json")) as alone, TestClient(hub, base_url=URL) as routed:
        theme = alone.get("/themes").json()["themes"][0]
        topic = alone.get("/topics").json()["topics"][0]
        record_id = next(iter(alone.app.state.run.records))
        for path in ("/themes", "/topics", f"/themes/{theme['theme_id']}", f"/topics/{topic['topic_id']}",
                     "/emerging", "/emerging?all=true", "/unwrapped", f"/records/{record_id}", "/not-a-route"):
            expected = alone.get(path)
            actual = routed.get(f"/d/{slug}{path}")
            assert (actual.status_code, actual.json()) == (expected.status_code, expected.json()), path
        assert routed.get("/themes").json() == alone.get("/themes").json()
        redirect = routed.get(f"/d/{slug}/themes/", follow_redirects=False)
        assert redirect.status_code == 307
        assert redirect.headers["location"] == URL + f"/d/{slug}/themes"
        assert routed.get(redirect.headers["location"]).json() == alone.get("/themes").json()
        assert list(hub.apps) == [slug]
    hub.apps.clear()
    gc.collect()


def test_h1_default_catalog_and_lru(tmp_path):
    root = tmp_path / "processed"
    for slug, created in (("steam_10", 1), ("steam_20", 3), ("steam_30", 2)):
        dataset(root, slug, created)
    (root / "steam_20/display.json").write_text('{"title":"Twenty"}')
    (root / "steam_20/unwrapped.json").write_text('{}')
    (root / "bad").mkdir()
    (root / "bad/run.json").write_text('{}')
    hub = hub_for(root, tmp_path, max_loaded=2, offline=True)
    with TestClient(hub, base_url=URL) as client:
        assert client.get("/hub").json() == {"builds_enabled": True, "search_enabled": False,
            "offline": True, "call_cap": 400, "default_dataset": "steam_20"}
        rows = client.get("/datasets").json()
        assert [r["slug"] for r in rows] == ["steam_20", "steam_30", "steam_10"]
        assert set(rows[0]) == {"slug", "title", "source_type", "records", "topics", "window",
                                 "created_at", "protected", "loaded", "has_unwrapped", "pulled_days",
                                 "start_date", "end_date", "app_id"}
        assert rows[0]["title"] == "Twenty" and rows[0]["has_unwrapped"]
        assert client.get("/themes").json()["meta"]["dataset"] == "steam_20"
        for slug in ("steam_10", "steam_20", "steam_30"):
            assert client.get(f"/d/{slug}/themes").status_code == 200
        assert list(hub.apps) == ["steam_20", "steam_30"]
        assert [r["slug"] for r in client.get("/datasets").json() if r["loaded"]] == ["steam_20", "steam_30"]
        assert client.get("/d/steam_20/nope").json() == {"detail": "Not Found"}
        assert not (root / "steam_10/display.json").exists()


@pytest.mark.parametrize("slug", ["Upper", "..%2f..", "con", "a" * 65, "missing", "steam_10%5c.."])
def test_invalid_dataset_routes(tmp_path, slug):
    hub = hub_for(tmp_path / "processed", tmp_path)
    with TestClient(hub, base_url=URL) as client:
        assert client.get(f"/d/{slug}/themes").status_code == 404


KINDS = ("/hub", "/datasets", "/search?source=steam&q=10", "/builds", "/builds/missing",
         "/themes", "/d/steam_10/topics", "/d/steam_10/not-found", "/not-found", "/docs")


@pytest.mark.parametrize("path", KINDS)
@pytest.mark.parametrize("host", ["evil.example:8000", "127.0.0.1:9999", "localhost", "127.0.0.1:8000.evil"])
def test_h5_foreign_host_every_endpoint_kind(tmp_path, path, host):
    root = tmp_path / "processed"
    dataset(root)
    with TestClient(hub_for(root, tmp_path), base_url=URL) as client:
        assert client.get(path, headers={"Host": host}).status_code == 403


@pytest.mark.parametrize("method,path", [("POST", "/builds"), ("DELETE", "/builds/missing"),
    ("POST", "/ask"), ("POST", "/ransom"), ("POST", "/d/steam_10/ask"),
    ("POST", "/d/steam_10/ransom"), ("DELETE", "/d/steam_10/nope"), ("POST", "/not-found")])
@pytest.mark.parametrize("headers,status", [({"Origin": "https://foreign.test", "Content-Type": "application/json"}, 403),
    ({"Origin": "null", "Content-Type": "application/json"}, 403),
    ({"Content-Type": "text/plain"}, 415), ({}, 415),
    ({"Host": "evil:8000", "Content-Type": "application/json"}, 403)])
def test_h5_state_changes_guarded_before_dispatch(tmp_path, method, path, headers, status):
    root = tmp_path / "processed"
    dataset(root)
    with TestClient(hub_for(root, tmp_path), base_url=URL) as client:
        assert client.request(method, path, content="{}", headers=headers).status_code == status


@pytest.mark.parametrize("origin", [None, "http://localhost:5173", "http://127.0.0.1:5173"])
def test_h5_allowed_origins_and_no_cors(tmp_path, origin):
    root = tmp_path / "processed"
    dataset(root)
    hub = hub_for(root, tmp_path, offline=True, port=8123)
    with TestClient(hub, base_url="http://localhost:8123") as client:
        headers = {"Origin": origin} if origin else {}
        response = client.post("/d/steam_10/ask", json={"question": "no rehearsal"}, headers=headers)
        assert response.status_code == 503
        preflight = client.options("/builds", headers={"Origin": "http://localhost:5173",
                                                       "Access-Control-Request-Method": "POST"})
        assert "access-control-allow-origin" not in preflight.headers
        assert client.get("/hub", headers={"Host": "localhost:8000"}).status_code == 403


def test_h5_duplicate_headers_rejected(tmp_path):
    with TestClient(hub_for(tmp_path, tmp_path), base_url=URL) as client:
        assert client.get("/hub", headers=[("Host", "127.0.0.1:8000"), ("Host", "evil")]).status_code == 403
        assert client.post("/builds", json={}, headers=[("Origin", "http://localhost:5173"),
                                                        ("Origin", "https://evil")]).status_code == 403


def test_h5_offline_live_build_refused(tmp_path, monkeypatch):
    monkeypatch.setattr("unwrapathon.hub.jobs.subprocess.Popen", lambda *a, **kw: pytest.fail("No child"))
    with TestClient(hub_for(tmp_path / "processed", tmp_path, offline=True), base_url=URL) as client:
        assert client.post("/builds", json={"source": "steam", "app_id": "10"}).status_code == 403
        assert client.get("/search?source=steam&q=Hades").status_code == 403
        assert client.get("/search?source=steam&q=1145360").status_code == 200


def test_shared_client_embedder_and_concurrent_lazy_load(tmp_path, monkeypatch):
    import unwrapathon.embed.model as model_module
    import unwrapathon.hub.app as module

    root = tmp_path / "processed"
    dataset(root, "steam_10")
    dataset(root, "steam_20")
    entered, release = threading.Event(), threading.Event()
    constructions = []
    original = module.create_app
    def tracked(*args, **kwargs):
        constructions.append(args[0])
        return original(*args, **kwargs)
    monkeypatch.setattr(module, "create_app", tracked)
    instances = []
    class FakeEmbedder:
        def __init__(self, name, fallback):
            instances.append(self)
        def load(self):
            entered.set()
            assert release.wait(10)
    monkeypatch.setattr(model_module, "Embedder", FakeEmbedder)
    shared = object()
    hub = hub_for(root, tmp_path, client=shared, max_loaded=1)
    try:
        with ThreadPoolExecutor(4) as pool:
            apps = list(pool.map(hub.load, ["steam_10"] * 4))
        assert len(constructions) == 1 and all(a is apps[0] for a in apps)
        assert entered.wait(3)
        second = hub.load("steam_20")
        assert second.state.ask_client is apps[0].state.ask_client is shared
        assert second.state.ask_model_loading
    finally:
        release.set()
    deadline = time.monotonic() + 5
    while hub.loading and time.monotonic() < deadline:
        time.sleep(0.01)
    first = hub.load("steam_10")
    assert len(instances) == 1
    assert first.state.ask_embedder is second.state.ask_embedder is instances[0]
    assert not first.state.ask_model_loading


def test_h1_redirect_keeps_dataset_prefix_and_matches_standalone(tmp_path):
    root = tmp_path / "processed"
    directory = dataset(root)
    dataset(root, "steam_20", 2)
    hub = hub_for(root, tmp_path, offline=True, default_dataset="steam_20")
    with TestClient(hub, base_url=URL) as client, TestClient(create_app(directory / "run.json")) as alone:
        response = client.get("/d/steam_10/themes/", follow_redirects=False)
        assert response.status_code == 307
        assert response.headers["location"] == URL + "/d/steam_10/themes"
        assert client.get(response.headers["location"]).json() == alone.get("/themes").json()


@pytest.mark.parametrize("path", ["/search?source=steam&q=10", "/d/steam_10/themes"])
def test_h5_foreign_origin_get_rejected(tmp_path, path):
    root = tmp_path / "processed"
    dataset(root)
    with TestClient(hub_for(root, tmp_path, offline=True), base_url=URL) as client:
        assert client.get(path, headers={"Origin": "https://foreign.test"}).status_code == 403


@pytest.mark.parametrize("path", ["*", "invalid"])
def test_non_origin_form_path_never_500(tmp_path, path):
    import asyncio
    hub = hub_for(tmp_path / "processed", tmp_path)
    messages = []
    async def send(message):
        messages.append(message)
    async def receive():
        return {"type": "http.request", "body": b""}
    asyncio.run(hub({"type": "http", "method": "OPTIONS", "path": path,
                     "headers": [(b"host", b"127.0.0.1:8000")]}, receive, send))
    assert messages[0]["status"] in {404, 405}


def test_hub_responds_during_slow_dataset_load(tmp_path, monkeypatch):
    import unwrapathon.hub.app as module
    root = tmp_path / "processed"
    dataset(root)
    entered, release = threading.Event(), threading.Event()
    original = module.create_app
    def slow(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return original(*args, **kwargs)
    monkeypatch.setattr(module, "create_app", slow)
    hub = hub_for(root, tmp_path, offline=True)
    with TestClient(hub, base_url=URL) as client, ThreadPoolExecutor(2) as pool:
        loading = pool.submit(client.get, "/d/steam_10/themes")
        assert entered.wait(2)
        try:
            assert pool.submit(client.get, "/hub").result(timeout=1).status_code == 200
            assert pool.submit(client.get, "/builds").result(timeout=1).status_code == 200
        finally:
            release.set()
        assert loading.result(timeout=3).status_code == 200


def test_build_polling_does_not_wait_for_slow_catalog_scan(tmp_path, monkeypatch):
    import unwrapathon.hub.app as module
    root = tmp_path / "processed"
    dataset(root)
    hub = hub_for(root, tmp_path, offline=True)
    entered, release = threading.Event(), threading.Event()
    original = module.RunArtifact.model_validate_json
    def slow(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return original(*args, **kwargs)
    monkeypatch.setattr(module.RunArtifact, "model_validate_json", slow)
    with TestClient(hub, base_url=URL) as client, ThreadPoolExecutor(2) as pool:
        scanning = pool.submit(client.get, "/datasets")
        assert entered.wait(2)
        try:
            assert pool.submit(client.get, "/builds").result(timeout=1).status_code == 200
        finally:
            release.set()
        assert scanning.result(timeout=3).status_code == 200


def test_catalog_window_falls_back_to_inclusive_record_days_and_is_cached(tmp_path, monkeypatch):
    import unwrapathon.hub.app as module
    root = tmp_path / "processed"
    directory = dataset(root)
    (directory / "dataset.json").write_text('{}')
    value = json.loads((directory / "run.json").read_text())
    for i, record in enumerate(value["records"].values()):
        record["timestamp_source"] = 1_700_000_000 + (i % 3) * 86400
    (directory / "run.json").write_text(json.dumps(value))
    hub = hub_for(root, tmp_path, offline=True)
    assert hub.datasets()[0]["window"] == 3
    monkeypatch.setattr(module.RunArtifact, "model_validate_json", Mock(side_effect=AssertionError("cached")))
    assert hub.datasets()[0]["window"] == 3
    (directory / "dataset.json").write_text('{"window_days": 42}')
    assert hub.datasets()[0]["window"] == 42


def test_h1_real_dataset_absence_skips_clearly(tmp_path, monkeypatch):
    import sys
    monkeypatch.setattr(sys.modules[__name__], "ROOT", tmp_path)
    with pytest.raises(pytest.skip.Exception, match="H1 real dataset absent"):
        test_h1_real_dataset_read_endpoints_identical(tmp_path, "steam_1145360")


@pytest.mark.parametrize("offline,no_model,has_client", [(True, False, True), (False, True, True), (False, False, False)])
def test_no_background_model_when_disabled(tmp_path, monkeypatch, offline, no_model, has_client):
    root = tmp_path / "processed"
    dataset(root)
    monkeypatch.setattr("unwrapathon.hub.app.Thread", lambda *a, **kw: pytest.fail("No model loader"))
    app = hub_for(root, tmp_path, client=object() if has_client else None,
                  offline=offline, no_ask_model=no_model).load("steam_10")
    assert app.state.ask_embedder is None


def test_failed_model_load_leaves_read_endpoints_available(tmp_path, monkeypatch):
    import unwrapathon.embed.model as module
    root = tmp_path / "processed"
    dataset(root)
    class Broken:
        def __init__(self, *a, **kw):
            pass
        def load(self):
            raise ValueError("fixture model failure")
    monkeypatch.setattr(module, "Embedder", Broken)
    hub = hub_for(root, tmp_path, client=object())
    app = hub.load("steam_10")
    deadline = time.monotonic() + 5
    while hub.loading and time.monotonic() < deadline:
        time.sleep(0.01)
    assert app.state.ask_embedder is None and not app.state.ask_model_loading
    with TestClient(hub, base_url=URL) as client:
        assert client.get("/d/steam_10/topics").status_code == 200
        assert client.post("/d/steam_10/ask", json={"question": "fixture"}).status_code == 503


def test_unknown_dataset_paths_never_grow_load_locks(tmp_path):
    hub = hub_for(tmp_path / "processed", tmp_path)
    with TestClient(hub, base_url=URL) as client:
        for i in range(50):
            assert client.get(f"/d/nosuch_{i}/themes").status_code == 404
    assert hub.load_locks == {}


def test_delete_dataset_removes_folder_cache_and_finished_builds(tmp_path):
    root = tmp_path / "processed"
    dataset(root, "steam_10")
    dataset(root, "steam_20", 2)
    builds = tmp_path / "cache/builds"
    for job_id, slug in (("a" * 32, "steam_10"), ("b" * 32, "steam_20")):
        (builds / job_id).mkdir(parents=True)
        (builds / job_id / "job.json").write_text(json.dumps({"job_id": job_id, "slug": slug, "state": "succeeded",
                                                               "started_at": 1, "request": {}}))
    hub = hub_for(root, tmp_path, offline=True)
    json_headers = {"Content-Type": "application/json"}
    with TestClient(hub, base_url=URL) as client:
        assert client.get("/d/steam_10/themes").status_code == 200
        response = client.request("DELETE", "/datasets/steam_10", content="{}", headers=json_headers)
        assert response.status_code == 200 and response.json() == {"slug": "steam_10", "deleted": True}
        assert [r["slug"] for r in client.get("/datasets").json()] == ["steam_20"]
        assert client.get("/d/steam_10/themes").status_code == 404
        assert [j["slug"] for j in client.get("/builds").json()] == ["steam_20"]
        assert client.request("DELETE", "/datasets/steam_10", content="{}", headers=json_headers).status_code == 404
    assert "steam_10" not in hub.apps
    assert sorted(p.name for p in root.iterdir()) == ["steam_20"]
    assert not (builds / ("a" * 32)).exists() and (builds / ("b" * 32)).exists()


def test_delete_dataset_refuses_protected_and_busy(tmp_path):
    root = tmp_path / "processed"
    dataset(root, "spotify_90d")
    dataset(root, "steam_10")
    hub = hub_for(root, tmp_path, offline=True)
    hub.jobs.jobs["c" * 32] = {"job_id": "c" * 32, "slug": "steam_10", "state": "running", "started_at": 1}
    json_headers = {"Content-Type": "application/json"}
    with TestClient(hub, base_url=URL) as client:
        assert client.request("DELETE", "/datasets/spotify_90d", content="{}", headers=json_headers).status_code == 403
        assert client.request("DELETE", "/datasets/steam_10", content="{}", headers=json_headers).status_code == 409
        assert client.request("DELETE", "/datasets/steam_10", content="{}").status_code == 415
    assert (root / "spotify_90d/run.json").is_file() and (root / "steam_10/run.json").is_file()
