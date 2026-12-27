"""
gamedata.util モジュールのテスト
"""
from datetime import date, datetime
import polars as pl
import pytest
from gamedata.util import (
    aggregate_daily_to_famitsu_weekly,
    report_begin,
    weeks_before,
    years_ago,
)


class TestReportBegin:
    """report_begin 関数のテスト"""

    def test_january(self):
        """1月 → 前年 4/1"""
        result = report_begin(datetime(2024, 1, 15))
        assert result == datetime(2023, 4, 1)

    def test_february(self):
        """2月 → 前年 4/1"""
        result = report_begin(datetime(2024, 2, 1))
        assert result == datetime(2023, 4, 1)

    def test_march(self):
        """3月 → 前年 4/1"""
        result = report_begin(datetime(2024, 3, 31))
        assert result == datetime(2023, 4, 1)

    def test_april(self):
        """4月 → 前年 7/1"""
        result = report_begin(datetime(2024, 4, 1))
        assert result == datetime(2023, 7, 1)

    def test_may(self):
        """5月 → 前年 7/1"""
        result = report_begin(datetime(2024, 5, 20))
        assert result == datetime(2023, 7, 1)

    def test_june(self):
        """6月 → 前年 7/1"""
        result = report_begin(datetime(2024, 6, 30))
        assert result == datetime(2023, 7, 1)

    def test_july(self):
        """7月 → 前年 10/1"""
        result = report_begin(datetime(2024, 7, 1))
        assert result == datetime(2023, 10, 1)

    def test_august(self):
        """8月 → 前年 10/1"""
        result = report_begin(datetime(2024, 8, 15))
        assert result == datetime(2023, 10, 1)

    def test_september(self):
        """9月 → 前年 10/1"""
        result = report_begin(datetime(2024, 9, 30))
        assert result == datetime(2023, 10, 1)

    def test_october(self):
        """10月 → 当年 1/1"""
        result = report_begin(datetime(2024, 10, 1))
        assert result == datetime(2024, 1, 1)

    def test_november(self):
        """11月 → 当年 1/1"""
        result = report_begin(datetime(2024, 11, 15))
        assert result == datetime(2024, 1, 1)

    def test_december(self):
        """12月 → 当年 1/1"""
        result = report_begin(datetime(2024, 12, 31))
        assert result == datetime(2024, 1, 1)

    def test_returns_datetime(self):
        """戻り値が datetime 型であること"""
        result = report_begin(datetime(2024, 6, 1))
        assert isinstance(result, datetime)

    def test_time_is_midnight(self):
        """戻り値の時刻が 00:00:00 であること"""
        result = report_begin(datetime(2024, 6, 1, 12, 30, 45))
        assert result.hour == 0
        assert result.minute == 0
        assert result.second == 0


class TestYearsAgo:
    """years_ago 関数のテスト"""

    def test_default_two_years(self):
        """デフォルト（2年前）の動作"""
        result = years_ago(datetime(2024, 6, 15))
        assert result == datetime(2022, 1, 1)

    def test_one_year_ago(self):
        """1年前の動作"""
        result = years_ago(datetime(2024, 6, 15), diff_year=1)
        assert result == datetime(2023, 1, 1)

    def test_five_years_ago(self):
        """5年前の動作"""
        result = years_ago(datetime(2024, 3, 10), diff_year=5)
        assert result == datetime(2019, 1, 1)

    def test_returns_january_first(self):
        """結果が1月1日であること"""
        result = years_ago(datetime(2024, 12, 31), diff_year=3)
        assert result.month == 1
        assert result.day == 1

    def test_returns_datetime(self):
        """戻り値が datetime 型であること"""
        result = years_ago(datetime(2024, 1, 1))
        assert isinstance(result, datetime)

    def test_year_calculation(self):
        """年の計算が正しいこと"""
        result = years_ago(datetime(2024, 1, 1), diff_year=10)
        assert result.year == 2014


class TestWeeksBefore:
    """weeks_before 関数のテスト"""

    def test_default_four_weeks(self):
        """デフォルト（4週間前）の動作"""
        base = datetime(2024, 2, 1)
        result = weeks_before(base)
        assert result == datetime(2024, 1, 4)

    def test_one_week_before(self):
        """1週間前の動作"""
        base = datetime(2024, 2, 1)
        result = weeks_before(base, diff_week=1)
        assert result == datetime(2024, 1, 25)

    def test_zero_weeks(self):
        """0週前（同じ日付）"""
        base = datetime(2024, 2, 1)
        result = weeks_before(base, diff_week=0)
        assert result == base

    def test_returns_datetime(self):
        """戻り値が datetime 型であること"""
        result = weeks_before(datetime(2024, 6, 1))
        assert isinstance(result, datetime)

    def test_crosses_month_boundary(self):
        """月をまたぐ計算が正しいこと"""
        base = datetime(2024, 3, 1)
        result = weeks_before(base, diff_week=2)
        assert result == datetime(2024, 2, 16)

    def test_crosses_year_boundary(self):
        """年をまたぐ計算が正しいこと"""
        base = datetime(2024, 1, 7)
        result = weeks_before(base, diff_week=2)
        assert result == datetime(2023, 12, 24)


