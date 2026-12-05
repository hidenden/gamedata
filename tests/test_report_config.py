from datetime import date, datetime
from pathlib import Path
import sys

import polars as pl
import pytest

REPORT_DIR = Path(__file__).resolve().parents[1] / "notebook" / "report"
if str(REPORT_DIR) not in sys.path:
    sys.path.insert(0, str(REPORT_DIR))

import report_config


def _sample_df() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "report_date": [date(2026, 11, 22), date(2026, 11, 29)],
            "hw": ["NS2", "NS2"],
            "units": [36823, 45182],
        }
    )


def test_get_config_resolves_latest_date_from_df(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv(report_config.REPORT_DATE_ENV, raising=False)
    meta = tmp_path / "release_meta.toml"
    meta.write_text(
        'date = ""\ncaption = "任天堂の年末商戦始まりました"\nx_post = "本文テスト"\n',
        encoding="utf-8",
    )

    cfg = report_config.get_config(df=_sample_df(), meta_path=meta)

    assert cfg["date"] == datetime(2026, 11, 29)
    assert cfg["year"] == 2026
    assert cfg["large"] is True
    assert cfg["caption"] == "任天堂の年末商戦始まりました"
    assert cfg["description"] == "任天堂の年末商戦始まりました:2026.11.29ハード週販レポート"
    assert cfg["x_post"] == "本文テスト"


def test_get_config_uses_explicit_meta_date(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv(report_config.REPORT_DATE_ENV, raising=False)
    meta = tmp_path / "release_meta.toml"
    meta.write_text(
        'date = "2026-11-22"\ncaption = "過去再生成"\nx_post = ""\n',
        encoding="utf-8",
    )

    cfg = report_config.get_config(df=_sample_df(), meta_path=meta)

    assert cfg["date"] == datetime(2026, 11, 22)
    assert cfg["description"] == "過去再生成:2026.11.22ハード週販レポート"


def test_get_config_env_date_overrides_meta_date(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv(report_config.REPORT_DATE_ENV, "2026-11-15")
    meta = tmp_path / "release_meta.toml"
    meta.write_text(
        'date = "2026-11-22"\ncaption = ""\nx_post = ""\n',
        encoding="utf-8",
    )

    cfg = report_config.get_config(df=_sample_df(), meta_path=meta)

    assert cfg["date"] == datetime(2026, 11, 15)
    assert cfg["description"] == "2026.11.15ハード週販レポート"
