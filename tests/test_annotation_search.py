"""search_annotation のユニットテスト。"""

from datetime import date
import importlib.util
from pathlib import Path
import sqlite3

import polars as pl
import pytest

import gamedata as g
from gamedata import data_source
import gamedata.hard_annotation as ha


def _build_annotation_df(rows: list[dict], sample_info_df: pl.DataFrame) -> pl.DataFrame:
    """load_hard_annotation() と同じスキーマを持つテスト用 DataFrame を構築する。"""
    base_schema = {
        "id": pl.Int64,
        "annotation_date": pl.Date,
        "hw": pl.String,
        "note": pl.String,
        "desc": pl.String,
        "keywords": pl.String,
        "level": pl.Int64,
        "report_date": pl.Date,
    }
    raw = pl.DataFrame(rows, schema=base_schema)
    return ha._refine_annotation(ha._delta_annotation(raw, sample_info_df))


@pytest.fixture
def sample_annotation_df(sample_info_df: pl.DataFrame) -> pl.DataFrame:
    rows = [
        {
            "id": 10,
            "annotation_date": date(2020, 11, 12),
            "hw": "PS5",
            "note": "PS5 発売",
            "desc": "次世代機ローンチ",
            "keywords": "PlayStation 5|プレステ5",
            "level": 1,
            "report_date": date(2020, 11, 15),
        },
        {
            "id": 2,
            "annotation_date": date(2020, 11, 12),
            "hw": "NSW",
            "note": "あつまれ どうぶつの森 冬アプデ",
            "desc": "GTA とは無関係の季節イベント",
            "keywords": "あつ森|どう森",
            "level": 3,
            "report_date": date(2020, 11, 15),
        },
        {
            "id": 5,
            "annotation_date": date(2020, 11, 12),
            "hw": "XSX",
            "note": "オープンワールド大作",
            "desc": None,
            "keywords": "GTA|グランド・セフト・オート|グラセフ",
            "level": 1,
            "report_date": date(2020, 11, 15),
        },
        {
            "id": 3,
            "annotation_date": date(2020, 3, 20),
            "hw": "NSW",
            "note": "どうぶつの森 発売!",
            "desc": "バージョン 1.0 (初回版) [限定] +特典",
            "keywords": None,
            "level": 2,
            "report_date": date(2020, 3, 22),
        },
        {
            "id": 4,
            "annotation_date": date(2021, 1, 1),
            "hw": "PS5",
            "note": "DSi-LL / Ver.2 記念",
            "desc": "全角テスト ｉ－２ ｸﾞﾗｾﾌ",
            "keywords": "ドラクエ|DQ",
            "level": 0,
            "report_date": date(2021, 1, 3),
        },
        {
            "id": 6,
            "annotation_date": date(2021, 2, 1),
            "hw": "PS5",
            "note": "axb テスト",
            "desc": None,
            "keywords": None,
            "level": 4,
            "report_date": date(2021, 2, 7),
        },
        {
            "id": 7,
            "annotation_date": date(2021, 2, 1),
            "hw": "NSW",
            "note": "a.b リテラル一致",
            "desc": "C++ / (test) [beta] !?",
            "keywords": None,
            "level": 4,
            "report_date": date(2021, 2, 7),
        },
        {
            "id": 8,
            "annotation_date": date(2021, 3, 1),
            "hw": "XSX",
            "note": None,
            "desc": None,
            "keywords": "only_keyword_match",
            "level": 5,
            "report_date": date(2021, 3, 7),
        },
    ]
    return _build_annotation_df(rows, sample_info_df)


@pytest.fixture
def patched_annotations(monkeypatch, sample_annotation_df: pl.DataFrame) -> pl.DataFrame:
    monkeypatch.setattr(ha, "load_hard_annotation", lambda: sample_annotation_df.clone())
    return sample_annotation_df


def test_public_export():
    assert hasattr(g, "search_annotation")
    assert g.search_annotation is ha.search_annotation
    if hasattr(g, "__all__"):
        assert "search_annotation" in g.__all__


