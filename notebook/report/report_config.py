from __future__ import annotations

from datetime import date, datetime
import os
from pathlib import Path
import tomllib
from typing import Any

DEFAULT_META_PATH = Path(__file__).resolve().parent / "release_meta.toml"
REPORT_DATE_ENV = "REPORT_DATE"


def _to_datetime(value: str | date | datetime) -> datetime:
    if isinstance(value, datetime):
        return datetime(value.year, value.month, value.day)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if isinstance(value, str):
        parsed = date.fromisoformat(value.strip())
        return datetime(parsed.year, parsed.month, parsed.day)
    raise TypeError(f"Unsupported date value: {value!r}")


def load_release_meta(meta_path: str | Path | None = None) -> dict[str, str]:
    """release_meta.toml を読み込み、正規化した辞書を返す。"""
    path = Path(meta_path) if meta_path is not None else DEFAULT_META_PATH
    with path.open("rb") as f:
        raw = tomllib.load(f)

    raw_date = raw.get("date", "")
    if isinstance(raw_date, (date, datetime)):
        date_str = raw_date.strftime("%Y-%m-%d")
    elif isinstance(raw_date, str):
        date_str = raw_date.strip()
    else:
        raise TypeError(f"Invalid 'date' in {path}: {raw_date!r}")

    caption = str(raw.get("caption", "")).strip()
    x_post = str(raw.get("x_post", "")).strip()
    source_url = str(raw.get("source_url", "")).strip()
    return {
        "date": date_str,
        "caption": caption,
        "x_post": x_post,
        "source_url": source_url,
    }


def resolve_report_date(
    meta_date: str | date | datetime | None = None,
    df: Any | None = None,
) -> datetime:
    """レポート基準日を決定する。

    優先順位:
    1. 環境変数 REPORT_DATE (YYYY-MM-DD)
    2. release_meta.toml の date (非空のとき)
    3. 引数 df の report_date 最大値（未指定なら gamedata.load_hard_sales() の最大値）
    """
    env_date = os.getenv(REPORT_DATE_ENV, "").strip()
    if env_date:
        return _to_datetime(env_date)

    if meta_date:
        return _to_datetime(meta_date)

    if df is None:
        import gamedata as g

        df = g.load_hard_sales()

    latest = df["report_date"].max()
    if latest is None:
        raise ValueError("hard_sales DataFrame has no report_date values.")
    return _to_datetime(latest)


def format_description(report_date: datetime, caption: str) -> str:
    date_str = report_date.strftime("%Y.%m.%d")
    cleaned = caption.strip()
    if cleaned:
        return f"{cleaned}:{date_str}ハード週販レポート"
    return f"{date_str}ハード週販レポート"


def get_config(
    df: Any | None = None,
    meta_path: str | Path | None = None,
) -> dict[str, Any]:
    """週販レポートおよび公開スクリプト向けの設定辞書を返す。"""
    meta = load_release_meta(meta_path)
    the_date = resolve_report_date(meta["date"], df=df)
    caption = meta["caption"]

    return {
        "date": the_date,
        "year": the_date.year,
        "large": True,
        "caption": caption,
        "description": format_description(the_date, caption),
        "x_post": meta["x_post"],
    }
