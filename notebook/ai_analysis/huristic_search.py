# /// script
# requires-python = ">=3.11"
# [tool.marimo.display]
# theme = "system"
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="full")

with app.setup:
    # 標準ライブラリ
    from datetime import date, datetime
    from pathlib import Path
    import sys

    # サードパーティライブラリ
    import marimo as mo
    import altair as alt
    import numpy as np
    import polars as pl
    # import polars.selectors as cs

    import scipy as sp
    import statsmodels.api as sm
    import holidays as holidays
    import ruptures as rpt
    import vl_convert as vlc

    # プロジェクト内モジュール
    import gamedata as g
    from gamedata import catalog


@app.cell
def load_db():
    hard_sales_all_df: pl.DataFrame = g.load_hard_sales(True)
    annotation_all_df: pl.DataFrame = g.load_hard_annotation(no_cache=True)
    return annotation_all_df, hard_sales_all_df


@app.cell(hide_code=True)
def md_prologue():
    mo.md(r"""
    # ゲームハードウェア分析 notebook

    - このnotebookは日本国内のゲームハードウェア販売状況をデータから分析するものです｡
    - ハードウェアの販売データは hard_sales_all_df に格納されています。これは毎週の各ハードウェアの販売台数が格納されています｡
    - 注釈データは annotation_all_df に格納されています。これはゲーム関係のイベントと日付が格納されています｡売上の変化に影響を与える要因として利用してください｡
    - データ分析時には､出来るだけ import済みの gamedataライブラリを使用して下さい｡
    - gamedataライブラリで不足する場合は､新たな関数を実装して分析と可視化を行って下さい。
    - 新たな関数が将来の分析でも使える汎用性を持つと判断される場合には､出来るだけ汎用な形式で関数化を試み､その旨を報告して下さい｡
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## AIへの指示

    分析前に `from gamedata import catalog` を実行し、`catalog.overview()` を参照してください。
    販売データは `hard_sales_all_df`、注釈データは `annotation_all_df` にあります。
    `catalog.inspect_frame(hard_sales_all_df, dataset="hard_sales")` で実際の収録範囲を確認し、
    `catalog.search()` と `catalog.describe()` で分析に使う既存関数と列の意味を確認してください。
    """)


