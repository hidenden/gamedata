# /// script
# requires-python = ">=3.11"
# [tool.marimo.display]
# theme = "system"
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    # 標準ライブラリ
    from datetime import date, datetime
    from pathlib import Path
    import sys

    # サードパーティライブラリ
    import marimo as mo
    import altair as alt
    import polars as pl
    # import polars.selectors as cs

    import scipy as sp
    import statsmodels.api as sm
    import holidays as holidays
    import ruptures as rpt
    import vl_convert as vlc

    # プロジェクト内モジュール
    import gamedata as g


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


@app.cell(hide_code=True)
def md_executive_summary(kpi):
    mo.md(f"""
    # PS5販売動向 × PS5 DE日本語版 新品買取価格 相関調査レポート

    **調査基準日**: 2026年12月27日 ／ **販売データ最新週**: {kpi['latest_sales_date']} 週（ファミ通週販） ／ **対象期間**: 直近3ヶ月（13週：2026年9月21日〜12月20日）

    ---

    ## エグゼクティブサマリー

    1. **結論：直近3ヶ月のPS5販売台数とPS5 DE日本語版（CFI-2200B01）の新品買取価格には、統計的に有意な強い正の相関が認められる。**
       - 直近3ヶ月（全13週）のPS5週販と白モデル最高買取価格（週平均）の相関係数は **Pearson $r = {kpi['r_all']:+.3f}$ ($p = {kpi['p_all']:.4f}$)**。
       - 構造的な外れ値である **11/22週（GTA VI および新色ミッドナイトブラック発売週：41,472台、買取価格はむしろ一時下落）** を除外すると **$r = {kpi['r_ex1']:+.3f}$ ($p = {kpi['p_ex1']:.4f}$)**、発売翌週（11/29週）も含めて除外すると **$r = {kpi['r_ex2']:+.3f}$ ($p = {kpi['p_ex2']:.4f}$)** まで跳ね上がる。
       - **時間トレンド $t$（年末に向けた季節上昇）を重回帰（OLS）で統制しても**、直近3ヶ月（最高値＋GTA6 2週ダミー＋トレンド：$p = 0.040$、$R^2 = 0.841$）および直近6ヶ月25週（主要12店中央値＋GTA6ダミー＋トレンド：$p = 0.011$、トレンド項 $p = 0.904$、$R^2 = 0.756$）のいずれでも買取価格の正の係数が有意であり、単なる「年末商戦の擬似相関」では説明できない。
       - 推定感応度は **買取価格 +1,000円あたりPS5週販 +2,600〜+3,600台規模**。

    2. **PS5販売の94〜99.5%は「デジタル・エディション（DE）」が占有しており、12月中旬の異常急増は買取価格の定価（55,000円）突破と完全同期している。**
       - 2026年4月のPS5値上げ（+17,000円）で日本語専用DEのみ **定価55,000円に据え置かれた** 結果、直近3ヶ月のPS5販売に占めるDE比率は93.8〜99.5%に達する。
       - 特に大型タイトル不在の **12/13週（{kpi['dec13_units']:,}台・DE比率{kpi['dec13_de_share']:.1f}%）** および **12/20週（{kpi['dec20_units']:,}台・DE比率{kpi['dec20_de_share']:.1f}%）** は前年同週比 **1.82〜2.02倍** という異例の急増を記録。ちょうど12月11日に買取価格が定価55,000円を突破し、**{kpi['white_peak_date']} に最高 {kpi['white_peak_top']:,}円（主要12店中央値 {kpi['white_peak_med']:,}円）** へ到達した局面と完全に重なる。

    3. **最新シグナル（12/25〜12/27）：白モデルの急落と「白黒分岐」が年明けの反落リスクを示唆。**
       - 白モデル（CFI-2200B01）は12/25〜26に主要12店中央値が **{kpi['white_peak_med']:,}円 → {kpi['white_latest_med']:,}円（-3,700円・定価割れ）** へ急落。複数店で **「2026年10月以降製造版は減額（例：買取BASE 53,500円）または買取不可」** の選別（脱獄/Jailbreak対応ファームウェア有無が背景）が顕在化している。
       - 一方、11/19発売の黒モデル（ミッドナイトブラック CFI-2200B02S）は12/27時点でも **最高 {kpi['black_latest_top']:,}円・中央値 {kpi['black_latest_med']:,}円** と定価超えを維持しており、白黒で相場が明確に分岐している。
       - **12/27週の週販** は12/21〜24の最高値圏を反映し高水準が見込まれる一方、**2027年1月以降は白モデルのアービトラージ剥落による販売台数の反落リスク** に注視が必要である。
    """)


@app.cell(hide_code=True)
def md_section1_sources():
    mo.md(r"""
    ---

    ## 1. 調査対象・データソースと収集方法

    | データ種別 | ソース | 対象・収録範囲 | 備考 |
    | :--- | :--- | :--- | :--- |
    | **PS5 週次販売台数** | `hard_sales_all_df`（ファミ通週販DB） | 2026-09-21〜12-20（直近3ヶ月=13週）、比較用に4月〜12月・2024〜2025年同期 | `units` は補正済み週販。月〜日集計（`report_date`＝日曜） |
    | **PS5 モデル別内訳** | `database/update/logs/`（ファミ通生ログ） | 2026年9月〜12月20日（14週分、うち3ヶ月期間内は12/13週をカバー） | `PS5`・`PS5 DE`・`PS5 Pro` を分離抽出（9/20週・10/11週はログ未収録） |
    | **イベント注釈** | `annotation_all_df` | 2026年9月〜12月のPS5関連イベント | `10/22 FFレゾナンス`・`10/23 CoD:MW4`・`11/19 GTA VI / 新色黒` 等 |
    | **新品買取価格（白）** | [買取相場チャート (tamacoin.net)](https://kaitori.tamacoin.net/dp/4948872417419) | **PS5 DE 日本語専用 CFI-2200B01**（JAN `4948872417419`、定価55,000円）<br>日次274日分（2026-03-29〜12-27）、店舗別日次180日分（7/1〜12/27、最大23店） | 買取一丁目・買取商店・森森買取・買取ルデヤ・PANDA買取・買取wiki・買取ホムラ・家電市場・モバイル一番・エノキング・買取ミライ等を集計。買取X・買取商店・買取ルデヤ公式と突き合わせ検証済み |
    | **新品買取価格（黒）** | [買取相場チャート (tamacoin.net)](https://kaitori.tamacoin.net/dp/4948872418249) | **PS5 DE ミッドナイト ブラック 日本語専用 CFI-2200B02S**（JAN `4948872418249`、定価55,000円、2026-11-19発売）<br>日次67日分（2026-10-22〜12-27、最大22店） | 11/19発売以降の新色モデル比較・12月末の白黒相場分岐の検証用 |

    > **指標設計上の工夫**：収録店舗数は10月下旬以降に14店→22店へ増加しているため、店舗構成変化によるバイアスを避ける目的で、**①全店最高値（`white_top_mean`）**（転売・アービトラージの限界収益を決定する指標）に加え、7月〜12月の180日間ほぼ連続収録されている **②主要12店の中央値（`white_med_mean`）** を併用し、ファミ通の集計期間（月〜日）と完全一致する週次平均・週内最大値へ変換した。
    """)