def test_single_query_matches_note_desc_and_keywords_or(patched_annotations):
    # note にのみ一致
    note_hits = g.search_annotation("オープンワールド")
    assert note_hits["id"].to_list() == [5]

    # desc にのみ一致
    desc_hits = g.search_annotation("次世代機ローンチ")
    assert desc_hits["id"].to_list() == [10]

    # keywords にのみ一致
    kw_hits = g.search_annotation("グランド・セフト・オート")
    assert kw_hits["id"].to_list() == [5]

    # desc (id=2) と keywords (id=5) にまたがる OR 一致
    or_hits = g.search_annotation("GTA")
    assert or_hits["id"].to_list() == [5, 2]


def test_multi_term_list_or_search_and_deduplication(patched_annotations):
    # id=5 は "GTA" と "グラセフ" の両方に一致するが重複しない
    dedup = g.search_annotation(["GTA", "グラセフ"])
    # 2020-11-12 level=1 (id=5), level=3 (id=2), 2021-01-01 level=0 (id=4: ｸﾞﾗｾﾌ)
    assert dedup["id"].to_list() == [5, 2, 4]

    # 3 語の OR 検索（note / desc / keywords にまたがる）
    result = g.search_annotation(["プレステ5", "どうぶつの森", "グラセフ"])
    # 2020-03-20 (id=3), 2020-11-12 level=1 (id=5, id=10), 2020-11-12 level=3 (id=2), 2021-01-01 (id=4)
    assert result["id"].to_list() == [3, 5, 10, 2, 4]


def test_list_query_ignores_whitespace_only_terms(patched_annotations):
    expected = g.search_annotation("プレステ5")
    actual = g.search_annotation(["", "   ", "\t\n", "\u3000", "プレステ5", "  "])
    assert actual.equals(expected)


@pytest.mark.parametrize(
    "empty_query",
    ["", "   ", "\t\n", "\u3000", [], ["", "   ", "\u3000"]],
)
def test_empty_or_blank_query_returns_empty_with_schema(patched_annotations, empty_query):
    result = g.search_annotation(empty_query)
    assert result.is_empty()
    assert result.schema == patched_annotations.schema


def test_case_insensitivity_and_nfkc_normalization(patched_annotations):
    # 大文字・小文字を無視
    assert g.search_annotation("gta")["id"].to_list() == [5, 2]
    assert g.search_annotation("playstation 5")["id"].to_list() == [10]

    # 全角英数・記号 -> 半角との一致 (２, ｉ, －)
    assert g.search_annotation("ｐｓ５")["id"].to_list() == [10]
    assert g.search_annotation("ＤＳｉ－ＬＬ")["id"].to_list() == [4]
    assert g.search_annotation("Ver.２")["id"].to_list() == [4]
    # 半角クエリ -> 保存側の全角文字 (ｉ－２) にも一致
    assert g.search_annotation("i-2")["id"].to_list() == [4]

    # 半角カタカナ <-> 全角カタカナ
    assert g.search_annotation("ｸﾞﾗｾﾌ")["id"].to_list() == [5, 4]
    assert g.search_annotation("グラセフ")["id"].to_list() == [5, 4]
    assert g.search_annotation("ﾄﾞﾗｸｴ")["id"].to_list() == [4]


def test_regex_metacharacters_treated_literally(patched_annotations):
    # '.' が任意文字として axb に誤一致しないこと
    assert g.search_annotation("a.b")["id"].to_list() == [7]

    # '!', '+', '()', '[', ']' などがエラーにならずリテラル一致すること
    assert g.search_annotation("発売!")["id"].to_list() == [3]
    assert g.search_annotation("+特典")["id"].to_list() == [3]
    assert g.search_annotation("(初回版)")["id"].to_list() == [3]
    assert g.search_annotation("[限定]")["id"].to_list() == [3]
    assert g.search_annotation("C++")["id"].to_list() == [7]
    assert g.search_annotation("[")["id"].to_list() == [3, 7]
    assert g.search_annotation("(")["id"].to_list() == [3, 7]
    assert g.search_annotation("!?")["id"].to_list() == [7]


