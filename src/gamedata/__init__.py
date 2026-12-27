"""
Gamedata analysis library

This package provides utilities for analyzing game hardware sales data.
"""

# Version information
__version__ = "0.1.0"
__author__ = "Hidenari Miwa"

from . import catalog

from . import chart_config  # テーマ登録の副作用を有効化
from .chart_bar import (
    chart_bar_hwsales_by_year,
    chart_bar_sales,
    chart_bar_yearly_by_mode,
    chart_hbar_yearly_share_by_maker,
    chart_bar_sales_by_hard_year,
    chart_bar_yearly_delta,
    chart_bar_month_year,
    chart_pie_yearly_share_by_maker,
)
from .chart_line import (
    chart_line_cumulative,
    chart_line_cumulative_delta,
    chart_line_sales,
    chart_line_weekly_by_hw_date,
    chart_line_cumsum_diffs,
    chart_line_pase_diffs,
    chart_line_ycumulative,
    chart_line_ycumulative_by_hw_year,
)
from .chart_heatmap import (
    chart_heatmap,
)
from .chart_rule import (
    chart_line_guide,
    chart_rule_xy,
)
from .hard_annotation import (
    load_hard_annotation,
    search_annotation,
    summarize_annotation,
    join_annotation,
)
from .hard_info import (
    get_hard_color,
    get_hard_colors,
    get_hard_dict,
    get_hard_names,
    get_hard_order,
    get_maker_colors,
    get_maker_order,
    load_hard_info,
    sort_hard,
    sort_maker,
)

# Import main functions from modules
from .hard_sales import (
    current_report_date,
    get_active_hw,
    get_active_maker,
    get_hw,
    get_hw_all,
    get_maker,
    get_maker_all,
    load_hard_sales,
)
from .forecast import (
    forecast_52w,
    forecast_crossover_52w,
    forecast_year_end_all,
    forecast_year_end_quarter_share,
    forecast_year_end_yoy_seasonal,
)
from .heuristics import (
    DEFAULT_HW_ACTION_KEYWORDS,
    add_seasonal_adjusted_units,
    detect_sales_spikes_and_regime_shifts,
    evaluate_ma52w_drawdown_turning_points,
    summarize_annual_momentum_transitions,
    summarize_early_lifecycle_features,
)
from .hard_sales_extract import (
    extract_by_date,
    extract_latest,
    extract_total,
    extract_week_reached_units,
    hard_sales_summary,
    maker_sales_summary,
    sales_value,
)
from .hard_sales_filter import (
    date_filter,
    delta_yearly_sales,
    monthly_sales,
    quarterly_sales,
    weekly_sales,
    yearly_maker_sales,
    yearly_sales,
)
from .hard_sales_long import (
    cumulative_sales_by_delta_long,
    cumulative_sales_long,
    maker_long,
    monthly_sales_long,
    quarterly_sales_long,
    sales_by_delta_long,
    sales_long,
    sales_with_offset_long,
    yearly_sales_long,
    cumsum_diffs_long,
    sales_pase_diffs_long,
    yearly_cumulative_long,
    yearly_cumulative_by_hwy_long,
)
from .hard_sales_pivot import (
    cumsum_diffs,
    pivot_cumulative_sales,
    pivot_cumulative_sales_by_delta,
    pivot_maker,
    pivot_monthly_sales,
    pivot_quarterly_sales,
    pivot_sales,
    pivot_sales_by_delta,
    pivot_sales_with_offset,
    pivot_yearly_sales,
)
from .hard_sales_report import (
    delta_week_ranking,
    disable_styler,
    monthly_sales_ranking,
    reached_unit_summary,
    rename_columns,
    rename_hw,
    style_df,
    style_sales,
    units_by_date_hw_table,
    weekly_sales_ranking,
    yearly_sales_ranking,
)
from .marimo_util import (
    HwSelect,
    MakerSelect,
)
from .icons import (
    ICON_SIZES,
    get_icon_bytes,
    get_icon_data_uri,
    get_icon_html,
    has_icon,
)
from .famitsu_logs import (
    load_famitsu_sku_logs,
)
from .util import (
    # Utility functions can be added here
    aggregate_daily_to_famitsu_weekly,
    report_begin,
    weeks_before,
    years_ago,
)

# Make commonly used functions available at package level
# __all__ = []
