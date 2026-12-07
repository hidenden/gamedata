# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "altair==6.2.2",
#     "marimo>=0.23.14",
#     "pandas>=2.3.3",
#     "polars==1.33.1",
#     "pyarrow>=23.0.1",
# ]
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
    from gamedata import catalog


@app.cell
def mode_set():
    _args = mo.cli_args()
    is_publish = True if _args.get("publish") else False

    if not is_publish:
        g.disable_styler()
        alt.theme.enable("edit")
    else:
        alt.theme.enable("publish")
    return (is_publish,)


@app.cell
def load_data():
    hard_sales_all_df: pl.DataFrame = g.load_hard_sales(True)
    annotation_all_df: pl.DataFrame = g.load_hard_annotation(no_cache=True)
    return (hard_sales_all_df,)


@app.cell
def report_setup(hard_sales_all_df: pl.DataFrame, is_publish):
    # レポート日付
    from report_config import get_config

    config = get_config(hard_sales_all_df)
    report_date: datetime = config["date"]

    def show_title(d: datetime):
        last_updated_str = d.strftime("%Y-%m-%d")
        mode: str = "**DRAFT**" if not is_publish else ""
        return mo.md(f"# 国内ゲームハード週販レポート ({last_updated_str}) {mode}")

    [ns2_info, ps5_info, nsw_info] = g.hard_sales_summary(
        hard_sales_all_df, hw=["NS2", "PS5", "NSW"]
    )
    return ns2_info, report_date, show_title


@app.cell
def _(hard_sales_all_df: pl.DataFrame):
    _df_latest = g.extract_latest(hard_sales_all_df, 1)
    switch2_latest = _df_latest.filter(pl.col("hw") == "NS2").row(0, named=True)
    switch_latest = _df_latest.filter(pl.col("hw") == "NSW").row(0, named=True)
    ps5_latest = _df_latest.filter(pl.col("hw") == "PS5").row(0, named=True)
    return ps5_latest, switch2_latest, switch_latest


@app.cell
def year_end_forecast(hard_sales_all_df: pl.DataFrame, report_date: datetime):
    year_end_forecast_df = g.forecast_52w(
        hard_sales_all_df,
        as_of=report_date,
        hw=["PS5", "NSW", "NS2"],
    )
    return (year_end_forecast_df,)


@app.cell
def show_title_cell(report_date: datetime, show_title):
    show_title(report_date)


@app.cell(hide_code=True)
def md_prologue():
    mo.md(r"""
    * ハードウェアの販売データはファミ通の調査結果を基にしています。
    * 複数週合算の集計値は処理上の都合により、週次値に調整しています｡
    * [過去の週販レポート](../index.html)
    * [日本のゲーム機販売動向ダッシュボード](../dashboard/)
    """)


@app.cell(hide_code=True)
def md_weekly_summary_title():
    mo.md(r"""
    ## 直近4週間のハード売上／累計推移
    """)


@app.cell
def units_by_date_hw_table(
    hard_sales_all_df: pl.DataFrame,
    report_date: datetime,
):
    _table = g.units_by_date_hw_table(
        hard_sales_all_df, begin=g.weeks_before(report_date, 3), end=report_date
    )
    mo.hstack(items=[_table], justify="start", wrap=True)


@app.cell(hide_code=True)
def md_top():
    mo.md("""
    11月29日集計の主要4機種合計は83,239台と前週並みの高水準を保ちました。Switch2が4週ぶりの増加で首位を奪還し、Switchは2倍超へ急伸した一方、PS5は反落しつつも2週連続で2万台後半を維持しています。

    ブラックフライデー商戦期と重なった今週、ソフトはPS5版「グランド・セフト・オートVI」が2週目も48,124本（累計248,883本）で首位を守りました。PS5本体は「PS5DE ミッドナイトブラック・GTAVI(11/19)」発売週から減少したものの、デジタル・エディションだけで27,412台を販売。限定モデルの在庫がほぼ尽きたとみられる中でも、ソフト由来の本体需要が底堅く残っています。[ファミ通の11月23日～29日集計](https://www.famitsu.com/article/202612/96006)

    Switch2では「ゼルダの伝説 時のオカリナ」（29,647本）や「Nintendo Switch Sports Resort」（12,764本）など定番ソフトが上位を守り本体も反発。Switchは手頃なLiteが7,710台（前週比2.4倍超）へ伸び全体を押し上げました。Switch2・Switchともに大型新作のない週に上昇しており、任天堂の年末商戦が本格化した印象です。

    次回12月6日集計には3機種向けの「ドラクエモンスターズ4(12/3)」とSwitch2向けの「モンスターハンターワイルズ(12/4)」、次々回には「レイトン教授と蒸気の新世界(12/10)」が控えます。大型タイトルが重なるSwitch2の上積み幅と、PS5の高水準維持に注目です。
    """)