@app.cell
def load_buyback_and_sku(
    annotation_all_df: pl.DataFrame,
    hard_sales_all_df: pl.DataFrame,
):
    from datetime import timedelta

    DATA_DIR = Path("/Users/hide/Development/gamedata/notebook/ai_analysis/data")
    PS5_DE_MSRP = 55_000

    # 1. 買取価格データ（買取相場チャート tamacoin.net より 2026-12-27 取得）
    buyback_daily_all_df = pl.read_csv(
        DATA_DIR / "ps5_de_buyback_daily.csv",
        schema_overrides={"jan": pl.String},
        try_parse_dates=True,
    ).sort(["model", "date"])

    buyback_quotes_latest_df = pl.read_csv(
        DATA_DIR / "ps5_de_buyback_quotes_20261227.csv",
        schema_overrides={"jan": pl.String},
        try_parse_dates=True,
    )

    white_daily_df = buyback_daily_all_df.filter(pl.col("model") == "CFI-2200B01 (白)")
    black_daily_df = buyback_daily_all_df.filter(pl.col("model") == "CFI-2200B02S (黒)")

    # gamedata.aggregate_daily_to_famitsu_weekly() でファミ通週次（月〜日、末尾日曜）へ集計
    white_weekly_df = g.aggregate_daily_to_famitsu_weekly(
        white_daily_df,
        date_col="date",
        value_cols=["top_price", "core12_median", "all_median", "low_price"],
        aggs=("mean", "max", "min", "last"),
    ).rename(
        {
            "top_price_mean": "white_top_mean",
            "top_price_max": "white_top_max",
            "top_price_last": "white_top_end",
            "core12_median_mean": "white_med_mean",
            "core12_median_max": "white_med_max",
            "core12_median_last": "white_med_end",
            "all_median_mean": "white_all_med_mean",
            "low_price_mean": "white_low_mean",
        }
    ).drop("begin_date")

    black_weekly_df = g.aggregate_daily_to_famitsu_weekly(
        black_daily_df,
        date_col="date",
        value_cols=["top_price", "all_median"],
        aggs=("mean",),
    ).select(
        "report_date",
        pl.col("top_price_mean").alias("black_top_mean"),
        pl.col("all_median_mean").alias("black_med_mean"),
    )

    # 2. gamedata.load_famitsu_sku_logs() でファミ通生ログから PS5 モデル別内訳を抽出
    ps5_sku_long_df = g.load_famitsu_sku_logs(hw="PS5")

    ps5_sku_log_df = (
        ps5_sku_long_df
        .pivot(on="sku", index="report_date", values="units")
        .rename(
            {
                "PS5": "ps5_std",
                "PS5 デジタル・エディション": "ps5_de",
                "PS5 Pro": "ps5_pro",
            }
        )
        .sort("report_date")
    )

    ps5_base_df = (
        g.date_filter(
            hard_sales_all_df.filter(pl.col("hw") == "PS5"),
            begin=date(2026, 4, 1),
        )
        .select(["begin_date", "report_date", "period_date", "units", "units_diff", "ma4w", "sum_units"])
        .join(ps5_sku_log_df, on="report_date", how="left")
        .join(white_weekly_df, on="report_date", how="left")
        .join(black_weekly_df, on="report_date", how="left")
        .with_columns(
            (pl.col("ps5_de") / pl.col("units") * 100).round(1).alias("de_share_pct"),
            (pl.col("white_top_mean") - PS5_DE_MSRP).alias("white_top_vs_msrp"),
            (pl.col("white_med_mean") - PS5_DE_MSRP).alias("white_med_vs_msrp"),
            pl.when(pl.col("report_date").is_in([date(2026, 11, 22), date(2026, 11, 29)]))
            .then(pl.lit("GTA VI・新色発売期"))
            .when(pl.col("report_date") >= date(2026, 12, 6))
            .then(pl.lit("12月買取高騰期"))
            .otherwise(pl.lit("通常期 (9月下旬〜11月中旬)"))
            .alias("regime"),
        )
        .sort("report_date")
    )

    # 直近3ヶ月（13週: 2026-09-21〜2026-12-20, report_date 2026-09-27〜2026-12-20）
    ps5_3m_df = ps5_base_df.filter(pl.col("report_date") >= date(2026, 9, 27))
    # 比較用: 直近6ヶ月（25週: 2026-07-05〜2026-12-20）
    ps5_6m_df = ps5_base_df.filter(pl.col("report_date") >= date(2026, 7, 5))

    # 該当期間の PS5 注釈イベント
    ps5_events_3m_df = (
        annotation_all_df
        .filter(
            (pl.col("hw") == "PS5")
            & (pl.col("report_date") >= date(2026, 9, 20))
            & (pl.col("report_date") <= date(2026, 12, 27))
        )
        .sort("annotation_date")
        .select(["annotation_date", "report_date", "level", "note", "desc"])
    )
    return (
        PS5_DE_MSRP,
        black_daily_df,
        buyback_quotes_latest_df,
        ps5_3m_df,
        ps5_6m_df,
        timedelta,
        white_daily_df,
        white_weekly_df,
    )


