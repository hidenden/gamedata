"""database/annotation/collect_raw.py のユニットテスト（オフラインフィクスチャ）。"""

from datetime import date
import importlib.util
import json
from pathlib import Path

import pytest


_COLLECT_PATH = (
    Path(__file__).resolve().parents[1] / "database" / "annotation" / "collect_raw.py"
)


def _collect_module():
    spec = importlib.util.spec_from_file_location("collect_raw_test", _COLLECT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_get_target_months_rollover_and_leap_year():
    mod = _collect_module()
    start, end, months = mod.get_target_months(date(2026, 12, 29))
    assert start == date(2026, 12, 1)
    assert end == date(2027, 1, 31)
    assert months == {"2026-12", "2027-01"}

    start2, end2, months2 = mod.get_target_months(date(2024, 1, 15))
    assert start2 == date(2024, 1, 1)
    assert end2 == date(2024, 2, 29)
    assert months2 == {"2024-01", "2024-02"}


def test_parse_4gamer_calendar_and_detail_html():
    mod = _collect_module()
    cal_html = """
    <div id="CALENDER_TOP">
    ↓1件↓
    <tr>
      <td class="title"><img src="/tags/TS/TS030/screenshot_5.gif"/><a href="/games/001/G000001/">テストNS2</a></td>
      <td class="release">2026/12/10</td>
    </tr>
    ↑1件↑
    ↓1件↓
    <tr>
      <td class="title"><img src="/tags/TS/TS025/screenshot_5.gif"/><a href="/games/002/G000002/">除外XboxOne</a></td>
      <td class="release">2026/12/10</td>
    </tr>
    ↑1件↑
    ↓1件↓
    <tr>
      <td class="title"><img src="/tags/TS/TS027/screenshot_5.gif"/><a href="/games/003/G000003/">対象外月</a></td>
      <td class="release">2027/02/01</td>
    </tr>
    ↑1件↑
    ↑スケジュール 当月分↑
    </div>
    """
    rows = mod.parse_4gamer_calendar_html(cal_html, {"2026-12", "2027-01"})
    assert rows == [
        {
            "date": "2026-12-10",
            "hw": "NS2",
            "title": "テストNS2",
            "detail_url": "https://www.4gamer.net/games/001/G000001/",
        }
    ]

    pkg_detail = """
    <table>
      <tr><th>公式サイト</th><td>：</td><td><a href="https://example.com/game">公式</a></td></tr>
      <tr><th>発売元・開発元</th><td>：</td><td><div class="publisher"><a href="/p/1">任天堂</a> / <a href="/p/2">開発会社</a></div></td></tr>
      <tr><th>価格</th><td>：</td><td>パッケージ版：7,980円，ダウンロード版：6,980円</td></tr>
    </table>
    """
    info_pkg = mod.parse_4gamer_detail_html(pkg_detail)
    assert info_pkg["pub"] == "任天堂"
    assert info_pkg["official_url"] == "https://example.com/game"
    assert info_pkg["level_4g"] == 6

    dl_detail = """
    <table>
      <tr><th>発売元</th><td>：</td><td><a href="/p/3">ハムスター</a></td></tr>
      <tr><th>価格</th><td>：</td><td>ダウンロード専用：1,100円（税込）</td></tr>
    </table>
    """
    assert mod.parse_4gamer_detail_html(dl_detail)["level_4g"] == 7


def test_parse_famitsu_schedule_and_detail_html():
    mod = _collect_module()
    next_data = {
        "props": {
            "pageProps": {
                "scheduleTitleGroupsData": {
                    "data": [
                        {
                            "gameTitles": [
                                {
                                    "gameTitleItems": [
                                        {
                                            "platform": "switch2",
                                            "releaseDateType": "Confirmed",
                                            "releaseDateOrder": 20261203,
                                            "nameJa": "テストRPG",
                                            "isMain": True,
                                            "isDownload": False,
                                            "groupId": 100,
                                        },
                                        {
                                            "platform": "switch2",
                                            "releaseDateType": "Confirmed",
                                            "releaseDateOrder": 20261203,
                                            "nameJa": "テストRPG （ニンテンドーeショップ ダウンロード版）",
                                            "isMain": False,
                                            "isDownload": True,
                                            "groupId": 100,
                                        },
                                        {
                                            "platform": "switch2",
                                            "releaseDateType": "Tentative",
                                            "releaseDateOrder": 20261215,
                                            "nameJa": "未確定タイトル",
                                            "isMain": True,
                                            "isDownload": False,
                                            "groupId": 101,
                                        },
                                    ]
                                }
                            ]
                        }
                    ]
                }
            }
        }
    }
    html = f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(next_data)}</script>'
    rows = mod.parse_famitsu_schedule_html(html, "switch2", {"2026-12", "2027-01"})
    assert rows == [
        {
            "date": "2026-12-03",
            "hw": "NS2",
            "title": "テストRPG",
            "level_fam": 6,
            "group_id": 100,
        }
    ]

    detail_data = {
        "props": {
            "pageProps": {
                "gameTitleInformationData": {
                    "manufacturer": "スクウェア・エニックス",
                    "relatedLinks": [
                        {"name": "Amazon", "url": "https://www.amazon.co.jp/dp/123"},
                        {"name": "公式サイト", "url": "https://example.jp/rpg/"},
                    ],
                }
            }
        }
    }
    detail_html = f'<script id="__NEXT_DATA__">{json.dumps(detail_data)}</script>'
    assert mod.parse_famitsu_detail_html(detail_html) == (
        "スクウェア・エニックス",
        "https://example.jp/rpg/",
    )