@app.cell(hide_code=True)
def md_weekly_sales_trend():
    mo.md(r"""
    ## 週販推移
    """)


@app.cell
def weekly_sales_trend(report_date: datetime):
    _begin = g.report_begin(report_date)
    _end = report_date
    _chart = g.chart_line_sales(
        hw=["NSW", "NS2", "PS5", "XSX"],
        begin=_begin,
        end=_end,
        annotation_level=4,
        padding_end=2,
    )

    weekly_chart = mo.ui.altair_chart(_chart)
    mo.vstack(items=[weekly_chart], justify="start")


@app.cell(hide_code=True)
def md_weekly_sales_trend_1():
    mo.md(r"""

    """)


@app.cell(hide_code=True)
def md_weekly_sales_trend_2():
    mo.md(r"""
    ### 週販推移(拡大)
    """)


@app.cell
def weekly_sales_trend_2(report_date: datetime):
    from report_charts import build_weekly_sales_trend_2_chart

    _chart = build_weekly_sales_trend_2_chart(report_date)
    weekly_big_chart = mo.ui.altair_chart(_chart)
    mo.vstack(items=[weekly_big_chart], justify="start")


@app.cell(hide_code=True)
def md_weekly_chart():
    mo.md("""
    先週（77週目）にPS5へ初めて週間首位を譲ったSwitch2は、17,013台差をつけて1週でトップに返り咲きました。2025年3月のモンハンワイルズ発売時にPS5が2週連続でSwitchを上回った局面と比べ、今回の首位交代は単週にとどまっています。それでもPS5の折れ線は、直近2週とも11月中旬までの1万台前半帯を大きく上回る位置を保ちました。

    4週平均を見ると、Switch2は高水準だった11月1日集計（68,733台）が外れた影響で50,264台から44,376台へ低下した一方、PS5は20,133台から23,119台へ上昇しています。

    Switchは12週ぶりに9,000台台へ反発しました。11月に入って有機EL・通常版が各1,000台未満まで縮小する中、Lite比率は10月後半の4割前後から前週72.4%、今週は81.5%と突出した水準に達しています。Xbox Series X|Sは4週平均が783台へ再び低下し、上振れは一時的にとどまりました。
    """)


@app.cell(hide_code=True)
def md_yearly_cumulative_comparison_title():
    mo.md(r"""
    ## 年間累計比較
    """)


@app.cell(hide_code=True)
def md_yearly_cumulative_comparison_1():
    mo.md(r"""

    """)


@app.cell(hide_code=True)
def md_ps5_yearly_cumulative_title():
    mo.md(r"""
    ### PlayStation 5(2024年, 2025年, 2026年)
    """)


@app.cell
def ps5_yearly_cumulative_chart(
    ps5_latest,
    report_date: datetime,
    year_end_forecast_df,
):
    _chart = g.chart_line_ycumulative_by_hw_year(
        hw_years=[("PS5", 2024), ("PS5", 2025), ("PS5", 2026)],
        annotation_level=3,
    )
    _df = mo.ui.altair_chart(_chart).dataframe
    _y2 = year_end_forecast_df.filter(pl.col("hw") == "PS5").row(0, named=True)[
        "forecast_period_units"
    ]

    _chart = g.chart_line_guide(
        _chart,
        x=ps5_latest["report_date"].timetuple().tm_yday,
        y=_df.filter(pl.col("report_date") == ps5_latest["report_date"]).row(
            0, named=True
        )["yearly_sum_units"],
        x2=date(report_date.year, 12, 31).timetuple().tm_yday,
        y2=_y2,
        stroke=[3, 2],
        size=2,
        color="#ff000080",
    )
    ps5_yearly_cumulative_chart = mo.ui.altair_chart(_chart)
    mo.vstack(items=[ps5_yearly_cumulative_chart], justify="start")


@app.cell
def ps5_heatmap_chart():
    _chart = g.chart_heatmap(
        hw="PS5",
        mode="week",
        scale_scheme="plasma",
        scale_type="sqrt",
    )
    ps5_heatmap_chart = mo.ui.altair_chart(_chart)
    mo.vstack(items=[ps5_heatmap_chart], justify="start")


