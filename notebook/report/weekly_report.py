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
    * [国内ゲーム機販売ダッシュボード（PC・タブレット推奨）](../dashboard/)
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
    12月13日集計の4機種計は129,570台と2週連続で10万台を超え、5月24日以来29週ぶりの高水準でした。

    Switch2は前週比19.5%増の81,532台で2026年累計300万台を突破。PS5も63.9%増の38,253台と急伸し、累計800万台まであと約4.2万台です。ソフトでは「レイトン教授と蒸気の新世界(12/10)」が首位、「進撃の巨人3(12/10)」も上位に入り年末商戦を牽引しました。[ファミ通集計](https://www.famitsu.com/article/202612/97691)

    一方Switchは9,413台へ半減。Amazon・ヨドバシでは有機ELの在庫はあるものの売れ筋のLiteと通常版が品切れとなっており、供給制約が影響した可能性があります。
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

    _chart = build_weekly_sales_trend_2_chart(report_date, ymax=90000)
    weekly_big_chart = mo.ui.altair_chart(_chart)
    mo.vstack(items=[weekly_big_chart], justify="start")


@app.cell(hide_code=True)
def md_weekly_chart():
    mo.md("""
    Switch2は3週連続増で8万台台へ乗せ、PS5も4週連続の2万台超えを記録しました。PS5は「PS5DE ミッドナイトブラック・GTAVI(11/19)」以降の底上げに年末需要が重なり、11月22日集計に次ぐ高水準へ回復しています。

    4週平均はSwitch2・PS5・Switchの3機種が揃って上昇し、XSXのみ減少が続きます。Switchは主力Liteの品薄感も重なって1万台割れへ反落しており、年末商戦の伸びをSwitch2とPS5の2強が牽引する構図が鮮明です。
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
    PS5の2026年累計は660,283台となり、前年同時期比の減少幅を21.5%へ縮小しました。年間累計ではSwitch（653,592台）を逆転し2位へ浮上しています。

    残り2週を52週平均（13,439台）で進むと年末は約68.7万台（前年比21.8%減）の見通しです。前年12月14日（18,912台）が抜けて今週（38,253台）が入り平均は上昇しました。累計800万台まで残り41,507台で、足元ペースなら年内到達が視野に入ります。歴代ではPS4が269週、PS3が294週で800万台に達しており、発売318週目のPS5も大台目前です。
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
    Switchの2026年累計は653,592台（前年同時期比54.9%減）で、今週ついに年間累計でPS5に逆転を許しました。2024年比でも約78%減の水準にとどまっています。

    残り2週を52週平均（13,934台）で加算すると通年は約68.1万台（前年比55.2%減）の見通しです。前年12月14日（31,344台）が抜けて今週（9,413台）が入ったことで52週平均は一段と低下しました。累計3,706万台超で次の大台3,800万台にはなお約93万台を要し、緩やかな縮小が続きます。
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
    Switch2は2026年50週目で年間300万台を突破しました。残り2週を52週平均（67,035台）で進むと年末は約319.9万台の見通しです。前年12月14日（190,944台）が窓から抜けた影響で52週平均は前週から約2,100台下がりました。

    累計は6,848,607台で、700万台まで残り151,393台です。52週平均なら約2.3週（年末年始）、今週ペース（81,532台）なら年内2週での到達も視野に入ります。前世代Switchの700万台到達は97週目であり、約15週早いペースを維持しています。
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
    12月は2週累計で149,750台となり、4週換算では約30.0万台と11月（5週・246,238台）を上回るペースです。年末商戦の加速で月間30万台超えが視野に入る一方、前年12月（4週・815,632台）と比べると大幅減の水準にとどまります。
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
    12月は2週累計で31,038台となり、早くも11月通月（5週・28,572台）を上回りました。4週換算では約6.2万台ペースですが、売れ筋のLiteや通常版の在庫不足が響いて今週は9,413台へ減速しており、残り2週の上積みは供給回復次第となりそうです。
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
    12月は2週累計で61,594台と好調で、4週換算では約12.3万台と11月（5週・108,702台）および前年12月（82,691台）を大きく上回るペースです。残り2週で月間10万台超えと前年同月超えの達成が濃厚となっています。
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
    12月は2週累計で952台となり、早くも前年12月通月（895台）を上回りました。一方、4週換算では約1,900台にとどまり、入荷が集中した11月（5週・4,024台）の半減ペースで推移しています。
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
    PS5とSwitch2の累計差は1,109,886台となり、前週（1,153,165台）から約4.3万台縮まりました。52週平均の差（週53,596台）では約21週後（2027年5月頃）に逆転する計算ですが、PS5急伸を受けた直近4週平均の差（週25,129台）だと約44週後へ後退します。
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
    発売80週目のSwitch2（684.9万台）はDS（864.4万台）・3DS（726.3万台）に次ぐ歴代3位を維持し、4位Wii（619.0万台）を約66万台リードします。700万台は82〜83週目の見込みで、GBA（91週）やPS2（101週）・PS5（252週）を大きく上回る高水準です。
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
    2026年第4四半期は11週累計799,485台（前年同期比55.0%減、2024年同期比27.9%減）。残り2週に52週平均を当てても約98.9万台、今期ペースで約94.5万台と2000年以降最低（2024年・134.5万台）の更新が確実視され、100万台確保には残り2週で週約10万台が必要です。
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
    2026年50週累計は4,402,286台（前年同期比22.6%減）。残り2週を52週平均で加算しても約459.2万台にとどまり、2000年以降最低の2024年（4,695,363台）を上回るには残り2週で週平均約14.7万台が必要な厳しい情勢です。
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
    2026年累計シェアは任天堂84.5%、ソニー15.0%、MS0.5%。今週はPS5急伸でソニーが週間29.5%へ跳ね上がり、年累計も前週から0.4pt上昇しました。52週平均（残り2週）の年末見通しも任天堂84.5%・ソニー15.0%で、前年通年（85.3% / 14.2%）をソニーが上回る見込みです。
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
