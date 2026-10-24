"""Owned loopback development-server process helpers."""

import os
import signal
import socket
import subprocess
import time
from pathlib import Path

import httpx


def start_child(command: list[str], *, cwd: Path, env: dict[str, str]) -> subprocess.Popen:
    # Isolate the owned process tree so Ctrl+C cleanup also reaches npm's Vite child.
    options = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
               else {"start_new_session": True})
    return subprocess.Popen(command, cwd=cwd, env=env, **options)


def stop_children(children: list[tuple[str, subprocess.Popen]], *, platform=None, signals=None) -> None:
    # Optional modules retain the original CLI's dependency-injection seam.
    platform = os if platform is None else platform
    signals = signal if signals is None else signals
    errors = []
    for _, child in reversed(children):
        # A launcher may have exited while descendants are still alive.
        try:
            try:
                if platform.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"], check=False,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
                else:
                    platform.killpg(child.pid, signals.SIGTERM)
                    if child.poll() is None:
                        child.terminate()
                child.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                if platform.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"], check=False,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
                else:
                    try:
                        platform.killpg(child.pid, signals.SIGKILL)
                    except ProcessLookupError:
                        pass
                    child.kill()
                child.wait(timeout=5)
        except BaseException as exc:  # noqa: BLE001 -- finish all cleanup, then re-raise.
            errors.append(exc)
    if errors:
        raise errors[0]


def check_port(port: int) -> None:
    try:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", port))
    except OSError as exc:
        raise OSError(f"Port {port} is unavailable: {exc}") from exc


def wait_for_ui(child: subprocess.Popen, url: str, timeout: float = 30) -> None:
    deadline = time.monotonic() + timeout
    with httpx.Client(timeout=1, trust_env=False) as client:
        while time.monotonic() < deadline:
            if child.poll() is not None:
                raise RuntimeError(f"UI exited before readiness at {url} (exit {child.returncode})")
            try:
                if client.get(url).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.2)
    raise RuntimeError(f"UI did not become ready at {url} within {timeout}s")
