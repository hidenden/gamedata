from pathlib import Path
import signal
import sys

import pytest

REPORT_DIR = Path(__file__).resolve().parents[1] / "notebook" / "report"
if str(REPORT_DIR) not in sys.path:
    sys.path.insert(0, str(REPORT_DIR))

import weekly_edit


class _FakeProc:
    def __init__(self, pid: int = 43210, returncode: int | None = None):
        self.pid = pid
        self._returncode = returncode
        self.terminated = False

    def poll(self) -> int | None:
        return self._returncode

    def terminate(self) -> None:
        self.terminated = True


def test_start_server_reuses_already_running_server(tmp_path: Path):
    pid_file = tmp_path / ".marimo.pid"
    log_file = tmp_path / ".marimo.log"
    notebook = tmp_path / "weekly_report.py"
    notebook.write_text("# dummy", encoding="utf-8")

    popen_called = False

    def fail_popen(*_args, **_kwargs):
        nonlocal popen_called
        popen_called = True
        raise AssertionError("Popen should not be called when server is already healthy")

    url, pid, reused = weekly_edit.start_server(
        notebook=notebook,
        pid_file=pid_file,
        log_file=log_file,
        health_fn=lambda _u: True,
        popen_fn=fail_popen,
    )

    assert url == "http://localhost:2718"
    assert pid is None
    assert reused is True
    assert popen_called is False


def test_start_server_launches_background_process_and_writes_pid(tmp_path: Path):
    pid_file = tmp_path / ".marimo.pid"
    log_file = tmp_path / ".marimo.log"
    notebook = tmp_path / "weekly_report.py"
    notebook.write_text("# dummy", encoding="utf-8")

    proc = _FakeProc(pid=12345)
    captured_cmd: list[str] = []

    def fake_popen(cmd, **_kwargs):
        captured_cmd.extend(cmd)
        return proc

    checks = iter([False, False, True])
    clock = [0.0]

    def fake_sleep(sec: float):
        clock[0] += sec

    url, pid, reused = weekly_edit.start_server(
        host="127.0.0.1",
        port=2718,
        notebook=notebook,
        pid_file=pid_file,
        log_file=log_file,
        timeout=10.0,
        health_fn=lambda _u: next(checks),
        popen_fn=fake_popen,
        sleep_fn=fake_sleep,
        monotonic_fn=lambda: clock[0],
    )

    assert url == "http://localhost:2718"
    assert pid == 12345
    assert reused is False
    assert pid_file.read_text(encoding="utf-8").strip() == "12345"
    assert "--headless" in captured_cmd
    assert "weekly_report.py" in captured_cmd


def test_start_server_raises_and_cleans_pid_when_process_exits_early(tmp_path: Path):
    pid_file = tmp_path / ".marimo.pid"
    log_file = tmp_path / ".marimo.log"
    notebook = tmp_path / "weekly_report.py"
    notebook.write_text("# dummy", encoding="utf-8")

    proc = _FakeProc(pid=54321, returncode=1)

    def fake_popen(cmd, *, stdout, **_kwargs):
        stdout.write(b"port already in use\n")
        stdout.flush()
        return proc

    with pytest.raises(RuntimeError, match="port already in use"):
        weekly_edit.start_server(
            notebook=notebook,
            pid_file=pid_file,
            log_file=log_file,
            health_fn=lambda _u: False,
            popen_fn=fake_popen,
        )

    assert not pid_file.exists()


def test_start_server_terminates_and_cleans_pid_on_timeout(tmp_path: Path):
    pid_file = tmp_path / ".marimo.pid"
    log_file = tmp_path / ".marimo.log"
    notebook = tmp_path / "weekly_report.py"
    notebook.write_text("# dummy", encoding="utf-8")

    proc = _FakeProc(pid=55555)
    clock = [0.0]

    def fake_sleep(sec: float):
        clock[0] += sec

    with pytest.raises(TimeoutError, match="Timed out"):
        weekly_edit.start_server(
            notebook=notebook,
            pid_file=pid_file,
            log_file=log_file,
            timeout=1.0,
            health_fn=lambda _u: False,
            popen_fn=lambda *_a, **_kw: proc,
            sleep_fn=fake_sleep,
            monotonic_fn=lambda: clock[0],
        )

    assert proc.terminated is True
    assert not pid_file.exists()


def test_stop_server_sends_sigterm_and_removes_pid(tmp_path: Path):
    pid_file = tmp_path / ".marimo.pid"
    pid_file.write_text("99999\n", encoding="utf-8")

    signals_sent: list[tuple[int, int]] = []
    alive_states = iter([True, True, False, False])
    clock = [0.0]

    def fake_kill(pid: int, sig: int):
        signals_sent.append((pid, sig))

    def fake_sleep(sec: float):
        clock[0] += sec

    stopped, pid = weekly_edit.stop_server(
        pid_file=pid_file,
        wait_seconds=2.0,
        kill_fn=fake_kill,
        alive_fn=lambda _p: next(alive_states),
        sleep_fn=fake_sleep,
        monotonic_fn=lambda: clock[0],
    )

    assert stopped is True
    assert pid == 99999
    assert signals_sent == [(99999, signal.SIGTERM)]
    assert not pid_file.exists()


def test_stop_server_cleans_stale_pid_without_signaling(tmp_path: Path):
    pid_file = tmp_path / ".marimo.pid"
    pid_file.write_text("88888\n", encoding="utf-8")

    signals_sent: list[tuple[int, int]] = []

    stopped, pid = weekly_edit.stop_server(
        pid_file=pid_file,
        kill_fn=lambda p, s: signals_sent.append((p, s)),
        alive_fn=lambda _p: False,
    )

    assert stopped is False
    assert pid == 88888
    assert signals_sent == []
    assert not pid_file.exists()


def test_status_server_reports_running_and_stopped(tmp_path: Path):
    pid_file = tmp_path / ".marimo.pid"
    pid_file.write_text("77777\n", encoding="utf-8")

    healthy, pid, url = weekly_edit.status_server(
        pid_file=pid_file,
        health_fn=lambda _u: True,
        alive_fn=lambda _p: True,
    )
    assert (healthy, pid, url) == (True, 77777, "http://localhost:2718")

    healthy2, pid2, url2 = weekly_edit.status_server(
        pid_file=pid_file,
        health_fn=lambda _u: False,
        alive_fn=lambda _p: False,
    )
    assert (healthy2, pid2, url2) == (False, None, "http://localhost:2718")
