#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""weekly_report.py 用の Marimo サーバーをバックグラウンドで起動・確認・停止するユーティリティ。"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPORT_DIR = Path(__file__).resolve().parent
DEFAULT_NOTEBOOK = REPORT_DIR / "weekly_report.py"
DEFAULT_PID_FILE = REPORT_DIR / ".marimo.pid"
DEFAULT_LOG_FILE = REPORT_DIR / ".marimo.log"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 2718
DEFAULT_TIMEOUT = 30.0
DEFAULT_POLL_INTERVAL = 0.5


def build_server_url(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> str:
    display_host = "localhost" if host in ("127.0.0.1", "0.0.0.0") else host
    return f"http://{display_host}:{port}"


def is_process_alive(pid: int) -> bool:
    """指定 PID のプロセスが生存しているか確認する。"""
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def read_pid(pid_file: Path = DEFAULT_PID_FILE) -> int | None:
    """PID ファイルから PID を読み込む。存在しない・壊れている場合は None。"""
    if not pid_file.is_file():
        return None
    try:
        return int(pid_file.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def is_server_healthy(url: str, *, timeout: float = 2.0) -> bool:
    """Marimo サーバーが HTTP 応答を返すか確認する。"""
    req = Request(url, headers={"User-Agent": "gamedata-weekly-edit-healthcheck/1.0"})
    try:
        with urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 400
    except HTTPError as exc:
        return 200 <= exc.code < 400
    except (URLError, OSError):
        return False


def wait_for_server(
    url: str,
    *,
    proc: subprocess.Popen[bytes] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    poll_interval: float = DEFAULT_POLL_INTERVAL,
    health_fn: Callable[[str], bool] = is_server_healthy,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
) -> bool:
    """サーバーが応答するまでポーリング待機する。プロセスが途中終了したら RuntimeError。"""
    deadline = monotonic_fn() + timeout
    while True:
        if health_fn(url):
            return True
        if proc is not None:
            ret = proc.poll()
            if ret is not None:
                raise RuntimeError(f"Marimo server exited prematurely with code {ret}.")
        remaining = deadline - monotonic_fn()
        if remaining <= 0:
            return False
        sleep_fn(min(poll_interval, remaining))


def _tail_log(log_file: Path, max_lines: int = 15) -> str:
    if not log_file.is_file():
        return ""
    try:
        lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(lines[-max_lines:])


def start_server(
    *,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    notebook: Path = DEFAULT_NOTEBOOK,
    pid_file: Path = DEFAULT_PID_FILE,
    log_file: Path = DEFAULT_LOG_FILE,
    timeout: float = DEFAULT_TIMEOUT,
    health_fn: Callable[[str], bool] = is_server_healthy,
    popen_fn: Callable[..., subprocess.Popen[bytes]] = subprocess.Popen,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
) -> tuple[str, int | None, bool]:
    """Marimo サーバーをバックグラウンド起動し、ヘルスチェック通過後に (url, pid, already_running) を返す。"""
    url = build_server_url(host, port)
    existing_pid = read_pid(pid_file)

    if health_fn(url):
        pid_out = existing_pid if (existing_pid and is_process_alive(existing_pid)) else None
        return url, pid_out, True

    # 古い PID ファイルが残っていてプロセスが死んでいる場合は掃除
    if existing_pid is not None and not is_process_alive(existing_pid):
        pid_file.unlink(missing_ok=True)

    if not notebook.is_file():
        raise FileNotFoundError(f"Notebook not found: {notebook}")

    cmd = [
        "uv",
        "run",
        "marimo",
        "edit",
        "--headless",
        "--host",
        host,
        "--port",
        str(port),
        "--no-token",
        "--no-sandbox",
        notebook.name,
    ]

    log_file.parent.mkdir(parents=True, exist_ok=True)
    with log_file.open("wb") as log_fp:
        proc = popen_fn(
            cmd,
            cwd=notebook.parent,
            stdin=subprocess.DEVNULL,
            stdout=log_fp,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    pid_file.write_text(f"{proc.pid}\n", encoding="utf-8")

    try:
        ready = wait_for_server(
            url,
            proc=proc,
            timeout=timeout,
            health_fn=health_fn,
            sleep_fn=sleep_fn,
            monotonic_fn=monotonic_fn,
        )
    except Exception:
        pid_file.unlink(missing_ok=True)
        tail = _tail_log(log_file)
        if tail:
            raise RuntimeError(f"Marimo failed to start. Log tail:\n{tail}") from None
        raise

    if not ready:
        try:
            proc.terminate()
        except OSError:
            pass
        pid_file.unlink(missing_ok=True)
        tail = _tail_log(log_file)
        detail = f"\nLog tail:\n{tail}" if tail else ""
        raise TimeoutError(
            f"Timed out after {timeout:.1f}s waiting for Marimo server at {url}.{detail}"
        )

    return url, proc.pid, False


def stop_server(
    *,
    pid_file: Path = DEFAULT_PID_FILE,
    wait_seconds: float = 5.0,
    kill_fn: Callable[[int, int], None] = os.kill,
    alive_fn: Callable[[int], bool] = is_process_alive,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
) -> tuple[bool, int | None]:
    """PID ファイルで管理されている Marimo プロセスを停止する。"""
    pid = read_pid(pid_file)
    if pid is None:
        return False, None

    if not alive_fn(pid):
        pid_file.unlink(missing_ok=True)
        return False, pid

    try:
        kill_fn(pid, signal.SIGTERM)
    except ProcessLookupError:
        pid_file.unlink(missing_ok=True)
        return False, pid

    deadline = monotonic_fn() + wait_seconds
    while alive_fn(pid) and monotonic_fn() < deadline:
        sleep_fn(0.2)

    if alive_fn(pid):
        try:
            kill_fn(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    pid_file.unlink(missing_ok=True)
    return True, pid


def status_server(
    *,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    pid_file: Path = DEFAULT_PID_FILE,
    health_fn: Callable[[str], bool] = is_server_healthy,
    alive_fn: Callable[[int], bool] = is_process_alive,
) -> tuple[bool, int | None, str]:
    """サーバーの稼働状態・管理 PID・URL を返す。"""
    url = build_server_url(host, port)
    pid = read_pid(pid_file)
    if pid is not None and not alive_fn(pid):
        pid = None
    healthy = health_fn(url)
    return healthy, pid, url


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Manage background Marimo server for notebook/report/weekly_report.py."
    )
    subparsers = parser.add_subparsers(dest="command")

    for name, help_text in (
        ("start", "Start Marimo server in background and wait until healthy (default)."),
        ("status", "Check whether the Marimo server is running."),
        ("stop", "Stop the managed background Marimo server."),
    ):
        sub = subparsers.add_parser(name, help=help_text)
        sub.add_argument("--host", default=DEFAULT_HOST, help=f"Bind host (default: {DEFAULT_HOST}).")
        sub.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"Port (default: {DEFAULT_PORT}).")
        if name == "start":
            sub.add_argument(
                "--timeout",
                type=float,
                default=DEFAULT_TIMEOUT,
                help=f"Health-check timeout in seconds (default: {DEFAULT_TIMEOUT}).",
            )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv or ["start"])
    command = args.command or "start"

    try:
        if command == "start":
            url, pid, reused = start_server(
                host=args.host,
                port=args.port,
                timeout=args.timeout,
            )
            if reused:
                pid_info = f" (pid={pid})" if pid else ""
                print(f"Marimo server is already running at {url}{pid_info}")
            else:
                print(f"Marimo server started at {url} (pid={pid}, log={DEFAULT_LOG_FILE})")
            return 0

        if command == "status":
            healthy, pid, url = status_server(host=args.host, port=args.port)
            if healthy:
                pid_info = f" (pid={pid})" if pid else " (external process)"
                print(f"Running: {url}{pid_info}")
                return 0
            print(f"Stopped: {url}")
            return 1

        if command == "stop":
            stopped, pid = stop_server()
            if stopped:
                print(f"Stopped Marimo server (pid={pid})")
            else:
                print("No managed background Marimo server is running.")
            return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 1


if __name__ == "__main__":
    sys.exit(main())