@app.cell
def calc_correlation_and_ols(
    black_daily_df,
    hard_sales_all_df: pl.DataFrame,
    ps5_3m_df,
    ps5_6m_df,
    timedelta,
    white_daily_df,
    white_weekly_df,
):
    def _corr_row(label: str, df: pl.DataFrame, x_col: str, y_col: str) -> dict:
        _sub = df.drop_nulls([x_col, y_col])
        _x = _sub[x_col].to_numpy()
        _y = _sub[y_col].to_numpy()
        _pr, _pp = sp.stats.pearsonr(_x, _y)
        _sr, _sp = sp.stats.spearmanr(_x, _y)
        return {
            "分析条件": label,
            "週数 (n)": len(_sub),
            "価格指標": x_col,
            "販売指標": y_col,
            "Pearson r": round(float(_pr), 3),
            "Pearson p値": round(float(_pp), 4),
            "Spearman ρ": round(float(_sr), 3),
            "Spearman p値": round(float(_sp), 4),
        }


    _ex_nov22 = ps5_3m_df.filter(pl.col("report_date") != date(2026, 11, 22))
    _ex_gta2w = ps5_3m_df.filter(~pl.col("report_date").is_in([date(2026, 11, 22), date(2026, 11, 29)]))

    corr_summary_df = pl.DataFrame(
        [
            _corr_row("直近3ヶ月 全13週 (9/27〜12/20)", ps5_3m_df, "white_top_mean", "units"),
            _corr_row("直近3ヶ月 全13週 (9/27〜12/20)", ps5_3m_df, "white_med_mean", "units"),
            _corr_row("直近3ヶ月 PS5 DE単独 (ログ取得12週)", ps5_3m_df, "white_top_mean", "ps5_de"),
            _corr_row("直近3ヶ月 11/22(GTA VI・新色週)除外", _ex_nov22, "white_top_mean", "units"),
            _corr_row("直近3ヶ月 11/22(GTA VI・新色週)除外", _ex_nov22, "white_med_mean", "units"),
            _corr_row("直近3ヶ月 11/22・11/29(GTA VI 2週)除外", _ex_gta2w, "white_top_mean", "units"),
            _corr_row("直近3ヶ月 11/22・11/29(GTA VI 2週)除外", _ex_gta2w, "white_med_mean", "units"),
            _corr_row("【参考】直近6ヶ月 全25週 (7/5〜12/20)", ps5_6m_df, "white_top_mean", "units"),
            _corr_row("【参考】直近6ヶ月 全25週 (7/5〜12/20)", ps5_6m_df, "white_med_mean", "units"),
        ]
    )

    # ラグ相関分析（lag < 0: 買取価格が先行, lag == 0: 同時点, lag > 0: 販売台数が先行）
    _price_map = {
        _r["report_date"]: (_r["white_top_mean"], _r["white_med_mean"])
        for _r in white_weekly_df.iter_rows(named=True)
    }
    _lag_rows = []
    for _lag in [-2, -1, 0, 1, 2]:
        _all_pairs = []
        _ex_pairs = []
        for _r in ps5_3m_df.iter_rows(named=True):
            _target = _r["report_date"] + timedelta(days=7 * _lag)
            if _target in _price_map and _price_map[_target][1] is not None:
                _all_pairs.append((_price_map[_target][0], _price_map[_target][1], _r["units"]))
                if _r["report_date"] != date(2026, 11, 22):
                    _ex_pairs.append((_price_map[_target][0], _price_map[_target][1], _r["units"]))
        _ta, _ma, _ua = zip(*_all_pairs)
        _te, _me, _ue = zip(*_ex_pairs)
        _r_ta, _p_ta = sp.stats.pearsonr(_ta, _ua)
        _r_ma, _p_ma = sp.stats.pearsonr(_ma, _ua)
        _r_te, _p_te = sp.stats.pearsonr(_te, _ue)
        _r_me, _p_me = sp.stats.pearsonr(_me, _ue)
        _meaning = (
            f"買取価格が{abs(_lag)}週先行"
            if _lag < 0
            else ("同時点 (同週)" if _lag == 0 else f"販売が{_lag}週先行 (翌週以降の価格)")
        )
        _lag_rows.append(
            {
                "lag_weeks": _lag,
                "解釈": _meaning,
                "n": len(_all_pairs),
                "全週_最高値r": round(float(_r_ta), 3),
                "全週_中央値r": round(float(_r_ma), 3),
                "11/22除外_最高値r": round(float(_r_te), 3),
                "11/22除外_最高値p": round(float(_p_te), 4),
                "11/22除外_中央値r": round(float(_r_me), 3),
                "11/22除外_中央値p": round(float(_p_me), 4),
            }
        )
    lag_corr_df = pl.DataFrame(_lag_rows)

    # 重回帰分析（GTA VI・新色ダミー + 時間トレンド t を統制）
    def _fit_ols_row(model_name: str, df: pl.DataFrame, price_col: str, dummy_dates: list[date], include_trend: bool) -> dict:
        _d = (
            df.drop_nulls([price_col, "units"])
            .sort("report_date")
            .with_row_index("t")
            .with_columns(pl.col("report_date").is_in(dummy_dates).cast(pl.Float64).alias("gta_dummy"))
        )
        _cols = [price_col, "gta_dummy"] + (["t"] if include_trend else [])
        _X = sm.add_constant(_d.select(_cols).to_numpy())
        _y = _d["units"].to_numpy()
        _res = sm.OLS(_y, _X).fit()
        _params = dict(zip(["const"] + _cols, _res.params))
        _pvals = dict(zip(["const"] + _cols, _res.pvalues))
        return {
            "モデル": model_name,
            "n": len(_d),
            "価格+1,000円あたり増分(台)": round(_params[price_col] * 1000, 0),
            "価格係数 p値": round(float(_pvals[price_col]), 4),
            "GTA6ダミー(台)": round(_params["gta_dummy"], 0),
            "トレンドt p値": round(float(_pvals["t"]), 4) if include_trend else None,
            "R²": round(float(_res.rsquared), 3),
            "調整済R²": round(float(_res.rsquared_adj), 3),
        }


    ols_summary_df = pl.DataFrame(
        [
            _fit_ols_row("3ヶ月: 最高値 + GTA6(11/22)", ps5_3m_df, "white_top_mean", [date(2026, 11, 22)], False),
            _fit_ols_row("3ヶ月: 最高値 + GTA6(2週) + トレンドt", ps5_3m_df, "white_top_mean", [date(2026, 11, 22), date(2026, 11, 29)], True),
            _fit_ols_row("3ヶ月: 中央値 + GTA6(11/22) + トレンドt", ps5_3m_df, "white_med_mean", [date(2026, 11, 22)], True),
            _fit_ols_row("6ヶ月: 中央値 + GTA6(11/22) + トレンドt", ps5_6m_df, "white_med_mean", [date(2026, 11, 22)], True),
        ]
    )

    # 前年比較用データ（2024・2025・2026年 11月中旬〜12月末）
    ps5_yoy_dec_df = (
        hard_sales_all_df
        .filter(
            (pl.col("hw") == "PS5")
            & (pl.col("year").is_in([2024, 2025, 2026]))
            & (pl.col("yweek").is_between(46, 52))
        )
        .select(["year", "yweek", "report_date", "units"])
        .with_columns(pl.col("year").cast(pl.String).alias("year_str"))
        .sort(["year", "yweek"])
    )

    # 主要KPI辞書（サマリー文章から参照）
    _latest_wk = ps5_3m_df.tail(1).to_dicts()[0]
    _dec13_wk = ps5_3m_df.filter(pl.col("report_date") == date(2026, 12, 13)).to_dicts()[0]
    _nov22_wk = ps5_3m_df.filter(pl.col("report_date") == date(2026, 11, 22)).to_dicts()[0]
    _white_peak = white_daily_df.sort("top_price", descending=True).head(1).to_dicts()[0]
    _white_latest = white_daily_df.tail(1).to_dicts()[0]
    _black_latest = black_daily_df.tail(1).to_dicts()[0]
    _r_all_top = corr_summary_df.row(0, named=True)
    _r_ex1_top = corr_summary_df.row(3, named=True)
    _r_ex2_top = corr_summary_df.row(5, named=True)

    kpi = {
        "latest_sales_date": str(_latest_wk["report_date"]),
        "ps5_3m_total": int(ps5_3m_df["units"].sum()),
        "nov22_units": int(_nov22_wk["units"]),
        "dec13_units": int(_dec13_wk["units"]),
        "dec13_de_share": float(_dec13_wk["de_share_pct"]),
        "dec20_units": int(_latest_wk["units"]),
        "dec20_de_share": float(_latest_wk["de_share_pct"]),
        "white_peak_date": str(_white_peak["date"]),
        "white_peak_top": int(_white_peak["top_price"]),
        "white_peak_med": int(_white_peak["core12_median"]),
        "white_latest_date": str(_white_latest["date"]),
        "white_latest_top": int(_white_latest["top_price"]),
        "white_latest_med": int(_white_latest["core12_median"]),
        "black_latest_top": int(_black_latest["top_price"]),
        "black_latest_med": int(_black_latest["all_median"]),
        "r_all": _r_all_top["Pearson r"],
        "p_all": _r_all_top["Pearson p値"],
        "r_ex1": _r_ex1_top["Pearson r"],
        "p_ex1": _r_ex1_top["Pearson p値"],
        "r_ex2": _r_ex2_top["Pearson r"],
        "p_ex2": _r_ex2_top["Pearson p値"],
    }
    return corr_summary_df, kpi, lag_corr_df, ols_summary_df, ps5_yoy_dec_df