@app.cell(hide_code=True)
def md_ps5_yearly():
    mo.md("""
    PS5の2026年累計は年間60万台目前まで積み上がりました。前年同時期比の減少幅は先週の25.0%から24.8%へわずかに縮小しています。同時期の歴代据置機と比べると、2014年のPS3（419,973台）を上回る一方、2018年のPS4（1,393,909台）には届いていません。

    残り4週を52週平均（13,103台）で進むと年末は約65.1万台（前年通年比25.9%減）の計算です。集計窓から前年11月30日の35,786台が抜けたものの今週の実績が平均を大きく上回り、見通しは先週（約63.7万台）から約1.4万台上振れました。

    累計800万台までは残り103,101台です。52週平均なら8週後の2027年1月24日集計で到達し、先週見込みから1週前倒し。年内到達には残り4週で週平均25,775台と今週並みの維持が条件になります。

    年間でのSwitchとの差は23,865台へ半減しました。残り4週で週平均5,966台以上の差をつければ逆転でき、Switchが週5,700～1万台で推移するならPS5は週約1.2万～1.6万台が目安です。
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""

    """)


@app.cell(hide_code=True)
def md_switch_yearly_cumulative_title():
    mo.md(r"""
    ### Switch(2024年, 2025年, 2026年)
    """)


@app.cell
def switch_yearly_cumulative_chart(
    report_date: datetime,
    switch_latest,
    year_end_forecast_df,
):
    _chart = g.chart_line_ycumulative_by_hw_year(
        hw_years=[("NSW", 2024), ("NSW", 2025), ("NSW", 2026)],
        annotation_level=3,
    )
    _df = mo.ui.altair_chart(_chart).dataframe
    _y2 = year_end_forecast_df.filter(pl.col("hw") == "NSW").row(0, named=True)[
        "forecast_period_units"
    ]

    _chart = g.chart_line_guide(
        _chart,
        x=switch_latest["report_date"].timetuple().tm_yday,
        y=_df.filter(pl.col("report_date") == switch_latest["report_date"]).row(
            0, named=True
        )["yearly_sum_units"],
        x2=date(report_date.year, 12, 31).timetuple().tm_yday,
        y2=_y2,
        stroke=[3, 2],
        size=2,
        color="#ff000080",
    )
    switch_yearly_cumulative_chart = mo.ui.altair_chart(_chart)
    mo.vstack(items=[switch_yearly_cumulative_chart], justify="start")


@app.cell
def switch_heatmap_chart():
    _chart = g.chart_heatmap(
        hw="NSW",
        mode="week",
        scale_scheme="plasma",
        scale_type="sqrt",
    )
    switch_heatmap_chart = mo.ui.altair_chart(_chart)
    mo.vstack(items=[switch_heatmap_chart], justify="start")


@app.cell(hide_code=True)
def md_switch_yearly():
    mo.md("""
    Switchの2026年累計は前年同時期比54.5%減、2024年比77.4%減で推移しています。残り4週に52週平均（14,926台）を当てはめると年末は約68.2万台（先週見通し約69.0万台から微減）となり、前年通年の45%弱にとどまる計算です。

    任天堂の世界出荷計画を前年の季節配分と今上期の日本比率で按分した国内10～12月の参考規模は約13.4万台です。ファミ通ベースの9週実売（51,855台）から同規模に届くには残り4週で週平均約2.05万台（直近4週平均の約3.6倍）が必要になります。出荷計画と店頭推計で対象は異なるものの、年末の上積み幅が焦点です。[任天堂の決算説明資料](https://www.nintendo.co.jp/ir/pdf/2026/261105_3.pdf#page=15)
    """)


@app.cell(hide_code=True)
def switch2_yearly_cumulative_title():
    mo.md(r"""
    ### Switch2(2025年, 2026年)
    """)


@app.cell
def switch2_yearly_cumulative_chart(
    report_date: datetime,
    switch2_latest,
    year_end_forecast_df,
):
    _chart = g.chart_line_ycumulative_by_hw_year(
        hw_years=[("NS2", 2025), ("NS2", 2026)],
        annotation_level=3,
    )
    _df = mo.ui.altair_chart(_chart).dataframe
    _y2 = year_end_forecast_df.filter(pl.col("hw") == "NS2").row(0, named=True)[
        "forecast_period_units"
    ]

    _chart = g.chart_line_guide(
        _chart,
        x=switch2_latest["report_date"].timetuple().tm_yday,
        y=_df.filter(pl.col("report_date") == switch2_latest["report_date"]).row(
            0, named=True
        )["yearly_sum_units"],
        x2=date(report_date.year, 12, 31).timetuple().tm_yday,
        y2=_y2,
        stroke=[3, 2],
        size=2,
        color="#ffa00080",
    )
    switch2_yearly_cumulative_chart = mo.ui.altair_chart(_chart)
    mo.vstack(items=[switch2_yearly_cumulative_chart], justify="start")


@app.cell
def switch2_heatmap_chart():
    _chart = g.chart_heatmap(
        hw="NS2",
        mode="week",
        scale_scheme="plasma",
        scale_type="log",
    )
    _chart = _chart.properties(height=200)
    switch2_heatmap_chart = mo.ui.altair_chart(_chart)
    mo.vstack(items=[switch2_heatmap_chart], justify="start")


