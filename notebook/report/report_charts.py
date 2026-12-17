from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

import altair as alt
import gamedata as g
import vl_convert as vlc

# 週販推移(拡大)チャート（SNSカードPNGにも使用）の共通設定
WEEKLY_SALES_TREND_2_BEGIN = date(2026, 2, 15)
WEEKLY_SALES_TREND_2_HW = ["NSW", "PS5", "XSX", "NS2"]
WEEKLY_SALES_TREND_2_ANNOTATION_LEVEL = 3
WEEKLY_SALES_TREND_2_YMAX = 90000
WEEKLY_SALES_TREND_2_PADDING_END = 1
WEEKLY_SALES_TREND_2_VALUE_LABEL = True


def build_weekly_sales_trend_2_chart(
    report_date: datetime | date,
    ymax: int | None = WEEKLY_SALES_TREND_2_YMAX,
) -> alt.TopLevelMixin:
    """weekly_report.py の weekly_sales_trend_2 セルおよび SNS カード用のチャートを生成する。"""
    return g.chart_line_sales(
        hw=WEEKLY_SALES_TREND_2_HW,
        begin=WEEKLY_SALES_TREND_2_BEGIN,
        end=report_date,
        annotation_level=WEEKLY_SALES_TREND_2_ANNOTATION_LEVEL,
        ymax=ymax,
        padding_end=WEEKLY_SALES_TREND_2_PADDING_END,
        value_label=WEEKLY_SALES_TREND_2_VALUE_LABEL,
    )


def _apply_clip(spec_node: Any) -> None:
    """Vega-Lite spec 内の全 mark に clip=True を付与し、Y軸上限外の飛び出しを防ぐ。"""
    if isinstance(spec_node, dict):
        if "mark" in spec_node:
            mark = spec_node["mark"]
            if isinstance(mark, str):
                spec_node["mark"] = {"type": mark, "clip": True}
            elif isinstance(mark, dict):
                mark["clip"] = True
        for value in spec_node.values():
            _apply_clip(value)
    elif isinstance(spec_node, list):
        for item in spec_node:
            _apply_clip(item)


def save_sns_card_png(
    report_date: datetime | date,
    output_path: str | Path,
    *,
    theme: str = "edit",
    scale_factor: float = 1.0,
    ymax: int | None = WEEKLY_SALES_TREND_2_YMAX,
) -> Path:
    """SNSカード用PNG画像を vl-convert 経由で直接保存する。"""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    with alt.theme.enable(theme):
        spec = build_weekly_sales_trend_2_chart(report_date, ymax=ymax).to_dict()

    _apply_clip(spec)
    png_bytes = vlc.vegalite_to_png(spec, scale=scale_factor)
    out.write_bytes(png_bytes)
    return out