@app.cell(hide_code=True)
def md_section2_timeseries():
    mo.md(r"""
    ---

    ## 2. 直近3ヶ月のPS5販売台数とPS5 DE日本語版 買取価格の推移

    下の複合チャートは、直近3ヶ月（2026-09-27〜12-20の13週）における **PS5週次販売台数（棒・左軸）** と **PS5 DE日本語専用（白 CFI-2200B01）の新品買取価格（折れ線・右軸）** を重ねたものである。

    推移は明確に **3つのフェーズ** に分かれる。
    1. **通常期＋10月下旬ミニサイクル（9/27〜11/15）**：買取価格が49,000円→10月下旬に最高54,000円へ上昇すると、PS5週販も約1万台→1.6万台へ+50%増加（同時期にFFレゾナンス・CoD:MW4発売も寄与）。直後の10/30〜31に買取価格が51,000円台へ急反落すると、11/8・11/15週の週販も1.1万台へ即座に反落した。
    2. **GTA VI・新色発売期（11/22・11/29）**：11/19の『GTA VI』および新色『PS5 DE ミッドナイトブラック』発売により、11/22週は **41,472台**（期間最大）へ急伸。一方で白・黒ともに買取価格は49,000〜51,000円台（定価割れ）へむしろ軟化しており、**ここは実需主導のスパイク** である。
    3. **12月買取高騰期（12/06〜12/20）**：12/11に買取価格が **定価55,000円を突破** し、12/20週には主要12店中央値すら56,514円（定価+1,514円）へ急騰。大型ソフト不在にもかかわらず、**12/13週 38,253台・12/20週 35,230台（うちPS5 DEが99.5%）** と、通常モデル（47〜56台）・PS5 Pro（127〜142台）を置き去りにしてDEのみが急増した。
    """)


@app.cell(hide_code=True)
def view_dual_timeseries(PS5_DE_MSRP, ps5_3m_df):
    _plot_df = ps5_3m_df.with_columns(
        pl.col("report_date").dt.strftime("%m/%d").alias("wk_label"),
    ).to_pandas()

    _x_scale = alt.Scale(domain=["2026-09-22", "2026-12-25"])
    _y_units_scale = alt.Scale(domain=[0, 48000])
    _y_price_scale = alt.Scale(domain=[47000, 59000])

    _regime_scale = alt.Scale(
        domain=["通常期 (9月下旬〜11月中旬)", "GTA VI・新色発売期", "12月買取高騰期"],
        range=["#4A90D9", "#F59E0B", "#E11D48"],
    )

    _base = alt.Chart(_plot_df).encode(
        x=alt.X(
            "report_date:T",
            title="集計週（日曜 report_date）",
            scale=_x_scale,
            axis=alt.Axis(format="%m/%d", labelAngle=0),
        )
    )

    _bars = _base.mark_bar(size=24, opacity=0.80, cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        y=alt.Y("units:Q", title="PS5 週間販売台数（台）", scale=_y_units_scale, axis=alt.Axis(format=",.0f")),
        color=alt.Color(
            "regime:N",
            title="局面区分",
            scale=_regime_scale,
            legend=alt.Legend(orient="bottom", direction="horizontal", labelLimit=220, columns=3),
        ),
        tooltip=[
            alt.Tooltip("report_date:T", title="集計日", format="%Y-%m-%d"),
            alt.Tooltip("units:Q", title="PS5合計(台)", format=","),
            alt.Tooltip("ps5_de:Q", title="PS5 DE(台)", format=","),
            alt.Tooltip("de_share_pct:Q", title="DE比率(%)", format=".1f"),
            alt.Tooltip("white_top_mean:Q", title="白 最高買取(週平均)", format=",.0f"),
            alt.Tooltip("white_med_mean:Q", title="白 主要12店中央値", format=",.0f"),
        ],
    )

    _bar_labels = _base.mark_text(dy=-7, fontSize=9.5, color="#1F2937").encode(
        y=alt.Y("units:Q", scale=_y_units_scale),
        text=alt.Text("units:Q", format=","),
    )

    _price_long = (
        ps5_3m_df.select(
            "report_date",
            pl.col("white_top_mean").alias("白: 最高買取（週平均）"),
            pl.col("white_med_mean").alias("白: 主要12店中央値"),
            pl.when(pl.col("report_date") >= date(2026, 11, 22))
            .then(pl.col("black_med_mean"))
            .otherwise(None)
            .alias("黒: 全店中央値（11/19発売以降）"),
        )
        .unpivot(index="report_date", variable_name="価格系列", value_name="円")
        .drop_nulls("円")
        .to_pandas()
    )

    _lines = (
        alt.Chart(_price_long)
        .mark_line(point=alt.OverlayMarkDef(size=55), strokeWidth=2.5)
        .encode(
            x=alt.X("report_date:T", scale=_x_scale),
            y=alt.Y("円:Q", title="PS5 DE 日本語版 新品買取価格（円）", scale=_y_price_scale, axis=alt.Axis(format=",.0f")),
            color=alt.Color(
                "価格系列:N",
                title="買取価格系列",
                scale=alt.Scale(
                    domain=["白: 最高買取（週平均）", "白: 主要12店中央値", "黒: 全店中央値（11/19発売以降）"],
                    range=["#991B1B", "#6D28D9", "#111827"],
                ),
                legend=alt.Legend(orient="bottom", direction="horizontal", labelLimit=240, columns=3),
            ),
            strokeDash=alt.StrokeDash(
                "価格系列:N",
                scale=alt.Scale(
                    domain=["白: 最高買取（週平均）", "白: 主要12店中央値", "黒: 全店中央値（11/19発売以降）"],
                    range=[[1, 0], [5, 3], [2, 2]],
                ),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("report_date:T", title="集計日", format="%Y-%m-%d"),
                alt.Tooltip("価格系列:N", title="系列"),
                alt.Tooltip("円:Q", title="買取価格(円)", format=",.0f"),
            ],
        )
    )

    _msrp_rule = (
        alt.Chart(pl.DataFrame({"y": [PS5_DE_MSRP]}).to_pandas())
        .mark_rule(color="#DC2626", strokeDash=[6, 4], strokeWidth=1.5)
        .encode(y=alt.Y("y:Q", scale=_y_price_scale))
    )

    _msrp_text = (
        alt.Chart(pl.DataFrame({"report_date": [date(2026, 9, 25)], "y": [PS5_DE_MSRP + 350], "label": ["定価 55,000円"]}).to_pandas())
        .mark_text(align="left", fontSize=11, fontWeight="bold", color="#DC2626")
        .encode(x=alt.X("report_date:T", scale=_x_scale), y=alt.Y("y:Q", scale=_y_price_scale), text="label:N")
    )

    chart_dual_ts = (
        alt.layer(_bars + _bar_labels, _lines + _msrp_rule + _msrp_text)
        .resolve_scale(y="independent", color="independent")
        .properties(
            width=660,
            height=380,
            title="直近3ヶ月（13週）のPS5週次販売台数 vs PS5 DE日本語版 新品買取価格",
        )
    )

    _weekly_display_df = ps5_3m_df.select(
        pl.col("report_date").cast(pl.String).alias("集計週(日)"),
        pl.col("units").alias("PS5合計(台)"),
        pl.col("ps5_de").alias("PS5 DE(台)"),
        pl.col("de_share_pct").alias("DE比率(%)"),
        pl.col("ps5_pro").alias("PS5 Pro(台)"),
        pl.col("white_top_mean").round(0).cast(pl.Int64).alias("白 最高(週平均)"),
        pl.col("white_med_mean").round(0).cast(pl.Int64).alias("白 12店中央値"),
        pl.col("white_top_vs_msrp").round(0).cast(pl.Int64).alias("白最高-定価"),
        pl.when(pl.col("report_date") >= date(2026, 11, 22))
        .then(pl.col("black_med_mean").round(0).cast(pl.Int64))
        .otherwise(None)
        .alias("黒 中央値"),
        pl.col("regime").alias("局面"),
    )

    mo.vstack([chart_dual_ts, mo.ui.table(_weekly_display_df, selection=None, page_size=15)])