@app.function
def add_seasonal_adjusted_units(
    df: pl.DataFrame,
    min_launch_offset_weeks: int = 4,
    min_weeks_per_year: int = 40,
    min_yearly_median: int = 1_000,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """週次販売データから年間週番号(yweek)別の経験的季節指数を推定し、季節調整済み週販を付与する汎用関数。

    発売直後の祝儀期間（delta_week < min_launch_offset_weeks）を除外した通年稼働ハード年の
    中央値比から各yweekの標準的な季節倍率（平均1.0に正規化）を算出し、実売台数を割ることで
    発売月や年末商戦のタイミング差を除去した「季節調整済み実力週販 (sa_units)」を計算する。

    Args:
        df: load_hard_sales() 形式の週次販売DataFrame
        min_launch_offset_weeks: 季節指数の推定から除外する発売直後の週数（デフォルト4週）
        min_weeks_per_year: 季節指数の母集団に含めるハード×年の最低収録週数
        min_yearly_median: 極小規模期のノイズを除外する年間週販中央値の下限

    Returns:
        tuple[pl.DataFrame, pl.DataFrame]:
            - seasonal_index, sa_units カラムを追加した週次DataFrame
            - yweek別の季節指数テーブル (yweek, n_obs, seasonal_index)
    """
    hw_year_base = (
        df.filter(pl.col("delta_week") >= min_launch_offset_weeks)
        .group_by(["hw", "year"])
        .agg([
            pl.len().alias("n_weeks"),
            pl.col("units").median().alias("yearly_median_units"),
        ])
        .filter(
            (pl.col("n_weeks") >= min_weeks_per_year)
            & (pl.col("yearly_median_units") >= min_yearly_median)
        )
    )

    raw_seasonal = (
        df.filter(pl.col("delta_week") >= min_launch_offset_weeks)
        .join(hw_year_base, on=["hw", "year"], how="inner")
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

    norm_factor = float(
        raw_seasonal.filter(pl.col("yweek") <= 52)["raw_idx"].mean() or 1.0
    )
    seasonal_table = raw_seasonal.select([
        pl.col("yweek"),
        pl.col("n_obs"),
        (pl.col("raw_idx") / norm_factor).alias("seasonal_index"),
    ])

    adjusted_df = (
        df.join(
            seasonal_table.select(["yweek", "seasonal_index"]),
            on="yweek",
            how="left",
        )
        .with_columns(pl.col("seasonal_index").fill_null(1.0))
        .with_columns(
            (pl.col("units") / pl.col("seasonal_index")).alias("sa_units")
        )
        .sort(["hw", "report_date"])
    )
    return adjusted_df, seasonal_table


@app.function
def summarize_early_lifecycle_features(
    df_sa: pl.DataFrame,
    horizon_weeks: int = 80,
    steady_threshold_units: int = 15_000,
    winner_threshold_units: int = 7_500_000,
    exclude_in_progress_hw: list[str] | None = None,
) -> pl.DataFrame:
    """発売後の初期〜中期観察窓から、長期普及を予測する統計特徴量とLOOCV予測値を算出する汎用関数。

    単純な累計販売台数だけでなく、以下の多面的統計量をハードごとに集計する:
    - post_holiday_median: 最初の年末商戦(12月)通過直後の閑散期8週間(1月中旬〜3月初旬)の週販中央値
    - floor_q20_52w: 初動4週を除く1年目(delta_week=4..51)の週販下位20%分位点（平時の底値）
    - keep_rate_52w: 1年目に基準台数(steady_threshold_units)以上を維持した週の比率
    - gini_horizon / top4_share_52w: 週次売上のジニ係数および上位4週集中度（瞬間風速偏重度）
    - yoy_same_season: 初動4週を除外した2年目同季節比 (delta_week=56..horizon-1 vs 4..horizon-53)
    - loocv_human_pred / loocv_ai_pred: 累計のみモデル vs AI3変数モデル(累計・同季節YoY・ジニ係数)の1機種抜き交差検証予測値

    Args:
        df_sa: add_seasonal_adjusted_units() 適用済みの週次DataFrame（delta_week=0から収録されたハード）
        horizon_weeks: 評価時点の経過週数（デフォルト80週＝約1.5年、NS2の現時点に整合）
        steady_threshold_units: 基礎体力維持率を測る週販閾値（デフォルト15,000台）
        winner_threshold_units: 主力成功ハード判定の生涯累計基準（デフォルト750万台）
        exclude_in_progress_hw: 回帰学習・LOOCV母集団から除外し予測のみ行う現役初期ハード（例: ["NS2"]）

    Returns:
        pl.DataFrame: ハード別の初期統計特徴量・実績累計・伸び倍率・LOOCV予測値DataFrame
    """
    exclude_set = set(exclude_in_progress_hw or [])

    def _gini(arr: np.ndarray) -> float:
        x = np.sort(np.asarray(arr, dtype=float))
        n = len(x)
        total = x.sum()
        if n == 0 or total <= 0:
            return 0.0
        idx = np.arange(1, n + 1)
        return float((2.0 * np.sum(idx * x) / (n * total)) - (n + 1.0) / n)

    rows: list[dict[str, object]] = []
    for hw_id in df_sa["hw"].unique().to_list():
        sub = df_sa.filter(pl.col("hw") == hw_id).sort("delta_week")
        if sub.is_empty() or int(sub["delta_week"].min()) != 0:
            continue
        if sub.height < min(52, horizon_weeks):
            continue

        u = sub["units"].to_numpy().astype(float)
        sa = sub["sa_units"].to_numpy().astype(float)
        s = sub["sum_units"].to_numpy().astype(float)
        months = sub["month"].to_numpy()

        w_obs = min(horizon_weeks, len(u))
        u_52 = u[:52]
        u_obs = u[:w_obs]

        # 最初の年末商戦(12月ブロック)終了後、正月明け閑散期8週間(dec_end+3 .. dec_end+10)の中央値
        dec_indices = np.where(months == 12)[0]
        post_hol_med = float("nan")
        post_hol_dw = -1
        if len(dec_indices) > 0:
            block = [int(dec_indices[0])]
            for idx in dec_indices[1:]:
                if int(idx) - block[-1] <= 2:
                    block.append(int(idx))
                else:
                    break
            ph_start = block[-1] + 3
            ph_end = min(len(u), block[-1] + 11)
            if ph_end > ph_start:
                post_hol_med = float(np.median(u[ph_start:ph_end]))
                post_hol_dw = int(sub["delta_week"][ph_end - 1])

        # 初動除外・同季節前年比 (delta_week 56..w_obs-1 vs 4..w_obs-53)
        if w_obs >= 64:
            y2_slice = u[56:w_obs]
            y1_slice = u[4 : w_obs - 52]
            yoy_same_season = (
                float(y2_slice.sum() / y1_slice.sum())
                if y1_slice.sum() > 0
                else float("nan")
            )
        else:
            yoy_same_season = float(np.median(sa[26:52]) / np.median(sa[4:26]))

        cum_52 = float(s[51])
        cum_obs = float(s[w_obs - 1])
        total_units = float(s[-1])

        rows.append({
            "hw": hw_id,
            "full_name": str(sub["full_name"][0]),
            "maker_name": str(sub["maker_name"][0]),
            "launch_date": sub["launch_date"][0],
            "observed_weeks": int(sub.height),
            "is_mature": hw_id not in exclude_set,
            "w1_units": float(u[0]),
            "cum_26w": float(s[25]),
            "cum_52w": cum_52,
            "cum_horizon": cum_obs,
            "total_units": total_units,
            "future_mult_52w": total_units / cum_52,
            "future_mult_horizon": total_units / cum_obs,
            "post_holiday_median": post_hol_med,
            "post_holiday_end_dw": post_hol_dw,
            "floor_q20_52w": float(np.percentile(u[4:52], 20)),
            "keep_rate_26w": float(np.mean(u[:26] >= steady_threshold_units)),
            "keep_rate_52w": float(np.mean(u_52 >= steady_threshold_units)),
            "top4_share_52w": float(np.sort(u_52)[-4:].sum() / u_52.sum()),
            "gini_52w": _gini(u_52),
            "gini_horizon": _gini(u_obs),
            "sa_h2_h1_52w": float(np.median(sa[26:52]) / np.median(sa[4:26])),
            "yoy_same_season": yoy_same_season,
            "tier_label": (
                "検証対象（現役初期）"
                if hw_id in exclude_set
                else (
                    f"主力・勝ちハード（{winner_threshold_units // 10_000}万台以上）"
                    if total_units >= winner_threshold_units
                    else "中堅・失速ハード（600万台未満）"
                )
            ),
        })

    res_df = pl.DataFrame(rows).sort("total_units", descending=True)

    # 成熟ハード群でLOOCV予測（人間モデル: log10(cum_horizon) のみ vs AIモデル: log10(cum_horizon) + log10(yoy) + gini）
    is_mat = res_df["is_mature"].to_numpy()
    mat_idx = np.where(is_mat)[0]
    y_log = np.log10(res_df["total_units"].to_numpy()[mat_idx])

    x_cum = np.log10(np.maximum(res_df["cum_horizon"].to_numpy(), 1.0))
    x_yoy = np.log10(np.maximum(res_df["yoy_same_season"].to_numpy(), 1e-3))
    x_gini = res_df["gini_horizon"].to_numpy()

    X_hum_all = np.column_stack([np.ones(res_df.height), x_cum])
    X_ai_all = np.column_stack([np.ones(res_df.height), x_cum, x_yoy, x_gini])

    X_hum_mat = X_hum_all[mat_idx]
    X_ai_mat = X_ai_all[mat_idx]

    pred_hum = np.zeros(res_df.height)
    pred_ai = np.zeros(res_df.height)

    n_m = len(mat_idx)
    for k, row_i in enumerate(mat_idx):
        mask = np.ones(n_m, dtype=bool)
        mask[k] = False
        b_h, _, _, _ = np.linalg.lstsq(X_hum_mat[mask], y_log[mask], rcond=None)
        b_a, _, _, _ = np.linalg.lstsq(X_ai_mat[mask], y_log[mask], rcond=None)
        pred_hum[row_i] = 10.0 ** float(X_hum_all[row_i] @ b_h)
        pred_ai[row_i] = 10.0 ** float(X_ai_all[row_i] @ b_a)

    # 現役初期ハード(NS2等)には成熟全機種で学習したモデルを適用
    b_h_full, _, _, _ = np.linalg.lstsq(X_hum_mat, y_log, rcond=None)
    b_a_full, _, _, _ = np.linalg.lstsq(X_ai_mat, y_log, rcond=None)
    for row_i in np.where(~is_mat)[0]:
        pred_hum[row_i] = 10.0 ** float(X_hum_all[row_i] @ b_h_full)
        pred_ai[row_i] = 10.0 ** float(X_ai_all[row_i] @ b_a_full)

    return res_df.with_columns([
        pl.Series("pred_human_units", pred_hum),
        pl.Series("pred_ai_units", pred_ai),
        (
            (pl.Series(pred_hum) - pl.col("total_units")).abs()
            / pl.col("total_units")
        ).alias("ape_human"),
        (
            (pl.Series(pred_ai) - pl.col("total_units")).abs()
            / pl.col("total_units")
        ).alias("ape_ai"),
    ])


@app.function
def evaluate_ma52w_drawdown_turning_points(
    df: pl.DataFrame,
    min_delta_week: int = 56,
    drawdown_threshold: float = 0.25,
    recovery_margin: float = 0.02,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """初動一巡後の52週移動平均(ma52w)のピーク下落率を追跡し、不可逆減衰ライン(Point of No Return)を判定する汎用関数。

    発売初月(delta_week=0..3)の祝儀スパイクが52週移動平均窓から抜けた min_delta_week 以降について、
    そこからの累積最高 ma52w に対する下落率(drawdown)を計算し、指定閾値を初めて割り込んだ週と
    その後に最高値を再更新(V字回復)できたか否かを判定する。

    Args:
        df: load_hard_sales() 形式の週次販売DataFrame
        min_delta_week: ピーク追跡を開始する経過週（デフォルト56週＝初動4週が52週窓から抜けた直後）
        drawdown_threshold: 不可逆減衰を判定するピークからの下落率閾値（デフォルト0.25＝-25%）
        recovery_margin: 最高値再更新とみなす上回り幅（デフォルト0.02＝+2%超）

    Returns:
        tuple[pl.DataFrame, pl.DataFrame]:
            - 各週の running_peak_ma52w, ma52w_drawdown カラムを付与した時系列DataFrame
            - ハード別の閾値到達日・ピーク値・その後の最大値・V字回復有無のサマリDataFrame
    """
    valid = (
        df.filter(
            (pl.col("delta_week") >= min_delta_week)
            & pl.col("ma52w").is_not_null()
        )
        .sort(["hw", "delta_week"])
        .with_columns(
            pl.col("ma52w")
            .cum_max()
            .over("hw")
            .alias("running_peak_ma52w")
        )
        .with_columns(
            (1.0 - pl.col("ma52w") / pl.col("running_peak_ma52w")).alias(
                "ma52w_drawdown"
            )
        )
    )

    summaries: list[dict[str, object]] = []
    for hw_id in valid["hw"].unique().to_list():
        sub = valid.filter(pl.col("hw") == hw_id).sort("delta_week")
        if sub.height < 12:
            continue
        dd = sub["ma52w_drawdown"].to_numpy()
        m52 = sub["ma52w"].to_numpy().astype(float)
        peaks = sub["running_peak_ma52w"].to_numpy().astype(float)
        rds = sub["report_date"].to_list()
        dws = sub["delta_week"].to_list()

        crossed_idx = np.where(dd >= drawdown_threshold)[0]
        if len(crossed_idx) == 0:
            summaries.append({
                "hw": hw_id,
                "crossed_threshold": False,
                "trigger_date": None,
                "trigger_delta_week": None,
                "peak_before_trigger": int(peaks[-1]),
                "max_ma52w_after": int(m52[-1]),
                "max_after_date": rds[-1],
                "recovered_new_peak": False,
                "outcome_label": "未到達（ピーク圏維持）",
            })
        else:
            i0 = int(crossed_idx[0])
            peak_before = float(peaks[i0])
            after_slice = m52[i0:]
            rel_max_i = int(np.argmax(after_slice))
            max_after = float(after_slice[rel_max_i])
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

    return valid, pl.DataFrame(summaries).sort(
        ["crossed_threshold", "recovered_new_peak", "peak_before_trigger"],
        descending=[True, True, True],
    )


@app.function
def detect_sales_spikes_and_regime_shifts(
    df_sa: pl.DataFrame,
    annotation_df: pl.DataFrame | None = None,
    spike_threshold: float = 2.0,
    pre_window: int = 8,
    post_window: int = 13,
    min_pre_baseline: float = 2_000.0,
    cooldown_weeks: int = 6,
) -> pl.DataFrame:
    """季節調整済み週販の急騰イベントを検出し、2〜3週後残存率と3ヶ月後のベースライン構造シフトを定量化する汎用関数。

    年末商戦などの予測可能な季節変動を除去した sa_units を用いることで、キラータイトル・値下げ・
    新型モデル投入などの外生的ショックを抽出し、一過性の花火で終わるか平時ベースライン自体が
    恒常的に切り上がるか（レジームシフト）を判定する。

    Args:
        df_sa: add_seasonal_adjusted_units() 適用済みの週次DataFrame
        annotation_df: load_hard_annotation() 形式の注釈DataFrame（省略可）
        spike_threshold: 直前ベースラインに対する季節調整済み週販の急騰倍率閾値（デフォルト2.0倍）
        pre_window: 直前ベースライン中央値を算出する週数（デフォルト8週）
        post_window: 構造シフトを評価する事後期間週数（t+4 から post_window 週間、デフォルト13週＝約3ヶ月）
        min_pre_baseline: 極小値での倍率暴走を防ぐ直前ベースライン下限（デフォルト2,000台）
        cooldown_weeks: 同一ハードで連続検出を抑制する最小間隔週数

    Returns:
        pl.DataFrame: 各スパイク事象の当週倍率・2〜3週後残存倍率・事後3ヶ月ベース倍率・施策分類DataFrame
    """
    if annotation_df is not None:
        ann_map_df = (
            annotation_df.filter(pl.col("level") <= 3)
            .group_by(["hw", "report_date"])
            .agg(pl.col("note").str.join(" / ").alias("ann_note"))
        )
        work_df = df_sa.join(ann_map_df, on=["hw", "report_date"], how="left")
    else:
        work_df = df_sa.with_columns(pl.lit(None, dtype=pl.String).alias("ann_note"))

    hw_keywords = (
        "値下げ", "新価格", "価格改定", "新型", "Lite", "LL",
        "有機EL", "薄型", "Slim", "2000", "3000", "SP", "ミクロ", "60GB",
    )

    events: list[dict[str, object]] = []
    for hw_id in work_df["hw"].unique().to_list():
        sub = work_df.filter(pl.col("hw") == hw_id).sort("report_date")
        sa = sub["sa_units"].to_numpy().astype(float)
        u = sub["units"].to_numpy().astype(float)
        dw = sub["delta_week"].to_numpy()
        rds = sub["report_date"].to_list()
        notes = sub["ann_note"].to_list()

        last_idx = -cooldown_weeks
        end_limit = len(sa) - (4 + post_window)
        for i in range(pre_window, max(pre_window, end_limit)):
            if int(dw[i]) < pre_window or (i - last_idx) < cooldown_weeks:
                continue
            pre_base = float(np.median(sa[i - pre_window : i]))
            if pre_base < min_pre_baseline:
                continue
            spike_ratio = float(sa[i] / pre_base)
            if spike_ratio >= spike_threshold and sa[i] >= sa[i - 1] and sa[i] >= sa[i + 1]:
                last_idx = i
                w23_ratio = float(np.median(sa[i + 2 : i + 4]) / pre_base)
                post_base = float(np.median(sa[i + 4 : i + 4 + post_window]))
                regime_lift = post_base / pre_base

                near_notes = [
                    str(notes[j])
                    for j in (i - 1, i, i + 1)
                    if 0 <= j < len(notes) and notes[j] is not None
                ]
                note_text = " | ".join(near_notes)
                if "値上げ" in note_text:
                    cat = "値上げ前駆け込み"
                elif any(k in note_text for k in hw_keywords):
                    cat = "本体施策（値下げ・新型普及機）"
                else:
                    cat = "ソフト発売・その他イベント"

                events.append({
                    "hw": hw_id,
                    "report_date": rds[i],
                    "delta_week": int(dw[i]),
                    "spike_units": int(round(u[i])),
                    "pre_base_sa": pre_base,
                    "spike_ratio": spike_ratio,
                    "w23_retention_ratio": w23_ratio,
                    "regime_lift_ratio": regime_lift,
                    "event_category": cat,
                    "annotation": note_text if note_text else "（主要注釈なし・再出荷等）",
                })

    return pl.DataFrame(events).sort("regime_lift_ratio", descending=True)


@app.function
def summarize_annual_momentum_transitions(
    df_sa: pl.DataFrame,
    min_weeks: int = 48,
    min_annual_units: int = 50_000,
    gw_yday_cutoff: int = 130,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """ハード×暦年パネルから「GW終了時累計→年間売上倍率」および「秋/春の実力比→翌年YoY」を集計する汎用関数。

    Args:
        df_sa: add_seasonal_adjusted_units() 適用済みの週次DataFrame
        min_weeks: 通年稼働とみなす年間最低収録週数（デフォルト48週）
        min_annual_units: 分析対象とする年間販売台数の下限（デフォルト50,000台）
        gw_yday_cutoff: 年初からGW明けまでの年間通算日閾値（デフォルト130日＝5月10日前後）

    Returns:
        tuple[pl.DataFrame, pl.DataFrame]:
            - 通年稼働ハード×年テーブル（GW累計・年間実績・GW倍率・秋/春季節調整比）
            - 翌年も通年稼働した連続年遷移テーブル（翌年年間売上・翌年YoY付き）
    """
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
            & (pl.col("annual_units") >= min_annual_units)
            & (pl.col("min_dw") >= 1)
            & (pl.col("gw_cum_units") > 0)
        )
        .with_columns([
            (pl.col("annual_units") / pl.col("gw_cum_units")).alias(
                "gw_to_annual_mult"
            ),
            (pl.col("autumn_sa_median") / pl.col("spring_sa_median")).alias(
                "autumn_spring_sa_ratio"
            ),
            (pl.col("nov_dec_units") / pl.col("annual_units")).alias(
                "nov_dec_share"
            ),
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
            (pl.col("next_annual_units") / pl.col("annual_units")).alias(
                "next_year_yoy"
            )
        )
        .with_columns(
            pl.when(pl.col("autumn_spring_sa_ratio") < 0.80)
            .then(pl.lit("警戒：秋の実力80%割れ（春比 < 0.80）"))
            .when(pl.col("autumn_spring_sa_ratio") < 1.00)
            .then(pl.lit("巡航：やや減速（0.80〜1.00）"))
            .otherwise(pl.lit("好調：秋に維持・加速（>= 1.00）"))
            .alias("momentum_regime")
        )
        .sort(["hw", "year"])
    )
    return annual, transitions


@app.cell
def _(annotation_all_df: pl.DataFrame, hard_sales_all_df: pl.DataFrame):
    # 2000年以降の週販データを gamedata.date_filter で抽出し、各汎用分析関数を適用
    sales_2000_df = g.date_filter(hard_sales_all_df, begin=date(2000, 1, 1))
    sales_2000_sa_df, seasonal_index_df = add_seasonal_adjusted_units(sales_2000_df)

    # 発売週(delta_week=0)から完全収録されている2000年以降発売の18ハード（成熟17機種 + 現役NS2）
    cohort_2000_sa_df = sales_2000_sa_df.filter(
        pl.col("launch_date") >= date(2000, 1, 1)
    )

    lifecycle_80w_df = summarize_early_lifecycle_features(
        cohort_2000_sa_df,
        horizon_weeks=80,
        exclude_in_progress_hw=["NS2"],
    )

    drawdown_ts_df, drawdown_25_df = evaluate_ma52w_drawdown_turning_points(
        cohort_2000_sa_df,
        min_delta_week=56,
        drawdown_threshold=0.25,
    )
    _, drawdown_30_df = evaluate_ma52w_drawdown_turning_points(
        cohort_2000_sa_df,
        min_delta_week=56,
        drawdown_threshold=0.30,
    )

    spike_events_df = detect_sales_spikes_and_regime_shifts(
        sales_2000_sa_df,
        annotation_df=annotation_all_df,
    )

    annual_panel_df, annual_transitions_df = summarize_annual_momentum_transitions(
        sales_2000_sa_df
    )
    return (
        annual_panel_df,
        annual_transitions_df,
        cohort_2000_sa_df,
        drawdown_25_df,
        drawdown_ts_df,
        lifecycle_80w_df,
        sales_2000_df,
        spike_events_df,
    )


@app.cell(hide_code=True)
def _(annual_panel_df, sales_2000_df, spike_events_df):
    mo.md(f"""
    ## 2000年以降の週販データから発見された「5つのデータ駆動型経験則」

    `gamedata` 収録の2000年以降の全週次データ（**{sales_2000_df.height:,}週販レコード**・稼働25ハード、うち発売週から完全収録された2000年以降発売 **18ハード＝成熟17機種＋現役 `NS2`**、通年稼働 **{annual_panel_df.height}ハード×年**、外生的急騰 **{spike_events_df.height}事象**）を対象に、分布形状・分位点・季節調整残差・同季節前年比・ドローダウン統計を網羅探索した結果、人間の直感（「最初のXX週でXX万台売れたら勝ち」）よりも遥かに高い精度で先々の展開を予測する **5つの経験則** が見いだされました。

    | # | 経験則の名称 | 観測タイミングと統計指標 | 判定ルール・予測式 | 検証精度（母集団・例外） | 本質的メカニズム |
    | :--- | :--- | :--- | :--- | :--- | :--- |
    | **①** | **年明け閑散期の底値則**<br>（主力ハード完全判別） | 最初の年末商戦通過直後<br>**1月中旬〜3月初旬（8週間）の週販中央値** | **週販中央値 ≧ 1.6万台** なら生涯累計約800万台以上の主力ハード（未満なら600万台未満） | **17/17機種（100%・AUC=1.000）**<br>※1年目累計単独は最高82.4%止まり | 初動や年末は予約・贈答で膨らむが、何もない1〜2月の閑散期に毎週1.6万台売れるハードだけが自走的な平時需要を持つ |
    | **②** | **ジニ係数 × 2年目同季節比のロングテール倍率則** | 発売80週（約1.5年）時点の<br>**週次売上ジニ係数** と **初動除外・同季節YoY** | **低ジニ係数（平時分散）× 高YoY** ほど80週以降の伸び倍率が拡大（3変数対数回帰） | **LOOCV $R^2=0.914$**<br>中央誤差率 **37.3% → 22.9%** へ改善<br>（例外: 3年目急減速の`Wii`・長期加速の`NSW`） | 特定週だけ跳ねる「瞬間風速型（高ジニ）」は2〜3倍で頭打ちになり、平時に売れる「低ジニ型」は6〜9倍へ伸びる |
    | **③** | **不可逆減衰ライン**<br>（Point of No Return） | 初動一巡後（56週目以降）の<br>**52週移動平均（`ma52w`）ピーク下落率** | ピークから **-25%下落で黄信号**、**-30%下落で赤信号**（二度と最高値を更新しない） | -25%：**16/18機種（88.9%）不回復**<br>-30%：**16/17機種（94.1%）不回復**<br>（例外: `PS3 Slim`大幅値下げ、`XB360`価格改定） | 1年平均ペースが3割落ちると市場の関心が不可逆的に離れ、通常のソフト投入ではトレンドを覆せない |
    | **④** | **イベント急騰の「2〜3週後残存率1.35倍」則** | 季節調整週販が2倍以上に跳ねた週の<br>**2〜3週後残存倍率** と **施策種別** | 当週の高さではなく **2〜3週後に直前比1.35倍以上** 残ればその後3ヶ月の平時水準が向上 | 当週倍率との相関 $\rho=0.178$（無力）に対し<br>**2〜3週後残存率 $\rho=0.490$ ($p<10^{{-10}}$)**<br>本体施策 **+73%** vs ソフト単発 **+9%** | 大型ソフト単発の8倍スパイクも大半は1〜2週で元の木阿弥。価格改定・普及型新モデルだけが平時ベースを切り上げる |
    | **⑤** | **GW終了時2.37倍則 ＆ 秋の実力80%割れ翌年半減則** | 通年稼働年の **GW迄（通算130日）累計** と<br>**秋（10-11月）/春（2-4月）季節調整比** | ① 年間売上 ≒ **GW累計 × 2.37倍**<br>② **秋の実力が春の80%未満** なら翌年急落 | ① 相関 $r=0.972$（127ハード年）<br>② **28/29件（96.6%）が翌年前年割れ**、**93.1%が10%以上減速（中央値 翌年53%へ半減）** | 年末商戦に入る前の「秋」の時点で春より実力ペースが2割落ちているハードは、年末の季節需要で一時的に隠れても翌年崩壊する |
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---
    ## 経験則①：「初動累計の罠」を破る『年明け閑散期 1.6万台ラインの法則』

    人間が経験則を作るとき、最も注目しがちなのは「初週売上」や「1年目累計販売台数」です。しかし2000年以降の成熟17機種を検証すると、**初週・13週・26週・52週（1年）のいずれの累計台数を使っても、主力ハード（生涯750万台以上、10機種）と中堅・失速ハード（600万台未満、7機種）の判別正解率は最大 `82.4%`（14/17機種）が限界**です。

    理由は明確で、**「1年目累計 100万〜155万台の混迷ゾーン」** において、結果的に失速した `GC`（155万→最終401万）・`WiiU`（120万→316万）・`Vita`（103万→582万）の方が、品薄やスロースタートから大成した `PS3`（127万→1,008万）・`PS5`（117万→796万+）・`PS4`（101万→949万）と**同等以上の初年度累計を出している（ゾーン内で逆相関している）**ためです。

    これに対しAIの探索で浮かび上がった最強の初期指標は、**「ピークではなく閑散期の底値（フロア）」** でした。
    - **主法則（年明け閑散期の底値則）**: 発売後最初に迎える年末商戦（12月）が明けた直後、**1月中旬〜3月初旬（8週間）の週販中央値が `1.6万台/週` 以上** であれば **10/10機種すべてが生涯約800万台以上の主力ハード** に成長し、**`1.5万台/週` 未満** であれば **7/7機種すべてが600万台未満** で終了しています（**17/17機種完全分離、ROC-AUC = 1.000**）。
    - **補助法則（カレンダー非依存の底値則）**: 初動4週を除いた1年目の **下位20%分位点（底値 `floor_q20_52w`）≧ 1.1万台/週**、または **週1.5万台キープ率 `keep_rate_52w` ≧ 58%（年間30週以上）** でも **16/17機種（94.1%、AUC = 0.971〜0.979）** を判別できます（唯一の例外は2年目に本格離陸したスロースターター `PS4`）。
    """)


@app.cell(hide_code=True)
def _(lifecycle_80w_df):
    # 経験則①の可視化：左＝1年目累計（人間の視点：混迷ゾーンで逆転）、右＝最初の年明け閑散期8週中央値（AIの視点：完全分離）
    _plot_df = lifecycle_80w_df.with_columns([
        (pl.col("cum_52w") / 10_000).alias("cum_52w_man"),
        (pl.col("total_units") / 10_000).alias("total_man"),
        (pl.col("post_holiday_median") / 10_000).alias("post_hol_man"),
        (pl.col("floor_q20_52w") / 10_000).alias("q20_man"),
    ])

    _tier_domain = [
        "主力・勝ちハード（750万台以上）",
        "中堅・失速ハード（600万台未満）",
        "検証対象（現役初期）",
    ]
    _tier_colors = ["#1f77b4", "#d62728", "#ff7f0e"]

    _zone_df = pl.DataFrame([{"x1": 95.0, "x2": 160.0, "y1": 250.0, "y2": 1200.0}])
    _zone_rect = (
        alt.Chart(_zone_df)
        .mark_rect(opacity=0.12, color="#7f7f7f")
        .encode(
            x="x1:Q",
            x2="x2:Q",
            y="y1:Q",
            y2="y2:Q",
        )
    )

    _win_hline = (
        alt.Chart(pl.DataFrame([{"y": 750.0}]))
        .mark_rule(strokeDash=[5, 4], color="#555555")
        .encode(y="y:Q")
    )

    _left_pts = (
        alt.Chart(_plot_df)
        .mark_circle(size=110, opacity=0.9)
        .encode(
            x=alt.X(
                "cum_52w_man:Q",
                scale=alt.Scale(type="log", domain=[4, 800]),
                axis=alt.Axis(labelAngle=0),
                title="1年目（52週）累計販売台数［万台・対数］",
            ),
            y=alt.Y(
                "total_man:Q",
                scale=alt.Scale(type="log", domain=[8, 5000]),
                title="生涯累計販売台数［万台・対数］",
            ),
            color=alt.Color(
                "tier_label:N",
                scale=alt.Scale(domain=_tier_domain, range=_tier_colors),
                title="分類",
            ),
            tooltip=[
                alt.Tooltip("hw:N", title="ハード"),
                alt.Tooltip("full_name:N", title="正式名称"),
                alt.Tooltip("cum_52w_man:Q", title="1年目累計(万台)", format=",.1f"),
                alt.Tooltip("total_man:Q", title="現在迄の累計(万台)", format=",.1f"),
                alt.Tooltip("keep_rate_52w:Q", title="1年目週1.5万台維持率", format=".1%"),
            ],
        )
    )
    _left_txt = _left_pts.mark_text(align="left", dx=7, dy=-3, fontSize=10).encode(
        text="hw:N"
    )
    _left_chart = (
        (_zone_rect + _win_hline + _left_pts + _left_txt)
        .properties(
            width=370,
            height=350,
            title="従来視点：1年目累計（灰枠100〜155万台で勝敗が混在）",
        )
    )

    _ph_vline = (
        alt.Chart(pl.DataFrame([{"x": 1.6}]))
        .mark_rule(strokeDash=[6, 3], color="#2ca02c", strokeWidth=2)
        .encode(x="x:Q")
    )
    _right_pts = (
        alt.Chart(_plot_df)
        .mark_circle(size=110, opacity=0.9)
        .encode(
            x=alt.X(
                "post_hol_man:Q",
                scale=alt.Scale(type="log", domain=[0.02, 12]),
                axis=alt.Axis(labelAngle=0),
                title="最初の年明け閑散期8週 週販中央値［万台/週・対数］",
            ),
            y=alt.Y(
                "total_man:Q",
                scale=alt.Scale(type="log", domain=[8, 5000]),
                title="生涯累計販売台数［万台・対数］",
            ),
            color=alt.Color(
                "tier_label:N",
                scale=alt.Scale(domain=_tier_domain, range=_tier_colors),
                title="分類",
            ),
            tooltip=[
                alt.Tooltip("hw:N", title="ハード"),
                alt.Tooltip("post_hol_man:Q", title="年明け閑散期中央値(万台/週)", format=",.2f"),
                alt.Tooltip("post_holiday_end_dw:Q", title="判定完了週(delta_week)"),
                alt.Tooltip("q20_man:Q", title="1年目下位20%底値(万台/週)", format=",.2f"),
                alt.Tooltip("total_man:Q", title="現在迄の累計(万台)", format=",.1f"),
            ],
        )
    )
    _right_txt = _right_pts.mark_text(align="left", dx=7, dy=-3, fontSize=10).encode(
        text="hw:N"
    )
    _right_chart = (
        (_win_hline + _ph_vline + _right_pts + _right_txt)
        .properties(
            width=370,
            height=350,
            title="AI視点：年明け閑散期中央値（緑線1.6万台で17/17完全分離）",
        )
    )

    # 各初期指標の判別性能比較テーブルを算出
    _mat = lifecycle_80w_df.filter(pl.col("is_mature"))
    _y_true = (_mat["total_units"].to_numpy() >= 7_500_000).astype(int)
    _metric_specs = [
        ("初週販売台数 (w1_units)", "w1_units"),
        ("半年（26週）累計台数", "cum_26w"),
        ("1年目（52週）累計台数", "cum_52w"),
        ("80週（約1.5年）累計台数", "cum_horizon"),
        ("半年時点 週1.5万台維持率", "keep_rate_26w"),
        ("1年目 下位20%底値 (floor_q20)", "floor_q20_52w"),
        ("1年目 週1.5万台維持率", "keep_rate_52w"),
        ("最初の年明け閑散期8週中央値", "post_holiday_median"),
    ]
    _perf_rows = []
    for _label, _col in _metric_specs:
        _vals = _mat[_col].to_numpy()
        _u_stat = sp.stats.mannwhitneyu(
            _vals[_y_true == 1], _vals[_y_true == 0], alternative="greater"
        ).statistic
        _auc = float(_u_stat / (np.sum(_y_true == 1) * np.sum(_y_true == 0)))
        _best_acc, _best_th, _errs = 0.0, 0.0, []
        for _th in np.unique(_vals):
            _pred = (_vals >= _th).astype(int)
            _acc = float(np.mean(_pred == _y_true))
            if _acc >= _best_acc:
                _best_acc, _best_th = _acc, float(_th)
                _errs = [_mat["hw"][i] for i in range(len(_y_true)) if _pred[i] != _y_true[i]]
        _perf_rows.append({
            "初期指標": _label,
            "ROC-AUC": round(_auc, 3),
            "最高判別精度": f"{_best_acc * 100:.1f}% ({17 - len(_errs)}/17)",
            "最適閾値": (
                f"{_best_th * 100:.1f}%"
                if "rate" in _col
                else f"{_best_th:,.0f} 台"
            ),
            "誤判定（例外ハード）": "なし（完全分離）" if not _errs else ", ".join(_errs),
        })
    _perf_table = pl.DataFrame(_perf_rows)

    mo.vstack([
        alt.hconcat(_left_chart, _right_chart).resolve_scale(color="shared"),
        mo.md("**初期指標ごとの主力ハード（生涯750万台以上 vs 600万台未満）判別性能比較（成熟17機種）**"),
        _perf_table,
    ])


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---
    ## 経験則②：『週次売上のジニ係数 × 2年目同季節比』によるロングテール倍率予測

    「勝ちハードかどうか」だけでなく、**「現在の累計台数から最終的に何倍まで伸びるか（ロングテール倍率）」** を予測しようとすると、単純な累計台数は完全に無力になります（80週累計と残り伸び倍率 `Total / Cum_80w` の順位相関は全体で $
    ho = +0.19$、1年目100万台以上の中〜上位群では $
    ho = -0.22$ とむしろ逆相関）。

    たとえば80週時点で `GC`（213万）・`PS3`（207万）・`WiiU`（179万）・`PS5`（164万）・`PS4`（157万）・`Vita`（157万）はほぼ横並びでしたが、その後の伸び倍率は **`PS4`（6.0倍）・`PS3`（4.9倍）・`PS5`（4.9倍+）** に対し **`WiiU`（1.8倍）・`GC`（1.9倍）** と3倍以上の差がつきました。AIが発見した決定打は以下の2つの統計量です。

    1. **週次売上のジニ係数（`gini_horizon`：売上の時期偏重度）**：残り伸び倍率と **$
    ho = -0.647$ の強い負の相関**。初週や年末年始の数週間だけに売上が集中するハード（ジニ係数 > 0.50：`WiiU` 0.63, `GC` 0.54）は「イベント頼みの瞬間風速型」で早期に頭打ちになる一方、毎週まんべんなく売れる低ジニ係数ハード（0.30〜0.42：`PSP`, `PS5`, `PS3`, `DS`, `NSW`）は長い裾野を持つ。
    2. **初動除外・2年目同季節維持率（`yoy_same_season`）**：初動4週間の祝儀スパイクを除いたうえで、**カレンダー上まったく同じ季節（`delta_week = 56..W-1` vs `4..W-53`）** を比較した前年同期比。残り伸び倍率と **$
    ho = +0.564$** で相関し、1年目スロースタートだった `PS4`（同季節比 **1.82倍**）や値下げ後の `3DS`（**1.94倍**）の後半大化けを捉える。

    80週時点でこの2指標を累計台数と組み合わせた3変数対数モデル：
    $$\log_{10}(\widehat{	ext{Total}}) = 1.491 + 0.944\log_{10}(	ext{Cum}_{80}) + 0.280\log_{10}(	ext{YoY}_{	ext{same}}) - 1.387 \cdot 	ext{Gini}_{80}$$
    は、**1機種抜き交差検証（LOOCV）において $R^2 = 0.914$ を達成し、人間の単純累計モデルに比べて中央絶対誤差率（MedAPE）を `37.3% → 22.9%` へ約4割削減**します。下のスライダーで評価週数 $W$ を変えてもこの構造が安定して成立することを確認できます。
    """)


@app.cell(hide_code=True)
def _():
    horizon_slider = mo.ui.slider(
        start=56,
        stop=104,
        step=4,
        value=80,
        show_value=True,
        label="経験則② 評価時点の経過週数 W（週）",
    )
    horizon_slider
    return (horizon_slider,)


@app.cell(hide_code=True)
def _(cohort_2000_sa_df, horizon_slider):
    _w = int(horizon_slider.value)
    _dyn_df = summarize_early_lifecycle_features(
        cohort_2000_sa_df,
        horizon_weeks=_w,
        exclude_in_progress_hw=["NS2"],
    ).with_columns([
        (pl.col("total_units") / 10_000).alias("actual_man"),
        (pl.col("pred_human_units") / 10_000).alias("pred_human_man"),
        (pl.col("pred_ai_units") / 10_000).alias("pred_ai_man"),
        (pl.col("cum_horizon") / 10_000).alias("cum_w_man"),
    ])

    _mat_dyn = _dyn_df.filter(pl.col("is_mature"))
    _med_ape_hum = float(_mat_dyn["ape_human"].median())
    _med_ape_ai = float(_mat_dyn["ape_ai"].median())
    _rho_gini = float(
        sp.stats.spearmanr(
            _mat_dyn["gini_horizon"].to_numpy(),
            _mat_dyn["future_mult_horizon"].to_numpy(),
        ).statistic
    )

    _tier_domain2 = [
        "主力・勝ちハード（750万台以上）",
        "中堅・失速ハード（600万台未満）",
    ]
    _tier_colors2 = ["#1f77b4", "#d62728"]

    _gini_base = alt.Chart(_mat_dyn).encode(
        x=alt.X(
            "gini_horizon:Q",
            scale=alt.Scale(zero=False),
            axis=alt.Axis(labelAngle=0),
            title=f"発売{_w}週までの週次売上ジニ係数（低い＝平時分散、高い＝瞬間風速偏重）",
        ),
        y=alt.Y(
            "future_mult_horizon:Q",
            scale=alt.Scale(type="log"),
            title=f"{_w}週時点からの最終伸び倍率 (Total / Cum_{_w}w)",
        ),
    )
    _gini_pts = _gini_base.mark_circle(opacity=0.85).encode(
        color=alt.Color(
            "tier_label:N",
            scale=alt.Scale(domain=_tier_domain2, range=_tier_colors2),
            title="分類",
        ),
        size=alt.Size(
            "yoy_same_season:Q",
            scale=alt.Scale(range=[60, 420]),
            title="2年目同季節比",
        ),
        tooltip=[
            alt.Tooltip("hw:N", title="ハード"),
            alt.Tooltip("gini_horizon:Q", title="ジニ係数", format=".3f"),
            alt.Tooltip("yoy_same_season:Q", title="2年目同季節比", format=".2f"),
            alt.Tooltip("future_mult_horizon:Q", title="残り伸び倍率", format=".2f"),
            alt.Tooltip("actual_man:Q", title="実績累計(万台)", format=",.0f"),
        ],
    )
    _gini_txt = _gini_base.mark_text(align="left", dx=8, dy=-4, fontSize=10).encode(
        text="hw:N"
    )
    _gini_chart = (_gini_pts + _gini_txt).properties(
        width=370,
        height=350,
        title=f"ジニ係数 vs 残り伸び倍率（Spearman ρ = {_rho_gini:+.2f}）",
    )

    # LOOCV予測 vs 実績チャート（人間モデル vs AI 3変数モデル）
    _comp_long = pl.concat([
        _mat_dyn.select([
            pl.col("hw"),
            pl.col("actual_man"),
            pl.col("pred_human_man").alias("pred_man"),
            pl.lit(f"人間モデル：累計のみ (MedAPE {_med_ape_hum:.1%})").alias("model"),
        ]),
        _mat_dyn.select([
            pl.col("hw"),
            pl.col("actual_man"),
            pl.col("pred_ai_man").alias("pred_man"),
            pl.lit(f"AIモデル：累計+YoY+ジニ (MedAPE {_med_ape_ai:.1%})").alias("model"),
        ]),
    ])

    _diag = (
        alt.Chart(pl.DataFrame([{"v": 10.0}, {"v": 4500.0}]))
        .mark_line(strokeDash=[5, 4], color="#666666")
        .encode(x="v:Q", y="v:Q")
    )
    _loocv_pts = (
        alt.Chart(_comp_long)
        .mark_circle(size=90, opacity=0.85)
        .encode(
            x=alt.X(
                "actual_man:Q",
                scale=alt.Scale(type="log", domain=[10, 4500]),
                axis=alt.Axis(labelAngle=0),
                title="実績 生涯累計販売台数［万台・対数］",
            ),
            y=alt.Y(
                "pred_man:Q",
                scale=alt.Scale(type="log", domain=[10, 4500]),
                title="LOOCV（未知ハード想定）予測累計［万台・対数］",
            ),
            color=alt.Color(
                "model:N",
                scale=alt.Scale(range=["#999999", "#2ca02c"]),
                title="予測モデル",
            ),
            tooltip=[
                alt.Tooltip("hw:N", title="ハード"),
                alt.Tooltip("model:N", title="モデル"),
                alt.Tooltip("actual_man:Q", title="実績累計(万台)", format=",.0f"),
                alt.Tooltip("pred_man:Q", title="LOOCV予測(万台)", format=",.0f"),
            ],
        )
    )
    _ai_labels = (
        alt.Chart(
            _comp_long.filter(pl.col("model").str.starts_with("AIモデル"))
        )
        .mark_text(align="left", dx=6, dy=-4, fontSize=10, color="#1b6f1b")
        .encode(x="actual_man:Q", y="pred_man:Q", text="hw:N")
    )
    _loocv_chart = (_diag + _loocv_pts + _ai_labels).properties(
        width=370,
        height=350,
        title=f"LOOCV予測精度比較（{_w}週時点：対角線に近いほど高精度）",
    )

    _summary_tbl = _dyn_df.select([
        pl.col("hw").alias("ハード"),
        pl.col("cum_w_man").round(1).alias(f"{_w}週累計(万台)"),
        pl.col("gini_horizon").round(3).alias(f"{_w}週ジニ係数"),
        pl.col("yoy_same_season").round(2).alias("2年目同季節比"),
        pl.col("future_mult_horizon").round(2).alias("実績伸び倍率"),
        pl.col("actual_man").round(0).cast(pl.Int64).alias("現在迄の実績(万台)"),
        pl.col("pred_human_man").round(0).cast(pl.Int64).alias("単純累計予測(万台)"),
        pl.col("pred_ai_man").round(0).cast(pl.Int64).alias("AI3変数予測(万台)"),
    ])

    mo.vstack([
        alt.hconcat(_gini_chart, _loocv_chart).resolve_scale(color="independent"),
        _summary_tbl,
    ])


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---
    ## 経験則③：ピークアウト判定『`ma52w` -25% / -30% 不可逆減衰ライン（Point of No Return）』

    経験則②で80週時点のAI予測から大きく外れた2大例外が **`Wii`（80週619万台・予測3,414万台 → 実績1,258万台で急減速）** と **`NSW`（80週505万台・予測1,858万台 → 実績3,707万台へ大躍進）** でした。両者の3年目以降を分けた転換点を捉えるのが、初動4週が52週窓から抜けた **`delta_week >= 56` 以降の52週移動平均（`ma52w`：直近1年間の平均週販ペース）のピーク下落率** です。

    - **`ma52w` が過去最高値から `-25%` 下落（黄信号）**：到達した18機種中 **16機種（88.9%）が二度と元の `ma52w` ピークを更新できず衰退期へ移行**。
    - **`ma52w` が過去最高値から `-30%` 下落（赤信号）**：到達した17機種中 **16機種（94.1%）が不回復**（`-35%` 下落では **17/17機種＝100%不回復**）。
    - **注釈データ（`annotation_all_df`）が示す「奇跡のV字回復」の絶対条件**：
      - `-25%` ラインを割った後に最高値を再更新できたのは **`PS3`**（2009年2月に-25%到達後、**2009年9月の薄型 `PS3 Slim` 発売＋大幅値下げ＋12月 `FF13`** でピーク2.46万台→4.15万台へ+69%大復活）と **`XB360`**（2008年2月に到達後、**2008年9月の60GBモデル投入・価格改定＋JRPG群**で6,148台→8,732台へ更新）の2機種のみ（`-20%` 水準では **`GBA`** が **2002年11月 `ポケモンRS` ＋ 2003年2月 `GBA SP` 投入** で復活）。
      - 対照的に `Wii` は発売115週目（2009年2月）に `-25%`・122週目に `-30%` を割り込んだ後に構造転換を打てずそのまま減衰したのに対し、`NSW` は発売から6年以上（329週目・2023年6月まで）一度も `-25%` ラインを割らずに `Switch Lite`（2019）・`あつ森`（2020）・`有機ELモデル`（2021）でピークを更新し続けました。
    """)


@app.cell(hide_code=True)
def _(cohort_2000_sa_df):
    dd_hw_select = g.HwSelect(
        default_list=["NSW", "Wii", "PS3", "3DS", "PS5", "NS2"],
        force_any=True,
        hw_list=g.sort_hard(cohort_2000_sa_df["hw"].unique().to_list()),
    )
    dd_hw_select
    return (dd_hw_select,)


@app.cell(hide_code=True)
def _(dd_hw_select, drawdown_25_df, drawdown_ts_df):
    _sel_hws = dd_hw_select.value
    _dd_sub = drawdown_ts_df.filter(
        pl.col("hw").is_in(_sel_hws) & (pl.col("delta_week") <= 420)
    ).with_columns([
        (-pl.col("ma52w_drawdown") * 100.0).alias("dd_pct"),
        (pl.col("ma52w") / 10_000).alias("ma52w_man"),
    ])

    _colors = g.get_hard_colors(_sel_hws)
    _color_enc = alt.Color(
        "hw:N",
        scale=alt.Scale(domain=_sel_hws, range=_colors),
        title="ハード",
    )

    _ma_line = (
        alt.Chart(_dd_sub)
        .mark_line(strokeWidth=2)
        .encode(
            x=alt.X(
                "delta_week:Q",
                axis=alt.Axis(labelAngle=0),
                title="発売からの経過週 (delta_week)",
            ),
            y=alt.Y("ma52w_man:Q", title="52週移動平均 週販［万台/週］"),
            color=_color_enc,
            tooltip=[
                alt.Tooltip("hw:N", title="ハード"),
                alt.Tooltip("report_date:T", title="集計日"),
                alt.Tooltip("delta_week:Q", title="経過週"),
                alt.Tooltip("ma52w_man:Q", title="ma52w(万台/週)", format=",.2f"),
                alt.Tooltip("dd_pct:Q", title="ピーク比下落率(%)", format=".1f"),
            ],
        )
        .properties(width=370, height=320, title="52週移動平均（ma52w）の推移（56週目〜）")
    )

    _rules_df = pl.DataFrame([
        {"y": -25.0, "label": "-25% 警戒ライン (不回復率 88.9%)"},
        {"y": -30.0, "label": "-30% 不可逆ライン (不回復率 94.1%)"},
    ])
    _dd_rules = (
        alt.Chart(_rules_df)
        .mark_rule(strokeDash=[6, 4], color="#d62728", strokeWidth=1.5)
        .encode(y="y:Q")
    )
    _dd_line = (
        alt.Chart(_dd_sub)
        .mark_line(strokeWidth=2)
        .encode(
            x=alt.X(
                "delta_week:Q",
                axis=alt.Axis(labelAngle=0),
                title="発売からの経過週 (delta_week)",
            ),
            y=alt.Y(
                "dd_pct:Q",
                scale=alt.Scale(domain=[-90, 2]),
                title="56週目以降の最高ma52wからの下落率［%］",
            ),
            color=_color_enc,
            tooltip=[
                alt.Tooltip("hw:N", title="ハード"),
                alt.Tooltip("report_date:T", title="集計日"),
                alt.Tooltip("delta_week:Q", title="経過週"),
                alt.Tooltip("dd_pct:Q", title="ピーク比下落率(%)", format=".1f"),
            ],
        )
    )
    _dd_chart = (_dd_rules + _dd_line).properties(
        width=370,
        height=320,
        title="ma52w ドローダウン推移（赤破線：-25% / -30% 不可逆ライン）",
    )

    _dd_tbl = drawdown_25_df.select([
        pl.col("hw").alias("ハード"),
        pl.col("trigger_date").alias("-25%到達日"),
        pl.col("trigger_delta_week").alias("到達経過週"),
        pl.col("peak_before_trigger").alias("到達前ピークma52w(台)"),
        pl.col("max_ma52w_after").alias("到達後最大ma52w(台)"),
        pl.col("max_after_date").alias("到達後ピーク日"),
        pl.col("outcome_label").alias("その後の帰結"),
    ])

    mo.vstack([
        alt.hconcat(_ma_line, _dd_chart).resolve_scale(color="shared"),
        _dd_tbl,
    ])


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---
    ## 経験則④：急騰イベント（165事象）の『当週の高さは幻、2〜3週後残存率1.35倍を見よ』

    新ソフト発売や本体施策で週販が直前平時の2倍〜10倍に跳ね上がったとき、人間はつい「今週◯万台に急増！流れが変わった！」と当週のピーク高に注目します。しかし2000年以降の全週次データから季節変動を除いた外生的急騰 **165事象**（直前8週中央値2,000台以上・季節調整比2.0倍以上）を検証すると、驚くほど明快な非対称性が現れます。

    - **当週の跳ね幅（`spike_ratio`）はその後をほとんど予測しない**：当週倍率と事後3ヶ月（4〜16週後）の平時ベースライン倍率（`regime_lift_ratio`）の順位相関はわずか **$
    ho = +0.178$**。たとえば `PS5` の『MHWs』（当週 **8.8倍** → 3ヶ月後 **0.85倍**）や『PS5 Pro』（当週 **7.5倍** → **0.78倍**）、`GC` の『スマブラDX』（当週 **6.0倍** → **0.60倍**）、`NS2` の『値上げ実施前駆け込み』（当週 **6.1倍** → **0.61倍**）のように、巨大な単発スパイクの多くは一過性の花火（または需要の先食い）で終わります。
    - **2〜3週後の残存倍率（`w23_retention_ratio`）が真のリトマス試験紙**：スパイクから2〜3週経過した時点の季節調整倍率は、事後3ヶ月のベースラインシフトと **$
    ho = +0.490$ ($p = 2.4 	imes 10^{-11}$)** の強い相関を持ちます。
      - **2〜3週後に直前比 `1.35倍以上` を維持（106件）** → 事後3ヶ月のベースライン中央値は **`1.39倍`（+39%の恒常底上げ）**。
      - **2〜3週後に `1.35倍未満` へ失速（59件）** → 事後3ヶ月のベースライン中央値は **`0.83倍`（反動減）**。
    - **施策種別の決定的な差**：`DS Lite`（事後 **5.44倍**）・`PS3 Slim`（**5.37倍**）・`3DS値下げ`（**2.60倍**）・`Vita PCH-2000`（**2.49倍**）など **本体施策（値下げ・普及型新モデル、14件）は事後ベースライン中央値 `1.73倍`（+73%）** を記録するのに対し、**ソフト単発・その他（151件）の中央値は `1.09倍`（+9%）** に留まります。
    """)


@app.cell(hide_code=True)
def _(spike_events_df):
    _cat_domain = [
        "本体施策（値下げ・新型普及機）",
        "ソフト発売・その他イベント",
        "値上げ前駆け込み",
    ]
    _cat_colors = ["#2ca02c", "#1f77b4", "#d62728"]

    _hline_lift = (
        alt.Chart(pl.DataFrame([{"y": 1.20}]))
        .mark_rule(strokeDash=[5, 4], color="#555555")
        .encode(y="y:Q")
    )
    _vline_w23 = (
        alt.Chart(pl.DataFrame([{"x": 1.35}]))
        .mark_rule(strokeDash=[6, 3], color="#d62728", strokeWidth=1.8)
        .encode(x="x:Q")
    )

    _sp_tooltip = [
        alt.Tooltip("hw:N", title="ハード"),
        alt.Tooltip("report_date:T", title="急騰週"),
        alt.Tooltip("event_category:N", title="分類"),
        alt.Tooltip("annotation:N", title="主なイベント"),
        alt.Tooltip("spike_units:Q", title="当週実売(台)", format=","),
        alt.Tooltip("spike_ratio:Q", title="当週スパイク倍率", format=".2f"),
        alt.Tooltip("w23_retention_ratio:Q", title="2〜3週後残存倍率", format=".2f"),
        alt.Tooltip("regime_lift_ratio:Q", title="事後3ヶ月ベース倍率", format=".2f"),
    ]

    _c_spike = (
        alt.Chart(spike_events_df)
        .mark_circle(size=85, opacity=0.78)
        .encode(
            x=alt.X(
                "spike_ratio:Q",
                scale=alt.Scale(type="log", domain=[1.8, 30]),
                axis=alt.Axis(labelAngle=0),
                title="当週スパイク倍率（直前8週比・対数）",
            ),
            y=alt.Y(
                "regime_lift_ratio:Q",
                scale=alt.Scale(type="log", domain=[0.25, 7.0]),
                title="事後3ヶ月（4〜16週後）平時ベース倍率［対数］",
            ),
            color=alt.Color(
                "event_category:N",
                scale=alt.Scale(domain=_cat_domain, range=_cat_colors),
                title="イベント種別",
            ),
            tooltip=_sp_tooltip,
        )
    )
    _chart_sp_left = (_hline_lift + _c_spike).properties(
        width=370,
        height=340,
        title="当週の跳ね幅 vs 事後3ヶ月ベース（ρ = +0.18：高さは幻）",
    )

    _c_w23 = (
        alt.Chart(spike_events_df)
        .mark_circle(size=85, opacity=0.78)
        .encode(
            x=alt.X(
                "w23_retention_ratio:Q",
                scale=alt.Scale(type="log", domain=[0.3, 12]),
                axis=alt.Axis(labelAngle=0),
                title="2〜3週後の季節調整残存倍率［対数］",
            ),
            y=alt.Y(
                "regime_lift_ratio:Q",
                scale=alt.Scale(type="log", domain=[0.25, 7.0]),
                title="事後3ヶ月（4〜16週後）平時ベース倍率［対数］",
            ),
            color=alt.Color(
                "event_category:N",
                scale=alt.Scale(domain=_cat_domain, range=_cat_colors),
                title="イベント種別",
            ),
            tooltip=_sp_tooltip,
        )
    )
    _chart_sp_right = (_hline_lift + _vline_w23 + _c_w23).properties(
        width=370,
        height=340,
        title="2〜3週後残存倍率 vs 事後3ヶ月ベース（ρ = +0.49：赤線1.35倍境界）",
    )

    _notable_spikes = pl.concat([
        spike_events_df.filter(pl.col("annotation") != "（主要注釈なし・再出荷等）")
        .sort("regime_lift_ratio", descending=True)
        .head(6),
        spike_events_df.filter(
            (pl.col("spike_ratio") >= 4.5) & (pl.col("regime_lift_ratio") <= 0.90)
        )
        .sort("spike_ratio", descending=True)
        .head(5),
    ]).select([
        pl.col("hw").alias("ハード"),
        pl.col("report_date").alias("急騰週"),
        pl.col("event_category").alias("施策分類"),
        pl.col("annotation").alias("注釈イベント"),
        pl.col("spike_ratio").round(2).alias("当週倍率"),
        pl.col("w23_retention_ratio").round(2).alias("2〜3週後倍率"),
        pl.col("regime_lift_ratio").round(2).alias("事後3ヶ月倍率"),
    ])

    mo.vstack([
        alt.hconcat(_chart_sp_left, _chart_sp_right).resolve_scale(color="shared"),
        mo.md("**代表例：恒常的ベースアップに成功した施策（上段） vs 巨大スパイク後に反動減した一過性イベント（下段）**"),
        _notable_spikes,
    ])


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---
    ## 経験則⑤：通年127ハード年パネルの『GW終了時2.37倍則』と『秋の実力80%割れ＝翌年半減アラート』

    発売からの経過週だけでなく、カレンダー年単位の動き（2000年以降の通年稼働 **127ハード×年**、連続年遷移 **102ペア**）にも強力な経験則が存在します。

    1. **年間売上の「GW終了時 2.37倍則」**：元日からゴールデンウィーク明け（年間通算130日目＝5月10日前後）までの累計販売台数を **`2.37倍`**（四分位範囲 `2.00〜2.91倍`）すると、その年の年間販売台数の高精度な基準予測になります（対数相関 **$r = 0.972$**、定数倍率だけで中央誤差率 19.1%）。
    2. **「秋の実力80%割れ＝翌年半減」の先行警戒シグナル**：年末商戦（12月）は季節需要でどのハードも売上が約2〜4倍に膨らむため、12月の生数字を見ていると減速を見誤ります。しかし、年末商戦に入る直前の **秋（10〜11月）の季節調整済み週販中央値** を同じ年の **春（2〜4月）** と比較した比率（`autumn_spring_sa_ratio`）を見ると、翌年の運命が秋時点でほぼ確定しています（全体で翌年YoYと **$
    ho = +0.533, p = 8.2 	imes 10^{-9}$**）：
       - **秋の実力が春の `80%未満` に低下したハード年（29件）** では、**`96.6%`（28/29件）が翌年に前年割れ** し、**`93.1%`（27/29件）が翌年10%以上の減速、翌年売上の中央値は前年比 `52.9%`（ほぼ半減）** に急落しています。
       - **過去26年間で唯一の成長例外（1/29件）**：`PS5` の **2021年→2022年**（秋春比 `0.73` → 翌年YoY `1.19倍`）。これは需要減退ではなく2021年秋の半導体不足による供給落ち込みが2022年に緩和された特殊事例です。
    """)


@app.cell(hide_code=True)
def _(annual_panel_df, annual_transitions_df):
    _ann_plot = annual_panel_df.with_columns([
        (pl.col("gw_cum_units") / 10_000).alias("gw_man"),
        (pl.col("annual_units") / 10_000).alias("ann_man"),
    ])
    _ref_gw = pl.DataFrame([
        {"gw_man": 1.5, "ann_man": 1.5 * 2.366},
        {"gw_man": 300.0, "ann_man": 300.0 * 2.366},
    ])
    _gw_line = (
        alt.Chart(_ref_gw)
        .mark_line(strokeDash=[6, 4], color="#d62728", strokeWidth=2)
        .encode(x="gw_man:Q", y="ann_man:Q")
    )
    _maker_order = g.get_maker_order()
    _maker_colors = g.get_maker_colors(_maker_order)

    _gw_pts = (
        alt.Chart(_ann_plot)
        .mark_circle(size=75, opacity=0.8)
        .encode(
            x=alt.X(
                "gw_man:Q",
                scale=alt.Scale(type="log", domain=[1.5, 350]),
                axis=alt.Axis(labelAngle=0),
                title="年初〜GW明け（通算130日）累計［万台・対数］",
            ),
            y=alt.Y(
                "ann_man:Q",
                scale=alt.Scale(type="log", domain=[4, 900]),
                title="年間販売台数［万台・対数］",
            ),
            color=alt.Color(
                "maker_name:N",
                scale=alt.Scale(domain=_maker_order, range=_maker_colors),
                title="メーカー",
            ),
            tooltip=[
                alt.Tooltip("hw:N", title="ハード"),
                alt.Tooltip("year:O", title="年"),
                alt.Tooltip("gw_man:Q", title="GW迄累計(万台)", format=",.1f"),
                alt.Tooltip("ann_man:Q", title="年間累計(万台)", format=",.1f"),
                alt.Tooltip("gw_to_annual_mult:Q", title="年間/GW倍率", format=".2f"),
            ],
        )
    )
    _chart_gw = (_gw_line + _gw_pts).properties(
        width=370,
        height=340,
        title="GW終了時累計 vs 年間売上（赤破線：中央値 2.37倍ライン、r=0.972）",
    )

    _danger_zone = (
        alt.Chart(pl.DataFrame([{"x1": 0.15, "x2": 0.80, "y1": 0.08, "y2": 1.0}]))
        .mark_rect(opacity=0.12, color="#d62728")
        .encode(x="x1:Q", x2="x2:Q", y="y1:Q", y2="y2:Q")
    )
    _v08 = (
        alt.Chart(pl.DataFrame([{"x": 0.80}]))
        .mark_rule(strokeDash=[6, 3], color="#d62728", strokeWidth=1.8)
        .encode(x="x:Q")
    )
    _h10 = (
        alt.Chart(pl.DataFrame([{"y": 1.00}]))
        .mark_rule(strokeDash=[4, 4], color="#555555")
        .encode(y="y:Q")
    )
    _aut_pts = (
        alt.Chart(annual_transitions_df)
        .mark_circle(size=80, opacity=0.82)
        .encode(
            x=alt.X(
                "autumn_spring_sa_ratio:Q",
                scale=alt.Scale(type="log", domain=[0.15, 5.0]),
                axis=alt.Axis(labelAngle=0),
                title="秋（10-11月）÷ 春（2-4月）季節調整ペース比［対数］",
            ),
            y=alt.Y(
                "next_year_yoy:Q",
                scale=alt.Scale(type="log", domain=[0.08, 3.5]),
                title="翌年の年間売上 前年比 (Next-Year YoY)［対数］",
            ),
            color=alt.Color(
                "maker_name:N",
                scale=alt.Scale(domain=_maker_order, range=_maker_colors),
                title="メーカー",
            ),
            tooltip=[
                alt.Tooltip("hw:N", title="ハード"),
                alt.Tooltip("year:O", title="基準年"),
                alt.Tooltip("autumn_spring_sa_ratio:Q", title="秋/春 季節調整比", format=".2f"),
                alt.Tooltip("next_year_yoy:Q", title="翌年年間売上YoY", format=".2f"),
                alt.Tooltip("momentum_regime:N", title="状態区分"),
            ],
        )
    )
    _chart_aut = (_danger_zone + _v08 + _h10 + _aut_pts).properties(
        width=370,
        height=340,
        title="秋/春の実力比 vs 翌年YoY（赤枠：0.80未満は28/29件が翌年前年割れ）",
    )

    _regime_summary = (
        annual_transitions_df.group_by("momentum_regime")
        .agg([
            pl.len().alias("該当ハード年数"),
            pl.col("next_year_yoy").median().round(3).alias("翌年YoY中央値"),
            (pl.col("next_year_yoy") < 1.00).mean().round(3).alias("翌年前年割れ確率"),
            (pl.col("next_year_yoy") < 0.90).mean().round(3).alias("翌年10%以上減速確率"),
        ])
        .sort("翌年YoY中央値")
    )

    mo.vstack([
        alt.hconcat(_chart_gw, _chart_aut).resolve_scale(color="shared"),
        _regime_summary,
    ])


@app.cell(hide_code=True)
def _(drawdown_ts_df, lifecycle_80w_df):
    _ns2_row = lifecycle_80w_df.filter(pl.col("hw") == "NS2").row(0, named=True)
    _ns2_dd = drawdown_ts_df.filter(pl.col("hw") == "NS2").sort("delta_week").row(-1, named=True)

    mo.md(f"""
    ---
    ## 総合応用：現役ハード Nintendo Switch 2（`NS2`・発売80週時点）への全経験則の適用診断

    最後に、現在進行中の **`NS2`（2025-06-05発売、現在80週＝`delta_week=79`、累計 {_ns2_row['total_units'] / 10_000:,.1f}万台）** を上記5つの経験則で多角診断します。人間の目線（累計台数のみ）とAIの統計目線で、まったく異なる景色が見えてきます。

    1. **人間の目線（累計台数のみ）**
       - 1年目（52週）累計 **{_ns2_row['cum_52w'] / 10_000:,.1f}万台** は歴代1位（`3DS` 507万・`GBA` 493万・`NSW` 385万を上回る史上最速）、80週累計 **{_ns2_row['cum_horizon'] / 10_000:,.1f}万台** も `DS`（864万）・`3DS`（726万）に次ぐ歴代3位。単純比例モデルでは生涯 **{_ns2_row['pred_human_units'] / 10_000:,.0f}万台** と超楽観値が出る。
    2. **AI経験則による立体診断（なぜ注意信号が灯っているか）**
       - **経験則①（年明け閑散期底値）**：2026年1〜2月の閑散期8週中央値は **{_ns2_row['post_holiday_median'] / 10_000:,.2f}万台/週**（基準1.6万台の4.3倍）、週1.5万台維持率も100%。主力大成功ハードであることは揺るぎない。
       - **経験則②・④（2026年5月「値上げ実施」による構造下押しと2年目減速）**：注釈データと突合すると、1年目末の **2026-05-25『値上げ実施』** 直前に季節調整比 **6.12倍** の駆け込みスパイクが発生した後、事後3ヶ月ベースが **0.61倍**（週8万台水準 → 週2.6〜3.2万台水準）へ切り下がった。この結果、初動除外・2年目同季節比（`yoy_same_season`）が **{_ns2_row['yoy_same_season']:.2f}倍** と低迷しており、AIの3変数経験則モデルは **「現在の減速軌道のまま推移した場合の生涯着地は {_ns2_row['pred_ai_units'] / 10_000:,.0f}万台前後（初動爆発・後半巡航の `GBA` 1,554万〜`PSP` 1,946万型）」** と冷静に補正する。
       - **経験則③・⑤（今後の分岐点）**：2026年の秋/春季節調整比は **0.42倍**（値上げ前後の段差を反映）、56週目以降の `ma52w` ドローダウンも現在 **-{_ns2_dd['ma52w_drawdown'] * 100:.1f}%** に達している。ここから `3DS`（2,439万台）や `NSW`（3,707万台）級の超ロングテール軌道へ再浮上する条件は、経験則③・④の通り **「バリエーションモデル投入や価格・同梱施策、または『2〜3週後残存率1.35倍超』を満たす定番キラータイトルによって平時ベースラインを再び週4.5〜5万台超へレジームシフトさせられるか」** に集約される。
    """)


@app.cell(hide_code=True)
def _(annotation_all_df: pl.DataFrame, cohort_2000_sa_df):
    # 左：gamedata 標準の chart_line_cumulative_delta を用いた歴代主力ハードとの80週累計ペース比較
    _cum_delta_chart = g.chart_line_cumulative_delta(
        hw=["NS2", "DS", "3DS", "NSW", "PS2", "GBA", "Wii"],
        mode="week",
        end=80,
        size=(370, 340),
    ).properties(title="発売80週までの相対累計販売台数比較（gamedata標準チャート）")

    # 右：NS2の週販実数 vs 季節調整済み実力値（sa_units）と主要イベント注釈
    _ns2_ts = (
        cohort_2000_sa_df.filter(pl.col("hw") == "NS2")
        .join(
            annotation_all_df.filter((pl.col("hw") == "NS2") & (pl.col("level") <= 2))
            .group_by(["hw", "report_date"])
            .agg(pl.col("note").str.join(" / ").alias("major_note")),
            on=["hw", "report_date"],
            how="left",
        )
        .with_columns([
            (pl.col("units") / 10_000).alias("units_man"),
            (pl.col("sa_units") / 10_000).alias("sa_man"),
        ])
    )

    _ns2_long = pl.concat([
        _ns2_ts.select([
            pl.col("report_date"),
            pl.col("delta_week"),
            pl.col("units_man").alias("val_man"),
            pl.lit("実売台数 (units)").alias("series"),
        ]),
        _ns2_ts.select([
            pl.col("report_date"),
            pl.col("delta_week"),
            pl.col("sa_man").alias("val_man"),
            pl.lit("季節調整済み実力値 (sa_units)").alias("series"),
        ]),
    ])

    _ns2_lines = (
        alt.Chart(_ns2_long)
        .mark_line(strokeWidth=2)
        .encode(
            x=alt.X(
                "report_date:T",
                axis=alt.Axis(format="%Y-%m", labelAngle=0),
                title="集計月",
            ),
            y=alt.Y("val_man:Q", title="週間販売台数［万台/週］"),
            color=alt.Color(
                "series:N",
                scale=alt.Scale(
                    domain=["実売台数 (units)", "季節調整済み実力値 (sa_units)"],
                    range=["#aec7e8", "#e60012"],
                ),
                title="指標",
            ),
            tooltip=[
                alt.Tooltip("report_date:T", title="集計日"),
                alt.Tooltip("delta_week:Q", title="経過週"),
                alt.Tooltip("series:N", title="系列"),
                alt.Tooltip("val_man:Q", title="台数(万台)", format=",.2f"),
            ],
        )
    )

    _ns2_ev = _ns2_ts.filter(pl.col("major_note").is_not_null())
    _ev_rules = (
        alt.Chart(_ns2_ev)
        .mark_rule(strokeDash=[4, 3], color="#444444", opacity=0.7)
        .encode(x="report_date:T")
    )
    _ev_text = (
        alt.Chart(_ns2_ev)
        .mark_text(align="left", baseline="bottom", dx=3, dy=-5, angle=270, fontSize=10)
        .encode(
            x="report_date:T",
            y=alt.value(40),
            text="major_note:N",
        )
    )

    _ns2_detail_chart = (_ns2_lines + _ev_rules + _ev_text).properties(
        width=370,
        height=340,
        title="NS2 実売 vs 季節調整実力値と主要転機（2026-05値上げ前後の段差）",
    )

    alt.hconcat(_cum_delta_chart, _ns2_detail_chart).resolve_scale(color="independent")


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---
    ## 付録：追加した汎用分析関数（5関数）の詳細リファレンスと使い方

    本ノートブックで実装した5つの関数は、いずれもノートブック内のグローバル変数（`hard_sales_all_df` 等）を直接参照せず、引数と `setup` セルの import のみに依存する **`@app.function`（独立再利用可能関数）** として設計しています。将来的に `src/gamedata/` 配下のモジュールへそのまま移植・統合可能です。

    ### 全体のデータフローと依存関係

    `① add_seasonal_adjusted_units` がカレンダー季節性を除去する前処理を担い、`②・④・⑤` はその出力 `df_sa` を入力にとります（`③` は通常の `load_hard_sales()` の出力をそのまま渡せます）。

    ```text
    hard_sales_all_df (g.load_hard_sales / g.date_filter)
     ├──► ③ evaluate_ma52w_drawdown_turning_points()    # 52週移動平均のピーク下落率・不可逆減衰判定
     └──► ① add_seasonal_adjusted_units() ──► (df_sa, seasonal_table)
            ├──► ② summarize_early_lifecycle_features() # 初期・中期特徴量とLOOCV生涯累計予測
            ├──► ④ detect_sales_spikes_and_regime_shifts() # 急騰イベント検出・事後3ヶ月ベース変化
            └──► ⑤ summarize_annual_momentum_transitions() # GW年間倍率・秋/春実力比→翌年YoY遷移
    ```

    ---

    ### ① `add_seasonal_adjusted_units` — 経験的季節指数の推定と季節調整済み週販の付与

    - **目的**: 日本のゲームハード市場特有の強烈な季節変動（年末年始は平時の約2.1〜3.8倍、春5月・秋10月は平時の約0.67〜0.71倍）を除去し、**「季節調整済み実力週販（`sa_units`）」** を算出します。これにより、3月発売ハードと11〜12月発売ハードの初年度波形や、同一年の春と秋の実力ペースを同じ土俵で比較できます。
    - **シグネチャと引数**
      ```python
      add_seasonal_adjusted_units(
          df: pl.DataFrame,
          min_launch_offset_weeks: int = 4,  # 季節指数の推定母集団から除外する発売直後の祝儀期間（delta_week < 4）
          min_weeks_per_year: int = 40,      # 季節指数の算出に含める「ハード×年」の最低収録週数（途中発売・終了年を除外）
          min_yearly_median: int = 1_000,    # 末期の極小販売台数による比率ノイズを防ぐ年間週販中央値の下限
      ) -> tuple[pl.DataFrame, pl.DataFrame]
      ```
    - **戻り値**: `(adjusted_df, seasonal_table)` のタプル
      1. `adjusted_df` (`pl.DataFrame`): 入力 `df` の全列に以下を追加した週次データ
         - `seasonal_index` (`Float64`): その週（`yweek`）の標準季節倍率（1〜52週の平均が `1.0` になるよう正規化）
         - `sa_units` (`Float64`): `units / seasonal_index` で算出される季節調整済み週販（台/週）
      2. `seasonal_table` (`pl.DataFrame`): `yweek`, `n_obs`（観測ハード年数）, `seasonal_index` のマスタ表
    - **使い方**
      ```python
      sales_2000_df = g.date_filter(hard_sales_all_df, begin=date(2000, 1, 1))
      sales_sa_df, seasonal_tbl = add_seasonal_adjusted_units(sales_2000_df)

      # 年末年始と閑散期の季節倍率を確認
      seasonal_tbl.sort("seasonal_index", descending=True).head(5)
      ```

    ---

    ### ② `summarize_early_lifecycle_features` — 初期〜中期特徴量の一括抽出とLOOCV生涯予測

    - **目的**: 発売から任意の経過週 `horizon_weeks` 時点までの週次データから、**経験則①（年明け閑散期の底値・基礎体力維持率）** と **経験則②（ジニ係数・初動除外2年目同季節比）** の全統計特徴量をハード別に集計し、さらに1機種抜き交差検証（LOOCV）による生涯累計予測値を算出します。
    - **対象自動フィルタ**: `delta_week == 0`（発売週）からデータが存在し、最低 `min(52, horizon_weeks)` 週以上の履歴があるハードのみを自動抽出します（途中収録の旧世代機は自動スキップ）。
    - **シグネチャと引数**
      ```python
      summarize_early_lifecycle_features(
          df_sa: pl.DataFrame,                          # ①の第1戻り値 DataFrame
          horizon_weeks: int = 80,                      # 観察を打ち切る経過週数（例: 52, 80, 104）
          steady_threshold_units: int = 15_000,         # 基礎体力維持率(keep_rate)を測る週販基準台数
          winner_threshold_units: int = 7_500_000,      # tier_label で主力ハードと判定する生涯累計基準
          exclude_in_progress_hw: list[str] | None = None,  # 回帰学習・LOOCVから除外し予測のみ適用する現役機（例: ["NS2"]）
      ) -> pl.DataFrame
      ```
    - **主な出力カラムと読み方**

      | カラム名 | 内容 | 経験則での目安 |
      | :--- | :--- | :--- |
      | `post_holiday_median` | 最初の年末商戦（12月）通過後、1月中旬〜3月初旬（8週間）の週販中央値 | **16,000台/週以上** で主力ハード（成熟17機種で100%分離） |
      | `floor_q20_52w` | 初動4週を除く1年目（`delta_week=4..51`）の週販下位20%分位点 | **11,000台/週以上** で主力ハード（94.1%一致） |
      | `keep_rate_26w` / `keep_rate_52w` | 半年 / 1年目に基準台数（既定1.5万台）以上を維持した週の割合 | 1年目 **58%（30週）以上** で主力ハード（94.1%一致） |
      | `gini_52w` / `gini_horizon` | 週次売上のジニ係数（`0`＝毎週均等、`1`＝特定週に極端集中） | **0.42以下** は平時分散のロングテール型、**0.53以上** は瞬間風速・早期失速型 |
      | `top4_share_52w` | 1年目累計のうち上位4週間だけで稼いだ比率 | **32%未満** なら平時需要が厚い、**45%超** は初週・年末偏重 |
      | `yoy_same_season` | 初動4週を除外した2年目同季節比（`delta_week=56..W-1 ÷ 4..W-53`）※64週未満時は1年目後半/前半季節調整比 | **0.80以上** で堅調維持、**1.50以上** は2年目本格離陸型（`PS4`, `3DS`等） |
      | `pred_human_units` / `pred_ai_units` | 単純累計モデル / AI3変数モデル（累計＋同季節YoY＋ジニ係数）によるLOOCV生涯予測値 | 成熟ハードには未知ハード想定のLOOCV予測値、現役除外機には全成熟機学習モデル予測値が入る |

    - **使い方**
      ```python
      cohort_sa_df = sales_sa_df.filter(pl.col("launch_date") >= date(2000, 1, 1))

      # 発売80週時点で成熟17機種のLOOCV評価を行いつつ、現役NS2の着地予測を算出
      lifecycle_80w = summarize_early_lifecycle_features(
          cohort_sa_df,
          horizon_weeks=80,
          exclude_in_progress_hw=["NS2"],
      )
      ```

    ---

    ### ③ `evaluate_ma52w_drawdown_turning_points` — `ma52w` ピーク下落率と不可逆減衰（Point of No Return）判定

    - **目的**: 初動4週間の祝儀スパイクが52週移動平均の窓から抜けた **`delta_week >= 56` 以降** について、52週移動平均（`ma52w`）の累積最高値からの下落率（ドローダウン）を追跡し、**経験則③（-25%黄信号 / -30%赤信号の不可逆減衰ライン）** への到達日と、その後のV字回復（最高値再更新）の有無を判定します。
    - **シグネチャと引数**
      ```python
      evaluate_ma52w_drawdown_turning_points(
          df: pl.DataFrame,                 # load_hard_sales() 形式のDataFrame（sa_units不要）
          min_delta_week: int = 56,         # ピーク追跡開始週（56＝発売初月4週分が52週平均から抜けた直後）
          drawdown_threshold: float = 0.25, # 判定する下落率閾値（0.25 = -25%、0.30 = -30%）
          recovery_margin: float = 0.02,    # 誤差ではなく明確な最高値更新とみなす上回り幅（+2%超）
      ) -> tuple[pl.DataFrame, pl.DataFrame]
      ```
    - **戻り値**: `(valid_ts_df, summary_df)` のタプル
      1. `valid_ts_df` (`pl.DataFrame`): 各週に `running_peak_ma52w`（その週までの最高 `ma52w`）と `ma52w_drawdown`（`0.0〜1.0` の下落率）を付与した時系列データ
      2. `summary_df` (`pl.DataFrame`): ハード別の `crossed_threshold`（閾値到達有無）、`trigger_date`（初到達日）、`trigger_delta_week`、`peak_before_trigger`、`max_ma52w_after`、`recovered_new_peak`（V字回復有無）、`outcome_label`
    - **使い方**
      ```python
      # -25%ラインと-30%ラインの双方でピークアウト後の帰結を比較
      dd_ts_df, dd_25_tbl = evaluate_ma52w_drawdown_turning_points(cohort_sa_df, drawdown_threshold=0.25)
      _, dd_30_tbl = evaluate_ma52w_drawdown_turning_points(cohort_sa_df, drawdown_threshold=0.30)
      ```

    ---

    ### ④ `detect_sales_spikes_and_regime_shifts` — 急騰イベント検出と事後3ヶ月レジームシフト測定

    - **目的**: 季節調整済み週販 `sa_units` を用いて、年末商戦などの予定された季節ピークではない**外生的売上スパイク**を自動検出し、**経験則④（当週の跳ね幅ではなく、2〜3週後の残存率1.35倍と本体施策か否かが事後3ヶ月のベースライン上昇を決める）** を定量評価します。
    - **シグネチャと引数**
      ```python
      detect_sales_spikes_and_regime_shifts(
          df_sa: pl.DataFrame,                         # ①の第1戻り値 DataFrame
          annotation_df: pl.DataFrame | None = None,   # annotation_all_df（渡すと前後1週の主要注釈と施策分類を付与）
          spike_threshold: float = 2.0,                # 直前ベース比で何倍以上のジャンプを検出するか
          pre_window: int = 8,                         # 直前平時ベースライン（中央値）の算出週数
          post_window: int = 13,                       # 事後平時ベースライン（t+4週目からの中央値）の算出週数（約3ヶ月）
          min_pre_baseline: float = 2_000.0,           # 末期の数百台領域での倍率ノイズを除く直前ベース下限
          cooldown_weeks: int = 6,                     # 同一イベントの連続重複検出を抑制する最小間隔週数
      ) -> pl.DataFrame
      ```
    - **主な出力カラム**:
      - `spike_ratio`: 当週の季節調整スパイク倍率（直前8週中央値比）
      - `w23_retention_ratio`: スパイク2〜3週後（`t+2, t+3`）の中央値 ÷ 直前8週中央値（**`1.35` 以上が定着目安**）
      - `regime_lift_ratio`: スパイク4〜16週後（約3ヶ月間）の中央値 ÷ 直前8週中央値（**`1.20` 以上なら恒常的ベースアップ成功**）
      - `event_category`: 注釈キーワードから `"本体施策（値下げ・新型普及機）"` / `"値上げ前駆け込み"` / `"ソフト発売・その他イベント"` に自動分類
    - **使い方**
      ```python
      spikes_df = detect_sales_spikes_and_regime_shifts(sales_sa_df, annotation_df=annotation_all_df)

      # 「当週4倍以上跳ねたのに、3ヶ月後ベースが元の水準以下に萎んだ」一過性イベントを抽出
      spikes_df.filter((pl.col("spike_ratio") >= 4.0) & (pl.col("regime_lift_ratio") <= 1.0))
      ```

    ---

    ### ⑤ `summarize_annual_momentum_transitions` — 通年パネルのGW年間倍率と秋/春実力比→翌年YoY分析

    - **目的**: 通年稼働した「ハード×暦年」パネルを構築し、**経験則⑤（GW明け累計×2.37倍＝年間売上、および秋の実力が春の80%未満に落ちたハードは翌年96.6%前年割れ・中央値53%へ半減）** を集計します。
    - **シグネチャと引数**
      ```python
      summarize_annual_momentum_transitions(
          df_sa: pl.DataFrame,          # ①の第1戻り値 DataFrame
          min_weeks: int = 48,          # 通年稼働とみなす年間最低収録週数（年の途中発売・終了年を除外）
          min_annual_units: int = 50_000,# 極小規模の末期年を除外する年間販売台数下限
          gw_yday_cutoff: int = 130,    # 年初〜GW明けとみなす年間通算日（130日目 ≒ 5月10日前後）
      ) -> tuple[pl.DataFrame, pl.DataFrame]
      ```
    - **戻り値**: `(annual_df, transitions_df)` のタプル
      1. `annual_df` (`pl.DataFrame`): 通年稼働ハード×年ごとの `gw_cum_units`, `annual_units`, `gw_to_annual_mult`（年間÷GW倍率）、`spring_sa_median`（2〜4月実力中央値）、`autumn_sa_median`（10〜11月実力中央値）、`autumn_spring_sa_ratio`（秋÷春実力比）、`nov_dec_share`
      2. `transitions_df` (`pl.DataFrame`): 翌年も通年稼働した連続年ペアに対し、`next_annual_units`, `next_year_yoy`（翌年年間売上の前年比）、`momentum_regime`（`< 0.80` 警戒 / `0.80〜1.00` 巡航 / `>= 1.00` 好調）を結合したテーブル
    - **使い方**
      ```python
      annual_df, trans_df = summarize_annual_momentum_transitions(sales_sa_df)

      # 進行中の年において、GW明け時点の累計から年間着地レンジ（四分位 2.00〜2.91倍、中央値 2.37倍）を試算する等に応用可能
      ```

    ---

    ### `src/gamedata/` ライブラリ本体へ移植する際の構成案

    将来これらを `gamedata` パッケージに組み込む場合は、既存のモジュール責務に合わせて以下のように配置すると綺麗に統合できます。
    - `src/gamedata/seasonal.py`（新規）または `forecast.py` への追加：`add_seasonal_adjusted_units`, `summarize_annual_momentum_transitions`
    - `src/gamedata/heuristic.py`（新規）または `hard_sales_extract.py` への追加：`summarize_early_lifecycle_features`, `evaluate_ma52w_drawdown_turning_points`, `detect_sales_spikes_and_regime_shifts`
    """)

    return


if __name__ == "__main__":
    app.run()
