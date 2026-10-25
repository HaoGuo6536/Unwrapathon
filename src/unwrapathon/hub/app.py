"""ASGI hub: safety outside routing, unchanged per-dataset APIs inside an LRU."""

import json
import os
import shutil
import time
import uuid
from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock, RLock, Thread

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from unwrapathon.config import Settings
from unwrapathon.hub.jobs import BuildRequest, JobManager
from unwrapathon.hub.search import StoreSearch
from unwrapathon.ingest.cache import pulled_days
from unwrapathon.ingest.targets import PROTECTED, SLUG
from unwrapathon.log import get_logger
from unwrapathon.report.api import create_app
from unwrapathon.report.run_artifact import RunArtifact

logger = get_logger(__name__)
ORIGINS = {"http://127.0.0.1:5173", "http://localhost:5173"}


def _object(path):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _created(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        try:
            return datetime.fromisoformat(value).timestamp()
        except (TypeError, ValueError):
            return 0


class Hub:
    def __init__(self, processed_root, *, client=None, settings=None, offline=False, max_loaded=3,
                 call_cap=400, default_dataset=None, builds_root=None, labels_cache=None,
                 build_command=None, rehearsal_command=None, port=8000, no_ask_model=False,
                 warm_worker=False, worker_command=None):
        if max_loaded < 1 or call_cap < 1 or not 1 <= port <= 65535:
            raise ValueError("max_loaded and call_cap must be positive; port must be in [1, 65535]")
        if default_dataset is not None and SLUG.fullmatch(default_dataset) is None:
            raise ValueError("Invalid default dataset slug")
        self.root = Path(processed_root).resolve()
        # Question model loading mutates process-wide offline flags later.
        build_environment = os.environ.copy()
        self.client = None if offline else client
        self.settings = settings if settings is not None else Settings()
        self.offline, self.max_loaded, self.call_cap = offline, max_loaded, call_cap
        self.default_dataset, self.port, self.no_ask_model = default_dataset, port, no_ask_model
        self.lock = RLock()
        self.apps = OrderedDict()
        self.load_locks = {}
        self.generations = {}
        self.embedders = {}
        self.loading = set()
        self.model_failures = set()
        self.catalog = {}
        self.jobs = JobManager(self.root, offline=offline, call_cap=call_cap, builds_root=builds_root,
                               labels_cache=labels_cache, build_command=build_command,
                               rehearsal_command=rehearsal_command, on_terminal=self.evict, lock=self.lock,
                               environment=build_environment, warm_worker=warm_worker,
                               worker_command=worker_command)
        self.search = StoreSearch(self.root, offline=offline)

        @asynccontextmanager
        async def lifespan(app):
            yield
            await run_in_threadpool(self.jobs.close)

        self.api = FastAPI(title="Attributable Theme Tracker Hub", lifespan=lifespan)
        self.state = self.api.state
        self.state.hub = self

        @self.api.get("/hub")
        def hub_info():
            return {"builds_enabled": True, "search_enabled": not offline, "offline": offline,
                    "call_cap": call_cap, "default_dataset": self.default()}

        @self.api.get("/datasets")
        def datasets():
            return self.datasets()

        @self.api.delete("/datasets/{slug}")
        def delete_dataset(slug: str):
            return self.delete(slug)

        @self.api.post("/builds", status_code=202)
        def build(request: BuildRequest):
            try:
                return self.jobs.submit(request)
            except HTTPException as exc:
                if isinstance(exc.detail, dict):
                    return JSONResponse(exc.detail, status_code=exc.status_code)
                raise

        @self.api.get("/builds")
        def builds():
            return self.jobs.list()

        @self.api.get("/builds/{job_id}")
        def get_build(job_id: str):
            return self.jobs.get(job_id)

        @self.api.delete("/builds/{job_id}")
        def cancel_build(job_id: str):
            return self.jobs.cancel(job_id)

        @self.api.get("/search")
        async def search(source: str, q: str, lang: str = "en", country: str = "us"):
            return await self.search.search(source, q, lang, country)

    def _directory(self, slug):
        if SLUG.fullmatch(slug) is None:
            raise HTTPException(404, "Unknown dataset")
        directory = self.root / slug
        if directory.is_symlink() or directory.resolve() != directory.absolute():
            raise HTTPException(404, "Unknown dataset")
        target = directory / "run.json"
        if not target.is_file() or target.is_symlink():
            raise HTTPException(404, "Unknown dataset")
        return directory

    def datasets(self):
        # Disk scans and snapshot validation can be large. Never monopolise the
        # job/LRU lock; only snapshot and publish the small catalog entries under it.
        with self.lock:
            catalog = self.catalog.copy()
            generations = self.generations.copy()
        rows = []
        for directory in sorted(self.root.iterdir()) if self.root.is_dir() else []:
            try:
                directory = self._directory(directory.name)
                target = directory / "run.json"
                stat = target.stat()
                signature = stat.st_mtime_ns, stat.st_size
                cached = catalog.get(directory.name)
                if cached is None or cached[0] != signature:
                    run = RunArtifact.model_validate_json(target.read_text(encoding="utf-8"))
                    if run.dataset != directory.name:
                        continue
                    days = [datetime.fromtimestamp(r.timestamp_source, UTC).date() for r in run.records.values()]
                    summary = {"source_type": run.source_type.value,
                               "records": run.meta.counts.records,
                               "topics": sum(not topic.set_aside for topic in run.topics),
                               "window": (max(days) - min(days)).days + 1 if days else None,
                               "first_day": min(days).isoformat() if days else None,
                               "last_day": max(days).isoformat() if days else None}
                    with self.lock:
                        if self.generations.get(directory.name, 0) == generations.get(directory.name, 0):
                            self.catalog[directory.name] = signature, summary
                else:
                    summary = cached[1]
                manifest = _object(directory / "dataset.json")
                title = _object(directory / "display.json").get("title")
                window = manifest.get("window_days")
                first_day, last_day = summary.get("first_day"), summary.get("last_day")
                # One app's per-app raw cache folders name it; the Build page refills a rebuild from it.
                apps = {Path(name).parent.name for name in manifest.get("raw_files") or [] if isinstance(name, str)}
                with self.lock:
                    loaded = directory.name in self.apps
                rows.append(dict(slug=directory.name, title=title if isinstance(title, str) else directory.name,
                                 **{key: value for key, value in summary.items() if key not in ("first_day", "last_day", "window")},
                                 window=window if window is not None else summary["window"],
                                 # The requested range when the build had one, else its reviews' days.
                                 start_date=manifest.get("start_date") or first_day,
                                 end_date=manifest.get("end_date") or last_day,
                                 app_id=apps.pop() if len(apps) == 1 else None,
                                 created_at=manifest.get("created_at"), protected=directory.name in PROTECTED,
                                 pulled_days=pulled_days(manifest.get("raw_files") or [], time.time()),
                                 loaded=loaded, has_unwrapped=(directory / "unwrapped.json").is_file()))
            except (HTTPException, OSError, ValueError, OverflowError):
                continue
        return sorted(rows, key=lambda row: (_created(row["created_at"]), row["slug"]), reverse=True)

    def default(self):
        if self.default_dataset is not None:
            return self.default_dataset
        rows = self.datasets()
        return rows[0]["slug"] if rows else None

    def evict(self, slug):
        with self.lock:
            self.apps.pop(slug, None)
            self.catalog.pop(slug, None)
            self.generations[slug] = self.generations.get(slug, 0) + 1

    def delete(self, slug):
        directory = self._directory(slug)
        if slug in PROTECTED:
            raise HTTPException(403, "Protected dataset; never deleted from the hub")
        with self.lock:
            if self.jobs.busy(slug):
                raise HTTPException(409, "Dataset is being built; cancel the build first")
            self.evict(slug)
            # One rename takes the folder out of the catalog at once; a dot never matches SLUG,
            # so a leftover is never listed. Open files (Windows) fail the rename, not half the delete.
            trash = self.root / f".deleted-{slug}-{uuid.uuid4().hex}"
            try:
                directory.rename(trash)
            except OSError:
                raise HTTPException(409, "Dataset files are in use; try again") from None
            self.jobs.forget(slug)
        shutil.rmtree(trash, ignore_errors=True)
        return {"slug": slug, "deleted": True}

    def _load_embedder(self, model):
        embedder = None
        try:
            from unwrapathon.embed.model import Embedder

            os.environ.setdefault("HF_HUB_OFFLINE", "1")
            candidate = Embedder(model, fallback=None)
            candidate.load()
            embedder = candidate
        except Exception as exc:  # noqa: BLE001 -- cards and rehearsed questions stay available.
            logger.warning("Question model unavailable (%s); rehearsed questions remain available",
                           type(exc).__name__)
        finally:
            with self.lock:
                self.loading.discard(model)
                if embedder is None:
                    self.model_failures.add(model)
                else:
                    self.embedders[model] = embedder
                for app in self.apps.values():
                    if app.state.run.meta.embedding_model == model:
                        app.state.ask_embedder = embedder
                        app.state.ask_model_loading = False

    def load(self, slug):
        self._directory(slug)  # Unknown slugs never get a lock entry.
        with self.lock:
            load_lock = self.load_locks.setdefault(slug, Lock())
        with load_lock:
            with self.lock:
                if self.jobs.busy(slug):
                    raise HTTPException(503, "Dataset is being rebuilt")
                if slug in self.apps:
                    self.apps.move_to_end(slug)
                    return self.apps[slug]
                generation = self.generations.get(slug, 0)
            directory = self._directory(slug)
            try:
                app = create_app(directory / "run.json", client=self.client, settings=self.settings,
                                 offline=self.offline)
            except (OSError, ValueError):
                raise HTTPException(404, "Invalid dataset snapshot") from None
            if app.state.run.dataset != slug:
                raise HTTPException(404, "Invalid dataset snapshot")
            with self.lock:
                if self.jobs.busy(slug) or self.generations.get(slug, 0) != generation:
                    raise HTTPException(503, "Dataset changed while loading; retry")
                self.apps[slug] = app
                while len(self.apps) > self.max_loaded:
                    self.apps.popitem(last=False)
                model = app.state.run.meta.embedding_model
                if self.client is not None and not self.no_ask_model and model is not None:
                    app.state.ask_embedder = self.embedders.get(model)
                    if model not in self.embedders and model not in self.model_failures:
                        app.state.ask_model_loading = True
                        if model not in self.loading:
                            self.loading.add(model)
                            Thread(target=self._load_embedder, args=(model,),
                                   name="hub-ask-model", daemon=True).start()
            return app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self.api(scope, receive, send)
        if scope["type"] != "http":
            return await send({"type": "websocket.close", "code": 1008})
        # Inspect raw pairs: duplicate Host/Origin headers must not bypass the allow-list.
        headers = {}
        for key, value in scope["headers"]:
            headers.setdefault(key.lower(), []).append(value.decode("latin-1"))
        hosts = {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}
        origins = headers.get(b"origin", [])
        error = None
        if len(headers.get(b"host", [])) != 1 or headers[b"host"][0] not in hosts:
            error = 403, "Forbidden Host"
        elif origins and (len(origins) != 1 or origins[0] not in ORIGINS):
            error = 403, "Forbidden Origin"
        elif scope["method"] in {"POST", "DELETE", "PUT", "PATCH"}:
            content = headers.get(b"content-type", [])
            if len(content) != 1 or content[0].split(";", 1)[0].strip().lower() != "application/json":
                error = 415, "Content-Type must be application/json"
        if error:
            return await JSONResponse({"detail": error[1]}, status_code=error[0])(scope, receive, send)
        path = scope["path"]
        if not path.startswith("/"):
            return await JSONResponse({"detail": "Not Found"}, status_code=404)(scope, receive, send)
        if path.split("/", 2)[1] in {"hub", "datasets", "builds", "search"}:
            return await self.api(scope, receive, send)
        try:
            prefix = ""
            if path.startswith("/d/"):
                parts = path.split("/", 3)
                slug = parts[2]
                prefix = "/d/" + slug
            else:
                slug = await run_in_threadpool(self.default)

            if slug is None:
                raise HTTPException(404, "No datasets available")
            app = await run_in_threadpool(self.load, slug)
        except HTTPException as exc:
            return await JSONResponse({"detail": exc.detail}, status_code=exc.status_code)(scope, receive, send)
        # Like Mount: the router strips root_path, but redirects see the full path.
        child_scope = {**scope, "root_path": scope.get("root_path", "") + prefix}
        await app(child_scope, receive, send)


def create_hub(processed_root, *, client=None, settings=None, offline=False, max_loaded=3,
               call_cap=400, default_dataset=None, builds_root=None, labels_cache=None,
               build_command=None, rehearsal_command=None, port=8000, no_ask_model=False,
               warm_worker=False, worker_command=None):
    return Hub(processed_root, client=client, settings=settings, offline=offline, max_loaded=max_loaded,
               call_cap=call_cap, default_dataset=default_dataset, builds_root=builds_root,
               labels_cache=labels_cache, build_command=build_command, rehearsal_command=rehearsal_command,
               port=port, no_ask_model=no_ask_model, warm_worker=warm_worker,
               worker_command=worker_command)