def test_merge_sources_prioritizes_4gamer_and_excludes_bundles_and_budget():
    mod = _collect_module()
    g4_items = [
        {
            "date": "2026-12-10",
            "hw": "PS5",
            "title": "Aeruta（アルタ）",
            "level_4g": 6,
            "pub": "PLAYISM",
            "official_url": "https://aeruta.example/",
        },
        {
            "date": "2027-01-28",
            "hw": "PS5",
            "title": "Until Dawn 2",
            "level_4g": None,
            "pub": "SIE",
            "official_url": "https://ud2.example/",
        },
    ]
    fam_items = [
        {
            "date": "2026-12-24",
            "hw": "PS5",
            "title": "Aeruta（アルタ）",
            "level_fam": 7,
            "group_id": 200,
        },
        {
            "date": "2027-01-28",
            "hw": "PS5",
            "title": "Until Dawn 2 -祟り島の惨劇-",
            "level_fam": 6,
            "group_id": 201,
        },
        {
            "date": "2026-12-04",
            "hw": "NS2",
            "title": "Nintendo Switch 2（日本語・国内専用） モンスターハンターワイルズ セット",
            "level_fam": 6,
            "group_id": 202,
        },
        {
            "date": "2026-12-10",
            "hw": "NSW",
            "title": "名作RPG Best版",
            "level_fam": 6,
            "group_id": 203,
        },
    ]
    merged, conflicts = mod.merge_sources(g4_items, fam_items)
    rows = mod.build_initial_rows(merged)
    assert len(rows) == 2
    assert len(conflicts) == 1
    assert "4Gamer=2026-12-10 vs Famitsu=2026-12-24" in conflicts[0]

    by_desc = {r["desc"]: r for r in rows}
    assert by_desc["Aeruta（アルタ）"]["date"] == "2026-12-10"
    assert by_desc["Aeruta（アルタ）"]["level"] == "6"
    assert by_desc["Until Dawn 2"]["level"] == "6"


def test_review_targets_and_apply_overrides():
    mod = _collect_module()
    rows = [
        {
            "date": "2027-01-21",
            "hw": "NS2",
            "note": "餓狼伝説 City of the Wolves S…",
            "level": "6",
            "desc": "餓狼伝説 City of the Wolves Starter Edition",
            "keywords": "",
            "pub": "SNK",
            "URL": "https://snk.example/",
        },
        {
            "date": "2027-01-21",
            "hw": "PS5",
            "note": "餓狼伝説 City of the Wolves S…",
            "level": "6",
            "desc": "餓狼伝説 City of the Wolves Starter Edition",
            "keywords": "",
            "pub": "SNK",
            "URL": "https://snk.example/",
        },
        {
            "date": "2027-01-21",
            "hw": "NSW",
            "note": "小粒DL",
            "level": "7",
            "desc": "小粒DL",
            "keywords": "",
            "pub": "Indie",
            "URL": "",
        },
    ]
    review = mod.find_review_targets(rows)
    assert review["total_rows"] == 3
    assert review["unique_titles"] == 2
    assert len(review["polish_candidates"]) == 1
    cand = review["polish_candidates"][0]
    assert cand["hws"] == ["NS2", "PS5"]
    assert set(cand["reasons"]) == {"packaged_level_6", "note_truncated", "keywords_empty"}

    overrides = {
        "餓狼伝説 City of the Wolves Starter Edition": {
            "note": "餓狼伝説CotW SE",
            "keywords": "Fatal Fury|CotW",
        },
        "2027-01-21|NSW|小粒DL": {"drop": True},
    }
    updated = mod.apply_overrides(rows, overrides)
    assert len(updated) == 2
    assert all(r["note"] == "餓狼伝説CotW SE" for r in updated)
    assert all(r["keywords"] == "Fatal Fury|CotW" for r in updated)


