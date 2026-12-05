from datetime import date
from unittest.mock import patch

import altair as alt
import polars as pl

import gamedata.chart_bar as cb
import gamedata.chart_line as cl
from gamedata.chart_config import edit_theme, publish_theme


def _assert_embed_options(
    chart: alt.Chart | alt.LayerChart | alt.FacetChart,
    expected_embed_options: dict,
) -> None:
    spec = chart.to_dict(validate=False)
    assert spec["usermeta"]["embedOptions"] == expected_embed_options


def test_chart_bar_sales_embed_options_from_theme():
    src_df = pl.DataFrame({"x": [1], "y": [2], "category": ["A"]})
    with alt.theme.enable("edit"):
        chart = cb._chart_bar_sales(
            src_df=src_df,
            alt_x=alt.X("x:Q"),
            alt_y=alt.Y("y:Q"),
            color=alt.Color("category:N"),
        )
        _assert_embed_options(chart, edit_theme()["usermeta"]["embedOptions"])


def test_chart_line_sales_embed_options_from_theme():
    src_df = pl.DataFrame({"x": [1], "y": [2], "category": ["A"]})
    with alt.theme.enable("publish"):
        chart = cl._chart_line_sales(
            src_df=src_df,
            alt_x=alt.X("x:Q"),
            alt_y=alt.Y("y:Q"),
            color=alt.Color("category:N"),
        )
        _assert_embed_options(chart, publish_theme()["usermeta"]["embedOptions"])


def test_chart_hbar_yearly_share_by_maker_embed_options(sample_sales_df):
    assert (
        sample_sales_df.filter(pl.col("year").is_between(2020, 2021)).height > 0
    )
    with alt.theme.enable("edit"):
        with patch.object(cb.hs, "load_hard_sales", return_value=sample_sales_df):
            chart = cb.chart_hbar_yearly_share_by_maker(
                begin=date(2020, 1, 1), end=date(2021, 12, 31)
            )
        _assert_embed_options(chart, edit_theme()["usermeta"]["embedOptions"])


def test_chart_pie_yearly_share_by_maker_embed_options(sample_sales_df):
    assert (
        sample_sales_df.filter(pl.col("year").is_between(2020, 2021)).height > 0
    )
    with alt.theme.enable("publish"):
        with patch.object(cb.hs, "load_hard_sales", return_value=sample_sales_df):
            chart = cb.chart_pie_yearly_share_by_maker(begin_year=2020, end_year=2021)
        _assert_embed_options(chart, publish_theme()["usermeta"]["embedOptions"])