@app.cell(hide_code=True)
def md_switch2_yearly():
    mo.md("""
    Switch2の2026年累計は前年同時期を53,645台（1.8%）下回りました。前年11月30日に97,677台を売った反動もあり、マイナス幅が先週の1,150台から広がっています。残り4週を52週平均（71,739台）で進むと年末は約320万台（先週見通し約323万台から微減、初年比15.4%減）の計算です。

    国内10～12月の9週実売は338,504台です。決算説明資料をもとにした参考規模（約161.6万～209万台）に残り4週で並ぶには週平均約31.9万～43.8万台が要り、前年12月平均（約20.4万台）を大きく超える水準となります。[任天堂の決算説明資料](https://www.nintendo.co.jp/ir/pdf/2026/261105_3.pdf#page=15)

    国内累計700万台までは残り301,143台です。52週平均では5週後の2027年1月3日集計（83週）ですが、残り4週で週平均75,286台なら年内82週到達も視野に入り、Switch（97週）・PS5（252週）を大きく上回るペースを保っています。
    """)


@app.cell(hide_code=True)
def md_monthly_sales_trend_title():
    mo.md(r"""
    ## 月間販売推移
    """)


@app.cell(hide_code=True)
def md_ns2_monthly_sales_title():
    mo.md(r"""
    ### Nintendo Switch2: 月間販売台数
    """)


@app.cell
def switch2_monthly_sales_chart(report_date: datetime):
    _begin = g.years_ago(report_date)
    _end = report_date
    switch2_monthly_bar = mo.ui.altair_chart(
        g.chart_bar_hwsales_by_year(begin=_begin, end=_end, hw="NS2")
    )
    ns2_df = switch2_monthly_bar.dataframe
    ns2_df_pivot = ns2_df.pivot(index="month", on="year", values="monthly_units")
    mo.vstack(items=[switch2_monthly_bar], justify="start")
    return (ns2_df_pivot,)


@app.cell
def switch2_monthly_sales_table(ns2_df_pivot, report_date: datetime):
    _this_year = report_date.year
    # my_ns2_df2 = ns2_df_pivot.drop(str(_this_year - 2))
    my_ns2_df2 = ns2_df_pivot
    my_ns2_df2 = my_ns2_df2.with_columns(
        YoY=pl.col(str(_this_year)) / pl.col(str(_this_year - 1))
    )
    g.style_df(g.rename_columns(my_ns2_df2))


@app.cell(hide_code=True)
def md_switch2_monthly():
    mo.md("""
    11月は5週計246,238台と5月以来の月間20万台超えを果たしました。週平均は10月の2.13倍へ大きく回復した一方、前年11月比では50.8%減にとどまっています。

    月内は初週ピークから3週連続で減速したものの、最終週の持ち直しで25万台まであと3,762台に迫りました。前年12月（4週で81.6万台）に規模が一段跳ね上がっただけに、12月商戦での加速幅が焦点です。
    """)


@app.cell(hide_code=True)
def md_switch_monthly_sales_title():
    mo.md(r"""
    ### Nintendo Switch: 月間販売台数
    """)


@app.cell
def switch_monthly_sales_chart(report_date: datetime):
    _begin = g.years_ago(report_date)
    _end = report_date
    switch_monthly_bar = mo.ui.altair_chart(
        g.chart_bar_hwsales_by_year(begin=_begin, end=_end, hw="NSW", ymax=480000)
    )
    ns_df = switch_monthly_bar.dataframe
    ns_df_pivot = ns_df.pivot(index="month", on="year", values="monthly_units")
    mo.vstack(items=[switch_monthly_bar], justify="start")
    return (ns_df_pivot,)


@app.cell
def switch_monthly_sales_table(ns_df_pivot, report_date: datetime):
    _this_year = report_date.year
    my_ns_df2 = ns_df_pivot.drop(str(_this_year - 2))
    my_ns_df2 = my_ns_df2.with_columns(
        YoY=pl.col(str(_this_year)) / pl.col(str(_this_year - 1))
    )
    g.style_df(g.rename_columns(my_ns_df2))


@app.cell(hide_code=True)
def md_switch_monthly():
    mo.md("""
    11月は5週集計のため合計では10月（4週）を22.7%上回りましたが、週平均（5,714台）は10月比1.8%減とほぼ横ばいです。前年11月比では79.3%減と約5分の1の水準が続いています。

    第3週に3,754台まで落ち込んだ後、最終週だけで月間の約3分の1を稼ぎ、10月通月超えへ押し上げました。
    """)


@app.cell(hide_code=True)
def md_ps5_monthly_sales_title():
    mo.md(r"""
    ### PlayStation 5: 月間販売台数
    """)


