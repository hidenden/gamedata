from unittest.mock import patch

import altair as alt
import polars as pl
import pytest

import gamedata.chart_line as cl


def _sample_xy_df() -> pl.DataFrame:
    return pl.DataFrame({"x": [1, 2, 3], "y": [10, 100, 1000], "category": ["A", "A", "A"]})


def test_chart_line_sales_default_yscale_linear():
    chart = cl._chart_line_sales(
        src_df=_sample_xy_df(),
        alt_x=alt.X("x:Q"),
        alt_y=alt.Y("y:Q"),
        color=alt.Color("category:N"),
    )
    spec = chart.to_dict()
    assert "scale" not in spec["encoding"]["y"]


def test_chart_line_sales_linear_with_ymax():
    chart = cl._chart_line_sales(
        src_df=_sample_xy_df(),
        alt_x=alt.X("x:Q"),
        alt_y=alt.Y("y:Q"),
        color=alt.Color("category:N"),
        ymin=0,
        ymax=2000,
        yscale="linear",
    )
    spec = chart.to_dict()
    assert spec["encoding"]["y"]["scale"] == {
        "domain": [0, 2000],
        "nice": True,
        "zero": True,
    }


def test_chart_line_sales_yscale_log_default_bounds():
    chart = cl._chart_line_sales(
        src_df=_sample_xy_df(),
        alt_x=alt.X("x:Q"),
        alt_y=alt.Y("y:Q"),
        color=alt.Color("category:N"),
        yscale="log",
    )
    spec = chart.to_dict()
    assert spec["encoding"]["y"]["scale"] == {
        "type": "log",
        "zero": False,
        "nice": True,
    }


def test_chart_line_sales_yscale_log_with_bounds():
    chart_min = cl._chart_line_sales(
        src_df=_sample_xy_df(),
        alt_x=alt.X("x:Q"),
        alt_y=alt.Y("y:Q"),
        color=alt.Color("category:N"),
        ymin=10,
        yscale="log",
    )
    assert chart_min.to_dict()["encoding"]["y"]["scale"] == {
        "type": "log",
        "domainMin": 10,
        "zero": False,
        "nice": True,
    }

    chart_max = cl._chart_line_sales(
        src_df=_sample_xy_df(),
        alt_x=alt.X("x:Q"),
        alt_y=alt.Y("y:Q"),
        color=alt.Color("category:N"),
        ymax=5000,
        yscale="log",
    )
    assert chart_max.to_dict()["encoding"]["y"]["scale"] == {
        "type": "log",
        "domainMax": 5000,
        "zero": False,
        "nice": True,
    }

    chart_both = cl._chart_line_sales(
        src_df=_sample_xy_df(),
        alt_x=alt.X("x:Q"),
        alt_y=alt.Y("y:Q"),
        color=alt.Color("category:N"),
        ymin=10,
        ymax=5000,
        yscale="log",
    )
    assert chart_both.to_dict()["encoding"]["y"]["scale"] == {
        "type": "log",
        "domain": [10, 5000],
        "zero": False,
        "nice": True,
    }


def test_chart_line_sales_yscale_log_multi_line():
    chart = cl._chart_line_sales(
        src_df=_sample_xy_df(),
        alt_x=alt.X("x:Q"),
        alt_y=alt.Y("y:Q"),
        color=alt.Color("category:N"),
        multi_line=True,
        yscale="log",
    )
    spec = chart.to_dict()
    assert spec["encoding"]["y"]["scale"]["type"] == "log"


def test_chart_line_sales_invalid_yscale():
    with pytest.raises(ValueError, match="yscale"):
        cl._chart_line_sales(
            src_df=_sample_xy_df(),
            alt_x=alt.X("x:Q"),
            alt_y=alt.Y("y:Q"),
            color=alt.Color("category:N"),
            yscale="invalid",
        )


def test_chart_line_cumulative_yscale_log(sample_sales_df):
    with patch.object(cl.hs, "load_hard_sales", return_value=sample_sales_df):
        chart = cl.chart_line_cumulative(hw=["NSW", "PS5"], yscale="log")
    spec = chart.to_dict()
    assert spec["encoding"]["y"]["scale"]["type"] == "log"