def test_validate_raw_csv_and_write_batch_json(tmp_path):
    mod = _collect_module()
    start, end = date(2026, 12, 1), date(2027, 1, 31)
    good_csv = tmp_path / "20261229.csv"
    rows = [
        {
            "date": "2026-12-10",
            "hw": "NS2",
            "note": "テスト",
            "level": "6",
            "desc": "テストタイトル, カンマ付き",
            "keywords": "Test",
            "pub": "任天堂",
            "URL": "https://example.jp/",
        }
    ]
    mod.write_raw_csv(rows, good_csv)
    validated = mod.validate_raw_csv(good_csv, start, end)
    assert len(validated) == 1

    batch_path = tmp_path / "batch.json"
    mod.write_gsheets_batch_json(validated, batch_path)
    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    assert batch[0] == {"op": "clear", "range": "candidates!A2:H"}
    assert batch[1]["op"] == "write"
    assert batch[1]["range"] == "candidates!A2"
    assert batch[1]["data"][0][3] == 6
    assert isinstance(batch[1]["data"][0][3], int)
    assert batch[1]["data"][0][4] == "テストタイトル, カンマ付き"

    # Empty rows omits write op
    empty_batch = tmp_path / "empty.json"
    mod.write_gsheets_batch_json([], empty_batch)
    assert json.loads(empty_batch.read_text(encoding="utf-8")) == [
        {"op": "clear", "range": "candidates!A2:H"}
    ]

    # Validation failure cases
    bad_cases = [
        b"\xef\xbb\xbfdate,hw,note,level,desc,keywords,pub,URL\n",
        b"date,hw,note,level,desc,keywords,pub,URL\r\n",
        "date,hw,note,level,desc,keywords,pub,URL\n2027-02-01,NS2,x,6,x,,,\n".encode("utf-8"),
        "date,hw,note,level,desc,keywords,pub,URL\n2026-12-10,PC,x,6,x,,,\n".encode("utf-8"),
        "date,hw,note,level,desc,keywords,pub,URL\n2026-12-10,NS2,x,5,x,,,\n".encode("utf-8"),
        "date,hw,note,level,desc,keywords,pub,URL\n2026-12-10,NS2, x ,6,x,,,\n".encode("utf-8"),
    ]
    for idx, payload in enumerate(bad_cases):
        bad_csv = tmp_path / f"bad_{idx}.csv"
        bad_csv.write_bytes(payload)
        with pytest.raises(ValueError):
            mod.validate_raw_csv(bad_csv, start, end)


def test_collect_guardrail_raises_on_empty_source(tmp_path, monkeypatch):
    mod = _collect_module()
    monkeypatch.setattr(mod, "_fetch_4gamer_all", lambda *a, **k: [])
    monkeypatch.setattr(mod, "_fetch_famitsu_all", lambda *a, **k: [{"date": "2026-12-01", "hw": "NS2", "title": "x", "level_fam": 6}])
    with pytest.raises(RuntimeError, match="4Gamer"):
        mod.main(["collect", "--date", "2026-12-29", "--output", str(tmp_path / "out.csv")])

    monkeypatch.setattr(mod, "_fetch_4gamer_all", lambda *a, **k: [{"date": "2026-12-01", "hw": "NS2", "title": "x", "detail_url": "https://example.com"}])
    monkeypatch.setattr(mod, "_fetch_famitsu_all", lambda *a, **k: [])
    with pytest.raises(RuntimeError, match="ファミ通"):
        mod.main(["collect", "--date", "2026-12-29", "--output", str(tmp_path / "out.csv")])
