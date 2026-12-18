#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys

REPORT_DIR = Path(__file__).resolve().parent
REPO_ROOT = REPORT_DIR.parent.parent
FAMITSU_DIR = REPO_ROOT / "database" / "update"
DASHBOARD_DIR = REPO_ROOT / "dashboard"
DEFAULT_META_PATH = REPORT_DIR / "release_meta.toml"

if str(REPORT_DIR) not in sys.path:
    sys.path.insert(0, str(REPORT_DIR))
if str(FAMITSU_DIR) not in sys.path:
    sys.path.insert(0, str(FAMITSU_DIR))

import db_backup  # noqa: E402
from report_config import resolve_report_date  # noqa: E402


def _run(
    cmd: list[str], *, cwd: Path = REPO_ROOT, capture: bool = False
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        check=True,
        text=True,
        capture_output=capture,
    )


def ensure_clean_worktree(repo_root: Path = REPO_ROOT) -> None:
    res = _run(["git", "status", "--porcelain"], cwd=repo_root, capture=True)
    if res.stdout.strip():
        raise RuntimeError(
            "Git working tree has uncommitted changes. Commit or stash them first, "
            "or pass --allow-dirty."
        )


def ensure_db_exists(db_path: str | Path | None = None) -> Path:
    """対象 SQLite DB ファイルの存在を事前確認してパスを返す。"""
    resolved = db_backup.resolve_db_path(db_path)
    if not resolved.is_file():
        raise FileNotFoundError(
            f"SQLite database not found: {resolved}. "
            "Check GAMEHARD_DB environment variable."
        )
    return resolved


def branch_exists(branch_name: str, repo_root: Path = REPO_ROOT) -> bool:
    res = subprocess.run(
        ["git", "show-ref", "--verify", "--quiet", f"refs/heads/{branch_name}"],
        cwd=repo_root,
    )
    return res.returncode == 0


def ensure_report_branch(
    report_date: datetime,
    *,
    base_branch: str = "master",
    repo_root: Path = REPO_ROOT,
) -> str:
    branch_name = f"report/{report_date:%Y%m%d}"
    if branch_exists(branch_name, repo_root=repo_root):
        _run(["git", "switch", branch_name], cwd=repo_root)
    else:
        _run(["git", "switch", "-c", branch_name, base_branch], cwd=repo_root)
    return branch_name


def discover_famitsu_url(
    *,
    start_time: str = "22:00",
    now: bool = False,
    interval: float | None = None,
    max_attempts: int | None = None,
    max_pages: int | None = None,
    since: str | None = None,
    verbose: bool = False,
) -> str:
    """famitsu_search.py を実行して最新のファミ通週販記事 URL を取得する。"""
    cmd = ["uv", "run", "famitsu_search.py", "-t", start_time]
    if now:
        cmd.append("--now")
    if interval is not None:
        cmd.extend(["--interval", str(interval)])
    if max_attempts is not None:
        cmd.extend(["--max-attempts", str(max_attempts)])
    if max_pages is not None:
        cmd.extend(["--max-pages", str(max_pages)])
    if since is not None:
        cmd.extend(["--since", since])
    if verbose:
        cmd.append("-v")

    res = subprocess.run(
        cmd,
        cwd=FAMITSU_DIR,
        text=True,
        stdout=subprocess.PIPE,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"famitsu_search.py failed with exit code {res.returncode}."
        )

    url = res.stdout.strip().splitlines()[-1].strip() if res.stdout.strip() else ""
    if not url.startswith("https://www.famitsu.com/"):
        raise RuntimeError(f"famitsu_search.py returned invalid URL: {url!r}")
    return url


def run_famitsu_update(
    url: str,
    *,
    dry_run: bool = False,
    no_backup: bool = False,
) -> None:
    if not url.startswith("https://www.famitsu.com/"):
        raise ValueError("URL must start with 'https://www.famitsu.com/'.")
    cmd = ["uv", "run", "famitsu.py"]
    if not dry_run:
        cmd.append("-c")
    if no_backup:
        cmd.append("--no-backup")
    cmd.append(url)
    _run(cmd, cwd=FAMITSU_DIR)


def run_dashboard_build() -> None:
    _run(["make", "-C", str(DASHBOARD_DIR)], cwd=REPO_ROOT)


