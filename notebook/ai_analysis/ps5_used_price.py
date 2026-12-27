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
def md_executive_summary(kpi):
    mo.md(f"""
    # PS5販売動向 × PS5 DE日本語版 新品買取価格 相関調査レポート

    **調査基準日**: 2026年12月27日 ／ **販売データ最新週**: {kpi['latest_sales_date']} 週（ファミ通週販） ／ **対象期間**: 直近3ヶ月（13週：2026年9月21日〜12月20日、頑健性検証用に直近6ヶ月25週も併用）

    ---

    ## 調査の要約

    1. **結論：PS5週販とPS5 DE日本語版（CFI-2200B01）の新品買取価格の正の連動は、直近6ヶ月データ（25週）ではおおむね支持される一方、直近3ヶ月（13週）単独では外れ週の扱いやモデル仕様・自己相関への依存が大きく頑健とは言い切れない。**
       - 直近3ヶ月（全13週）の単純相関は白モデル最高買取価格で **Pearson $r = {kpi['r_all']:+.3f}$ ($p = {kpi['p_all']:.4f}$)** だが、主要12店中央値（$p = 0.096$）・Spearman順位相関（$\\rho = 0.40, p = 0.17$）・自己相関補正後の $p$ 値（$p \\approx {kpi['p_3m_eff']:.3f}$）では有意性が保たれない。
       - **11/22週（GTA VI＆新色発売週：41,472台）** を除外すると **$r = {kpi['r_ex1']:+.3f}$ ($p = {kpi['p_ex1']:.4f}$)**、さらに11/29週も除外（事後選択）すると **$r = {kpi['r_ex2']:+.3f}$** へ上昇する。ただし3ヶ月データではPS5買取価格と直接無関係な **Switch 2週販とも $r = {kpi['r_ns2_3m']:+.2f}$ ($p = {kpi['p_ns2_3m']:.4f}$)** の高い相関が出るため、年末商戦などの共通要因を完全には切り分けられない。
       - 6ヶ月データ（25週）では単純相関 **$r = {kpi['r_6m']:+.3f}$**、前週差（GTA VI 2週除外）でも **$r = {kpi['r_6m_fd']:+.3f}$ ($p = {kpi['p_6m_fd']:.4f}$)** と正の連動が支持される。重回帰16仕様（トレンド入り）でも6ヶ月では10/16仕様（GTA VI 2週調整では8/8仕様）が有意となる一方、3ヶ月単独では6/16仕様に留まる。
       - 推定感応度は **買取価格 +1,000円あたり約+1,000〜+4,000台（トレンド入り16仕様のうちGTA VI調整仕様で +977〜+4,012台、仕様により変動）**。また、ラグ分析でも価格の先行性は有意ではなく、**「買取価格上昇が販売を増やした」という因果の向きは本データからは確定できない**。

    2. **PS5販売の94〜99.5%は「デジタル・エディション（DE）」が占有しており、12月中旬の再急増と買取価格の定価（55,000円）突破が同時期に発生している。**
       - 2026年4月のPS5値上げ（+17,000円）で日本語専用DEのみ **定価55,000円に据え置かれた** 結果、直近3ヶ月のPS5販売に占めるDE比率は93.8〜99.5%に達する。
       - 11月下旬のピーク後に12/06週（23,341台）まで一度減速したのち、大型PS5ソフト不在の **12/13週（{kpi['dec13_units']:,}台・DE比率{kpi['dec13_de_share']:.1f}%）** および **12/20週（{kpi['dec20_units']:,}台・DE比率{kpi['dec20_de_share']:.1f}%）** へ再び大きく増加（2025年同週比1.82〜2.02倍、ただし水準自体は2023年12月や2024年12/8週を下回る）。ちょうど12月11日に買取価格が定価55,000円を突破し、**{kpi['white_peak_date']} に最高 {kpi['white_peak_top']:,}円（主要12店中央値 {kpi['white_peak_med']:,}円）** へ到達した局面と重なっている。

    3. **最新シグナル（12/25〜12/27）：白モデルの急落と「白黒分岐」が年明けの反落リスクを示唆。**
       - 白モデル（CFI-2200B01）は12/25〜26に主要12店中央値が **{kpi['white_peak_med']:,}円 → {kpi['white_latest_med']:,}円（-3,700円・定価割れ）** へ急落。複数店で **「2026年10月以降製造版は減額（例：買取BASE 53,500円）または買取不可」** の選別が継続している。
       - 一方、11/19発売の黒モデル（ミッドナイトブラック CFI-2200B02S）は12/27時点でも **最高 {kpi['black_latest_top']:,}円・中央値 {kpi['black_latest_med']:,}円** と定価超えを維持しており、白黒で相場が明確に分岐している。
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
    from statsmodels.stats.stattools import durbin_watson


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


    def _autocorr_adj_p(x, y) -> tuple[float, float, float]:
        """Bretherton et al. (1999) の有効標本数 N_eff による自己相関補正 p 値（小標本では目安）。"""
        _r, _ = sp.stats.pearsonr(x, y)
        _n = len(x)
        # バイアス付き標本自己相関（小標本で過剰発散を抑える標準定義）
        _xc = x - x.mean()
        _yc = y - y.mean()
        _r1x = float((_xc[:-1] @ _xc[1:]) / (_xc @ _xc))
        _r1y = float((_yc[:-1] @ _yc[1:]) / (_yc @ _yc))
        _neff = _n * (1.0 - _r1x * _r1y) / (1.0 + _r1x * _r1y)
        _df_eff = max(_neff - 2.0, 1.0)
        _t = _r * ( _df_eff / max(1.0 - _r * _r, 1e-12) ) ** 0.5
        _p_eff = float(2.0 * sp.stats.t.sf(abs(_t), _df_eff))
        return float(_r), float(_neff), _p_eff


    _ex_nov22 = ps5_3m_df.filter(pl.col("report_date") != date(2026, 11, 22))
    _ex_gta2w = ps5_3m_df.filter(~pl.col("report_date").is_in([date(2026, 11, 22), date(2026, 11, 29)]))

    corr_summary_df = pl.DataFrame(
        [
            _corr_row("直近3ヶ月 全13週 (9/27〜12/20)", ps5_3m_df, "white_top_mean", "units"),
            _corr_row("直近3ヶ月 全13週 (9/27〜12/20)", ps5_3m_df, "white_med_mean", "units"),
            _corr_row("直近3ヶ月 PS5 DE単独 (ログ取得12週)", ps5_3m_df, "white_top_mean", "ps5_de"),
            _corr_row("直近3ヶ月 11/22(GTA VI・新色週)除外", _ex_nov22, "white_top_mean", "units"),
            _corr_row("直近3ヶ月 11/22(GTA VI・新色週)除外", _ex_nov22, "white_med_mean", "units"),
            _corr_row("直近3ヶ月 11/22・11/29(GTA VI 2週)除外 ※事後的", _ex_gta2w, "white_top_mean", "units"),
            _corr_row("直近3ヶ月 11/22・11/29(GTA VI 2週)除外 ※事後的", _ex_gta2w, "white_med_mean", "units"),
            _corr_row("【参考】直近6ヶ月 全25週 (7/5〜12/20)", ps5_6m_df, "white_top_mean", "units"),
            _corr_row("【参考】直近6ヶ月 全25週 (7/5〜12/20)", ps5_6m_df, "white_med_mean", "units"),
        ]
    )

    # 頑健性チェック（自己相関補正・直線トレンド除去・前週差・12月除外・Switch 2 プラセボ）
    def _robustness_metrics(df: pl.DataFrame, begin_dt: date) -> dict:
        _x = df["white_top_mean"].to_numpy()
        _y = df["units"].to_numpy()
        _r_raw, _p_raw = sp.stats.pearsonr(_x, _y)
        _, _neff, _p_eff = _autocorr_adj_p(_x, _y)
        _t = pl.int_range(0, len(_x), eager=True).to_numpy()
        _rx = _x - (_x.mean() + sp.stats.linregress(_t, _x).slope * (_t - _t.mean()))
        _ry = _y - (_y.mean() + sp.stats.linregress(_t, _y).slope * (_t - _t.mean()))
        _r_dt, _p_dt = sp.stats.pearsonr(_rx, _ry)

        _diff = (
            df.sort("report_date")
            .with_columns(
                pl.col("units").diff().alias("du"),
                pl.col("white_top_mean").diff().alias("dp"),
            )
            .drop_nulls(["du", "dp"])
            .filter(~pl.col("report_date").is_in([date(2026, 11, 22), date(2026, 11, 29)]))
        )
        _r_fd, _p_fd = sp.stats.pearsonr(_diff["dp"].to_numpy(), _diff["du"].to_numpy())

        _ns2 = (
            hard_sales_all_df
            .filter((pl.col("hw") == "NS2") & (pl.col("report_date") >= begin_dt))
            .select(["report_date", pl.col("units").alias("ns2_units")])
            .join(white_weekly_df.select(["report_date", "white_top_mean"]), on="report_date", how="left")
            .drop_nulls(["ns2_units", "white_top_mean"])
            .sort("report_date")
        )
        _r_pl, _p_pl = sp.stats.pearsonr(_ns2["white_top_mean"].to_numpy(), _ns2["ns2_units"].to_numpy())
        return {
            "r_raw": _r_raw,
            "p_raw": _p_raw,
            "neff": _neff,
            "p_eff": _p_eff,
            "r_dt": _r_dt,
            "p_dt": _p_dt,
            "n_fd": len(_diff),
            "r_fd": _r_fd,
            "p_fd": _p_fd,
            "r_pl": _r_pl,
            "p_pl": _p_pl,
        }


    _rob3 = _robustness_metrics(ps5_3m_df, date(2026, 9, 27))
    _rob6 = _robustness_metrics(ps5_6m_df, date(2026, 7, 5))

    # 12月・GTA VI 2週を除いた9〜11月（n=8）
    _pre_dec_ex = ps5_3m_df.filter(
        (pl.col("report_date") < date(2026, 12, 1))
        & (~pl.col("report_date").is_in([date(2026, 11, 22), date(2026, 11, 29)]))
    )
    _r_pre_dec, _p_pre_dec = sp.stats.pearsonr(
        _pre_dec_ex["white_top_mean"].to_numpy(), _pre_dec_ex["units"].to_numpy()
    )

    robustness_corr_df = pl.DataFrame(
        [
            {
                "検証項目（白モデル最高買取価格・週平均）": "元の単純相関 (Pearson r / p)",
                "直近3ヶ月 (n=13)": f"r={_rob3['r_raw']:+.2f}, p={_rob3['p_raw']:.3f}",
                "直近6ヶ月 (n=25)": f"r={_rob6['r_raw']:+.2f}, p={_rob6['p_raw']:.4f}",
            },
            {
                "検証項目（白モデル最高買取価格・週平均）": "自己相関補正 p値（有効標本数 N_eff による目安）",
                "直近3ヶ月 (n=13)": f"p={_rob3['p_eff']:.3f} (N_eff≈{_rob3['neff']:.1f})",
                "直近6ヶ月 (n=25)": f"p={_rob6['p_eff']:.3f} (N_eff≈{_rob6['neff']:.1f})",
            },
            {
                "検証項目（白モデル最高買取価格・週平均）": "直線トレンド除去後の相関",
                "直近3ヶ月 (n=13)": f"r={_rob3['r_dt']:+.2f}, p={_rob3['p_dt']:.3f}",
                "直近6ヶ月 (n=25)": f"r={_rob6['r_dt']:+.2f}, p={_rob6['p_dt']:.3f}",
            },
            {
                "検証項目（白モデル最高買取価格・週平均）": "前週差（11/22・11/29週除外）",
                "直近3ヶ月 (n=13)": f"r={_rob3['r_fd']:+.2f}, p={_rob3['p_fd']:.3f} (n={_rob3['n_fd']})",
                "直近6ヶ月 (n=25)": f"r={_rob6['r_fd']:+.2f}, p={_rob6['p_fd']:.3f} (n={_rob6['n_fd']})",
            },
            {
                "検証項目（白モデル最高買取価格・週平均）": "12月およびGTA VI 2週を除外（9月下旬〜11月中旬）",
                "直近3ヶ月 (n=13)": f"r={_r_pre_dec:+.2f}, p={_p_pre_dec:.3f} (n={len(_pre_dec_ex)})",
                "直近6ヶ月 (n=25)": "—",
            },
            {
                "検証項目（白モデル最高買取価格・週平均）": "【プラセボ検証】Switch 2 (NS2) 週販との相関",
                "直近3ヶ月 (n=13)": f"r={_rob3['r_pl']:+.2f}, p={_rob3['p_pl']:.4f}",
                "直近6ヶ月 (n=25)": f"r={_rob6['r_pl']:+.2f}, p={_rob6['p_pl']:.4f}",
            },
        ]
    )

    # ラグ相関分析（lag < 0: 買取価格が先行, lag == 0: 同時点, lag > 0: 販売台数が先行）
    _price_map = {
        _r["report_date"]: (_r["white_top_mean"], _r["white_med_mean"])
        for _r in white_weekly_df.iter_rows(named=True)
    }

    # 各ラグで共通の週に揃えた標本（3ヶ月・GTA VI 2週除外, n=10）も併記
    _common_ex2w = [
        _r
        for _r in ps5_3m_df.iter_rows(named=True)
        if _r["report_date"] not in (date(2026, 11, 22), date(2026, 11, 29))
        and all((_r["report_date"] + timedelta(days=7 * _lg)) in _price_map for _lg in (-2, -1, 0, 1, 2))
    ]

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

        _xc = [_price_map[_r["report_date"] + timedelta(days=7 * _lag)][0] for _r in _common_ex2w]
        _yc = [_r["units"] for _r in _common_ex2w]
        _r_cm, _p_cm = sp.stats.pearsonr(_xc, _yc)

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
                f"共通標本(n={len(_common_ex2w)},GTA2週除)_r": round(float(_r_cm), 3),
                f"共通標本(n={len(_common_ex2w)},GTA2週除)_p": round(float(_p_cm), 4),
            }
        )
    lag_corr_df = pl.DataFrame(_lag_rows)

    # 重回帰分析（OLS + Durbin-Watson + HAC標準誤差 + VIF）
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
        _hac = _res.get_robustcov_results(cov_type="HAC", maxlags=2)
        _dw = float(durbin_watson(_res.resid))
        # 価格列の VIF
        _vif = None
        if include_trend:
            _r2_p = sm.OLS(_X[:, 1], sm.add_constant(_X[:, 2:])).fit().rsquared
            _vif = round(float(1.0 / max(1.0 - _r2_p, 1e-12)), 2)
        _params = dict(zip(["const"] + _cols, _res.params))
        _pvals = dict(zip(["const"] + _cols, _res.pvalues))
        _hac_pvals = dict(zip(["const"] + _cols, _hac.pvalues))
        return {
            "モデル": model_name,
            "n": len(_d),
            "価格+1,000円あたり増分(台)": round(_params[price_col] * 1000, 0),
            "価格p値(通常)": round(float(_pvals[price_col]), 4),
            "価格p値(HAC)": round(float(_hac_pvals[price_col]), 4),
            "DW": round(_dw, 2),
            "VIF(価格)": _vif,
            "トレンドt p値": round(float(_pvals["t"]), 4) if include_trend else None,
            "調整済R²": round(float(_res.rsquared_adj), 3),
        }


    ols_summary_df = pl.DataFrame(
        [
            _fit_ols_row("3ヶ月: 最高値 + GTA6(11/22)", ps5_3m_df, "white_top_mean", [date(2026, 11, 22)], False),
            _fit_ols_row("3ヶ月: 最高値 + GTA6(11/22) + トレンドt", ps5_3m_df, "white_top_mean", [date(2026, 11, 22)], True),
            _fit_ols_row("3ヶ月: 最高値 + GTA6(2週) + トレンドt", ps5_3m_df, "white_top_mean", [date(2026, 11, 22), date(2026, 11, 29)], True),
            _fit_ols_row("3ヶ月: 中央値 + GTA6(11/22) + トレンドt", ps5_3m_df, "white_med_mean", [date(2026, 11, 22)], True),
            _fit_ols_row("6ヶ月: 中央値 + GTA6(11/22) + トレンドt", ps5_6m_df, "white_med_mean", [date(2026, 11, 22)], True),
            _fit_ols_row("6ヶ月: 最高値 + GTA6(2週) + トレンドt", ps5_6m_df, "white_top_mean", [date(2026, 11, 22), date(2026, 11, 29)], True),
        ]
    )

    # 16仕様グリッド検証（価格2通り × GTAダミー4通り × 12月ダミー有無、トレンドt入り）
    _grid_rows = []
    _all_gta_coefs = []
    for _wlabel, _bdf in [("直近3ヶ月 (n=13)", ps5_3m_df), ("直近6ヶ月 (n=25)", ps5_6m_df)]:
        _gd = (
            _bdf.sort("report_date")
            .with_row_index("t")
            .with_columns(
                (pl.col("report_date") == date(2026, 11, 22)).cast(pl.Float64).alias("d_1122"),
                (pl.col("report_date") == date(2026, 11, 29)).cast(pl.Float64).alias("d_1129"),
                (pl.col("report_date").is_in([date(2026, 11, 22), date(2026, 11, 29)])).cast(pl.Float64).alias("d_gta2w"),
                (pl.col("report_date") >= date(2026, 12, 1)).cast(pl.Float64).alias("d_dec"),
            )
        )
        _sig_all = 0
        _sig_gta2 = 0
        _coefs_w = []
        for _pcol in ["white_top_mean", "white_med_mean"]:
            for _gmode, _gcols in [("none", []), ("11/22", ["d_1122"]), ("2w_shared", ["d_gta2w"]), ("2w_sep", ["d_1122", "d_1129"])]:
                for _dflag in [False, True]:
                    _cols = [_pcol, "t"] + _gcols + (["d_dec"] if _dflag else [])
                    _res = sm.OLS(_gd["units"].to_numpy(), sm.add_constant(_gd.select(_cols).to_numpy())).fit()
                    _pv = float(_res.pvalues[1])
                    _ck = float(_res.params[1] * 1000.0)
                    if _pv < 0.05:
                        _sig_all += 1
                        if _gmode in ("2w_shared", "2w_sep"):
                            _sig_gta2 += 1
                    if _gmode != "none":
                        _coefs_w.append(_ck)
                        _all_gta_coefs.append(_ck)
        _grid_rows.append(
            {
                "対象期間": _wlabel,
                "全16仕様でp<0.05": f"{_sig_all} / 16",
                "うちGTA VI 2週調整でp<0.05": f"{_sig_gta2} / 8",
                "感応度レンジ(GTA調整仕様・台/+1,000円)": f"{min(_coefs_w):+,.0f} 〜 {max(_coefs_w):+,.0f}",
            }
        )
    ols_grid_summary_df = pl.DataFrame(_grid_rows)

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
        "r_6m": round(_rob6["r_raw"], 3),
        "p_6m_fd": round(_rob6["p_fd"], 4),
        "r_6m_fd": round(_rob6["r_fd"], 3),
        "r_ns2_3m": round(_rob3["r_pl"], 2),
        "p_ns2_3m": round(_rob3["p_pl"], 4),
        "p_3m_eff": round(_rob3["p_eff"], 3),
    }
    return (
        corr_summary_df,
        kpi,
        lag_corr_df,
        ols_grid_summary_df,
        ols_summary_df,
        ps5_yoy_dec_df,
        robustness_corr_df,
    )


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

    ## 3. 相関分析・頑健性検証・ラグ分析・重回帰分析

    ### 3.1 相関係数・散布図と頑健性検証（自己相関・トレンド除去・前週差・プラセボ）
    - **直近3ヶ月 全13週の有意性は脆弱である**: 白モデル最高買取価格（週平均）との単純相関は **Pearson $r = +0.570$ ($p = 0.0422$)** だが、主要12店中央値では $p = 0.0963$、最高値でも Spearman 順位相関は $\rho = +0.401$ ($p = 0.1744$) と有意ではない。さらに、週次データの自己相関を有効標本数で補正した $p$ 値でも3ヶ月単独では有意性が保たれない（直線トレンド除去後は $r = +0.03, p = 0.93$）。
    - **外れ週の扱いによる感度**: 散布図で大きく上方へ外れる **11/22週（41,472台）** は『GTA VI』＋新色ミッドナイトブラックの発売週という明確なイベント要因があり、この1週を除くと **$r = +0.794$ ($p = 0.0020$)** となる。一方、発売翌週（11/29）まで除いた **$r = +0.905$** は事後的な除外選択にあたる点に留意が必要である。
    - **6ヶ月データでの支持とプラセボ検証**: 6ヶ月（25週）へ拡張すると単純相関は $r = +0.731$ ($p < 0.0001$)、GTA VI 2週を除いた前週差でも **$r = +0.538$ ($p = 0.0098$)** となり、正の連動はおおむね支持される（また3ヶ月データから12月とGTA VI 2週を除いた9〜11月でも $r = +0.87, p = 0.005, n=8$）。ただし、PS5の買取価格とは直接無関係なはずの **Switch 2（NS2）週販も同3ヶ月で $r = +0.80$ ($p = 0.001$)** と強く相関しており、年末商戦などの共通要因が水準相関へ混入している疑いが強い。

    ### 3.2 重回帰（OLS）の仕様感度・自己相関（DW/HAC）・多重共線性（VIF）
    単一モデルの $p$ 値に依存せず頑健性を確認するため、時間トレンド $t$ を含めた **16通りの仕様**（価格指標2通り × GTA VIダミー4通り〔なし／11/22のみ／2週共通／2週個別〕× 12月ダミー有無）を3ヶ月・6ヶ月それぞれで推定した。
    - **仕様による結果の揺れ**: 価格係数が $p < 0.05$ となったのは **3ヶ月で 6/16仕様**（GTA VI 2週調整では 6/8仕様）、**6ヶ月で 10/16仕様**（GTA VI 2週調整では 8/8仕様）。3ヶ月単独の $p = 0.040$ は不安定で、ダミーを11/22のみにすると最高値 $p = 0.17$・中央値 $p = 0.20$ となり有意性を失う。
    - **残差の自己相関と多重共線性**: 6ヶ月モデル（中央値＋11/22＋$t$）は通常 $p = 0.011$ だが残差の自己相関が強く（**Durbin-Watson = 0.84**）、HAC標準誤差（Newey-West）での確認が必要である。また価格と時間トレンド $t$ の重なりが大きい（**VIF ≈ 4〜6**）ため、**「トレンド項が非有意だから季節性ではない」とは断定できない**（実際に3ヶ月中央値モデルでは逆にトレンドが有意 $p = 0.020$、価格が非有意 $p = 0.20$ となる）。
    - **感応度の幅**: トレンド入り16仕様のうち GTA VI を調整した仕様全体では、買取価格 +1,000円あたりの週販増分は **約+1,000〜+4,000台（実測 +977〜+4,012台）** と仕様により大きく変動する。

    ### 3.3 ラグ相関分析（因果の向きは未確定）
    - 各ラグで同じ週を使うように標本を揃えた場合（3ヶ月・GTA VI 2週除外、$n = 10$）でも、**買取価格が先行するラグは有意ではない**（`lag = -2w`: $r = +0.14, p = 0.70$、`lag = -1w`: $r = +0.39, p = 0.27$）。一方、同週（`lag = 0w`: $r = +0.88$）や **販売が1週先行するラグ（`lag = +1w`: $r = +0.93$）** が最大となる（6ヶ月でも最大は `lag = +1w` の $r = +0.83$）。
    - したがって、ラグ分析は **「買取価格上昇 → 販売増」という一方向の因果を裏付けてはいない**。同時に、買取価格は週ごとの自己相関が非常に強く隣り合うラグの相関が連動して高くなるため、**逆に「販売増が買取価格を動かした」とも断定できない**。因果の向きは統計データだけでは未確定である。
    """)