def test_null_safety_for_note_desc_and_keywords(patched_annotations):
    # desc=None, keywords=None の行も安全に評価される
    assert g.search_annotation("axb")["id"].to_list() == [6]
    # note=None, desc=None で keywords のみ値がある行にも一致する
    assert g.search_annotation("only_keyword_match")["id"].to_list() == [8]


def test_hw_filter_single_and_list(patched_annotations):
    # 単一 str
    assert g.search_annotation("グラセフ", hw="XSX")["id"].to_list() == [5]
    assert g.search_annotation("グラセフ", hw="PS5")["id"].to_list() == [4]
    # list[str]
    assert g.search_annotation("どうぶつの森", hw=["NSW", "PS5"])["id"].to_list() == [3, 2]
    assert g.search_annotation("グラセフ", hw=["XSX", "PS5"])["id"].to_list() == [5, 4]
    # 空リスト
    empty = g.search_annotation("グラセフ", hw=[])
    assert empty.is_empty()
    assert empty.schema == patched_annotations.schema


def test_level_filter_and_zero_level(patched_annotations):
    # level=None は level=0 も含めてフィルタしない
    assert g.search_annotation("グラセフ", level=None)["id"].to_list() == [5, 4]

    # level=1 は 1 <= level <= 1 (level=0 は除外)
    assert g.search_annotation("GTA", level=1)["id"].to_list() == [5]
    assert g.search_annotation("グラセフ", level=5)["id"].to_list() == [5]

    # level=3 は 1 <= level <= 3
    assert g.search_annotation("GTA", level=3)["id"].to_list() == [5, 2]

    # level=0 は空 DataFrame（スキーマ保持）
    zero = g.search_annotation("GTA", level=0)
    assert zero.is_empty()
    assert zero.schema == patched_annotations.schema

    # 負の level も空 DataFrame
    neg = g.search_annotation("GTA", level=-1)
    assert neg.is_empty()
    assert neg.schema == patched_annotations.schema


def test_combined_hw_and_level_filter(patched_annotations):
    result = g.search_annotation("どうぶつの森", hw="NSW", level=2)
    assert result["id"].to_list() == [3]


def test_sort_order_date_level_id(sample_info_df, monkeypatch):
    rows = [
        {
            "id": 20,
            "annotation_date": date(2020, 11, 12),
            "hw": "PS5",
            "note": "target",
            "desc": None,
            "keywords": None,
            "level": 2,
            "report_date": date(2020, 11, 15),
        },
        {
            "id": 15,
            "annotation_date": date(2020, 11, 12),
            "hw": "PS5",
            "note": "target",
            "desc": None,
            "keywords": None,
            "level": 1,
            "report_date": date(2020, 11, 15),
        },
        {
            "id": 10,
            "annotation_date": date(2020, 11, 12),
            "hw": "PS5",
            "note": "target",
            "desc": None,
            "keywords": None,
            "level": 1,
            "report_date": date(2020, 11, 15),
        },
        {
            "id": 99,
            "annotation_date": date(2020, 1, 1),
            "hw": "NSW",
            "note": "target",
            "desc": None,
            "keywords": None,
            "level": 5,
            "report_date": date(2020, 1, 5),
        },
        {
            "id": 1,
            "annotation_date": date(2021, 1, 1),
            "hw": "XSX",
            "note": "target",
            "desc": None,
            "keywords": None,
            "level": 1,
            "report_date": date(2021, 1, 3),
        },
    ]
    df = _build_annotation_df(rows, sample_info_df)
    monkeypatch.setattr(ha, "load_hard_annotation", lambda: df.clone())

    result = g.search_annotation("target")
    assert result["id"].to_list() == [99, 10, 15, 20, 1]


def test_no_hits_returns_empty_dataframe_with_schema(patched_annotations):
    result = g.search_annotation("存在しないイベント名xyz")
    assert result.is_empty()
    assert result.schema == patched_annotations.schema


_REPO_ROOT = Path(__file__).resolve().parents[1]
_CSV_PATH = _REPO_ROOT / "database" / "annotation" / "game_annotation.csv"
_REFRESH_PATH = _REPO_ROOT / "database" / "annotation" / "refresh_annotation.py"


