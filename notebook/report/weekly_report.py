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
def _():
    ns2_img = g.get_icon_html("ns2", 24, display_size=24)
    nsw_img = g.get_icon_html("nsw", 24, display_size=24)
    ps5_img = g.get_icon_html("ps5", 24, display_size=24)
    xsx_img = g.get_icon_html("xsx", 24, display_size=24)
    return ns2_img, nsw_img, ps5_img, xsx_img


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
    * [国内ゲーム機販売ダッシュボード](../dashboard/)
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
    mo.md(f"""
    12月6日集計の4機種計は113,764台と、5月以来28週ぶりに10万台を突破しました。

    主役は好調なSwitch2です。前週比51.0%増の68,218台と11月1日集計以来5週ぶりの6万台後半へ急伸し、年間累計も300万台目前（2,983,008台）に迫りました。ソフトでも「ドラクエモンスターズ4(12/3)」がSwitch2版だけで156,932本（3機種計290,188本の過半）を売り上げて首位に立ち、3位のSwitch2版「モンスターハンターワイルズ(12/4)」（78,997本）や「ゼルダの伝説 時のオカリナ」（22,807本・累計71万本超）など定番作と相まって本体需要を力強く押し上げています。[ファミ通集計](https://www.famitsu.com/article/202612/96837)

    Switchも29週ぶりに2万台を超え、手頃なLiteが17,031台（78.8%）と需要の大半を占めました。PS5はDE主体で3週連続の2万台超え。次回は「レイトン教授と蒸気の新世界(12/10)」「進撃の巨人3(12/10)」、次々回は「コーヒートーク トーキョー(12/17)」が控え、商戦ピークの上積み幅に注目です。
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
    Switch2は2週連続増でPS5との差を約4.5万台へ拡大しました。一方のPS5も2週連続減ながら1年ぶりの3週連続2万台超えを維持。「PS5DE ミッドナイトブラック・GTAVI(11/19)」発売後も、ソフトの「グランド・セフト・オートVI(11/19)」が3週目に12,084本（累計260,967本）と好調を保っており、GTA6による本体牽引効果が継続してPS5の高水準を支えています。

    4週平均はSwitch2・PS5・Switchが揃って上昇し、XSXのみ前月入荷ピーク剥落で低下しました。急伸したSwitchでは内訳の偏りが際立ちます。通常版（3,137台）・有機EL（1,457台）が1,000台未満から回復する中でも、Lite比率は前週81.5%に続き今週も78.8%と約8割の高水準。年末のSwitch需要が携帯専用・低価格帯へ大きく傾いている構図が鮮明です。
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
def md_ps5_yearly_cumulative_title(ps5_img):
    mo.md(f"""
    ### {ps5_img}PlayStation 5(2024年, 2025年, 2026年)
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
    PS5の2026年累計は年間60万台を突破し、前年同時期比の減少幅は24.3%へ縮小しました。同時期の歴代機では2014年PS3を上回り、2018年PS4には届かない位置です。

    残り3週を52週平均（13,067台）で進むと年末は約66.1万台（前年比24.8%減）。前年12月7日（25,240台）が抜けて平均は微減も、足元の高水準で先週見通しから約1万台上振れました。

    累計800万台まで残り79,760台。52週平均で2027年1月24日、年内到達は週平均26,587台が条件です。年間Switch差は22,149台へ微縮しました。
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""

    """)


@app.cell(hide_code=True)
def md_switch_yearly_cumulative_title(nsw_img):
    mo.md(f"""
    ### {nsw_img}Switch(2024年, 2025年, 2026年)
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
    Switchの2026年累計は前年同時期比54.6%減、2024年比77.2%減。残り3週を52週平均（14,355台）で試算すると年末は約68.7万台（先週見通しから微増）で、前年通年の45%強にとどまる計算です。

    決算資料から按分した国内10～12月の参考規模（約13.4万台）に対し、10週実売は73,480台。残り3週で週平均約2.02万台が必要で、今週実績の維持が焦点です。[任天堂決算資料](https://www.nintendo.co.jp/ir/pdf/2026/261105_3.pdf#page=15)
    """)


@app.cell(hide_code=True)
def switch2_yearly_cumulative_title(ns2_img):
    mo.md(f"""
    ### {ns2_img}Switch2(2025年, 2026年)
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
    年間300万台まであと1.7万台ですが、前年12/7（20.3万台）の反動で前年比は6.0%減へ拡大。同週剥落で52週平均は69,139台へ下がり、年末見通しは約319万台（初年比15.7%減）です。

    10～12月実売は40.7万台で参考規模（約161.6万～209万台）には週40万台超が必要です。[任天堂決算資料](https://www.nintendo.co.jp/ir/pdf/2026/261105_3.pdf#page=15)

    累計700万台まで残り23.3万台。52週平均で1/3（83週）、週7.8万台なら年内到達でSwitch（97週）・PS5（252週）を凌ぎます。
    """)


@app.cell(hide_code=True)
def md_monthly_sales_trend_title():
    mo.md(r"""
    ## 月間販売推移
    """)


@app.cell(hide_code=True)
def md_ns2_monthly_sales_title(ns2_img):
    mo.md(f"""
    ### {ns2_img}Nintendo Switch2: 月間販売台数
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
    12月第1週は11月週平均（49,248台）を38.5%上回る好発進。4週同ペースなら約27.3万台と、5月以来の規模だった11月（24.6万台）を超える見通しです。

    一方、前年12月（第1週20.3万台・月間81.6万台）比では66.5%減と依然大きな隔たりがあり、商戦ピークでの上積み幅が焦点です。
    """)


@app.cell(hide_code=True)
def md_switch_monthly_sales_title(nsw_img):
    mo.md(f"""
    ### {nsw_img}Nintendo Switch: 月間販売台数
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
    12月第1週は11月週平均（5,714台）の約3.8倍へ跳ね上がり、1週だけで11月通月（28,572台）の75.7%を稼ぎました。4週同水準なら月間約8.7万台と規模が一変する見通しです。

    前年12月第1週（51,316台）比57.9%減ながら、Lite中心のギフト需要が月間着地をどこまで押し上げるかに注目です。
    """)


@app.cell(hide_code=True)
def md_ps5_monthly_sales_title(ps5_img):
    mo.md(f"""
    ### {ps5_img}PlayStation 5: 月間販売台数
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
    12月第1週は好調だった11月週平均（21,740台）を7.4%上回り、前年12月の週平均（20,673台）も超える滑り出しです（前年同週比7.5%減）。

    残り3週も2万台前後を保てば月間8万～9万台規模となり、前年12月通月（82,691台）超えが視野に入ります。DE中心の勢いを後半まで維持できるかが鍵です。
    """)


@app.cell(hide_code=True)
def _(xsx_img):
    mo.md(f"""
    ### {xsx_img}Xbox Series X|S: 月間販売台数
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
    12月第1週は入荷が重なった11月週平均（805台）比27.9%減と落ち着いた滑り出しですが、前年12月週平均（224台）の2.59倍と前年比では高水準です。

    4週同ペースなら月間約2,320台と前年12月（895台）を大きく上回る見通し。次週集計の「進撃の巨人3(12/10)」や入荷動向が上振れの焦点です。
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
def _(ns2_img, ps5_img):
    mo.md(f"""
    ### 累計販売推移({ns2_img}Switch2, {ps5_img}PS5拡大)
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
    PS5とSwitch2の累計差は1,153,165台へ縮小しました。

    52週平均差（週56,072台）の逆転予想は2027年5月2日集計と先週から1週後ろ倒し。前年12月高水準週の剥落でSwitch2の52週平均が下がった影響です。4週平均差（週22,125台）では2027年12月12日へ3週前倒し。800万台は両機約11週差の見込みです。
    """)


@app.cell
def _(switch2_latest):
    ns2_weeks = switch2_latest["index_week"]
    return (ns2_weeks,)


@app.cell(hide_code=True)
def md_ns2_sales_weeks_title(ns2_img, ns2_weeks):
    mo.md(f"""
    ### {ns2_img}Switch2: {ns2_weeks}週目の累計状況
    """)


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
    Switch2は79週時点で歴代3位を堅持。同週14.1万台のDSとは約176万台差へ開いた一方、2位3DS（64,921台）を単週で上回り差は約42.8万台へ微縮しました。80週はDSが11.4万台、3DSが6.8万台と高水準が続いており、年末の伸びで3DSへ詰め寄れるかが焦点です。Switchに約176万台、4位GBAに約76万台先行しています。

    累計700万台までは残り232,925台です。52週平均（69,139台）では4週後の2027年1月3日集計（83週）、残り3週で週平均77,642台を積み上げれば年内最終の12月27日集計（82週）での到達が見込まれます。歴代最速のDS（72週）・3DS（77週）には及ばないものの、GBA（91週）を8〜9週、前世代Switch（97週）を14〜15週も上回る歴代3位ペースであり、据置機のPS2（101週）・Wii（104週）やPS5（252週）を大きく引き離す水準です。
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
    2026年10～12月期の10週累計は669,915台で、前年同期比56.4%減（先週から微拡大）、2024年同期比32.0%減（同縮小）でした。

    今期ここまでのペース（週平均66,992台）で13週を終えると約87.1万台、52週平均（週97,027台）を残り3週に当てはめても約96.1万台にとどまります。2000年以降の第4四半期でこれまでの最低は2024年の1,345,463台（26位）であり、現行ペースでは27年間で歴代27位（過去最低）を更新し、100万台割れも現実味を帯びる水準です。

    2024年通期を上回り過去最低を回避するには残り3週で週平均約22.5万台（今期ペースの約3.4倍）が必要で極めて厳しい情勢です。年末3週の伸びでどこまでマイナス幅を抑え、100万台の大台に乗せられるかが焦点になります。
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
    2026年の49週累計は4,272,716台で、前年同時期比21.5%（約117.1万台）減へ拡大。前年差の内訳はSwitch減約77.4万台、PS5減約20.0万台、Switch2減約18.9万台で、前年12月のSwitch2急増の反動が市場全体の差を広げています。

    現状ペースで通年着地を試算すると、49週平均ペースで約453.4万台、52週平均（残り3週加算）でも約456.4万台にとどまります。2000年以降の年間合計は2024年（4,695,363台・26位）がこれまでの最低（25位は2016年の487.5万台）であり、現行ペースでは27年間で歴代27位（過去最低）を更新する見通しです。2024年を上回り最下位を回避するには、残り3週で週平均約14.1万台の上積みが必要になります。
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
    2026年累計シェアは任天堂84.9%、ソニー14.6%、マイクロソフト0.5%。週間では任天堂が79.0%へ急回復した一方、ソニーも3週連続の2割超（20.5%）で年累計を先週から0.2ポイント押し上げました。

    52週平均（残り3週）による年末見通しは任天堂85.0%、ソニー14.5%で、前年通年（85.3% / 14.2%）をソニーがわずかに上回る計算です。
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