@app.cell(hide_code=True)
def md_section3_correlation():
    mo.md(r"""
    ---

    ## 3. 相関分析・外れ値（GTA VI週）検証・ラグ分析・重回帰分析

    ### 3.1 相関係数と散布図
    - **直近3ヶ月 全13週**では、白モデル最高買取価格（週平均）とPS5週販の相関は **Pearson $r = +0.570$ ($p = 0.0422$)** と 5%水準で有意な正相関を示す。
    - 散布図を見ると、**11/22週（41,472台・白最高51,129円）** が回帰直線から大きく上方へ外れた唯一の異常値であることが一目瞭然である。この週は『GTA VI』および新色『ミッドナイトブラック』の発売日（11/19）を含み、買取価格ではなくソフト＋新色の実需が販売を押し上げた。
    - **11/22週を除外（$n=12$）**すると、最高買取価格で **$r = +0.794$ ($p = 0.0020$)、Spearman $\rho = +0.629$ ($p = 0.0283$)**、主要12店中央値でも **$r = +0.759$ ($p = 0.0042$)** へ急上昇。発売翌週（11/29）も含めて除外（$n=11$）すると **$r = +0.905$ ($p = 0.0001$)** に達する。

    ### 3.2 時間トレンド（年末季節性）を統制した重回帰（OLS）
    「秋から年末にかけて販売も買取価格も上昇するから見かけの相関が出ただけでは？」という疑義を検証するため、**GTA VI発売ダミー** と **週次時間トレンド $t$** を同時に投入した重回帰分析を行った。
    - **直近3ヶ月（$n=13$）**: `最高買取価格 + GTA6(2週) + トレンドt` では、トレンド項は非有意（$p = 0.480$）である一方、**最高買取価格は統計的に有意（+3,553台／+1,000円、$p = 0.0401$）**、$R^2 = 0.841$（調整済 $R^2 = 0.788$）。
    - **直近6ヶ月（$n=25$、7/5〜12/20）**: `主要12店中央値 + GTA6(11/22) + トレンドt` では、トレンド項が完全に非有意（$p = 0.9035$）となる中、**主要12店中央値が有意（+2,593台／+1,000円、$p = 0.0110$）**、$R^2 = 0.756$。
    - よって、両者の連動性は単なる右肩上がりの季節トレンドでは説明できず、**買取相場の水準そのものが週販の変動を強く説明している**。

    ### 3.3 ラグ相関分析（時間差の構造）
    - 同時点（`lag = 0`）で既に強い正相関（11/22除外で $r = +0.794$）がある一方、**`lag = +1w`（当週の販売台数 vs 翌週の買取価格）が $r = +0.893$ ($p = 0.0001$)** とピークになる。
    - これは、①買取価格が週の後半〜翌週にかけて急ピッチで上昇する局面で、店頭の在庫消化（販売増）と品薄による買取店側のさらなる引き上げが **数日〜1週間の正のフィードバックループ** を形成しているため、②12/13週の大量消化が12/20週の定価超え高騰へ波及したため、と解釈できる。
    """)


