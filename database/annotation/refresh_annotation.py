#!/usr/bin/env python3
"""game_annotation.csv を検証し、SQLite の gamehard_annotation テーブルを原子的に再生成する。"""

from __future__ import annotations

import argparse
import csv
from datetime import date
import io
import os
from pathlib import Path
import sqlite3

import polars as pl


ANNOTATION_DIR = Path(__file__).resolve().parent
DB_PATH = "/Users/hide/Documents/sqlite3/gamehard.db"
ANNOTATION_CSV = ANNOTATION_DIR / "game_annotation.csv"
HARD_INFO_CSV = ANNOTATION_DIR.parent / "hard_info.csv"
REQUIRED_COLUMNS = {"date", "hw", "note", "level"}
UNICODE_HYPHENS = "[‐‑‒–—−]"
# ISO 8601形式の曜日定数
ISO_MONDAY = 1
ISO_SUNDAY = 7


def load_valid_hws(hard_info_csv: Path | str = HARD_INFO_CSV) -> set[str]:
    """hard_info.csv から有効なハード識別子集合を読み込む。"""
    path = Path(hard_info_csv)
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        return {
            (row["id"] or "").strip()
            for row in reader
            if (row.get("id") or "").strip()
        }


def _read_annotation_csv(csv_path: Path | str) -> pl.DataFrame:
    """UTF-8（BOMあり/なし両対応）で注釈CSVを文字列ベースで読み込む。"""
    raw = Path(csv_path).read_bytes().removeprefix(b"\xef\xbb\xbf")
    return pl.read_csv(
        io.BytesIO(raw),
        encoding="utf-8",
        has_header=True,
        infer_schema=False,
    )


def validate_annotation_df(
    df: pl.DataFrame,
    valid_hws: set[str] | None = None,
) -> pl.DataFrame:
    """注釈 DataFrame を正規化・構造検証し、DB投入用の整形済み DataFrame を返す。

    必須列・実在日付・有効ハード識別子・空 note 禁止・level 1〜5・完全重複禁止を検証する。
    `desc` / `keywords` 列は旧CSV互換のため省略可能で、空欄・空白のみは NULL に正規化する。
    """
    missing = sorted(REQUIRED_COLUMNS - set(df.columns))
    if missing:
        raise ValueError(f"必須列が不足しています: {', '.join(missing)}")

    # 入力元によって混入する Unicode のハイフン類を半角ハイフンへ正規化する。
    normalized = df.with_columns(
        pl.col("date")
        .cast(pl.String)
        .fill_null("")
        .str.strip_chars()
        .str.replace_all(UNICODE_HYPHENS, "-")
        .alias("date"),
        pl.col("hw").cast(pl.String).fill_null("").str.strip_chars().alias("hw"),
        pl.col("note").cast(pl.String).fill_null("").str.strip_chars().alias("note"),
        pl.col("level").cast(pl.String).fill_null("").str.strip_chars().alias("level"),
    )

    for opt_col in ("desc", "keywords"):
        if opt_col not in normalized.columns:
            normalized = normalized.with_columns(
                pl.lit(None, dtype=pl.String).alias(opt_col)
            )
        else:
            normalized = normalized.with_columns(
                pl.when(
                    pl.col(opt_col)
                    .cast(pl.String)
                    .fill_null("")
                    .str.strip_chars()
                    == ""
                )
                .then(pl.lit(None, dtype=pl.String))
                .otherwise(pl.col(opt_col).cast(pl.String).str.strip_chars())
                .alias(opt_col)
            )

    problems: list[str] = []
    parsed_levels: list[int] = []
    seen_exact: dict[tuple[str, str, str], int] = {}

    for idx, row in enumerate(
        normalized.select(["date", "hw", "note", "level"]).iter_rows(named=True),
        start=2,
    ):
        row_date = row["date"]
        row_hw = row["hw"]
        row_note = row["note"]
        row_level = row["level"]
        row_ok = True

        try:
            date.fromisoformat(row_date)
        except ValueError:
            problems.append(f"行{idx}: 日付が不正です ({row_date!r})")
            row_ok = False

        if not row_hw:
            problems.append(f"行{idx}: hw が空です")
            row_ok = False
        elif valid_hws is not None and row_hw not in valid_hws:
            problems.append(f"行{idx}: 未知の hw です ({row_hw!r})")
            row_ok = False

        if not row_note:
            problems.append(f"行{idx}: note が空です")
            row_ok = False

        if row_level not in {"1", "2", "3", "4", "5"}:
            problems.append(f"行{idx}: level は1〜5の整数が必要です ({row_level!r})")
            row_ok = False
        else:
            parsed_levels.append(int(row_level))

        if row_ok:
            key = (row_date, row_hw, row_note)
            if key in seen_exact:
                problems.append(
                    f"行{idx}: 完全重複です（行{seen_exact[key]}と同一: "
                    f"{row_date}, {row_hw}, {row_note}）"
                )
            else:
                seen_exact[key] = idx

    if problems:
        raise ValueError(
            "注釈CSVの構造検証に失敗しました:\n" + "\n".join(f"  - {p}" for p in problems)
        )

    return (
        normalized.with_columns(
            pl.Series("level", parsed_levels, dtype=pl.Int64),
            pl.col("date")
            .str.strptime(pl.Date, format="%Y-%m-%d")
            .alias("annotation_date"),
        )
        .with_columns(
            pl.when(pl.col("annotation_date").dt.weekday() == ISO_SUNDAY)
            .then(pl.col("annotation_date"))
            .otherwise(
                pl.col("annotation_date")
                + pl.duration(days=(ISO_SUNDAY - pl.col("annotation_date").dt.weekday()))
            )
            .alias("report_date")
        )
        .with_columns(
            pl.col("report_date").dt.strftime(format="%Y-%m-%d").alias("report_date_str")
        )
    )


