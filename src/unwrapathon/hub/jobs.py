"""Single-flight, durable build jobs. Only this module publishes display sidecars."""

import copy
import json
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import time
import uuid
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path
from threading import Event, RLock, Thread
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from unwrapathon.ingest.cache import pulled_days
from unwrapathon.ingest.targets import (
    PROTECTED,
    SLUG,
    dataset_name,
    valid_gplay_package,
    valid_steam_id,
)
from unwrapathon.io import write_json_atomic
from unwrapathon.log import get_logger
from unwrapathon.paths import cache_dir, raw_path
from unwrapathon.report.run_artifact import RunArtifact
from unwrapathon.report.unwrapped import FIXED_QUESTION

ROOT = Path(__file__).resolve().parents[3]
logger = get_logger(__name__)
STAGES = ("pull", "ingest", "embed", "themes", "temporal", "label", "purity", "group",
          "report", "unwrapped", "rehearse")
ACTIVE = {"queued", "running"}
CACHED_HINT = "Reusing cached reviews where available; applying the selected days and review limit."
REHEARSAL_HINT = "the note card was not rehearsed; it stays withheld"
SMALL_HINT = ("small pulls can give no themes because of the cluster floor; try larger "
              "--max-items/--days. Raw caches are per app per day: delete the named raw file "
              "to re-pull today, or wait for a later day. A new dataset name alone reuses it.")
STORE_DOWN = ("Could not fetch reviews: {store} is not responding or is refusing requests. Try again in a "
              "few minutes; datasets you already built still open. ({detail})")
STORE_FAILURE = re.compile(r"GetAppReviews (?:request failed|HTTP 429|HTTP 5\d\d)|Google Play pull ended early|"
                           r"ConnectError|ConnectTimeout|ReadTimeout|URLError|getaddrinfo|timed out")
HINTS = {
    "quota_stopped": "resume after the daily reset; answers so far are cached",
    "capped": "resume to continue; answers so far are cached",
    "cancelled": "build cancelled; answers so far are cached",
    "interrupted": "hub stopped during this build; resume to continue from cached answers",
}


def pull_day(end_date: str | None) -> date:
    """The day a build's raw pull is cached under: today, or an earlier end date."""
    today = datetime.now(UTC).date()
    return min(today, date.fromisoformat(end_date)) if end_date else today


class BuildRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    source: Literal["steam", "gplay"]
    app_id: str = Field(min_length=1, max_length=150)
    days: int = Field(default=90, ge=1)
    max_items: int = Field(default=10000, ge=1)
    language: str = Field(default="english", pattern=r"^[a-z]{2,20}$")
    lang: str = Field(default="en", pattern=r"^[a-z]{2}(-[A-Z]{2})?$")
    country: str = Field(default="us", pattern=r"^[a-z]{2}$")
    rebuild: bool = False
    offline: bool = False
    rehearse_c8: bool = True
    title: str | None = Field(default=None, max_length=120)
    # PLAN-020 D3: pull the newest chunk first and extend while there are too few topics;
    # 0 pulls the whole window at once (the "Add 30 more days" control sends 0).
    chunk_days: int = Field(default=0, ge=0)
    min_topics: int = Field(default=5, ge=0, le=50)
    # Last UTC day of the window (inclusive); days counts back from it. None ends now.
    end_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")

    @model_validator(mode="after")
    def target(self):
        valid = valid_steam_id if self.source == "steam" else valid_gplay_package
        if not valid(self.app_id):
            raise ValueError("invalid source app ID")
        if self.end_date is not None:
            try:
                end = date.fromisoformat(self.end_date)
            except ValueError:
                raise ValueError("end_date must be a real date") from None
            if end > datetime.now(UTC).date():
                raise ValueError("end_date must not be in the future")
        # The derived name must also be routable. Never truncate or repair an ID.
        if SLUG.fullmatch(self.slug) is None:
            raise ValueError("derived dataset name must contain 1–64 lowercase letters, digits or underscores")
        raw_path(self.raw_source, pull_day(self.end_date), app=self.app_id)
        return self

    @property
    def slug(self):
        return dataset_name(self.source, [self.app_id])

    @property
    def raw_source(self):
        return "steam" if self.source == "steam" else "app_store"

    def argv(self, prefix):
        command = [*prefix, "--" + self.source, self.app_id, "--no-serve", "--ui", "none",
                   "--days", str(self.days), "--max-items", str(self.max_items),
                   "--chunk-days", str(self.chunk_days), "--min-topics", str(self.min_topics)]
        if self.source == "steam":
            command.extend(["--language", self.language])
        else:
            command.extend(["--lang", self.lang, "--country", self.country])
        if self.end_date is not None:
            command.extend(["--end-date", self.end_date])
        if self.rebuild:
            command.append("--rebuild")
        if self.offline:
            command.append("--offline")
        return command


