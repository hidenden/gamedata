"""CSVの注釈補足情報をSQLiteとDataFrameに通すテスト。"""

import importlib.util
from pathlib import Path
import sqlite3
import subprocess
import sys

import polars as pl
import pytest

import gamedata.hard_annotation as ha
from gamedata import data_source


@pytest.mark.parametrize(
    ("mode", "period_columns"),
    [
        ("week", ["delta_week"]),
        ("month", ["year", "month"]),
        ("quarter", ["year", "q_num"]),
        ("fq", ["fiscal_year", "fq_num"]),
        ("year", ["year"]),
        ("fy", ["fiscal_year"]),
    ],
)
def test_summarize_keeps_first_most_important_annotation(mode, period_columns):
    annotations = pl.DataFrame(
        {
            "hw": ["A", "A", "A", "B", "A"],
            "level": [3, 1, 1, 2, 3],
            "note": ["lower priority", "first", "tie", "another machine", "later"],
            **{column: [1, 1, 1, 1, 2] for column in period_columns},
        }
    )

    summary = ha.summarize_annotation(annotations, mode)

    assert set(summary["note"]) == {"first", "another machine", "later"}
    assert summary[period_columns[0]].to_list() == [1, 1, 2]


_REFRESH_PATH = (
    Path(__file__).parents[1] / "database" / "annotation" / "refresh_annotation.py"
)


def _refresh_module():
    spec = importlib.util.spec_from_file_location("refresh_annotation_test", _REFRESH_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_desc_is_stored_loaded_and_joined(tmp_path, monkeypatch, sample_info_df, sample_sales_df):
    monkeypatch.delenv("GAMEHARD_DB", raising=False)
    csv_path = tmp_path / "annotation.csv"
    csv_path.write_text(
        "date,hw,note,level,desc,keywords\n"
        "2020-11-12,PS5,発売,5,発売日に関する記事用の補足,PS5|PlayStation 5|プレステ5\n"
        "2021-01-01,PS5,年始,3,   ,   \n",
        encoding="utf-8",
    )
    db_path = tmp_path / "annotation.db"
    refresh = _refresh_module()
    refresh.refresh_annotation(str(db_path), str(csv_path))

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            'SELECT note, "desc", keywords FROM gamehard_annotation ORDER BY id'
        ).fetchall()
        conn.execute(
            "CREATE TABLE gamehard_info (id TEXT PRIMARY KEY, launch_date TEXT, "
            "maker_name TEXT, full_name TEXT)"
        )
        conn.executemany("INSERT INTO gamehard_info VALUES (?, ?, ?, ?)", sample_info_df.rows())
    assert rows == [
        ("発売", "発売日に関する記事用の補足", "PS5|PlayStation 5|プレステ5"),
        ("年始", None, None),
    ]

    monkeypatch.setattr(data_source, "_get_source", lambda: data_source.SQLiteSource(db_path))
    monkeypatch.setattr(ha, "_annotation_dataframe", None)
    annotation_df = ha.load_hard_annotation(no_cache=True)
    assert annotation_df["desc"].to_list() == ["発売日に関する記事用の補足", "年始"]
    assert annotation_df["keywords"].to_list() == ["PS5|PlayStation 5|プレステ5", None]

    monkeypatch.setattr(ha, "load_hard_annotation", lambda: annotation_df)
    sales_df = sample_sales_df.filter(pl.col("report_date").eq(annotation_df["report_date"][0]))
    joined = ha.join_annotation(sales_df, level=5)
    assert "desc" in joined.columns
    assert "keywords" in joined.columns
    assert joined.filter(pl.col("hw") == "PS5")["desc"].to_list() == [
        "発売日に関する記事用の補足"
    ]
    assert ha.join_annotation(sales_df)["note"].equals(joined["note"])
    for threshold in (0, 4):
        without_events = ha.join_annotation(sales_df, level=threshold)
        assert without_events.height == sales_df.height
        assert without_events["note"].null_count() == sales_df.height


def test_refresh_accepts_legacy_csv_without_desc(tmp_path, monkeypatch):
    monkeypatch.delenv("GAMEHARD_DB", raising=False)
    csv_path = tmp_path / "legacy_annotation.csv"
    csv_path.write_text(
        "date,hw,note,level\n2020-11-12,PS5,発売,5\n", encoding="utf-8"
    )
    db_path = tmp_path / "annotation.db"
    refresh = _refresh_module()
    refresh.refresh_annotation(str(db_path), str(csv_path))

    with sqlite3.connect(db_path) as conn:
        assert conn.execute(
            'SELECT "desc", keywords FROM gamehard_annotation'
        ).fetchone() == (None, None)


