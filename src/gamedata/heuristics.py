"""ゲームハード販売データから経験則を抽出・検証する分析関数群。"""

from __future__ import annotations

from collections.abc import Sequence
import math
import statistics

import polars as pl


DEFAULT_HW_ACTION_KEYWORDS: tuple[str, ...] = (
    "値下げ",
    "新価格",
    "価格改定",
    "新型",
    "Lite",
    "LL",
    "有機EL",
    "薄型",
    "Slim",
    "2000",
    "3000",
    "SP",
    "ミクロ",
    "60GB",
)

_LIFECYCLE_SCHEMA: dict[str, pl.DataType] = {
    "hw": pl.String,
    "full_name": pl.String,
    "maker_name": pl.String,
    "launch_date": pl.Date,
    "observed_weeks": pl.Int64,
    "is_mature": pl.Boolean,
    "w1_units": pl.Float64,
    "cum_26w": pl.Float64,
    "cum_52w": pl.Float64,
    "cum_horizon": pl.Float64,
    "total_units": pl.Float64,
    "future_mult_52w": pl.Float64,
    "future_mult_horizon": pl.Float64,
    "post_holiday_median": pl.Float64,
    "post_holiday_end_dw": pl.Int64,
    "floor_q20_52w": pl.Float64,
    "keep_rate_26w": pl.Float64,
    "keep_rate_52w": pl.Float64,
    "top4_share_52w": pl.Float64,
    "gini_52w": pl.Float64,
    "gini_horizon": pl.Float64,
    "sa_h2_h1_52w": pl.Float64,
    "yoy_same_season": pl.Float64,
    "tier_label": pl.String,
    "pred_human_units": pl.Float64,
    "pred_ai_units": pl.Float64,
    "ape_human": pl.Float64,
    "ape_ai": pl.Float64,
}

_DRAWDOWN_SUMMARY_SCHEMA: dict[str, pl.DataType] = {
    "hw": pl.String,
    "crossed_threshold": pl.Boolean,
    "trigger_date": pl.Date,
    "trigger_delta_week": pl.Int64,
    "peak_before_trigger": pl.Int64,
    "max_ma52w_after": pl.Int64,
    "max_after_date": pl.Date,
    "recovered_new_peak": pl.Boolean,
    "outcome_label": pl.String,
}

_SPIKE_EVENTS_SCHEMA: dict[str, pl.DataType] = {
    "hw": pl.String,
    "report_date": pl.Date,
    "delta_week": pl.Int64,
    "spike_units": pl.Int64,
    "pre_base_sa": pl.Float64,
    "spike_ratio": pl.Float64,
    "w23_retention_ratio": pl.Float64,
    "regime_lift_ratio": pl.Float64,
    "event_category": pl.String,
    "annotation": pl.String,
}


def _validate_sales_frame(
    df: pl.DataFrame,
    required: set[str],
    name: str = "df",
    *,
    allow_empty: bool = False,
) -> None:
    if not isinstance(df, pl.DataFrame):
        raise TypeError(f"{name} must be a polars.DataFrame")
    missing = sorted(required - set(df.columns))
    if missing:
        if "sa_units" in missing:
            raise ValueError(
                f"{name}に必要な列がありません: {', '.join(missing)}"
                "（add_seasonal_adjusted_units() で sa_units を付与してください）"
            )
        raise ValueError(f"{name}に必要な列がありません: {', '.join(missing)}")
    if not allow_empty and df.is_empty():
        raise ValueError(f"{name}に販売実績がありません")


def _validate_no_nulls_or_nans(
    df: pl.DataFrame,
    columns: Sequence[str],
    name: str = "df",
) -> None:
    for col in columns:
        if df[col].null_count() > 0:
            raise ValueError(f"{name}の列 {col} にnullが含まれています")
        if df.schema[col].is_float() and df[col].is_nan().any():
            raise ValueError(f"{name}の列 {col} にNaNが含まれています")


def _validate_int(
    value: int,
    name: str,
    *,
    min_value: int = 1,
    max_value: int | None = None,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name}は整数を指定してください")
    if value < min_value:
        raise ValueError(f"{name}は{min_value}以上の整数を指定してください")
    if max_value is not None and value > max_value:
        raise ValueError(f"{name}は{max_value}以下の整数を指定してください")
    return value


def _validate_number(
    value: int | float,
    name: str,
    *,
    min_value: float | None = None,
    exclusive_min: float | None = None,
    max_value: float | None = None,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name}は有限な数値を指定してください")
    val = float(value)
    if not math.isfinite(val):
        raise ValueError(f"{name}は有限な数値を指定してください")
    if min_value is not None and val < min_value:
        raise ValueError(f"{name}は{min_value}以上の数値を指定してください")
    if exclusive_min is not None and val <= exclusive_min:
        raise ValueError(f"{name}は{exclusive_min}より大きい数値を指定してください")
    if max_value is not None and val > max_value:
        raise ValueError(f"{name}は{max_value}以下の数値を指定してください")
    return val


