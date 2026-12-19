import marimo

__generated_with = "0.26.1"
app = marimo.App(width="full", app_title="ゲーム機販売ダッシュボード", css_file="index.css")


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
        await micropip.install(
            ["polars==1.33.1", "pyarrow", "pandas", "jinja2", "altair"]
        )
        # ローカルの開発・分析ツールは Pyodide にインストールしない。
        await micropip.install(f"{_packages}/{_wheel}", deps=False)

    import gamedata as g

    return g, mo


@app.cell(hide_code=True)
def _(g, mo):
    from html import escape as _escape

    def hw_icon(hw, size=24, display_size=None, alt=""):
        if not hw or not g.has_icon(str(hw), size=size):
            return ""
        return g.get_icon_html(str(hw), size=size, display_size=display_size, alt=alt)

    def hw_badge(hw, label=None, size=24, display_size=None):
        _text = str(hw if label is None else label)
        _icon = hw_icon(hw, size=size, display_size=display_size, alt="")
        return f'<span class="gh-hw-cell">{_icon}<span>{_escape(_text)}</span></span>'

    def hw_table_rows(frame, hw_col="hw", name_col="機種", size=24):
        _rows = []
        for _row in frame.to_dicts():
            _hw = _row.pop(hw_col, None)
            if name_col in _row:
                _row[name_col] = mo.Html(hw_badge(_hw, _row[name_col], size=size))
            _rows.append(_row)
        return _rows

    def metric_card(value, label, caption="", direction=None, graphic="", caption_html=None):
        _number, _, _unit = str(value).partition(" ")
        _cap = caption_html if caption_html is not None else _escape(caption)
        return f"""
        <div class="gh-card">
          <div class="gh-label">{_escape(label)}</div>
          <div class="gh-value">{_escape(_number)} <small>{_escape(_unit)}</small></div>
          <div class="gh-caption {direction or ''}">{_cap}</div>
          {graphic}
        </div>"""

    def metric_grid(cards):
        return mo.Html('<div class="gh-grid">' + "".join(cards) + "</div>")

    def weekly_sparkline(values):
        if len(values) < 2:
            return ""
        _peak = max(values) or 1
        _points = " ".join(
            f"{i * 120 / (len(values)-1):.1f},{44 - 40*v/_peak:.1f}"
            for i, v in enumerate(values)
        )
        return f"""
        <svg class="gh-spark" viewBox="0 0 120 48" role="img" aria-label="直近{len(values)}週の販売台数">
          <polygon points="0,48 {_points} 120,48"/>
          <polyline points="{_points}" fill="none" stroke-width="2.5" stroke-linejoin="round"/>
        </svg>"""

    CHART_ACCENT = "#159a8a"
    CHART_RULE = "#7c8fa3"
    _MAKER_COLOR_OVERRIDES = {
        "SONY": "#3b66f5",
        "Microsoft": "#1a9932",
        "PC": "#6e7f91",
    }

    def maker_colors(makers):
        return [
            _MAKER_COLOR_OVERRIDES.get(
                m,
                "#7c8fa3" if c == "black" else c,
            )
            for m, c in zip(makers, g.get_maker_colors(makers), strict=True)
        ]

    def sales_chart(chart, **options):
        _styled = (
            chart.properties(background="transparent")
            .configure_view(stroke=None)
            .configure_axis(domain=False, tickSize=0, labelPadding=7, titlePadding=10,
                            gridColor="#8a9eb5", gridOpacity=0.22, labelFontSize=11)
            .configure_axisX(grid=False)
            .configure_legend(symbolType="circle", labelFontSize=11, rowPadding=4)
            .configure_title(anchor="start", fontSize=15, offset=14)
        )
        return mo.ui.altair_chart(_styled, **options)

    _HERO_LINEUP = [
        ("NS2", "Nintendo Switch2"),
        ("PS5", "PlayStation5"),
        ("NSW", "Nintendo Switch"),
        ("XSX", "Xbox Series X|S"),
        ("PS4", "PlayStation4"),
        ("3DS", "Nintendo 3DS"),
        ("DS", "Nintendo DS"),
        ("Wii", "Wii"),
        ("PS2", "PlayStation2"),
        ("GC", "Nintendo GAMECUBE"),
        ("GBA", "GAME BOY ADVANCE"),
        ("GB", "GAME BOY"),
        ("PS", "PlayStation"),
        ("SATURN", "SEGA SATURN"),
        ("DC", "DreamCast"),
    ]
    _hero_chips = "".join(
        f'<span class="gh-hero-icon-chip" title="{_escape(_name)}">{hw_icon(_hw, size=24, display_size=20, alt=_name)}</span>'
        for _hw, _name in _HERO_LINEUP
        if g.has_icon(_hw, size=24)
    )

    mo.Html(f"""
    <div class="gh-hero">
      <div class="gh-hero-top">
        <span>JAPAN &nbsp;/&nbsp; HARDWARE SALES &nbsp; · &nbsp; V4.0</span>
        <a class="gh-hero-back" href="/">← 週販レポート一覧</a>
      </div>
      <h1>国内ゲーム機販売</h1>
      <div class="gh-hero-icons" aria-label="収録ゲームハード">{_hero_chips}</div>
      <svg viewBox="0 0 300 110" aria-hidden="true">
        <g fill="none" stroke="#68e4df" opacity=".25">
          <path d="M0 80H60L110 30H300 M30 92H72L122 42H300 M90 95L130 55H300"/>
          <circle cx="30" cy="92" r="3"/><circle cx="90" cy="95" r="3"/>
        </g>
        <g transform="translate(153 24) rotate(-10 60 30)">
          <path d="M31 6H89Q107 6 111 24L119 56Q123 78 105 70L84 53H36L15 70Q-3 78 1 56L9 24Q13 6 31 6Z"
            fill="#10233d" stroke="#74efda" stroke-width="3"/>
          <path d="M20 30H42M31 19V41" stroke="#74efda" stroke-width="7"/>
          <circle cx="82" cy="35" r="5" fill="#93adff"/><circle cx="96" cy="23" r="5" fill="#74efda"/>
          <path d="M53 40H65" stroke="#819dbb" stroke-width="3"/>
        </g>
      </svg>
    </div>
    """)
    return (
        CHART_ACCENT,
        CHART_RULE,
        hw_badge,
        hw_icon,
        hw_table_rows,
        maker_colors,
        metric_card,
        metric_grid,
        sales_chart,
        weekly_sparkline,
    )


@app.cell(hide_code=True)
def _(g):
    from datetime import date, timedelta
    import altair as alt
    import polars as pl

    sales = g.load_hard_sales().filter(pl.col("hw") != "PKS")
    annotations = g.load_hard_annotation().filter(pl.col("hw") != "PKS")
    return alt, annotations, date, pl, sales, timedelta


@app.cell(hide_code=True)
def _(mo, sales):
    mo.stop(sales.is_empty(), mo.md("週次販売データがありません。"))
    _weeks = sales["report_date"].unique().sort(descending=True)
    _options = {d.isoformat(): d for d in _weeks}
    week = mo.ui.dropdown(
        _options,
        value=next(iter(_options)),
        searchable=True,
        allow_select_none=False,
        label="基準週（集計末日）",
    )
    _views = [
        "市場の振り返り",
        "機種サマリー",
        "年別比較",
        "ライフサイクル/季節",
        "累計・相対週",
        "販売記録",
        "メーカーシェア",
        "イベント検索",
    ]
    view = mo.ui.tabs({name: "" for name in _views}, value=_views[0])
    mo.Html(f'<div class="gh-nav">{view}</div>')
    return view, week


@app.cell(hide_code=True)
def comparison_mode_state(mo, pl, sales):
    # タブやモードを切り替えても比較条件を保持する。
    CROSS_PALETTE = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7"]

    compare_mode = mo.ui.radio(
        ["単一機種（複数年）", "機種×年 自由比較（最大5組）"],
        value="単一機種（複数年）",
        inline=True,
        label="比較モード",
    )
    compare_calendar_mode = mo.ui.radio(
        ["暦年（1〜12月）", "会計年度（4〜3月）"],
        value="暦年（1〜12月）",
        inline=True,
        label="年度区分",
    )
    cumulative_mode = mo.ui.radio(
        ["累計推移・マイルストーン", "相対週の週販比較（最大5機種）"],
        value="累計推移・マイルストーン",
        inline=True,
        label="表示モード",
    )


    def _default_cross_pairs(year_col):
        _avail_hw = set(sales["hw"].unique().to_list())
        _preferred = [hw for hw in ("NS2", "PS5") if hw in _avail_hw]
        if len(_preferred) < 2:
            _latest_d = sales["report_date"].max()
            _top_active = (
                sales.filter(pl.col("report_date") == _latest_d)
                .sort("units", descending=True)["hw"]
                .to_list()
            )
            for _hw in _top_active:
                if _hw not in _preferred:
                    _preferred.append(_hw)
                if len(_preferred) >= 2:
                    break
        _pairs = []
        for _hw in _preferred[:2]:
            _y = sales.filter(pl.col("hw") == _hw)[year_col].max()
            if _y is not None:
                _pairs.append((_hw, int(_y)))
        return _pairs


    # setter は on_click / on_change ハンドラ内のみから呼ぶ（セル本体から直接呼ばない）。
    cross_items_cal, set_cross_items_cal = mo.state(
        _default_cross_pairs("year"), allow_self_loops=True
    )
    cross_items_fy, set_cross_items_fy = mo.state(
        _default_cross_pairs("fiscal_year"), allow_self_loops=True
    )

    _ns2_max_iw = sales.filter(pl.col("hw") == "NS2")["index_week"].max()
    _default_rel_end = min(100, int(_ns2_max_iw)) if _ns2_max_iw is not None else 100
    rel_week_range, set_rel_week_range = mo.state(
        (1, max(1, _default_rel_end)), allow_self_loops=True
    )

    return (
        CROSS_PALETTE,
        compare_calendar_mode,
        compare_mode,
        cross_items_cal,
        cross_items_fy,
        cumulative_mode,
        rel_week_range,
        set_cross_items_cal,
        set_cross_items_fy,
        set_rel_week_range,
    )


@app.cell(hide_code=True)
def cross_widgets(mo, sales):
    mo.stop(sales.is_empty())
    _cross_hw_df = (
        sales.select("hw", "full_name", "launch_date")
        .unique()
        .sort(["launch_date", "hw"], descending=[True, False], nulls_last=True)
    )
    _cross_hw_options = {
        f"{hw} — {full_name}": hw
        for hw, full_name in _cross_hw_df.select("hw", "full_name").iter_rows()
    }
    cross_hw_select = mo.ui.dropdown(
        _cross_hw_options,
        value=next(iter(_cross_hw_options)),
        searchable=True,
        allow_select_none=False,
        label="機種",
    )
    cross_grain = mo.ui.radio(
        ["週間", "月間", "四半期", "年間"],
        value="週間",
        inline=True,
        label="集計単位",
    )
    cross_ma4_toggle = mo.ui.checkbox(
        value=False,
        label="4週移動平均で平滑化",
    )
    cross_forecast_toggle = mo.ui.checkbox(
        value=True,
        label="進行中年の52週平均予測線を表示",
    )

    return (
        cross_forecast_toggle,
        cross_grain,
        cross_hw_select,
        cross_ma4_toggle,
    )


@app.cell(hide_code=True)
def baseline_control(mo, view, week):
    mo.stop(view.value in ("販売記録", "メーカーシェア", "イベント検索"))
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
        _options,
        value=next(iter(_options)),
        searchable=True,
        allow_select_none=False,
        label="機種",
    )
    return (machine,)


@app.cell(hide_code=True)
def machine_control(compare_mode, machine, mo, view):
    mo.stop(
        view.value
        in (
            "市場の振り返り",
            "ライフサイクル/季節",
            "累計・相対週",
            "販売記録",
            "メーカーシェア",
            "イベント検索",
        )
        or (view.value == "年別比較" and compare_mode.value != "単一機種（複数年）")
    )
    machine

    return


@app.cell(hide_code=True)
def current_data(compare_mode, history, machine, mo, pl, view):
    mo.stop(
        view.value in ("販売記録", "メーカーシェア", "イベント検索", "累計・相対週")
        or (view.value == "年別比較" and compare_mode.value != "単一機種（複数年）")
    )
    machine_history = history.filter(pl.col("hw") == machine.value)
    market_view = view.value == "市場の振り返り"
    scope = history if market_view else machine_history
    mo.stop(
        scope.is_empty(), mo.md("この基準週までに選択した機種の販売記録はありません。")
    )

    return machine_history, market_view, scope


@app.cell(hide_code=True)
def summary_panel(
    annotations,
    g,
    history,
    hw_badge,
    hw_icon,
    hw_table_rows,
    machine,
    machine_history,
    market_view,
    metric_card,
    metric_grid,
    mo,
    pl,
    ranking,
    timedelta,
    view,
    week,
    weekly_sparkline,
):
    from html import escape as _escape_summary

    mo.stop(view.value in ("年別比較", "ライフサイクル/季節", "累計・相対週", "イベント検索"))
    if market_view:
        _current = history.filter(pl.col("report_date") == week.value).sort(
            "units", descending=True
        )
        _total = int(_current["units"].sum()) if _current.height else 0

        _prev_dates = history.filter(pl.col("report_date") < week.value)["report_date"]
        _prev_date = _prev_dates.max() if len(_prev_dates) else None
        _prev_total = (
            int(history.filter(pl.col("report_date") == _prev_date)["units"].sum())
            if _prev_date is not None
            else None
        )
        _wow_diff = (_total - _prev_total) if _prev_total is not None else None
        _wow_pct = (
            (_wow_diff / _prev_total)
            if (_wow_diff is not None and _prev_total)
            else None
        )

        _yoy_target = week.value - timedelta(days=364)
        _yoy_dates = (
            history.select("report_date")
            .unique()
            .with_columns(gap=(pl.col("report_date") - _yoy_target).abs())
            .filter(pl.col("gap") <= timedelta(days=4))
            .sort("gap")
        )
        _yoy_date = _yoy_dates["report_date"][0] if _yoy_dates.height else None
        _yoy_total = (
            int(history.filter(pl.col("report_date") == _yoy_date)["units"].sum())
            if _yoy_date is not None
            else None
        )
        _yoy_diff = (_total - _yoy_total) if _yoy_total is not None else None
        _yoy_pct = (
            (_yoy_diff / _yoy_total) if (_yoy_diff is not None and _yoy_total) else None
        )

        def _fmt_delta(diff, pct):
            if diff is None:
                return "—"
            if pct is None:
                return f"{diff:+,}台"
            return f"{pct:+.1%} / {diff:+,}台"

        def _dir(diff):
            if diff is None or diff == 0:
                return None
            return "increase" if diff > 0 else "decrease"

        _prev_hw = (
            history.filter(pl.col("report_date") == _prev_date).select(
                "hw", prev_units="units"
            )
            if _prev_date is not None
            else pl.DataFrame(
                {
                    "hw": pl.Series([], dtype=pl.String),
                    "prev_units": pl.Series([], dtype=pl.Int64),
                }
            )
        )
        _events = (
            annotations.filter(pl.col("report_date") == week.value)
            .sort(["level", "annotation_date", "id"], descending=[False, True, False])
            .group_by("hw")
            .agg(event=pl.coalesce("desc", "note").str.join(" ／ "))
        )
        _joined = _current.join(
            _prev_hw, on="hw", how="left", maintain_order="left"
        ).join(_events, on="hw", how="left", maintain_order="left")
        _wow_labels = []
        for _u, _pu in _joined.select("units", "prev_units").iter_rows():
            if _pu is None:
                _wow_labels.append("—")
            else:
                _d = _u - _pu
                _p = (_d / _pu) if _pu > 0 else None
                _wow_labels.append(_fmt_delta(_d, _p))

        _sales_table = _joined.with_columns(
            pl.Series("wow_label", _wow_labels),
            share=(pl.col("units") / _total)
            if _total > 0
            else pl.lit(None, dtype=pl.Float64),
        ).select(
            "hw",
            機種="full_name",
            販売台数="units",
            前週比="wow_label",
            週間シェア="share",
            直近のイベント=pl.col("event").fill_null("—"),
        )
        _recent = (
            history.group_by("report_date").agg(pl.col("units").sum())
            .sort("report_date").tail(13)["units"].to_list()
        )
        _leader_html = ""
        _bar = ""
        if _total > 0:
            _top_hw = _current["hw"][0]
            _top_name = _current["full_name"][0]
            _top_share = _current["units"][0] / _total
            _leader_html = (
                f'<span class="gh-leader-caption">'
                f'<span>首位</span>'
                f'{hw_badge(_top_hw, _top_name, size=24, display_size=20)}'
                f'<span>{_top_share:.1%}</span>'
                f'</span>'
            )
            _segments = "".join(
                f'<span style="width:{units/_total:.4%};background:{color}"></span>'
                for units, color in zip(_current["units"], g.get_hard_colors(_current["hw"].to_list()))
            )
            _bar = f'<div class="gh-share" aria-hidden="true">{_segments}</div>'
        _metrics = [
            metric_card(
                f"{_total:,} 台",
                label="週間販売台数",
                caption=f"前週比 {_fmt_delta(_wow_diff, _wow_pct)}",
                direction=_dir(_wow_diff),
                graphic=weekly_sparkline(_recent),
            ),
            metric_card(
                f"{_yoy_pct:+.1%}" if _yoy_pct is not None else "—",
                label="前年同週比",
                caption=(
                    f"{_yoy_diff:+,} 台（{_yoy_date:%Y/%m/%d}比）"
                    if _yoy_diff is not None and _yoy_date is not None
                    else "前年同週データなし"
                ),
                direction=_dir(_yoy_diff),
            ),
            metric_card(
                f"{_current.height} 機種",
                label="集計機種",
                caption_html=_leader_html,
                graphic=_bar,
            ),
        ]
        _table = mo.ui.table(
            hw_table_rows(_sales_table, hw_col="hw", name_col="機種", size=24),
            selection=None,
            pagination=False,
            show_column_summaries=False,
            show_data_types=False,
            format_mapping={"販売台数": "{:,.0f}", "週間シェア": "{:.1%}"},
        )
        _panel = mo.vstack(
            [metric_grid(_metrics), mo.md("### 機種別の販売状況"), _table]
        )
    else:
        _row = ranking.filter(pl.col("hw") == machine.value).row(0, named=True)
        _hw_id = machine.value
        _maker_name = machine_history["maker_name"].first() or "—"
        _launch_date = machine_history["launch_date"].first()
        _launch_label = (
            f"{_launch_date:%Y/%m/%d}" if _launch_date is not None else "不明"
        )
        _launch = machine_history.filter(pl.col("delta_week") == 0)
        _launch_units = (
            f"{_launch['units'].sum():,} 台" if _launch.height else "記録なし"
        )
        _hw_color = g.get_hard_color(_hw_id)
        _hw_icon_48 = hw_icon(_hw_id, size=48, alt=_row["full_name"])
        _icon_block = (
            f'<div class="gh-hw-icon-frame">{_hw_icon_48}</div>' if _hw_icon_48 else ""
        )
        _header_html = mo.Html(f"""
        <div class="gh-machine-header" style="--hw-color: {_escape_summary(_hw_color)};">
          {_icon_block}
          <div class="gh-machine-meta">
            <div class="gh-machine-title">{_escape_summary(_row['full_name'])}</div>
            <div class="gh-machine-pills">
              <span class="gh-machine-pill">メーカー: {_escape_summary(str(_maker_name))}</span>
              <span class="gh-machine-pill">発売日: {_escape_summary(_launch_label)}</span>
              <span class="gh-machine-pill">記録期間: {_row['first']:%Y/%m/%d} 〜 {_row['last']:%Y/%m/%d}</span>
            </div>
          </div>
        </div>
        """)
        _metrics = [
            metric_card(f"{_row['total']:,} 台", label="累計販売台数"),
            metric_card(f"{_row['weeks']:,} 週", label="記録週数"),
            metric_card(_launch_units, label="発売週の販売台数"),
            metric_card(f"{_row['total'] / _row['weeks']:,.0f} 台", label="平均週販"),
            metric_card(
                f"{_row['rank']} 位",
                label="歴代累計順位",
                caption=f"集計対象 {ranking.height} 機種",
            ),
        ]
        _panel = mo.vstack([_header_html, metric_grid(_metrics)])
    mo.Html(f'<div class="gh-detail">{_panel}</div>')