def initialize_table(
    _conn: sqlite3.Connection,
    _debug: bool = False,
    *,
    _commit: bool = True,
) -> None:
    _conn.execute("DROP TABLE IF EXISTS gamehard_annotation")
    _conn.execute("""
    CREATE TABLE gamehard_annotation (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL CHECK(date GLOB '????-??-??'),
        report_date TEXT NOT NULL CHECK(report_date GLOB '????-??-??'),
        hw TEXT NOT NULL,
        note TEXT NOT NULL,
        level INTEGER NOT NULL CHECK(level >= 1 AND level <= 5),
        "desc" TEXT,
        "keywords" TEXT)
    """)
    if _commit:
        _conn.commit()

    if _debug:
        _cursor = _conn.execute("PRAGMA table_info(gamehard_annotation)")
        print("gamehard_annotation table schema:")
        for _column in _cursor.fetchall():
            print(_column)


def load_annotation_csv(
    _conn: sqlite3.Connection,
    _csv_path: str | Path,
    _debug: bool = False,
    *,
    _commit: bool = True,
    _validated_df: pl.DataFrame | None = None,
    valid_hws: set[str] | None = None,
) -> int:
    _df = (
        _validated_df
        if _validated_df is not None
        else validate_annotation_df(_read_annotation_csv(_csv_path), valid_hws=valid_hws)
    )

    rows = [
        (
            idx,
            row["date"],
            row["report_date_str"],
            row["hw"],
            row["note"],
            row["level"],
            row["desc"],
            row["keywords"],
        )
        for idx, row in enumerate(_df.iter_rows(named=True), start=1)
    ]
    _conn.executemany(
        'INSERT INTO gamehard_annotation (id, date, report_date, hw, note, level, "desc", "keywords") '
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    if _commit:
        _conn.commit()

    if _debug:
        _cursor = _conn.execute("SELECT * FROM gamehard_annotation")
        print("Inserted data into gamehard_annotation:")
        for _row in _cursor.fetchall():
            print(_row)

    return len(rows)


def refresh_annotation(
    _default_db_path: str | Path = DB_PATH,
    _annotation_csv: str | Path = ANNOTATION_CSV,
    _debug: bool = False,
    *,
    valid_hws: set[str] | None = None,
    use_env_db: bool = True,
) -> int:
    # CSV 読み込みと構造検証をDB変更前に完了させ、失敗時はDBに一切触れない。
    if valid_hws is None and HARD_INFO_CSV.exists():
        valid_hws = load_valid_hws(HARD_INFO_CSV)

    validated_df = validate_annotation_df(
        _read_annotation_csv(_annotation_csv),
        valid_hws=valid_hws,
    )

    _db_path = (
        os.getenv("GAMEHARD_DB") or str(_default_db_path)
        if use_env_db
        else str(_default_db_path)
    )

    _conn = sqlite3.connect(_db_path, isolation_level=None)
    try:
        _conn.execute("BEGIN IMMEDIATE")
        initialize_table(_conn, _debug=_debug, _commit=False)
        row_count = load_annotation_csv(
            _conn,
            _annotation_csv,
            _debug=_debug,
            _commit=False,
            _validated_df=validated_df,
        )
        _conn.execute("COMMIT")
    except Exception:
        if _conn.in_transaction:
            _conn.execute("ROLLBACK")
        raise
    finally:
        _conn.close()

    return row_count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--csv",
        type=Path,
        default=ANNOTATION_CSV,
        help="入力する注釈 CSV のパス（既定: database/annotation/game_annotation.csv）",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=None,
        help="出力する SQLite DB のパス（未指定時は GAMEHARD_DB または既定パス）",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="テーブルスキーマと投入行を出力する",
    )
    args = parser.parse_args(argv)

    if args.db is not None:
        target_db = args.db
        use_env_db = False
    else:
        target_db = Path(os.getenv("GAMEHARD_DB") or DB_PATH)
        use_env_db = False

    row_count = refresh_annotation(
        target_db,
        args.csv,
        _debug=args.verbose,
        use_env_db=use_env_db,
    )
    print(f"Refreshed gamehard_annotation: {row_count} rows -> {target_db}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