def _escape_toml_basic_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def reset_release_meta(
    meta_path: Path = DEFAULT_META_PATH,
    *,
    source_url: str = "",
) -> None:
    escaped_url = _escape_toml_basic_string(source_url.strip())
    template = (
        "# 週販レポート公開メタデータ\n"
        "#\n"
        "# date:\n"
        '#   空文字（""）の場合は、DB（gamehard_weekly）の最新 report_date が自動で使われます。\n'
        '#   過去の集計日を再生成したい場合のみ "YYYY-MM-DD" 形式で指定してください。\n'
        'date = ""\n'
        "\n"
        "# 参照元のファミ通週販記事URL（自動探索・取り込み時に記録されます）\n"
        f'source_url = "{escaped_url}"\n'
        "\n"
        "# 10〜15文字程度の1行キャプション（OGP description と public/index.html のリンク文言に使用）\n"
        'caption = ""\n'
        "\n"
        "# X（Twitter）投稿用の本文（ヘッダーの日付行と公開URLは自動付与されます）\n"
        'x_post = """\n'
        '"""\n'
    )
    meta_path.write_text(template, encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Start weekly report update: discover/fetch Famitsu data, create branch, and rebuild dashboard."
    )
    parser.add_argument(
        "url",
        nargs="?",
        default=None,
        help="Famitsu weekly hardware sales article URL (https://www.famitsu.com/...). "
        "If omitted, famitsu_search.py discovers the latest URL automatically.",
    )
    parser.add_argument(
        "-t",
        "--start-time",
        default="22:00",
        metavar="HH:MM",
        help="Start time passed to famitsu_search.py when URL is omitted (default: 22:00).",
    )
    parser.add_argument(
        "--now",
        action="store_true",
        help="Pass --now to famitsu_search.py (search immediately without waiting).",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=None,
        metavar="SECONDS",
        help="Retry interval in seconds passed to famitsu_search.py.",
    )
    parser.add_argument(
        "--max-attempts",
        type=int,
        default=None,
        metavar="N",
        help="Maximum attempts passed to famitsu_search.py.",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        metavar="N",
        help="Maximum new-article pages passed to famitsu_search.py.",
    )
    parser.add_argument(
        "--since",
        default=None,
        metavar="YYYY-MM-DD",
        help="Passed to famitsu_search.py (--since YYYY-MM-DD).",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Pass -v to famitsu_search.py for detailed progress logs.",
    )
    parser.add_argument(
        "--base-branch",
        default="master",
        help="Base branch for creating report/YYYYMMDD (default: master).",
    )
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="Allow running even when git working tree has uncommitted changes.",
    )
    parser.add_argument(
        "--skip-famitsu",
        action="store_true",
        help="Skip running famitsu.py (use existing latest report_date in DB).",
    )
    parser.add_argument(
        "--skip-branch",
        action="store_true",
        help="Skip creating/switching git branch.",
    )
    parser.add_argument(
        "--skip-dashboard",
        action="store_true",
        help="Skip running make -C dashboard/.",
    )
    parser.add_argument(
        "--no-reset-meta",
        action="store_true",
        help="Keep existing caption/x_post in release_meta.toml.",
    )
    parser.add_argument(
        "--no-backup",
        action="store_true",
        help="Skip creating a SQLite DB backup before running famitsu.py.",
    )
    parser.add_argument(
        "--rollback-on-error",
        action="store_true",
        help="Automatically restore the pre-update DB backup if a later step fails.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)

    # 長時間待機（famitsu_search.py）の前に事前チェックを済ませる
    if not args.allow_dirty and not args.skip_branch:
        ensure_clean_worktree()

    db_path: Path | None = None
    if not args.skip_famitsu:
        db_path = ensure_db_exists()
        if not os.environ.get("GAMEHARD_DB"):
            os.environ["GAMEHARD_DB"] = str(db_path)

    target_url = args.url
    if not args.skip_famitsu and not target_url:
        print("[0/4] Discovering latest Famitsu weekly sales URL via famitsu_search.py...")
        target_url = discover_famitsu_url(
            start_time=args.start_time,
            now=args.now,
            interval=args.interval,
            max_attempts=args.max_attempts,
            max_pages=args.max_pages,
            since=args.since,
            verbose=args.verbose,
        )
        print(f"Discovered Famitsu URL: {target_url}")

    backup_path: Path | None = None
    db_updated = False
    if not args.skip_famitsu:
        assert target_url is not None
        if not args.no_backup and db_path is not None:
            backup_path = db_backup.create_backup(db_path)
            print(f"Created DB backup: {backup_path}")
        print(f"[1/4] Updating database from Famitsu: {target_url}")
        run_famitsu_update(target_url, no_backup=True)
        db_updated = True
    else:
        print("[1/4] Skipping famitsu.py (--skip-famitsu)")

    try:
        report_date = resolve_report_date()
        print(f"Resolved latest report_date: {report_date:%Y-%m-%d}")

        if not args.skip_branch:
            branch_name = ensure_report_branch(report_date, base_branch=args.base_branch)
            print(f"[2/4] Switched to branch: {branch_name}")
        else:
            print("[2/4] Skipping git branch switch (--skip-branch)")

        if not args.no_reset_meta:
            reset_release_meta(source_url=target_url or "")
            print(f"[3/4] Reset release metadata template: {DEFAULT_META_PATH}")
        else:
            print("[3/4] Keeping existing release_meta.toml (--no-reset-meta)")

        if not args.skip_dashboard:
            print("[4/4] Building dashboard artifacts (make -C dashboard/)...")
            run_dashboard_build()
        else:
            print("[4/4] Skipping dashboard build (--skip-dashboard)")
    except Exception:
        if db_updated and backup_path is not None:
            if args.rollback_on_error:
                restored_from, _ = db_backup.restore_backup(
                    db_path,
                    backup_path=backup_path,
                    create_pre_restore_backup=False,
                )
                print(
                    f"Rolled back database from backup: {restored_from}",
                    file=sys.stderr,
                )
            else:
                print(
                    f"Note: Database was updated before the error. Backup saved at: {backup_path}\n"
                    "To restore the database, run: make db-restore",
                    file=sys.stderr,
                )
        raise

    print("\n=== Ready for article update ===")
    print("Next steps:")
    print("  1. Start Marimo editor:  make weekly-edit")
    if target_url:
        print(f"  2. Ask AI to update:     /weekly-report-update {target_url}")
    else:
        print("  2. Ask AI to update:     /weekly-report-update")
    print("  3. Review & edit articles, fill caption/x_post in notebook/report/release_meta.toml")
    print("  4. Generate outputs:     make weekly-publish")


if __name__ == "__main__":
    try:
        main()
        sys.exit(0)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