def _validate_str_sequence(
    value: Sequence[str] | None,
    name: str,
) -> tuple[str, ...] | None:
    if value is None:
        return None
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise TypeError(f"{name}は文字列のSequenceまたはNoneを指定してください")
    items: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise TypeError(f"{name}の要素はすべてstrである必要があります")
        items.append(item)
    return tuple(items)


def _format_units_threshold(units: int) -> str:
    if units >= 10_000 and units % 10_000 == 0:
        return f"{units // 10_000}万台"
    return f"{units:,}台"


def _gini(values: Sequence[float]) -> float:
    x = sorted(float(v) for v in values)
    n = len(x)
    total = math.fsum(x)
    if n == 0 or total <= 0.0:
        return 0.0
    weighted = math.fsum((i + 1) * v for i, v in enumerate(x))
    return (2.0 * weighted / (n * total)) - (n + 1.0) / n


def _linear_quantile(values: Sequence[float], q: float) -> float | None:
    if not (0.0 <= q <= 1.0):
        raise ValueError("qは0.0以上1.0以下を指定してください")
    n = len(values)
    if n == 0:
        return None
    x = sorted(float(v) for v in values)
    pos = (n - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    frac = pos - lo
    return x[lo] + (x[hi] - x[lo]) * frac


def _ols_fit_qr(X: list[list[float]], y: list[float]) -> list[float] | None:
    """Householder QR分解による最小二乗解。ランク落ち・劣決定時は None を返す。"""
    m = len(X)
    if m == 0:
        return None
    p = len(X[0])
    if p == 0 or m < p:
        return None

    A = [[float(v) for v in row] for row in X]
    rhs = [float(v) for v in y]

    for j in range(p):
        col_norm = math.sqrt(math.fsum(A[i][j] * A[i][j] for i in range(m)))
        norm_tail = math.sqrt(math.fsum(A[i][j] * A[i][j] for i in range(j, m)))
        if norm_tail <= 1e-12 * max(1.0, col_norm):
            return None

        sign = 1.0 if A[j][j] >= 0.0 else -1.0
        alpha = -sign * norm_tail
        v = [A[j][j] - alpha] + [A[i][j] for i in range(j + 1, m)]
        v_norm_sq = math.fsum(val * val for val in v)
        if v_norm_sq == 0.0:
            return None

        for k in range(j, p):
            dot = math.fsum(v[i - j] * A[i][k] for i in range(j, m))
            scale = 2.0 * dot / v_norm_sq
            for i in range(j, m):
                A[i][k] -= scale * v[i - j]

        dot_y = math.fsum(v[i - j] * rhs[i] for i in range(j, m))
        scale_y = 2.0 * dot_y / v_norm_sq
        for i in range(j, m):
            rhs[i] -= scale_y * v[i - j]

        if abs(A[j][j]) <= 1e-12 * max(1.0, col_norm):
            return None

    beta = [0.0] * p
    for j in range(p - 1, -1, -1):
        s = rhs[j] - math.fsum(A[j][k] * beta[k] for k in range(j + 1, p))
        beta[j] = s / A[j][j]
    return beta


def add_seasonal_adjusted_units(
    df: pl.DataFrame,
    min_launch_offset_weeks: int = 4,
    min_weeks_per_year: int = 40,
    min_yearly_median: int | float = 1_000,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """週次販売データから年間週番号(yweek)別の経験的季節指数を推定し、季節調整済み週販を付与する。

    発売直後の祝儀期間（``delta_week < min_launch_offset_weeks``）を除外した通年稼働ハード年の
    中央値比から各 ``yweek`` の標準的な季節倍率（``yweek <= 52`` の平均1.0に正規化）を算出し、
    実売台数を割ることで発売月や年末商戦のタイミング差を除去した「季節調整済み実力週販 (``sa_units``)」を計算する。

    Args:
        df: ``load_hard_sales()`` 形式の週次販売DataFrame。
        min_launch_offset_weeks: 季節指数の推定から除外する発売直後の週数（0以上の整数）。
        min_weeks_per_year: 季節指数の母集団に含めるハード×年の最低収録週数（1以上の整数）。
        min_yearly_median: 極小規模期のノイズを除外する年間週販中央値の下限（0以上の数値）。

    Returns:
        ``(adjusted_df, seasonal_table)`` のタプル。
        - ``adjusted_df``: ``seasonal_index``, ``sa_units`` 列を追加した週次DataFrame（``["hw", "report_date"]`` 昇順）。
        - ``seasonal_table``: ``yweek`` 別の季節指数テーブル（``yweek``, ``n_obs``, ``seasonal_index``）。
    """
    _validate_sales_frame(
        df, {"hw", "year", "yweek", "delta_week", "units", "report_date"}
    )
    _validate_no_nulls_or_nans(
        df, ("hw", "year", "yweek", "delta_week", "units", "report_date")
    )
    min_launch_offset_weeks = _validate_int(
        min_launch_offset_weeks, "min_launch_offset_weeks", min_value=0
    )
    min_weeks_per_year = _validate_int(
        min_weeks_per_year, "min_weeks_per_year", min_value=1
    )
    min_median = _validate_number(
        min_yearly_median, "min_yearly_median", min_value=0.0
    )

    base_df = df.filter(pl.col("delta_week") >= min_launch_offset_weeks)
    hw_year_base = (
        base_df.group_by(["hw", "year"])
        .agg([
            pl.len().alias("n_weeks"),
            pl.col("units").median().alias("yearly_median_units"),
        ])
        .filter(
            (pl.col("n_weeks") >= min_weeks_per_year)
            & (pl.col("yearly_median_units") >= min_median)
            & (pl.col("yearly_median_units") > 0)
        )
    )

    if hw_year_base.is_empty():
        seasonal_table = pl.DataFrame(
            schema={
                "yweek": df.schema["yweek"],
                "n_obs": pl.UInt32,
                "seasonal_index": pl.Float64,
            }
        )
        adjusted_df = (
            df.with_columns([
                pl.lit(1.0, dtype=pl.Float64).alias("seasonal_index"),
                pl.col("units").cast(pl.Float64).alias("sa_units"),
            ])
            .sort(["hw", "report_date"])
        )
        return adjusted_df, seasonal_table

    raw_seasonal = (
        base_df.join(hw_year_base, on=["hw", "year"], how="inner")
        .with_columns(
            (pl.col("units") / pl.col("yearly_median_units")).alias("rel_units")
        )
        .group_by("yweek")
        .agg([
            pl.len().alias("n_obs"),
            pl.col("rel_units").median().alias("raw_idx"),
        ])
        .sort("yweek")
    )

    mean_raw = raw_seasonal.filter(pl.col("yweek") <= 52)["raw_idx"].mean()
    norm_factor = (
        float(mean_raw)
        if mean_raw is not None
        and math.isfinite(float(mean_raw))
        and float(mean_raw) > 0.0
        else 1.0
    )
    seasonal_table = raw_seasonal.select([
        pl.col("yweek"),
        pl.col("n_obs").cast(pl.UInt32),
        (pl.col("raw_idx") / norm_factor)
        .cast(pl.Float64)
        .alias("seasonal_index"),
    ])

    adjusted_df = (
        df.join(
            seasonal_table.select(["yweek", "seasonal_index"]),
            on="yweek",
            how="left",
        )
        .with_columns(
            pl.when(
                pl.col("seasonal_index").is_null()
                | (pl.col("seasonal_index") <= 0.0)
            )
            .then(pl.lit(1.0, dtype=pl.Float64))
            .otherwise(pl.col("seasonal_index"))
            .cast(pl.Float64)
            .alias("seasonal_index")
        )
        .with_columns(
            (pl.col("units") / pl.col("seasonal_index"))
            .cast(pl.Float64)
            .alias("sa_units")
        )
        .sort(["hw", "report_date"])
    )
    return adjusted_df, seasonal_table


def summarize_early_lifecycle_features(
    df_sa: pl.DataFrame,
    horizon_weeks: int = 80,
    steady_threshold_units: int = 15_000,
    winner_threshold_units: int = 7_500_000,
    exclude_in_progress_hw: Sequence[str] | None = None,
) -> pl.DataFrame:
    """発売後の初期〜中期観察窓から、長期普及を予測する統計特徴量とLOOCV予測値を算出する。

    単純な累計販売台数だけでなく、以下の多面的統計量をハードごとに集計する:
    - ``post_holiday_median``: 最初の年末商戦(12月)通過直後の閑散期8週間の週販中央値
    - ``floor_q20_52w``: 初動4週を除く1年目(``delta_week=4..51``)の週販下位20%分位点
    - ``keep_rate_52w``: 1年目に基準台数(``steady_threshold_units``)以上を維持した週の比率
    - ``gini_horizon`` / ``top4_share_52w``: 週次売上のジニ係数および上位4週集中度
    - ``yoy_same_season``: 初動4週を除外した2年目同季節比
    - ``pred_human_units`` / ``pred_ai_units``: 累計のみモデル vs 3変数モデルのLOOCV予測値

    Args:
        df_sa: ``add_seasonal_adjusted_units()`` 適用済みの週次DataFrame（``delta_week=0`` から収録されたハード）。
        horizon_weeks: 評価時点の経過週数（1以上の整数）。
        steady_threshold_units: 基礎体力維持率を測る週販閾値（0以上の数値）。
        winner_threshold_units: 主力成功ハード判定の生涯累計基準（1以上の整数）。
        exclude_in_progress_hw: 回帰学習・LOOCV母集団から除外し予測のみ行う現役初期ハードのSequence（例: ``["NS2"]``）。

    Returns:
        ハード別の初期統計特徴量・実績累計・伸び倍率・LOOCV予測値DataFrame（28列固定スキーマ）。
        成熟ハードが4機種未満のときは予測値・APE列に ``null`` を設定する。
    """
    _validate_sales_frame(
        df_sa,
        {
            "hw",
            "full_name",
            "maker_name",
            "launch_date",
            "delta_week",
            "month",
            "units",
            "sum_units",
            "sa_units",
        },
        name="df_sa",
    )
    _validate_no_nulls_or_nans(
        df_sa,
        ("hw", "launch_date", "delta_week", "month", "units", "sum_units", "sa_units"),
        name="df_sa",
    )
    horizon_weeks = _validate_int(horizon_weeks, "horizon_weeks", min_value=1)
    steady_threshold = _validate_number(
        steady_threshold_units, "steady_threshold_units", min_value=0.0
    )
    winner_threshold_units = _validate_int(
        winner_threshold_units, "winner_threshold_units", min_value=1
    )
    exclude_seq = _validate_str_sequence(
        exclude_in_progress_hw, "exclude_in_progress_hw"
    )
    exclude_set = set(exclude_seq or ())
    thresh_str = _format_units_threshold(winner_threshold_units)

    rows: list[dict[str, object]] = []
    for hw_id in df_sa["hw"].unique().to_list():
        sub = df_sa.filter(pl.col("hw") == hw_id).sort("delta_week")
        if sub.is_empty() or int(sub["delta_week"].min()) != 0:
            continue
        if sub.height < min(52, horizon_weeks):
            continue

        u = [float(v) for v in sub["units"].to_list()]
        sa = [float(v) for v in sub["sa_units"].to_list()]
        s = [float(v) for v in sub["sum_units"].to_list()]
        months = sub["month"].to_list()
        dws = sub["delta_week"].to_list()

        n_u = len(u)
        w_obs = min(horizon_weeks, n_u)
        u_obs = u[:w_obs]

        dec_indices = [idx for idx, m in enumerate(months) if m == 12]
        post_hol_med: float | None = None
        post_hol_dw: int | None = None
        if dec_indices:
            block = [dec_indices[0]]
            for idx in dec_indices[1:]:
                if idx - block[-1] <= 2:
                    block.append(idx)
                else:
                    break
            ph_start = block[-1] + 3
            ph_end = min(n_u, block[-1] + 11)
            if ph_end > ph_start:
                post_hol_med = float(statistics.median(u[ph_start:ph_end]))
                post_hol_dw = int(dws[ph_end - 1])

        if w_obs >= 64:
            y2_sum = math.fsum(u[56:w_obs])
            y1_sum = math.fsum(u[4 : w_obs - 52])
            yoy_same_season: float | None = (
                y2_sum / y1_sum if y1_sum > 0.0 else None
            )
        elif w_obs >= 52:
            med_h1 = float(statistics.median(sa[4:26]))
            yoy_same_season = (
                float(statistics.median(sa[26:52])) / med_h1
                if med_h1 > 0.0
                else None
            )
        else:
            mid = w_obs // 2
            if mid > 4:
                med_h1 = float(statistics.median(sa[4:mid]))
                yoy_same_season = (
                    float(statistics.median(sa[mid:w_obs])) / med_h1
                    if med_h1 > 0.0
                    else None
                )
            else:
                yoy_same_season = None

        cum_obs = s[w_obs - 1]
        total_units = s[-1]
        future_mult_horizon: float | None = (
            total_units / cum_obs if cum_obs > 0.0 else None
        )

        cum_26w: float | None = s[25] if n_u >= 26 else None
        keep_rate_26w: float | None = (
            sum(1 for v in u[:26] if v >= steady_threshold) / 26.0
            if n_u >= 26
            else None
        )

        if n_u >= 52:
            u_52 = u[:52]
            cum_52: float | None = s[51]
            future_mult_52w: float | None = (
                total_units / cum_52 if cum_52 > 0.0 else None
            )
            floor_q20_52w: float | None = _linear_quantile(u[4:52], 0.20)
            keep_rate_52w: float | None = (
                sum(1 for v in u_52 if v >= steady_threshold) / 52.0
            )
            sum_u52 = math.fsum(u_52)
            top4_share_52w: float | None = (
                math.fsum(sorted(u_52)[-4:]) / sum_u52
                if sum_u52 > 0.0
                else 0.0
            )
            gini_52w: float | None = _gini(u_52)
            med_sa_h1 = float(statistics.median(sa[4:26]))
            sa_h2_h1_52w: float | None = (
                float(statistics.median(sa[26:52])) / med_sa_h1
                if med_sa_h1 > 0.0
                else None
            )
        else:
            cum_52 = None
            future_mult_52w = None
            floor_q20_52w = None
            keep_rate_52w = None
            top4_share_52w = None
            gini_52w = None
            sa_h2_h1_52w = None

        rows.append({
            "hw": hw_id,
            "full_name": str(sub["full_name"][0]),
            "maker_name": str(sub["maker_name"][0]),
            "launch_date": sub["launch_date"][0],
            "observed_weeks": int(sub.height),
            "is_mature": hw_id not in exclude_set,
            "w1_units": u[0],
            "cum_26w": cum_26w,
            "cum_52w": cum_52,
            "cum_horizon": cum_obs,
            "total_units": total_units,
            "future_mult_52w": future_mult_52w,
            "future_mult_horizon": future_mult_horizon,
            "post_holiday_median": post_hol_med,
            "post_holiday_end_dw": post_hol_dw,
            "floor_q20_52w": floor_q20_52w,
            "keep_rate_26w": keep_rate_26w,
            "keep_rate_52w": keep_rate_52w,
            "top4_share_52w": top4_share_52w,
            "gini_52w": gini_52w,
            "gini_horizon": _gini(u_obs),
            "sa_h2_h1_52w": sa_h2_h1_52w,
            "yoy_same_season": yoy_same_season,
            "tier_label": (
                "検証対象（現役初期）"
                if hw_id in exclude_set
                else (
                    f"主力・勝ちハード（{thresh_str}以上）"
                    if total_units >= winner_threshold_units
                    else f"中堅・失速ハード（{thresh_str}未満）"
                )
            ),
            "pred_human_units": None,
            "pred_ai_units": None,
            "ape_human": None,
            "ape_ai": None,
        })

    res_df = pl.DataFrame(rows, schema=_LIFECYCLE_SCHEMA).sort(
        "total_units", descending=True
    )
    if res_df.is_empty():
        return res_df

    is_mat = res_df["is_mature"].to_list()
    mat_idx = [i for i, flag in enumerate(is_mat) if flag]
    non_mat_idx = [i for i, flag in enumerate(is_mat) if not flag]
    n_m = len(mat_idx)

    pred_hum: list[float | None] = [None] * res_df.height
    pred_ai: list[float | None] = [None] * res_df.height

    if n_m >= 4:
        totals = [float(v) for v in res_df["total_units"].to_list()]
        cums = [float(v) for v in res_df["cum_horizon"].to_list()]
        yoys = res_df["yoy_same_season"].to_list()
        ginis = [float(v) for v in res_df["gini_horizon"].to_list()]

        x_cum = [math.log10(max(v, 1.0)) for v in cums]
        x_yoy = [
            math.log10(max(float(v) if v is not None else 1.0, 1e-3))
            for v in yoys
        ]
        y_log_mat = [math.log10(max(totals[i], 1.0)) for i in mat_idx]

        X_hum_all = [[1.0, x_cum[i]] for i in range(res_df.height)]
        X_ai_all = [
            [1.0, x_cum[i], x_yoy[i], ginis[i]] for i in range(res_df.height)
        ]
        X_hum_mat = [X_hum_all[i] for i in mat_idx]
        X_ai_mat = [X_ai_all[i] for i in mat_idx]

        for k, row_i in enumerate(mat_idx):
            X_h_loo = [X_hum_mat[m] for m in range(n_m) if m != k]
            X_a_loo = [X_ai_mat[m] for m in range(n_m) if m != k]
            y_loo = [y_log_mat[m] for m in range(n_m) if m != k]

            b_h = _ols_fit_qr(X_h_loo, y_loo)
            if b_h is not None:
                pred_hum[row_i] = 10.0 ** math.fsum(
                    X_hum_all[row_i][j] * b_h[j] for j in range(2)
                )

            b_a = _ols_fit_qr(X_a_loo, y_loo)
            if b_a is not None:
                pred_ai[row_i] = 10.0 ** math.fsum(
                    X_ai_all[row_i][j] * b_a[j] for j in range(4)
                )

        if non_mat_idx:
            b_h_full = _ols_fit_qr(X_hum_mat, y_log_mat)
            b_a_full = _ols_fit_qr(X_ai_mat, y_log_mat)
            for row_i in non_mat_idx:
                if b_h_full is not None:
                    pred_hum[row_i] = 10.0 ** math.fsum(
                        X_hum_all[row_i][j] * b_h_full[j] for j in range(2)
                    )
                if b_a_full is not None:
                    pred_ai[row_i] = 10.0 ** math.fsum(
                        X_ai_all[row_i][j] * b_a_full[j] for j in range(4)
                    )

    totals_all = [float(v) for v in res_df["total_units"].to_list()]
    ape_hum: list[float | None] = [
        abs(p - t) / t if p is not None and t > 0.0 else None
        for p, t in zip(pred_hum, totals_all)
    ]
    ape_ai: list[float | None] = [
        abs(p - t) / t if p is not None and t > 0.0 else None
        for p, t in zip(pred_ai, totals_all)
    ]

    return res_df.with_columns([
        pl.Series("pred_human_units", pred_hum, dtype=pl.Float64),
        pl.Series("pred_ai_units", pred_ai, dtype=pl.Float64),
        pl.Series("ape_human", ape_hum, dtype=pl.Float64),
        pl.Series("ape_ai", ape_ai, dtype=pl.Float64),
    ])


def evaluate_ma52w_drawdown_turning_points(
    df: pl.DataFrame,
    min_delta_week: int = 56,
    drawdown_threshold: float = 0.25,
    recovery_margin: float = 0.02,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """初動一巡後の52週移動平均(``ma52w``)のピーク下落率を追跡し、不可逆減衰ラインを判定する。

    発売初月の祝儀スパイクが52週移動平均窓から抜けた ``min_delta_week`` 以降について、
    そこからの累積最高 ``ma52w`` に対する下落率(``ma52w_drawdown``)を計算し、指定閾値を初めて
    割り込んだ週とその後に最高値を再更新(V字回復)できたか否かを判定する。

    Args:
        df: ``load_hard_sales()`` 形式の週次販売DataFrame。
        min_delta_week: ピーク追跡を開始する経過週（0以上の整数）。
        drawdown_threshold: 不可逆減衰を判定するピークからの下落率閾値（``0.0 < drawdown_threshold <= 1.0``）。
        recovery_margin: 最高値再更新とみなす上回り幅（0.0以上の数値）。

    Returns:
        ``(valid_ts_df, summary_df)`` のタプル。
        - ``valid_ts_df``: 各週の ``running_peak_ma52w``, ``ma52w_drawdown`` を付与した時系列DataFrame。
        - ``summary_df``: ハード別の閾値到達日・ピーク値・その後の最大値・V字回復有無のサマリDataFrame。
    """
    _validate_sales_frame(df, {"hw", "report_date", "delta_week", "ma52w"})
    _validate_no_nulls_or_nans(df, ("hw", "report_date", "delta_week"))
    min_delta_week = _validate_int(
        min_delta_week, "min_delta_week", min_value=0
    )
    drawdown_threshold = _validate_number(
        drawdown_threshold,
        "drawdown_threshold",
        exclusive_min=0.0,
        max_value=1.0,
    )
    recovery_margin = _validate_number(
        recovery_margin, "recovery_margin", min_value=0.0
    )

    ma52w_valid = pl.col("ma52w").is_not_null()
    if df.schema["ma52w"].is_float():
        ma52w_valid = ma52w_valid & pl.col("ma52w").is_not_nan()

    valid = (
        df.filter((pl.col("delta_week") >= min_delta_week) & ma52w_valid)
        .sort(["hw", "delta_week"])
        .with_columns(
            pl.col("ma52w")
            .cum_max()
            .over("hw")
            .alias("running_peak_ma52w")
        )
        .with_columns(
            pl.when(pl.col("running_peak_ma52w") > 0)
            .then(1.0 - pl.col("ma52w") / pl.col("running_peak_ma52w"))
            .otherwise(0.0)
            .cast(pl.Float64)
            .alias("ma52w_drawdown")
        )
    )

    summaries: list[dict[str, object]] = []
    for hw_id in valid["hw"].unique().to_list():
        sub = valid.filter(pl.col("hw") == hw_id).sort("delta_week")
        if sub.height < 12:
            continue
        dd = [float(v) for v in sub["ma52w_drawdown"].to_list()]
        m52 = [float(v) for v in sub["ma52w"].to_list()]
        peaks = [float(v) for v in sub["running_peak_ma52w"].to_list()]
        rds = sub["report_date"].to_list()
        dws = sub["delta_week"].to_list()

        i0 = next(
            (idx for idx, val in enumerate(dd) if val >= drawdown_threshold),
            None,
        )
        if i0 is None:
            summaries.append({
                "hw": hw_id,
                "crossed_threshold": False,
                "trigger_date": None,
                "trigger_delta_week": None,
                "peak_before_trigger": int(round(peaks[-1])),
                "max_ma52w_after": int(round(m52[-1])),
                "max_after_date": rds[-1],
                "recovered_new_peak": False,
                "outcome_label": "未到達（ピーク圏維持）",
            })
        else:
            peak_before = peaks[i0]
            after_slice = m52[i0:]
            rel_max_i = max(
                range(len(after_slice)), key=lambda idx: after_slice[idx]
            )
            max_after = after_slice[rel_max_i]
            recovered = max_after > peak_before * (1.0 + recovery_margin)
            summaries.append({
                "hw": hw_id,
                "crossed_threshold": True,
                "trigger_date": rds[i0],
                "trigger_delta_week": int(dws[i0]),
                "peak_before_trigger": int(round(peak_before)),
                "max_ma52w_after": int(round(max_after)),
                "max_after_date": rds[i0 + rel_max_i],
                "recovered_new_peak": recovered,
                "outcome_label": (
                    "例外：V字回復（最高値更新）"
                    if recovered
                    else "法則通り：不可逆減衰（最高値更新なし）"
                ),
            })

    summary_df = pl.DataFrame(
        summaries, schema=_DRAWDOWN_SUMMARY_SCHEMA
    ).sort(
        ["crossed_threshold", "recovered_new_peak", "peak_before_trigger"],
        descending=[True, True, True],
    )
    return valid, summary_df


def detect_sales_spikes_and_regime_shifts(
    df_sa: pl.DataFrame,
    annotation_df: pl.DataFrame | None = None,
    spike_threshold: float = 2.0,
    pre_window: int = 8,
    post_window: int = 13,
    min_pre_baseline: float = 2_000.0,
    cooldown_weeks: int = 6,
    hw_action_keywords: Sequence[str] | None = None,
) -> pl.DataFrame:
    """季節調整済み週販の急騰イベントを検出し、2〜3週後残存率と3ヶ月後のベースライン構造シフトを定量化する。

    年末商戦などの予測可能な季節変動を除去した ``sa_units`` を用いることで、キラータイトル・値下げ・
    新型モデル投入などの外生的ショックを抽出し、一過性スパイクか平時ベースラインの恒常的切り上がり
    （レジームシフト）かを判定する。

    Args:
        df_sa: ``add_seasonal_adjusted_units()`` 適用済みの週次DataFrame。
        annotation_df: ``load_hard_annotation()`` 形式の注釈DataFrame（省略可）。
        spike_threshold: 直前ベースラインに対する季節調整済み週販の急騰倍率閾値（1.0より大きい数値）。
        pre_window: 直前ベースライン中央値を算出する週数（1以上の整数）。
        post_window: 構造シフトを評価する事後期間週数（``t+4`` から ``post_window`` 週間、1以上の整数）。
        min_pre_baseline: 極小値での倍率暴走を防ぐ直前ベースライン下限（0.0以上の数値）。
        cooldown_weeks: 同一ハードで連続検出を抑制する最小間隔週数（1以上の整数）。
        hw_action_keywords: 本体施策判定に用いるキーワード群。``None`` 時は ``DEFAULT_HW_ACTION_KEYWORDS`` を使用。

    Returns:
        各スパイク事象の当週倍率・2〜3週後残存倍率・事後3ヶ月ベース倍率・施策分類DataFrame。
    """
    _validate_sales_frame(
        df_sa,
        {"hw", "report_date", "delta_week", "units", "sa_units"},
        name="df_sa",
    )
    _validate_no_nulls_or_nans(
        df_sa,
        ("hw", "report_date", "delta_week", "units", "sa_units"),
        name="df_sa",
    )
    if annotation_df is not None:
        _validate_sales_frame(
            annotation_df,
            {"hw", "report_date", "level", "note"},
            name="annotation_df",
            allow_empty=True,
        )
    spike_threshold = _validate_number(
        spike_threshold, "spike_threshold", exclusive_min=1.0
    )
    pre_window = _validate_int(pre_window, "pre_window", min_value=1)
    post_window = _validate_int(post_window, "post_window", min_value=1)
    min_pre_baseline = _validate_number(
        min_pre_baseline, "min_pre_baseline", min_value=0.0
    )
    cooldown_weeks = _validate_int(cooldown_weeks, "cooldown_weeks", min_value=1)
    resolved_keywords = _validate_str_sequence(
        hw_action_keywords, "hw_action_keywords"
    )
    keywords = (
        DEFAULT_HW_ACTION_KEYWORDS
        if resolved_keywords is None
        else resolved_keywords
    )

    if annotation_df is not None and not annotation_df.is_empty():
        ann_map_df = (
            annotation_df.filter(pl.col("level") <= 3)
            .group_by(["hw", "report_date"])
            .agg(pl.col("note").cast(pl.String).str.join(" / ").alias("ann_note"))
        )
        work_df = df_sa.join(ann_map_df, on=["hw", "report_date"], how="left")
    else:
        work_df = df_sa.with_columns(
            pl.lit(None, dtype=pl.String).alias("ann_note")
        )

    events: list[dict[str, object]] = []
    for hw_id in work_df["hw"].unique().to_list():
        sub = work_df.filter(pl.col("hw") == hw_id).sort("report_date")
        sa = [float(v) for v in sub["sa_units"].to_list()]
        u = [float(v) for v in sub["units"].to_list()]
        dw = [int(v) for v in sub["delta_week"].to_list()]
        rds = sub["report_date"].to_list()
        notes = sub["ann_note"].to_list()

        last_idx = -cooldown_weeks
        end_limit = len(sa) - (4 + post_window)
        for i in range(pre_window, max(pre_window, end_limit)):
            if dw[i] < pre_window or (i - last_idx) < cooldown_weeks:
                continue
            pre_base = float(statistics.median(sa[i - pre_window : i]))
            if pre_base <= 0.0 or pre_base < min_pre_baseline:
                continue
            spike_ratio = sa[i] / pre_base
            if (
                spike_ratio >= spike_threshold
                and sa[i] >= sa[i - 1]
                and sa[i] >= sa[i + 1]
            ):
                last_idx = i
                w23_ratio = float(statistics.median(sa[i + 2 : i + 4])) / pre_base
                post_base = float(
                    statistics.median(sa[i + 4 : i + 4 + post_window])
                )
                regime_lift = post_base / pre_base

                near_notes = [
                    str(notes[j])
                    for j in (i - 1, i, i + 1)
                    if 0 <= j < len(notes) and notes[j] is not None
                ]
                note_text = " | ".join(near_notes)
                if "値上げ" in note_text:
                    cat = "値上げ前駆け込み"
                elif any(k in note_text for k in keywords):
                    cat = "本体施策（値下げ・新型普及機）"
                else:
                    cat = "ソフト発売・その他イベント"

                events.append({
                    "hw": hw_id,
                    "report_date": rds[i],
                    "delta_week": dw[i],
                    "spike_units": int(round(u[i])),
                    "pre_base_sa": pre_base,
                    "spike_ratio": spike_ratio,
                    "w23_retention_ratio": w23_ratio,
                    "regime_lift_ratio": regime_lift,
                    "event_category": cat,
                    "annotation": (
                        note_text if note_text else "（主要注釈なし・再出荷等）"
                    ),
                })

    return pl.DataFrame(events, schema=_SPIKE_EVENTS_SCHEMA).sort(
        "regime_lift_ratio", descending=True
    )


def summarize_annual_momentum_transitions(
    df_sa: pl.DataFrame,
    min_weeks: int = 48,
    min_annual_units: int = 50_000,
    gw_yday_cutoff: int = 130,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """ハード×暦年パネルから「GW終了時累計→年間売上倍率」および「秋/春の実力比→翌年YoY」を集計する。

    Args:
        df_sa: ``add_seasonal_adjusted_units()`` 適用済みの週次DataFrame。
        min_weeks: 通年稼働とみなす年間最低収録週数（1以上の整数）。
        min_annual_units: 分析対象とする年間販売台数の下限（0以上の数値）。
        gw_yday_cutoff: 年初からGW明けまでの年間通算日閾値（1〜366の整数）。

    Returns:
        ``(annual_df, transitions_df)`` のタプル。
        - ``annual_df``: 通年稼働ハード×年テーブル（GW累計・年間実績・GW倍率・秋/春季節調整比）。
        - ``transitions_df``: 翌年も通年稼働した連続年遷移テーブル（翌年年間売上・翌年YoY付き）。
    """
    _validate_sales_frame(
        df_sa,
        {
            "hw",
            "year",
            "month",
            "yday",
            "maker_name",
            "delta_week",
            "units",
            "sa_units",
        },
        name="df_sa",
    )
    _validate_no_nulls_or_nans(
        df_sa,
        (
            "hw",
            "year",
            "month",
            "yday",
            "maker_name",
            "delta_week",
            "units",
            "sa_units",
        ),
        name="df_sa",
    )
    min_weeks = _validate_int(min_weeks, "min_weeks", min_value=1)
    min_annual_units_val = _validate_number(
        min_annual_units, "min_annual_units", min_value=0.0
    )
    gw_yday_cutoff = _validate_int(
        gw_yday_cutoff, "gw_yday_cutoff", min_value=1, max_value=366
    )

    annual = (
        df_sa.group_by(["hw", "year", "maker_name"])
        .agg([
            pl.len().alias("n_weeks"),
            pl.col("delta_week").min().alias("min_dw"),
            pl.col("units").sum().alias("annual_units"),
            pl.col("units")
            .filter(pl.col("yday") <= gw_yday_cutoff)
            .sum()
            .alias("gw_cum_units"),
            pl.col("sa_units")
            .filter(pl.col("month").is_in([2, 3, 4]))
            .median()
            .alias("spring_sa_median"),
            pl.col("sa_units")
            .filter(pl.col("month").is_in([10, 11]))
            .median()
            .alias("autumn_sa_median"),
            pl.col("units")
            .filter(pl.col("month").is_in([11, 12]))
            .sum()
            .alias("nov_dec_units"),
        ])
        .filter(
            (pl.col("n_weeks") >= min_weeks)
            & (pl.col("annual_units") >= min_annual_units_val)
            & (pl.col("min_dw") >= 1)
            & (pl.col("gw_cum_units") > 0)
        )
        .with_columns([
            (pl.col("annual_units") / pl.col("gw_cum_units"))
            .cast(pl.Float64)
            .alias("gw_to_annual_mult"),
            pl.when(pl.col("spring_sa_median") > 0)
            .then(pl.col("autumn_sa_median") / pl.col("spring_sa_median"))
            .otherwise(pl.lit(None, dtype=pl.Float64))
            .cast(pl.Float64)
            .alias("autumn_spring_sa_ratio"),
            (pl.col("nov_dec_units") / pl.col("annual_units"))
            .cast(pl.Float64)
            .alias("nov_dec_share"),
        ])
        .sort(["hw", "year"])
    )

    next_year = annual.select([
        pl.col("hw"),
        (pl.col("year") - 1).alias("year"),
        pl.col("annual_units").alias("next_annual_units"),
    ])

    transitions = (
        annual.join(next_year, on=["hw", "year"], how="inner")
        .with_columns(
            (pl.col("next_annual_units") / pl.col("annual_units"))
            .cast(pl.Float64)
            .alias("next_year_yoy")
        )
        .with_columns(
            pl.when(pl.col("autumn_spring_sa_ratio").is_null())
            .then(pl.lit(None, dtype=pl.String))
            .when(pl.col("autumn_spring_sa_ratio") < 0.80)
            .then(pl.lit("警戒：秋の実力80%割れ（春比 < 0.80）"))
            .when(pl.col("autumn_spring_sa_ratio") < 1.00)
            .then(pl.lit("巡航：やや減速（0.80〜1.00）"))
            .otherwise(pl.lit("好調：秋に維持・加速（>= 1.00）"))
            .alias("momentum_regime")
        )
        .sort(["hw", "year"])
    )
    return annual, transitions