def _windows_kernel():
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    signatures = {
        "OpenProcess": ([wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE),
        "GetProcessTimes": ([wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4, wintypes.BOOL),
        "WaitForSingleObject": ([wintypes.HANDLE, wintypes.DWORD], wintypes.DWORD),
        "CloseHandle": ([wintypes.HANDLE], wintypes.BOOL),
        "CreateJobObjectW": ([ctypes.c_void_p, wintypes.LPCWSTR], wintypes.HANDLE),
        "SetInformationJobObject": ([wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD], wintypes.BOOL),
        "AssignProcessToJobObject": ([wintypes.HANDLE, wintypes.HANDLE], wintypes.BOOL),
        "GetCurrentProcess": ([], wintypes.HANDLE),
    }
    for name, (args, result) in signatures.items():
        function = getattr(kernel, name)
        function.argtypes, function.restype = args, result
    return kernel


def process_created(pid):
    """An identity token only for a live PID; never confuse a reused PID with our child."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return None
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        kernel = _windows_kernel()
        handle = kernel.OpenProcess(0x1000 | 0x100000, False, pid)
        if not handle:
            return None
        try:
            if kernel.WaitForSingleObject(handle, 0) != 258:  # WAIT_TIMEOUT = still running
                return None
            times = [wintypes.FILETIME() for _ in range(4)]
            if not kernel.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)):
                raise ctypes.WinError(ctypes.get_last_error())
            return (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
        finally:
            kernel.CloseHandle(handle)
    try:
        stat = Path(f"/proc/{pid}/stat")
        if stat.exists():
            # Linux field 22, after the command (which may itself contain spaces).
            fields = stat.read_text().rsplit(")", 1)[1].split()
            return None if fields[0] == "Z" else fields[19]
        result = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)],
                                capture_output=True, text=True, timeout=3, check=False)
        return result.stdout.strip() or None
    except (OSError, IndexError, subprocess.SubprocessError):
        return None


class _WindowsJob:
    """Only the hub owns this non-inheritable handle; hub death kills the tree."""

    def __init__(self, process_handle):
        import ctypes
        from ctypes import wintypes

        class BasicLimits(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class IoCounters(ctypes.Structure):
            _fields_ = [(name, ctypes.c_uint64) for name in
                        ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                         "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

        class ExtendedLimits(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", BasicLimits), ("IoInfo", IoCounters),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        self.kernel = _windows_kernel()
        self.handle = self.kernel.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = ExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        try:
            if not self.kernel.SetInformationJobObject(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
                raise ctypes.WinError(ctypes.get_last_error())
            if not self.kernel.AssignProcessToJobObject(self.handle, process_handle):
                raise ctypes.WinError(ctypes.get_last_error())
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None


def contain_hub_process():
    """Put this process in a kill-on-close Job Object, so every build is born inside it.

    A build is assigned to its own job only after Popen returns, and the venv launcher can start
    the real interpreter in between. Children inherit their parent's job, so a hub that is itself
    contained takes every descendant with it when it dies, however it dies. Windows only.
    """
    if os.name != "nt":
        return None
    return _WindowsJob(_windows_kernel().GetCurrentProcess())


def stop_pid_tree(pid):
    """Signal only after checking identity, or for a fresh owned Popen."""
    if os.name == "nt":
        result = subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)],
                                capture_output=True, timeout=3, check=False)
        if result.returncode and process_created(pid) is not None:
            raise RuntimeError("taskkill could not stop the build process tree")
    else:
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def stop_tree(child):
    """Hard-stop only a process group/tree this runner created, including grandchildren."""
    was_running = child.poll() is None
    stop_pid_tree(child.pid)
    child.wait(timeout=1)
    return was_running and child.returncode != 0


class JobManager:
    def __init__(self, processed_root, *, offline=False, call_cap=400, builds_root=None,
                 labels_cache=None, build_command=None, rehearsal_command=None,
                 on_terminal=None, lock=None, environment=None, warm_worker=False,
                 worker_command=None):
        self.processed_root = Path(processed_root).resolve()
        self.builds_root = Path(builds_root) if builds_root is not None else cache_dir("builds")
        self.labels_cache = Path(labels_cache) if labels_cache is not None else cache_dir("labels")
        self.build_command = list(build_command) if build_command is not None else [
            sys.executable, str(ROOT / "scripts/build_dataset.py")]
        self.rehearsal_command = list(rehearsal_command) if rehearsal_command is not None else [
            sys.executable, str(ROOT / "scripts/prerun_ransom.py")]
        self.offline, self.call_cap = offline, call_cap
        self.on_terminal = on_terminal or (lambda slug: None)
        self.environment = dict(os.environ if environment is None else environment)
        self.lock = lock if lock is not None else RLock()
        self.jobs = {}
        self.thread = None
        self.cancel_event = Event()
        self.closed = False
        self.cleanup_failed = False
        self.saved = {}
        # PLAN-020 D5: one spare worker, already warm, runs the next build in-process.
        self.warm_worker = warm_worker
        self.worker_command = list(worker_command) if worker_command is not None else [
            sys.executable, "-m", "unwrapathon.hub.worker"]
        self.spare = None
        self._stop_orphan_spare()
        for path in self.builds_root.glob("*/job.json"):
            try:
                job = json.loads(path.read_text(encoding="utf-8"))
                if job["job_id"] != path.parent.name or not isinstance(job["started_at"], (float, int)):
                    continue
                if job["state"] in ACTIVE:
                    pid, created = job.get("child_pid"), job.get("child_created_at")
                    if created is not None and process_created(pid) == created:
                        try:
                            stop_pid_tree(pid)
                            self._warning(job, f"Stopped orphan build process tree PID {pid} on restart")
                        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                            self.cleanup_failed = True
                            self._warning(job, f"Could not stop orphan build PID {pid}: {exc}; builds disabled")
                    job.update(state="interrupted", hint=HINTS["interrupted"])
                    self._save(job, clock=False)  # The hub was down; keep the last measured time.
                    self.on_terminal(job["slug"])
                self.jobs[job["job_id"]] = job
            except (OSError, ValueError, KeyError, TypeError):
                continue
        self._spawn_spare()

    def _child_environment(self):
        return {**self.environment, "PYTHONUNBUFFERED": "1",
                "UNWRAPATHON_DATA_DIR": str(self.processed_root.parent)}

    def _stop_orphan_spare(self):
        """A spare left by a hub that died without its Job Object (POSIX) is stopped here."""
        path = self.builds_root / "spare.json"
        try:
            spare = json.loads(path.read_text(encoding="utf-8"))
            if spare["created"] is not None and process_created(spare["pid"]) == spare["created"]:
                stop_pid_tree(spare["pid"])
        except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError):
            pass

    def _spawn_spare(self):
        """Start warming the next worker; a failure only means the next build runs cold."""
        if not self.warm_worker or self.closed or self.cleanup_failed or self.spare is not None:
            return
        options = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
                   else {"start_new_session": True})
        try:
            child = subprocess.Popen(self.worker_command, cwd=ROOT, env=self._child_environment(),
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, encoding="utf-8", errors="replace", **options)
        except OSError as exc:
            logger.warning("Could not start a warm build worker (%s); builds run cold", exc)
            return
        custody = None
        if os.name == "nt":
            try:
                custody = _WindowsJob(int(child._handle))
            except OSError as exc:
                logger.warning("Warm worker Job Object assignment failed (%s)", exc)
        self.spare = child, custody
        try:
            self.builds_root.mkdir(parents=True, exist_ok=True)
            write_json_atomic(self.builds_root / "spare.json",
                              {"pid": child.pid, "created": process_created(child.pid)})
        except OSError:
            pass

    def _take_spare(self):
        spare, self.spare = self.spare, None
        if spare is not None and spare[0].poll() is None:
            return spare
        if spare is not None:
            self._discard_spare(spare)
        return None

    def _discard_spare(self, spare):
        child, custody = spare
        try:
            if child.poll() is None:
                stop_tree(child)
        except Exception:  # noqa: BLE001 -- an unstoppable spare disables further builds.
            self.cleanup_failed = True
        finally:
            for stream in (child.stdin, child.stdout):
                try:
                    stream.close()
                except OSError:
                    pass
            if custody is not None:
                custody.close()

    def _save(self, job, *, clock=True):
        now = time.monotonic()
        previous = self.saved.get(job["job_id"])
        if previous and previous[1] == job["state"] and now - previous[0] < 1:
            return
        if clock and (job["state"] in ACTIVE or previous is None or previous[1] != job["state"]):
            job["elapsed_s"] = max(0, time.time() - job["started_at"])
        write_json_atomic(self.builds_root / job["job_id"] / "job.json", job)
        self.saved[job["job_id"]] = now, job["state"]

    def _warning(self, job, message):
        logger.warning(message)
        line = "WARNING: " + message
        with (self.builds_root / job["job_id"] / "log.txt").open("a", encoding="utf-8") as log:
            log.write(line + "\n")
        job["log_tail"] = [*job.get("log_tail", []), line][-200:]

    def _view(self, job, *, detail=True):
        result = copy.deepcopy({k: v for k, v in job.items() if detail or k != "log_tail"})
        if result["state"] in ACTIVE:
            result["elapsed_s"] = max(0, time.time() - result["started_at"])
        return result

    def get(self, job_id):
        with self.lock:
            if job_id not in self.jobs:
                raise HTTPException(404, "Unknown build")
            return self._view(self.jobs[job_id])

    def list(self):
        with self.lock:
            return [self._view(j, detail=False) for j in sorted(self.jobs.values(),
                                                 key=lambda j: j["started_at"], reverse=True)]

    def busy(self, slug):
        with self.lock:
            return any(j["slug"] == slug and j["state"] in ACTIVE for j in self.jobs.values())

    def forget(self, slug):
        """Drop a deleted dataset's finished builds, so no row still offers to open it."""
        with self.lock:
            for job_id in [j["job_id"] for j in self.jobs.values() if j["slug"] == slug and j["state"] not in ACTIVE]:
                del self.jobs[job_id]
                self.saved.pop(job_id, None)
                shutil.rmtree(self.builds_root / job_id, ignore_errors=True)

    def submit(self, request: BuildRequest):
        with self.lock:
            if self.closed or self.cleanup_failed:
                raise HTTPException(503, "Hub is shutting down or process-tree cleanup needs attention")
            if request.slug in PROTECTED:
                raise HTTPException(403, "Protected dataset; never rebuilt by this command")
            if self.offline and not request.offline:
                raise HTTPException(403, "Offline hub refuses live builds; use offline=true")
            if self.thread is not None and self.thread.is_alive():
                raise HTTPException(409, "Another build is running")
            directory = self.processed_root / request.slug
            if directory.is_symlink() or directory.resolve() != directory.absolute():
                raise HTTPException(422, "Dataset destination must not traverse a link")
            if directory.exists() and not request.rebuild:
                raise HTTPException(409, {"exists": True, "slug": request.slug})
            if directory.exists():
                if not (directory / "dataset.json").is_file():
                    raise HTTPException(422, "an earlier build stopped before ingest; delete "
                                        f"data/processed/{request.slug} to start again (it is regenerable)")
                # Match the CLI's same-source/same-app rebuild contract before spawning.
                try:
                    manifest = json.loads((directory / "dataset.json").read_text(encoding="utf-8"))
                    files = manifest["raw_files"]
                    if not isinstance(files, list) or not files or manifest["source_type"] != request.raw_source:
                        raise ValueError("source or raw_files mismatch")
                    for filename in files:
                        path = Path(filename)
                        if (path.parent.name.lower() != request.app_id.lower()
                                or path.resolve() != raw_path(request.raw_source, path.stem,
                                                             app=path.parent.name).resolve()):
                            raise ValueError("app mismatch")
                except (OSError, ValueError, TypeError, KeyError):
                    raise HTTPException(422, "Incomplete or incompatible dataset.json; cannot rebuild") from None
            cached = raw_path(request.raw_source, pull_day(request.end_date), app=request.app_id).is_file()
            job = {"job_id": uuid.uuid4().hex, "slug": request.slug, "request": request.model_dump(),
                   "state": "queued", "stage": "pull", "stages_done": [], "started_at": time.time(),
                   "elapsed_s": 0, "gemini_answers": 0, "call_cap": self.call_cap,
                   "raw": {"cached_today": cached, "records": None},
                   "summary": {"records": None, "themes": None, "topics": None, "verdicts": {}},
                   "error": None, "hint": CACHED_HINT if cached else None, "log_tail": []}
            self._save(job)
            self.jobs[job["job_id"]] = job
            self.cancel_event = Event()
            self.thread = Thread(target=self._run, args=(job, request),
                                 name="hub-build-" + job["job_id"], daemon=True)
            self.thread.start()
            return self._view(job)

    def cancel(self, job_id):
        with self.lock:
            job = self.get(job_id)
            thread = self.thread
            if job["state"] in ACTIVE:
                self.cancel_event.set()
        if job["state"] in ACTIVE and thread is not None:
            thread.join(timeout=5)
        return self.get(job_id)

    def close(self):
        with self.lock:
            self.closed = True
            self.cancel_event.set()
            thread = self.thread
            spare, self.spare = self.spare, None
        if thread is not None:
            thread.join(timeout=5)
        if spare is not None:
            self._discard_spare(spare)

    def _done(self, job, stage):
        index = STAGES.index(stage)
        # Stage lines mean completion, not start. Pull has no timer line.
        job["stages_done"] = list(STAGES[:index + 1])
        job["stage"] = STAGES[min(index + 1, len(STAGES) - 1)]

    def _line(self, job, line):
        with self.lock:
            job["log_tail"] = [*job["log_tail"], line][-200:]
            stage = re.fullmatch(r"(\w+): \d+(?:\.\d+)?s", line)
            if stage and stage[1] in STAGES:
                self._done(job, stage[1])
            raw = re.fullmatch(r"[^\r\n]+: (\d+) non-empty raw records", line)
            fetch = re.search(r"Steam fetch window (\d+:\d+): (\d+) reviews; (\d+) pages", line)
            if fetch:
                windows = job["raw"].setdefault("fetch_windows", {})
                previous = windows.get(fetch[1], {"reviews": 0, "pages": 0})
                windows[fetch[1]] = {"reviews": max(previous["reviews"], int(fetch[2])),
                                     "pages": max(previous["pages"], int(fetch[3]))}
                job["raw"]["fetched_reviews"] = sum(row["reviews"] for row in windows.values())
                job["raw"]["fetched_pages"] = sum(row["pages"] for row in windows.values())
            if raw:
                job["raw"]["records"] = int(raw[1])
                self._done(job, "pull")
            if ": cached (" in line and pull_day(job["request"].get("end_date")).isoformat() + ".jsonl" in line:
                job["raw"]["cached_today"] = True
                job["hint"] = job["hint"] or CACHED_HINT
            if (raw and int(raw[1]) == 0) or re.match(r"^FAILED [^:]+: 0 reviews in\b", line):
                job["hint"] = "widen the window or check the language"
            if (("fewer than 2 themes" in line or line.startswith("HINT: "))
                    and job["hint"] != "widen the window or check the language"):
                job["hint"] = line[6:] if line.startswith("HINT: ") else SMALL_HINT
            if line.startswith("FAILED "):
                job["error"] = line
                # The pull's own lines (or the traceback of a child pull) say whether the store
                # stopped answering; say so plainly instead of "exit 1".
                if line.startswith("FAILED pull ") and any(STORE_FAILURE.search(seen) for seen in job["log_tail"][-40:]):
                    job["error"] = STORE_DOWN.format(
                        store="Steam" if job["request"]["source"] == "steam" else "Google Play", detail=line[7:])

            summary = re.fullmatch(r"Records: (\d+); themes: (\d+); topics: (\d+)", line)
            if summary:
                job["summary"].update(zip(("records", "themes", "topics"), map(int, summary.groups())))
            if line.startswith("Theme verdicts (including children): "):
                job["summary"]["verdicts"] = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", line)}
            self._save(job)

    def _answer_count(self, baseline, audit, audit_offset):
        count = len({p.name for p in self.labels_cache.glob("*.json")} - baseline)
        try:
            with audit.open("rb") as stream:
                stream.seek(audit_offset)
                for line in stream:
                    try:
                        count += len(json.loads(line)["attempts"])
                    except (ValueError, KeyError, TypeError):
                        pass  # A partially appended line will be counted on the next poll.
        except FileNotFoundError:
            pass
        return count

    def _execute(self, command, job, request, count_answers, *, build=True, spare=None):
        if self.cancel_event.is_set():
            if spare is not None:
                self._discard_spare(spare)
            return "cancelled"
        environment = self._child_environment()
        # build_dataset.py owns --offline behaviour. Model-loader mutations made
        # after hub creation must never leak into live builds or resumes.
        if not build:
            # Reserve a persistence slot for the next child's identity. No child
            # should run with only the preceding step's PID durable on disk.
            last = self.saved.get(job["job_id"], (0, None))[0]
            if self.cancel_event.wait(max(0, last + 1 - time.monotonic())):
                return "cancelled"
        options = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
                   else {"start_new_session": True})
        if spare is not None:
            # The warm worker runs build_dataset.py's argv in-process (the interpreter and
            # script path are its own); it was already in its own group and Job Object.
            child, custody = spare
        else:
            child = subprocess.Popen(command, cwd=ROOT, env=environment, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                     **options)
            custody = None
        try:
            if spare is not None:
                child.stdin.write(json.dumps({"argv": command[2:]}) + "\n")
                child.stdin.close()
            elif os.name == "nt":
                try:
                    custody = _WindowsJob(int(child._handle))
                except OSError as exc:
                    self._warning(job, f"Job Object assignment failed ({exc}); using PID identity recovery on restart")
            with self.lock:
                job.update(state="running", child_pid=child.pid, child_created_at=process_created(child.pid))
                self._save(job)
        except BaseException:
            try:
                stop_tree(child)
            except Exception:
                self.cleanup_failed = True
                raise
            finally:
                child.stdout.close()
                if custody is not None:
                    custody.close()
            raise
        quota_stopped = False
        lines = queue.Queue()

        def read_output():
            try:
                for line in child.stdout:
                    lines.put(line.rstrip("\r\n"))
            finally:
                lines.put(None)

        reader = Thread(target=read_output, name="hub-build-output", daemon=True)
        reader.start()
        stopped = Event()
        outcome = {}

        def watchdog():
            # No catalog/job lock here: a large snapshot load, a busy disk or a blocked
            # stdout consumer must not delay killing a tree that has reached its cap.
            try:
                while not stopped.is_set():
                    if child.poll() is not None:
                        return
                    if self.cancel_event.is_set() or count_answers() >= self.call_cap:
                        if stop_tree(child):
                            outcome["state"] = "cancelled" if self.cancel_event.is_set() else "capped"
                        return
                    stopped.wait(0.1)
            except Exception as exc:  # noqa: BLE001 -- fail closed if tree custody is uncertain.
                self.cleanup_failed = True
                outcome["error"] = exc

        monitor = Thread(target=watchdog, name="hub-build-watchdog", daemon=True)
        monitor.start()
        ended = False
        try:
            with (self.builds_root / job["job_id"] / "log.txt").open("a", encoding="utf-8") as log:
                while True:
                    count = count_answers()
                    with self.lock:
                        if count != job["gemini_answers"]:
                            job["gemini_answers"] = count
                        self._save(job)
                    if "error" in outcome:
                        raise RuntimeError("Process-tree cleanup failed; further builds disabled") from outcome["error"]
                    try:
                        line = lines.get(timeout=0.1)
                    except queue.Empty:
                        line = ""
                    if line is None:
                        ended = True
                    elif line:
                        log.write(line + "\n")
                        log.flush()
                        self._line(job, line)
                        if build and re.match(r"^purity: quota stop(?:;|$)", line):
                            quota_stopped = True
                    if child.poll() is not None and ended and lines.empty():
                        break
            stopped.set()
            monitor.join(timeout=4)
            if "error" in outcome:
                raise RuntimeError("Process-tree cleanup failed; further builds disabled") from outcome["error"]
            count = count_answers()
            with self.lock:
                job["gemini_answers"] = count
            if "state" in outcome:
                return outcome["state"]
            if child.returncode == 2 and quota_stopped:
                return "quota_stopped"
            return "succeeded" if child.returncode == 0 else "failed"
        finally:
            stopped.set()
            monitor.join(timeout=4)
            try:
                if child.poll() is None:
                    stop_tree(child)
            except Exception:  # Never admit another build after failed cleanup.
                self.cleanup_failed = True
                raise
            finally:
                if custody is not None:
                    custody.close()
                reader.join(timeout=1)
                child.stdout.close()

    def _run(self, job, request):
        state = "failed"
        try:
            baseline = {p.name for p in self.labels_cache.glob("*.json")}
            audit = self.processed_root / request.slug / "ransom_rehearsals.jsonl"
            audit_offset = audit.stat().st_size if audit.exists() else 0
            count_answers = lambda: self._answer_count(baseline, audit, audit_offset)
            with self.lock:
                spare = self._take_spare()
            command = request.argv(self.build_command)
            if spare is not None:
                # In-process: the note card is rehearsed beside Unwrapped (PLAN-020 D6), and
                # the worker applies the same two-answer reservation against the cap.
                command += ["--in-process"]
                if request.rehearse_c8 and not request.offline:
                    command += ["--rehearse-question", FIXED_QUESTION, "--call-cap", str(self.call_cap)]
            state = self._execute(command, job, request, count_answers, spare=spare)
            if (state == "succeeded" and request.rehearse_c8 and not request.offline
                    and spare is None):
                # The existing rehearsal publishes its audit only after BOTH possible answers.
                # Reserve that worst case before launching, so it cannot overspend the cap.
                if self.call_cap - count_answers() < 2:
                    job["hint"] = REHEARSAL_HINT + " (needs room for up to 2 answers)"
                else:
                    with self.lock:
                        job["stage"] = "rehearse"
                    command = [*self.rehearsal_command, "--dataset", request.slug,
                               "--question", FIXED_QUESTION]
                    state = self._execute(command, job, request, count_answers, build=False)
                    if state == "succeeded":
                        self._done(job, "rehearse")
                    elif state == "failed":
                        # The dataset is complete. Keep the rehearsal failure in
                        # log.txt, not as a build error or quota hint.
                        state = "succeeded"
                        job.update(error=None, hint=REHEARSAL_HINT)
            if state == "succeeded":
                directory = self.processed_root / request.slug
                run = RunArtifact.model_validate_json((directory / "run.json").read_text(encoding="utf-8"))
                if run.dataset != request.slug:
                    raise ValueError("built run.json names another dataset")
                with self.lock:
                    if self.cancel_event.is_set():
                        state = "cancelled"
                    else:
                        manifest = json.loads((directory / "dataset.json").read_text(encoding="utf-8"))
                        job["summary"] = {"pulled_days": pulled_days(manifest.get("raw_files", []), time.time()),
                                          "selected_reviews": manifest.get("selection", {}).get("selected_reviews"),
                                          "source_exhausted": manifest.get("selection", {}).get("source_exhausted", False),
                                          "records": run.meta.counts.records, "themes": run.meta.counts.themes,
                                          "topics": sum(not t.set_aside for t in run.topics), "verdicts": dict(Counter(
                                              t.verification.verdict.value if t.verification else "UNLABELLED"
                                              for t in run.themes))}
                        display = directory / "display.json"
                        title = request.title
                        if title is None:
                            try:
                                existing = json.loads(display.read_text(encoding="utf-8")).get("title")
                                title = existing if isinstance(existing, str) else None
                            except (OSError, ValueError, AttributeError):
                                pass
                        write_json_atomic(display, {"title": title if title is not None else request.slug})
        except Exception as exc:  # noqa: BLE001 -- retain failure state, never lose a job thread silently.
            state = "failed"
            with self.lock:
                job["error"] = f"FAILED runner: {type(exc).__name__}: {exc}"
        finally:
            with self.lock:
                self._spawn_spare()  # Warm the next build's worker once this one is done.
                job["state"] = state
                if state in HINTS:
                    job["hint"] = HINTS[state]
                if state == "failed" and job["error"] is None:
                    job["error"] = "FAILED build: child exited unsuccessfully; see log"
                if job["raw"]["cached_today"] and CACHED_HINT not in (job["hint"] or ""):
                    job["hint"] = ((job["hint"] + "; ") if job["hint"] else "") + CACHED_HINT
                self._save(job)
                self.on_terminal(request.slug)