@app.cell
def ps5_monthly_sales_chart(report_date: datetime):
    _begin = g.years_ago(report_date)
    _end = report_date
    ps5_monthly_bar = mo.ui.altair_chart(
        g.chart_bar_hwsales_by_year(begin=_begin, end=_end, hw="PS5", ymax=480000)
    )
    ps5_df = ps5_monthly_bar.dataframe
    ps5_df_pivot = ps5_df.pivot(index="month", on="year", values="monthly_units")
    mo.vstack(items=[ps5_monthly_bar], justify="start")
    return (ps5_df_pivot,)


@app.cell
def ps5_monthly_sales_table(ps5_df_pivot, report_date: datetime):
    _this_year = report_date.year
    my_ps5_df2 = ps5_df_pivot.drop(str(_this_year - 2))
    my_ps5_df2 = my_ps5_df2.with_columns(
        YoY=pl.col(str(_this_year)) / pl.col(str(_this_year - 1))
    )
    g.style_df(g.rename_columns(my_ps5_df2))


@app.cell(hide_code=True)
def md_ps5_monthly():
    mo.md("""
    11月は5週計108,702台と、2025年3月以来20ヶ月ぶりに月間10万台を突破しました。週平均は10月比69.3%増、前年同月比でも15.8%増となり、8月以来3ヶ月ぶりの前年超えです。

    前半3週の1万台前半から、後半2週だけで月間の64.1%（69,641台）を集中計上しました。後半はDEが圧倒的な主軸となり、Pro（最終週669台）も通常版（88台）を大きく上回っています。
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Xbox Series X|S: 月間販売台数
    """)


@app.cell
def xsx_monthly_sales_chart(report_date: datetime):
    _begin = g.years_ago(report_date)
    _end = report_date
    xsx_monthly_bar = mo.ui.altair_chart(
        g.chart_bar_hwsales_by_year(begin=_begin, end=_end, hw="XSX")
    )
    xsx_df = xsx_monthly_bar.dataframe
    xsx_df_pivot = xsx_df.pivot(index="month", on="year", values="monthly_units")
    mo.vstack(items=[xsx_monthly_bar], justify="start")
    return (xsx_df_pivot,)


@app.cell
def xsx_monthly_sales_table(report_date: datetime, xsx_df_pivot):
    _this_year = report_date.year
    my_xsx_df2 = xsx_df_pivot.drop(str(_this_year - 2))
    my_xsx_df2 = my_xsx_df2.with_columns(
        YoY=pl.col(str(_this_year)) / pl.col(str(_this_year - 1))
    )
    g.style_df(g.rename_columns(my_xsx_df2))


@app.cell(hide_code=True)
def md_xsx_monthly():
    mo.md("""
    11月は5週計4,024台と2026年の月間最高を更新し、2025年2月以来21ヶ月ぶりに4,000台を超えました。週平均は10月比88.0%増、前年同月比2.13倍と大きく伸びています。

    ただし山場は前半のまとまった入荷（11月8日の1,241台など）にあり、「グランド・セフト・オートVI(11/19)」発売後の後半2週は減速して、最終週は11月最低にとどまりました。
    """)


@app.cell(hide_code=True)
def md_cumulative_sales_trend_title():
    mo.md(r"""
    ## 累計販売推移
    """)


