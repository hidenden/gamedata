#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
from datetime import datetime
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

from report_config import resolve_report_date


def _run(cmd: list[str], *, cwd: Path = REPO_ROOT, capture: bool = False) -> subprocess.CompletedProcess[str]:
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


def run_famitsu_update(url: str, *, dry_run: bool = False) -> None:
    if not url.startswith("https://www.famitsu.com/"):
        raise ValueError("URL must start with 'https://www.famitsu.com/'.")
    cmd = ["uv", "run", "famitsu.py"]
    if not dry_run:
        cmd.append("-c")
    cmd.append(url)
    _run(cmd, cwd=FAMITSU_DIR)


def run_dashboard_build() -> None:
    _run(["make", "-C", str(DASHBOARD_DIR)], cwd=REPO_ROOT)


def reset_release_meta(meta_path: Path = DEFAULT_META_PATH) -> None:
    template = (
        "# 週販レポート公開メタデータ\n"
        "#\n"
        "# date:\n"
        '#   空文字（""）の場合は、DB（gamehard_weekly）の最新 report_date が自動で使われます。\n'
        '#   過去の集計日を再生成したい場合のみ "YYYY-MM-DD" 形式で指定してください。\n'
        'date = ""\n'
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
        description="Start weekly report update: fetch Famitsu data, create branch, and rebuild dashboard."
    )
    parser.add_argument(
        "url",
        help="Famitsu weekly hardware sales article URL (https://www.famitsu.com/...).",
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
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)

    if not args.allow_dirty and not args.skip_branch:
        ensure_clean_worktree()

    if not args.skip_famitsu:
        print(f"[1/4] Updating database from Famitsu: {args.url}")
        run_famitsu_update(args.url)
    else:
        print("[1/4] Skipping famitsu.py (--skip-famitsu)")

    report_date = resolve_report_date()
    print(f"Resolved latest report_date: {report_date:%Y-%m-%d}")

    if not args.skip_branch:
        branch_name = ensure_report_branch(report_date, base_branch=args.base_branch)
        print(f"[2/4] Switched to branch: {branch_name}")
    else:
        print("[2/4] Skipping git branch switch (--skip-branch)")

    if not args.no_reset_meta:
        reset_release_meta()
        print(f"[3/4] Reset release metadata template: {DEFAULT_META_PATH}")
    else:
        print("[3/4] Keeping existing release_meta.toml (--no-reset-meta)")

    if not args.skip_dashboard:
        print("[4/4] Building dashboard artifacts (make -C dashboard/)...")
        run_dashboard_build()
    else:
        print("[4/4] Skipping dashboard build (--skip-dashboard)")

    print("\n=== Ready for article update ===")
    print("Next steps:")
    print("  1. Start Marimo editor:  make weekly-edit")
    print(f"  2. Ask AI to update:     /weekly-report-update {args.url}")
    print("  3. Review & edit articles, fill caption/x_post in notebook/report/release_meta.toml")
    print("  4. Generate outputs:     make weekly-publish")


if __name__ == "__main__":
    try:
        main()
        sys.exit(0)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
