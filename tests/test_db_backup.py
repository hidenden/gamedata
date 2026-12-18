from datetime import datetime, timedelta
import importlib.util
from pathlib import Path
import sqlite3
import sys

import pytest


_MODULE_PATH = Path(__file__).parents[1] / "database" / "update" / "db_backup.py"
_SPEC = importlib.util.spec_from_file_location("db_backup", _MODULE_PATH)
assert _SPEC is not None and _SPEC.loader is not None
db_backup = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = db_backup
_SPEC.loader.exec_module(db_backup)


def _create_sample_db(db_path: Path, rows: list[tuple[str, int]], *, wal: bool = False) -> None:
    conn = sqlite3.connect(db_path)
    if wal:
        conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE IF NOT EXISTS items (id TEXT PRIMARY KEY, val INTEGER)")
    conn.execute("DELETE FROM items")
    conn.executemany("INSERT INTO items VALUES (?, ?)", rows)
    conn.commit()
    conn.close()


def _read_rows(db_path: Path) -> list[tuple[str, int]]:
    conn = sqlite3.connect(db_path)
    rows = conn.execute("SELECT id, val FROM items ORDER BY id").fetchall()
    conn.close()
    return rows


def test_create_backup_wal_and_rotation(tmp_path: Path):
    db_path = tmp_path / "gamehard.db"
    _create_sample_db(db_path, [("a", 1), ("b", 2)], wal=True)

    base_time = datetime(2026, 12, 18, 22, 0, 0)
    created: list[Path] = []
    for i in range(5):
        backup = db_backup.create_backup(
            db_path,
            keep=3,
            now=base_time + timedelta(seconds=i),
        )
        created.append(backup)

    remaining = db_backup.list_backups(db_path)
    assert len(remaining) == 3
    assert remaining == list(reversed(created[-3:]))
    assert _read_rows(remaining[0]) == [("a", 1), ("b", 2)]


def test_create_backup_handles_same_second_collision(tmp_path: Path):
    db_path = tmp_path / "gamehard.db"
    _create_sample_db(db_path, [("a", 1)])
    ts = datetime(2026, 12, 18, 22, 0, 0)

    p1 = db_backup.create_backup(db_path, now=ts)
    p2 = db_backup.create_backup(db_path, now=ts)

    assert p1 != p2
    assert p1.name == "gamehard_20261218_220000.db"
    assert p2.name == "gamehard_20261218_220000_01.db"


def test_restore_backup_restores_data_and_saves_pre_restore(tmp_path: Path):
    db_path = tmp_path / "gamehard.db"
    _create_sample_db(db_path, [("v1", 100)])
    backup_path = db_backup.create_backup(db_path, now=datetime(2026, 12, 18, 22, 0, 0))

    # DB を書き換える
    _create_sample_db(db_path, [("v2", 999)])
    assert _read_rows(db_path) == [("v2", 999)]

    restored_from, pre_restore = db_backup.restore_backup(
        db_path,
        now=datetime(2026, 12, 18, 22, 5, 0),
    )

    assert restored_from == backup_path
    assert pre_restore is not None and pre_restore.is_file()
    assert "pre_restore" in pre_restore.name
    assert _read_rows(db_path) == [("v1", 100)]
    assert _read_rows(pre_restore) == [("v2", 999)]
    # pre_restore は通常バックアップ一覧に混入しない
    assert db_backup.list_backups(db_path) == [backup_path]


def test_backup_and_restore_missing_files_raise(tmp_path: Path):
    missing_db = tmp_path / "missing.db"
    with pytest.raises(FileNotFoundError):
        db_backup.create_backup(missing_db)

    with pytest.raises(FileNotFoundError):
        db_backup.restore_backup(missing_db)


def test_cli_backup_list_and_restore(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    db_path = tmp_path / "gamehard.db"
    _create_sample_db(db_path, [("k", 10)])

    assert db_backup.main(["backup", "--db", str(db_path)]) == 0
    out_backup = capsys.readouterr().out.strip()
    assert Path(out_backup).is_file()

    assert db_backup.main(["list", "--db", str(db_path)]) == 0
    out_list = capsys.readouterr().out.strip().splitlines()
    assert out_list == [out_backup]

    _create_sample_db(db_path, [("k", 20)])
    assert db_backup.main(["restore", "--db", str(db_path), "--latest"]) == 0
    assert _read_rows(db_path) == [("k", 10)]