@app.cell(hide_code=True)
def view_correlation_and_lag(
    PS5_DE_MSRP,
    corr_summary_df,
    kpi,
    lag_corr_df,
    ols_grid_summary_df,
    ols_summary_df,
    ps5_3m_df,
    robustness_corr_df,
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
        "共通標本n=10（GTA2週除外）",
    ]
    _common_r_col = [c for c in lag_corr_df.columns if c.startswith("共通標本") and c.endswith("_r")][0]
    _lag_long = (
        lag_corr_df.select(
            "lag_weeks",
            "解釈",
            pl.col("全週_最高値r").alias("全13週（最高買取価格）"),
            pl.col("11/22除外_最高値r").alias("11/22除外（最高買取価格）"),
            pl.col(_common_r_col).alias("共通標本n=10（GTA2週除外）"),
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
            y=alt.Y("r:Q", title="Pearson 相関係数 r", scale=alt.Scale(domain=[0, 1.05])),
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
            mo.md("#### 頑健性検証（自己相関補正・トレンド除去・前週差・Switch 2 プラセボ）"),
            mo.ui.table(robustness_corr_df, selection=None, page_size=10),
            chart_lag,
            mo.md("#### 重回帰分析（OLS）：通常p値・HAC p値・DW・VIF"),
            mo.ui.table(ols_summary_df, selection=None, page_size=10),
            mo.md("#### 重回帰16仕様グリッド要約（価格2通り × GTA VIダミー4通り × 12月ダミー有無、トレンド入り）"),
            mo.ui.table(ols_grid_summary_df, selection=None, page_size=5),
        ]
    )


