#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SQLite データベースのオンラインバックアップ・世代管理・リストアを行うユーティリティ。"""

from __future__ import annotations

import argparse
from datetime import datetime
import os
from pathlib import Path
import sqlite3
import sys

DEFAULT_DB_PATH = "/Users/hide/Documents/sqlite3/gamehard.db"
DEFAULT_KEEP_GENERATIONS = 10


def resolve_db_path(db_path: str | Path | None = None) -> Path:
    """対象 DB パスを解決する（明示指定 > 環境変数 GAMEHARD_DB > 既定パス）。"""
    if db_path is not None:
        return Path(db_path)
    return Path(os.environ.get("GAMEHARD_DB") or DEFAULT_DB_PATH)


def resolve_backup_dir(db_path: Path, backup_dir: str | Path | None = None) -> Path:
    """バックアップ保存先ディレクトリを解決する。"""
    if backup_dir is not None:
        return Path(backup_dir)
    return db_path.parent / "backups"


def _sqlite_online_copy(src_path: Path, dst_path: Path) -> None:
    """sqlite3.Connection.backup() で WAL モードにも対応した安全なコピーを行う。"""
    src_conn: sqlite3.Connection | None = None
    dst_conn: sqlite3.Connection | None = None
    try:
        src_conn = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True)
        dst_conn = sqlite3.connect(str(dst_path))
        src_conn.backup(dst_conn)
        dst_conn.commit()
    finally:
        if dst_conn is not None:
            dst_conn.close()
        if src_conn is not None:
            src_conn.close()


def _unique_backup_path(
    target_dir: Path,
    stem: str,
    timestamp: str,
    *,
    tag: str = "",
) -> Path:
    """同一秒内の衝突を避けたバックアップファイルパスを生成する。"""
    prefix = f"{stem}_{tag}_{timestamp}" if tag else f"{stem}_{timestamp}"
    candidate = target_dir / f"{prefix}.db"
    if not candidate.exists():
        return candidate

    index = 1
    while True:
        candidate = target_dir / f"{prefix}_{index:02d}.db"
        if not candidate.exists():
            return candidate
        index += 1


def list_backups(
    db_path: str | Path | None = None,
    *,
    backup_dir: str | Path | None = None,
) -> list[Path]:
    """通常バックアップ一覧を新しい順（降順）で返す。"""
    resolved_db = resolve_db_path(db_path)
    target_dir = resolve_backup_dir(resolved_db, backup_dir)
    if not target_dir.is_dir():
        return []

    prefix = f"{resolved_db.stem}_"
    pre_restore_prefix = f"{resolved_db.stem}_pre_restore_"
    backups = [
        p
        for p in target_dir.glob(f"{prefix}*.db")
        if p.is_file() and not p.name.startswith(pre_restore_prefix)
    ]
    backups.sort(key=lambda p: p.name, reverse=True)
    return backups


def prune_backups(
    db_path: str | Path | None = None,
    *,
    backup_dir: str | Path | None = None,
    keep: int = DEFAULT_KEEP_GENERATIONS,
) -> list[Path]:
    """世代上限を超えた古いバックアップを削除し、削除したパス一覧を返す。"""
    if keep < 0:
        raise ValueError("keep must be >= 0")
    if keep == 0:
        return []

    backups = list_backups(db_path, backup_dir=backup_dir)
    to_remove = backups[keep:]
    removed: list[Path] = []
    for old_path in to_remove:
        old_path.unlink(missing_ok=True)
        removed.append(old_path)
    return removed


