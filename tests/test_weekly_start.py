from datetime import datetime
from pathlib import Path
import subprocess
import sys

import pytest

REPORT_DIR = Path(__file__).resolve().parents[1] / "notebook" / "report"
if str(REPORT_DIR) not in sys.path:
    sys.path.insert(0, str(REPORT_DIR))

import weekly_start


def test_run_famitsu_update_rejects_invalid_url():
    with pytest.raises(ValueError, match="https://www.famitsu.com/"):
        weekly_start.run_famitsu_update("https://example.com/article/1")


def test_ensure_clean_worktree_raises_when_dirty(monkeypatch: pytest.MonkeyPatch):
    def fake_run(cmd, *, cwd, capture=False):
        return subprocess.CompletedProcess(cmd, 0, stdout=" M notebook/report/weekly_report.py\n", stderr="")

    monkeypatch.setattr(weekly_start, "_run", fake_run)

    with pytest.raises(RuntimeError, match="uncommitted changes"):
        weekly_start.ensure_clean_worktree()


def test_ensure_report_branch_creates_new_branch_when_missing(monkeypatch: pytest.MonkeyPatch):
    calls: list[list[str]] = []
    monkeypatch.setattr(weekly_start, "branch_exists", lambda name, repo_root: False)
    monkeypatch.setattr(
        weekly_start,
        "_run",
        lambda cmd, *, cwd, capture=False: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", ""),
    )

    branch = weekly_start.ensure_report_branch(datetime(2026, 12, 6))

    assert branch == "report/20261206"
    assert calls == [["git", "switch", "-c", "report/20261206", "master"]]


def test_ensure_report_branch_switches_when_existing(monkeypatch: pytest.MonkeyPatch):
    calls: list[list[str]] = []
    monkeypatch.setattr(weekly_start, "branch_exists", lambda name, repo_root: True)
    monkeypatch.setattr(
        weekly_start,
        "_run",
        lambda cmd, *, cwd, capture=False: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", ""),
    )

    branch = weekly_start.ensure_report_branch(datetime(2026, 12, 6))

    assert branch == "report/20261206"
    assert calls == [["git", "switch", "report/20261206"]]


def test_reset_release_meta_writes_empty_template(tmp_path: Path):
    meta = tmp_path / "release_meta.toml"
    weekly_start.reset_release_meta(meta)

    content = meta.read_text(encoding="utf-8")
    assert 'date = ""' in content
    assert 'caption = ""' in content
    assert 'x_post = """' in content