@app.cell(hide_code=True)
def view_correlation_and_lag(
    PS5_DE_MSRP,
    corr_summary_df,
    kpi,
    lag_corr_df,
    ols_summary_df,
    ps5_3m_df,
):
    _scat_pl = ps5_3m_df.with_columns(
        pl.when(pl.col("report_date") == date(2026, 11, 22))
        .then(pl.lit("11/22 (GTA6・黒発売)"))
        .when(pl.col("report_date") == date(2026, 11, 29))
        .then(pl.lit("11/29 (発売2週目)"))
        .otherwise(pl.col("report_date").dt.strftime("%m/%d"))
        .alias("pt_label"),
    )
    _scat_df = _scat_pl.to_pandas()
    _scat_ex_df = _scat_pl.filter(pl.col("report_date") != date(2026, 11, 22)).to_pandas()

    _sx = alt.Scale(domain=[48800, 58200], zero=False)
    _sy = alt.Scale(domain=[5000, 46000], zero=False)

    _regime_scale_s = alt.Scale(
        domain=["通常期 (9月下旬〜11月中旬)", "GTA VI・新色発売期", "12月買取高騰期"],
        range=["#4A90D9", "#F59E0B", "#E11D48"],
    )

    _pts = (
        alt.Chart(_scat_df)
        .mark_circle(size=125, opacity=0.92, stroke="#FFFFFF", strokeWidth=1.2)
        .encode(
            x=alt.X("white_top_mean:Q", title="白モデル 最高買取価格・週平均（円）", scale=_sx, axis=alt.Axis(format=",.0f")),
            y=alt.Y("units:Q", title="PS5 週間販売台数（台）", scale=_sy, axis=alt.Axis(format=",.0f")),
            color=alt.Color(
                "regime:N",
                title="局面区分",
                scale=_regime_scale_s,
                legend=alt.Legend(orient="bottom", direction="horizontal", labelLimit=240, columns=3),
            ),
            tooltip=[
                alt.Tooltip("report_date:T", title="集計日", format="%Y-%m-%d"),
                alt.Tooltip("white_top_mean:Q", title="白 最高買取(週平均)", format=",.0f"),
                alt.Tooltip("white_med_mean:Q", title="白 12店中央値", format=",.0f"),
                alt.Tooltip("units:Q", title="PS5合計(台)", format=","),
                alt.Tooltip("ps5_de:Q", title="PS5 DE(台)", format=","),
            ],
        )
    )

    _lbl_right = (
        alt.Chart(_scat_pl.filter(~pl.col("report_date").is_in([date(2026, 10, 18), date(2026, 11, 15), date(2026, 10, 25), date(2026, 10, 11)])).to_pandas())
        .mark_text(dx=8, dy=-6, align="left", fontSize=10, color="#1F2937")
        .encode(x=alt.X("white_top_mean:Q", scale=_sx), y=alt.Y("units:Q", scale=_sy), text="pt_label:N")
    )

    _lbl_down = (
        alt.Chart(_scat_pl.filter(pl.col("report_date").is_in([date(2026, 10, 18), date(2026, 11, 15)])).to_pandas())
        .mark_text(dx=4, dy=14, align="left", fontSize=9.5, color="#4B5563")
        .encode(x=alt.X("white_top_mean:Q", scale=_sx), y=alt.Y("units:Q", scale=_sy), text="pt_label:N")
    )

    _lbl_left = (
        alt.Chart(_scat_pl.filter(pl.col("report_date").is_in([date(2026, 10, 25), date(2026, 10, 11)])).to_pandas())
        .mark_text(dx=-8, dy=-5, align="right", fontSize=9.5, color="#1F2937")
        .encode(x=alt.X("white_top_mean:Q", scale=_sx), y=alt.Y("units:Q", scale=_sy), text="pt_label:N")
    )

    # 回帰直線を scipy で明示計算して描画（両直線を確実に表示）
    _x_all = _scat_pl["white_top_mean"].to_numpy()
    _y_all = _scat_pl["units"].to_numpy()
    _s_all, _i_all = sp.stats.linregress(_x_all, _y_all)[:2]

    _ex_pl = _scat_pl.filter(pl.col("report_date") != date(2026, 11, 22))
    _s_ex, _i_ex = sp.stats.linregress(_ex_pl["white_top_mean"].to_numpy(), _ex_pl["units"].to_numpy())[:2]

    _reg_line_df = pl.DataFrame(
        {
            "x": [49500.0, 57200.0, 49500.0, 57200.0],
            "y": [
                _s_all * 49500.0 + _i_all,
                _s_all * 57200.0 + _i_all,
                _s_ex * 49500.0 + _i_ex,
                _s_ex * 57200.0 + _i_ex,
            ],
            "line_type": ["全13週回帰", "全13週回帰", "11/22除外回帰", "11/22除外回帰"],
        }
    ).to_pandas()

    _reg_all = (
        alt.Chart(_reg_line_df[_reg_line_df["line_type"] == "全13週回帰"])
        .mark_line(color="#6B7280", strokeDash=[5, 4], strokeWidth=2.0)
        .encode(x=alt.X("x:Q", scale=_sx), y=alt.Y("y:Q", scale=_sy))
    )

    _reg_ex = (
        alt.Chart(_reg_line_df[_reg_line_df["line_type"] == "11/22除外回帰"])
        .mark_line(color="#DC2626", strokeWidth=2.5)
        .encode(x=alt.X("x:Q", scale=_sx), y=alt.Y("y:Q", scale=_sy))
    )

    _msrp_vline = (
        alt.Chart(pl.DataFrame({"x": [PS5_DE_MSRP]}).to_pandas())
        .mark_rule(color="#DC2626", strokeDash=[4, 4], opacity=0.75)
        .encode(x=alt.X("x:Q", scale=_sx))
    )

    _msrp_vtext = (
        alt.Chart(pl.DataFrame({"x": [PS5_DE_MSRP + 140], "y": [7500], "t": ["定価 55,000円"]}).to_pandas())
        .mark_text(align="left", fontSize=10.5, fontWeight="bold", color="#DC2626")
        .encode(x=alt.X("x:Q", scale=_sx), y=alt.Y("y:Q", scale=_sy), text="t:N")
    )

    chart_scatter = (
        (_msrp_vline + _msrp_vtext + _reg_all + _reg_ex + _pts + _lbl_right + _lbl_down + _lbl_left)
        .properties(
            width=660,
            height=360,
            title=alt.Title(
                "散布図：PS5週間販売台数 vs 白モデル最高買取価格（直近3ヶ月・13週）",
                subtitle=f"赤実線: 11/22除外回帰 (r={kpi['r_ex1']:+.3f}, p={kpi['p_ex1']:.4f}) ／ 灰破線: 全13週回帰 (r={kpi['r_all']:+.3f}, p={kpi['p_all']:.4f})",
            ),
        )
    )

    # ラグ相関チャート
    _lag_cond_order = [
        "全13週（最高買取価格）",
        "11/22除外（最高買取価格）",
        "11/22除外（主要12店中央値）",
    ]
    _lag_long = (
        lag_corr_df.select(
            "lag_weeks",
            "解釈",
            pl.col("全週_最高値r").alias("全13週（最高買取価格）"),
            pl.col("11/22除外_最高値r").alias("11/22除外（最高買取価格）"),
            pl.col("11/22除外_中央値r").alias("11/22除外（主要12店中央値）"),
        )
        .unpivot(index=["lag_weeks", "解釈"], variable_name="条件", value_name="r")
        .with_columns(
            pl.when(pl.col("lag_weeks") < 0)
            .then(pl.lit("lag=") + pl.col("lag_weeks").cast(pl.String) + pl.lit("w (価格先行)"))
            .when(pl.col("lag_weeks") == 0)
            .then(pl.lit("lag=0w (同週)"))
            .otherwise(pl.lit("lag=+") + pl.col("lag_weeks").cast(pl.String) + pl.lit("w (販売先行)"))
            .alias("lag_label")
        )
        .to_pandas()
    )

    _lag_order = [
        "lag=-2w (価格先行)",
        "lag=-1w (価格先行)",
        "lag=0w (同週)",
        "lag=+1w (販売先行)",
        "lag=+2w (販売先行)",
    ]

    _lag_bars = (
        alt.Chart(_lag_long)
        .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
        .encode(
            x=alt.X("lag_label:N", sort=_lag_order, title="ラグ（週数）", axis=alt.Axis(labelAngle=0)),
            xOffset=alt.XOffset("条件:N", sort=_lag_cond_order),
            y=alt.Y("r:Q", title="Pearson 相関係数 r", scale=alt.Scale(domain=[0, 1.02])),
            color=alt.Color(
                "条件:N",
                scale=alt.Scale(domain=_lag_cond_order, range=["#94A3B8", "#DC2626", "#7C3AED"]),
                legend=alt.Legend(orient="bottom", direction="horizontal", labelLimit=240, columns=3),
            ),
            tooltip=["lag_label:N", "条件:N", alt.Tooltip("r:Q", format="+.3f")],
        )
    )

    _lag_text = (
        alt.Chart(_lag_long)
        .mark_text(dy=-6, fontSize=9.5, color="#1F2937")
        .encode(
            x=alt.X("lag_label:N", sort=_lag_order),
            xOffset=alt.XOffset("条件:N", sort=_lag_cond_order),
            y="r:Q",
            text=alt.Text("r:Q", format="+.2f"),
        )
    )

    chart_lag = (
        (_lag_bars + _lag_text)
        .properties(
            width=660,
            height=260,
            title="ラグ別 相互相関（価格先行 lag<0 ／ 同週 lag=0 ／ 販売先行 lag>0）",
        )
    )

    mo.vstack(
        [
            chart_scatter,
            mo.md("#### 相関係数一覧（Pearson $r$ / Spearman $\\rho$）"),
            mo.ui.table(corr_summary_df, selection=None, page_size=10),
            chart_lag,
            mo.md("#### 重回帰分析（OLS）：GTA VI・新色ダミーおよび時間トレンド $t$ を統制"),
            mo.ui.table(ols_summary_df, selection=None, page_size=10),
        ]
    )