def create_backup(
    db_path: str | Path | None = None,
    *,
    backup_dir: str | Path | None = None,
    keep: int = DEFAULT_KEEP_GENERATIONS,
    now: datetime | None = None,
    tag: str = "",
) -> Path:
    """SQLite DB のオンラインバックアップを作成し、必要に応じて世代管理を行う。"""
    resolved_db = resolve_db_path(db_path)
    if not resolved_db.is_file():
        raise FileNotFoundError(f"Database file not found: {resolved_db}")

    target_dir = resolve_backup_dir(resolved_db, backup_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    ts = (now or datetime.now()).strftime("%Y%m%d_%H%M%S")
    final_path = _unique_backup_path(target_dir, resolved_db.stem, ts, tag=tag)
    tmp_path = target_dir / f".{final_path.name}.tmp"

    try:
        _sqlite_online_copy(resolved_db, tmp_path)
        tmp_path.replace(final_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    if not tag and keep > 0:
        prune_backups(resolved_db, backup_dir=target_dir, keep=keep)

    return final_path


def restore_backup(
    db_path: str | Path | None = None,
    *,
    backup_path: str | Path | None = None,
    backup_dir: str | Path | None = None,
    create_pre_restore_backup: bool = True,
    now: datetime | None = None,
) -> tuple[Path, Path | None]:
    """バックアップから DB を復元する。復元前に現在 DB の退避コピーを作成する。"""
    resolved_db = resolve_db_path(db_path)
    target_dir = resolve_backup_dir(resolved_db, backup_dir)

    if backup_path is not None:
        source_backup = Path(backup_path)
        if not source_backup.is_file():
            raise FileNotFoundError(f"Backup file not found: {source_backup}")
    else:
        backups = list_backups(resolved_db, backup_dir=target_dir)
        if not backups:
            raise FileNotFoundError(f"No backups found in {target_dir} for {resolved_db.name}")
        source_backup = backups[0]

    pre_restore_path: Path | None = None
    if create_pre_restore_backup and resolved_db.is_file():
        pre_restore_path = create_backup(
            resolved_db,
            backup_dir=target_dir,
            keep=0,
            now=now,
            tag="pre_restore",
        )

    resolved_db.parent.mkdir(parents=True, exist_ok=True)
    _sqlite_online_copy(source_backup, resolved_db)
    return source_backup, pre_restore_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Online backup and restore utility for the gamehard SQLite database."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_backup = subparsers.add_parser("backup", help="Create an online backup of the database.")
    p_backup.add_argument("--db", default=None, help="Path to SQLite DB (default: GAMEHARD_DB or default path).")
    p_backup.add_argument("--backup-dir", default=None, help="Directory to store backups.")
    p_backup.add_argument(
        "--keep",
        type=int,
        default=DEFAULT_KEEP_GENERATIONS,
        help=f"Number of backup generations to keep (default: {DEFAULT_KEEP_GENERATIONS}, 0 = unlimited).",
    )

    p_list = subparsers.add_parser("list", help="List available backups (newest first).")
    p_list.add_argument("--db", default=None, help="Path to SQLite DB.")
    p_list.add_argument("--backup-dir", default=None, help="Directory where backups are stored.")

    p_restore = subparsers.add_parser("restore", help="Restore the database from a backup.")
    p_restore.add_argument("--db", default=None, help="Path to SQLite DB.")
    p_restore.add_argument("--backup-dir", default=None, help="Directory where backups are stored.")
    group = p_restore.add_mutually_exclusive_group()
    group.add_argument("--from", dest="from_file", default=None, help="Specific backup file to restore from.")
    group.add_argument("--latest", action="store_true", help="Restore from the latest backup (default).")
    p_restore.add_argument(
        "--no-pre-restore-backup",
        action="store_true",
        help="Skip creating a safety backup of the current DB before restoring.",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "backup":
            created = create_backup(args.db, backup_dir=args.backup_dir, keep=args.keep)
            print(created)
            return 0

        if args.command == "list":
            backups = list_backups(args.db, backup_dir=args.backup_dir)
            if not backups:
                print("No backups found.", file=sys.stderr)
                return 0
            for path in backups:
                print(path)
            return 0

        if args.command == "restore":
            restored_from, pre_restore = restore_backup(
                args.db,
                backup_path=args.from_file,
                backup_dir=args.backup_dir,
                create_pre_restore_backup=not args.no_pre_restore_backup,
            )
            if pre_restore is not None:
                print(f"Saved pre-restore safety backup: {pre_restore}", file=sys.stderr)
            print(f"Restored database from: {restored_from}")
            return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 1


if __name__ == "__main__":
    sys.exit(main())