@app.cell(hide_code=True)
def monthly_overview(alt, g, mo, pl, sales_chart, scope, view):
    from datetime import date as _date

    mo.stop(view.value in ("年別比較", "ライフサイクル/季節", "累計・相対週", "イベント検索"))
    _start = _date(2000, 1, 1)
    _last_month = scope["report_date"].max().replace(day=1)
    _periods = (
        pl.date_range(_start, _last_month, interval="1mo", eager=True)
        .dt.strftime("%Y-%m")
        .to_list()
    )
    _months = (
        g.monthly_sales(scope, begin=_start)
        .select(
            pl.date("year", "month", 1).dt.strftime("%Y-%m").alias("period"),
            "hw",
            "monthly_units",
        )
        .with_columns(total=pl.col("monthly_units").sum().over("period"))
    )
    _hardware = g.get_hw(_months)
    brush = alt.selection_interval(name="months", encodings=["x"])
    _overview = (
        alt.Chart(_months)
        .mark_bar()
        .encode(
            x=alt.X(
                "period:O",
                title=None,
                scale=alt.Scale(domain=_periods),
                axis=alt.Axis(labelAngle=-45, labelOverlap=True),
            ),
            y=alt.Y("monthly_units:Q", stack="zero", title="月販（台）"),
            color=alt.Color(
                "hw:N",
                title="機種",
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
    month_chart = sales_chart(_overview, legend_selection=False)
    if _months.is_empty():
        _body = mo.md("2000年1月以降の対象期間に販売記録がありません。")
    else:
        _body = mo.vstack(
            [
                mo.md(
                    "横にスクロールして過去へ移動し、調べたい月をドラッグするか、下の「週販の表示期間」から選ぶと週販が表示されます。"
                ),
                mo.vstack([month_chart])
                .style({"width": "max-content", "direction": "ltr"})
                .style({"max-width": "100%", "overflow-x": "auto", "direction": "rtl"}),
            ]
        )
    _section = mo.vstack([mo.md("### 月間販売台数"), _body])
    mo.Html(f'<div class="gh-section">{_section}</div>')
    return (month_chart,)


@app.cell(hide_code=True)
def weekly_period_controls(mo, scope, view):
    mo.stop(view.value in ("年別比較", "ライフサイクル/季節", "累計・相対週", "イベント検索"))
    _available_months = (
        scope["report_date"]
        .dt.strftime("%Y-%m")
        .unique()
        .sort(descending=True)
        .to_list()
    )
    mo.stop(not _available_months)
    _default_end = _available_months[0]
    _default_start = _available_months[min(5, len(_available_months) - 1)]
    weekly_period_preset = mo.ui.dropdown(
        [
            "グラフ選択（未選択時は直近13週）",
            "直近3ヶ月",
            "直近6ヶ月",
            "直近1年",
            "直近2年",
            "開始・終了月を指定",
        ],
        value="グラフ選択（未選択時は直近13週）",
        allow_select_none=False,
        label="週販の表示期間",
    )
    weekly_start_month = mo.ui.dropdown(
        _available_months,
        value=_default_start,
        searchable=True,
        allow_select_none=False,
        label="開始月",
    )
    weekly_end_month = mo.ui.dropdown(
        _available_months,
        value=_default_end,
        searchable=True,
        allow_select_none=False,
        label="終了月",
    )
    weekly_period_preset
    return weekly_end_month, weekly_period_preset, weekly_start_month


@app.cell(hide_code=True)
def weekly_custom_range(
    mo,
    view,
    weekly_end_month,
    weekly_period_preset,
    weekly_start_month,
):
    mo.stop(view.value in ("年別比較", "ライフサイクル/季節", "累計・相対週", "イベント検索"))
    mo.stop(weekly_period_preset.value != "開始・終了月を指定")
    mo.hstack(
        [weekly_start_month, weekly_end_month],
        wrap=True,
        justify="start",
        align="end",
        gap=2,
    )


@app.cell(hide_code=True)
def annotation_sliders(mo):
    # タブを切り替えても画面ごとの注釈レベルを保持する。
    def _annotation_slider(default_value=3):
        return mo.ui.slider(
            start=0,
            stop=5,
            step=1,
            value=default_value,
            show_value=True,
            label="表示する注釈レベルの上限",
        )

    market_annotation_level = _annotation_slider(3)
    machine_annotation_level = _annotation_slider(3)
    compare_annotation_level = _annotation_slider(3)
    cumulative_annotation_level = _annotation_slider(3)
    cross_annotation_level = _annotation_slider(0)
    rel_week_annotation_level = _annotation_slider(0)

    return (
        compare_annotation_level,
        cross_annotation_level,
        cumulative_annotation_level,
        machine_annotation_level,
        market_annotation_level,
        rel_week_annotation_level,
    )


@app.cell(hide_code=True)
def weekly_ma_controls(mo):
    ma4_toggle = mo.ui.checkbox(value=False, label="4週移動平均")
    ma13_toggle = mo.ui.checkbox(value=False, label="13週移動平均")
    ma52_toggle = mo.ui.checkbox(value=False, label="52週移動平均")
    dim_weekly_line = mo.ui.checkbox(value=False, label="週販グラフを半透明にする")
    return dim_weekly_line, ma13_toggle, ma4_toggle, ma52_toggle


@app.cell(hide_code=True)
def weekly_detail_window(
    g,
    mo,
    month_chart,
    pl,
    scope,
    weekly_end_month,
    weekly_period_preset,
    weekly_start_month,
):
    _preset = weekly_period_preset.value
    _preset_months = {"直近3ヶ月": 3, "直近6ヶ月": 6, "直近1年": 12, "直近2年": 24}

    if _preset == "グラフ選択（未選択時は直近13週）":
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
    elif _preset in _preset_months:
        _all_months = scope["report_date"].dt.strftime("%Y-%m").unique().sort().to_list()
        _picked = _all_months[-_preset_months[_preset] :]
        _rows = scope.filter(pl.col("report_date").dt.strftime("%Y-%m").is_in(_picked))
        _span = " 〜 ".join(dict.fromkeys([_picked[0], _picked[-1]]))
        _label = f"{_preset}（{_span}）"
    else:
        _lo, _hi = sorted([weekly_start_month.value, weekly_end_month.value])
        _ym = pl.col("report_date").dt.strftime("%Y-%m")
        _rows = scope.filter((_ym >= _lo) & (_ym <= _hi))
        mo.stop(_rows.is_empty(), mo.md("指定した期間に販売記録がありません。"))
        _label = " 〜 ".join(dict.fromkeys([_lo, _hi]))

    detail_begin = _rows["report_date"].min()
    detail_end = _rows["report_date"].max()
    detail_hardware = g.get_hw(_rows)
    weekly_window_label = _label
    return detail_begin, detail_end, detail_hardware, weekly_window_label


@app.cell(hide_code=True)
def weekly_detail_heading(
    dim_weekly_line,
    ma13_toggle,
    ma4_toggle,
    ma52_toggle,
    machine_annotation_level,
    market_annotation_level,
    market_view,
    mo,
    weekly_window_label,
):
    _slider = market_annotation_level if market_view else machine_annotation_level
    weekly_annotation_level = _slider.value
    _section = mo.vstack(
        [
            mo.md(f"### 週間販売台数　{weekly_window_label}"),
            mo.hstack(
                [
                    _slider,
                    ma4_toggle,
                    ma13_toggle,
                    ma52_toggle,
                    dim_weekly_line,
                ],
                wrap=True,
                justify="start",
                align="center",
                gap=2,
            ),
        ]
    )
    mo.Html(f'<div class="gh-section">{_section}</div>')
    return (weekly_annotation_level,)


@app.cell(hide_code=True)
def weekly_machine_picker(detail_hardware, g, market_view, mo):
    _names = g.get_hard_dict()
    weekly_machine_toggles = (
        mo.ui.array(
            [
                mo.ui.checkbox(value=True, label=_names.get(hw, hw))
                for hw in detail_hardware
            ]
        )
        if market_view
        else None
    )
    return (weekly_machine_toggles,)


@app.cell(hide_code=True)
def weekly_detail(
    alt,
    detail_begin,
    detail_end,
    detail_hardware,
    dim_weekly_line,
    g,
    ma13_toggle,
    ma4_toggle,
    ma52_toggle,
    mo,
    pl,
    sales,
    sales_chart,
    timedelta,
    weekly_annotation_level,
    weekly_machine_toggles,
):
    _shown = detail_hardware
    if weekly_machine_toggles is not None:
        _shown = [
            hw
            for hw, enabled in zip(
                detail_hardware, weekly_machine_toggles.value, strict=True
            )
            if enabled
        ]
    mo.stop(not _shown, mo.md("表示する機種をオンにしてください。"))
    _chart = g.chart_line_sales(
        hw=_shown,
        begin=detail_begin,
        end=detail_end,
        annotation_level=weekly_annotation_level,
        padding_begin=1,
        padding_end=1,
    )

    # 移動平均と前週比（WoW）・前年同週比（YoY）を付与する。
    _src = sales.filter(pl.col("hw").is_in(_shown)).sort("report_date")
    _yoy_ref = _src.select(
        "hw",
        yoy_match_date=(pl.col("report_date") + pl.duration(days=364)),
        yoy_units="units",
    ).sort("yoy_match_date")
    _enriched_src = (
        _src.join_asof(
            _yoy_ref,
            left_on="report_date",
            right_on="yoy_match_date",
            by="hw",
            strategy="nearest",
            tolerance=timedelta(days=4),
            check_sortedness=False,
        )
        .filter(pl.col("report_date").is_between(detail_begin, detail_end))
        .select(
            "hw",
            "report_date",
            "units",
            "units_diff",
            "yoy_units",
            "ma4w",
            "ma13w",
            "ma52w",
        )
    )

    def _fmt_ratio(diff, base):
        if diff is None:
            return "—"
        if base is not None and base > 0:
            return f"{diff:+,} ({diff / base:+.1%})"
        return f"{diff:+,}"

    _wow_texts = []
    _yoy_texts = []
    for _u, _ud, _yu in _enriched_src.select(
        "units", "units_diff", "yoy_units"
    ).iter_rows():
        _prev = (_u - _ud) if _ud is not None else None
        _wow_texts.append(_fmt_ratio(_ud, _prev))
        _yoy_texts.append(_fmt_ratio((_u - _yu) if _yu is not None else None, _yu))

    _metrics_df = _enriched_src.with_columns(
        pl.Series("wow_text", _wow_texts),
        pl.Series("yoy_text", _yoy_texts),
    ).select("hw", "report_date", "ma4w", "ma13w", "ma52w", "wow_text", "yoy_text")

    # 長期間を選んだときも、描画する列だけをブラウザーに渡す。
    _chart.data = (
        _chart.data.select(
            "hw",
            "report_date",
            "begin_date",
            "units",
            "note",
            pl.col("desc").fill_null(""),
        )
        .join(_metrics_df, on=["hw", "report_date"], how="left")
        .with_columns(
            pl.col("wow_text").fill_null("—"),
            pl.col("yoy_text").fill_null("—"),
        )
    )
    _chart = _chart.encode(
        tooltip=[
            alt.Tooltip("hw:N", title="機種"),
            alt.Tooltip("begin_date:T", title="集計開始", format="%Y/%m/%d"),
            alt.Tooltip("report_date:T", title="集計末日", format="%Y/%m/%d"),
            alt.Tooltip("units:Q", title="週販", format=","),
            alt.Tooltip("wow_text:N", title="前週比"),
            alt.Tooltip("yoy_text:N", title="前年同週比"),
            alt.Tooltip("desc:N", title="イベント"),
        ]
    )
    _dim_sales = dim_weekly_line.value
    if _dim_sales:
        if hasattr(_chart, "layer"):
            _new_layers = [
                _l.encode(opacity=alt.value(0.25))
                if getattr(_l.mark, "type", _l.mark) == "line"
                else _l
                for _l in _chart.layer
            ]
            _chart = alt.layer(*_new_layers, data=_chart.data)
        else:
            _chart = _chart.encode(opacity=alt.value(0.25))

    _ma_specs = [
        (ma4_toggle.value, "ma4w", "4週移動平均", [6, 3]),
        (ma13_toggle.value, "ma13w", "13週移動平均", [2, 3]),
        (ma52_toggle.value, "ma52w", "52週移動平均", [8, 3, 2, 3]),
    ]
    _hw_scale = alt.Scale(domain=_shown, range=g.get_hard_colors(_shown))
    _ma_layers = []
    _active_ma_notes = []
    for _enabled, _col, _label, _dash in _ma_specs:
        if not _enabled:
            continue
        _ma_df = _metrics_df.filter(pl.col(_col).is_not_null())
        if _ma_df.is_empty():
            continue
        _active_ma_notes.append(_label)
        _ma_layers.append(
            alt.Chart(_ma_df)
            .mark_line(
                interpolate="monotone",
                strokeDash=_dash,
                strokeWidth=(2.5 if _dim_sales else 2),
                opacity=(1.0 if _dim_sales else 0.85),
            )
            .encode(
                x=alt.X("report_date:T"),
                y=alt.Y(f"{_col}:Q"),
                color=alt.Color("hw:N", scale=_hw_scale, title="ハード"),
                tooltip=[
                    alt.Tooltip("hw:N", title="機種"),
                    alt.Tooltip("report_date:T", title="集計末日", format="%Y/%m/%d"),
                    alt.Tooltip(f"{_col}:Q", title=_label, format=","),
                ],
            )
        )

    _combined = alt.layer(_chart, *_ma_layers) if _ma_layers else _chart
    _combined = _combined.properties(
        width="container", height=300, title="機種別の週販推移"
    )
    weekly_chart = sales_chart(
        _combined, chart_selection=False, legend_selection=False
    )
    if _active_ma_notes:
        _ma_caption = mo.md(
            f"表示中の移動平均（曲線・破線）: {' ／ '.join(_active_ma_notes)}"
            "（4週: 長破線、13週: 点線、52週: 一点鎖線）"
        )
        _weekly_out = mo.vstack([weekly_chart, _ma_caption])
    else:
        _weekly_out = weekly_chart
    _weekly_out


@app.cell(hide_code=True)
def weekly_ma_guide(mo, view):
    mo.stop(view.value != "機種サマリー")
    _guide_body = mo.md("""
    週間販売台数グラフの上部チェックボックスで **4週・13週・52週の移動平均線（破線の曲線）** を重ねて表示できます。実売（実線）と複数の移動平均線をあわせて見ると、一時的な盛り上がりか、ハード本来の勢いの変化かを切り分けて読み取れます。

    #### 1. それぞれの線が表すもの
    | 線 | 期間 | 読み取れること |
    | :--- | :--- | :--- |
    | **実線（実売）** | 1週間 | その週の販売台数。大型ソフト発売・新型投入・年末商戦などの一時的なスパイクがそのまま出ます。 |
    | **4週移動平均（長破線）** | 約1か月（短期） | 単週のブレをならした**足元の勢い**。直近1か月で伸びているか・落ち着いてきたかが見えます。 |
    | **13週移動平均（点線）** | 約3か月（中期） | 四半期単位の**中期の流れ**。季節商戦やソフト連発によるまとまった波を把握できます。 |
    | **52週移動平均（一点鎖線）** | 1年間（長期） | 年末商戦などの季節変動を1年分すべてならした**ハード本来の基礎体力（長期トレンド）**です。 |

    #### 2. 複数の線から傾向を読み取るポイント
    - **一時的なスパイクか、需要の底上げか（実売 vs 4週・13週）**
      - 実売だけが大きく跳ねてすぐ元に戻る場合は、大型ソフト発売や連休による**単発の押し上げ**です。
      - 実売に続いて 4週線・13週線も一段高い水準で推移する場合は、本体需要そのものが**底上げ**されています。
    - **加速しているか、落ち着いてきたか（短期線 vs 中長期線）**
      - 上から **4週線 ＞ 13週線 ＞ 52週線** の順に並び上向きなら、勢いが強まっている**上昇トレンド**です。
      - 逆に **4週線 ＜ 13週線 ＜ 52週線** で下向きなら、販売ペースが緩やかに低下している**成熟・減速局面**です。
    - **流れの変わり目（線の交差）**
      - 4週線・13週線が **52週線を下から上へ突き抜ける** ときは、過去1年の平均ペースを上回る**再加速のサイン**になりやすいです。
      - 逆に **52週線を上から下へ割り込む** ときは、直近の勢いが年間平均を下回り始めた**減速のサイン**です。
    - **季節変動との見分け方**
      - **52週線が横ばい** なのに 4週線・13週線や実売だけが毎年11〜12月に大きく上振れる場合は、基調の変化ではなくゲーム市場特有の**年末商戦による季節性**と判断できます。
    """).text

    mo.Html(f"""
    <details class="gh-guide">
      <summary>
        📘 移動平均線と実売グラフの読み方（クリックして開く）
      </summary>
      <div class="gh-guide-body">
        {_guide_body}
      </div>
    </details>
    """)


@app.cell(hide_code=True)
def weekly_machine_controls(mo, weekly_machine_toggles):
    mo.stop(weekly_machine_toggles is None)
    weekly_machine_toggles.hstack(wrap=True, justify="start", gap=1)


@app.cell(hide_code=True)
def weekly_detail_table(
    annotations,
    detail_begin,
    detail_end,
    machine,
    machine_history,
    mo,
    pl,
    timedelta,
    view,
):
    mo.stop(view.value != "機種サマリー")
    _yoy_ref = machine_history.select(
        yoy_match_date=(pl.col("report_date") + pl.duration(days=364)),
        yoy_units="units",
    ).sort("yoy_match_date")
    _range = (
        machine_history.sort("report_date")
        .join_asof(
            _yoy_ref,
            left_on="report_date",
            right_on="yoy_match_date",
            strategy="nearest",
            tolerance=timedelta(days=4),
        )
        .filter(pl.col("report_date").is_between(detail_begin, detail_end))
        .sort("report_date")
    )
    _events = (
        annotations.filter(
            (pl.col("hw") == machine.value)
            & pl.col("desc").is_not_null()
            & (pl.col("desc") != "")
        )
        .sort(["level", "annotation_date", "id"], descending=[False, True, False])
        .group_by("report_date")
        .agg(event=pl.col("desc").str.join(" ／ "))
    )

    def _fmt_tbl_delta(diff, base):
        if diff is None:
            return "—"
        if base is not None and base > 0:
            return f"{diff:+,} ({diff / base:+.1%})"
        return f"{diff:+,}"

    _wow_col = []
    _yoy_col = []
    for _u, _ud, _yu in _range.select("units", "units_diff", "yoy_units").iter_rows():
        _prev = (_u - _ud) if _ud is not None else None
        _wow_col.append(_fmt_tbl_delta(_ud, _prev))
        _yoy_col.append(_fmt_tbl_delta((_u - _yu) if _yu is not None else None, _yu))

    _weekly_table = (
        _range.with_columns(
            pl.Series("前週比", _wow_col),
            pl.Series("前年同週比", _yoy_col),
        )
        .join(_events, on="report_date", how="left", maintain_order="left")
        .select(
            集計日="report_date",
            販売台数="units",
            前週比="前週比",
            前年同週比="前年同週比",
            直近のイベント=pl.col("event").fill_null("—"),
            累計台数="sum_units",
            発売からの週数="index_week",
        )
    )
    mo.ui.table(
        _weekly_table,
        selection=None,
        pagination=False,
        show_column_summaries=False,
        show_data_types=False,
        format_mapping={"販売台数": "{:,}", "累計台数": "{:,}"},
    )


@app.cell(hide_code=True)
def compare_year_mode(compare_calendar_mode, compare_mode, mo, view):
    mo.stop(view.value != "年別比較")
    mo.Html(
        f'<div class="gh-mode-bar">{compare_mode}{compare_calendar_mode}</div>'
    )

    return


@app.cell(hide_code=True)
def compare_controls(
    CHART_ACCENT,
    alt,
    compare_calendar_mode,
    compare_mode,
    machine_history,
    mo,
    pl,
    sales_chart,
    view,
):
    mo.stop(
        view.value != "年別比較"
        or compare_mode.value != "単一機種（複数年）"
    )
    _is_fy = compare_calendar_mode.value == "会計年度（4〜3月）"
    _year_col = "fiscal_year" if _is_fy else "year"
    _annual = (
        machine_history.group_by(_year_col)
        .agg(yearly_units=pl.col("units").sum())
        .rename({_year_col: "period_year"})
        .sort("period_year")
        .with_columns(
            period_label=(
                pl.format("FY{}", pl.col("period_year"))
                if _is_fy
                else pl.col("period_year").cast(pl.String)
            )
        )
    )
    initial_years = _annual["period_year"].tail(3).to_list()
    _label_order = _annual["period_label"].to_list()
    _pick = alt.selection_point(
        name="comparison_years",
        fields=["period_year"],
        on="click",
        toggle="true",
        clear=False,
        empty=False,
        value=[{"period_year": y} for y in initial_years],
    )
    _period_title = "会計年度" if _is_fy else "年"
    _overview = (
        alt.Chart(_annual)
        .mark_bar(cursor="pointer")
        .encode(
            x=alt.X(
                "period_label:O",
                sort=_label_order,
                title=_period_title,
                axis=alt.Axis(labelAngle=0),
            ),
            y=alt.Y(
                "yearly_units:Q",
                title="年度販売台数（台）" if _is_fy else "年間販売台数（台）",
            ),
            color=alt.value(CHART_ACCENT),
            opacity=alt.condition(_pick, alt.value(1.0), alt.value(0.32)),
            tooltip=[
                alt.Tooltip("period_label:O", title=_period_title),
                alt.Tooltip(
                    "yearly_units:Q",
                    title="年度販売台数" if _is_fy else "年間販売台数",
                    format=",",
                ),
            ],
        )
        .add_params(_pick)
        .properties(width="container", height=170)
    )
    year_chart = sales_chart(
        _overview, chart_selection=False, legend_selection=False
    )
    _year_options = dict(
        zip(
            _annual["period_label"].reverse().to_list(),
            _annual["period_year"].reverse().to_list(),
            strict=True,
        )
    )
    compare_years_select = mo.ui.multiselect(
        _year_options,
        value=[],
        label=f"比較する{_period_title}を直接選ぶ（空欄時はグラフ選択／直近3{_period_title}）",
    )
    grain = mo.ui.radio(
        ["週間", "月間", "四半期", "年間"], value="週間", inline=True, label="集計単位"
    )
    mo.vstack(
        [
            mo.md(
                f"### {machine_history['full_name'][0]} の{'会計年度別' if _is_fy else '年間'}販売台数"
            ),
            mo.md(
                "棒をタップ／クリックするか、下の選択欄から比較する年を選べます。濃い色の棒が選択中です。"
            ),
            year_chart,
            compare_years_select,
            grain,
        ]
    )
    return compare_years_select, grain, initial_years, year_chart


@app.cell(hide_code=True)
def compare_annotation_control(
    compare_annotation_level,
    compare_mode,
    mo,
    view,
):
    mo.stop(
        view.value != "年別比較"
        or compare_mode.value != "単一機種（複数年）"
    )
    compare_annotation_level


@app.cell(hide_code=True)
def comparison(
    CHART_ACCENT,
    alt,
    annotations,
    compare_annotation_level,
    compare_calendar_mode,
    compare_years_select,
    date,
    grain,
    initial_years,
    machine_history,
    mo,
    pl,
    sales_chart,
    week,
    year_chart,
):
    _is_fy = compare_calendar_mode.value == "会計年度（4〜3月）"
    _year_col = "fiscal_year" if _is_fy else "year"
    _period_title = "会計年度" if _is_fy else "年"

    # 直接選択があれば優先し、未指定時はグラフ選択（初回は直近3年）を使う。
    if compare_years_select.value:
        _years = sorted(int(y) for y in compare_years_select.value)
    elif "comparison_years" in year_chart.selections:
        _years = year_chart.value["period_year"].to_list()
    else:
        _years = initial_years
    mo.stop(not _years, mo.md("上の棒グラフから比較する年を選んでください。"))
    _rows = (
        machine_history.filter(pl.col(_year_col).is_in(_years))
        .sort("report_date")
        .with_columns(
            period_year=pl.col(_year_col),
            period_label=(
                pl.format("FY{}", pl.col(_year_col))
                if _is_fy
                else pl.col(_year_col).cast(pl.String)
            ),
        )
    )
    _label_order = (
        _rows.select("period_year", "period_label")
        .unique()
        .sort("period_year")["period_label"]
        .to_list()
    )
    _events = annotations.filter(
        (pl.col("hw") == _rows["hw"][0])
        & (pl.col("report_date") <= week.value)
        & pl.col("level").is_between(1, compare_annotation_level.value)
    ).sort(["level", "id"])
    _week_events = _events.unique(subset="report_date", keep="first").select(
        "report_date", "note", "desc"
    )

    def _with_events(base):
        labels = (
            base.transform_filter(alt.datum.note != None)
            .mark_text(dy=-9, baseline="bottom")
            .encode(text="note:N")
        )
        return base.mark_line(point=True) + labels

    _grain = grain.value
    _axis_title = {
        "週間": "年度初からの週" if _is_fy else "年初からの週",
        "月間": "会計月（4月〜翌3月）" if _is_fy else "月",
        "四半期": "会計四半期" if _is_fy else "四半期",
        "年間": _period_title,
    }[_grain]

    if _grain == "週間":
        if _is_fy:
            _data = _rows.with_columns(
                _fday=(
                    pl.col("report_date") - pl.date(pl.col("fiscal_year") - 1, 4, 1)
                ).dt.total_days()
                + 1
            ).select(
                "period_year",
                "period_label",
                "units",
                "report_date",
                slot=((pl.col("_fday") - 1) // 7 + 1),
            )
        else:
            _data = _rows.select(
                "period_year",
                "period_label",
                "units",
                "report_date",
                slot=((pl.col("yday") - 1) // 7 + 1),
            )
    elif _grain == "月間":
        _month_col = "fiscal_month" if _is_fy else "month"
        _data = (
            _rows.group_by("period_year", "period_label", _month_col)
            .agg(units=pl.col("units").sum())
            .rename({_month_col: "slot"})
        )
    elif _grain == "四半期":
        _q_col = "fq_num" if _is_fy else "q_num"
        _q_map = (
            {1: "Q1(4-6月)", 2: "Q2(7-9月)", 3: "Q3(10-12月)", 4: "Q4(1-3月)"}
            if _is_fy
            else {1: "Q1(1-3月)", 2: "Q2(4-6月)", 3: "Q3(7-9月)", 4: "Q4(10-12月)"}
        )
        _data = (
            _rows.group_by("period_year", "period_label", _q_col)
            .agg(units=pl.col("units").sum())
            .rename({_q_col: "slot"})
            .with_columns(slot_label=pl.col("slot").replace_strict(_q_map))
        )
        _q_domain = [_q_map[i] for i in (1, 2, 3, 4)]
    else:
        _data = (
            _rows.group_by("period_year", "period_label")
            .agg(units=pl.col("units").sum())
            .sort("period_year")
        )

    _tooltips = [
        alt.Tooltip("period_label:O", title=_period_title),
        alt.Tooltip("units:Q", title="販売台数", format=","),
    ]
    _y = alt.Y("units:Q", title="販売台数（台）")
    _color = alt.Color("period_label:N", title=_period_title, sort=_label_order)

    if _grain in ("週間", "月間"):
        _data = (
            _data.sort(["period_year", "slot"])
            .with_columns(
                gap=pl.col("slot").diff().over("period_year").fill_null(1) != 1
            )
            .with_columns(segment=pl.col("gap").cum_sum().over("period_year"))
        )
        _max_slot = 53 if _grain == "週間" else 12
        _tooltips.append(alt.Tooltip("slot:Q", title=_axis_title))
        if _grain == "週間":
            _tooltips.append(
                alt.Tooltip("report_date:T", title="集計末日", format="%Y/%m/%d")
            )
            _data = _data.join(_week_events, on="report_date", how="left")
            _x_axis = alt.Axis(tickMinStep=1)
        else:
            _ev_y_col = "fiscal_year" if _is_fy else "year"
            _ev_m_col = "fiscal_month" if _is_fy else "month"
            _month_events = (
                _events.with_columns(
                    period_year=pl.col(_ev_y_col).cast(_data.schema["period_year"]),
                    slot=pl.col(_ev_m_col).cast(_data.schema["slot"]),
                )
                .unique(subset=["period_year", "slot"], keep="first")
                .select("period_year", "slot", "note", "desc")
            )
            _data = _data.join(_month_events, on=["period_year", "slot"], how="left")
            _x_axis = (
                alt.Axis(
                    values=list(range(1, 13)),
                    labelExpr="datum.value <= 9 ? (datum.value + 3) + '月' : (datum.value - 9) + '月'",
                )
                if _is_fy
                else alt.Axis(tickMinStep=1)
            )
        _tooltips.append(alt.Tooltip("desc:N", title="イベント"))
        _chart = _with_events(
            alt.Chart(_data.with_columns(pl.col("desc").fill_null(""))).encode(
                x=alt.X(
                    "slot:Q",
                    title=_axis_title,
                    scale=alt.Scale(domain=[1, _max_slot]),
                    axis=_x_axis,
                ),
                y=_y,
                color=_color,
                detail="segment:N",
                order="slot:Q",
                tooltip=_tooltips,
            )
        )
    elif _grain == "四半期":
        _chart = (
            alt.Chart(_data)
            .mark_bar()
            .encode(
                x=alt.X(
                    "slot_label:O",
                    title=_axis_title,
                    scale=alt.Scale(domain=_q_domain),
                    axis=alt.Axis(labelAngle=0),
                ),
                xOffset=alt.XOffset("period_label:N", sort=_label_order),
                y=_y,
                color=_color,
                tooltip=[*_tooltips, alt.Tooltip("slot_label:O", title=_axis_title)],
            )
        )
    else:
        _chart = (
            alt.Chart(_data)
            .mark_bar(color=CHART_ACCENT)
            .encode(
                x=alt.X(
                    "period_label:O",
                    sort=_label_order,
                    title=_period_title,
                    axis=alt.Axis(labelAngle=0),
                ),
                y=_y,
                tooltip=_tooltips,
            )
        )
    comparison_chart = sales_chart(
        _chart.properties(width="container", height=320),
        chart_selection=False,
        legend_selection=False,
    )

    if _is_fy:
        _cumulative_data = (
            _rows.sort("report_date")
            .with_columns(
                day_of_period=(
                    pl.col("report_date") - pl.date(pl.col("fiscal_year") - 1, 4, 1)
                ).dt.total_days()
                + 1,
                period_cum_units=pl.col("units").cum_sum().over("period_year"),
            )
            .select("period_label", "day_of_period", "report_date", "period_cum_units")
            .join(_week_events, on="report_date", how="left")
        )
        _cum_x_title = "年度初（4月1日）からの日数"
        _cum_y_title = "年度累計販売台数（台）"
        _cum_heading = "### 会計年度累計販売台数の推移"
    else:
        _cumulative_data = _rows.select(
            "period_label",
            day_of_period="yday",
            report_date="report_date",
            period_cum_units="yearly_sum_units",
        ).join(_week_events, on="report_date", how="left")
        _cum_x_title = "年初からの日数"
        _cum_y_title = "年間累計販売台数（台）"
        _cum_heading = "### 年間累計販売台数の推移"

    _cum_x = alt.X(
        "day_of_period:Q",
        title=_cum_x_title,
        scale=alt.Scale(domain=[1, 366], nice=False),
    )
    _cum_y = alt.Y("period_cum_units:Q", title=_cum_y_title)
    _cumulative = _with_events(
        alt.Chart(_cumulative_data.with_columns(pl.col("desc").fill_null(""))).encode(
            x=_cum_x,
            y=_cum_y,
            color=_color,
            order="day_of_period:Q",
            tooltip=[
                alt.Tooltip("period_label:O", title=_period_title),
                alt.Tooltip("report_date:T", title="集計末日", format="%Y/%m/%d"),
                alt.Tooltip("period_cum_units:Q", title=_cum_y_title, format=","),
                alt.Tooltip("desc:N", title="イベント"),
            ],
        )
    )

    # 今年（今年度）が表示されている場合、52週平均に基づく年末（年度末）までの予測線を重ねる。
    _cur_period = week.value.year + (1 if (_is_fy and week.value.month >= 4) else 0)
    _forecast_note = None
    if _cur_period in _years:
        _cur_label = f"FY{_cur_period}" if _is_fy else str(_cur_period)
        _cur_rows = _rows.filter(pl.col("period_year") == _cur_period).sort(
            "report_date"
        )
        if not _cur_rows.is_empty():
            _last_row = _cur_rows.tail(1).row(0, named=True)
            _last_date = _last_row["report_date"]
            _ma52 = _last_row["ma52w"]
            _period_start = (
                date(_cur_period - 1, 4, 1) if _is_fy else date(_cur_period, 1, 1)
            )
            _period_end = (
                date(_cur_period, 3, 31) if _is_fy else date(_cur_period, 12, 31)
            )
            if _ma52 is not None and _last_date < _period_end:
                _last_day = (_last_date - _period_start).days + 1
                _end_day = (_period_end - _period_start).days + 1
                _last_cum = (
                    int(_cur_rows["units"].sum())
                    if _is_fy
                    else int(_last_row["yearly_sum_units"])
                )
                _remaining_days = (_period_end - _last_date).days
                _pred_cum = round(_last_cum + _ma52 * _remaining_days / 7)
                _fc_df = pl.DataFrame(
                    {
                        "period_label": [_cur_label, _cur_label],
                        "day_of_period": [_last_day, _end_day],
                        "report_date": [_last_date, _period_end],
                        "period_cum_units": [_last_cum, _pred_cum],
                        "point_kind": ["最新実績", "52週平均予測"],
                        "ma52w_text": [
                            f"{int(_ma52):,} 台/週",
                            f"{int(_ma52):,} 台/週",
                        ],
                    }
                )
                _fc_tips = [
                    alt.Tooltip("period_label:O", title=_period_title),
                    alt.Tooltip("point_kind:N", title="区分"),
                    alt.Tooltip("report_date:T", title="日付", format="%Y/%m/%d"),
                    alt.Tooltip(
                        "period_cum_units:Q", title="予測累計販売台数", format=","
                    ),
                    alt.Tooltip("ma52w_text:N", title="52週平均ペース"),
                ]
                _fc_line = (
                    alt.Chart(_fc_df)
                    .mark_line(strokeDash=[6, 4], strokeWidth=2)
                    .encode(
                        x=_cum_x,
                        y=_cum_y,
                        color=_color,
                        order="day_of_period:Q",
                        tooltip=_fc_tips,
                    )
                )
                _fc_end = (
                    alt.Chart(_fc_df.tail(1))
                    .mark_point(filled=True, size=64)
                    .encode(
                        x=_cum_x,
                        y=_cum_y,
                        color=_color,
                        tooltip=_fc_tips,
                    )
                )
                _cumulative = alt.layer(_cumulative, _fc_line, _fc_end)
                _end_word = "年度末" if _is_fy else "年末"
                _forecast_note = (
                    f"破線は直近52週平均（{int(_ma52):,} 台/週）に基づく{_cur_label}{_end_word}"
                    f"（{_period_end:%Y/%m/%d}）までの予測推移（予測累計: {_pred_cum:,} 台）です。"
                )

    _cumulative = _cumulative.properties(width="container", height=320)
    annual_cumulative_chart = sales_chart(
        _cumulative,
        chart_selection=False,
        legend_selection=False,
    )
    _mode_note = "会計年度（4〜3月）" if _is_fy else "暦年"
    _caption_text = f"集計末日を基準に{_mode_note}で集計。{week.value:%Y/%m/%d} までの記録を表示しています。"
    if _forecast_note is not None:
        _caption_text += f"  \n{_forecast_note}"
    mo.vstack(
        [
            mo.md(f"### {_rows['full_name'][0]} の{_grain}販売台数"),
            comparison_chart,
            mo.md(_cum_heading),
            annual_cumulative_chart,
            mo.md(_caption_text),
        ]
    )


@app.cell(hide_code=True)
def cross_year_picker(
    compare_calendar_mode,
    compare_mode,
    cross_hw_select,
    history,
    mo,
    pl,
    view,
):
    mo.stop(
        view.value != "年別比較"
        or compare_mode.value != "機種×年 自由比較（最大5組）"
    )
    _is_fy = compare_calendar_mode.value == "会計年度（4〜3月）"
    _year_col = "fiscal_year" if _is_fy else "year"
    _avail_years = (
        history.filter(pl.col("hw") == cross_hw_select.value)[_year_col]
        .unique()
        .sort(descending=True)
        .to_list()
    )
    if _avail_years:
        _yr_opts = {
            (f"FY{int(y)}" if _is_fy else f"{int(y)}年"): int(y)
            for y in _avail_years
        }
        cross_year_select = mo.ui.dropdown(
            _yr_opts,
            value=next(iter(_yr_opts)),
            allow_select_none=False,
            label="会計年度" if _is_fy else "年",
        )
    else:
        cross_year_select = mo.ui.dropdown(
            {"記録なし": None},
            value="記録なし",
            allow_select_none=False,
            disabled=True,
            label="会計年度" if _is_fy else "年",
        )

    return (cross_year_select,)


@app.cell(hide_code=True)
def cross_builder_bar(
    CROSS_PALETTE,
    compare_calendar_mode,
    compare_mode,
    cross_hw_select,
    cross_items_cal,
    cross_items_fy,
    cross_year_select,
    history,
    hw_icon,
    mo,
    pl,
    sales,
    set_cross_items_cal,
    set_cross_items_fy,
    view,
):
    from html import escape as _escape_cross

    mo.stop(
        view.value != "年別比較"
        or compare_mode.value != "機種×年 自由比較（最大5組）"
    )
    _is_fy = compare_calendar_mode.value == "会計年度（4〜3月）"
    _year_col = "fiscal_year" if _is_fy else "year"
    _items = list(cross_items_fy() if _is_fy else cross_items_cal())
    _set_items = set_cross_items_fy if _is_fy else set_cross_items_cal

    _sel_hw = cross_hw_select.value
    _sel_yr = cross_year_select.value
    _candidate = (_sel_hw, int(_sel_yr)) if _sel_yr is not None else None
    _already = _candidate in _items if _candidate is not None else False
    _at_limit = len(_items) >= 5


    def _on_add(_):
        if _candidate is None:
            return
        _set_items(
            lambda prev: prev
            if (_candidate in prev or len(prev) >= 5)
            else [*prev, _candidate]
        )


    _add_btn = mo.ui.button(
        label=f"＋ 追加 ({len(_items)}/5)",
        kind="success",
        disabled=(_candidate is None or _already or _at_limit),
        tooltip=(
            "最大5組まで追加できます"
            if _at_limit
            else ("この組み合わせは追加済みです" if _already else "比較リストに追加")
        ),
        on_click=_on_add,
    )

    # プリセットの動的生成（基準週までに実データがある組み合わせのみ有効化）
    _valid_pairs = set(
        (str(h), int(y))
        for h, y in history.select("hw", _year_col).unique().iter_rows()
    )
    _hw_latest_yr = {
        str(h): int(y)
        for h, y in history.group_by("hw")
        .agg(max_y=pl.col(_year_col).max())
        .iter_rows()
    }
    _hw_peak_yr = {
        str(h): int(y)
        for h, y in history.group_by("hw", _year_col)
        .agg(total=pl.col("units").sum())
        .sort(["hw", "total", _year_col], descending=[False, True, True])
        .group_by("hw")
        .first()
        .select("hw", _year_col)
        .iter_rows()
    }


    def _filter_valid(pairs):
        _out = []
        for _p in pairs:
            if _p in _valid_pairs and _p not in _out:
                _out.append(_p)
        return _out[:5]


    _preset_specs = [
        (
            "Switch2 vs PS5（最新）",
            _filter_valid(
                [
                    ("NS2", _hw_latest_yr.get("NS2", -1)),
                    ("PS5", _hw_latest_yr.get("PS5", -1)),
                ]
            ),
        ),
        (
            "Switch2（最新）vs Switch（2020）",
            _filter_valid(
                [
                    ("NS2", _hw_latest_yr.get("NS2", -1)),
                    ("NSW", 2021 if _is_fy else 2020),
                ]
            ),
        ),
        (
            "PS5（2023）vs Switch（2019）",
            _filter_valid(
                [
                    ("PS5", 2024 if _is_fy else 2023),
                    ("NSW", 2020 if _is_fy else 2019),
                ]
            ),
        ),
        (
            "任天堂ピーク年比較",
            _filter_valid(
                [
                    (hw, _hw_peak_yr[hw])
                    for hw in ("NS2", "NSW", "3DS", "DS", "Wii")
                    if hw in _hw_peak_yr
                ]
            ),
        ),
        (
            "PS世代ピーク年比較",
            _filter_valid(
                [
                    (hw, _hw_peak_yr[hw])
                    for hw in ("PS5", "PS4", "PS3", "PS2")
                    if hw in _hw_peak_yr
                ]
            ),
        ),
    ]
    _preset_buttons = [
        mo.ui.button(
            label=_lbl,
            kind="neutral",
            on_click=lambda _, _ps=_ps: _set_items(lambda prev: prev if prev == _ps else list(_ps)),
        )
        for _lbl, _ps in _preset_specs
        if len(_ps) >= 2
    ]

    # 登録済み組み合わせチップ（系列色ドット＋ハードアイコン＋個別削除ボタン）
    _hw_names = dict(sales.select("hw", "full_name").unique().iter_rows())
    _chip_nodes = []
    _rm_buttons = []
    for _idx, (_hw, _yr) in enumerate(_items):
        _col = CROSS_PALETTE[_idx % len(CROSS_PALETTE)]
        _fn = _hw_names.get(_hw, _hw)
        _yr_txt = f"FY{_yr}" if _is_fy else f"{_yr}年"
        _sub_iy = history.filter(
            (pl.col("hw") == _hw) & (pl.col(_year_col) == _yr)
        )["index_year"].unique().sort().to_list()
        if not _sub_iy:
            _meta_txt = "記録なし"
        elif len(_sub_iy) == 1:
            _meta_txt = f"{int(_sub_iy[0])}年目"
        else:
            _meta_txt = f"{int(_sub_iy[0])}〜{int(_sub_iy[-1])}年目"
        _icon_html = hw_icon(_hw, size=24, display_size=18, alt=_fn)
        _rm_btn = mo.ui.button(
            label="×",
            kind="neutral",
            tooltip=f"{_fn} {_yr_txt} を外す",
            on_click=lambda _, _target=(_hw, _yr): _set_items(
                lambda prev: [x for x in prev if x != _target]
            ),
        )
        _rm_buttons.append(_rm_btn)
        _chip_nodes.append(
            mo.Html(
                f'<span class="gh-chip">'
                f'<span class="gh-chip-dot" style="display:inline-block;width:10px;height:10px;border-radius:50%;flex-shrink:0;background:{_col};"></span>'
                f'{_icon_html}'
                f'<span>{_escape_cross(_fn)} · {_escape_cross(_yr_txt)}</span>'
                f'<span class="gh-chip-meta">({_escape_cross(_meta_txt)})</span>'
                f'{_rm_btn}'
                f'</span>'
            )
        )

    _clear_btn = mo.ui.button(
        label="すべてクリア",
        kind="neutral",
        disabled=(len(_items) == 0),
        on_click=lambda _: _set_items(lambda prev: prev if not prev else []),
    )

    _status_hint = None
    if _at_limit:
        _status_hint = mo.md(
            "最大5組まで比較できます。変更するにはいずれかの × を押して外してください。"
        )
    elif _already and _candidate is not None:
        _status_hint = mo.md("選択中の機種・年はすでに比較リストに登録済みです。")

    _registered_block = (
        mo.hstack(
            [*_chip_nodes, _clear_btn],
            wrap=True,
            justify="start",
            align="center",
            gap=1,
        )
        if _chip_nodes
        else mo.callout(
            mo.md(
                "比較対象が未登録です。上の「機種」と「年」を選んで **＋ 追加** を押すか、クイックプリセットを選んでください。"
            ),
            kind="info",
        )
    )

    cross_builder_ui = (_add_btn, _preset_buttons, _rm_buttons, _clear_btn)
    mo.vstack(
        [
            mo.md(f"### 比較する機種 × {'会計年度' if _is_fy else '年'}（{len(_items)} / 5）"),
            mo.hstack(
                [cross_hw_select, cross_year_select, _add_btn],
                wrap=True,
                justify="start",
                align="end",
                gap=1.5,
            ),
            *(
                [
                    mo.hstack(
                        [mo.md("**プリセット:**"), *_preset_buttons],
                        wrap=True,
                        justify="start",
                        align="center",
                        gap=1,
                    )
                ]
                if _preset_buttons
                else []
            ),
            _registered_block,
            *([_status_hint] if _status_hint is not None else []),
        ]
    )

    return


@app.cell(hide_code=True)
def cross_comparison_view(
    CROSS_PALETTE,
    alt,
    annotations,
    compare_calendar_mode,
    compare_mode,
    cross_annotation_level,
    cross_forecast_toggle,
    cross_grain,
    cross_items_cal,
    cross_items_fy,
    cross_ma4_toggle,
    date,
    history,
    hw_icon,
    mo,
    pl,
    sales,
    sales_chart,
    view,
    week,
):
    from html import escape as _escape_cross_tbl

    mo.stop(
        view.value != "年別比較"
        or compare_mode.value != "機種×年 自由比較（最大5組）"
    )
    _is_fy = compare_calendar_mode.value == "会計年度（4〜3月）"
    _year_col = "fiscal_year" if _is_fy else "year"
    _period_title = "会計年度" if _is_fy else "年"
    _items = list(cross_items_fy() if _is_fy else cross_items_cal())
    mo.stop(not _items)

    _hw_names = dict(sales.select("hw", "full_name").unique().iter_rows())
    _frames = []
    _series_order = []
    _series_colors = []
    _series_meta = {}
    _missing_labels = []

    for _idx, (_hw, _yr) in enumerate(_items):
        _yr_txt = f"FY{_yr}" if _is_fy else str(_yr)
        _label = f"{_hw} ({_yr_txt})"
        _short_lbl = f"{_hw} '{str(_yr)[-2:]}"
        _col = CROSS_PALETTE[_idx % len(CROSS_PALETTE)]
        _sub = history.filter(
            (pl.col("hw") == _hw) & (pl.col(_year_col) == _yr)
        ).sort("report_date")
        if _sub.is_empty():
            _missing_labels.append(f"{_hw_names.get(_hw, _hw)} ({_yr_txt})")
            continue
        _series_order.append(_label)
        _series_colors.append(_col)
        _series_meta[_label] = {
            "hw": _hw,
            "full_name": _hw_names.get(_hw, _hw),
            "period_year": _yr,
            "yr_txt": _yr_txt,
            "short_lbl": _short_lbl,
            "color": _col,
        }
        _frames.append(
            _sub.with_columns(
                series_label=pl.lit(_label),
                period_year=pl.lit(int(_yr), dtype=pl.Int32),
            )
        )

    _notices = []
    if _missing_labels:
        _notices.append(
            mo.callout(
                mo.md(
                    f"基準週（{week.value:%Y/%m/%d}）時点で記録がないため除外した組み合わせ: "
                    + " ／ ".join(_missing_labels)
                ),
                kind="info",
            )
        )

    mo.stop(
        not _frames,
        mo.vstack(
            [
                *_notices,
                mo.md("表示できる販売データがありません。組み合わせや基準週を変更してください。"),
            ]
        ),
    )

    _rows = pl.concat(_frames).sort(["series_label", "report_date"])
    _color_scale = alt.Scale(domain=_series_order, range=_series_colors)
    _color = alt.Color(
        "series_label:N",
        title="機種・年",
        sort=_series_order,
        scale=_color_scale,
        legend=alt.Legend(orient="bottom"),
    )

    # イベント注釈（ツールチップ用全件＋ラベル表示用レベル絞り込み）
    _active_hws = list({_series_meta[s]["hw"] for s in _series_order})
    _events_desc = (
        annotations.filter(
            pl.col("hw").is_in(_active_hws)
            & (pl.col("report_date") <= week.value)
            & pl.col("desc").is_not_null()
            & (pl.col("desc") != "")
        )
        .sort(["level", "id"])
        .unique(subset=["hw", "report_date"], keep="first")
        .select("hw", "report_date", "desc")
    )
    _events_note = (
        annotations.filter(
            pl.col("hw").is_in(_active_hws)
            & (pl.col("report_date") <= week.value)
            & pl.col("level").is_between(1, cross_annotation_level.value)
        )
        .sort(["level", "id"])
        .unique(subset=["hw", "report_date"], keep="first")
        .select("hw", "report_date", "note")
    )

    # --- グラフ1: 機種×年 週販（/月間/四半期/年間）比較 ---
    _grain = cross_grain.value
    _axis_title = {
        "週間": "年度初からの週" if _is_fy else "年初からの週",
        "月間": "会計月（4月〜翌3月）" if _is_fy else "月",
        "四半期": "会計四半期" if _is_fy else "四半期",
        "年間": "機種・年",
    }[_grain]

    if _grain == "週間":
        if _is_fy:
            _g1 = _rows.with_columns(
                _fday=(
                    pl.col("report_date") - pl.date(pl.col("fiscal_year") - 1, 4, 1)
                ).dt.total_days()
                + 1
            ).select(
                "series_label",
                "hw",
                "full_name",
                "report_date",
                "index_week",
                "units",
                "ma4w",
                slot=((pl.col("_fday") - 1) // 7 + 1),
            )
        else:
            _g1 = _rows.select(
                "series_label",
                "hw",
                "full_name",
                "report_date",
                "index_week",
                "units",
                "ma4w",
                slot=((pl.col("yday") - 1) // 7 + 1),
            )
        _g1 = (
            _g1.sort(["series_label", "slot"])
            .with_columns(
                gap=pl.col("slot").diff().over("series_label").fill_null(1) != 1,
                single_point=pl.len().over("series_label") == 1,
            )
            .with_columns(segment=pl.col("gap").cum_sum().over("series_label"))
            .join(_events_desc, on=["hw", "report_date"], how="left")
            .join(_events_note, on=["hw", "report_date"], how="left")
            .with_columns(desc=pl.col("desc").fill_null(""))
        )
        _g1_x = alt.X(
            "slot:Q",
            title=_axis_title,
            scale=alt.Scale(domain=[1, 53], nice=False),
            axis=alt.Axis(tickMinStep=1),
        )
        _g1_y = alt.Y("units:Q", title="週間販売台数（台）", scale=alt.Scale(zero=True))
        _g1_tips = [
            alt.Tooltip("series_label:N", title="機種・年"),
            alt.Tooltip("full_name:N", title="機種名"),
            alt.Tooltip("slot:Q", title=_axis_title),
            alt.Tooltip("report_date:T", title="集計末日", format="%Y/%m/%d"),
            alt.Tooltip("index_week:Q", title="発売からの週数"),
            alt.Tooltip("units:Q", title="週間販売台数", format=","),
            alt.Tooltip("ma4w:Q", title="4週移動平均", format=","),
            alt.Tooltip("desc:N", title="イベント"),
        ]
        _g1_base = alt.Chart(_g1).encode(x=_g1_x, y=_g1_y)
        _use_ma4 = cross_ma4_toggle.value
        _g1_layers = [
            _g1_base.mark_line(
                point=(not _use_ma4),
                strokeWidth=(1.5 if _use_ma4 else 2.2),
                opacity=(0.25 if _use_ma4 else 0.95),
            ).encode(
                color=_color,
                detail="segment:N",
                order="slot:Q",
                tooltip=_g1_tips,
            ),
            _g1_base.transform_filter(alt.datum.single_point)
            .mark_point(filled=True, size=60)
            .encode(color=_color, tooltip=_g1_tips),
        ]
        if _use_ma4:
            _ma_sub = _g1.filter(pl.col("ma4w").is_not_null())
            if not _ma_sub.is_empty():
                _g1_layers.append(
                    alt.Chart(_ma_sub)
                    .mark_line(interpolate="monotone", strokeWidth=2.5)
                    .encode(
                        x=_g1_x,
                        y=alt.Y("ma4w:Q"),
                        color=_color,
                        detail="segment:N",
                        order="slot:Q",
                        tooltip=_g1_tips,
                    )
                )
        if cross_annotation_level.value > 0:
            _g1_layers.append(
                _g1_base.transform_filter(alt.datum.note != None)
                .mark_text(dy=-9, baseline="bottom", fontSize=11)
                .encode(color=_color, text="note:N")
            )
        _g1_chart_spec = alt.layer(*_g1_layers)
    elif _grain == "月間":
        _m_col = "fiscal_month" if _is_fy else "month"
        _g1 = (
            _rows.group_by("series_label", "hw", "full_name", _m_col)
            .agg(units=pl.col("units").sum())
            .rename({_m_col: "slot"})
            .sort(["series_label", "slot"])
            .with_columns(
                gap=pl.col("slot").diff().over("series_label").fill_null(1) != 1
            )
            .with_columns(segment=pl.col("gap").cum_sum().over("series_label"))
        )
        _m_axis = (
            alt.Axis(
                values=list(range(1, 13)),
                labelExpr="datum.value <= 9 ? (datum.value + 3) + '月' : (datum.value - 9) + '月'",
            )
            if _is_fy
            else alt.Axis(values=list(range(1, 13)), labelExpr="datum.value + '月'")
        )
        _g1_chart_spec = (
            alt.Chart(_g1)
            .mark_line(point=True, strokeWidth=2.2)
            .encode(
                x=alt.X(
                    "slot:Q",
                    title=_axis_title,
                    scale=alt.Scale(domain=[1, 12], nice=False),
                    axis=_m_axis,
                ),
                y=alt.Y("units:Q", title="月間販売台数（台）", scale=alt.Scale(zero=True)),
                color=_color,
                detail="segment:N",
                order="slot:Q",
                tooltip=[
                    alt.Tooltip("series_label:N", title="機種・年"),
                    alt.Tooltip("full_name:N", title="機種名"),
                    alt.Tooltip("slot:Q", title=_axis_title),
                    alt.Tooltip("units:Q", title="月間販売台数", format=","),
                ],
            )
        )
    elif _grain == "四半期":
        _q_col = "fq_num" if _is_fy else "q_num"
        _q_map = (
            {1: "Q1(4-6月)", 2: "Q2(7-9月)", 3: "Q3(10-12月)", 4: "Q4(1-3月)"}
            if _is_fy
            else {1: "Q1(1-3月)", 2: "Q2(4-6月)", 3: "Q3(7-9月)", 4: "Q4(10-12月)"}
        )
        _q_domain = [_q_map[i] for i in (1, 2, 3, 4)]
        _g1 = (
            _rows.group_by("series_label", "full_name", _q_col)
            .agg(units=pl.col("units").sum())
            .rename({_q_col: "slot"})
            .with_columns(slot_label=pl.col("slot").replace_strict(_q_map))
        )
        _g1_chart_spec = (
            alt.Chart(_g1)
            .mark_bar()
            .encode(
                x=alt.X(
                    "slot_label:O",
                    title=_axis_title,
                    scale=alt.Scale(domain=_q_domain),
                    axis=alt.Axis(labelAngle=0),
                ),
                xOffset=alt.XOffset("series_label:N", sort=_series_order),
                y=alt.Y("units:Q", title="四半期販売台数（台）", scale=alt.Scale(zero=True)),
                color=_color,
                tooltip=[
                    alt.Tooltip("series_label:N", title="機種・年"),
                    alt.Tooltip("full_name:N", title="機種名"),
                    alt.Tooltip("slot_label:O", title=_axis_title),
                    alt.Tooltip("units:Q", title="販売台数", format=","),
                ],
            )
        )
    else:
        _g1 = (
            _rows.group_by("series_label", "full_name")
            .agg(units=pl.col("units").sum())
        )
        _g1_base = alt.Chart(_g1).encode(
            x=alt.X(
                "series_label:O",
                sort=_series_order,
                title=None,
                axis=alt.Axis(labelAngle=0),
            ),
            y=alt.Y("units:Q", title="期間販売台数（台）", scale=alt.Scale(zero=True)),
        )
        _g1_chart_spec = (
            _g1_base.mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
                color=_color,
                tooltip=[
                    alt.Tooltip("series_label:N", title="機種・年"),
                    alt.Tooltip("full_name:N", title="機種名"),
                    alt.Tooltip("units:Q", title="期間販売台数", format=","),
                ],
            )
            + _g1_base.mark_text(dy=-6, baseline="bottom", fontSize=11).encode(
                text=alt.Text("units:Q", format=",")
            )
        )

    _weekly_comp_chart = sales_chart(
        _g1_chart_spec.properties(width="container", height=350),
        chart_selection=False,
        legend_selection=False,
    )

    # --- グラフ2: 1年間累計推移比較（要件3） ---
    if _is_fy:
        _cum_df = (
            _rows.sort(["series_label", "report_date"])
            .with_columns(
                day_of_period=(
                    pl.col("report_date") - pl.date(pl.col("fiscal_year") - 1, 4, 1)
                ).dt.total_days()
                + 1,
                period_cum_units=pl.col("units").cum_sum().over("series_label"),
            )
            .select(
                "series_label",
                "hw",
                "full_name",
                "period_year",
                "day_of_period",
                "report_date",
                "period_cum_units",
                "ma52w",
            )
        )
        _cum_x_title = "会計年度経過（4月〜翌3月）"
        _cum_y_title = "会計年度累計販売台数（台）"
        _cum_heading = "### 会計年度1年間の累計推移比較"
        _month_ticks = [1, 31, 62, 92, 123, 154, 184, 215, 245, 276, 307, 335]
        _month_label_expr = (
            "datum.value == 1 ? '4月' : datum.value == 31 ? '5月' : "
            "datum.value == 62 ? '6月' : datum.value == 92 ? '7月' : "
            "datum.value == 123 ? '8月' : datum.value == 154 ? '9月' : "
            "datum.value == 184 ? '10月' : datum.value == 215 ? '11月' : "
            "datum.value == 245 ? '12月' : datum.value == 276 ? '1月' : "
            "datum.value == 307 ? '2月' : datum.value == 335 ? '3月' : ''"
        )
    else:
        _cum_df = _rows.select(
            "series_label",
            "hw",
            "full_name",
            "period_year",
            day_of_period="yday",
            report_date="report_date",
            period_cum_units="yearly_sum_units",
            ma52w="ma52w",
        )
        _cum_x_title = "年間経過（1月〜12月）"
        _cum_y_title = "年間累計販売台数（台）"
        _cum_heading = "### 1年間の累計推移比較"
        _month_ticks = [1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335]
        _month_label_expr = (
            "datum.value == 1 ? '1月' : datum.value == 32 ? '2月' : "
            "datum.value == 60 ? '3月' : datum.value == 91 ? '4月' : "
            "datum.value == 121 ? '5月' : datum.value == 152 ? '6月' : "
            "datum.value == 182 ? '7月' : datum.value == 213 ? '8月' : "
            "datum.value == 244 ? '9月' : datum.value == 274 ? '10月' : "
            "datum.value == 305 ? '11月' : datum.value == 335 ? '12月' : ''"
        )

    _cum_df = (
        _cum_df.join(_events_desc, on=["hw", "report_date"], how="left")
        .join(_events_note, on=["hw", "report_date"], how="left")
        .with_columns(desc=pl.col("desc").fill_null(""))
    )

    _cum_x = alt.X(
        "day_of_period:Q",
        title=_cum_x_title,
        scale=alt.Scale(domain=[1, 375], nice=False),
        axis=alt.Axis(values=_month_ticks, labelExpr=_month_label_expr),
    )
    _cum_y = alt.Y(
        "period_cum_units:Q", title=_cum_y_title, scale=alt.Scale(zero=True)
    )
    _cum_tips = [
        alt.Tooltip("series_label:N", title="機種・年"),
        alt.Tooltip("full_name:N", title="機種名"),
        alt.Tooltip("report_date:T", title="集計末日", format="%Y/%m/%d"),
        alt.Tooltip("day_of_period:Q", title="経過日数"),
        alt.Tooltip("period_cum_units:Q", title=_cum_y_title, format=","),
        alt.Tooltip("desc:N", title="イベント"),
    ]
    _cum_base = alt.Chart(_cum_df).encode(x=_cum_x, y=_cum_y)
    _cum_layers = [
        _cum_base.mark_line(point=True, strokeWidth=2.2).encode(
            color=_color,
            order="day_of_period:Q",
            tooltip=_cum_tips,
        )
    ]
    if cross_annotation_level.value > 0:
        _cum_layers.append(
            _cum_base.transform_filter(alt.datum.note != None)
            .mark_text(dy=-9, baseline="bottom", fontSize=11)
            .encode(color=_color, text="note:N")
        )

    # 終端ダイレクトラベル
    _cum_ends = (
        _cum_df.sort("day_of_period")
        .group_by("series_label", maintain_order=True)
        .last()
        .with_columns(
            end_tag=pl.col("series_label").replace_strict(
                {s: _series_meta[s]["short_lbl"] for s in _series_order}
            )
        )
    )
    _cum_layers.append(
        alt.Chart(_cum_ends)
        .mark_text(align="left", dx=5, fontSize=11, fontWeight="bold")
        .encode(x=_cum_x, y=_cum_y, color=_color, text="end_tag:N")
    )

    # 進行中年の52週平均予測破線
    _cur_period = week.value.year + (1 if (_is_fy and week.value.month >= 4) else 0)
    _forecast_notes = []
    _no_ma52_labels = []
    if cross_forecast_toggle.value:
        _fc_frames = []
        for _s in _series_order:
            _meta = _series_meta[_s]
            if _meta["period_year"] != _cur_period:
                continue
            _s_rows = _cum_df.filter(pl.col("series_label") == _s).sort("report_date")
            if _s_rows.is_empty():
                continue
            _last = _s_rows.tail(1).row(0, named=True)
            _last_date = _last["report_date"]
            _p_start = (
                date(_cur_period - 1, 4, 1) if _is_fy else date(_cur_period, 1, 1)
            )
            _p_end = (
                date(_cur_period, 3, 31) if _is_fy else date(_cur_period, 12, 31)
            )
            if _last_date >= _p_end:
                continue
            _ma52 = _last["ma52w"]
            if _ma52 is None:
                _no_ma52_labels.append(_s)
                continue
            _last_day = (_last_date - _p_start).days + 1
            _end_day = (_p_end - _p_start).days + 1
            _last_cum = int(_last["period_cum_units"])
            _rem_days = (_p_end - _last_date).days
            _pred_cum = round(_last_cum + _ma52 * _rem_days / 7)
            _fc_frames.append(
                pl.DataFrame(
                    {
                        "series_label": [_s, _s],
                        "day_of_period": [_last_day, _end_day],
                        "report_date": [_last_date, _p_end],
                        "period_cum_units": [_last_cum, _pred_cum],
                        "point_kind": ["最新実績", "52週平均予測"],
                        "ma52w_text": [
                            f"{int(_ma52):,} 台/週",
                            f"{int(_ma52):,} 台/週",
                        ],
                    }
                )
            )
            _end_word = "年度末" if _is_fy else "年末"
            _forecast_notes.append(
                f"{_s}: 直近52週平均（{int(_ma52):,} 台/週）に基づく{_end_word}予測 **{_pred_cum:,} 台**"
            )
        if _fc_frames:
            _fc_all = pl.concat(_fc_frames)
            _fc_tips = [
                alt.Tooltip("series_label:N", title="機種・年"),
                alt.Tooltip("point_kind:N", title="区分"),
                alt.Tooltip("report_date:T", title="日付", format="%Y/%m/%d"),
                alt.Tooltip("period_cum_units:Q", title="予測累計台数", format=","),
                alt.Tooltip("ma52w_text:N", title="52週平均ペース"),
            ]
            _cum_layers.append(
                alt.Chart(_fc_all)
                .mark_line(strokeDash=[6, 4], strokeWidth=2)
                .encode(
                    x=_cum_x,
                    y=_cum_y,
                    color=_color,
                    order="day_of_period:Q",
                    tooltip=_fc_tips,
                )
            )
            _cum_layers.append(
                alt.Chart(_fc_all.filter(pl.col("point_kind") == "52週平均予測"))
                .mark_point(filled=True, size=64)
                .encode(x=_cum_x, y=_cum_y, color=_color, tooltip=_fc_tips)
            )

    _cum_comp_chart = sales_chart(
        alt.layer(*_cum_layers).properties(width="container", height=350),
        chart_selection=False,
        legend_selection=False,
    )

    # --- 比較サマリー表（同進捗日時点の累計比較を含む） ---
    _max_days = [
        int(_cum_df.filter(pl.col("series_label") == _s)["day_of_period"].max())
        for _s in _series_order
    ]
    _common_day = min(_max_days)
    _show_common_col = (
        len(_series_order) >= 2 and (_common_day < 355 or max(_max_days) - _common_day >= 14)
    )
    _common_col_name = f"同進捗日時点累計（{_common_day}日目まで）"

    _tbl_rows = []
    for _s in _series_order:
        _meta = _series_meta[_s]
        _s_raw = _rows.filter(pl.col("series_label") == _s).sort("report_date")
        _s_cum = _cum_df.filter(pl.col("series_label") == _s).sort("day_of_period")
        _iys = _s_raw["index_year"].unique().sort().to_list()
        _iy_txt = (
            f"{int(_iys[0])}年目"
            if len(_iys) == 1
            else f"{int(_iys[0])}〜{int(_iys[-1])}年目"
        )
        _total_u = int(_s_raw["units"].sum())
        _n_wk = _s_raw.height
        _avg_u = round(_total_u / _n_wk) if _n_wk else 0
        _peak = _s_raw.sort(["units", "report_date"], descending=[True, False]).row(
            0, named=True
        )
        _icon = hw_icon(_meta["hw"], size=24, display_size=20, alt=_meta["full_name"])
        _series_html = mo.Html(
            f'<span class="gh-hw-cell">'
            f'<span class="gh-chip-dot" style="display:inline-block;width:10px;height:10px;border-radius:50%;flex-shrink:0;background:{_meta["color"]};"></span>'
            f'{_icon}'
            f'<span>{_escape_cross_tbl(_meta["full_name"])} · {_escape_cross_tbl(_meta["yr_txt"])}</span>'
            f'</span>'
        )
        _row_dict = {
            "機種・年": _series_html,
            "発売年目": _iy_txt,
            "対象週数": f"{_n_wk}週",
            "期間累計": _total_u,
        }
        if _show_common_col:
            _at_common = _s_cum.filter(pl.col("day_of_period") <= _common_day)
            _row_dict[_common_col_name] = (
                int(_at_common["period_cum_units"][-1])
                if not _at_common.is_empty()
                else None
            )
        _row_dict["週平均"] = _avg_u
        _row_dict["最高週販"] = (
            f"{int(_peak['units']):,} 台（{_peak['report_date']:%Y/%m/%d}）"
        )
        _tbl_rows.append(_row_dict)

    _fmt_map = {"期間累計": "{:,}", "週平均": "{:,}"}
    if _show_common_col:
        _fmt_map[_common_col_name] = lambda v: f"{v:,}" if v is not None else "—"

    _summary_table = mo.ui.table(
        _tbl_rows,
        selection=None,
        pagination=False,
        show_column_summaries=False,
        show_data_types=False,
        format_mapping=_fmt_map,
    )

    _ctrl_row = [cross_grain, cross_annotation_level]
    if _grain == "週間":
        _ctrl_row.append(cross_ma4_toggle)
    _ctrl_row.append(cross_forecast_toggle)

    _caption_lines = [
        f"集計末日を基準に{'会計年度（4〜3月）' if _is_fy else '暦年'}で集計。{week.value:%Y/%m/%d} までの記録を表示しています。"
    ]
    if _forecast_notes:
        _caption_lines.append("破線予測: " + " ／ ".join(_forecast_notes))
    if _no_ma52_labels:
        _caption_lines.append(
            "※ 発売52週未満で52週平均を算出できないため予測線を省略: "
            + "、".join(_no_ma52_labels)
        )

    mo.vstack(
        [
            *_notices,
            mo.md(f"### 機種 × {_period_title}の{_grain}販売台数比較"),
            mo.hstack(
                _ctrl_row,
                wrap=True,
                justify="start",
                align="center",
                gap=2,
            ),
            _weekly_comp_chart,
            mo.md(_cum_heading),
            _cum_comp_chart,
            mo.md("  \n".join(_caption_lines)),
            mo.md("### 比較サマリー"),
            _summary_table,
        ]
    )

    return


@app.cell(hide_code=True)
def lifecycle_controls(mo, pl, sales, view):
    mo.stop(view.value != "ライフサイクル/季節")
    _lc_options = dict(
        sales.select("full_name", "hw", "launch_date")
        .unique()
        .sort(["launch_date", "hw"], descending=[True, False], nulls_last=True)
        .select("full_name", "hw")
        .iter_rows()
    )
    _active = set(
        sales.filter(pl.col("report_date") == sales["report_date"].max())["hw"]
    )
    _default_lc_names = [name for name, hw in _lc_options.items() if hw in _active]
    lifecycle_machines = mo.ui.multiselect(
        _lc_options,
        value=_default_lc_names,
        label="ライフサイクル比較機種",
    )
    mo.vstack(
        [
            mo.md("### ライフサイクル曲線（発売年目別の年間販売台数）"),
            lifecycle_machines,
        ]
    )
    return (lifecycle_machines,)


@app.cell(hide_code=True)
def lifecycle_chart(
    alt,
    g,
    history,
    lifecycle_machines,
    mo,
    pl,
    sales_chart,
    view,
):
    mo.stop(view.value != "ライフサイクル/季節")
    mo.stop(
        not lifecycle_machines.value,
        mo.md("ライフサイクル比較機種を選択してください。"),
    )
    _lc_df = (
        history.filter(pl.col("hw").is_in(lifecycle_machines.value))
        .group_by("hw", "full_name", "index_year", "year")
        .agg(lifecycle_units=pl.col("units").sum())
        .sort(["hw", "index_year"])
        .with_columns(year_label=pl.col("year").cast(pl.String))
    )
    _lc_hw = g.get_hw(_lc_df)
    _lc_color = alt.Color(
        "hw:N",
        title="機種",
        scale=alt.Scale(domain=_lc_hw, range=g.get_hard_colors(_lc_hw)),
    )
    _lc_base = alt.Chart(_lc_df).encode(
        x=alt.X(
            "index_year:Q",
            title="発売からの年数（年目）",
            axis=alt.Axis(tickMinStep=1),
        ),
        y=alt.Y("lifecycle_units:Q", title="年間販売台数（台）"),
        color=_lc_color,
    )
    _lc_line = _lc_base.mark_line(point=True).encode(
        order="index_year:Q",
        tooltip=[
            alt.Tooltip("full_name:N", title="機種"),
            alt.Tooltip("index_year:Q", title="発売年目"),
            alt.Tooltip("year:O", title="西暦"),
            alt.Tooltip("lifecycle_units:Q", title="年間販売台数", format=","),
        ],
    )
    _lc_labels = _lc_base.mark_text(
        dy=-10,
        baseline="bottom",
        fontSize=10,
        clip=False,
    ).encode(
        text="year_label:N",
    )
    _lc_chart = (_lc_line + _lc_labels).properties(
        width="container",
        height=340,
        title="ハード別ライフサイクル曲線（発売1年目・2年目…の年間販売台数）",
    )
    sales_chart(_lc_chart, chart_selection=False, legend_selection=False)

    return


@app.cell(hide_code=True)
def seasonality_controls(mo, sales, view):
    mo.stop(view.value != "ライフサイクル/季節")
    _hw_options = dict(
        sales.select("full_name", "hw", "launch_date")
        .unique()
        .sort(["launch_date", "hw"], descending=[True, False], nulls_last=True)
        .select("full_name", "hw")
        .iter_rows()
    )
    _scope_options = {"市場全体（FY2000以降）": "__ALL__", **_hw_options}
    seasonality_scope = mo.ui.dropdown(
        _scope_options,
        value="市場全体（FY2000以降）",
        searchable=True,
        allow_select_none=False,
        label="季節性の対象",
    )
    heatmap_grain = mo.ui.radio(
        ["月別（4〜翌3月）", "週別（年度初からの週）"],
        value="月別（4〜翌3月）",
        inline=True,
        label="ヒートマップ粒度",
    )
    mo.vstack(
        [
            mo.md("### 季節性（年末年始商戦）分析（会計年度ベース：4〜翌3月）"),
            mo.hstack(
                [seasonality_scope, heatmap_grain], wrap=True, justify="start", gap=2
            ),
        ]
    )

    return heatmap_grain, seasonality_scope


@app.cell(hide_code=True)
def seasonality_lifecycle(
    CHART_ACCENT,
    CHART_RULE,
    alt,
    heatmap_grain,
    history,
    hw_table_rows,
    mo,
    pl,
    sales_chart,
    seasonality_scope,
    view,
):
    mo.stop(view.value != "ライフサイクル/季節")
    if seasonality_scope.value == "__ALL__":
        _target_df = history.filter(pl.col("fiscal_year") >= 2000)
        _scope_label = "市場全体（FY2000以降）"
    else:
        _target_df = history.filter(pl.col("hw") == seasonality_scope.value)
        mo.stop(
            _target_df.is_empty(),
            mo.md("この基準週までに選択した機種の販売記録はありません。"),
        )
        _scope_label = _target_df["full_name"][0]

    # 1. 季節性ヒートマップ（会計年度：4月〜翌3月）
    if heatmap_grain.value == "月別（4〜翌3月）":
        _hm_df = (
            _target_df.group_by("fiscal_year", "fiscal_month")
            .agg(units=pl.col("units").sum())
            .sort(["fiscal_year", "fiscal_month"])
            .with_columns(
                fy_label=pl.format("FY{}", pl.col("fiscal_year")),
                cal_month=pl.when(pl.col("fiscal_month") <= 9)
                .then(pl.format("{}月", pl.col("fiscal_month") + 3))
                .otherwise(pl.format("翌{}月", pl.col("fiscal_month") - 9)),
            )
        )
        _hm_x = alt.X(
            "fiscal_month:O",
            title="月（4月〜翌3月）",
            scale=alt.Scale(domain=list(range(1, 13))),
            axis=alt.Axis(
                labelAngle=0,
                labelExpr="datum.value <= 9 ? (datum.value + 3) + '月' : (datum.value - 9) + '月'",
            ),
        )
        _hm_tip_x = alt.Tooltip("cal_month:N", title="月")
    else:
        _hm_df = (
            _target_df.with_columns(
                fweek=(
                    (
                        pl.col("report_date")
                        - pl.date(pl.col("fiscal_year") - 1, 4, 1)
                    ).dt.total_days()
                    // 7
                    + 1
                )
            )
            .group_by("fiscal_year", "fweek")
            .agg(units=pl.col("units").sum())
            .sort(["fiscal_year", "fweek"])
            .with_columns(fy_label=pl.format("FY{}", pl.col("fiscal_year")))
        )
        _hm_x = alt.X(
            "fweek:O",
            title="年度初（4月1日）からの週",
            axis=alt.Axis(labelAngle=0, labelOverlap=True),
        )
        _hm_tip_x = alt.Tooltip("fweek:O", title="年度週")

    _fy_order = (
        _hm_df.select("fiscal_year", "fy_label")
        .unique()
        .sort("fiscal_year")["fy_label"]
        .to_list()
    )
    _n_years = len(_fy_order) or 1
    _heatmap = (
        alt.Chart(_hm_df)
        .mark_rect()
        .encode(
            x=_hm_x,
            y=alt.Y("fy_label:O", title="会計年度", sort=_fy_order),
            color=alt.Color(
                "units:Q",
                title="販売台数（台）",
                scale=alt.Scale(scheme="inferno", type="log"),
            ),
            tooltip=[
                alt.Tooltip("fy_label:O", title="会計年度"),
                _hm_tip_x,
                alt.Tooltip("units:Q", title="販売台数", format=","),
            ],
        )
        .properties(
            width="container",
            height=max(200, _n_years * 18),
            title=f"季節性ヒートマップ（{_scope_label}・{heatmap_grain.value}）",
        )
    )
    _heatmap_view = sales_chart(
        _heatmap, chart_selection=False, legend_selection=False
    )

    # 2. 年末年始商戦集中度（会計年度内の11月・12月・翌1月構成比推移）
    _holiday_months = [11, 12, 1]
    _ye_conc = (
        _target_df.group_by("fiscal_year")
        .agg(
            fy_units=pl.col("units").sum(),
            holiday_units=pl.col("units")
            .filter(pl.col("month").is_in(_holiday_months))
            .sum(),
            nov_dec_units=pl.col("units")
            .filter(pl.col("month").is_in([11, 12]))
            .sum(),
            jan_units=pl.col("units").filter(pl.col("month") == 1).sum(),
            fy_weeks=pl.col("report_date").n_unique(),
        )
        .filter(pl.col("fy_units") > 0)
        .with_columns(
            holiday_share=pl.col("holiday_units") / pl.col("fy_units"),
            fy_label=pl.format("FY{}", pl.col("fiscal_year")),
            season_span=pl.format(
                "{}/11〜{}/01",
                pl.col("fiscal_year") - 1,
                pl.col("fiscal_year"),
            ),
        )
        .sort("fiscal_year")
    )
    _ye_order = _ye_conc["fy_label"].to_list()

    # 市場全体平均は完了済み会計年度（48週以上）で算出して進行中年度の偏りを防ぐ
    _market_ye_conc = (
        history.filter(pl.col("fiscal_year") >= 2000)
        .group_by("fiscal_year")
        .agg(
            fy_units=pl.col("units").sum(),
            holiday_units=pl.col("units")
            .filter(pl.col("month").is_in(_holiday_months))
            .sum(),
            fy_weeks=pl.col("report_date").n_unique(),
        )
        .filter((pl.col("fy_units") > 0) & (pl.col("fy_weeks") >= 48))
        .with_columns(holiday_share=pl.col("holiday_units") / pl.col("fy_units"))
    )
    _market_avg_share = (
        float(_market_ye_conc["holiday_share"].mean())
        if not _market_ye_conc.is_empty()
        else None
    )

    _conc_line = (
        alt.Chart(_ye_conc)
        .mark_line(point=True, color=CHART_ACCENT)
        .encode(
            x=alt.X(
                "fy_label:O",
                title="会計年度",
                sort=_ye_order,
                axis=alt.Axis(labelAngle=-45),
            ),
            y=alt.Y(
                "holiday_share:Q",
                title="11〜翌1月構成比",
                axis=alt.Axis(format=".0%"),
                scale=alt.Scale(zero=True),
            ),
            tooltip=[
                alt.Tooltip("fy_label:O", title="会計年度"),
                alt.Tooltip("season_span:N", title="商戦期"),
                alt.Tooltip("holiday_share:Q", title="11〜翌1月構成比", format=".1%"),
                alt.Tooltip("holiday_units:Q", title="11〜翌1月販売台数", format=","),
                alt.Tooltip("nov_dec_units:Q", title="うち11〜12月", format=","),
                alt.Tooltip("jan_units:Q", title="うち翌1月", format=","),
                alt.Tooltip("fy_units:Q", title="年度販売台数", format=","),
                alt.Tooltip("fy_weeks:Q", title="年度集計週数"),
            ],
        )
    )
    _conc_layers = [_conc_line]
    if _market_avg_share is not None:
        _avg_label_text = (
            f"市場全体平均（FY2000以降の完了年度）: {_market_avg_share:.1%}"
        )
        _avg_df = pl.DataFrame(
            {"avg_share": [_market_avg_share], "label": [_avg_label_text]}
        )
        _conc_layers.append(
            alt.Chart(_avg_df)
            .mark_rule(strokeDash=[4, 4], color=CHART_RULE, strokeWidth=1.5)
            .encode(
                y=alt.Y("avg_share:Q"),
                tooltip=[alt.Tooltip("label:N", title="基準線")],
            )
        )
        _conc_layers.append(
            alt.Chart(_avg_df)
            .mark_text(
                align="left",
                baseline="bottom",
                dy=-4,
                fontSize=11,
                color=CHART_RULE,
            )
            .encode(
                x=alt.value(4),
                y=alt.Y("avg_share:Q"),
                text="label:N",
            )
        )
    _conc_chart = sales_chart(
        alt.layer(*_conc_layers).properties(
            width="container",
            height=240,
            title=f"年度販売に占める年末年始商戦（11〜翌1月）の構成比推移（{_scope_label}）",
        ),
        chart_selection=False,
        legend_selection=False,
    )

    # 3. 歴代の年末年始商戦（11月・12月・翌1月：月ベース）販売台数ランキング
    _fy_by_hw = _target_df.group_by("fiscal_year", "hw").agg(
        fy_hw_units=pl.col("units").sum()
    )
    _holiday_rank = (
        _target_df.filter(pl.col("month").is_in(_holiday_months))
        .group_by("fiscal_year", "hw", "full_name")
        .agg(
            holiday_units=pl.col("units").sum(),
            holiday_weeks=pl.col("report_date").n_unique(),
        )
        .join(_fy_by_hw, on=["fiscal_year", "hw"], how="left")
        .with_columns(
            holiday_share=pl.when(pl.col("fy_hw_units") > 0)
            .then(pl.col("holiday_units") / pl.col("fy_hw_units"))
            .otherwise(None),
            fy_label=pl.format("FY{}", pl.col("fiscal_year")),
            season_span=pl.format(
                "{}/11〜{}/01",
                pl.col("fiscal_year") - 1,
                pl.col("fiscal_year"),
            ),
        )
        .sort(["holiday_units", "fiscal_year"], descending=[True, True])
        .head(20)
        .with_row_index("順位", offset=1)
        .select(
            "順位",
            "hw",
            会計年度="fy_label",
            商戦期="season_span",
            機種="full_name",
            年末年始台数="holiday_units",
            集計週数="holiday_weeks",
            年度販売台数="fy_hw_units",
            年度比="holiday_share",
        )
    )
    _holiday_table = (
        mo.md("11〜翌1月の販売記録がありません。")
        if _holiday_rank.is_empty()
        else mo.ui.table(
            hw_table_rows(_holiday_rank, hw_col="hw", name_col="機種", size=24),
            selection=None,
            pagination=False,
            show_column_summaries=False,
            show_data_types=False,
            format_mapping={
                "年末年始台数": "{:,}",
                "年度販売台数": "{:,}",
                "年度比": "{:.1%}",
            },
        )
    )

    mo.vstack(
        [
            _heatmap_view,
            _conc_chart,
            mo.md(
                f"#### 歴代の年末年始商戦（11〜翌1月・月ベース）販売台数ランキング（{_scope_label}・上位20件）"
            ),
            _holiday_table,
        ]
    )

    return


@app.cell(hide_code=True)
def cumulative_widgets(mo, pl, sales):
    mo.stop(sales.is_empty())
    _options = dict(
        sales.select("full_name", "hw", "launch_date")
        .unique()
        .sort(["launch_date", "hw"], descending=[True, False], nulls_last=True)
        .select("full_name", "hw")
        .iter_rows()
    )
    _active = set(
        sales.filter(pl.col("report_date") == sales["report_date"].max())["hw"]
    )
    cumulative_machines = mo.ui.multiselect(
        _options,
        value=[name for name, hw in _options.items() if hw in _active],
        label="表示する機種",
    )
    cumulative_max_week = mo.ui.slider(
        start=1,
        stop=600,
        value=200,
        show_value=True,
        label="表示週の最大値",
    )
    cumulative_target_week = mo.ui.number(
        start=0,
        stop=600,
        step=1,
        value=0,
        label="比較する発売後週数（0でグラフ選択）",
    )

    # 相対週の週販比較用ウィジェット（初期値: 現行機ライバル NS2 vs PS5）
    _hw_to_name = {hw: name for name, hw in _options.items()}
    _default_rel_hws = [hw for hw in ("NS2", "PS5") if hw in _hw_to_name]
    if len(_default_rel_hws) < 2:
        _latest_active = (
            sales.filter(pl.col("report_date") == sales["report_date"].max())
            .sort("units", descending=True)["hw"]
            .to_list()
        )
        for _hw in _latest_active:
            if _hw not in _default_rel_hws:
                _default_rel_hws.append(_hw)
            if len(_default_rel_hws) >= 2:
                break
    rel_week_machines = mo.ui.multiselect(
        _options,
        value=[_hw_to_name[hw] for hw in _default_rel_hws],
        max_selections=5,
        label="比較する機種（最大5機種）",
    )
    rel_week_ma_mode = mo.ui.radio(
        ["なし", "4週移動平均", "13週移動平均"],
        value="なし",
        inline=True,
        label="移動平均線",
    )
    rel_week_dim_line = mo.ui.checkbox(
        value=False,
        label="週販（実売）を半透明にする",
    )
    rel_week_year_rules = mo.ui.checkbox(
        value=True,
        label="発売年区切り線（52週ごと）を表示",
    )

    return (
        cumulative_machines,
        cumulative_max_week,
        cumulative_target_week,
        rel_week_dim_line,
        rel_week_ma_mode,
        rel_week_machines,
        rel_week_year_rules,
    )


@app.cell(hide_code=True)
def cumulative_mode_bar(cumulative_mode, mo, view):
    mo.stop(view.value != "累計・相対週")
    mo.Html(f'<div class="gh-mode-bar">{cumulative_mode}</div>')

    return


@app.cell(hide_code=True)
def cumulative_controls(
    cumulative_annotation_level,
    cumulative_machines,
    cumulative_max_week,
    cumulative_mode,
    cumulative_target_week,
    mo,
    view,
):
    mo.stop(
        view.value != "累計・相対週"
        or cumulative_mode.value != "累計推移・マイルストーン"
    )
    mo.vstack(
        [
            mo.md("### 発売からの累計販売台数"),
            cumulative_machines,
            mo.hstack(
                [cumulative_max_week, cumulative_target_week, cumulative_annotation_level],
                wrap=True,
                justify="start",
                gap=2,
            ),
        ]
    )


@app.cell(hide_code=True)
def cumulative_plot(
    CHART_RULE,
    alt,
    annotations,
    cumulative_annotation_level,
    cumulative_machines,
    cumulative_max_week,
    cumulative_mode,
    cumulative_target_week,
    g,
    history,
    mo,
    pl,
    sales_chart,
    view,
    week,
):
    mo.stop(
        view.value != "累計・相対週"
        or cumulative_mode.value != "累計推移・マイルストーン"
    )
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
            pl.col("level").is_between(1, cumulative_annotation_level.value)
            & (pl.col("report_date") <= week.value)
        )
        .sort(["level", "id"])
        .unique(subset=["hw", "report_date"], keep="first")
        .select("hw", "report_date", "note", "desc")
    )
    _hardware = g.get_hw(cumulative_rows)
    _x = alt.X(
        "index_week:Q",
        title="発売からの週数",
        scale=alt.Scale(domain=[0.5, cumulative_max_week.value + 0.5], nice=False),
        axis=alt.Axis(tickMinStep=1),
    )
    _y = alt.Y("sum_units:Q", title="累計販売台数（台）", scale=alt.Scale(zero=True))
    _color = alt.Color(
        "hw:N",
        title="機種",
        scale=alt.Scale(domain=_hardware, range=g.get_hard_colors(_hardware)),
        legend=alt.Legend(offset=32),
    )
    _data = cumulative_rows.join(
        _events, on=["hw", "report_date"], how="left"
    ).with_columns(
        single_point=pl.len().over("hw") == 1,
        desc=pl.col("desc").fill_null(""),
    )
    _end_df = (
        cumulative_rows.sort("index_week")
        .group_by("hw", maintain_order=True)
        .last()
    )
    _icon_urls = [
        g.get_icon_data_uri(_hw, size=24) if g.has_icon(_hw, size=24) else None
        for _hw in _end_df["hw"].to_list()
    ]
    _endpoints = _end_df.with_columns(
        pl.Series("icon_url", _icon_urls, dtype=pl.String)
    ).filter(pl.col("icon_url").is_not_null())
    _pick = alt.selection_point(
        name="cumulative_target",
        fields=["index_week", "sum_units"],
        nearest=True,
        on="click[!length(data('cumulative_target_store'))]",
        clear="click[length(data('cumulative_target_store'))]",
        toggle=False,
        empty=False,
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
        color=_color,
        order="index_week:Q",
    )
    _single_points = (
        _base.transform_filter(alt.datum.single_point)
        .mark_point(filled=True)
        .encode(color=_color)
    )
    _guides = alt.Chart(_data).transform_filter(_pick)
    _vertical = _guides.mark_rule(strokeDash=[4, 3], color=CHART_RULE).encode(x=_x)
    _horizontal = _guides.mark_rule(strokeDash=[4, 3], color=CHART_RULE).encode(y=_y)
    _labels = (
        _base.transform_filter(alt.datum.note != None)
        .mark_text(
            dy=-9,
            baseline="bottom",
        )
        .encode(color=_color, text="note:N")
    )
    _end_icons = (
        alt.Chart(_endpoints)
        .mark_image(width=22, height=22, align="left", dx=4, clip=False)
        .encode(x=_x, y=_y, url="icon_url:N")
    )
    _targets = _base.mark_point(opacity=0).encode(tooltip=_tips).add_params(_pick)
    _manual_week = int(cumulative_target_week.value) if cumulative_target_week.value else 0
    _layers = [_curve, _single_points, _vertical, _horizontal, _labels, _end_icons, _targets]
    if _manual_week > 0:
        _manual_guide = (
            alt.Chart(pl.DataFrame({"index_week": [_manual_week]}))
            .mark_rule(strokeDash=[4, 3], color=CHART_RULE, strokeWidth=1.5)
            .encode(x=_x)
        )
        _layers.append(_manual_guide)
    _plot = alt.layer(*_layers).properties(
        width="container",
        height=540,
    )
    cumulative_chart = sales_chart(
        _plot, chart_selection=False, legend_selection=False
    )
    mo.vstack(
        [
            mo.md(
                "グラフ内をタップ／クリックするか、上の「比較する発売後週数」を入力するとガイド線と下の比較表が更新されます。"
            ),
            cumulative_chart,
        ]
    )
    return cumulative_chart, cumulative_rows


@app.cell(hide_code=True)
def cumulative_tables(
    cumulative_chart,
    cumulative_mode,
    cumulative_rows,
    cumulative_target_week,
    hw_table_rows,
    mo,
    pl,
    view,
):
    mo.stop(
        view.value != "累計・相対週"
        or cumulative_mode.value != "累計推移・マイルストーン"
    )
    _manual_week = int(cumulative_target_week.value) if cumulative_target_week.value else 0
    if _manual_week > 0:
        _target_week = _manual_week
        _at_week = cumulative_rows.filter(pl.col("index_week") == _target_week)
        _target_units = (
            int(_at_week["sum_units"].max()) if not _at_week.is_empty() else None
        )
    else:
        _target = cumulative_chart.selections.get("cumulative_target", {})
        _weeks = _target.get("index_week", [])
        _units = _target.get("sum_units", [])
        _first_week = cumulative_rows.filter(pl.col("index_week") == 1)
        _target_week = int(_weeks[0]) if _weeks else 1
        _target_units = int(_units[0]) if _units else _first_week["sum_units"].max()

    _week_table = (
        cumulative_rows.select("hw", "full_name")
        .unique()
        .join(
            cumulative_rows.filter(pl.col("index_week") == _target_week).select(
                "hw", "sum_units", "report_date"
            ),
            on="hw",
            how="left",
        )
        .sort(["sum_units", "hw"], descending=[True, False], nulls_last=True)
        .select("hw", 機種="full_name", 累計販売台数="sum_units", 集計末日="report_date")
    )
    if _target_units is None:
        _reach_title = "### 指定累計台数の到達週"
        _reach_panel = mo.md(
            f"表示中の機種に第{_target_week}週の記録がありません。週数を変更するかグラフ上の実績点を選んでください。"
        )
    else:
        _reach_title = f"### {_target_units:,} 台以上に達した週"
        _reach_table = (
            cumulative_rows.filter(pl.col("sum_units") >= _target_units)
            .sort(["index_week", "hw"])
            .unique(subset="hw", keep="first", maintain_order=True)
            .select("hw", 機種="full_name", 相対週数="index_week", 集計末日="report_date")
        )
        _reach_panel = (
            mo.md("表示範囲内に指定台数以上に達した機種はありません。")
            if _reach_table.is_empty()
            else mo.ui.table(
                hw_table_rows(_reach_table, hw_col="hw", name_col="機種", size=24),
                selection=None,
                pagination=False,
                show_column_summaries=False,
            )
        )
    mo.vstack(
        [
            mo.md(f"### 第{_target_week}週の累計販売台数"),
            mo.ui.table(
                hw_table_rows(_week_table, hw_col="hw", name_col="機種", size=24),
                selection=None,
                pagination=False,
                show_column_summaries=False,
            ),
            mo.md(_reach_title),
            _reach_panel,
        ]
    )


@app.cell(hide_code=True)
def milestone_controls(cumulative_mode, mo, view):
    mo.stop(
        view.value != "累計・相対週"
        or cumulative_mode.value != "累計推移・マイルストーン"
    )
    milestone_scope = mo.ui.radio(
        ["選択中の機種", "全機種（2000年以降発売）"],
        value="選択中の機種",
        inline=True,
        label="比較対象",
    )
    milestone_bar_target = mo.ui.dropdown(
        {
            f"{millions * 100:,}万台": millions * 1_000_000
            for millions in (*range(1, 11), 15, 20, 25, 30)
        },
        value="500万台",
        allow_select_none=False,
        label="横棒グラフで比較するマイルストーン",
    )
    mo.vstack(
        [
            mo.md("### マイルストーン到達スピード比較"),
            mo.md(
                "各累計台数に到達した発売からの週数と集計末日を比較します（基準週までの全期間・★は最速到達）。"
            ),
            mo.hstack(
                [milestone_scope, milestone_bar_target],
                wrap=True,
                justify="start",
                gap=2,
            ),
        ]
    )
    return milestone_bar_target, milestone_scope


@app.cell(hide_code=True)
def milestone_matrix(
    alt,
    cumulative_machines,
    cumulative_mode,
    g,
    history,
    milestone_bar_target,
    milestone_scope,
    mo,
    pl,
    sales_chart,
    view,
):
    mo.stop(
        view.value != "累計・相対週"
        or cumulative_mode.value != "累計推移・マイルストーン"
    )
    _milestones = [
        ("100万台", 1_000_000),
        ("300万台", 3_000_000),
        ("500万台", 5_000_000),
        ("1,000万台", 10_000_000),
        ("2,000万台", 20_000_000),
        ("3,000万台", 30_000_000),
    ]
    _src = (
        history.filter(pl.col("hw").is_in(cumulative_machines.value))
        if milestone_scope.value == "選択中の機種"
        else history.filter(pl.col("launch_date") > pl.date(2000, 1, 1))
    )
    mo.stop(_src.is_empty(), mo.md("比較対象の販売記録がありません。"))

    _hw_meta = (
        _src.group_by("hw", "full_name")
        .agg(max_sum=pl.col("sum_units").max())
        .sort(["max_sum", "hw"], descending=[True, False])
    )
    _reached = {}
    for _label, _th in _milestones:
        _hits = (
            _src.filter(pl.col("sum_units") >= _th)
            .sort(["index_week", "report_date"])
            .group_by("hw")
            .first()
            .select("hw", "index_week", "report_date")
        )
        _reached[_label] = {_hw: (int(_w), _d) for _hw, _w, _d in _hits.iter_rows()}

    _fastest = {
        _label: min((_w for _w, _ in _hits.values()), default=None)
        for _label, _hits in _reached.items()
    }

    _rows = []
    for _hw, _name in _hw_meta.select("hw", "full_name").iter_rows():
        _row = {"機種": _name}
        for _label, _ in _milestones:
            _hit = _reached[_label].get(_hw)
            if _hit is None:
                _row[_label] = "—"
            else:
                _w, _d = _hit
                _mark = "★ " if _w == _fastest[_label] else ""
                _row[_label] = f"{_mark}{_w:,}週 ({_d:%Y/%m/%d})"
        _rows.append(_row)

    _matrix_df = pl.DataFrame(_rows)

    def _style_fastest(_row, column, value):
        if column != "機種" and isinstance(value, str) and value.startswith("★ "):
            return {"backgroundColor": "var(--gh-table-highlight)", "fontWeight": "bold"}
        return {}

    _matrix_table = mo.ui.table(
        _matrix_df,
        selection=None,
        pagination=False,
        show_column_summaries=False,
        show_data_types=False,
        style_cell=_style_fastest,
    )

    # 選択マイルストーンの横棒グラフ（到達週数が短い＝速い順）
    _target_th = milestone_bar_target.value
    _target_label = milestone_bar_target.selected_key
    _bar_rows = (
        _src.filter(pl.col("sum_units") >= _target_th)
        .sort(["index_week", "report_date"])
        .group_by("hw", "full_name")
        .first()
        .sort(["index_week", "hw"])
    )
    if _bar_rows.is_empty():
        _bar_panel = mo.md(f"{_target_label}に到達した機種は比較対象内にありません。")
    else:
        _hw_list = _bar_rows["hw"].to_list()
        _name_list = _bar_rows["full_name"].to_list()
        _base = alt.Chart(_bar_rows).encode(
            y=alt.Y(
                "full_name:N",
                sort=_name_list,
                title=None,
                axis=alt.Axis(labelLimit=240),
            ),
            x=alt.X("index_week:Q", title="到達までの週数（短いほど高速）"),
        )
        _bars = _base.mark_bar(cornerRadiusEnd=3).encode(
            color=alt.Color(
                "hw:N",
                scale=alt.Scale(domain=_hw_list, range=g.get_hard_colors(_hw_list)),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("full_name:N", title="機種"),
                alt.Tooltip("index_week:Q", title="到達週数", format=","),
                alt.Tooltip("report_date:T", title="到達集計末日", format="%Y/%m/%d"),
            ],
        )
        _texts = _base.mark_text(style="guide-label", align="left", dx=4, fontSize=11).encode(
            text=alt.Text("index_week:Q", format=","),
        )
        _bar_panel = sales_chart(
            (_bars + _texts).properties(
                width="container",
                height=max(140, _bar_rows.height * 26),
                title=f"{_target_label}到達までの週数比較",
            ),
            chart_selection=False,
            legend_selection=False,
        )

    mo.vstack([_bar_panel, _matrix_table])


@app.cell(hide_code=True)
def rel_week_controls(
    cumulative_mode,
    history,
    mo,
    pl,
    rel_week_annotation_level,
    rel_week_dim_line,
    rel_week_ma_mode,
    rel_week_machines,
    rel_week_range,
    rel_week_year_rules,
    set_rel_week_range,
    view,
):
    mo.stop(
        view.value != "累計・相対週"
        or cumulative_mode.value != "相対週の週販比較（最大5機種）"
    )
    _lo, _hi = rel_week_range()
    _selected_hws = rel_week_machines.value
    _global_max_w = int(history["index_week"].max() or 200)
    _sel_max_w = (
        int(history.filter(pl.col("hw").is_in(_selected_hws))["index_week"].max() or 0)
        if _selected_hws
        else 0
    )
    _slider_max = min(_global_max_w, max(_sel_max_w, _hi, 104))
    _lo = max(1, min(_lo, _slider_max))
    _hi = max(_lo, min(_hi, _slider_max))


    def _apply_rel_bounds(new_lo, new_hi):
        if new_lo is None or new_hi is None:
            return
        a, b = sorted((int(new_lo), int(new_hi)))
        a = max(1, min(a, _global_max_w))
        b = max(a, min(b, _global_max_w))
        set_rel_week_range(lambda prev: prev if prev == (a, b) else (a, b))


    _preset_defs = [
        ("1年目 (1〜52週)", (1, min(52, _global_max_w))),
        ("2年目 (53〜104週)", (53, min(104, _global_max_w))),
        ("50〜100週", (50, min(100, _global_max_w))),
        ("3年目 (105〜156週)", (105, min(156, _global_max_w))),
        ("初動2年 (1〜104週)", (1, min(104, _global_max_w))),
        ("初動5年 (1〜260週)", (1, min(260, _global_max_w))),
        ("全期間", (1, _slider_max)),
    ]
    _preset_buttons = [
        mo.ui.button(
            label=_lbl,
            kind="neutral",
            on_click=lambda _, _rng=_rng: set_rel_week_range(lambda prev: prev if prev == _rng else _rng),
        )
        for _lbl, _rng in _preset_defs
    ]

    _start_num = mo.ui.number(
        start=1,
        stop=_global_max_w,
        step=1,
        value=_lo,
        debounce=True,
        label="開始週",
        on_change=lambda v: _apply_rel_bounds(v, _hi),
    )
    _end_num = mo.ui.number(
        start=1,
        stop=_global_max_w,
        step=1,
        value=_hi,
        debounce=True,
        label="終了週",
        on_change=lambda v: _apply_rel_bounds(_lo, v),
    )
    _range_slider = mo.ui.range_slider(
        start=1,
        stop=_slider_max,
        step=1,
        value=[_lo, _hi],
        debounce=True,
        show_value=True,
        full_width=True,
        label="相対週の範囲（発売からの週数）",
        on_change=lambda v: _apply_rel_bounds(v[0], v[1]),
    )

    _ma_row = [rel_week_ma_mode]
    if rel_week_ma_mode.value != "なし":
        _ma_row.append(rel_week_dim_line)
    _ma_row.extend([rel_week_annotation_level, rel_week_year_rules])

    rel_week_controls_ui = (_preset_buttons, _start_num, _end_num, _range_slider)
    mo.vstack(
        [
            mo.md("### 相対週基準の週間販売台数比較（発売からの経過週）"),
            rel_week_machines,
            mo.hstack(
                [mo.md("**クイック区間:**"), *_preset_buttons],
                wrap=True,
                justify="start",
                align="center",
                gap=1,
            ),
            mo.hstack(
                [_start_num, _end_num],
                wrap=True,
                justify="start",
                align="end",
                gap=2,
            ),
            _range_slider,
            mo.hstack(_ma_row, wrap=True, justify="start", align="center", gap=2),
        ]
    )

    return


@app.cell(hide_code=True)
def rel_week_view(
    CHART_RULE,
    alt,
    annotations,
    cumulative_mode,
    g,
    history,
    hw_table_rows,
    mo,
    pl,
    rel_week_annotation_level,
    rel_week_dim_line,
    rel_week_ma_mode,
    rel_week_machines,
    rel_week_range,
    rel_week_year_rules,
    sales_chart,
    view,
    week,
):
    mo.stop(
        view.value != "累計・相対週"
        or cumulative_mode.value != "相対週の週販比較（最大5機種）"
    )
    _selected_hws = rel_week_machines.value
    mo.stop(not _selected_hws, mo.md("比較する機種を選択してください（最大5機種）。"))

    _lo, _hi = sorted(rel_week_range())
    _hw_ranges = (
        history.filter(pl.col("hw").is_in(_selected_hws))
        .group_by("hw", "full_name")
        .agg(
            min_iw=pl.col("index_week").min(),
            max_iw=pl.col("index_week").max(),
        )
    )
    _range_map = {
        r["hw"]: (r["full_name"], int(r["min_iw"]), int(r["max_iw"]))
        for r in _hw_ranges.iter_rows(named=True)
    }

    _rel_rows = (
        history.filter(
            pl.col("hw").is_in(_selected_hws)
            & pl.col("index_week").is_between(_lo, _hi)
        )
        .sort("report_date")
        .unique(subset=["hw", "index_week"], keep="last")
        .select(
            "hw",
            "full_name",
            "report_date",
            "index_week",
            "index_year",
            "units",
            "sum_units",
            "ma4w",
            "ma13w",
        )
    )

    _present_hws = set(_rel_rows["hw"].unique().to_list())
    _missing_notes = []
    for _hw in _selected_hws:
        if _hw not in _present_hws:
            if _hw in _range_map:
                _fn, _mn, _mx = _range_map[_hw]
                _missing_notes.append(
                    f"{_fn}（記録範囲: 第{_mn}〜{_mx}週）"
                )
            else:
                _missing_notes.append(f"{_hw}（基準週までに記録なし）")

    _notice_blocks = []
    if _missing_notes:
        _notice_blocks.append(
            mo.callout(
                mo.md(
                    f"指定区間（第{_lo}〜{_hi}週）に記録がないため除外した機種: "
                    + " ／ ".join(_missing_notes)
                ),
                kind="info",
            )
        )

    mo.stop(
        _rel_rows.is_empty(),
        mo.vstack(
            [
                *_notice_blocks,
                mo.md(
                    f"指定区間（第{_lo}〜{_hi}週）に選択機種の販売記録がありません。区間または機種を変更してください。"
                ),
            ]
        ),
    )

    _shown_hw = [hw for hw in _selected_hws if hw in _present_hws]
    _hw_colors = g.get_hard_colors(_shown_hw)
    _color_scale = alt.Scale(domain=_shown_hw, range=_hw_colors)

    # 欠損週で線が無理に結ばれないようセグメント分け
    _plot_df = (
        _rel_rows.sort(["hw", "index_week"])
        .with_columns(
            gap=pl.col("index_week").diff().over("hw").fill_null(1) != 1,
            single_point=pl.len().over("hw") == 1,
        )
        .with_columns(segment=pl.col("gap").cum_sum().over("hw"))
    )

    _events_all = (
        annotations.filter(
            pl.col("hw").is_in(_shown_hw)
            & (pl.col("report_date") <= week.value)
            & pl.col("desc").is_not_null()
            & (pl.col("desc") != "")
        )
        .sort(["level", "id"])
        .unique(subset=["hw", "report_date"], keep="first")
        .select("hw", "report_date", "desc")
    )
    _events_label = (
        annotations.filter(
            pl.col("hw").is_in(_shown_hw)
            & (pl.col("report_date") <= week.value)
            & pl.col("level").is_between(1, rel_week_annotation_level.value)
        )
        .sort(["level", "id"])
        .unique(subset=["hw", "report_date"], keep="first")
        .select("hw", "report_date", "note")
    )

    _plot_df = (
        _plot_df.join(_events_all, on=["hw", "report_date"], how="left")
        .join(_events_label, on=["hw", "report_date"], how="left")
        .with_columns(desc=pl.col("desc").fill_null(""))
    )

    _x = alt.X(
        "index_week:Q",
        title="発売からの週数",
        scale=alt.Scale(
            domain=[max(0.5, _lo - 0.5), _hi + 0.5],
            nice=False,
        ),
        axis=alt.Axis(tickMinStep=1),
    )
    _y = alt.Y("units:Q", title="週間販売台数（台）", scale=alt.Scale(zero=True))
    _color = alt.Color(
        "hw:N",
        title="機種",
        scale=_color_scale,
        legend=alt.Legend(orient="bottom"),
    )
    _tips = [
        alt.Tooltip("full_name:N", title="機種"),
        alt.Tooltip("index_week:Q", title="発売からの週数"),
        alt.Tooltip("index_year:Q", title="発売年目"),
        alt.Tooltip("report_date:T", title="集計末日", format="%Y/%m/%d"),
        alt.Tooltip("units:Q", title="週間販売台数", format=","),
        alt.Tooltip("ma4w:Q", title="4週移動平均", format=","),
        alt.Tooltip("sum_units:Q", title="累計販売台数", format=","),
        alt.Tooltip("desc:N", title="イベント"),
    ]

    _ma_choice = rel_week_ma_mode.value
    _dim_actual = _ma_choice != "なし" and rel_week_dim_line.value

    _layers = []

    # 発売年区切り線（52週ごと）
    if rel_week_year_rules.value:
        _marks = [
            {"index_week": _k * 52, "year_label": f"{_k}年"}
            for _k in range(1, _hi // 52 + 1)
            if _lo <= _k * 52 <= _hi
        ]
        if _marks:
            _mark_df = pl.DataFrame(_marks)
            _layers.append(
                alt.Chart(_mark_df)
                .mark_rule(strokeDash=[3, 3], color=CHART_RULE, opacity=0.45)
                .encode(x=_x)
            )
            _layers.append(
                alt.Chart(_mark_df)
                .mark_text(
                    align="left",
                    dx=4,
                    dy=10,
                    fontSize=11,
                    color=CHART_RULE,
                )
                .encode(x=_x, y=alt.value(0), text="year_label:N")
            )

    _base = alt.Chart(_plot_df).encode(x=_x, y=_y)
    _main_line = _base.mark_line(
        point=(_hi - _lo <= 60 and not _dim_actual),
        strokeWidth=2.0,
        opacity=(0.25 if _dim_actual else 0.95),
    ).encode(
        color=_color,
        detail="segment:N",
        order="index_week:Q",
        tooltip=_tips,
    )
    _single_pts = (
        _base.transform_filter(alt.datum.single_point)
        .mark_point(filled=True, size=64)
        .encode(color=_color, tooltip=_tips)
    )
    _layers.extend([_main_line, _single_pts])

    # 移動平均オーバーレイ
    if _ma_choice != "なし":
        _ma_col, _ma_dash = (
            ("ma4w", [6, 3]) if _ma_choice == "4週移動平均" else ("ma13w", [2, 3])
        )
        _ma_df = _plot_df.filter(pl.col(_ma_col).is_not_null())
        if not _ma_df.is_empty():
            _layers.append(
                alt.Chart(_ma_df)
                .mark_line(
                    interpolate="monotone",
                    strokeDash=_ma_dash,
                    strokeWidth=(2.6 if _dim_actual else 2.0),
                    opacity=(1.0 if _dim_actual else 0.85),
                )
                .encode(
                    x=_x,
                    y=alt.Y(f"{_ma_col}:Q"),
                    color=_color,
                    detail="segment:N",
                    order="index_week:Q",
                    tooltip=[
                        alt.Tooltip("full_name:N", title="機種"),
                        alt.Tooltip("index_week:Q", title="発売からの週数"),
                        alt.Tooltip("report_date:T", title="集計末日", format="%Y/%m/%d"),
                        alt.Tooltip(f"{_ma_col}:Q", title=_ma_choice, format=","),
                    ],
                )
            )

    # イベント注釈ラベル
    if rel_week_annotation_level.value > 0:
        _layers.append(
            _base.transform_filter(alt.datum.note != None)
            .mark_text(dy=-9, baseline="bottom", fontSize=11)
            .encode(color=_color, text="note:N")
        )

    # 終端ハードアイコン
    _end_df = (
        _plot_df.sort("index_week").group_by("hw", maintain_order=True).last()
    )
    _end_icons_list = [
        g.get_icon_data_uri(_hw, size=24) if g.has_icon(_hw, size=24) else None
        for _hw in _end_df["hw"].to_list()
    ]
    _endpoints = _end_df.with_columns(
        pl.Series("icon_url", _end_icons_list, dtype=pl.String)
    ).filter(pl.col("icon_url").is_not_null())
    if not _endpoints.is_empty():
        _layers.append(
            alt.Chart(_endpoints)
            .mark_image(width=20, height=20, align="left", dx=4, clip=False)
            .encode(x=_x, y=_y, url="icon_url:N")
        )

    _rel_chart = sales_chart(
        alt.layer(*_layers).properties(
            width="container",
            height=380,
            title=f"相対週別の週間販売台数（第{_lo}週〜第{_hi}週）",
        ),
        chart_selection=False,
        legend_selection=False,
    )

    # 区間サマリー集計 + 横棒グラフ
    _span_weeks = _hi - _lo + 1
    _summary_rows = []
    _bar_records = []
    for _hw in _shown_hw:
        _sub = _rel_rows.filter(pl.col("hw") == _hw).sort("index_week")
        _fn = _sub["full_name"][0]
        _first_d = _sub["report_date"].min()
        _last_d = _sub["report_date"].max()
        _cnt = _sub.height
        _sum_u = int(_sub["units"].sum())
        _avg_u = round(_sum_u / _cnt) if _cnt else 0
        _peak = _sub.sort(["units", "index_week"], descending=[True, False]).row(
            0, named=True
        )
        _start_cum = int(_sub["sum_units"][0])
        _end_cum = int(_sub["sum_units"][-1])
        _max_iw_all = _range_map[_hw][2] if _hw in _range_map else int(_sub["index_week"].max())
        _weeks_label = (
            f"{_cnt}週（第{_max_iw_all}週まで）"
            if _max_iw_all < _hi
            else f"{_cnt}週"
        )
        _summary_rows.append(
            {
                "hw": _hw,
                "機種": _fn,
                "該当実期間": f"{_first_d:%Y/%m/%d} 〜 {_last_d:%Y/%m/%d}",
                "対象週数": _weeks_label,
                "区間合計": _sum_u,
                "区間平均週販": _avg_u,
                "区間ピーク週販": f"{int(_peak['units']):,} 台（第{int(_peak['index_week'])}週・{_peak['report_date']:%Y/%m/%d}）",
                "区間開始時累計": _start_cum,
                "区間終了時累計": _end_cum,
            }
        )
        _bar_records.append({"hw": _hw, "full_name": _fn, "interval_units": _sum_u})

    _bar_df = pl.DataFrame(_bar_records).sort(
        ["interval_units", "hw"], descending=[True, False]
    )
    _bar_order = _bar_df["full_name"].to_list()
    _bar_base = alt.Chart(_bar_df).encode(
        y=alt.Y(
            "full_name:N",
            sort=_bar_order,
            title=None,
            axis=alt.Axis(labelLimit=240),
        ),
        x=alt.X("interval_units:Q", title="区間合計販売台数（台）"),
    )
    _bar_chart = sales_chart(
        (
            _bar_base.mark_bar(cornerRadiusEnd=3).encode(
                color=alt.Color("hw:N", scale=_color_scale, legend=None),
                tooltip=[
                    alt.Tooltip("full_name:N", title="機種"),
                    alt.Tooltip("interval_units:Q", title="区間合計", format=","),
                ],
            )
            + _bar_base.mark_text(
                style="guide-label", align="left", dx=4, fontSize=11
            ).encode(text=alt.Text("interval_units:Q", format=","))
        ).properties(
            width="container",
            height=max(110, _bar_df.height * 30),
            title=f"第{_lo}週〜第{_hi}週の区間合計販売台数",
        ),
        chart_selection=False,
        legend_selection=False,
    )

    _summary_df = pl.DataFrame(_summary_rows).sort(
        ["区間合計", "hw"], descending=[True, False]
    )
    _summary_table = mo.ui.table(
        hw_table_rows(_summary_df, hw_col="hw", name_col="機種", size=24),
        selection=None,
        pagination=False,
        show_column_summaries=False,
        show_data_types=False,
        format_mapping={
            "区間合計": "{:,}",
            "区間平均週販": "{:,}",
            "区間開始時累計": "{:,}",
            "区間終了時累計": "{:,}",
        },
    )

    mo.vstack(
        [
            *_notice_blocks,
            _rel_chart,
            mo.md(
                "発売月が異なるため、年末商戦（11〜12月）が来る相対週は機種ごとにずれます。各週の実日付はツールチップおよび下表の「該当実期間」で確認できます。"
            ),
            mo.md(f"### 指定区間（第{_lo}週〜第{_hi}週・最大{_span_weeks}週間）の比較サマリー"),
            _bar_chart,
            _summary_table,
        ]
    )

    return


@app.cell(hide_code=True)
def sales_records_controls(mo, sales, view):
    mo.stop(view.value != "販売記録")
    _latest_rec = sales["report_date"].max()
    records_color_mode = mo.ui.radio(
        ["機種色", "メーカー色"],
        value="機種色",
        inline=True,
        label="グラフの色分け",
    )
    records_highlight_active = mo.ui.checkbox(
        value=True,
        label="現行機をハイライト",
    )
    mo.vstack(
        [
            mo.md(f"### 歴代ハードの累計販売台数\n最新集計日　{_latest_rec:%Y/%m/%d}"),
            mo.md(
                "2000年1月1日より後に発売された機種が対象です。それ以前の機種は、累計販売記録が不完全なため除外しています。"
            ),
            mo.hstack(
                [records_color_mode, records_highlight_active],
                wrap=True,
                justify="start",
                gap=2,
            ),
        ]
    )
    return records_color_mode, records_highlight_active


@app.cell(hide_code=True)
def sales_records(
    alt,
    g,
    hw_table_rows,
    maker_colors,
    mo,
    pl,
    records_color_mode,
    records_highlight_active,
    sales,
    sales_chart,
    view,
):
    mo.stop(view.value != "販売記録")
    _latest = sales["report_date"].max()
    _year = _latest.year
    _active_hw = set(sales.filter(pl.col("report_date") == _latest)["hw"].to_list())

    _lifetime_raw = (
        sales.filter(pl.col("launch_date") > pl.date(2000, 1, 1))
        .group_by("hw", "full_name", "maker_name", "launch_date")
        .agg(total=pl.col("units").sum(), weeks=pl.col("report_date").n_unique())
        .sort(["total", "hw"], descending=[True, False])
        .with_columns(
            is_active=pl.col("hw").is_in(list(_active_hw)),
            status=pl.when(pl.col("hw").is_in(list(_active_hw)))
            .then(pl.lit("現行機"))
            .otherwise(pl.lit("その他")),
        )
    )
    _hw_order = _lifetime_raw["hw"].to_list()
    _name_order = _lifetime_raw["full_name"].to_list()
    _makers = g.get_maker(_lifetime_raw)

    _color_enc = (
        alt.Color(
            "hw:N",
            scale=alt.Scale(domain=_hw_order, range=g.get_hard_colors(_hw_order)),
            legend=None,
        )
        if records_color_mode.value == "機種色"
        else alt.Color(
            "maker_name:N",
            title="メーカー",
            scale=alt.Scale(domain=_makers, range=maker_colors(_makers)),
            legend=alt.Legend(orient="bottom"),
        )
    )
    _opacity_enc = (
        alt.condition(alt.datum.is_active, alt.value(1.0), alt.value(0.42))
        if records_highlight_active.value
        else alt.value(0.92)
    )
    _base_bar = alt.Chart(_lifetime_raw).encode(
        y=alt.Y(
            "full_name:N", sort=_name_order, title=None, axis=alt.Axis(labelLimit=240)
        ),
        x=alt.X("total:Q", title="累計販売台数（台）"),
    )
    _bars = _base_bar.mark_bar(cornerRadiusEnd=3).encode(
        color=_color_enc,
        opacity=_opacity_enc,
        tooltip=[
            alt.Tooltip("full_name:N", title="機種名"),
            alt.Tooltip("maker_name:N", title="メーカー名"),
            alt.Tooltip("total:Q", title="累計台数", format=","),
            alt.Tooltip("launch_date:T", title="発売年月日", format="%Y/%m/%d"),
            alt.Tooltip("weeks:Q", title="記録週数", format=","),
            alt.Tooltip("status:N", title="区分"),
        ],
    )
    _bar_labels = _base_bar.mark_text(style="guide-label", align="left", dx=4, fontSize=11).encode(
        text=alt.Text("total:Q", format=","),
        opacity=_opacity_enc,
    )
    _lifetime_chart = sales_chart(
        (_bars + _bar_labels).properties(
            width="container",
            height=max(260, _lifetime_raw.height * 24),
        ),
        chart_selection=False,
        legend_selection=False,
    )

    _lifetime = _lifetime_raw.select(
        "hw",
        機種名="full_name",
        メーカー名="maker_name",
        累計台数="total",
        発売年月日="launch_date",
        記録週数="weeks",
    )
    _lifetime_table = mo.ui.table(
        hw_table_rows(_lifetime, hw_col="hw", name_col="機種名", size=24),
        selection=None,
        pagination=False,
        show_column_summaries=False,
        show_data_types=False,
        format_mapping={"累計台数": "{:,}", "記録週数": "{:,}"},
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
        _yearly.join(_prior, on=["year", "hw"], how="left")
        .with_columns(change=pl.col("year_units") - pl.col("prior_units"))
        .sort(["year", "year_units", "hw"], descending=[True, True, False])
    )
    _current = _annual_records.filter(pl.col("year") == _year)
    _forecast = g.forecast_52w(sales, as_of=_latest, hw=_current["hw"].to_list())
    _outlook = _current.join(
        _forecast.select("hw", "forecast_period_units", "forecast_cumulative_units"),
        on="hw",
        how="left",
        maintain_order="left",
    ).select(
        "hw",
        機種名="full_name",
        メーカー名="maker_name",
        年間販売実績="year_units",
        累計販売実績="cumulative_units",
        年末の年間販売見込み="forecast_period_units",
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
                    f"linear-gradient(to right, var(--gh-table-bar) {width:.2f}%, "
                    f"transparent {width:.2f}%)"
                ),
            }

        return mo.ui.table(
            hw_table_rows(frame, hw_col="hw", name_col="機種名", size=24),
            selection=None,
            pagination=False,
            show_column_summaries=False,
            show_data_types=False,
            style_cell=style_cell,
        )

    _past = {}
    for _past_year in range(_year - 1, 1999, -1):
        _rows = _annual_records.filter(pl.col("year") == _past_year)
        _past[f"{_past_year}年"] = (
            mo.md("販売記録がありません。")
            if _rows.is_empty()
            else _table(
                _rows.select(
                    "hw",
                    機種名="full_name",
                    メーカー名="maker_name",
                    年間販売台数="year_units",
                    前年との差="change",
                    年末時点の累計台数="cumulative_units",
                ),
                "年間販売台数",
            )
        )

    mo.vstack(
        [
            _lifetime_chart,
            _lifetime_table,
            mo.md(f"### {_year}年の販売状況と年末予測"),
            mo.md(
                "直近52週の平均から年末までを見込み、平均を算出できない機種の予測欄は空欄にします。"
            ),
            _table(_outlook, "年間販売実績"),
            mo.md("### 昨年以前の販売記録"),
            mo.accordion(_past, multiple=True, expanded=list(_past)[:3])
            if _past
            else mo.md("2000年以降の過去の年次記録はありません。"),
        ]
    )


@app.cell(hide_code=True)
def maker_year_mode(mo, view):
    mo.stop(view.value != "メーカーシェア")
    maker_calendar_mode = mo.ui.radio(
        ["暦年（1〜12月）", "会計年度（4〜3月）"],
        value="暦年（1〜12月）",
        inline=True,
        label="年度区分",
    )
    maker_calendar_mode
    return (maker_calendar_mode,)


@app.cell(hide_code=True)
def maker_share_control(
    CHART_RULE,
    alt,
    g,
    maker_calendar_mode,
    maker_colors,
    mo,
    pl,
    sales,
    sales_chart,
    timedelta,
    view,
):
    from datetime import datetime, timezone

    mo.stop(view.value != "メーカーシェア")
    _is_fy = maker_calendar_mode.value == "会計年度（4〜3月）"
    _year_col = "fiscal_year" if _is_fy else "year"
    _now_jst = datetime.now(timezone(timedelta(hours=9)))
    _max_year = max(
        int(sales[_year_col].max()),
        _now_jst.year + (1 if (_is_fy and _now_jst.month >= 4) else 0),
    )
    maker_yearly_sales = (
        sales.group_by(_year_col, "maker_name")
        .agg(yearly_units=pl.col("units").sum())
        .rename({_year_col: "period_year"})
        .filter(
            pl.col("period_year").is_between(2000, _max_year)
            & (pl.col("yearly_units") > 0)
        )
    )
    mo.stop(maker_yearly_sales.is_empty(), mo.md("メーカー別の販売記録がありません。"))
    default_maker_year = int(maker_yearly_sales["period_year"].max())
    _years = list(range(2000, _max_year + 1))
    _makers = g.get_maker(maker_yearly_sales)
    _targets = pl.DataFrame({"period_year": _years}).with_columns(
        left=pl.col("period_year") - 0.5,
        right=pl.col("period_year") + 0.5,
        period_label=(
            pl.format("FY{}", pl.col("period_year"))
            if _is_fy
            else pl.col("period_year").cast(pl.String)
        ),
    )
    _pick = alt.selection_point(
        name="maker_year",
        fields=["period_year"],
        on="click",
        toggle=False,
        clear=False,
        empty=False,
        value=[{"period_year": default_maker_year}],
    )
    _axis_title = "会計年度" if _is_fy else "年"
    _year_axis = (
        alt.Axis(values=_years, labelExpr="'FY' + datum.value", labelAngle=0)
        if _is_fy
        else alt.Axis(values=_years, format="d", labelAngle=0)
    )
    _year_scale = alt.Scale(domain=[1999.5, _max_year + 0.5], nice=False)
    _x = alt.X("period_year:Q", title=_axis_title, axis=_year_axis, scale=_year_scale)
    _area = (
        alt.Chart(maker_yearly_sales)
        .mark_area()
        .encode(
            x=_x,
            y=alt.Y("yearly_units:Q", stack="zero", title="販売台数（台）"),
            color=alt.Color(
                "maker_name:N",
                title="メーカー",
                scale=alt.Scale(domain=_makers, range=maker_colors(_makers)),
                legend=alt.Legend(orient="bottom"),
            ),
        )
    )
    _guide = (
        alt.Chart()
        .transform_filter(_pick)
        .mark_rule(color=CHART_RULE, strokeWidth=2)
        .encode(x=_x)
    )
    _click_zones = (
        alt.Chart()
        .mark_rect(opacity=0.001, cursor="pointer")
        .encode(
            x=alt.X("left:Q", axis=_year_axis, scale=_year_scale, title=_axis_title),
            x2="right:Q",
            tooltip=[alt.Tooltip("period_label:O", title=_axis_title)],
        )
        .add_params(_pick)
    )
    _overview = alt.layer(_area, _guide, _click_zones, data=_targets).properties(
        width=max(400, len(_years) * (64 if _is_fy else 54)),
        height=255,
    )
    _year_options = {"グラフ選択（既定: 最新年）": None}
    for _y in reversed(_years):
        _year_options[f"FY{_y}" if _is_fy else f"{_y}年"] = _y
    maker_year_select = mo.ui.dropdown(
        _year_options,
        value="グラフ選択（既定: 最新年）",
        searchable=True,
        allow_select_none=False,
        label=f"表示する{_axis_title}を直接選ぶ",
    )
    maker_timeline = sales_chart(
        _overview, chart_selection=False, legend_selection=False
    )
    mo.vstack(
        [
            mo.md(f"### メーカー別の{'会計年度別' if _is_fy else '年間'}販売台数"),
            mo.md(
                "グラフを横にスクロールして年をタップ／クリックするか、下の選択欄から切り替えます。"
            ),
            mo.vstack([maker_timeline])
            .style({"width": "max-content", "direction": "ltr"})
            .style({"max-width": "100%", "overflow-x": "auto", "direction": "rtl"}),
            maker_year_select,
        ]
    )
    return (
        default_maker_year,
        maker_timeline,
        maker_year_select,
        maker_yearly_sales,
    )


@app.cell(hide_code=True)
def maker_share_charts(
    alt,
    default_maker_year,
    g,
    maker_calendar_mode,
    maker_colors,
    maker_timeline,
    maker_year_select,
    maker_yearly_sales,
    mo,
    pl,
    sales,
    sales_chart,
):
    _is_fy = maker_calendar_mode.value == "会計年度（4〜3月）"
    _year_col = "fiscal_year" if _is_fy else "year"
    if maker_year_select.value is not None:
        _year = int(maker_year_select.value)
    else:
        _years = maker_timeline.selections.get("maker_year", {}).get("period_year", [])
        _year = int(_years[0]) if _years else default_maker_year
    _year_title = f"FY{_year}" if _is_fy else f"{_year}年"
    _heading = mo.md(f"### {_year_title}のメーカーシェア")
    _data = (
        maker_yearly_sales.filter(pl.col("period_year") == _year)
        .sort(["yearly_units", "maker_name"], descending=[True, False])
        .with_columns(share=pl.col("yearly_units") / pl.col("yearly_units").sum())
        .with_row_index("slice_order")
    )
    mo.stop(
        _data.is_empty(),
        mo.vstack([_heading, mo.md("この期間の販売記録はありません。")]),
    )
    _labels = [
        f"{maker}　{share:.1%}"
        for maker, share in _data.select("maker_name", "share").iter_rows()
    ]
    _maker_pie = (
        alt.Chart(_data.with_columns(pl.Series("legend_label", _labels)))
        .mark_arc(outerRadius=132)
        .encode(
            theta=alt.Theta("share:Q", stack="zero"),
            order=alt.Order("slice_order:Q", sort="ascending"),
            color=alt.Color(
                "legend_label:N",
                title="メーカー",
                sort=_labels,
                scale=alt.Scale(
                    domain=_labels,
                    range=maker_colors(_data["maker_name"].to_list()),
                ),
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
        sales.filter(pl.col(_year_col) == _year)
        .group_by("maker_name", "hw", "full_name")
        .agg(hardware_units=pl.col("units").sum())
        .filter(pl.col("hardware_units") > 0)
        .join(_data.select("maker_name", "slice_order"), on="maker_name")
        .with_columns(share=pl.col("hardware_units") / pl.col("hardware_units").sum())
        .sort(["slice_order", "share", "hw"], descending=[False, True, False])
        .with_row_index("hw_order")
    )
    _hw_labels = [
        f"{name}　{share:.1%}"
        for name, share in _hw_data.select("full_name", "share").iter_rows()
    ]
    _hw_pie = (
        alt.Chart(_hw_data.with_columns(pl.Series("legend_label", _hw_labels)))
        .mark_arc(outerRadius=132)
        .encode(
            theta=alt.Theta("share:Q", stack="zero"),
            order=alt.Order("hw_order:Q", sort="ascending"),
            color=alt.Color(
                "legend_label:N",
                title="機種",
                sort=_hw_labels,
                scale=alt.Scale(
                    domain=_hw_labels, range=g.get_hard_colors(_hw_data["hw"].to_list())
                ),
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
    _latest_period = int(sales.filter(pl.col("report_date") == _latest)[_year_col][0])
    _caption = (
        mo.md(f"{_latest:%Y/%m/%d} 集計分まで") if _year == _latest_period else None
    )
    _maker_pie_ui = sales_chart(
        _maker_pie, chart_selection=False, legend_selection=False
    )
    _maker_table_ui = mo.ui.table(
        _maker_table,
        selection=None,
        pagination=False,
        show_column_summaries=False,
        show_data_types=False,
        format_mapping={"販売台数": "{:,}", "シェア": "{:.1%}"},
    )
    _hw_pie_ui = sales_chart(
        _hw_pie, chart_selection=False, legend_selection=False
    )
    _hw_table_ui = mo.ui.table(
        _hw_table,
        selection=None,
        pagination=False,
        show_column_summaries=False,
        show_data_types=False,
        format_mapping={"販売台数": "{:,}", "シェア": "{:.1%}"},
    )
    mo.vstack(
        [
            _heading,
            *([_caption] if _caption is not None else []),
            mo.Html(
                f'<div class="gh-share-pair">'
                f'<div class="gh-share-chart">{_maker_pie_ui}</div>'
                f'<div class="gh-share-table">{_maker_table_ui}</div>'
                f"</div>"
            ),
            mo.md(f"#### {_year_title}の機種別シェア"),
            mo.Html(
                f'<div class="gh-share-pair">'
                f'<div class="gh-share-chart">{_hw_pie_ui}</div>'
                f'<div class="gh-share-table">{_hw_table_ui}</div>'
                f"</div>"
            ),
        ]
    )


@app.cell(hide_code=True)
def event_search_controls(mo, sales, view):
    mo.stop(view.value != "イベント検索")
    event_query = mo.ui.text(
        value="",
        placeholder="例: ポケモン マリオ モンハン 値下げ 新型（スペース区切りでOR検索）",
        label="イベント・ソフト名検索",
        full_width=True,
    )
    _ev_hw_opts = dict(
        sales.select("full_name", "hw", "launch_date")
        .unique()
        .sort(["launch_date", "hw"], descending=[True, False], nulls_last=True)
        .select("full_name", "hw")
        .iter_rows()
    )
    event_hw_filter = mo.ui.multiselect(
        _ev_hw_opts,
        value=[],
        label="機種で絞り込み（未選択で全機種）",
    )
    event_annotation_level = mo.ui.slider(
        start=1,
        stop=5,
        step=1,
        value=5,
        show_value=True,
        label="表示annotationレベル上限",
    )
    event_window_weeks = mo.ui.slider(
        start=1,
        stop=8,
        step=1,
        value=4,
        show_value=True,
        label="イベント前後の表示範囲（±週）",
    )
    event_ma_select = mo.ui.multiselect(
        ["4週平均", "13週平均", "52週平均"],
        value=["4週平均", "13週平均", "52週平均"],
        label="重ねて表示する移動平均線（曲線）",
    )
    mo.vstack(
        [
            mo.md("### イベント検索・ハード牽引効果分析"),
            mo.md(
                "大型ソフト発売・値下げ・新型投入などのイベントを検索し、チェックしたイベントの前後週販推移とリフト量（直前4週平均比）を比較します。"
            ),
            event_query,
            event_hw_filter,
            mo.hstack(
                [event_annotation_level, event_window_weeks, event_ma_select],
                wrap=True,
                justify="start",
                gap=2,
            ),
        ]
    )
    return (
        event_annotation_level,
        event_hw_filter,
        event_ma_select,
        event_query,
        event_window_weeks,
    )


@app.cell(hide_code=True)
def event_search_results(
    event_annotation_level,
    event_hw_filter,
    event_query,
    g,
    mo,
    pl,
    sales,
    view,
):
    mo.stop(view.value != "イベント検索")
    _terms = [t for t in event_query.value.replace("　", " ").split(" ") if t.strip()]
    mo.stop(
        not _terms,
        mo.md(
            "検索キーワードを入力してください（例: ポケモン、マリオ、モンハン、値下げ）。"
        ),
    )

    _hits = g.search_annotation(
        _terms,
        hw=event_hw_filter.value or None,
        level=event_annotation_level.value,
    ).filter(pl.col("hw") != "PKS")
    _hw_names = sales.select("hw", "full_name").unique()
    _sales_wk = (
        sales.sort(["hw", "report_date"])
        .with_columns(
            _pre4_avg=pl.coalesce(
                pl.col("units")
                .shift(1)
                .rolling_mean(window_size=4, min_samples=1)
                .over("hw"),
                pl.col("ma4w").cast(pl.Float64),
            )
        )
        .with_columns(
            lift_ratio=pl.when(pl.col("_pre4_avg") > 0)
            .then(pl.col("units") / pl.col("_pre4_avg"))
            .otherwise(None)
        )
        .select("hw", "report_date", "units", "lift_ratio")
    )
    _matched = (
        _hits.join(_hw_names, on="hw", how="inner")
        .join(_sales_wk, on=["hw", "report_date"], how="inner")
        .with_columns(event_title=pl.coalesce("desc", "note"))
        .sort(["annotation_date", "level", "id"], descending=[True, False, False])
    )
    mo.stop(
        _matched.is_empty(),
        mo.md(
            "該当するイベント（販売記録あり）が見つかりませんでした。キーワードやレベル上限を変更してください。"
        ),
    )

    _display = _matched.select(
        イベント日="annotation_date",
        集計末日="report_date",
        機種="full_name",
        イベント="event_title",
        週販台数="units",
        リフト倍率="lift_ratio",
    )
    event_results_table = mo.ui.table(
        _display,
        selection="multi",
        initial_selection=[0],
        pagination=True,
        page_size=12,
        show_column_summaries=False,
        show_data_types=False,
        format_mapping={
            "週販台数": "{:,}",
            "リフト倍率": lambda v: f"{v:.2f}倍" if v is not None else "—",
        },
    )
    mo.vstack(
        [
            mo.md(
                f"#### 検索結果（{_matched.height:,} 件）— 比較したいイベントにチェックを入れてください"
            ),
            event_results_table,
        ]
    )
    return (event_results_table,)


@app.cell(hide_code=True)
def event_lift_analysis(
    CHART_RULE,
    alt,
    annotations,
    event_annotation_level,
    event_ma_select,
    event_results_table,
    event_window_weeks,
    mo,
    pl,
    sales,
    sales_chart,
    timedelta,
    view,
):
    mo.stop(view.value != "イベント検索")
    _selected = event_results_table.value
    mo.stop(
        _selected is None or _selected.is_empty(),
        mo.md("上の検索結果から1件以上のイベントにチェックを入れてください。"),
    )

    _w = event_window_weeks.value
    _summary_rows = []
    _series_frames = []
    _ev_labels_order = []

    def _fmt_ev_delta(diff, base):
        if diff is None:
            return "—"
        if base is not None and base > 0:
            return f"{diff:+,.0f} ({diff / base:+.1%})"
        return f"{diff:+,.0f}"

    _name_to_hw = dict(sales.select("full_name", "hw").unique().iter_rows())
    for _ev_date, _rep_date, _full_name, _ev_title in _selected.select(
        "イベント日", "集計末日", "機種", "イベント"
    ).iter_rows():
        _hw = _name_to_hw.get(_full_name)
        if _hw is None:
            continue
        _hw_sales = sales.filter(pl.col("hw") == _hw).sort("report_date")
        _with_rel = _hw_sales.with_columns(
            rel_week=((pl.col("report_date") - _rep_date).dt.total_days() / 7.0)
            .round(0)
            .cast(pl.Int32)
        )
        _ev_row_df = _with_rel.filter(pl.col("rel_week") == 0)
        if _ev_row_df.is_empty():
            continue
        _ev_row = _ev_row_df.row(0, named=True)
        _ev_units = int(_ev_row["units"])
        _pre4 = _with_rel.filter(pl.col("rel_week").is_between(-4, -1))
        _pre4_avg = (
            float(_pre4["units"].mean())
            if not _pre4.is_empty()
            else (float(_ev_row["ma4w"]) if _ev_row["ma4w"] is not None else None)
        )
        _lift_units = (_ev_units - _pre4_avg) if _pre4_avg is not None else None
        _lift_ratio = (
            (_ev_units / _pre4_avg)
            if (_pre4_avg is not None and _pre4_avg > 0)
            else None
        )

        _ud = _ev_row["units_diff"]
        _prev_u = (_ev_units - _ud) if _ud is not None else None

        _yoy_target = _rep_date - timedelta(days=364)
        _yoy_df = (
            _hw_sales.with_columns(gap=(pl.col("report_date") - _yoy_target).abs())
            .filter(pl.col("gap") <= timedelta(days=4))
            .sort("gap")
        )
        _yoy_u = int(_yoy_df["units"][0]) if not _yoy_df.is_empty() else None
        _yoy_diff = (_ev_units - _yoy_u) if _yoy_u is not None else None

        if _rep_date.month in (11, 12):
            _season_note = "⚠ 年末商戦期（11〜12月・季節要因大）"
        elif (_rep_date.month == 5 and _rep_date.day <= 10) or (
            _rep_date.month == 8 and 10 <= _rep_date.day <= 20
        ):
            _season_note = "大型連休期（GW・お盆）"
        else:
            _season_note = "—"

        _short_title = _ev_title if len(_ev_title) <= 22 else _ev_title[:21] + "…"
        _label = f"{_short_title} ({_hw} {_rep_date:%Y/%m/%d})"
        if _label not in _ev_labels_order:
            _ev_labels_order.append(_label)

        _summary_rows.append(
            {
                "イベント": _ev_title,
                "機種": _full_name,
                "集計末日": _rep_date,
                "イベント週販売": _ev_units,
                "直前4週平均": round(_pre4_avg) if _pre4_avg is not None else None,
                "リフト量": round(_lift_units) if _lift_units is not None else None,
                "リフト倍率": f"{_lift_ratio:.2f}倍"
                if _lift_ratio is not None
                else "—",
                "前週比": _fmt_ev_delta(_ud, _prev_u),
                "前年同週比": _fmt_ev_delta(_yoy_diff, _yoy_u),
                "季節性注記": _season_note,
                "_lift_ratio_num": _lift_ratio,
                "_lift_units_num": _lift_units,
                "_wow_diff": _ud,
                "_yoy_diff": _yoy_diff,
            }
        )

        _win = (
            _with_rel.filter(pl.col("rel_week").is_between(-_w, _w))
            .select(
                "hw",
                "full_name",
                "report_date",
                "rel_week",
                "units",
                "ma4w",
                "ma13w",
                "ma52w",
            )
            .with_columns(event_label=pl.lit(_label))
        )
        _series_frames.append(_win)

    mo.stop(
        not _summary_rows, mo.md("選択したイベントの販売データを取得できませんでした。")
    )

    # KPIカード（先頭選択イベントのハイライト）
    _kpi_blocks = []
    if len(_summary_rows) == 1:
        _r0 = _summary_rows[0]
        _dir_lift = (
            "increase"
            if (_r0["_lift_units_num"] or 0) > 0
            else ("decrease" if (_r0["_lift_units_num"] or 0) < 0 else None)
        )
        _dir_wow = (
            "increase"
            if (_r0["_wow_diff"] or 0) > 0
            else ("decrease" if (_r0["_wow_diff"] or 0) < 0 else None)
        )
        _dir_yoy = (
            "increase"
            if (_r0["_yoy_diff"] or 0) > 0
            else ("decrease" if (_r0["_yoy_diff"] or 0) < 0 else None)
        )
        _kpi_blocks.append(
            mo.hstack(
                [
                    mo.stat(
                        f"{_r0['イベント週販売']:,} 台",
                        label="イベント週の週間販売台数",
                        caption=f"{_r0['機種']}（{_r0['集計末日']:%Y/%m/%d}）",
                        bordered=True,
                    ),
                    mo.stat(
                        _r0["リフト倍率"],
                        label="直前4週平均比（リフト倍率）",
                        caption=(
                            f"リフト量 {_r0['リフト量']:+,} 台（直前4週平均 {_r0['直前4週平均']:,} 台）"
                            if _r0["リフト量"] is not None
                            and _r0["直前4週平均"] is not None
                            else "直前4週データなし"
                        ),
                        direction=_dir_lift,
                        bordered=True,
                    ),
                    mo.stat(
                        _r0["前週比"],
                        label="前週比（WoW）",
                        direction=_dir_wow,
                        bordered=True,
                    ),
                    mo.stat(
                        _r0["前年同週比"],
                        label="前年同週比（YoY）",
                        direction=_dir_yoy,
                        bordered=True,
                    ),
                ],
                wrap=True,
                justify="start",
                gap=2,
            )
        )
        if _r0["季節性注記"] != "—":
            _kpi_blocks.append(
                mo.callout(
                    mo.md(
                        f"**{_r0['季節性注記']}**: 季節要因による押し上げが含まれるため、前年同週比もあわせて参照してください。"
                    ),
                    kind="warn",
                )
            )

    _lift_df = pl.DataFrame(_summary_rows).drop(
        "_lift_ratio_num", "_lift_units_num", "_wow_diff", "_yoy_diff"
    )
    _lift_table = mo.ui.table(
        _lift_df,
        selection=None,
        pagination=False,
        show_column_summaries=False,
        show_data_types=False,
        format_mapping={
            "イベント週販売": "{:,}",
            "直前4週平均": "{:,}",
            "リフト量": "{:+,}",
        },
    )

    # 相対週（0週目＝イベント週）の折れ線グラフ＋移動平均曲線（52週/13週/4週）
    _plot_df = pl.concat(_series_frames)
    _x = alt.X(
        "rel_week:Q",
        title="イベント発生週からの相対週（0＝イベント週）",
        scale=alt.Scale(domain=[-_w - 0.3, _w + 0.3], nice=False),
        axis=alt.Axis(tickMinStep=1),
    )
    _color = alt.Color(
        "event_label:N",
        title="イベント",
        sort=_ev_labels_order,
        legend=alt.Legend(orient="bottom", columns=2, labelLimit=300),
    )

    _main_line = (
        alt.Chart(_plot_df)
        .mark_line(point=True, strokeWidth=2.5)
        .encode(
            x=_x,
            y=alt.Y("units:Q", title="週間販売台数（台）", scale=alt.Scale(zero=True)),
            color=_color,
            order="rel_week:Q",
            tooltip=[
                alt.Tooltip("event_label:N", title="イベント"),
                alt.Tooltip("rel_week:Q", title="相対週"),
                alt.Tooltip("report_date:T", title="集計末日", format="%Y/%m/%d"),
                alt.Tooltip("units:Q", title="週販（実測）", format=","),
                alt.Tooltip("ma4w:Q", title="4週平均", format=","),
                alt.Tooltip("ma13w:Q", title="13週平均", format=","),
                alt.Tooltip("ma52w:Q", title="52週平均", format=","),
            ],
        )
    )

    _zero_rule = (
        alt.Chart(pl.DataFrame({"rel_week": [0]}))
        .mark_rule(strokeDash=[4, 4], color=CHART_RULE, strokeWidth=1.5)
        .encode(x="rel_week:Q")
    )

    _layers = [_zero_rule, _main_line]
    _ma_defs = [
        ("4週平均", "ma4w", [6, 3]),
        ("13週平均", "ma13w", [2, 3]),
        ("52週平均", "ma52w", [8, 3, 2, 3]),
    ]
    for _ma_name, _ma_col, _dash in _ma_defs:
        if _ma_name not in event_ma_select.value:
            continue
        _ma_sub = _plot_df.filter(pl.col(_ma_col).is_not_null())
        if _ma_sub.is_empty():
            continue
        _layers.append(
            alt.Chart(_ma_sub)
            .mark_line(
                interpolate="monotone", strokeDash=_dash, strokeWidth=1.8, opacity=0.8
            )
            .encode(
                x=_x,
                y=alt.Y(f"{_ma_col}:Q"),
                color=_color,
                order="rel_week:Q",
                tooltip=[
                    alt.Tooltip("event_label:N", title="イベント"),
                    alt.Tooltip("rel_week:Q", title="相対週"),
                    alt.Tooltip(f"{_ma_col}:Q", title=_ma_name, format=","),
                ],
            )
        )

    # 単一イベント選択時は、期間内の他イベント注釈も重ねる
    if len(_ev_labels_order) == 1:
        _single_hw = _plot_df["hw"][0]
        _ev_notes = (
            annotations.filter(
                (pl.col("hw") == _single_hw)
                & pl.col("level").is_between(1, event_annotation_level.value)
            )
            .sort(["level", "id"])
            .unique(subset="report_date", keep="first")
            .select("report_date", "note")
        )
        _ann_pts = _plot_df.join(_ev_notes, on="report_date", how="inner")
        if not _ann_pts.is_empty():
            _layers.append(
                alt.Chart(_ann_pts)
                .mark_text(dy=-10, baseline="bottom", fontSize=11)
                .encode(x=_x, y=alt.Y("units:Q"), text="note:N", color=_color)
            )

    _ev_chart = sales_chart(
        alt.layer(*_layers).properties(
            width="container",
            height=380,
            title=f"イベント前後（-{_w}週〜+{_w}週）の週販推移比較",
        ),
        chart_selection=False,
        legend_selection=False,
    )

    mo.vstack(
        [
            mo.md("#### ハード牽引効果（リフト量・倍率）"),
            *_kpi_blocks,
            _lift_table,
            _ev_chart,
            mo.md(
                "実線: 週間販売台数（実測） ／ 曲線・破線: 4週平均（長破線）・13週平均（点線）・52週平均（一点鎖線）"
            ),
        ]
    )


if __name__ == "__main__":
    app.run()