@pytest.fixture
def real_csv_annotation_db(tmp_path, monkeypatch):
    """実 CSV (game_annotation.csv) を一時 SQLite DB に投入し、search_annotation の対象にする。"""
    monkeypatch.delenv("GAMEHARD_DB", raising=False)
    spec = importlib.util.spec_from_file_location("refresh_annotation_csv_test", _REFRESH_PATH)
    assert spec is not None and spec.loader is not None
    refresh = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(refresh)

    db_path = tmp_path / "real_csv_annotation.db"
    refresh.refresh_annotation(str(db_path), str(_CSV_PATH))

    with sqlite3.connect(db_path) as conn:
        hws = [r[0] for r in conn.execute("SELECT DISTINCT hw FROM gamehard_annotation").fetchall()]
        conn.execute(
            "CREATE TABLE gamehard_info (id TEXT PRIMARY KEY, launch_date TEXT, "
            "maker_name TEXT, full_name TEXT)"
        )
        conn.executemany(
            "INSERT INTO gamehard_info VALUES (?, ?, ?, ?)",
            [(hw, "1998-01-01", "Maker", hw) for hw in hws],
        )
        conn.commit()

    monkeypatch.setattr(data_source, "_get_source", lambda: data_source.SQLiteSource(db_path))
    monkeypatch.setattr(ha, "_annotation_dataframe", None)
    return db_path


def test_real_csv_search_keywords_note_desc_and_filters(real_csv_annotation_db):
    all_df = ha.load_hard_annotation(no_cache=True)
    assert all_df.height >= 1800
    assert "keywords" in all_df.columns
    assert all_df["keywords"].null_count() < all_df.height

    # keywords 経由の一致 (別名・シリーズ名)
    tokioka = g.search_annotation("時オカ")
    assert "時のオカリナ" in tokioka["note"].to_list()
    assert tokioka["annotation_date"][0] == date(1998, 11, 21)

    grasef = g.search_annotation("グラセフ")
    assert grasef.height >= 2
    assert "GTA5" in grasef["note"].to_list()
    assert "GTA6" in grasef["note"].to_list()

    # note / desc 経由の一致
    bio = g.search_annotation("BIOHAZARD")
    assert any("ベロニカ" in n for n in bio["note"].to_list())

    # 複数語 list[str] OR 検索
    zelda_n64 = g.search_annotation(["時オカ", "ムジュラ"])
    assert {"時のオカリナ", "ムジュラ"}.issubset(set(zelda_n64["note"].to_list()))

    # NFKC 正規化・大文字小文字無視 (全角英数・記号、半角カナ)
    assert g.search_annotation("ocarina of time")["note"].to_list() == tokioka["note"].to_list()
    assert g.search_annotation("ｇｔａ６")["note"].to_list() == g.search_annotation("GTA6")["note"].to_list()
    assert g.search_annotation("ｸﾞﾗｾﾌ").equals(grasef)
    assert "エアロダンシ" in g.search_annotation("エアロダンシングi")["note"].to_list()
    assert "バイオ・ベロニカ" in g.search_annotation("-code:veronica-")["note"].to_list()
    assert "ハム太郎2" in g.search_annotation("ハム太郎２")["note"].to_list()

    # hw / level フィルタ
    gta6_ps5 = g.search_annotation("グラセフ6", hw="PS5")
    assert gta6_ps5["hw"].to_list() == ["PS5"]
    gta6_both = g.search_annotation("グラセフ6", hw=["PS5", "XSX"])
    assert set(gta6_both["hw"].to_list()) == {"PS5", "XSX"}

    gta6_lv1 = g.search_annotation("グラセフ6", level=1)
    assert gta6_lv1["level"].to_list() == [1]
    assert gta6_lv1["hw"].to_list() == ["PS5"]
    assert g.search_annotation("グラセフ6", level=0).is_empty()

    # ソート順確認 (annotation_date asc, level asc, id asc)
    mhr = g.search_annotation("モンハンライズ")
    assert mhr.height >= 4
    sort_keys = list(zip(mhr["annotation_date"].to_list(), mhr["level"].to_list(), mhr["id"].to_list()))
    assert sort_keys == sorted(sort_keys)
