"""ファミ通ハード集計生ログ（database/update/logs/）からモデル別週販を読み込む。"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
import os
from pathlib import Path
import re

import polars as pl

from .catalog.famitsu_logs import _HARDWARE_AGGREGATION_MAP

_SKU_TO_HW: dict[str, str] = {
    sku: hw for hw, skus in _HARDWARE_AGGREGATION_MAP.items() for sku in skus
}

_SKU_CANONICAL_MAP: dict[str, str] = {
    "Nintendo Switch（有機ELモデル）": "Switch（有機ELモデル）",
    "XBOX Series X": "Xbox Series X",
    "XBOX Series X デジタルエディション": "Xbox Series X デジタルエディション",
    "XBOX Series S": "Xbox Series S",
}

_PERIOD_RE = re.compile(
    r"集計期間は(\d{4})年(\d{1,2})月(\d{1,2})日[～〜\-~](?:(\d{4})年)?(\d{1,2})月(\d{1,2})日"
)
_SKU_LINE_RE = re.compile(
    r"^(?P<sku>.+?)／(?P<units>[\d,]+)台(?:（累計(?P<cum>[^）]+)台）)?"
)
_URL_RE = re.compile(r"^https?://\S+")

FAMITSU_SKU_LOGS_SCHEMA: dict[str, pl.DataType] = {
    "begin_date": pl.Date,
    "report_date": pl.Date,
    "period_date": pl.Int16,
    "hw": pl.String,
    "sku": pl.String,
    "units": pl.Int64,
    "sum_units": pl.Int64,
    "hw_units": pl.Int64,
    "sku_share_pct": pl.Float64,
    "source_url": pl.String,
    "log_file": pl.String,
}


def _resolve_default_log_dir() -> Path:
    env_dir = os.environ.get("FAMITSU_LOG_DIR")
    if env_dir:
        return Path(env_dir).expanduser()
    return Path(__file__).resolve().parents[2] / "database" / "update" / "logs"


def _parse_japanese_units(raw: str | None) -> int | None:
    """'693万5745' や '592万34' や '37,320' などの台数表記を整数へ変換する。"""
    if not raw:
        return None
    cleaned = raw.replace(",", "").strip()
    if not cleaned:
        return None
    if "万" in cleaned:
        man_str, rem_str = cleaned.split("万", 1)
        man = int(man_str) if man_str else 0
        rem = int(rem_str) if rem_str else 0
        return man * 10_000 + rem
    return int(cleaned)


def _parse_period_dates(text: str) -> tuple[date, date] | None:
    """注記行から (begin_date, report_date) を抽出する。年またぎにも対応する。"""
    match = _PERIOD_RE.search(text)
    if not match:
        return None
    y1, m1, d1, y2, m2, d2 = match.groups()
    start_year, start_month, start_day = int(y1), int(m1), int(d1)
    end_month, end_day = int(m2), int(d2)
    if y2 is not None:
        end_year = int(y2)
    else:
        end_year = start_year + 1 if end_month < start_month else start_year
    return date(start_year, start_month, start_day), date(end_year, end_month, end_day)


def _normalize_hw_filter(hw: str | Sequence[str] | None) -> list[str] | None:
    if hw is None:
        return None
    if isinstance(hw, str):
        return [hw]
    return list(hw)


def _empty_sku_logs_df() -> pl.DataFrame:
    return pl.DataFrame(schema=FAMITSU_SKU_LOGS_SCHEMA)


def load_famitsu_sku_logs(
    log_dir: str | Path | None = None,
    *,
    hw: str | Sequence[str] | None = None,
    begin: date | None = None,
    end: date | None = None,
) -> pl.DataFrame:
    """database/update/logs 配下のファミ通ハード集計生ログからモデル別（SKU別）週販を読み込む。

    ファイル名の日付だけに依存せず、本文末尾の『集計期間は...』注記から
    ``begin_date`` / ``report_date`` を厳密に特定する。同一 ``report_date`` に
    複数ファイルが存在する場合は ``.log`` を ``.txt`` より優先し、同一拡張子なら
    ファイル名昇順の後発を採用する。

    Args:
        log_dir: ログディレクトリ。省略時は環境変数 ``FAMITSU_LOG_DIR``、
            未設定ならリポジトリ配下の ``database/update/logs`` を参照する。
        hw: 抽出する親ハードID（例: ``"PS5"`` または ``["PS5", "NSW"]``）。
            省略時は全ハード。
        begin: ``report_date`` の下限（両端含む）。
        end: ``report_date`` の上限（両端含む）。

    Returns:
        モデル別週販の long 形式 Polars DataFrame（``report_date``, ``hw``, ``sku`` 昇順）。
    """
    target_dir = Path(log_dir).expanduser() if log_dir is not None else _resolve_default_log_dir()
    if not target_dir.exists() or not target_dir.is_dir():
        return _empty_sku_logs_df()

    # 同一 report_date の重複は .txt -> .log の順で後勝ち（.log優先）にする
    log_files = sorted(
        (p for p in target_dir.iterdir() if p.is_file() and p.suffix in (".log", ".txt")),
        key=lambda p: (0 if p.suffix == ".txt" else 1, p.name),
    )

    records_by_date: dict[date, list[dict]] = {}
    for file_path in log_files:
        text = file_path.read_text(encoding="utf-8", errors="replace")
        period = _parse_period_dates(text)
        if period is None:
            continue
        begin_date, report_date = period
        period_date = (report_date - begin_date).days + 1

        lines = [line.strip() for line in text.splitlines() if line.strip()]
        source_url = lines[0] if lines and _URL_RE.match(lines[0]) else None

        week_rows: list[dict] = []
        for line in lines:
            if line.startswith("※") or _URL_RE.match(line):
                continue
            m = _SKU_LINE_RE.match(line)
            if not m:
                continue
            raw_sku = m.group("sku").strip()
            canonical_sku = _SKU_CANONICAL_MAP.get(raw_sku, raw_sku)
            mapped_hw = _SKU_TO_HW.get(raw_sku) or _SKU_TO_HW.get(canonical_sku)
            units = int(m.group("units").replace(",", ""))
            sum_units = _parse_japanese_units(m.group("cum"))
            week_rows.append(
                {
                    "begin_date": begin_date,
                    "report_date": report_date,
                    "period_date": period_date,
                    "hw": mapped_hw,
                    "sku": canonical_sku,
                    "units": units,
                    "sum_units": sum_units,
                    "source_url": source_url,
                    "log_file": file_path.name,
                }
            )
        if week_rows:
            records_by_date[report_date] = week_rows

    all_rows = [row for rows in records_by_date.values() for row in rows]
    if not all_rows:
        return _empty_sku_logs_df()

    df = pl.DataFrame(
        all_rows,
        schema={
            "begin_date": pl.Date,
            "report_date": pl.Date,
            "period_date": pl.Int16,
            "hw": pl.String,
            "sku": pl.String,
            "units": pl.Int64,
            "sum_units": pl.Int64,
            "source_url": pl.String,
            "log_file": pl.String,
        },
    )

    df = (
        df.with_columns(
            pl.when(pl.col("hw").is_not_null())
            .then(pl.col("units").sum().over(["report_date", "hw"]))
            .otherwise(None)
            .cast(pl.Int64)
            .alias("hw_units")
        )
        .with_columns(
            pl.when(pl.col("hw_units").is_not_null() & (pl.col("hw_units") > 0))
            .then((pl.col("units") / pl.col("hw_units") * 100.0).round(2))
            .otherwise(None)
            .cast(pl.Float64)
            .alias("sku_share_pct")
        )
        .select(list(FAMITSU_SKU_LOGS_SCHEMA))
    )

    hw_list = _normalize_hw_filter(hw)
    if hw_list is not None:
        df = df.filter(pl.col("hw").is_in(hw_list))
    if begin is not None:
        df = df.filter(pl.col("report_date") >= begin)
    if end is not None:
        df = df.filter(pl.col("report_date") <= end)

    return df.sort(["report_date", "hw", "sku"], nulls_last=True)