@app.cell(hide_code=True)
def md_section4_deep_dive():
    mo.md(r"""
    ---

    ## 4. 12月急騰の構造分解：前年比較・日次推移・白黒モデルの分岐

    ### 4.1 2026年12月のPS5週販は「通常の年末商戦」から大きく逸脱している
    - **2025年**は11/23週（PS5 DE日本語版発売：36,983台）をピークに、12月に入ると **25,240台 → 18,912台 → 19,307台** へと緩やかに減衰していた。
    - 一方 **2026年**は、11/22週（GTA VI＋新色黒発売：41,472台）のあと一度 28,169台 → 23,341台 へ落ち着いたにもかかわらず、**12/13週に38,253台（前年同週比 2.02倍）・12/20週に35,230台（前年同週比 1.82倍）へと再急騰**した。
    - しかもこの2週間は、PS5通常版（56台→47台）・PS5 Pro（127台→142台）が極小に留まる一方、**PS5 DEだけが 38,070台→35,041台（PS5全体の99.5%）** を占めている。

    ### 4.2 日次買取価格の急騰と「12/25 白モデル急落・黒モデル高止まり」の分岐
    - **日次推移（下図）**を見ると、白モデル（CFI-2200B01）は **12/11に定価55,000円を突破** し、**12/23に最高58,800円（主要12店中央値57,700円）** のピークをつけた後、**12/25〜26のわずか2日間で中央値54,000円（-3,700円・定価割れ）へ急落** した。
    - 背景には、**海外向けの脱獄（Jailbreak）対応ファームウェア需要** に伴う製造ロット選別がある。複数の買取店で **「2026年10月以降製造版は減額（例：買取BASE 55,800円→53,500円）または買取不可」** の条件が明記され始めたことで、現行店頭流通品（新しい製造ロット）に対する無条件のアービトラージが急速に縮小した。
    - 対照的に、11/19発売の **ミッドナイトブラック（CFI-2200B02S）** は12/27時点でも **最高58,000円・全22店中央値56,100円**（22店舗中17店舗が定価55,000円超え）を維持しており、白モデルと明確に分岐している。
    """)