class TestAggregateDailyToFamitsuWeekly:
    """aggregate_daily_to_famitsu_weekly 関数のテスト"""

    def test_monday_to_sunday_alignment_and_ordering(self):
        # 2026-12-14(月)〜2026-12-20(日) と 2026-12-21(月)〜2026-12-22(火) を順不同で投入
        daily = pl.DataFrame(
            {
                "date": [
                    date(2026, 12, 20),  # 日
                    date(2026, 12, 14),  # 月
                    date(2026, 12, 17),  # 木
                    date(2026, 12, 22),  # 翌週火
                    date(2026, 12, 21),  # 翌週月
                ],
                "price": [57000, 55000, 56000, 58200, 57500],
            }
        )
        weekly = aggregate_daily_to_famitsu_weekly(
            daily,
            date_col="date",
            value_cols=["price"],
            aggs=("mean", "max", "min", "first", "last"),
        )
        assert weekly.height == 2
        w1 = weekly.row(0, named=True)
        assert w1["begin_date"] == date(2026, 12, 14)
        assert w1["report_date"] == date(2026, 12, 20)
        assert w1["obs_days"] == 3
        assert w1["price_mean"] == pytest.approx(56000.0)
        assert w1["price_max"] == 57000
        assert w1["price_min"] == 55000
        assert w1["price_first"] == 55000
        assert w1["price_last"] == 57000

        w2 = weekly.row(1, named=True)
        assert w2["begin_date"] == date(2026, 12, 21)
        assert w2["report_date"] == date(2026, 12, 27)
        assert w2["obs_days"] == 2
        assert w2["price_first"] == 57500
        assert w2["price_last"] == 58200

    def test_group_by_and_auto_numeric_value_cols(self):
        daily = pl.DataFrame(
            {
                "dt": ["2026-12-14", "2026-12-15", "2026-12-14", "2026-12-15"],
                "model": ["White", "White", "Black", "Black"],
                "top_price": [55000, 56000, 56000, 57000],
                "note": ["a", "b", "c", "d"],
            }
        )
        weekly = aggregate_daily_to_famitsu_weekly(
            daily,
            date_col="dt",
            group_by="model",
            aggs=("mean", "median", "sum"),
        )
        assert weekly.height == 2
        assert weekly["model"].to_list() == ["Black", "White"]
        assert "top_price_mean" in weekly.columns
        assert "top_price_median" in weekly.columns
        assert "top_price_sum" in weekly.columns
        assert "note_mean" not in weekly.columns
        black = weekly.filter(pl.col("model") == "Black").row(0, named=True)
        assert black["top_price_mean"] == pytest.approx(56500.0)
        assert black["top_price_sum"] == 113000

    def test_datetime_input_and_year_boundary(self):
        # 2025-12-29(月)〜2026-01-04(日) の年またぎ
        daily = pl.DataFrame(
            {
                "ts": [datetime(2025, 12, 29, 9, 0), datetime(2026, 1, 2, 18, 30)],
                "val": [100.0, 200.0],
            }
        )
        weekly = aggregate_daily_to_famitsu_weekly(daily, date_col="ts", aggs=("mean",))
        assert weekly.height == 1
        assert weekly["begin_date"][0] == date(2025, 12, 29)
        assert weekly["report_date"][0] == date(2026, 1, 4)
        assert weekly["val_mean"][0] == pytest.approx(150.0)

    def test_empty_frame_and_validation_errors(self):
        empty = pl.DataFrame(schema={"date": pl.Date, "price": pl.Float64})
        out = aggregate_daily_to_famitsu_weekly(empty, aggs=("mean", "last"))
        assert out.is_empty()
        assert out.columns == ["begin_date", "report_date", "obs_days", "price_mean", "price_last"]

        with pytest.raises(ValueError, match="date_col"):
            aggregate_daily_to_famitsu_weekly(empty, date_col="missing")
        with pytest.raises(ValueError, match="value_cols"):
            aggregate_daily_to_famitsu_weekly(empty, value_cols=["missing"])
        with pytest.raises(ValueError, match="group_by"):
            aggregate_daily_to_famitsu_weekly(empty, group_by="missing")
        with pytest.raises(ValueError, match="未対応"):
            aggregate_daily_to_famitsu_weekly(empty, aggs=("unknown",))