@app.cell(hide_code=True)
def md_section4_deep_dive():
    mo.md(r"""
    ---

    ## 4. 12月急騰の構造分解：前年比較・日次推移・白黒モデルの分岐

    ### 4.1 2026年12月中旬の再増加は「時期の動き」が特徴的（販売水準自体は過去年を上回らない）
    - **販売水準の比較**: 2023年12月は毎週 **4.1万〜4.4万台**（43,946 → 44,166 → 42,316 → 40,971 → 40,972台）、2024年も12/08週に **50,365台** を記録しており、2026年12月の **3.5万〜3.8万台** は年末商戦の水準そのものとして突出しているわけではない。
    - **時期（波形）の比較**: 一方で特徴的なのは **12月中旬に再び大きく増えた動き** である。**2025年**は11/23週（PS5 DE日本語版発売：36,983台）をピークに、12月は **25,240台 → 18,912台 → 19,307台** へと減衰していた（2024年も12/08週ピーク後に12/15週は21,574台へ急減）。これに対し **2026年**は、11/22週（GTA VI＋新色黒発売：41,472台）のあと一度 28,169台 → 23,341台 へ落ち着いたにもかかわらず、**12/13週に38,253台（2025年同週比 2.02倍）・12/20週に35,230台（同 1.82倍）へと再反発**した。
    - しかもこの2週間は、PS5通常版（56台→47台）・PS5 Pro（127台→142台）が極小に留まる一方、**PS5 DEだけが 38,070台→35,041台（PS5全体の99.5%）** を占めている。

    ### 4.2 日次買取価格の急騰と「12/25 白モデル急落・黒モデル高止まり」の分岐
    - **日次推移（下図）**を見ると、白モデル（CFI-2200B01）は **12/11に定価55,000円を突破** し、**12/23に最高58,800円（主要12店中央値57,700円）** のピークをつけた後、**12/25〜26のわずか2日間で中央値54,000円（-3,700円・定価割れ）へ急落** した。
    - 複数の買取店で **「2026年10月以降製造版は減額（例：買取BASE 55,800円→53,500円）または買取不可」** の条件が明記されており、製造ロット（初期搭載ファームウェア）による査定選別が顕在化している。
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

    _dy_scale = alt.Scale(domain=[46000, 61000], zero=False)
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
            "date": [
                date(2026, 9, 29),
                date(2026, 10, 27),
                date(2026, 11, 19),
                date(2026, 12, 3),
                date(2026, 12, 11),
                date(2026, 12, 23),
                date(2026, 12, 26),
            ],
            "y": [52000, 54550, 47100, 56000, 57600, 59850, 51300],
            "label": [
                "9/29 Relapse公開",
                "10/27 第1波ピーク54,000円",
                "11/19 GTA6・黒発売",
                "12/03 FW14.40",
                "12/11 定価突破",
                "12/23 ElNino・58,800円",
                "12/26 白中央値54,000円へ急落",
            ],
            "side": ["center", "center", "center", "right", "right", "right", "right"],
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
            height=370,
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
def md_section5_causal_timeline():
    mo.md(r"""
    ---

    ## 5. 買取価格「2つの波（10月後半 vs 12月）」の周辺事象タイムラインと背景仮説

    日次チャートに表れた **① 10月後半の上昇 → 11月の下落・沈静化** と **② 12月の再急騰（定価55,000円突破）→ 12/25の白モデル急落** について、海外・国内のPS5 Jailbreak動向、ソニーのファームウェア配信履歴、為替相場、店頭需給の周辺事象を時系列で整理した。なお、6.1節のとおり **因果の向きや各要因の寄与割合は本データのみからは確定できず、以下は時期的な重なりに基づく背景仮説の整理** である。

    ### 5.1 買取価格推移 × Jailbreak・FW・市況 対照タイムライン（2026年9月〜12月）

    | 時期 | 白モデル相場<br>（最高／12店中央値） | 技術（Jailbreak・FW）・市況の主な出来事 | 相場局面との重なり・解釈（仮説） |
    | :--- | :--- | :--- | :--- |
    | **9/16** | 48,500円／48,200円 | ソニーが **FW 14.00** を配信。以降の工場出荷分（おおむね**2026年10月以降製造ロット**）から順次 FW 14系搭載へ移行する境界線になる。 | 後の「製造時期による二重相場（9月以前 vs 10月以降）」の起点になり得る節目。 |
    | **9/29** | 50,600円／50,000円 | 開発者 `ntfargo` らが WebKit/カーネル系エクスプロイト **「Relapse」** を公開（対応 **FW 7.00〜13.60**）。 | 買取相場が5万円の大台を超え、第1波の上昇が始まった時期と一致。 |
    | **10/21〜27** | **54,000円／53,450円**<br>（第1波ピーク） | `Relapse` の情報に加え、言語制限回避（中国語プラグイン等）や非公式ストア（`Orbit Store` / `BlackBox`）の運用が拡散。10/21にソニーが **FW 14.20** を配信。 | 通常版（89,980円）に対し定価55,000円据え置きの日本語専用DEへ海外需要が向かいやすかった局面と重なる。 |
    | **10/30〜11月** | **51,000円前後へ下落・沈静化** | `Relapse` 非対応の **FW 14.00以降搭載ロット（10月以降製造）** が店頭流通に混入開始。11/19に『GTA VI』＆新色ミッドナイトブラック（CFI-2200B02S）発売。 | 未開封買取での対象外ロット混入リスクが意識され相場が一服した可能性。11/22週の41,472台は買取価格が軟調な中で発生しており、ソフト・新色による実需スパイクと整合。 |
    | **12/01〜12/15** | **51,700円 → 55,200円(12/11定価突破) → 56,200円(12/15)** | **FW 14.00〜14.40 突破に向けた新エクスプロイト・ツール進捗が開発コミュニティから相次ぎ浮上**。ソニーが12日間隔でセキュリティ修正を連打（**12/03 FW 14.40**、**12/15 FW 14.42**）。同時期に **ドル円が160〜161円台・人民元円が24円台** へ円安進行。国内メディア（GAZLOG等）でも「日本語専用PS5買取が定価超え」と報道。 | 14系対応への期待再燃、円安による輸出採算の改善、年末商戦期・報道による関心拡大が同時並行で重なり、**12/11に定価55,000円を突破**した局面。 |
    | **12/22〜23** | **58,800円／57,900円**<br>（過去最高ピーク） | **`BreadJS`・`Ascend` らがブラウザベース（WebKit）の次世代エクスプロイト「ElNino」を公開（12/22〜23頃）**。当初14.00〜14.40向け、直後に `sidharthify` らのパッチで最新 **FW 14.42** まで対応拡大。 | **白モデルの買取価格ピーク日（12/23 最高58,800円）と公開タイミングが一致**。 |
    | **12/25〜27** | 白：**54,000円へ急落**（-3,900円）<br>黒：**56,100円〜58,000円で高止まり** | 12/25に `nexHEN v1.50`・`ElKerninoStuff`（Kstuff-NG後継）・`ShadowMountPlus` の 14.40/14.42 対応版が公開される一方、白モデルは急反落し「10月以降製造版」の減額・買取不可が定着。 | 新14系ツールの安定性不足、クリスマス前の大量持ち込みによる在庫過多、年末年始休業前といった要因が重なった可能性。一方、黒は品薄感に支えられ高止まり。 |

    ### 5.2 12月後半の再急騰と時期が重なった3つの背景要因（仮説）
    1. **【技術面の動向】FW 14.xx 世代突破（「ElNino」等）とソニーの緊急パッチ連打**
       - 10月の第1波（`Relapse`）は **FW 13.60以下** に限定されていたため、11月は新ロット流入により一旦沈静化していた。
       - 12月上旬〜中旬にかけて **FW 14.00〜14.40 突破の進捗情報** が広がり、ソニーが **12/03（FW 14.40）→ 12/15（FW 14.42）** と立て続けにセキュリティ修正を配信したことで再び注目が集まり、**12/22〜23の「ElNino」公開（直後に14.42まで対応）** が価格ピークと時期的に一致した。
    2. **【為替面の動向】12月の円安・人民元高の再加速**
       - 中華圏への輸出販路を持つ大手買取店の仕入れ採算に影響する為替が、10〜11月の **ドル円 157〜159円／人民元円 23.5〜23.9円** から、12月には **ドル円 160〜161円台後半／人民元円 24.0〜24.2円台（10月比 約+2.5〜3%の円安・元高）** へ進行した。
       - 国内定価が **55,000円固定** のまま海外バイヤーの円建て許容仕入れ額が計算上 **約1,500円分** 押し上げられる環境にあり、定価突破の追い風になった可能性がある。
    3. **【需給・報道面の動向】PS5通常版・Proの品薄と国内メディア報道**
       - 12月中旬時点で通常版（週販47〜56台）・PS5 Pro（同127〜142台）が品薄・高騰気味だった一方、日本語専用DE（白）は量販店・Amazon等で定価55,000円のまま買える状態が続いた。国内ガジェットメディア等での「定価超え買取」報道が国内の買い付け需要を刺激した可能性はあるが、年末商戦など共通要因との切り分けは統計的には未確定である。

    ### 5.3 12/25〜26に白モデルだけ急落し、黒モデルが高止まりした背景（仮説）
    - **14.xx系ツールの安定性不足とロット選別の継続**: 12/25時点の `ElNino`＋`ElKerninoStuff`（14.40/14.42）は公開直後でエラー・再起動報告が多く、成熟した13.60以下（`Relapse`）ほどの安定性がない。このため買取店は依然として「2026年10月以降製造版」の減額・買取不可を維持している。
    - **年末持ち込み過多＋旧ロット希少性の相対低下**: 12/11〜24の定価超え相場で白モデルが大量に持ち込まれたうえ、クリスマス通過・年末年始の休業期に入り、在庫調整のため買取店が査定を引き下げた可能性がある（将来的に14系が安定すれば旧ロットへ高値を払う必然性も薄れる）。
    - **黒モデル（CFI-2200B02S）の品薄感**: 11/19発売の新色ミッドナイトブラックは白に比べて店頭・EC在庫が薄く、新色・品薄による実需プレミアムが下支えになっているとみられるため、12/27時点でも中央値56,100円・最高58,000円を維持している。
    """)


@app.cell(hide_code=True)
def md_section5_conclusion():
    mo.md(r"""
    ---

    ## 6. 考察・限界と今後の注目点

    ### 6.1 相関の背後にあるメカニズム（仮説）
    今回の統計分析だけでは、**「買取価格上昇 → 販売増」「販売増による品薄 → 買取価格上昇」「年末商戦・為替などの共通要因による同時上昇」** のいずれが主たる因果方向であるかは確定できない。そのうえで、定性情報・モデル別内訳・前年比較を組み合わせた **有力な仮説** として、以下の経路が考えられる。
    - **仮説（アービトラージ経路）**: 海外向け需要・Jailbreak（10月 `Relapse`、12月 `ElNino` 系）および円安を背景に買取価格が定価（55,000円）付近〜定価超えへ上昇すると、店頭・ECで定価購入しやすいPS5 DE日本語版に対する転売・ポイント還元狙いの買い付けが活発化し、週販を押し上げる。
    - **仮説と整合する傍証**: 12/13週・12/20週は①PS5 DE比率が **99.5%** へ極端に偏っていること、②11月下旬のピーク後に12/06週（23,341台）まで減速しながら **12月中旬（12/13・12/20週）に再び3.5万〜3.8万台へ大きく反発する時期の動き** を示したこと（なお販売水準自体は2023年12月の毎週4.1万〜4.4万台や2024年12/08週の50,365台を下回っており、年末水準として突出しているわけではない）、③大型PS5ソフトの発売がないこと、④FW 14.xx 突破観測および定価55,000円突破の時期と重なっていること、の4点が揃う。一方、**11/22週（41,472台）** は買取価格が定価割れのまま急増しており、『GTA VI』＋『ミッドナイトブラック』による実需スパイクと性格が異なる。
    - **反証・留保**: 3ヶ月のラグ相関では買取価格の先行性（`lag = -1w`）が有意にならず、Switch 2 週販とのプラセボ相関も $r = +0.80$ と高いため、12月の上昇には年末商戦・共通の需要要因が相当程度混在している可能性がある。

    ### 6.2 分析上の限界と留意点
    1. **小標本と自己相関の影響**：標本は3ヶ月で13週、6ヶ月でも25週と少ない。販売台数と買取価格はともに週ごとの自己相関が強く（6ヶ月OLSでも DW=0.84）、通常の $p$ 値は有意性を過大に示しやすい。自己相関を補正した $p$ 値や HAC 標準誤差の $p$ 値も、小標本ではあくまで目安にとどまる。
    2. **除外週・モデル仕様への依存**：どの週を除外するか（特に11/29週の事後除外）や、ダミー変数・トレンド項の置き方によって有意性や推定感応度（トレンド入り16仕様のうちGTA VI調整仕様で **約+1,000〜+4,000台**／+1,000円、実測 +977〜+4,012台）が大きく変動する。多数の仕様を試しているため、個別の $p$ 値ではなく仕様全体の傾向で解釈する必要がある。
    3. **共通要因（交絡）の未分離**：Switch 2 週販との高い相関（3ヶ月 $r = +0.80, p = 0.001$）が示すとおり、年末商戦・大型ECセール（ブラックフライデー・楽天スーパーSALE・ポイント還元）・為替変動（円安）などの共通要因を完全には取り除けていない。また価格と時間トレンドの共線性（VIF ≈ 4〜6）も高く、両者の寄与は分離しにくい。
    4. **非線形・閾値効果の未検証**：定価 55,000円を突破した前後で関係性の傾きが変わるか（閾値効果・レジーム変化）については、標本数の制約から統計的な検定を行っていない。
    5. **データ構造上の制約**：ファミ通週販の「PS5 DE」には白（CFI-2200B01）と黒（CFI-2200B02S）が合算されており、9/20週・10/11週は生ログが未収録である。また12月下旬以降は白モデルで「2026年10月以降製造版」の減額・買取不可が広がっており、最高値・中央値が現行流通ロットの実勢買取価格を上振れ評価している可能性がある。

    ### 6.3 今後の週販ウォッチポイント
    - **12/27週（次回公表分）**：12/21〜24にかけて白・黒ともに最高値圏（57,000〜58,800円）にあったため、**週販は引き続き高水準を維持する可能性が高い**。
    - **2027年1月以降**：12/25〜26に白モデルの中央値が **54,000円（定価割れ）へ急落** かつ「10月以降製造版」の減額・不可が広がったため、仮説どおりアービトラージ需要が12月の押し上げに寄与していたのであれば、**1月以降は白モデルの需要剥落による週販反落が観測されるはずであり、仮説検証の試金石となる**。あわせて `ElNino`＋`ElKerninoStuff`（14.40/14.42）の安定化動向や、黒モデル（中央値56,100円）の高止まり継続にも注視が必要である。
    """)


@app.cell(hide_code=True)
def md_section7_sony_strategy():
    mo.md(r"""
    ---

    ## 7. 中期的な構造論点：ソニーは日本語専用DEの低価格（55,000円）を維持できるか

    ここまでの分析（国内販売のDE一極集中・買取相場の定価接近〜突破・Jailbreakとパッチの攻防）に、2026年時点のソニーの経営方針および海外の供給逼迫状況を重ねると、**「日本語専用DEを55,000円（税込）のまま供給し続けること自体の持続可能性」** が中期的な焦点として浮かび上がる。

    ### 7.1 異常な内外価格差と収益上のジレンマ
    - **海外での深刻な本体不足**: 2026年末、米国 PlayStation Direct 等では新品のPS5およびPS5 Proが品切れとなり、発売6年目の **公式認定整備済み品（Certified Refurbished）ですらデジタル・エディション \$499（161.8円換算で約8.1万円）・ディスク版 \$549（約8.9万円）で予約販売** されるほど供給が逼迫している（『GTA VI』特需に加え、AIデータセンター向け需要によるDRAM・メモリ逼迫が背景）。
    - **日本向け新品の割安さ**: これに対し、日本の日本語専用DEは **税込55,000円（税抜50,000円 ≒ 約\$309）** に据え置かれており、米国の中古（公式整備済み品）より日本の新品のほうが **約2.5万〜3万円も安い** 逆転現象が生じている。
    - **低価格据え置きの前提条件**: 本来、日本語専用DEを逆ザヤ覚悟の低価格で維持するビジネス上の合理性は、「言語・アカウント制限によって海外流出を防ぎ、国内のPSN・ソフト課金（MAU）で回収する」点にある。仮に Jailbreak 経由での海外流出やオフライン運用が広がる場合、ソニーにとっては **①高騰する貴重なメモリ調達枠の消費、②ハード単体の逆ザヤ、③PSN・ソフト収益の未回収** という三重苦となる構造にある。

    ### 7.2 「台数を追わない」経営方針と国内供給の実態
    - **収益重視へのシフト**: ソニーグループの十時裕樹CEOは決算説明等の場で、PS5が世代後半に入るなか **「無理をしてハードウェアの普及台数をさらに追う状況ではない」** としつつ、AI需要によるメモリ高騰に対して **「合理的な価格で調達可能なメモリ数量に基づく台数の販売を計画する」** 方針を明確にしている。MAUやネットワーク課金（リカーリング収益）が堅調であるため、ハード台数を絞ってもゲーム事業全体の増益を維持できる体制へ移行しつつある。
    - **すでに表れている国内供給の偏り**: ファミ通生ログでも、12月の国内PS5通常版は週 **47〜56台**、PS5 Proは **127〜142台** にとどまっており、限られた生産枠を高単価の欧米市場へ優先配分している構図がうかがえる。

    ### 7.3 今後想定されるソニーの打ち手と節目
    一方で、直近の国内PS5販売の **94〜99.5%** は日本語専用DEが支えており、これを性急に値上げ・縮小すると国内市場でのPS5の存在感（Switch 2 への対抗軸）が一気に低下するジレンマも抱えている。以上を踏まえると、2027年にかけてソニーが取り得る現実的な打ち手は次の組み合わせが想定される。

    1. **日本向け出荷枠のサイレント絞り込み（供給調整）** — 値上げによる反発を避けつつ、高単価な海外市場へメモリ・生産枠を優先配分する即効性の高い対応。
    2. **価格改定（値上げ）または現行55,000円モデルの終売・リビジョン切替** — 注釈データ（`annotation_all_df`）上でも確認できる「PS5DE日本語版 新規購入キャンペーン（〜2027年3月31日）」の終了や、**2027年4月の年度替わり** は価格・ラインナップ見直しの節目になりやすい。
    3. **ソフト（FW更新）・ハード両面での流出抑止強化** — ただし12月のようにエクスプロイトとパッチのイタチごっこが長期化するほど、上記1・2へ踏み切る経済的インセンティブが強まる。

    海外で中古整備品すら高値で奪い合いになる環境下で、国内向けに逆ザヤの新品を出し続ける持続可能性は低く、**2027年春前後の供給量・価格設定・在庫状況の推移** が国内PS5市場の次の転換点として注目される。
    """)


if __name__ == "__main__":
    app.run()
