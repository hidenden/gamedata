from collections.abc import Sequence
from datetime import datetime, timedelta

import polars as pl

_SUPPORTED_WEEKLY_AGGS = frozenset(
    {"mean", "median", "max", "min", "first", "last", "sum", "std"}
)


def report_begin(date: datetime) -> datetime:
    """4半期単位で「約1年前」に相当するレポート開始日を返す。

    入力月に応じて、以下の日付（いずれも月初）を返す。

    - 1〜3月: 前年 4/1
    - 4〜6月: 前年 7/1
    - 7〜9月: 前年 10/1
    - 10〜12月: 当年 1/1

    Args:
        date: 基準となる日付。

    Returns:
        レポート開始日（datetime、時刻は 00:00:00）。
    """
    year = date.year
    month = date.month

    if month in [1, 2, 3]:
        return datetime(year - 1, 4, 1)
    elif month in [4, 5, 6]:
        return datetime(year - 1, 7, 1)
    elif month in [7, 8, 9]:
        return datetime(year - 1, 10, 1)
    else:  # month in [10, 11, 12]
        return datetime(year, 1, 1)


def years_ago(date: datetime, diff_year: int = 2) -> datetime:
    """指定年数だけ遡った年の1月1日を返す。

    Args:
        date: 基準となる日付。
        diff_year: 何年前にするか（年数）。

    Returns:
        (date.year - diff_year) 年の 1/1（datetime、時刻は 00:00:00）。
    """
    year = date.year
    return datetime(year - diff_year, 1, 1)


def weeks_before(date: datetime, diff_week: int = 4) -> datetime:
    """指定週数だけ前の日付を返す。

    Args:
        date: 基準となる日付。
        diff_week: 何週間前にするか（週数）。

    Returns:
        date から diff_week 週間前の datetime。
    """
    return date - timedelta(weeks=diff_week)


def aggregate_daily_to_famitsu_weekly(
    daily_df: pl.DataFrame,
    date_col: str = "date",
    value_cols: str | Sequence[str] | None = None,
    *,
    group_by: str | Sequence[str] | None = None,
    aggs: Sequence[str] = ("mean", "max", "min", "last"),
) -> pl.DataFrame:
    """日次の外部時系列データをファミ通週次（月〜日、末尾日曜=report_date）へ集計する。

    買取価格・為替レート・実売価格などの日次データを、``hard_sales_all_df`` の
    ``report_date``（通常日曜日）と直接 ``join`` できる週次テーブルへ変換する。

    Args:
        daily_df: 日次データの Polars DataFrame。
        date_col: 日付列名（``Date`` / ``Datetime`` / ISO形式 ``String`` に対応）。
        value_cols: 集計対象の数値列名（単一文字列またはシーケンス）。
            省略時は ``date_col``・``group_by`` 以外の全数値列を自動選択する。
        group_by: 週次に加えてグルーピングする列名（例: モデル別・通貨別・店舗別）。
        aggs: 各 ``value_cols`` に対して計算する集計関数の並び。
            対応値: ``"mean"``, ``"median"``, ``"max"``, ``"min"``,
            ``"first"``, ``"last"``, ``"sum"``, ``"std"``。

    Returns:
        ``[*group_by, "begin_date", "report_date", "obs_days", *集計列]`` の
        Polars DataFrame（``[*group_by, "report_date"]`` 昇順）。
    """
    if date_col not in daily_df.columns:
        raise ValueError(f"date_col '{date_col}' が DataFrame に存在しません")

    if group_by is None:
        group_cols: list[str] = []
    elif isinstance(group_by, str):
        group_cols = [group_by]
    else:
        group_cols = list(group_by)

    missing_groups = [c for c in group_cols if c not in daily_df.columns]
    if missing_groups:
        raise ValueError(f"group_by 列が DataFrame に存在しません: {missing_groups}")

    if value_cols is None:
        excluded = {date_col, *group_cols}
        target_cols = [
            col
            for col, dtype in daily_df.schema.items()
            if col not in excluded and dtype.is_numeric()
        ]
    elif isinstance(value_cols, str):
        target_cols = [value_cols]
    else:
        target_cols = list(value_cols)

    missing_values = [c for c in target_cols if c not in daily_df.columns]
    if missing_values:
        raise ValueError(f"value_cols 列が DataFrame に存在しません: {missing_values}")

    agg_list = list(aggs)
    if not agg_list:
        raise ValueError("aggs は1つ以上指定してください")
    invalid_aggs = [a for a in agg_list if a not in _SUPPORTED_WEEKLY_AGGS]
    if invalid_aggs:
        raise ValueError(
            f"未対応の集計関数です: {invalid_aggs}（対応: {sorted(_SUPPORTED_WEEKLY_AGGS)}）"
        )

    date_dtype = daily_df.schema[date_col]
    if date_dtype == pl.Date:
        date_expr = pl.col(date_col)
    elif isinstance(date_dtype, pl.Datetime):
        date_expr = pl.col(date_col).dt.date()
    elif date_dtype == pl.String:
        date_expr = pl.col(date_col).str.to_date()
    else:
        raise TypeError(
            f"date_col '{date_col}' は Date / Datetime / String である必要があります（実際: {date_dtype}）"
        )

    # 月曜(1)→+6日、日曜(7)→+0日 としてファミ通週次末日（日曜）を算出
    with_week = daily_df.with_columns(date_expr.alias("__famitsu_date__")).with_columns(
        (
            pl.col("__famitsu_date__")
            + pl.duration(days=7 - pl.col("__famitsu_date__").dt.weekday())
        ).alias("report_date")
    ).with_columns(
        (pl.col("report_date") - pl.duration(days=6)).alias("begin_date")
    )

    agg_exprs: list[pl.Expr] = [pl.len().cast(pl.Int64).alias("obs_days")]
    for col in target_cols:
        for agg_name in agg_list:
            expr = getattr(pl.col(col), agg_name)().alias(f"{col}_{agg_name}")
            agg_exprs.append(expr)

    keys = [*group_cols, "begin_date", "report_date"]
    return (
        with_week.sort("__famitsu_date__")
        .group_by(keys, maintain_order=False)
        .agg(agg_exprs)
        .sort([*group_cols, "report_date"])
    )