@app.cell
def cumulative_sales_trend_chart(report_date: datetime):
    _chart = g.chart_line_cumulative(
        hw=["NSW", "NS2", "PS5", "XSX"],
        begin=datetime(2017, 3, 1),
        end=report_date,
        annotation_level=1,
        multi_line=True,
        mode="week",
        padding_end=6,
        yscale="linear"
    )
    cumulative_chart = mo.ui.altair_chart(_chart)
    mo.vstack(items=[cumulative_chart], justify="start")


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### 累計販売推移(Switch2, PS5拡大)
    """)


@app.cell
def switch2_ps5_cumulative_chart(
    hard_sales_all_df: pl.DataFrame,
    ps5_latest,
    report_date: datetime,
    switch2_latest,
):
    _crossover = g.forecast_crossover_52w(
        hard_sales_all_df,
        chaser_hw="NS2",
        target_hw="PS5",
        as_of=report_date,
    ).row(0, named=True)
    _padding_end = (
        max(_crossover["weeks_to_crossover"] + 4, 12)
        if _crossover["weeks_to_crossover"] is not None
        else 12
    )

    _chart = g.chart_line_cumulative(
        hw=["NS2", "PS5"],
        begin=datetime(2025, 5, 20),
        end=report_date,
        annotation_level=2,
        multi_line=True,
        mode="week",
        padding_end=_padding_end,
    )
    if _crossover["crossover_date"] is not None:
        _chart = g.chart_line_guide(
            base_chart=_chart,
            x=report_date.date(),
            y=switch2_latest["sum_units"],
            x2=_crossover["crossover_date"],
            y2=_crossover["chaser_forecast_units"],
            stroke=[5, 4],
            size=2,
            color="#af000080",
        )
        _chart = g.chart_line_guide(
            base_chart=_chart,
            x=report_date.date(),
            y=ps5_latest["sum_units"],
            x2=_crossover["crossover_date"],
            y2=_crossover["target_forecast_units"],
            stroke=[5, 4],
            size=2,
            color="#0040a080",
        )

    _chart_ns2_cumulative = mo.ui.altair_chart(_chart)
    _chart_ns2_cumulative


@app.cell(hide_code=True)
def md_cumulative_ps5_switch2():
    mo.md("""
    PS5とSwitch2の国内累計差は先週から17,013台縮まり、1,198,042台と2週ぶりに120万台を割り込みました。

    52週平均の差（Switch2が週58,635台先行）では逆転時期は21週後の2027年4月25日集計となり、先週予想から1週後ろへずれました。直近4週平均の差（週21,257台）では2028年1月2日集計まで大きく延び、11月後半のPS5急伸が短期見通しに強く効いています。

    52週平均による累計800万台到達は、PS5（2027年1月後半見込み）に対しSwitch2が2027年4月11日集計と約11週差で追う構図です。
    """)


@app.cell
def md_ns2_sales_weeks_title(switch2_latest):
    _ns2_weeks = switch2_latest["index_week"]
    mo.md(f"### Switch2: {_ns2_weeks}週目の累計状況")


@app.cell
def ns2_cumulative_delta_chart(
    hard_sales_all_df: pl.DataFrame,
    ns2_info,
    report_date: datetime,
):
    _forecast_weeks = 20
    _target_week = ns2_info["sales_weeks"] + _forecast_weeks
    _ns2_forecast = g.forecast_52w(
        hard_sales_all_df,
        as_of=report_date,
        weeks=_forecast_weeks,
        hw=["NS2"],
    ).row(0, named=True)

    _chart = g.chart_line_cumulative_delta(
        hw=[
            "NS2",
            "NSW",
            "3DS",
            "DS",
            "GBA",
        ],
        end=_target_week,
        annotation_level=2,
        mode="week",
        with_point=False,
        multi_line=True,
    )
    _chart = g.chart_line_guide(
        base_chart=_chart,
        x=ns2_info["sales_weeks"],
        y=ns2_info["total_units"],
        x2=_target_week,
        y2=_ns2_forecast["forecast_cumulative_units"],
        stroke=[2, 3],
        size=2,
        color="#800000",
    )
    cd_chart = mo.ui.altair_chart(_chart)
    mo.vstack(items=[cd_chart], justify="start")


@app.cell
def cumulative_top_chart(hard_sales_all_df: pl.DataFrame, ns2_info):
    cumulative_tops_df = (
        hard_sales_all_df.filter(pl.col("index_week") == ns2_info["sales_weeks"])
        .filter(pl.col("hw").is_in(["NS2", "NSW", "3DS", "GBA", "DS"]))
        .select("hw", "index_week", "report_date", "sum_units")
        .sort("sum_units", descending=True)
    )
    g.style_df(g.rename_columns(cumulative_tops_df))


@app.cell(hide_code=True)
def md_cumulative_top():
    mo.md("""
    Switch2は発売78週時点でも歴代3位を保っています。同じ78週にDSは単週30万台超、3DSは10.8万台を積み上げたため、差はDS約169万台、3DS約43万台へ拡大しました。DSは79週以降も週10万台超が続き当面の首位奪還は遠い一方、79週に6万台超だった2位3DSに対し年末商戦でどこまで詰め寄れるかが焦点です。

    前世代Switchには約173万台先行（78週単週ではSwitchがわずかに上回り差は微減）、4位GBAには約73万台のリードを維持しています。
    """)


@app.cell(hide_code=True)
def md_yearly_sales_title():
    mo.md(r"""
    ## 年単位の状況
    """)


@app.cell(hide_code=True)
def md_quarterly_title():
    mo.md(r"""
    ### 四半期ごとの状況
    """)


@app.cell
def quarterly_sales_chart():
    _c1 = g.chart_bar_yearly_by_mode(
        begin=date(2016, 1, 1),
    )
    quarter_chart = mo.ui.altair_chart(_c1)
    mo.vstack([quarter_chart])


@app.cell(hide_code=True)
def md_quarterly():
    mo.md("""
    2026年10～12月期の9週累計は556,151台となり、前年比55.7%減（先週から微縮小）、2024年比34.7%減（先週から微拡大）でした。

    2024年通期（134.5万台）に並ぶには残り4週で週平均約19.7万台と、ここまでのペース（週約6.2万台）の約3.2倍が必要です。年末4週でどこまで引き上げられるかが四半期着地の分かれ目になります。
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### 機種ごとの状況
    """)


@app.cell
def yearly_sales_chart(report_date: datetime):
    yearly_bar = mo.ui.altair_chart(
        g.chart_bar_sales(
            mode="year",
            stacked=True,
            begin=g.years_ago(report_date, 10),
            end=report_date,
        )
    )
    year_df = yearly_bar.dataframe
    mo.vstack(items=[yearly_bar], justify="start")
    return (year_df,)


@app.cell
def yearly_sales_table(year_df):
    year_pivot_df = year_df.pivot(index="year", on="hw", values="yearly_units")
    year_pivot_df = year_pivot_df.with_columns(
        合計=pl.sum_horizontal(pl.exclude("year", "合計"))
    )
    g.style_df(year_pivot_df)


@app.cell(hide_code=True)
def md_yearly_hard():
    mo.md("""
    2026年の48週累計は4,158,952台で、前年同時期との差がついに100万台超（19.4%・約100.4万台減）へ広がりました。2024年同時期比も先週のプラスから1.0%（42,534台）減へ転じ、2024年通年並みには残り4週で約53.6万台が必要です。

    前年差約100.4万台の内訳はSwitch減が約74.4万台、PS5減が約19.8万台、Switch2減が約5.4万台。旧機種の縮小に直近のSwitch2前年割れが重なり、市場全体のマイナス幅が膨らんでいます。
    """)


@app.cell(hide_code=True)
def md_yearly_maker_share_title():
    mo.md(r"""
    ### 年単位のメーカーシェア
    """)


@app.cell
def yearly_maker_share_chart():
    _chart = g.chart_hbar_yearly_share_by_maker(date(2015, 1, 1), date(2026, 12, 31))
    share_chart = mo.ui.altair_chart(_chart)
    mo.vstack(items=[share_chart], justify="start")


@app.cell(hide_code=True)
def md_yearly_maker_share():
    mo.md("""
    2026年累計シェアは任天堂85.1%、ソニー14.4%、マイクロソフト0.5%です。週間では先週の僅差（ソニー49.7% vs 任天堂49.4%）から任天堂65.6%へ戻しましたが、ソニーも33.8%を保ち年累計シェアを先週から0.4ポイント押し上げました。

    52週平均による年末見通しは任天堂85.2%、ソニー14.3%、マイクロソフト0.5%。先週時点の任天堂前年超え見込みから、足元のPS5上振れにより前年通年（85.3% / 14.2%）とほぼ同水準へ収れんする計算です。
    """)


@app.cell
def report_metadata():
    # cell_name: 記事が含まれるマークダウンセルの名前
    # text_length: 各マークダウンセルの文章の文字数上限（改行込み）
    # description: 各記事が含まれるマークダウンセルの内容の概要
    # calc_cells: 各記事の言及対象となる計算処理､データが含まれるセル名｡概ね記事セルの直前に配置されているセルであることが多いが､必ずしもそうでない場合もある。

    md_summaries = [
        {
            "cell_name": "md_top",
            "text_length": 400,
            "calc_cells": ["units_by_date_hw_table"],
            "description": """
        今週の売上概況を､主に先週と比較しながら説明する｡トピックとなりそうな変化があるか確認し､
        変化があればそれについて言及する｡トピックとなる変化の例としては100万台単位の節目､歴代最高､最低の販売台数です｡
        annotation_dfに書かれているゲーム関係のイベントが影響した可能性も考慮し､影響の有無､大小について言及する｡
        annotation_dfに含まれる次回集計､次々回集計時に該当するイベント情報を確認し､それが将来に与える影響の予想も含めて記述する｡
        """,
        },
        {
            "cell_name": "md_weekly_chart",
            "text_length": 300,
            "calc_cells": ["weekly_sales_trend", "weekly_sales_trend_2"],
            "description": """
        週間販売折れ線グラフの説明､先週と比較しつつ､機種同士の比較や､順位の変動､今後の見通し､考察を含めて解説｡
        久しぶり(4週間以上)の順位変動が発生した場合は､その変動について特に言及する｡
        折れ線グラフの解説なので､数値の変化や傾向を説明することが重要です｡
        md_topと内容的に重複してもよいが､表現が全く同じにならないよう工夫する｡
         """,
        },
        {
            "cell_name": "md_ps5_yearly",
            "text_length": 300,
            "calc_cells": ["ps5_yearly_cumulative_chart", "ps5_heatmap_chart"],
            "description": """
         PS5の今年の販売状況を昨年､一昨年と比較､年末までの見通しについて記述｡将来予想は52週平均を用いる｡
         100万台単位を節目とし､節目の到達時期が3ヶ月以内の場合は特に言及する｡
         その際には､過去のPS3, PS4の状況との比較を行い､考察を加える｡
         """,
        },
        {
            "cell_name": "md_switch_yearly",
            "text_length": 300,
            "calc_cells": ["switch_yearly_cumulative_chart", "switch_heatmap_chart"],
            "description": """
         Switchの今年の販売状況を昨年､一昨年と比較､年末までの見通しについて記述
         将来予想は52週平均を用いる｡
         100万台単位を節目とし､節目の到達時期が3ヶ月以内の場合は特に言及する｡
         """,
        },
        {
            "cell_name": "md_switch2_yearly",
            "text_length": 300,
            "calc_cells": ["switch2_yearly_cumulative_chart", "switch2_heatmap_chart"],
            "description": """
         Switch2の今年の販売状況を昨年と比較､年末までの見通しについて記述
         将来予想は52週平均を用いる｡
         100万台単位を節目とし､節目の到達時期が3ヶ月以内の場合は特に言及する｡
         その際には､前世代機のSwitchの状況､ ライバル機のPS5の状況との比較を行い､考察を加える｡
         """,
        },
        {
            "cell_name": "md_switch2_monthly",
            "text_length": 200,
            "calc_cells": [
                "switch2_monthly_sales_table",
                "switch2_monthly_sales_chart",
            ],
            "description": """
         Switch2の今月の販売状況を昨年同月､先月と比較して説明｡
         その月の最終週には一ヶ月のサマリーを､それ以外は月末時点での見通しを記述
         """,
        },
        {
            "cell_name": "md_switch_monthly",
            "text_length": 200,
            "calc_cells": ["switch_monthly_sales_table", "switch_monthly_sales_chart"],
            "description": """
         Switchの今月の販売状況を昨年同月､先月と比較して説明｡
         その月の最終週には一ヶ月のサマリーを､それ以外は月末時点での見通しを記述
         """,
        },
        {
            "cell_name": "md_ps5_monthly",
            "text_length": 200,
            "calc_cells": ["ps5_monthly_sales_table", "ps5_monthly_sales_chart"],
            "description": """
         PS5の今月の販売状況を昨年同月､先月と比較して説明｡
         その月の最終週には一ヶ月のサマリーを､それ以外は月末時点での見通しを記述
         """,
        },
        {
            "cell_name": "md_xsx_monthly",
            "text_length": 200,
            "calc_cells": ["xsx_monthly_sales_chart", "xsx_monthly_sales_table"],
            "description": """
         Xbox Series X|S の今月の販売状況を昨年同月､先月と比較して説明｡
         その月の最終週には一ヶ月のサマリーを､それ以外は月末時点での見通しを記述
         """,
        },
        {
            "cell_name": "md_cumulative_ps5_switch2",
            "text_length": 200,
            "calc_cells": ["switch2_ps5_cumulative_chart"],
            "description": """
         PS5とSwitch2の累計比較記事｡特にSwitch2がPS5に追いつく時期の予想を含めて記述｡
         予想には主に52週平均を用いるが､他の方法を用いて比較しても良い｡
         累計台数差の100万台､50万台単位の節目を超えた場合には､それについても言及する｡
         """,
        },
        {
            "cell_name": "md_cumulative_top",
            "text_length": 200,
            "calc_cells": ["ns2_cumulative_delta_chart", "cumulative_top_chart"],
            "description": """
         歴代のハードの初期の累計推移を比較する記事｡特にSwitch2を他機種と比較した状況､今後の見通しを記述｡
         Switch2の歴代一位の状況が今後どうなるのかについては特に言及する｡
         100万台単位の節目を超えた場合には､それについても言及し､過去の歴代機種や､現役の他機種との比較､考察を行う｡
         """,
        },
        {
            "cell_name": "md_quarterly",
            "text_length": 200,
            "calc_cells": ["quarterly_sales_chart"],
            "description": """
         各年の四半期販売状況と今期の状況を比較して短く解説
         """,
        },
        {
            "cell_name": "md_yearly_hard",
            "text_length": 200,
            "calc_cells": ["yearly_sales_chart", "yearly_sales_table"],
            "description": """
         各年の各ハードの状況と､今年の状況を比較して短く解説
         """,
        },
        {
            "cell_name": "md_yearly_maker_share",
            "text_length": 200,
            "calc_cells": ["yearly_maker_share_chart"],
            "description": """
         各年の各ハードのメーカーシェアの状況と､今年の状況を比較し解説｡
         52週平均を用いた予測値で､今年の最終的なメーカーシェアの見通しも記述する｡
         """,
        },
    ]


if __name__ == "__main__":
    app.run()