def test_refresh_accepts_legacy_csv_without_keywords(tmp_path, monkeypatch):
    monkeypatch.delenv("GAMEHARD_DB", raising=False)
    csv_path = tmp_path / "legacy_without_keywords.csv"
    csv_path.write_text(
        "date,hw,note,level,desc\n"
        "2020-11-12,PS5,発売,5,発売日に関する補足\n",
        encoding="utf-8",
    )
    db_path = tmp_path / "annotation.db"
    refresh = _refresh_module()
    refresh.refresh_annotation(str(db_path), str(csv_path))

    with sqlite3.connect(db_path) as conn:
        assert conn.execute(
            'SELECT "desc", keywords FROM gamehard_annotation'
        ).fetchone() == ("発売日に関する補足", None)


def test_refresh_normalizes_blank_and_whitespace_keywords_to_null(tmp_path, monkeypatch):
    monkeypatch.delenv("GAMEHARD_DB", raising=False)
    csv_path = tmp_path / "keywords_whitespace.csv"
    csv_path.write_text(
        "date,hw,note,level,desc,keywords\n"
        "2020-11-12,PS5,発売,5,,\n"
        "2020-11-19,PS5,更新,3,,   \n"
        "2020-11-26,PS5,補足,2,,  GTA|グラセフ  \n",
        encoding="utf-8",
    )
    db_path = tmp_path / "annotation.db"
    refresh = _refresh_module()
    refresh.refresh_annotation(str(db_path), str(csv_path))

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT note, keywords FROM gamehard_annotation ORDER BY id"
        ).fetchall()
    assert rows == [
        ("発売", None),
        ("更新", None),
        ("補足", "GTA|グラセフ"),
    ]


@pytest.mark.parametrize(
    ("csv_body", "expected_msg"),
    [
        ("date,hw,note,level\n2020-02-30,PS5,発売,1\n", "日付が不正です"),
        ("date,hw,note,level\n2020-11-12,UNKNOWN,発売,1\n", "未知の hw"),
        ("date,hw,note,level\n2020-11-12,PS5,   ,1\n", "note が空です"),
        ("date,hw,note,level\n2020-11-12,PS5,発売,0\n", "level は1〜5"),
        ("date,hw,note,level\n2020-11-12,PS5,発売,6\n", "level は1〜5"),
        (
            "date,hw,note,level\n2020-11-12,PS5,発売,1\n2020-11-12,PS5,発売,2\n",
            "完全重複",
        ),
    ],
)
def test_refresh_rejects_invalid_csv_and_preserves_existing_table(
    tmp_path, monkeypatch, csv_body, expected_msg
):
    monkeypatch.delenv("GAMEHARD_DB", raising=False)
    refresh = _refresh_module()
    db_path = tmp_path / "annotation.db"

    valid_csv = tmp_path / "valid.csv"
    valid_csv.write_text(
        "date,hw,note,level,desc,keywords\n"
        "2020-11-12,PS5,発売,1,PS5発売,PlayStation 5\n",
        encoding="utf-8",
    )
    assert refresh.refresh_annotation(str(db_path), str(valid_csv)) == 1

    invalid_csv = tmp_path / "invalid.csv"
    invalid_csv.write_text(csv_body, encoding="utf-8")
    with pytest.raises(ValueError, match=expected_msg):
        refresh.refresh_annotation(str(db_path), str(invalid_csv))

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("SELECT date, hw, note, level FROM gamehard_annotation").fetchall()
    assert rows == [("2020-11-12", "PS5", "発売", 1)]


def test_refresh_rolls_back_on_sqlite_error(tmp_path, monkeypatch):
    monkeypatch.delenv("GAMEHARD_DB", raising=False)
    refresh = _refresh_module()
    db_path = tmp_path / "rollback.db"

    valid_csv = tmp_path / "valid.csv"
    valid_csv.write_text(
        "date,hw,note,level\n2020-11-12,PS5,発売,1\n", encoding="utf-8"
    )
    assert refresh.refresh_annotation(str(db_path), str(valid_csv)) == 1

    def fail_load(*args, **kwargs):
        raise RuntimeError("simulated insert failure")

    monkeypatch.setattr(refresh, "load_annotation_csv", fail_load)
    with pytest.raises(RuntimeError, match="simulated insert failure"):
        refresh.refresh_annotation(str(db_path), str(valid_csv))

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("SELECT date, hw, note, level FROM gamehard_annotation").fetchall()
    assert rows == [("2020-11-12", "PS5", "発売", 1)]


def test_refresh_cli_works_from_any_cwd_and_is_quiet(tmp_path):
    csv_path = tmp_path / "cli_annotation.csv"
    csv_path.write_text(
        "date,hw,note,level,desc,keywords\n"
        "2020-11-12,PS5,発売,1,PS5発売,PS5\n",
        encoding="utf-8-sig",
    )
    db_path = tmp_path / "cli.db"

    result = subprocess.run(
        [
            sys.executable,
            str(_REFRESH_PATH),
            "--csv",
            str(csv_path),
            "--db",
            str(db_path),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == f"Refreshed gamehard_annotation: 1 rows -> {db_path}"
    assert "Inserted data into" not in result.stdout

    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM gamehard_annotation").fetchone() == (1,)
