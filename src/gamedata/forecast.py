"""ゲームハード販売台数の52週平均・年末予測関数群。"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime, timedelta
import math

import polars as pl


_CONTEXT_COLUMNS = {
    "report_date",
    "year",
    "hw",
    "maker_name",
    "units",
}
_FORECAST_COLUMNS = [
    "model",
    "as_of",
    "hw",
    "maker_name",
    "actual_ytd_units",
    "forecast_remaining_units",
    "forecast_year_units",
]
_PERIOD_FORECAST_COLUMNS = [
    "model",
    "as_of",
    "period_start_date",
    "target_date",
    "hw",
    "maker_name",
    "actual_period_units",
    "forecast_remaining_units",
    "forecast_period_units",
    "forecast_cumulative_units",
]
_CROSSOVER_SCHEMA: dict[str, pl.DataType] = {
    "model": pl.String,
    "as_of": pl.Date,
    "chaser_hw": pl.String,
    "target_hw": pl.String,
    "chaser_units": pl.Int64,
    "target_units": pl.Int64,
    "chaser_ma52w": pl.Float64,
    "target_ma52w": pl.Float64,
    "weekly_gap_closure": pl.Float64,
    "weeks_to_crossover": pl.Int64,
    "crossover_date": pl.Date,
    "chaser_forecast_units": pl.Int64,
    "target_forecast_units": pl.Int64,
}


def _validate_sales_frame(sales_df: pl.DataFrame, required: set[str]) -> None:
    if not isinstance(sales_df, pl.DataFrame):
        raise TypeError("sales_df must be a polars.DataFrame")
    missing = sorted(required - set(sales_df.columns))
    if missing:
        raise ValueError(f"sales_dfに必要な列がありません: {', '.join(missing)}")
    if sales_df.is_empty():
        raise ValueError("sales_dfに販売実績がありません")


def _positive_int(value: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name}は1以上の整数を指定してください")


def _normalize_date(value: date | datetime | None, name: str) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raise TypeError(f"{name}はdatetime.dateまたはdatetime.datetime、Noneを指定してください")


def _forecast_context(
    sales_df: pl.DataFrame,
    as_of: date | datetime | None = None,
    hw: Sequence[str] | None = None,
    *,
    required: set[str] | None = None,
) -> tuple[date, int, pl.DataFrame, pl.DataFrame]:
    """予測の基準日と対象年の実績を準備する内部ヘルパー。"""
    _validate_sales_frame(sales_df, _CONTEXT_COLUMNS | (required or set()))
    max_date = sales_df.select(pl.col("report_date").max()).item()
    if isinstance(max_date, datetime):
        max_date = max_date.date()
    if not isinstance(max_date, date):
        raise ValueError("report_dateは日付型である必要があります")
    normalized_as_of = _normalize_date(as_of, "as_of")
    resolved_as_of = max_date if normalized_as_of is None else min(normalized_as_of, max_date)
    year = resolved_as_of.year
    current = sales_df.filter(
        (pl.col("report_date") <= resolved_as_of) & (pl.col("year") == year)
    )
    if hw is not None:
        current = current.filter(pl.col("hw").is_in(list(hw)))
    if current.is_empty():
        raise ValueError(f"{year}年の販売実績がありません")
    actual = current.group_by(["hw", "maker_name"]).agg(
        pl.col("units").sum().alias("actual_ytd_units")
    )
    return resolved_as_of, year, current, actual


def forecast_52w(
    sales_df: pl.DataFrame,
    as_of: date | datetime | None = None,
    period_start_date: date | datetime | None = None,
    target_date: date | datetime | None = None,
    weeks: int | None = None,
    hw: Sequence[str] | None = None,
) -> pl.DataFrame:
    """保存済みの52週移動平均から任意期間・将来累計を予測する。

    入力がすべて7日集計済みであることを前提に、基準日時点の ``ma52w``
    （過去52週の週平均販売台数）が ``target_date`` まで続くと仮定する。
    ``period_start_date`` を省略すると基準日の属する年の1月1日、
    ``target_date`` と ``weeks`` の両方を省略すると同年12月31日を使う。
    ``weeks`` を指定すると基準日から指定週数後を ``target_date`` とする。
    対象日は年をまたいで指定できる。

    Returns:
        指定期間の実績・予測累計に加え、対象日時点のハード別累計予測
        ``forecast_cumulative_units`` を持つDataFrame。後者は開始日や
        ハードごとの発売日に依存せず、基準日時点の ``sum_units`` に残期間
        予測を加えて計算する。

    Raises:
        ValueError: ``target_date`` と ``weeks`` を同時指定した場合、
            ``period_start_date <= as_of <= target_date`` を満たさない場合、
            または必須列・販売実績が不足する場合。
    """
    if target_date is not None and weeks is not None:
        raise ValueError("target_dateとweeksは同時に指定できません")
    if weeks is not None:
        _positive_int(weeks, "weeks")

    resolved_as_of, year, _, actual = _forecast_context(
        sales_df, as_of, hw, required={"ma52w", "sum_units"}
    )
    normalized_start = _normalize_date(period_start_date, "period_start_date")
    normalized_target = _normalize_date(target_date, "target_date")
    start = date(year, 1, 1) if normalized_start is None else normalized_start
    if weeks is not None:
        target = resolved_as_of + timedelta(weeks=weeks)
    else:
        target = date(year, 12, 31) if normalized_target is None else normalized_target
    if start > resolved_as_of:
        raise ValueError("period_start_dateはas_of以前の日付を指定してください")
    if target < resolved_as_of:
        raise ValueError("target_dateはas_of以後の日付を指定してください")

    target_hw = actual.get_column("hw").to_list()
    snapshot = (
        sales_df.filter(
            (pl.col("report_date") <= resolved_as_of)
            & pl.col("hw").is_in(target_hw)
        )
        .sort("report_date")
        .group_by("hw")
        .agg(
            pl.col("maker_name").last().alias("maker_name"),
            pl.col("ma52w").last().alias("weekly_run_rate"),
            pl.col("sum_units").last().alias("actual_cumulative_units"),
        )
    )
    period_actual = (
        sales_df.filter(
            (pl.col("report_date") >= start)
            & (pl.col("report_date") <= resolved_as_of)
            & pl.col("hw").is_in(target_hw)
        )
        .group_by("hw")
        .agg(pl.col("units").sum().alias("actual_period_units"))
    )
    remaining_days = (target - resolved_as_of).days
    return (
        snapshot.join(period_actual, on="hw", how="left")
        .with_columns(
            pl.col("actual_period_units").fill_null(0).cast(pl.Int64),
            (pl.col("weekly_run_rate") * remaining_days / 7)
            .round(0)
            .cast(pl.Int64)
            .alias("forecast_remaining_units"),
            pl.lit("trailing_52w").alias("model"),
            pl.lit(resolved_as_of).alias("as_of"),
            pl.lit(start).alias("period_start_date"),
            pl.lit(target).alias("target_date"),
        )
        .with_columns(
            (pl.col("actual_period_units") + pl.col("forecast_remaining_units")).alias(
                "forecast_period_units"
            ),
            (pl.col("actual_cumulative_units") + pl.col("forecast_remaining_units")).alias(
                "forecast_cumulative_units"
            ),
        )
        .select(_PERIOD_FORECAST_COLUMNS)
        .sort("forecast_period_units", descending=True)
    )


def forecast_crossover_52w(
    sales_df: pl.DataFrame,
    chaser_hw: str,
    target_hw: str,
    as_of: date | datetime | None = None,
) -> pl.DataFrame:
    """52週移動平均の差から2機種間の累計逆転（追いつき）時期と予測累計を算出する。

    基準日時点の ``sum_units`` と ``ma52w`` を用い、``chaser_hw`` が
    ``target_hw`` の累計販売台数に追いつくまでの週数（切り上げ整数週）、
    交差予測日、および交差時点での両機種の予測累計販売台数を1行のDataFrameで返す。
    すでに逆転済み（差が0以下）または追う側の52週平均が上回っていない場合は、
    交差関連列を ``null`` にして返す。
    """
    if chaser_hw == target_hw:
        raise ValueError("chaser_hwとtarget_hwには異なるハードを指定してください")
    _validate_sales_frame(sales_df, {"report_date", "hw", "sum_units", "ma52w"})
    max_date = sales_df.select(pl.col("report_date").max()).item()
    if isinstance(max_date, datetime):
        max_date = max_date.date()
    if not isinstance(max_date, date):
        raise ValueError("report_dateは日付型である必要があります")
    normalized_as_of = _normalize_date(as_of, "as_of")
    resolved_as_of = max_date if normalized_as_of is None else min(normalized_as_of, max_date)

    snapshot = (
        sales_df.filter(
            (pl.col("report_date") <= resolved_as_of)
            & pl.col("hw").is_in([chaser_hw, target_hw])
        )
        .sort("report_date")
        .group_by("hw")
        .agg(
            pl.col("sum_units").last().alias("sum_units"),
            pl.col("ma52w").last().alias("ma52w"),
        )
    )
    by_hw = {row["hw"]: row for row in snapshot.iter_rows(named=True)}
    missing_hw = [name for name in (chaser_hw, target_hw) if name not in by_hw]
    if missing_hw:
        raise ValueError(f"指定されたハードの販売実績がありません: {', '.join(missing_hw)}")

    chaser = by_hw[chaser_hw]
    target = by_hw[target_hw]
    if chaser["ma52w"] is None or target["ma52w"] is None:
        raise ValueError("ma52wがnullのため交差予測を計算できません")

    chaser_units = int(chaser["sum_units"])
    target_units = int(target["sum_units"])
    chaser_ma52w = float(chaser["ma52w"])
    target_ma52w = float(target["ma52w"])
    gap = target_units - chaser_units
    weekly_gap_closure = chaser_ma52w - target_ma52w

    if gap > 0 and weekly_gap_closure > 0:
        weeks_to_crossover: int | None = math.ceil(gap / weekly_gap_closure)
        crossover_date: date | None = resolved_as_of + timedelta(weeks=weeks_to_crossover)
        chaser_forecast_units: int | None = round(chaser_units + chaser_ma52w * weeks_to_crossover)
        target_forecast_units: int | None = round(target_units + target_ma52w * weeks_to_crossover)
    else:
        weeks_to_crossover = None
        crossover_date = None
        chaser_forecast_units = None
        target_forecast_units = None

    return pl.DataFrame(
        [
            {
                "model": "trailing_52w",
                "as_of": resolved_as_of,
                "chaser_hw": chaser_hw,
                "target_hw": target_hw,
                "chaser_units": chaser_units,
                "target_units": target_units,
                "chaser_ma52w": chaser_ma52w,
                "target_ma52w": target_ma52w,
                "weekly_gap_closure": weekly_gap_closure,
                "weeks_to_crossover": weeks_to_crossover,
                "crossover_date": crossover_date,
                "chaser_forecast_units": chaser_forecast_units,
                "target_forecast_units": target_forecast_units,
            }
        ],
        schema=_CROSSOVER_SCHEMA,
    )


def forecast_year_end_quarter_share(
    sales_df: pl.DataFrame,
    as_of: date | datetime | None = None,
    history_years: int = 5,
    hw: Sequence[str] | None = None,
) -> pl.DataFrame:
    """メーカー別の過去年四半期構成比から年末販売台数を予測する。

    完全な過去年についてメーカー別四半期シェアの中央値を使う。メーカーの
    履歴が4四半期分そろわない場合は、全メーカーの四半期シェアへフォール
    バックする。``model`` は ``maker_quarter_share`` となる。
    """
    _positive_int(history_years, "history_years")
    resolved_as_of, year, _, actual = _forecast_context(
        sales_df, as_of, hw, required={"q_num"}
    )
    history = sales_df.filter(
        (pl.col("year") >= year - history_years) & (pl.col("year") < year)
    )
    quarterly = history.group_by(["maker_name", "year", "q_num"]).agg(
        pl.col("units").sum().alias("quarter_units")
    )
    annual = quarterly.group_by(["maker_name", "year"]).agg(
        pl.col("quarter_units").sum().alias("annual_units"),
        pl.col("q_num").n_unique().alias("quarter_count"),
    )
    shares = (
        quarterly.join(annual, on=["maker_name", "year"])
        .filter((pl.col("quarter_count") == 4) & (pl.col("annual_units") > 0))
        .with_columns((pl.col("quarter_units") / pl.col("annual_units")).alias("share"))
        .group_by(["maker_name", "q_num"])
        .agg(pl.col("share").median().alias("quarter_share"))
    )
    global_shares = (
        quarterly.group_by(["year", "q_num"]).agg(pl.col("quarter_units").sum())
        .join(
            quarterly.group_by("year").agg(
                pl.col("quarter_units").sum().alias("annual_units")
            ),
            on="year",
        )
        .with_columns((pl.col("quarter_units") / pl.col("annual_units")).alias("share"))
        .group_by("q_num")
        .agg(pl.col("share").median().alias("quarter_share"))
    )
    quarter = (resolved_as_of.month - 1) // 3 + 1
    quarter_start_month = (quarter - 1) * 3 + 1
    quarter_start = date(year, quarter_start_month, 1)
    quarter_end = date(year, 12, 31) if quarter == 4 else date(year, quarter_start_month + 3, 1)
    quarter_days = (quarter_end - quarter_start).days + (1 if quarter == 4 else 0)
    elapsed_fraction = min(1.0, ((resolved_as_of - quarter_start).days + 1) / quarter_days)
    fallback = {
        int(row["q_num"]): float(row["quarter_share"])
        for row in global_shares.iter_rows(named=True)
    }
    rows = []
    for row in actual.iter_rows(named=True):
        maker_shares = {
            int(item["q_num"]): float(item["quarter_share"])
            for item in shares.filter(pl.col("maker_name") == row["maker_name"]).iter_rows(named=True)
        }
        profile = maker_shares if len(maker_shares) == 4 else fallback
        elapsed_share = sum(profile.get(q, 0.0) for q in range(1, quarter))
        elapsed_share += profile.get(quarter, 0.0) * elapsed_fraction
        estimate = round(row["actual_ytd_units"] / elapsed_share) if elapsed_share > 0 else None
        rows.append(
            {
                "model": "maker_quarter_share",
                "as_of": resolved_as_of,
                "hw": row["hw"],
                "maker_name": row["maker_name"],
                "actual_ytd_units": row["actual_ytd_units"],
                "forecast_remaining_units": None
                if estimate is None
                else max(0, estimate - row["actual_ytd_units"]),
                "forecast_year_units": estimate,
            }
        )
    return pl.DataFrame(rows).select(_FORECAST_COLUMNS).sort("forecast_year_units", descending=True)


def forecast_year_end_yoy_seasonal(
    sales_df: pl.DataFrame,
    as_of: date | datetime | None = None,
    scale_bounds: tuple[float, float] = (0.25, 4.0),
    hw: Sequence[str] | None = None,
) -> pl.DataFrame:
    """前年の残期間販売を当年YTD比で補正して年末販売台数を予測する。

    前年の同日までの累計比を ``scale_bounds`` に収め、その倍率で前年残期間の
    販売を補正する。前年実績がないハードの予測値はnullとなる。``model`` は
    ``yoy_seasonal`` となる。
    """
    try:
        lower_bound, upper_bound = scale_bounds
    except (TypeError, ValueError) as exc:
        raise ValueError("scale_boundsは0より大きい昇順の2要素タプルを指定してください") from exc
    if (
        not isinstance(lower_bound, (int, float))
        or not isinstance(upper_bound, (int, float))
        or lower_bound <= 0
        or lower_bound > upper_bound
    ):
        raise ValueError("scale_boundsは0より大きい昇順の2要素タプルを指定してください")
    resolved_as_of, year, _, actual = _forecast_context(sales_df, as_of, hw)
    try:
        prior_cutoff = date(year - 1, resolved_as_of.month, resolved_as_of.day)
    except ValueError:
        prior_cutoff = date(year - 1, 2, 28)
    prior = sales_df.filter(pl.col("year") == year - 1)
    prior_ytd = prior.filter(pl.col("report_date") <= prior_cutoff).group_by("hw").agg(
        pl.col("units").sum().alias("prior_ytd_units")
    )
    prior_remaining = prior.filter(pl.col("report_date") > prior_cutoff).group_by("hw").agg(
        pl.col("units").sum().alias("prior_remaining_units")
    )
    return (
        actual.join(prior_ytd, on="hw", how="left")
        .join(prior_remaining, on="hw", how="left")
        .with_columns(
            (pl.col("actual_ytd_units") / pl.col("prior_ytd_units"))
            .clip(lower_bound, upper_bound)
            .alias("yoy_scale")
        )
        .with_columns(
            (pl.col("prior_remaining_units") * pl.col("yoy_scale"))
            .round(0)
            .cast(pl.Int64)
            .alias("forecast_remaining_units")
        )
        .with_columns(
            (pl.col("actual_ytd_units") + pl.col("forecast_remaining_units")).alias(
                "forecast_year_units"
            ),
            pl.lit("yoy_seasonal").alias("model"),
            pl.lit(resolved_as_of).alias("as_of"),
        )
        .select(_FORECAST_COLUMNS)
        .sort("forecast_year_units", descending=True)
    )


def forecast_year_end_all(
    sales_df: pl.DataFrame,
    as_of: date | datetime | None = None,
    hw: Sequence[str] | None = None,
) -> pl.DataFrame:
    """3モデルと中央値アンサンブルで年末販売台数・累計台数を予測する。

    個別モデルと ``median_ensemble`` を縦に連結する。後者は利用可能な年間
    予測の中央値であり、単一モデルの極端な値を抑えるためのものだが、精度を
    保証しない。返却値には基準日時点の累計に残期間予測を加えた
    ``forecast_cumulative_units`` も含む。
    """
    _validate_sales_frame(sales_df, _CONTEXT_COLUMNS | {"ma52w", "q_num", "sum_units"})
    forecasts = pl.concat(
        [
            forecast_52w(sales_df, as_of, hw=hw)
            .select(
                "model",
                "as_of",
                "hw",
                "maker_name",
                pl.col("actual_period_units").alias("actual_ytd_units"),
                "forecast_remaining_units",
                pl.col("forecast_period_units").alias("forecast_year_units"),
            ),
            forecast_year_end_quarter_share(sales_df, as_of, hw=hw),
            forecast_year_end_yoy_seasonal(sales_df, as_of, hw=hw),
        ],
        how="vertical_relaxed",
    )
    ensemble = (
        forecasts.filter(pl.col("forecast_year_units").is_not_null())
        .group_by(["as_of", "hw", "maker_name", "actual_ytd_units"])
        .agg(
            pl.col("forecast_year_units")
            .median()
            .round(0)
            .cast(pl.Int64)
            .alias("forecast_year_units")
        )
        .with_columns(
            (pl.col("forecast_year_units") - pl.col("actual_ytd_units")).alias(
                "forecast_remaining_units"
            ),
            pl.lit("median_ensemble").alias("model"),
        )
        .select(_FORECAST_COLUMNS)
    )
    combined = pl.concat([forecasts, ensemble], how="vertical_relaxed")
    latest_cumulative = (
        sales_df.filter(pl.col("report_date") <= combined.get_column("as_of")[0])
        .sort("report_date")
        .group_by("hw")
        .agg(pl.col("sum_units").last().alias("actual_cumulative_units"))
    )
    return (
        combined.join(latest_cumulative, on="hw", how="left")
        .with_columns(
            (pl.col("actual_cumulative_units") + pl.col("forecast_remaining_units")).alias(
                "forecast_cumulative_units"
            )
        )
        .drop("actual_cumulative_units")
        .sort(["hw", "model"])
    )
