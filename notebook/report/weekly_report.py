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

__generated_with = "0.26.0"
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
    mo.md(r"""
    11月29日集計の主要4機種は合計83,239台（前週比0.2%減）と、前週の83,402台からほぼ横ばいで高水準を保ちました。Switch2は45,182台（前週比22.7%増）と4週ぶりに増加して首位を奪還し、PS5は28,169台（同32.1%減）と反落しつつも2週連続で2万台後半を維持。Switchは9,455台（同2.17倍）へ急伸し、Xbox Series X|Sは433台（同42.3%減）に落ち込みました。

    ブラックフライデー商戦期と重なった今週、ソフトはPS5版「グランド・セフト・オートVI」が2週目も48,124本（累計248,883本）で首位をキープしています。PS5本体は「PS5DE ミッドナイトブラック・GTAVI(11/19)」の発売週から1.3万台超減らしたものの、デジタル・エディションだけで27,412台を販売しました。限定モデルの在庫がほぼ尽きたとみられる中でも、ソフト由来の本体需要が底堅く残っています。[ファミ通の11月23日～29日集計](https://www.famitsu.com/article/202612/96006)

    Switch2では「ゼルダの伝説 時のオカリナ」が29,647本（累計688,080本）で2位、「Nintendo Switch Sports Resort」が12,764本（累計139,055本）で3位と定番タイトルが上位を守り、本体販売も反発しました。
    Switchは手頃なLiteが7,710台と前週（3,158台）から2.4倍超に伸びたことが全体を大きく押し上げています。
    Siwtch2, Switchともに､ビッグタイトル発売が無い週に上昇しているのは､いよいよ任天堂の年末商戦が到来した感じがします｡

    次回12月6日集計には、Switch2・Switch・PS5向けの「ドラクエモンスターズ4(12/3)」とSwitch2向けの「モンスターハンターワイルズ(12/4)」が入ります。さらに次々回の12月13日集計には3機種向けの「レイトン教授と蒸気の新世界(12/10)」も控えており、12月前半から年末商戦の本番を迎えます。大型タイトルが重なるSwitch2の上積み幅と、PS5の高水準維持に注目です。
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
    mo.md(r"""
    先週（77週目）にPS5へ初めて週間首位を譲ったSwitch2ですが、今週は17,013台の差をつけて1週でトップに返り咲きました。2025年3月のモンハンワイルズ発売時にPS5が2週連続でSwitchを上回った局面と比べると、今回の首位交代は単週にとどまっています。それでもPS5の折れ線は、直近2週のピークが11月中旬までの1万台前半の帯を大きく上回る位置を保っています。

    折れ線の傾きと移動平均を見ると、Switch2は3週続いた下落基調から上向きに転じたものの、4週平均は高水準だった11月1日集計（68,733台）が外れた影響で50,264台から44,376台へ低下しました。対照的にPS5の4週平均は20,133台から23,119台へ上昇しています。

    Switchは9月6日集計（11,591台）以来12週ぶりに9,000台台へ跳ね上がり、4週平均も4,779台から5,680台へ反発しました。モデル構成を見ると、11月に入って有機ELモデルが週1,000台未満まで縮小したことで、10月後半には4割前後だったLite比率が前週時点で72.4%まで上昇していました。今週は通常版・有機ELがいずれも1,000台未満にとどまる中でLiteが急伸し、比率は81.5%と直近で突出した水準に達しています。Xbox Series X|Sは4週平均が898台から783台へ再び低下し、上振れは一時的にとどまっています。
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
    mo.md(r"""
    PS5の2026年累計は598,689台となり、年間60万台目前まで積み上げました。前年同時期（796,513台）を24.8%、2024年同時期（1,330,430台）を55.0%下回りますが、前年差の割合は先週の25.0%からわずかに縮小しています。過去の据置機との同時期比較では、2014年のPS3（419,973台）を上回り、2018年のPS4（1,393,909台）には届いていません。

    残り4週を52週平均の13,103台で進むと、年末は約65.1万台（前年通年比25.9%減）の計算です。52週の集計窓から前年11月30日の35,786台が抜けて週平均自体は小幅に下がったものの、今週の実績が平均を大きく上回ったため、年末見通しは先週の約63.7万台から約1.4万台上振れました。

    発売以来の累計800万台までは残り103,101台です。52週平均ペースなら8週後の2027年1月24日集計で到達し、先週見込みから1週早まりました。年内に達するには残り4週で週平均25,775台が必要で、今週並みの水準を12月いっぱい保てるかが条件になります。

    年間販売でのSwitch（622,554台）との差は23,865台まで縮まり、先週の42,579台差から半分近くに詰めています。残り4週で週平均5,966台以上の差をつければ逆転します。Switchが直近4週平均の5,680台前後で推移するならPS5は週約1.16万台、Switchが年末商戦で週1万台前後まで伸びた場合でもPS5は週約1.6万台が逆転の目安です。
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
    mo.md(r"""
    Switchの2026年累計は622,554台です。前年同時期（1,366,765台）から54.5%減、2024年同時期（2,748,594台）から77.4%減となりました。残り4週に52週平均の14,926台を当てはめると年末は約68.2万台（先週見通しの約69.0万台から小幅下方修正）で、前年通年（1,520,384台）の45%弱にとどまる計算です。

    任天堂の世界向け出荷計画を前年の季節配分と今上期の日本比率で按分した国内10～12月の参考規模は約13.4万台です。ファミ通ベースの国内実売は9週で51,855台となっており、残り4週で同規模に届くには週平均約2.05万台（直近4週平均の約3.6倍）が必要です。会社の出荷計画と店頭推計では集計対象が異なるため規模の目安として見ていますが、年末の上積み幅が焦点になります。[任天堂の決算説明資料](https://www.nintendo.co.jp/ir/pdf/2026/261105_3.pdf#page=15)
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
    mo.md(r"""
    Switch2の2026年累計は2,914,790台です。前年同時期（2,968,435台）との差は53,645台（1.8%減）となり、前年11月30日に97,677台を売った反動もあってマイナス幅が先週の1,150台から広がりました。残り4週を52週平均の71,739台で進むと年末は約320万台（先週見通しの約323万台から小幅減）で、初年の約378万台から15.4%減る計算です。

    国内10～12月の実売は9週で338,504台です。決算説明資料をもとにした参考規模（日本比率21.9%で約161.6万台、28.3%で約209万台）に残り4週で並ぶには、それぞれ週平均約31.9万台と約43.8万台が要ります。前年12月4週の平均（約20.4万台）を大きく超える水準です。[任天堂の決算説明資料](https://www.nintendo.co.jp/ir/pdf/2026/261105_3.pdf#page=15)

    発売以来の国内累計700万台までは残り301,143台です。年内の12月27日集計までに届くには残り4週で週平均75,286台が必要になります。52週平均のままだと5週後の2027年1月3日集計（発売83週）となりますが、12月の販売ピークで年内82週到達をうかがう位置です。いずれにせよ、Switchの97週、PS5の252週を大きく上回るペースを維持しています。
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
    mo.md(r"""
    11月最終週を終え、Switch2の月間販売は5週合計で246,238台（週平均49,248台）となりました。4週集計だった10月（92,266台）の2.67倍、週平均でも2.13倍へと大きく回復し、5月以来となる月間20万台超えです。一方、前年11月（5週で500,414台）と比べると50.8%減となりました。

    月内は初週の68,733台をピークに第4週の36,817台まで3週連続で減速したものの、最終週の持ち直しで月間25万台にあと3,762台まで迫って締めくくりました。前年12月は4週で815,632台と月間規模が一段跳ね上がっただけに、12月商戦での加速幅が次の見どころです。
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
    mo.md(r"""
    Switchの11月は5週合計で28,572台（週平均5,714台）でした。5週集計のため10月（4週で23,283台）を22.7%上回りましたが、週平均では10月の5,821台から1.8%減とほぼ横ばいです。前年11月（5週で138,018台）に対しては79.3%減と約5分の1の水準が続いています。

    月内では第3週に3,754台まで落ち込んだものの、最終週だけで月間合計の約3分の1を稼ぎ、10月通月を上回る水準まで押し上げました。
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
    mo.md(r"""
    PS5の11月は5週合計で108,702台（週平均21,740台）に達し、2025年3月（218,300台）以来20ヶ月ぶりに月間10万台の大台を突破しました。10月（4週で51,354台）の2.12倍（週平均69.3%増）、前年11月（5週で93,852台）比でも15.8%増となり、前年同月超えは8月以来3ヶ月ぶりです。

    前半3週は1万台台前半で推移していましたが、後半2週だけで69,641台と月間全体の64.1%を占めました。モデル構成では後半2週を通じてDEが圧倒的な主軸となり、Proも最終週669台（発売週1,031台）と通常版（88台）を大きく上回っています。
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
    mo.md(r"""
    Xbox Series X|Sの11月は5週合計で4,024台（週平均805台）となり、2026年の月間最高を更新しました。月間4,000台超えは2025年2月（9,751台）以来21ヶ月ぶりです。10月（4週で1,712台）の2.35倍（週平均88.0%増）、前年11月（5週で1,891台）の2.13倍と大きく伸びています。

    ただし月内の山場は前半にあり、11月8日の1,241台など入荷がまとまった週が月間合計を押し上げました。「グランド・セフト・オートVI(11/19)」発売後の後半2週は751台から433台へ減少し、最終週は11月最低にとどまっています。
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
    mo.md(r"""
    発売以来の国内累計はPS5が7,896,899台、Switch2が6,698,857台です。両機種の差は先週の1,215,055台から17,013台縮まって1,198,042台となり、2週ぶりに120万台を割り込みました。

    52週平均の差（Switch2が週58,635台先行）を当てはめると、Switch2がPS5に追いつくのは21週後の2027年4月25日集計で、先週予想から1週後ろへずれました。直近4週平均の差（週21,257台）では57週後の2028年1月2日集計まで大きく延びており、11月後半のPS5急伸が短期ペースの見通しに強く効いています。

    同じ52週平均で国内累計800万台の到達時期を比べると、先行するPS5（2027年1月後半見込み）に対し、Switch2は19週後の2027年4月11日集計の見込みとなり、約11週差で追う構図です。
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
    mo.md(r"""
    Switch2は発売78週時点でも歴代3位を保っています。同じ78週でDSは単週300,121台（累計8,389,168台）、3DSは108,019台（同7,130,415台）を積み上げたため、Switch2との差はDSが約169万台、3DSが約43万台へと先週から広がりました。DSは次の79週以降も週10万台超を連発しており、当面の首位奪還は遠のいています。まずは次の79週に6万台超を売った2位3DSに対し、年末の上積みでどこまで詰め寄れるかが焦点です。

    前世代のSwitch（78週累計4,966,243台）に対しては約173万台先行しています。78週単週ではSwitchが46,413台とSwitch2をわずかに上回り、差は先週より1,231台縮まりました。4位のGBA（5,970,964台）とは約73万台のリードを維持しています。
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
    mo.md(r"""
    2026年10～12月期の最初9週で、国内ハードは全機種合計556,151台を販売しました。前年同9週（1,255,792台）比55.7%減、2024年同9週（851,586台）比34.7%減です。前年比の減少幅は先週の56.5%減からわずかに縮まりましたが、2024年比は先週の34.1%減からやや広がりました。

    2024年10～12月期通期（1,345,463台）に並ぶには、残り4週で789,312台、週平均約19.7万台が必要です。ここまでの週平均（約6.2万台）の約3.2倍に当たり、残り4週でどこまでペースを引き上げられるかが四半期着地の分かれ目になります。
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
    mo.md(r"""
    2026年の国内ハード販売は11月29日までの48週で全機種合計4,158,952台となりました。前年同時期（5,163,071台）を19.4%、約100.4万台下回り、ついに前年差が100万台を超えています。2024年同時期（4,201,486台）に対しても先週は8,481台上回っていたのが今週は42,534台（1.0%）下回る形に転じました。2024年通年（約470万台）に並ぶには残り4週で約53.6万台が必要です。

    前年同時期との約100.4万台差の内訳は、Switchの減少が約74.4万台、PS5の減少が約19.8万台、Switch2の減少が約5.4万台です。旧機種の縮小に加えて直近でSwitch2も前年を割り込んだことで、市場全体のマイナス幅が膨らんでいます。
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
    mo.md(r"""
    2026年累計のメーカー別シェアは任天堂85.1%、ソニー14.4%、マイクロソフト0.5%です。週間シェアは任天堂65.6%、ソニー33.8%、マイクロソフト0.5%となり、先週（ソニー49.7%、任天堂49.4%）の僅差から再び任天堂が過半を大きく上回る構図へ戻りましたが、ソニーも3割超を保ったことで年累計シェアを先週から0.4ポイント押し上げています。

    主要4機種の52週平均を残り4週に当てはめた年末見通しは、任天堂85.2%、ソニー14.3%、マイクロソフト0.5%です。先週時点では前年通年（任天堂85.3%、ソニー14.2%、マイクロソフト0.5%）を任天堂が上回る見込みでしたが、足元のPS5の上振れにより前年とほぼ同水準へ収れんする計算になっています。
    """)


@app.cell
def report_metadata():
    # cell_name: 記事が含まれるマークダウンセルの名前
    # description: 各記事が含まれるマークダウンセルの内容の概要
    # calc_cells: 各記事の言及対象となる計算処理､データが含まれるセル名｡概ね記事セルの直前に配置されているセルであることが多いが､必ずしもそうでない場合もある。

    md_summaries = [
        {
            "cell_name": "md_top",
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
            "calc_cells": ["ps5_yearly_cumulative_chart", "ps5_heatmap_chart"],
            "description": """
         PS5の今年の販売状況を昨年､一昨年と比較､年末までの見通しについて記述｡将来予想は52週平均を用いる｡
         100万台単位を節目とし､節目の到達時期が3ヶ月以内の場合は特に言及する｡
         その際には､過去のPS3, PS4の状況との比較を行い､考察を加える｡
         """,
        },
        {
            "cell_name": "md_switch_yearly",
            "calc_cells": ["switch_yearly_cumulative_chart", "switch_heatmap_chart"],
            "description": """
         Switchの今年の販売状況を昨年､一昨年と比較､年末までの見通しについて記述
         将来予想は52週平均を用いる｡
         100万台単位を節目とし､節目の到達時期が3ヶ月以内の場合は特に言及する｡
         """,
        },
        {
            "cell_name": "md_switch2_yearly",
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
            "calc_cells": ["switch_monthly_sales_table", "switch_monthly_sales_chart"],
            "description": """
         Switchの今月の販売状況を昨年同月､先月と比較して説明｡
         その月の最終週には一ヶ月のサマリーを､それ以外は月末時点での見通しを記述
         """,
        },
        {
            "cell_name": "md_ps5_monthly",
            "calc_cells": ["ps5_monthly_sales_table", "ps5_monthly_sales_chart"],
            "description": """
         PS5の今月の販売状況を昨年同月､先月と比較して説明｡
         その月の最終週には一ヶ月のサマリーを､それ以外は月末時点での見通しを記述
         """,
        },
        {
            "cell_name": "md_xsx_monthly",
            "calc_cells": ["xsx_monthly_sales_chart", "xsx_monthly_sales_table"],
            "description": """
         Xbox Series X|S の今月の販売状況を昨年同月､先月と比較して説明｡
         その月の最終週には一ヶ月のサマリーを､それ以外は月末時点での見通しを記述
         """,
        },
        {
            "cell_name": "md_cumulative_ps5_switch2",
            "calc_cells": ["switch2_ps5_cumulative_chart"],
            "description": """
         PS5とSwitch2の累計比較記事｡特にSwitch2がPS5に追いつく時期の予想を含めて記述｡
         予想には主に52週平均を用いるが､他の方法を用いて比較しても良い｡
         累計台数差の100万台､50万台単位の節目を超えた場合には､それについても言及する｡
         """,
        },
        {
            "cell_name": "md_cumulative_top",
            "calc_cells": ["ns2_cumulative_delta_chart", "cumulative_top_chart"],
            "description": """
         歴代のハードの初期の累計推移を比較する記事｡特にSwitch2を他機種と比較した状況､今後の見通しを記述｡
         Switch2の歴代一位の状況が今後どうなるのかについては特に言及する｡
         100万台単位の節目を超えた場合には､それについても言及し､過去の歴代機種や､現役の他機種との比較､考察を行う｡
         """,
        },
        {
            "cell_name": "md_quarterly",
            "calc_cells": ["quarterly_sales_chart"],
            "description": """
         各年の四半期販売状況と今期の状況を比較して短く解説
         """,
        },
        {
            "cell_name": "md_yearly_hard",
            "calc_cells": ["yearly_sales_chart", "yearly_sales_table"],
            "description": """
         各年の各ハードの状況と､今年の状況を比較して短く解説
         """,
        },
        {
            "cell_name": "md_yearly_maker_share",
            "calc_cells": ["yearly_maker_share_chart"],
            "description": """
         各年の各ハードのメーカーシェアの状況と､今年の状況を比較し解説｡
         52週平均を用いた予測値で､今年の最終的なメーカーシェアの見通しも記述する｡
         """,
        },
    ]


if __name__ == "__main__":
    app.run()
