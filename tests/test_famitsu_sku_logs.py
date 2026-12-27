"""gamedata.famitsu_logs モジュールのテスト"""

from datetime import date
from pathlib import Path

import polars as pl
import pytest

import gamedata as g
from gamedata import catalog
from gamedata.famitsu_logs import FAMITSU_SKU_LOGS_SCHEMA, load_famitsu_sku_logs


def _write_log(path: Path, content: str) -> None:
    path.write_text(content.strip() + "\n", encoding="utf-8")


class TestLoadFamitsuSkuLogs:
    """load_famitsu_sku_logs 関数のテスト"""

    def test_parse_txt_and_log_with_period_note_priority(self, tmp_path: Path):
        # ファイル名がずれている .txt（9/11ファイルだが9/13週）と重複時の .log 優先を検証
        _write_log(
            tmp_path / "20260911.txt",
            """
            https://www.famitsu.com/article/202609/10001

            PS5／117台（累計592万34台）
            PS5 デジタル・エディション／7082台（累計142万9401台）
            PS5 Pro／295台（累計36万9831台）
            XBOX Series X／48台（累計32万8654台）
            Nintendo Switch（有機ELモデル）／1000台（累計960万100台）

            ※ゲームソフト＆ハードともに、集計期間は2026年9月7日～9月13日。
            """,
        )
        # 同じ 2026-09-13 集計週の .log を置いた場合 .log が優先される
        _write_log(
            tmp_path / "20260913.log",
            """
            https://www.famitsu.com/article/202609/10002

            PS5／120台（累計592万37台）
            PS5 デジタル・エディション／7080台（累計142万9399台）
            PS5 Pro／300台（累計36万9836台）
            XBOX Series X デジタルエディション／282台（累計37320台）

            ※ゲームソフト＆ハードともに、集計期間は2026年9月7日～9月13日。
            """,
        )

        df = load_famitsu_sku_logs(tmp_path)
        assert df.height == 4
        assert df["report_date"].unique().to_list() == [date(2026, 9, 13)]
        assert df["begin_date"].unique().to_list() == [date(2026, 9, 7)]
        assert df["period_date"].unique().to_list() == [7]
        assert df["log_file"].unique().to_list() == ["20260913.log"]
        assert df["source_url"].unique().to_list() == [
            "https://www.famitsu.com/article/202609/10002"
        ]

        ps5_std = df.filter(pl.col("sku") == "PS5").row(0, named=True)
        assert ps5_std["hw"] == "PS5"
        assert ps5_std["units"] == 120
        assert ps5_std["sum_units"] == 5_920_037
        assert ps5_std["hw_units"] == 7_500
        assert ps5_std["sku_share_pct"] == pytest.approx(1.6, abs=1e-2)

        ps5_de = df.filter(pl.col("sku") == "PS5 デジタル・エディション").row(0, named=True)
        assert ps5_de["sku_share_pct"] == pytest.approx(94.4, abs=1e-2)

        xsx_de = df.filter(pl.col("hw") == "XSX").row(0, named=True)
        assert xsx_de["sku"] == "Xbox Series X デジタルエディション"
        assert xsx_de["sum_units"] == 37_320

        # catalog スキーマと完全一致すること
        inspect = catalog.inspect_frame(df, dataset="famitsu_sku_logs")
        assert inspect["validation"]["status"] == "schema_match"

    def test_year_crossing_and_filters(self, tmp_path: Path):
        _write_log(
            tmp_path / "20260104.log",
            """
            https://www.famitsu.com/article/202601/20001

            Switch2／50,000台（累計100万台）
            PS5 デジタル・エディション／10,000台（累計150万5台）

            ※ゲームソフト＆ハードともに、集計期間は2025年12月22日～2026年1月4日。
            """,
        )
        _write_log(
            tmp_path / "20260111.log",
            """
            https://www.famitsu.com/article/202601/20002

            Switch2／40,000台（累計104万台）
            PS5 デジタル・エディション／8,000台（累計150万8005台）

            ※ゲームソフト＆ハードともに、集計期間は2026年1月5日～1月11日。
            """,
        )

        # 年またぎ14日集計
        all_df = g.load_famitsu_sku_logs(tmp_path)
        first_wk = all_df.filter(pl.col("report_date") == date(2026, 1, 4))
        assert first_wk["begin_date"].unique().to_list() == [date(2025, 12, 22)]
        assert first_wk["period_date"].unique().to_list() == [14]
        assert first_wk.filter(pl.col("sku") == "Switch2")["sum_units"][0] == 1_000_000
        assert (
            first_wk.filter(pl.col("sku") == "PS5 デジタル・エディション")["sum_units"][0]
            == 1_500_005
        )

        # hw / begin / end フィルタ
        filtered = g.load_famitsu_sku_logs(
            tmp_path, hw="PS5", begin=date(2026, 1, 5), end=date(2026, 1, 11)
        )
        assert filtered.height == 1
        assert filtered["hw"][0] == "PS5"
        assert filtered["units"][0] == 8_000

    def test_missing_or_empty_dir_returns_typed_empty_frame(self, tmp_path: Path):
        missing_df = load_famitsu_sku_logs(tmp_path / "does_not_exist")
        assert missing_df.is_empty()
        assert missing_df.schema == FAMITSU_SKU_LOGS_SCHEMA

        empty_dir = tmp_path / "empty"
        empty_dir.mkdir()
        empty_df = load_famitsu_sku_logs(empty_dir)
        assert empty_df.is_empty()
        assert empty_df.schema == FAMITSU_SKU_LOGS_SCHEMA

    def test_real_repo_logs_if_present(self):
        repo_logs = Path(__file__).resolve().parents[1] / "database" / "update" / "logs"
        if not repo_logs.exists():
            pytest.skip("database/update/logs not present")
        df = g.load_famitsu_sku_logs(hw="PS5")
        assert df.height > 0
        assert set(df["hw"].unique().to_list()) == {"PS5"}
        assert "PS5 デジタル・エディション" in df["sku"].unique().to_list()
        inspect = catalog.inspect_frame(df, dataset="famitsu_sku_logs")
        assert inspect["validation"]["status"] == "schema_match"
