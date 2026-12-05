import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium", app_title="日本のゲーム機の販売動向")


@app.cell
async def _():
    import sys

    import marimo as mo

    if sys.platform == "emscripten":
        import micropip
        from js import location
        from pyodide.http import pyfetch

        _packages = f"{location.origin}/dashboard/packages"
        _response = await pyfetch(f"{_packages}/wheel.json")
        _response.raise_for_status()
        _wheel = (await _response.json())["filename"]
        await micropip.install(["polars==1.33.1", "pyarrow", "pandas", "jinja2", "altair"])
        # ローカルの開発・分析ツールは Pyodide にインストールしない。
        await micropip.install(f"{_packages}/{_wheel}", deps=False)

    import gamedata as g

    return g, mo


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    # 日本のゲーム機の販売動向
    """)


@app.cell(hide_code=True)
def _(g):
    import altair as alt
    import polars as pl

    sales = g.load_hard_sales().filter(pl.col("hw") != "PKS")
    annotations = g.load_hard_annotation().filter(pl.col("hw") != "PKS")
    return alt, annotations, pl, sales


@app.cell(hide_code=True)
def _(mo, sales):
    mo.stop(sales.is_empty(), mo.md("週次販売データがありません。"))
    _weeks = sales["report_date"].unique().sort(descending=True)
    _options = {d.isoformat(): d for d in _weeks}
    week = mo.ui.dropdown(
        _options, value=next(iter(_options)), searchable=True,
        allow_select_none=False, label="基準週（集計末日）",
    )
    view = mo.ui.radio(
        ["市場の振り返り", "機種サマリー", "年別比較", "累計", "販売記録", "メーカーシェア"], value="市場の振り返り", inline=True,
    )
    view
    return view, week


@app.cell(hide_code=True)
def baseline_control(mo, view, week):
    mo.stop(view.value in ("販売記録", "メーカーシェア"))
    week


@app.cell(hide_code=True)
def _(g, pl, sales, week):
    history = g.date_filter(sales, end=week.value)
    ranking = (
        history.group_by("hw", "full_name")
        .agg(
            total=pl.col("units").sum(),
            first=pl.col("report_date").min(),
            last=pl.col("report_date").max(),
            weeks=pl.col("report_date").n_unique(),
        )
        .with_columns(rank=pl.col("total").rank("min", descending=True))
        .sort(["total", "hw"], descending=[True, False])
    )
    return history, ranking


@app.cell(hide_code=True)
def machine_picker(mo, sales):
    mo.stop(sales.is_empty())
    _machines = (
        sales.select("hw", "full_name", "launch_date")
        .unique()
        .sort(["launch_date", "hw"], descending=[True, False], nulls_last=True)
    )
    _options = dict(_machines.select("full_name", "hw").iter_rows())
    machine = mo.ui.dropdown(
        _options, value=next(iter(_options)), searchable=True,
        allow_select_none=False, label="機種",
    )
    return (machine,)


@app.cell(hide_code=True)
def machine_control(machine, mo, view):
    mo.stop(view.value in ("市場の振り返り", "累計", "販売記録", "メーカーシェア"))
    machine


@app.cell(hide_code=True)
def current_data(history, machine, mo, pl, view):
    mo.stop(view.value in ("販売記録", "メーカーシェア"))
    machine_history = history.filter(pl.col("hw") == machine.value)
    market_view = view.value == "市場の振り返り"
    scope = history if market_view else machine_history
    mo.stop(scope.is_empty(), mo.md("この基準週までに選択した機種の販売記録はありません。"))
    return machine_history, market_view, scope


@app.cell(hide_code=True)
def summary_panel(
    annotations,
    history,
    machine,
    machine_history,
    market_view,
    mo,
    pl,
    ranking,
    view,
    week,
):
    mo.stop(view.value in ("年別比較", "累計"))
    if market_view:
        _current = history.filter(pl.col("report_date") == week.value).sort("units", descending=True)
        _events = (
            annotations.filter(pl.col("report_date") == week.value)
            .sort(["level", "annotation_date", "id"], descending=[False, True, False])
            .group_by("hw")
            .agg(event=pl.coalesce("desc", "note").str.join(" ／ "))
        )
        _sales_table = _current.join(_events, on="hw", how="left", maintain_order="left").select(
            機種="full_name", 販売台数="units", 直近のイベント=pl.col("event").fill_null("—"),
        )
        _metrics = [
            mo.stat(f"{_current['units'].sum():,} 台", label="週間販売台数"),
            mo.stat(f"{_current.height} 機種", label="集計機種"),
        ]
        _table = mo.ui.table(
            _sales_table,
            selection=None, pagination=False, show_column_summaries=False,
        )
        _panel = mo.vstack([mo.hstack(_metrics, wrap=True, justify="start", gap=2), _table])
    else:
        _row = ranking.filter(pl.col("hw") == machine.value).row(0, named=True)
        _launch_date = machine_history["launch_date"].first()
        _launch_label = f"{_launch_date:%Y/%m/%d}" if _launch_date is not None else "不明"
        _launch = machine_history.filter(pl.col("delta_week") == 0)
        _launch_units = f"{_launch['units'].sum():,} 台" if _launch.height else "記録なし"
        _metrics = [
            mo.stat(f"{_row['total']:,} 台", label="累計販売台数"),
            mo.stat(f"{_row['weeks']:,} 週", label="記録週数"),
            mo.stat(_launch_units, label="発売週の販売台数"),
            mo.stat(f"{_row['total'] / _row['weeks']:,.0f} 台", label="平均週販"),
            mo.stat(f"{_row['rank']} 位", label="歴代累計順位", caption=f"集計対象 {ranking.height} 機種"),
        ]
        _panel = mo.vstack([
            mo.md(f"**{_row['full_name']}**　発売日　{_launch_label}　記録期間　{_row['first']:%Y/%m/%d} 〜 {_row['last']:%Y/%m/%d}"),
            mo.hstack(_metrics, wrap=True, justify="start", gap=2),
        ])
    _panel


@app.cell(hide_code=True)
def weekly_bestsellers(annotations, machine, machine_history, mo, pl, view):
    mo.stop(view.value != "機種サマリー")
    _best = machine_history.select("report_date", "units").sort(
        ["units", "report_date"], descending=[True, False],
    ).head(5).with_row_index("順位", offset=1)

    # 同日にイベントが複数ある場合は、ひとつの欄にまとめる。
    _events = (
        annotations.filter((pl.col("hw") == machine.value) & pl.col("note").is_not_null())
        .sort(["annotation_date", "level", "id"])
        .group_by("annotation_date", maintain_order=True)
        .agg(pl.col("note").str.join("、"))
    )
    best_weeks = (
        _best.sort("report_date").join_asof(
            _events, left_on="report_date", right_on="annotation_date",
            strategy="backward", tolerance="13d",
        )
        .sort("順位")
        .select(
            "順位", 販売台数="units", 集計末日="report_date",
            直近のイベント=pl.concat_str(
                pl.col("annotation_date").dt.strftime("%Y/%m/%d"), "note", separator="　",
            ).fill_null("—"),
        )
    )
    mo.vstack([
        mo.md("### 週間販売台数ベスト5"),
        mo.md("イベント欄には、集計週とその前週に記録された同機種のイベントのうち、最も新しい日付のものを表示します。"),
        mo.ui.table(best_weeks, selection=None, pagination=False, show_column_summaries=False),
    ])


@app.cell(hide_code=True)
def monthly_overview(alt, g, mo, pl, scope, view):
    from datetime import date as _date

    mo.stop(view.value in ("年別比較", "累計"))
    _start = _date(2000, 1, 1)
    _last_month = scope["report_date"].max().replace(day=1)
    _periods = pl.date_range(_start, _last_month, interval="1mo", eager=True).dt.strftime("%Y-%m").to_list()
    _months = g.monthly_sales(scope, begin=_start).select(
        pl.date("year", "month", 1).dt.strftime("%Y-%m").alias("period"),
        "hw", "monthly_units",
    ).with_columns(total=pl.col("monthly_units").sum().over("period"))
    _hardware = g.get_hw(_months)
    brush = alt.selection_interval(name="months", encodings=["x"])
    _overview = (
        alt.Chart(_months).mark_bar()
        .encode(
            x=alt.X(
                "period:O", title=None, scale=alt.Scale(domain=_periods),
                axis=alt.Axis(labelAngle=-45, labelOverlap=True),
            ),
            y=alt.Y("monthly_units:Q", stack="zero", title="月販（台）"),
            color=alt.Color(
                "hw:N", title="機種",
                scale=alt.Scale(domain=_hardware, range=g.get_hard_colors(_hardware)),
                legend=alt.Legend(columns=2),
            ),
            opacity=alt.condition(brush, alt.value(1), alt.value(0.35)),
            tooltip=[
                alt.Tooltip("period:O", title="集計月"),
                alt.Tooltip("hw:N", title="機種"),
                alt.Tooltip("monthly_units:Q", title="機種別月販", format=","),
                alt.Tooltip("total:Q", title="表示機種の月計", format=","),
            ],
        )
        .add_params(brush)
        .properties(width=max(300, len(_periods) * 18), height=165)
    )
    month_chart = mo.ui.altair_chart(_overview, legend_selection=False)
    if _months.is_empty():
        _body = mo.md("2000年1月以降の対象期間に販売記録がありません。")
    else:
        _body = mo.vstack([
            mo.md("横にスクロールして過去へ移動し、調べたい月をドラッグすると下に週販が表示されます。"),
            mo.vstack([month_chart]).style({"width": "max-content", "direction": "ltr"})
                .style({"max-width": "100%", "overflow-x": "auto", "direction": "rtl"}),
        ])
    mo.vstack([mo.md("### 月間販売台数"), _body])
    return (month_chart,)


@app.cell(hide_code=True)
def weekly_annotation_slider(mo):
    annotation_level = mo.ui.slider(
        start=0, stop=5, step=1, value=3,
        show_value=True, label="表示する注釈レベルの上限",
    )
    return (annotation_level,)


@app.cell(hide_code=True)
def weekly_detail_window(g, mo, month_chart, pl, scope):
    _selected = month_chart.value
    mo.stop(
        _selected.is_empty() and month_chart.selections.get("months", {}).get("period"),
        mo.md("選択した月に販売記録がありません。"),
    )
    if _selected.is_empty():
        _weeks = scope["report_date"].unique().sort().tail(13)
        _rows = scope.filter(pl.col("report_date").is_in(_weeks.to_list()))
        _label = f"直近{len(_weeks)}週"
    else:
        _months = _selected["period"].to_list()
        _rows = scope.filter(pl.col("report_date").dt.strftime("%Y-%m").is_in(_months))
        _label = " 〜 ".join(dict.fromkeys([min(_months), max(_months)]))

    detail_begin = _rows["report_date"].min()
    detail_end = _rows["report_date"].max()
    detail_hardware = g.get_hw(_rows)
    weekly_window_label = _label
    return detail_begin, detail_end, detail_hardware, weekly_window_label


@app.cell(hide_code=True)
def weekly_detail_heading(annotation_level, mo, weekly_window_label):
    mo.vstack([mo.md(f"### 週間販売台数　{weekly_window_label}"), annotation_level])


@app.cell(hide_code=True)
def weekly_machine_picker(detail_hardware, g, market_view, mo):
    _names = g.get_hard_dict()
    weekly_machine_toggles = (
        mo.ui.array([
            mo.ui.checkbox(value=True, label=_names.get(hw, hw))
            for hw in detail_hardware
        ])
        if market_view else None
    )
    return (weekly_machine_toggles,)


@app.cell(hide_code=True)
def weekly_detail(
    alt,
    annotation_level,
    detail_begin,
    detail_end,
    detail_hardware,
    g,
    mo,
    pl,
    weekly_machine_toggles,
):
    _shown = detail_hardware
    if weekly_machine_toggles is not None:
        _shown = [
            hw for hw, enabled in zip(detail_hardware, weekly_machine_toggles.value, strict=True)
            if enabled
        ]
    mo.stop(not _shown, mo.md("表示する機種をオンにしてください。"))
    _chart = g.chart_line_sales(
        hw=_shown,
        begin=detail_begin,
        end=detail_end,
        annotation_level=annotation_level.value,
        padding_begin=1,
        padding_end=1,
    )
    # 長期間を選んだときも、描画する列だけをブラウザーに渡す。
    _chart.data = _chart.data.select(
        "hw", "report_date", "begin_date", "units", "note",
        pl.col("desc").fill_null(""),
    )
    _chart = _chart.encode(tooltip=[
        alt.Tooltip("hw:N", title="機種"),
        alt.Tooltip("begin_date:T", title="集計開始", format="%Y/%m/%d"),
        alt.Tooltip("report_date:T", title="集計末日", format="%Y/%m/%d"),
        alt.Tooltip("units:Q", title="週販", format=","),
        alt.Tooltip("desc:N", title="イベント"),
    ]).properties(width="container", height=300, title="機種別の週販推移")
    weekly_chart = mo.ui.altair_chart(_chart, chart_selection=False, legend_selection=False)
    weekly_chart


@app.cell(hide_code=True)
def weekly_machine_controls(mo, weekly_machine_toggles):
    mo.stop(weekly_machine_toggles is None)
    weekly_machine_toggles.hstack(wrap=True, justify="start", gap=1)


@app.cell(hide_code=True)
def compare_controls(alt, g, machine_history, mo, view):
    mo.stop(view.value != "年別比較")
    _annual = g.yearly_sales(machine_history).select("year", "yearly_units").sort("year")
    initial_years = _annual["year"].tail(3).to_list()
    _pick = alt.selection_point(
        name="comparison_years", fields=["year"], on="click", toggle="true",
        clear=False, empty=False, value=[{"year": y} for y in initial_years],
    )
    _overview = (
        alt.Chart(_annual).mark_bar(cursor="pointer").encode(
            x=alt.X("year:O", title="年", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("yearly_units:Q", title="年間販売台数（台）"),
            color=alt.condition(_pick, alt.value("#20685f"), alt.value("#b7cfc9")),
            tooltip=[alt.Tooltip("year:O", title="年"),
                     alt.Tooltip("yearly_units:Q", title="年間販売台数", format=",")],
        )
        .add_params(_pick)
        .properties(width="container", height=170)
    )
    year_chart = mo.ui.altair_chart(_overview, chart_selection=False, legend_selection=False)
    grain = mo.ui.radio(["週間", "月間", "四半期", "年間"], value="週間", inline=True, label="集計単位")
    mo.vstack([
        mo.md(f"### {machine_history['full_name'][0]} の年間販売台数"),
        mo.md("棒をクリックして比較する年を追加・解除できます。濃い色の棒が選択中です。"),
        year_chart, grain,
    ])
    return grain, initial_years, year_chart


@app.cell(hide_code=True)
def compare_annotation_control(annotation_level, mo, view):
    mo.stop(view.value != "年別比較")
    annotation_level


@app.cell(hide_code=True)
def comparison(
    alt,
    annotation_level,
    annotations,
    g,
    grain,
    initial_years,
    machine_history,
    mo,
    pl,
    week,
    year_chart,
):
    # 初回描画時は Vega の初期選択を使い、操作後は空の選択もそのまま反映する。
    _years = year_chart.value["year"].to_list() if "comparison_years" in year_chart.selections else initial_years
    mo.stop(not _years, mo.md("上の棒グラフから比較する年を選んでください。"))
    _rows = machine_history.filter(pl.col("year").is_in(_years))
    _events = (
        annotations.filter(
            (pl.col("hw") == _rows["hw"][0])
            & (pl.col("report_date") <= week.value)
            & pl.col("level").is_between(1, annotation_level.value)
        )
        .sort(["level", "id"])
    )
    _week_events = _events.unique(subset="report_date", keep="first").select("report_date", "note", "desc")

    def _with_events(base):
        labels = (
            base.transform_filter(alt.datum.note != None)
            .mark_text(dy=-9, baseline="bottom")
            .encode(text="note:N")
        )
        return base.mark_line(point=True) + labels

    _grain = grain.value
    _axis_title = {"週間": "年初からの週", "月間": "月", "四半期": "四半期", "年間": "年"}[_grain]
    if _grain == "週間":
        # 集計末日が1月1〜7日なら第1週。暦年の外にある日は持ち込まない。
        _data = _rows.select("year", "units", "report_date",
                             slot=((pl.col("yday") - 1) // 7 + 1))
    elif _grain == "月間":
        _data = g.monthly_sales(_rows).select("year", slot="month", units="monthly_units")
    elif _grain == "四半期":
        _data = g.quarterly_sales(_rows).select("year", slot="q_num", units="quarterly_units")
    else:
        _data = g.yearly_sales(_rows).select("year", slot="year", units="yearly_units")
    _tooltips = [alt.Tooltip("year:O", title="年"), alt.Tooltip("units:Q", title="販売台数", format=",")]
    _y = alt.Y("units:Q", title="販売台数（台）")
    _color = alt.Color("year:N", title="年", sort="ascending")
    if _grain in ("週間", "月間"):
        _data = (
            _data.sort(["year", "slot"])
            .with_columns(gap=pl.col("slot").diff().over("year").fill_null(1) != 1)
            .with_columns(segment=pl.col("gap").cum_sum().over("year"))
        )
        _max_slot = 53 if _grain == "週間" else 12
        _tooltips.append(alt.Tooltip("slot:Q", title=_axis_title))
        if _grain == "週間":
            _tooltips.append(alt.Tooltip("report_date:T", title="集計末日", format="%Y/%m/%d"))
            _data = _data.join(_week_events, on="report_date", how="left")
        else:
            _month_events = (
                _events.with_columns(
                    pl.col("year").cast(_data.schema["year"]),
                    slot=pl.col("month").cast(_data.schema["slot"]),
                )
                .unique(subset=["year", "slot"], keep="first")
                .select("year", "slot", "note", "desc")
            )
            _data = _data.join(_month_events, on=["year", "slot"], how="left")
        _tooltips.append(alt.Tooltip("desc:N", title="イベント"))
        _chart = _with_events(alt.Chart(_data.with_columns(pl.col("desc").fill_null(""))).encode(
            x=alt.X("slot:Q", title=_axis_title, scale=alt.Scale(domain=[1, _max_slot]),
                    axis=alt.Axis(tickMinStep=1)),
            y=_y, color=_color, detail="segment:N", order="slot:Q", tooltip=_tooltips,
        ))
    elif _grain == "四半期":
        _chart = alt.Chart(_data).mark_bar().encode(
            x=alt.X("slot:O", title="四半期", scale=alt.Scale(domain=[1, 2, 3, 4])),
            xOffset="year:N", y=_y, color=_color,
            tooltip=[*_tooltips, alt.Tooltip("slot:O", title="四半期")],
        )
    else:
        _chart = alt.Chart(_data).mark_bar(color="#20685f").encode(
            x=alt.X("slot:O", title="年"), y=_y, tooltip=_tooltips,
        )
    comparison_chart = mo.ui.altair_chart(
        _chart.properties(width="container", height=320), chart_selection=False, legend_selection=False,
    )
    _cumulative_data = _rows.select("year", "yday", "report_date", "yearly_sum_units").join(
        _week_events, on="report_date", how="left",
    )
    _cumulative = _with_events(
        alt.Chart(_cumulative_data.with_columns(pl.col("desc").fill_null("")))
        .encode(
            x=alt.X(
                "yday:Q", title="年初からの日数",
                scale=alt.Scale(domain=[1, 366], nice=False),
            ),
            y=alt.Y("yearly_sum_units:Q", title="年間累計販売台数（台）"),
            color=_color,
            order="yday:Q",
            tooltip=[
                alt.Tooltip("year:O", title="年"),
                alt.Tooltip("report_date:T", title="集計末日", format="%Y/%m/%d"),
                alt.Tooltip("yearly_sum_units:Q", title="年間累計販売台数", format=","),
                alt.Tooltip("desc:N", title="イベント"),
            ],
        )
    ).properties(width="container", height=320)
    annual_cumulative_chart = mo.ui.altair_chart(
        _cumulative, chart_selection=False, legend_selection=False,
    )
    mo.vstack([
        mo.md(f"### {_rows['full_name'][0]} の{_grain}販売台数"),
        comparison_chart,
        mo.md("### 年間累計販売台数の推移"),
        annual_cumulative_chart,
        mo.md(f"集計末日を基準に暦年で集計。{week.value:%Y/%m/%d} までの記録を表示しています。"),
    ])


@app.cell(hide_code=True)
def cumulative_widgets(mo, pl, sales):
    mo.stop(sales.is_empty())
    _options = dict(
        sales.select("full_name", "hw", "launch_date").unique()
        .sort(["launch_date", "hw"], descending=[True, False], nulls_last=True)
        .select("full_name", "hw").iter_rows()
    )
    _active = set(sales.filter(pl.col("report_date") == sales["report_date"].max())["hw"])
    cumulative_machines = mo.ui.multiselect(
        _options, value=[name for name, hw in _options.items() if hw in _active],
        label="表示する機種",
    )
    cumulative_max_week = mo.ui.slider(
        start=1, stop=600, value=200, show_value=True, label="表示週の最大値",
    )
    return cumulative_machines, cumulative_max_week


@app.cell(hide_code=True)
def cumulative_controls(
    annotation_level,
    cumulative_machines,
    cumulative_max_week,
    mo,
    view,
):
    mo.stop(view.value != "累計")
    mo.vstack([
        mo.md("### 発売からの累計販売台数"),
        cumulative_machines,
        mo.hstack([cumulative_max_week, annotation_level], wrap=True, justify="start", gap=2),
    ])


@app.cell(hide_code=True)
def cumulative_plot(
    alt,
    annotation_level,
    annotations,
    cumulative_machines,
    cumulative_max_week,
    g,
    history,
    mo,
    pl,
    view,
    week,
):
    mo.stop(view.value != "累計")
    mo.stop(not cumulative_machines.value, mo.md("表示する機種を選んでください。"))
    cumulative_rows = (
        history.filter(
            pl.col("hw").is_in(cumulative_machines.value)
            & pl.col("index_week").is_between(1, cumulative_max_week.value)
        )
        .sort("report_date")
        .unique(subset=["hw", "index_week"], keep="last")
        .select("hw", "full_name", "index_week", "sum_units", "report_date")
    )
    mo.stop(cumulative_rows.is_empty(), mo.md("表示範囲に販売記録がありません。"))
    _events = (
        annotations.filter(
            pl.col("level").is_between(1, annotation_level.value)
            & (pl.col("report_date") <= week.value)
        )
        .sort(["level", "id"])
        .unique(subset=["hw", "report_date"], keep="first")
        .select("hw", "report_date", "note", "desc")
    )
    _hardware = g.get_hw(cumulative_rows)
    _x = alt.X(
        "index_week:Q", title="発売からの週数",
        scale=alt.Scale(domain=[0.5, cumulative_max_week.value + 0.5], nice=False),
        axis=alt.Axis(tickMinStep=1),
    )
    _y = alt.Y("sum_units:Q", title="累計販売台数（台）", scale=alt.Scale(zero=True))
    _color = alt.Color("hw:N", title="機種",
                       scale=alt.Scale(domain=_hardware, range=g.get_hard_colors(_hardware)))
    _data = cumulative_rows.join(_events, on=["hw", "report_date"], how="left").with_columns(
        single_point=pl.len().over("hw") == 1,
        desc=pl.col("desc").fill_null(""),
    )
    _pick = alt.selection_point(
        name="cumulative_target", fields=["index_week", "sum_units"], nearest=True,
        on="click[!length(data('cumulative_target_store'))]",
        clear="click[length(data('cumulative_target_store'))]",
        toggle=False, empty=False,
    )
    _base = alt.Chart(_data).encode(x=_x, y=_y)
    _tips = [
        alt.Tooltip("full_name:N", title="機種"),
        alt.Tooltip("index_week:Q", title="発売からの週数"),
        alt.Tooltip("sum_units:Q", title="累計販売台数", format=","),
        alt.Tooltip("report_date:T", title="集計末日", format="%Y/%m/%d"),
        alt.Tooltip("desc:N", title="イベント"),
    ]
    _curve = _base.mark_line().encode(
        color=_color, order="index_week:Q",
    )
    _single_points = (
        _base.transform_filter(alt.datum.single_point)
        .mark_point(filled=True).encode(color=_color)
    )
    _guides = alt.Chart(_data).transform_filter(_pick)
    _vertical = _guides.mark_rule(strokeDash=[4, 3]).encode(x=_x)
    _horizontal = _guides.mark_rule(strokeDash=[4, 3]).encode(y=_y)
    _labels = _base.transform_filter(alt.datum.note != None).mark_text(
        dy=-9, baseline="bottom",
    ).encode(color=_color, text="note:N")
    _targets = _base.mark_point(opacity=0).encode(tooltip=_tips).add_params(_pick)
    _plot = alt.layer(_curve, _single_points, _vertical, _horizontal, _labels, _targets).properties(
        width="container", height=540,
    )
    cumulative_chart = mo.ui.altair_chart(_plot, chart_selection=False, legend_selection=False)
    mo.vstack([
        mo.md("グラフ内をクリックすると最寄りの実績点にガイド線が付きます。もう一度クリックすると解除します。"),
        cumulative_chart,
    ])
    return cumulative_chart, cumulative_rows


@app.cell(hide_code=True)
def cumulative_tables(cumulative_chart, cumulative_rows, mo, pl, view):
    mo.stop(view.value != "累計")
    _target = cumulative_chart.selections.get("cumulative_target", {})
    _weeks = _target.get("index_week", [])
    _units = _target.get("sum_units", [])
    _first_week = cumulative_rows.filter(pl.col("index_week") == 1)
    _target_week = int(_weeks[0]) if _weeks else 1
    _target_units = int(_units[0]) if _units else _first_week["sum_units"].max()

    _week_table = (
        cumulative_rows.select("hw", "full_name").unique()
        .join(
            cumulative_rows.filter(pl.col("index_week") == _target_week)
            .select("hw", "sum_units", "report_date"),
            on="hw", how="left",
        )
        .sort(["sum_units", "hw"], descending=[True, False], nulls_last=True)
        .select(機種="full_name", 累計販売台数="sum_units", 集計末日="report_date")
    )
    if _target_units is None:
        _reach_title = "### 指定累計台数の到達週"
        _reach_panel = mo.md("表示中の機種に第1週の記録がありません。グラフ上の実績点を選んでください。")
    else:
        _reach_title = f"### {_target_units:,} 台以上に達した週"
        _reach_table = (
            cumulative_rows.filter(pl.col("sum_units") >= _target_units)
            .sort(["index_week", "hw"])
            .unique(subset="hw", keep="first", maintain_order=True)
            .select(機種="full_name", 相対週数="index_week", 集計末日="report_date")
        )
        _reach_panel = (
            mo.md("表示範囲内に指定台数以上に達した機種はありません。")
            if _reach_table.is_empty()
            else mo.ui.table(_reach_table, selection=None, pagination=False, show_column_summaries=False)
        )
    mo.vstack([
        mo.md(f"### 第{_target_week}週の累計販売台数"),
        mo.ui.table(_week_table, selection=None, pagination=False, show_column_summaries=False),
        mo.md(_reach_title),
        _reach_panel,
    ])


@app.cell(hide_code=True)
def sales_records(g, mo, pl, sales, view):
    mo.stop(view.value != "販売記録")
    _latest = sales["report_date"].max()
    _year = _latest.year

    _lifetime = (
        sales.filter(pl.col("launch_date") > pl.date(2000, 1, 1))
        .group_by("hw", "full_name", "maker_name", "launch_date")
        .agg(total=pl.col("units").sum(), weeks=pl.col("report_date").n_unique())
        .sort(["total", "hw"], descending=[True, False])
        .select(機種名="full_name", メーカー名="maker_name", 累計台数="total",
                発売年月日="launch_date", 記録週数="weeks")
    )
    _yearly = (
        sales.sort("report_date")
        .group_by("year", "hw", "full_name", "maker_name")
        .agg(
            year_units=pl.col("units").sum(),
            cumulative_units=pl.col("sum_units").last(),
        )
    )
    _prior = _yearly.select(year=pl.col("year") + 1, hw="hw", prior_units="year_units")
    _annual_records = (
        _yearly
        .join(_prior, on=["year", "hw"], how="left")
        .with_columns(change=pl.col("year_units") - pl.col("prior_units"))
        .sort(["year", "year_units", "hw"], descending=[True, True, False])
    )
    _current = _annual_records.filter(pl.col("year") == _year)
    _forecast = g.forecast_52w(sales, as_of=_latest, hw=_current["hw"].to_list())
    _outlook = _current.join(
        _forecast.select("hw", "forecast_period_units", "forecast_cumulative_units"),
        on="hw", how="left", maintain_order="left",
    ).select(
        機種名="full_name", メーカー名="maker_name", 年間販売実績="year_units",
        累計販売実績="cumulative_units", 年末の年間販売見込み="forecast_period_units",
        年末の累計販売見込み="forecast_cumulative_units",
    )

    def _table(frame, bar_column):
        maximum = max(frame[bar_column].max() or 0, 1)

        def style_cell(_row, column, value):
            if column != bar_column or value is None:
                return {}
            width = max(0, value / maximum * 100)
            return {
                "backgroundImage": (
                    f"linear-gradient(to right, rgba(32, 104, 95, 0.24) {width:.2f}%, "
                    f"transparent {width:.2f}%)"
                ),
            }

        return mo.ui.table(
            frame, selection=None, pagination=False, show_column_summaries=False,
            show_data_types=False, style_cell=style_cell,
        )

    _past = {}
    for _past_year in range(_year - 1, 1999, -1):
        _rows = _annual_records.filter(pl.col("year") == _past_year)
        _past[f"{_past_year}年"] = (
            mo.md("販売記録がありません。") if _rows.is_empty() else _table(_rows.select(
                機種名="full_name", メーカー名="maker_name", 年間販売台数="year_units",
                前年との差="change", 年末時点の累計台数="cumulative_units",
            ), "年間販売台数")
        )

    mo.vstack([
        mo.md(f"### 歴代ハードの累計販売台数\n最新集計日　{_latest:%Y/%m/%d}"),
        mo.md("2000年1月1日より後に発売された機種が対象です。それ以前の機種は、累計販売記録が不完全なため除外しています。"),
        _table(_lifetime, "累計台数"),
        mo.md(f"### {_year}年の販売状況と年末予測"),
        mo.md("直近52週の平均から年末までを見込み、平均を算出できない機種の予測欄は空欄にします。"),
        _table(_outlook, "年間販売実績"),
        mo.md("### 昨年以前の販売記録"),
        mo.accordion(_past, multiple=True, expanded=list(_past)[:3])
        if _past else mo.md("2000年以降の過去の年次記録はありません。"),
    ])


@app.cell(hide_code=True)
def maker_share_control(alt, g, mo, pl, sales, view):
    from datetime import datetime, timedelta, timezone

    mo.stop(view.value != "メーカーシェア")
    _current_year = datetime.now(timezone(timedelta(hours=9))).year
    maker_yearly_sales = g.yearly_maker_sales(sales).filter(
        pl.col("year").is_between(2000, _current_year) & (pl.col("yearly_units") > 0)
    )
    mo.stop(maker_yearly_sales.is_empty(), mo.md("メーカー別の販売記録がありません。"))
    default_maker_year = maker_yearly_sales["year"].max()
    _years = list(range(2000, _current_year + 1))
    _makers = g.get_maker(maker_yearly_sales)
    _targets = pl.DataFrame({"year": _years}).with_columns(
        left=pl.col("year") - 0.5, right=pl.col("year") + 0.5,
    )
    _pick = alt.selection_point(
        name="maker_year", fields=["year"], on="click", toggle=False,
        clear=False, empty=False, value=[{"year": default_maker_year}],
    )
    _year_axis = alt.Axis(values=_years, format="d", labelAngle=0)
    _year_scale = alt.Scale(domain=[1999.5, _current_year + 0.5], nice=False)
    _x = alt.X("year:Q", title="年", axis=_year_axis, scale=_year_scale)
    _area = alt.Chart(maker_yearly_sales).mark_area().encode(
        x=_x,
        y=alt.Y("yearly_units:Q", stack="zero", title="販売台数（台）"),
        color=alt.Color(
            "maker_name:N", title="メーカー",
            scale=alt.Scale(domain=_makers, range=g.get_maker_colors(_makers)),
            legend=alt.Legend(orient="bottom"),
        ),
    )
    _guide = (
        alt.Chart().transform_filter(_pick)
        .mark_rule(color="#343a46", strokeWidth=2)
        .encode(x=_x)
    )
    # 年の中央から左右半分ずつをクリック領域にして、縦位置に関係なく最寄りの年を選ぶ。
    _click_zones = (
        alt.Chart().mark_rect(opacity=0.001, cursor="pointer")
        .encode(
            x=alt.X("left:Q", axis=_year_axis, scale=_year_scale, title="年"),
            x2="right:Q",
            tooltip=[alt.Tooltip("year:O", title="年")],
        )
        .add_params(_pick)
    )
    _overview = alt.layer(_area, _guide, _click_zones, data=_targets).properties(
        width=max(400, len(_years) * 54), height=255,
    )
    maker_timeline = mo.ui.altair_chart(_overview, chart_selection=False, legend_selection=False)
    mo.vstack([
        mo.md("### メーカー別の年間販売台数"),
        mo.md("グラフを横にスクロールし、年をクリックすると下のシェアと販売内訳が切り替わります。"),
        mo.vstack([maker_timeline]).style({"width": "max-content", "direction": "ltr"})
            .style({"max-width": "100%", "overflow-x": "auto", "direction": "rtl"}),
    ])
    return default_maker_year, maker_timeline, maker_yearly_sales


@app.cell(hide_code=True)
def maker_share_charts(
    alt,
    default_maker_year,
    g,
    maker_timeline,
    maker_yearly_sales,
    mo,
    pl,
    sales,
):
    _years = maker_timeline.selections.get("maker_year", {}).get("year", [])
    _year = int(_years[0]) if _years else default_maker_year
    _heading = mo.md(f"### {_year}年のメーカーシェア")
    _data = (
        maker_yearly_sales.filter(pl.col("year") == _year)
        .sort(["yearly_units", "maker_name"], descending=[True, False])
        .with_columns(share=pl.col("yearly_units") / pl.col("yearly_units").sum())
        .with_row_index("slice_order")
    )
    mo.stop(_data.is_empty(), mo.vstack([_heading, mo.md("この年の販売記録はありません。")]))
    _labels = [
        f"{maker}　{share:.1%}" for maker, share in _data.select("maker_name", "share").iter_rows()
    ]
    _maker_pie = (
        alt.Chart(_data.with_columns(pl.Series("legend_label", _labels)))
        .mark_arc(outerRadius=132)
        .encode(
            theta=alt.Theta("share:Q", stack="zero"),
            order=alt.Order("slice_order:Q", sort="ascending"),
            color=alt.Color(
                "legend_label:N", title="メーカー", sort=_labels,
                scale=alt.Scale(domain=_labels, range=g.get_maker_colors(_data["maker_name"].to_list())),
                legend=alt.Legend(labelLimit=220),
            ),
            tooltip=[
                alt.Tooltip("maker_name:N", title="メーカー"),
                alt.Tooltip("share:Q", title="シェア", format=".1%"),
                alt.Tooltip("yearly_units:Q", title="販売台数", format=","),
            ],
        )
        .properties(width=280, height=280)
    )
    _maker_table = _data.select(
        メーカー="maker_name",
        販売台数="yearly_units",
        シェア="share",
    )
    _hw_data = (
        sales.filter(pl.col("year") == _year)
        .group_by("maker_name", "hw", "full_name")
        .agg(hardware_units=pl.col("units").sum())
        .filter(pl.col("hardware_units") > 0)
        .join(_data.select("maker_name", "slice_order"), on="maker_name")
        .with_columns(share=pl.col("hardware_units") / pl.col("hardware_units").sum())
        .sort(["slice_order", "share", "hw"], descending=[False, True, False])
        .with_row_index("hw_order")
    )
    _hw_labels = [
        f"{name}　{share:.1%}" for name, share in _hw_data.select("full_name", "share").iter_rows()
    ]
    _hw_pie = (
        alt.Chart(_hw_data.with_columns(pl.Series("legend_label", _hw_labels)))
        .mark_arc(outerRadius=132)
        .encode(
            theta=alt.Theta("share:Q", stack="zero"),
            order=alt.Order("hw_order:Q", sort="ascending"),
            color=alt.Color(
                "legend_label:N", title="機種", sort=_hw_labels,
                scale=alt.Scale(domain=_hw_labels, range=g.get_hard_colors(_hw_data["hw"].to_list())),
                legend=alt.Legend(labelLimit=220),
            ),
            tooltip=[
                alt.Tooltip("full_name:N", title="機種名"),
                alt.Tooltip("maker_name:N", title="メーカー"),
                alt.Tooltip("share:Q", title="シェア", format=".1%"),
                alt.Tooltip("hardware_units:Q", title="販売台数", format=","),
            ],
        )
        .properties(width=280, height=280)
    )
    _hw_table = _hw_data.select(
        メーカー="maker_name",
        機種名="full_name",
        販売台数="hardware_units",
        シェア="share",
    )
    _latest = sales["report_date"].max()
    _caption = mo.md(f"{_latest:%Y/%m/%d} 集計分まで") if _year == _latest.year else None
    mo.vstack([
        _heading,
        *([_caption] if _caption is not None else []),
        mo.hstack(
            [
                mo.ui.altair_chart(_maker_pie, chart_selection=False, legend_selection=False),
                mo.ui.table(
                    _maker_table,
                    selection=None, pagination=False, show_column_summaries=False,
                    show_data_types=False,
                    format_mapping={"販売台数": "{:,}", "シェア": "{:.1%}"},
                ),
            ],
            widths=[1, 1], align="start", gap=2,
        ),
        mo.md(f"#### {_year}年の機種別シェア"),
        mo.hstack(
            [
                mo.ui.altair_chart(_hw_pie, chart_selection=False, legend_selection=False),
                mo.ui.table(
                    _hw_table,
                    selection=None, pagination=False, show_column_summaries=False,
                    show_data_types=False,
                    format_mapping={"販売台数": "{:,}", "シェア": "{:.1%}"},
                ),
            ],
            widths=[1, 1], align="start", gap=2,
        ),
    ])


if __name__ == "__main__":
    app.run()
