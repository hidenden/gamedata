from datetime import datetime
from pathlib import Path
import struct
import sys

import altair as alt
import pandas as pd
import pytest

REPORT_DIR = Path(__file__).resolve().parents[1] / "notebook" / "report"
if str(REPORT_DIR) not in sys.path:
    sys.path.insert(0, str(REPORT_DIR))

import report_charts


def test_apply_clip_sets_clip_on_nested_marks():
    spec = {
        "layer": [
            {"mark": "line"},
            {"mark": {"type": "text", "dy": -10}},
        ]
    }

    report_charts._apply_clip(spec)

    assert spec["layer"][0]["mark"] == {"type": "line", "clip": True}
    assert spec["layer"][1]["mark"] == {"type": "text", "dy": -10, "clip": True}


def test_save_sns_card_png_writes_valid_png(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    dummy_df = pd.DataFrame({"x": [1, 2, 3], "y": [10, 20, 15]})
    dummy_chart = (
        alt.Chart(dummy_df)
        .mark_line()
        .encode(x="x:Q", y="y:Q")
        .properties(width=200, height=100)
    )

    captured: dict[str, object] = {}

    def fake_build(report_date, ymax=None):
        captured["report_date"] = report_date
        captured["ymax"] = ymax
        return dummy_chart

    monkeypatch.setattr(report_charts, "build_weekly_sales_trend_2_chart", fake_build)

    out = tmp_path / "2026" / "weekly_report_20261129.png"
    result = report_charts.save_sns_card_png(
        datetime(2026, 11, 29),
        out,
        theme="default",
        scale_factor=1.0,
    )

    assert result == out
    assert out.exists()
    data = out.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", data[16:24])
    assert width > 0 and height > 0
    assert captured["report_date"] == datetime(2026, 11, 29)
    assert captured["ymax"] == report_charts.WEEKLY_SALES_TREND_2_YMAX


def test_build_weekly_sales_trend_2_chart_passes_ymax(monkeypatch: pytest.MonkeyPatch):
    calls: list[dict[str, object]] = []

    def fake_chart_line_sales(**kwargs):
        calls.append(kwargs)
        return "chart"

    monkeypatch.setattr(report_charts.g, "chart_line_sales", fake_chart_line_sales)

    report_charts.build_weekly_sales_trend_2_chart(datetime(2026, 12, 13))
    report_charts.build_weekly_sales_trend_2_chart(datetime(2026, 12, 13), ymax=120000)

    assert calls[0]["ymax"] == report_charts.WEEKLY_SALES_TREND_2_YMAX
    assert calls[1]["ymax"] == 120000
    assert calls[0]["begin"] == datetime(2026, 1, 1)


def test_build_weekly_sales_trend_2_chart_uses_report_begin_across_year_boundary(
    monkeypatch: pytest.MonkeyPatch,
):
    calls: list[dict[str, object]] = []

    def fake_chart_line_sales(**kwargs):
        calls.append(kwargs)
        return "chart"

    monkeypatch.setattr(report_charts.g, "chart_line_sales", fake_chart_line_sales)

    report_charts.build_weekly_sales_trend_2_chart(datetime(2026, 12, 20))
    report_charts.build_weekly_sales_trend_2_chart(datetime(2027, 1, 3))

    assert calls[0]["begin"] == datetime(2026, 1, 1)
    assert calls[0]["end"] == datetime(2026, 12, 20)
    assert calls[1]["begin"] == datetime(2026, 4, 1)
    assert calls[1]["end"] == datetime(2027, 1, 3)
