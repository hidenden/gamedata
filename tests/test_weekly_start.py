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
    weekly_start.reset_release_meta(meta, source_url="https://www.famitsu.com/article/202612/97691")

    content = meta.read_text(encoding="utf-8")
    assert 'date = ""' in content
    assert 'source_url = "https://www.famitsu.com/article/202612/97691"' in content
    assert 'caption = ""' in content
    assert 'x_post = """' in content

    import report_config

    loaded = report_config.load_release_meta(meta)
    assert loaded["source_url"] == "https://www.famitsu.com/article/202612/97691"


def test_discover_famitsu_url_invokes_search_script(monkeypatch: pytest.MonkeyPatch):
    recorded: list[list[str]] = []

    def fake_run(cmd, *, cwd, text, stdout):
        recorded.append(cmd)
        return subprocess.CompletedProcess(
            cmd, 0, stdout="https://www.famitsu.com/article/202612/97691\n", stderr=""
        )

    monkeypatch.setattr(weekly_start.subprocess, "run", fake_run)

    url = weekly_start.discover_famitsu_url(
        start_time="22:00",
        now=True,
        max_attempts=3,
        max_pages=2,
        verbose=True,
    )
    assert url == "https://www.famitsu.com/article/202612/97691"
    assert recorded == [
        [
            "uv",
            "run",
            "famitsu_search.py",
            "-t",
            "22:00",
            "--now",
            "--max-attempts",
            "3",
            "--max-pages",
            "2",
            "-v",
        ]
    ]


def test_main_auto_discovers_url_and_checks_worktree_before_waiting(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    db_file = tmp_path / "gamehard.db"
    db_file.write_bytes(b"")
    backup_file = tmp_path / "backups" / "gamehard_20261218_220000.db"
    events: list[str] = []

    monkeypatch.setattr(weekly_start, "ensure_clean_worktree", lambda: events.append("clean"))
    monkeypatch.setattr(weekly_start, "ensure_db_exists", lambda: (events.append("db_check"), db_file)[1])
    monkeypatch.setattr(
        weekly_start,
        "discover_famitsu_url",
        lambda **_kw: (events.append("discover"), "https://www.famitsu.com/article/202612/97691")[1],
    )
    monkeypatch.setattr(
        weekly_start.db_backup,
        "create_backup",
        lambda _p: (events.append("backup"), backup_file)[1],
    )
    monkeypatch.setattr(
        weekly_start,
        "run_famitsu_update",
        lambda url, **_kw: events.append(f"famitsu:{url}"),
    )
    monkeypatch.setattr(weekly_start, "resolve_report_date", lambda: datetime(2026, 12, 13))
    monkeypatch.setattr(
        weekly_start,
        "ensure_report_branch",
        lambda dt, **_kw: (events.append("branch"), f"report/{dt:%Y%m%d}")[1],
    )
    meta_path = tmp_path / "release_meta.toml"
    monkeypatch.setattr(
        weekly_start,
        "reset_release_meta",
        lambda *, source_url="": (
            events.append(f"meta:{source_url}"),
            meta_path.write_text(source_url, encoding="utf-8"),
        ),
    )
    monkeypatch.setattr(weekly_start, "run_dashboard_build", lambda: events.append("dashboard"))

    weekly_start.main(["--now"])

    assert events == [
        "clean",
        "db_check",
        "discover",
        "backup",
        "famitsu:https://www.famitsu.com/article/202612/97691",
        "branch",
        "meta:https://www.famitsu.com/article/202612/97691",
        "dashboard",
    ]


def test_main_rollback_on_error_and_guidance(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    db_file = tmp_path / "gamehard.db"
    db_file.write_bytes(b"")
    backup_file = tmp_path / "backups" / "gamehard_20261218_220000.db"
    restored: list[Path] = []

    monkeypatch.setattr(weekly_start, "ensure_clean_worktree", lambda: None)
    monkeypatch.setattr(weekly_start, "ensure_db_exists", lambda: db_file)
    monkeypatch.setattr(weekly_start.db_backup, "create_backup", lambda _p: backup_file)
    monkeypatch.setattr(weekly_start, "run_famitsu_update", lambda *_a, **_kw: None)
    monkeypatch.setattr(weekly_start, "resolve_report_date", lambda: datetime(2026, 12, 13))
    monkeypatch.setattr(
        weekly_start,
        "ensure_report_branch",
        lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("branch failed")),
    )
    monkeypatch.setattr(
        weekly_start.db_backup,
        "restore_backup",
        lambda _db, *, backup_path, create_pre_restore_backup: (
            restored.append(backup_path),
            (backup_path, None),
        )[1],
    )

    # デフォルト: 自動ロールバックせず復旧案内を STDERR に出力
    with pytest.raises(RuntimeError, match="branch failed"):
        weekly_start.main(["https://www.famitsu.com/article/202612/97691"])
    err = capsys.readouterr().err
    assert "make db-restore" in err
    assert restored == []

    # --rollback-on-error: 自動リストアを実行
    with pytest.raises(RuntimeError, match="branch failed"):
        weekly_start.main(["https://www.famitsu.com/article/202612/97691", "--rollback-on-error"])
    assert restored == [backup_file]