@app.cell(hide_code=True)
def view_daily_and_yoy(
    PS5_DE_MSRP,
    black_daily_df,
    buyback_quotes_latest_df,
    ps5_yoy_dec_df,
    white_daily_df,
):
    # 1. 日次買取価格チャート（2026-09-01〜2026-12-27）
    _w_daily = white_daily_df.filter(pl.col("date") >= date(2026, 9, 1))
    _b_daily = black_daily_df.filter(pl.col("date") >= date(2026, 11, 19))

    _daily_lines_df = pl.concat(
        [
            _w_daily.select("date", pl.lit("白 CFI-2200B01：最高買取").alias("系列"), pl.col("top_price").cast(pl.Float64).alias("円")),
            _w_daily.select("date", pl.lit("白 CFI-2200B01：主要12店中央値").alias("系列"), pl.col("core12_median").cast(pl.Float64).alias("円")),
            _b_daily.select("date", pl.lit("黒 CFI-2200B02S：最高買取").alias("系列"), pl.col("top_price").cast(pl.Float64).alias("円")),
            _b_daily.select("date", pl.lit("黒 CFI-2200B02S：全店中央値").alias("系列"), pl.col("all_median").cast(pl.Float64).alias("円")),
        ]
    ).drop_nulls("円").to_pandas()

    _dy_scale = alt.Scale(domain=[46000, 60800], zero=False)
    _dx_scale = alt.Scale(domain=["2026-09-01", "2026-12-29"])

    _band = (
        alt.Chart(_w_daily.to_pandas())
        .mark_area(opacity=0.14, color="#DC2626")
        .encode(
            x=alt.X("date:T", title="日付（2026年9月1日〜12月27日）", scale=_dx_scale, axis=alt.Axis(format="%m/%d")),
            y=alt.Y("core12_median:Q", title="新品買取価格（円）", scale=_dy_scale, axis=alt.Axis(format=",.0f")),
            y2="top_price:Q",
        )
    )

    _d_series_order = [
        "白 CFI-2200B01：最高買取",
        "白 CFI-2200B01：主要12店中央値",
        "黒 CFI-2200B02S：最高買取",
        "黒 CFI-2200B02S：全店中央値",
    ]

    _d_lines = (
        alt.Chart(_daily_lines_df)
        .mark_line(strokeWidth=2.2)
        .encode(
            x=alt.X("date:T", scale=_dx_scale),
            y=alt.Y("円:Q", scale=_dy_scale),
            color=alt.Color(
                "系列:N",
                scale=alt.Scale(domain=_d_series_order, range=["#DC2626", "#7C3AED", "#111827", "#059669"]),
                legend=alt.Legend(orient="bottom", direction="horizontal", labelLimit=240, columns=2),
            ),
            strokeDash=alt.StrokeDash(
                "系列:N",
                scale=alt.Scale(domain=_d_series_order, range=[[1, 0], [5, 3], [1, 0], [4, 2]]),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("date:T", title="日付", format="%Y-%m-%d"),
                alt.Tooltip("系列:N", title="系列"),
                alt.Tooltip("円:Q", title="買取価格(円)", format=",.0f"),
            ],
        )
    )

    _d_msrp = (
        alt.Chart(pl.DataFrame({"y": [PS5_DE_MSRP]}).to_pandas())
        .mark_rule(color="#DC2626", strokeDash=[6, 4], strokeWidth=1.5)
        .encode(y=alt.Y("y:Q", scale=_dy_scale))
    )

    _d_msrp_lbl = (
        alt.Chart(pl.DataFrame({"date": [date(2026, 9, 3)], "y": [PS5_DE_MSRP + 350], "t": ["定価 55,000円"]}).to_pandas())
        .mark_text(align="left", fontSize=10.5, fontWeight="bold", color="#DC2626")
        .encode(x=alt.X("date:T", scale=_dx_scale), y=alt.Y("y:Q", scale=_dy_scale), text="t:N")
    )

    _d_events_pl = pl.DataFrame(
        {
            "date": [date(2026, 10, 27), date(2026, 11, 19), date(2026, 12, 11), date(2026, 12, 23), date(2026, 12, 26)],
            "y": [54550, 47200, 57400, 59750, 51400],
            "label": ["10/27 最高54,000円", "11/19 GTA6・黒発売", "12/11 定価突破", "12/23 ピーク58,800円", "12/26 白中央値54,000円へ急落"],
            "side": ["center", "center", "right", "right", "right"],
        }
    )

    _d_ev_rules = (
        alt.Chart(_d_events_pl.to_pandas())
        .mark_rule(color="#9CA3AF", strokeDash=[2, 2], opacity=0.7)
        .encode(x=alt.X("date:T", scale=_dx_scale))
    )

    _d_ev_text_c = (
        alt.Chart(_d_events_pl.filter(pl.col("side") == "center").to_pandas())
        .mark_text(fontSize=9.5, fontWeight="bold", color="#374151", align="center")
        .encode(x=alt.X("date:T", scale=_dx_scale), y=alt.Y("y:Q", scale=_dy_scale), text="label:N")
    )

    _d_ev_text_r = (
        alt.Chart(_d_events_pl.filter(pl.col("side") == "right").to_pandas())
        .mark_text(fontSize=9.5, fontWeight="bold", color="#374151", align="right", dx=-4)
        .encode(x=alt.X("date:T", scale=_dx_scale), y=alt.Y("y:Q", scale=_dy_scale), text="label:N")
    )

    chart_daily_price = (
        (_band + _d_msrp + _d_msrp_lbl + _d_ev_rules + _d_lines + _d_ev_text_c + _d_ev_text_r)
        .properties(
            width=660,
            height=360,
            title="日次 新品買取価格推移：白 CFI-2200B01 vs 黒 CFI-2200B02S（2026-09-01〜12-27）",
        )
    )

    # 2. 前年比較チャート（2024・2025・2026年 11月中旬〜12月末、yweek=47〜52）
    _yoy_pd = ps5_yoy_dec_df.filter(pl.col("yweek") >= 47).to_pandas()

    _yoy_lines = (
        alt.Chart(_yoy_pd)
        .mark_line(point=alt.OverlayMarkDef(size=75), strokeWidth=2.6)
        .encode(
            x=alt.X("yweek:O", title="年内週番号（yweek: 47≒11月中旬 〜 52≒12月下旬）", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("units:Q", title="PS5 週間販売台数（台）", scale=alt.Scale(domain=[0, 56000]), axis=alt.Axis(format=",.0f")),
            color=alt.Color(
                "year_str:N",
                title="年",
                scale=alt.Scale(domain=["2024", "2025", "2026"], range=["#94A3B8", "#3B82F6", "#E11D48"]),
                legend=alt.Legend(orient="bottom", direction="horizontal"),
            ),
            tooltip=[
                alt.Tooltip("year_str:N", title="年"),
                alt.Tooltip("report_date:T", title="集計日", format="%Y-%m-%d"),
                alt.Tooltip("yweek:O", title="週番号"),
                alt.Tooltip("units:Q", title="PS5週販(台)", format=","),
            ],
        )
    )

    _yoy_labels = (
        alt.Chart(_yoy_pd[_yoy_pd["year_str"] == "2026"])
        .mark_text(dy=-12, fontSize=10, fontWeight="bold", color="#BE123C")
        .encode(x="yweek:O", y="units:Q", text=alt.Text("units:Q", format=","))
    )

    chart_yoy_dec = (
        (_yoy_lines + _yoy_labels)
        .properties(
            width=660,
            height=300,
            title="PS5 年末週次販売台数の前年比較（2024年 vs 2025年 vs 2026年・第47〜52週）",
        )
    )

    # 3. 2026-12-27 時点の主要店舗別 白黒買取価格比較表
    _q_white = buyback_quotes_latest_df.filter(pl.col("model") == "CFI-2200B01 (白)").select(
        "shop", pl.col("price").alias("白_CFI-2200B01(円)"), pl.col("note").alias("白_備考")
    )
    _q_black = buyback_quotes_latest_df.filter(pl.col("model") == "CFI-2200B02S (黒)").select(
        "shop", pl.col("price").alias("黒_CFI-2200B02S(円)")
    )
    _quotes_compare_df = (
        _q_white.join(_q_black, on="shop", how="full", coalesce=True)
        .with_columns(
            (pl.col("黒_CFI-2200B02S(円)") - pl.col("白_CFI-2200B01(円)")).alias("黒-白差額(円)")
        )
        .sort(["白_CFI-2200B01(円)", "黒_CFI-2200B02S(円)"], descending=True, nulls_last=True)
        .rename({"shop": "買取店舗"})
    )

    mo.vstack(
        [
            chart_daily_price,
            chart_yoy_dec,
            mo.md("#### 2026年12月27日時点 主要買取店の新品買取価格一覧（定価 55,000円との比較）"),
            mo.ui.table(_quotes_compare_df, selection=None, page_size=25),
        ]
    )


@app.cell(hide_code=True)
def md_section5_conclusion():
    mo.md(r"""
    ---

    ## 5. 考察・限界と今後の注目点（および `gamedata` ライブラリ実装内容）

    ### 5.1 相関の背後にあるメカニズム
    今回の調査から、直近3ヶ月のPS5販売台数とPS5 DE日本語版の新品買取価格の間には、**「海外向け需要・脱獄（Jailbreak）需要を背景とした買取価格上昇 → 定価（55,000円）接近・突破による転売／ポイント還元アービトラージの成立 → 店頭・ECからのPS5 DE集中購入（週販急増）」** という経路が強く作用していた可能性が高い。
    - 特に12/13週・12/20週の急増は、①PS5 DE比率が **99.5%** へ極端に偏っていること、②前年同週比 **1.8〜2.0倍** という通常の年末商戦から逸脱した水準であること、③大型PS5タイトルの発売がないこと、④ちょうど買取価格が定価55,000円を突破したタイミングと重なること、の4点が揃っており、**純粋なゲーム実需だけでは説明し難い**。
    - 一方で **11/22週（41,472台）** は買取価格が定価割れのまま急増しており、**『GTA VI』＋『ミッドナイトブラック』による純粋な実需スパイク** と、**12月中旬の買取高騰主導のスパイク** が混在していた点が、全週相関（$r = +0.570$）と11/22除外相関（$r = +0.794$）の差として鮮明に表れた。

    ### 5.2 分析上の限界と留意点
    1. **サンプル数の制約**：直近3ヶ月は週次13観測点（$n=13$）であり、1〜2週の外れ値の影響を受けやすい。ただし6ヶ月（$n=25$）へ拡張した重回帰でも有意性（$p = 0.011$）が維持されており、頑健性は確認できている。
    2. **ファミ通ログのモデル合算**：ファミ通週販では「PS5 DE」の内訳として白（CFI-2200B01）と黒（CFI-2200B02S）が合算集計されている。また9/20週・10/11週は `database/update/logs/` に生ログが存在しないためDE単独相関は12週ベースである。
    3. **製造時期による二重相場**：12月下旬以降、白モデルでは「2026年9月以前製造」と「2026年10月以降製造」で買取条件（減額・不可）が分岐しており、代表値（最高値・中央値）が新ロットの実勢買取価格を上振れ評価している可能性がある。
    4. **交絡要因**：ECセール（ブラックフライデー・楽天スーパーSALE・年末ポイント還元）や為替変動（円安）は、販売台数と買取価格の双方を同時に押し上げる共通要因になり得る。

    ### 5.3 今後の週販ウォッチポイント
    - **12/27週（次回公表分）**：12/21〜24にかけて白・黒ともに最高値圏（57,000〜58,800円）にあったため、**週販は引き続き3万台前後の高水準を維持する可能性が高い**。
    - **2027年1月以降**：12/25〜26に白モデルの中央値が **54,000円（定価割れ）へ急落** かつ「10月以降製造版」の減額・不可が広がったため、**白モデルのアービトラージ需要が剥落して週販が急反落するリスク** がある。一方、黒モデル（中央値56,100円）の高止まりが続くかどうかが、1月のPS5 DE下支え要因として注目される。

    ---

    ### 5.4 `gamedata` ライブラリへ実装済みの汎用関数
    以下の2関数を `gamedata` ライブラリへ汎用実装・エクスポートおよびカタログ登録し、本ノートブックの `load_buyback_and_sku` セルから直接呼び出す形へ移行済み。

    1. **`g.load_famitsu_sku_logs(log_dir=None, *, hw=None, begin=None, end=None)`**（`src/gamedata/famitsu_logs.py`）
       - `database/update/logs/` 配下の `.log` / `.txt` から末尾の『集計期間は...』注記を用いて `begin_date`・`report_date`・`period_date` を厳密照合し、全ハード（`NS2`, `NSW`, `PS5`, `PS4`, `XSX`）のSKU別週販・累計・ハード内構成比（`sku_share_pct`）を long 形式 DataFrame で返す。
    2. **`g.aggregate_daily_to_famitsu_weekly(daily_df, date_col="date", value_cols=None, *, group_by=None, aggs=("mean", "max", "min", "last"))`**（`src/gamedata/util.py`）
       - 任意の日次外部データ（買取価格・為替・EC価格指数等）をファミ通週次カレンダー（月〜日、末尾日曜=`report_date`）へ集計し、`hard_sales_all_df` と直接 `join` 可能にするユーティリティ。`group_by` や複数統計量（`mean`/`median`/`max`/`min`/`first`/`last`/`sum`/`std`）に対応。
    """)


if __name__ == "__main__":
    app.run()
