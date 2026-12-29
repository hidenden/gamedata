#!/usr/bin/env python3
"""4Gamer / ファミ通から今月・来月の確定発売スケジュールを収集し、raw CSV と
gsheets バッチ JSON を生成・検証するスクリプト（品質重視パターン対応）。

ワークフロー:
  1. `collect` で両サイトを収集・統合し、raw CSV と AI レビュー用 JSON を出力する。
  2. AI が `level=6` 等を中心に `note` / `keywords` 補完・近接重複調整の overrides JSON を作成する。
  3. `finalize` で overrides を適用・検証し、`gsheets mutate batch` 用 JSON を出力する。

注意:
  - 外部ライブラリは使用せず、Python 標準ライブラリのみで動作する。
  - `database/annotation/game_annotation.csv` との差分・重複チェックは行わない
    （重複判定は Google Sheets の数式と GAS マージ側に集約）。
"""

from __future__ import annotations

import argparse
import calendar
from collections import Counter, defaultdict
import concurrent.futures
import csv
from datetime import date
from html import unescape
import json
from pathlib import Path
import re
import unicodedata
import urllib.request

ANNOTATION_DIR = Path(__file__).resolve().parent
RAW_DIR = ANNOTATION_DIR / "raw"
TARGET_HWS = {"NS2", "NSW", "PS5", "PS4", "XSX"}
CSV_FIELDNAMES = ["date", "hw", "note", "level", "desc", "keywords", "pub", "URL"]
FOURGAMER_TS_MAP = {
    "TS030": "NS2",
    "TS026": "NSW",
    "TS027": "PS5",
    "TS024": "PS4",
    "TS028": "XSX",
}
FAMITSU_HW_MAP = {
    "switch2": "NS2",
    "switch": "NSW",
    "ps5": "PS5",
    "ps4": "PS4",
    "xsx": "XSX",
}
USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"

EXCLUDE_PATTERNS = [
    re.compile(r"Nintendo Switch 2（日本語・国内専用）.*セット$"),
    re.compile(r"廉価版|Best版|ベスト版|新価格版|お買得|バリューパック", re.I),
]
DL_ONLY_PATTERNS = [
    re.compile(r"^アーケードアーカイブス"),
    re.compile(r"^コンソールアーカイブス"),
    re.compile(r"^EGGコンソール"),
    re.compile(r"^G-MODEアーカイブス"),
    re.compile(r"^ケムコ"),
    re.compile(r"ダウンロード版"),
    re.compile(r"DLC|拡張パック|追加コンテンツ"),
]
EDITION_SUFFIX_RE = re.compile(
    r"(?:\s*[-－—]\s*|\s+)?"
    r"(?:デラックスエディション|アルティメットエディション|コレクターズエディション|"
    r"初回限定特装版|限定版|特装版|通常版|Deluxe\s*Edition|Ultimate\s*Edition)$",
    re.I,
)
DL_LABEL_RE = re.compile(
    r"（(?:ニンテンドーeショップ|PS Store|ダウンロード版|PS4版|PS5版)?\s*ダウンロード版）"
    r"|\((?:ニンテンドーeショップ|PS Store)?\s*ダウンロード版\)"
)
UNICODE_HYPHENS_RE = re.compile(r"[‐‑‒–—−]")

# 既知シリーズの短縮名・検索別名辞書（AI 仕上げ前の初期値）
NOTE_REPLACEMENTS = (
    ("ドラゴンクエストモンスターズ4", "DQM4", True),
    ("モンスターハンターワイルズ", "MHWs", True),
    ("Fit Boxing 刀剣乱舞", "FB刀剣乱舞", True),
    ("きかんしゃトーマスとなかまたち：ソドー島の不思議", "きかんしゃトーマス", True),
    ("レイトン教授と蒸気の新世界", "レイトン教授", False),
    ("スーパーダンガンロンパ2×2", "ダンガンロンパ2×2", False),
    ("Forza Horizon 6", "FH6", False),
    ("仁王3 Complete Edition", "仁王3 CE", False),
    ("どこかで見た“あのゲー”ムたちを棒人間で作ってみたけれど", "あのゲー棒人間", False),
    ("どこかで見た“あのゲー”ムたちを棒人間でつくってみたけれど", "あのゲー棒人間", False),
    ("どこかで見た“あのゲー”ムたちをもっと激しく作ってみたけれど", "あのゲー激", False),
    ("ゼノブレイド3 NS2E", "ゼノブレイド3 NS2", False),
    ("バイオハザード RE：", "バイオRE:", False),
    ("バイオハザード RE:", "バイオRE:", False),
    ("グランド・セフト・オート", "GTA", False),
)
KNOWN_KEYWORDS = {
    "ドラゴンクエストモンスターズ4": ["ドラクエモンスターズ4", "Dragon Quest Monsters 4", "DQM4"],
    "モンスターハンターワイルズ": ["モンハンワイルズ", "MHWs", "Monster Hunter Wilds"],
    "ゼノブレイド3": ["Xenoblade Chronicles 3"],
    "レイトン教授と蒸気の新世界": ["Professor Layton and the New World of Steam"],
    "進撃の巨人3": ["Attack on Titan 3", "AOT3"],
    "スーパーダンガンロンパ2×2": ["ダンロン2×2", "Super Danganronpa 2x2"],
    "Fit Boxing 刀剣乱舞": ["フィットボクシング", "とうらぶ"],
    "STRANGER THAN HEAVEN": ["ストレンジャー ザン ヘブン", "龍が如くスタジオ"],
    "Forza Horizon 6": ["フォルツァ ホライゾン6", "FH6"],
    "メトロイド ラヴェナス": ["Metroid Ravenous", "メトロイドRAVENOUS"],
    "仁王3 Complete Edition": ["Nioh 3 Complete Edition"],
    "Fate/EXTRA Record": ["フェイト エクストラ レコード"],
    "Aeruta": ["アルタ"],
    "コーヒートーク トーキョー": ["Coffee Talk Tokyo"],
    "レイマン レジェンド リトールド": ["Rayman Legends Retold"],
    "バイオハザード RE": ["Resident Evil"],
    "地球防衛軍6": ["EDF6"],
    "餓狼伝説 City of the Wolves": ["Fatal Fury: City of the Wolves", "CotW"],
    "アーケードアーカイブス": ["アケアカ", "Arcade Archives"],
}


def get_target_months(ref_date: date) -> tuple[date, date, set[str]]:
    """基準日 ref_date の今月1日〜来月末日と対象年月集合（YYYY-MM）を返す。"""
    start = date(ref_date.year, ref_date.month, 1)
    if ref_date.month == 12:
        next_year, next_month = ref_date.year + 1, 1
    else:
        next_year, next_month = ref_date.year, ref_date.month + 1
    last_day = calendar.monthrange(next_year, next_month)[1]
    end = date(next_year, next_month, last_day)
    target_months = {f"{start.year:04d}-{start.month:02d}", f"{next_year:04d}-{next_month:02d}"}
    return start, end, target_months


def infer_ref_date_from_csv(csv_path: Path) -> date:
    """`YYYYMMDD.csv` 形式のファイル名から基準日を推定する。"""
    m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})", csv_path.stem)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return date.today()


def clean_html(text: str) -> str:
    return unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))).strip()


def norm_title(s: str) -> str:
    """タイトル照合用の正規化キーを生成する。"""
    s = unicodedata.normalize("NFKC", s or "")
    s = DL_LABEL_RE.sub("", s)
    # 括弧内の読み・英題・プラットフォーム補足などを除去
    s = re.sub(r"（[^）]*）|\([^)]*\)", "", s)
    s = re.sub(r"\s*Nintendo\s+Switch\s*2\s*Edition\s*$", "", s, flags=re.I)
    s = EDITION_SUFFIX_RE.sub("", s.strip())
    s = s.replace("つくって", "作って")
    s = re.sub(r"\s+", "", s).lower()
    s = re.sub(r"[：:・\-‐‑‒–—−!！?？,，.。「」『』【】〜~（）()\"”’'＋+&＆/／「」]", "", s)
    return s


def is_excluded_title(title: str) -> bool:
    return any(p.search(title) for p in EXCLUDE_PATTERNS)


def fetch_bytes(url: str, timeout: int = 15) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def parse_4gamer_calendar_html(html: str, target_months: set[str]) -> list[dict]:
    """4Gamer プラットフォーム別トップページの `#CALENDER_TOP` から対象行を抽出する。"""
    start = html.find('id="CALENDER_TOP"')
    if start == -1:
        return []
    end = html.find("↑スケジュール 当月分↑", start)
    chunk = html[start : end + 200] if end != -1 else html[start:]

    rows: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    for block in re.findall(r"↓1件↓([\s\S]*?)↑1件↑", chunk):
        m_ts = re.search(r"/tags/TS/(TS\d+)/", block)
        m_a = re.search(r'<td class="title">[\s\S]*?<a href="([^"]+)">([\s\S]*?)</a>', block)
        m_d = re.search(r'<td class="release">([^<]+)</td>', block)
        if not (m_ts and m_a and m_d):
            continue
        ts = m_ts.group(1)
        if ts not in FOURGAMER_TS_MAP:
            continue
        hw = FOURGAMER_TS_MAP[ts]
        raw_d = UNICODE_HYPHENS_RE.sub("-", m_d.group(1).strip().replace("/", "-"))
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_d) or raw_d[:7] not in target_months:
            continue
        rel_url = m_a.group(1).strip()
        full_url = rel_url if rel_url.startswith("http") else f"https://www.4gamer.net{rel_url}"
        title = clean_html(m_a.group(2))
        key = (raw_d, hw, full_url)
        if key in seen:
            continue
        seen.add(key)
        rows.append({"date": raw_d, "hw": hw, "title": title, "detail_url": full_url})
    return rows


def parse_4gamer_detail_html(html: str) -> dict:
    """4Gamer ゲーム個別ページから `pub`, `official_url`, `price`, `level_4g` を抽出する。"""
    pub = ""
    m_pub = re.search(
        r"<th>(?:発売元|販売元|パブリッシャー)[^<]*</th>[\s\S]*?<td[^>]*>：</td>\s*<td[^>]*>([\s\S]*?)</td>",
        html,
    )
    if m_pub:
        pubs = [clean_html(x) for x in re.findall(r"<a[^>]*>([\s\S]*?)</a>", m_pub.group(1))]
        pub = next((p for p in pubs if p), "") or clean_html(m_pub.group(1))

    official_url = ""
    m_off = re.search(
        r"<th>公式サイト</th>[\s\S]*?<td[^>]*>：</td>\s*<td[^>]*>([\s\S]*?)</td>",
        html,
    )
    if m_off:
        m_href = re.search(r'href="(https?://[^"]+)"', m_off.group(1))
        if m_href:
            official_url = unescape(m_href.group(1)).strip()

    price = ""
    m_pr = re.search(
        r"<th>価格</th>[\s\S]*?<td[^>]*>：</td>\s*<td[^>]*>([\s\S]*?)</td>",
        html,
    )
    if m_pr:
        price = clean_html(m_pr.group(1))

    level_4g: int | None = None
    if price:
        has_pkg = any(k in price for k in ("パッケージ", "キーカード"))
        has_dl = any(k in price for k in ("ダウンロード", "DL版", "基本プレイ無料", "配信"))
        if has_pkg:
            level_4g = 6
        elif has_dl:
            level_4g = 7

    return {"pub": pub, "official_url": official_url, "price": price, "level_4g": level_4g}


def parse_famitsu_schedule_html(
    html: str, fam_hw: str, target_months: set[str]
) -> list[dict]:
    """ファミ通 `/schedule/<hw>/<ym>` の `__NEXT_DATA__` から確定発売行を抽出する。"""
    hw = FAMITSU_HW_MAP[fam_hw]
    nd = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not nd:
        return []
    data = json.loads(nd.group(1))
    groups = (
        data.get("props", {})
        .get("pageProps", {})
        .get("scheduleTitleGroupsData", {})
        .get("data", [])
    )

    rows: list[dict] = []
    for group in groups:
        for t in group.get("gameTitles", []):
            items = [
                it
                for it in t.get("gameTitleItems", [])
                if it.get("platform") == fam_hw and it.get("releaseDateType") == "Confirmed"
            ]
            by_date: dict[str, list[dict]] = defaultdict(list)
            for it in items:
                rdo = str(it.get("releaseDateOrder") or "")
                if len(rdo) == 8 and rdo.isdigit():
                    d_str = f"{rdo[:4]}-{rdo[4:6]}-{rdo[6:8]}"
                    if d_str[:7] in target_months:
                        by_date[d_str].append(it)
            for d_str, ditems in by_date.items():
                main_it = next((x for x in ditems if x.get("isMain")), ditems[0])
                has_pkg = any(not x.get("isDownload") for x in ditems)
                raw_name = (main_it.get("nameJa") or "").strip()
                clean_name = DL_LABEL_RE.sub("", raw_name).strip()
                rows.append(
                    {
                        "date": d_str,
                        "hw": hw,
                        "title": clean_name,
                        "level_fam": 6 if has_pkg else 7,
                        "group_id": main_it.get("groupId"),
                    }
                )
    return rows


def parse_famitsu_detail_html(html: str) -> tuple[str, str]:
    """ファミ通 `/game/title/<groupId>/page/1` から `(manufacturer, official_url)` を抽出する。"""
    nd = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not nd:
        return "", ""
    data = json.loads(nd.group(1))
    info = data.get("props", {}).get("pageProps", {}).get("gameTitleInformationData") or {}
    pub = (info.get("manufacturer") or "").strip()
    official_url = ""
    for link in info.get("relatedLinks") or []:
        u = (link.get("url") or "").strip()
        if u.startswith("http") and "famitsu.com" not in u and "amazon.co" not in u:
            official_url = u
            if "公式" in (link.get("name") or ""):
                break
    return pub, official_url


def _titles_soft_match(a_title: str, b_title: str) -> bool:
    """括弧・サブタイトル差がある同一タイトル（同日・同機種）を緩やかに照合する。"""
    na = norm_title(a_title)
    nb = norm_title(b_title)
    if not na or not nb:
        return False
    if na == nb:
        return True
    # 英語名・日本語名の語順反転（例: STEP THEATER-ステップシアター vs ステップシアター - STEP THEATER）
    a_parts = {p for p in re.split(r"[\s\-－—:：]+", unicodedata.normalize("NFKC", a_title).lower()) if len(p) >= 3}
    b_parts = {p for p in re.split(r"[\s\-－—:：]+", unicodedata.normalize("NFKC", b_title).lower()) if len(p) >= 3}
    if len(a_parts) >= 2 and a_parts == b_parts:
        return True
    # 片方が他方を接頭一致で含む（例: Until Dawn 2 vs Until Dawn 2 -祟り島の惨劇-）
    shorter, longer = (na, nb) if len(na) <= len(nb) else (nb, na)
    if len(shorter) >= 6 and longer.startswith(shorter) and not shorter.startswith("アーケードアーカイブス"):
        return True
    return False


def merge_sources(
    g4_items: list[dict], fam_items: list[dict]
) -> tuple[list[dict], list[str]]:
    """4Gamer とファミ通の候補を統合する。不一致時は常に 4Gamer を優先する。"""
    merged: dict[tuple[str, str], dict] = {}
    conflicts: list[str] = []

    for r in g4_items:
        title = r["title"].strip()
        if is_excluded_title(title):
            continue
        key = (r["hw"], norm_title(title))
        if key in merged and merged[key]["date"] == r["date"]:
            if r.get("level_4g") == 6:
                merged[key]["level_4g"] = 6
            if not merged[key]["pub"] and r.get("pub"):
                merged[key]["pub"] = r["pub"]
            if not merged[key]["url"] and r.get("official_url"):
                merged[key]["url"] = r["official_url"]
            continue
        merged[key] = {
            "date": r["date"],
            "hw": r["hw"],
            "desc": title,
            "level_4g": r.get("level_4g"),
            "level_fam": None,
            "pub": r.get("pub", ""),
            "url": r.get("official_url", ""),
            "price": r.get("price", ""),
            "group_id": None,
            "sources": ["4G"],
        }

    # (date, hw) ごとの 4Gamer キー索引（サブタイトル差の同日フォールバック照合用）
    by_dh: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for k, m in merged.items():
        by_dh[(m["date"], m["hw"])].append(k)

    for f in fam_items:
        title = f["title"].strip()
        if is_excluded_title(title):
            continue
        nt = norm_title(title)
        key = (f["hw"], nt)
        if key not in merged:
            # 同日・同機種でサブタイトル差や語順反転がないか探索
            for cand_key in by_dh.get((f["date"], f["hw"]), []):
                if _titles_soft_match(merged[cand_key]["desc"], title):
                    key = cand_key
                    break
        if key in merged:
            m = merged[key]
            m["sources"].append("FAM")
            if m["level_fam"] is None or f.get("level_fam") == 6:
                m["level_fam"] = f.get("level_fam")
            if m["date"] != f["date"]:
                conflicts.append(
                    f"{f['hw']} / {m['desc']}: 4Gamer={m['date']} vs Famitsu={f['date']} (4Gamer優先)"
                )
            if (not m["pub"] or not m["url"]) and f.get("group_id") is not None:
                m["group_id"] = f["group_id"]
        else:
            merged[key] = {
                "date": f["date"],
                "hw": f["hw"],
                "desc": title,
                "level_4g": None,
                "level_fam": f.get("level_fam"),
                "pub": f.get("pub", ""),
                "url": f.get("official_url", ""),
                "price": "",
                "group_id": f.get("group_id"),
                "sources": ["FAM"],
            }

    return list(merged.values()), conflicts


def make_initial_note(desc: str) -> str:
    """チャート表示向けの初期短縮ラベルを生成する。"""
    s = DL_LABEL_RE.sub("", desc)
    s = re.sub(r"Nintendo Switch 2 Edition", "NS2E", s)
    s = re.sub(r"for Nintendo Switch 2", "NS2", s)
    s = re.sub(r"for Nintendo Switch", "", s)
    s = re.sub(r"アーケードアーカイブス2\s+", "アケアカ2 ", s)
    s = re.sub(r"アーケードアーカイブス\s+", "アケアカ ", s)
    s = re.sub(r"コンソールアーカイブス\s+", "コンソールAC ", s)
    s = re.sub(r"EGGコンソール\s+", "EGG ", s)
    s = re.sub(r"G-MODEアーカイブス\+\s*", "G-MODE ", s)
    s = re.sub(r"[（(][^）)]{1,20}[）)]", "", s)
    s = re.sub(r"\s+", " ", s).strip()

    for old, new, replace_all in NOTE_REPLACEMENTS:
        if old in s:
            s = new if replace_all else s.replace(old, new)

    if len(s) > 24:
        for sep in (" ～", " 〜", " ：", "：", ": ", " -", " ―"):
            if sep in s:
                cand = s.split(sep)[0].strip()
                if 4 <= len(cand) <= 24:
                    s = cand
                    break
    if len(s) > 26:
        s = s[:25].rstrip() + "…"
    return s.strip()


def make_initial_keywords(desc: str, note: str) -> str:
    """既知辞書と括弧表記から初期検索キーワード（`|` 区切り）を生成する。"""
    kws: list[str] = []
    for needle, vals in KNOWN_KEYWORDS.items():
        if needle in desc:
            kws.extend(vals)
    for m in re.findall(r"[（(]([^）)]{2,30})[）)]", desc):
        val = m.strip()
        if val and val != note:
            kws.append(val)
    seen: set[str] = set()
    out: list[str] = []
    for k in kws:
        k = k.strip()
        if not k or k in seen or k == desc or k == note:
            continue
        seen.add(k)
        out.append(k)
    return "|".join(out)


def assign_initial_level(item: dict) -> int:
    if item.get("level_4g") is not None:
        return int(item["level_4g"])
    if any(p.search(item["desc"]) for p in DL_ONLY_PATTERNS):
        return 7
    if item.get("level_fam") is not None:
        return int(item["level_fam"])
    return 7


def build_initial_rows(merged: list[dict]) -> list[dict]:
    """統合済みレコードを検証前 raw CSV 行リストへ変換し、安定ソートする。"""
    rows: list[dict] = []
    seen_exact: set[tuple[str, str, str]] = set()
    for item in merged:
        desc = re.sub(r"\s+", " ", (item["desc"] or "")).strip()
        hw = (item["hw"] or "").strip()
        d_str = (item["date"] or "").strip()
        if not desc or is_excluded_title(desc):
            continue
        fk = (d_str, hw, norm_title(desc))
        if fk in seen_exact:
            continue
        seen_exact.add(fk)
        level = assign_initial_level(item)
        pub = re.sub(r"\s+", " ", (item.get("pub") or "")).strip()
        url = (item.get("url") or "").strip()
        if not url.startswith("http"):
            url = ""
        note = make_initial_note(desc)
        keywords = make_initial_keywords(desc, note)
        rows.append(
            {
                "date": d_str,
                "hw": hw,
                "note": note,
                "level": str(level),
                "desc": desc,
                "keywords": keywords,
                "pub": pub,
                "URL": url,
            }
        )
    rows.sort(key=lambda r: (r["date"], r["desc"], r["hw"]))
    return rows


def find_review_targets(rows: list[dict]) -> dict:
    """AI レビュー・仕上げ用のコンパクトな対象リストを生成する（ユニーク desc 単位）。"""
    grouped: dict[str, dict] = {}
    for r in rows:
        desc = r["desc"]
        if desc not in grouped:
            grouped[desc] = {
                "desc": desc,
                "date": r["date"],
                "hws": [],
                "level": r["level"],
                "note": r["note"],
                "keywords": r["keywords"],
                "pub": r["pub"],
                "URL": r["URL"],
            }
        if r["hw"] not in grouped[desc]["hws"]:
            grouped[desc]["hws"].append(r["hw"])
        if r["level"] == "6":
            grouped[desc]["level"] = "6"

    polish_candidates: list[dict] = []
    for entry in sorted(grouped.values(), key=lambda x: (x["level"], x["date"], x["desc"])):
        reasons: list[str] = []
        if entry["level"] == "6":
            reasons.append("packaged_level_6")
        if "…" in entry["note"]:
            reasons.append("note_truncated")
        elif len(entry["note"]) > 18:
            reasons.append("note_long")
        if entry["level"] == "6" and not entry["keywords"]:
            reasons.append("keywords_empty")
        if reasons:
            polish_candidates.append({**entry, "reasons": reasons})

    # 同日・同機種での近接重複候補
    near_duplicates: list[dict] = []
    by_dh: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in rows:
        by_dh[(r["date"], r["hw"])].append(r)
    for (d_str, hw), items in sorted(by_dh.items()):
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b = items[i], items[j]
                if a["desc"] == b["desc"]:
                    continue
                na, nb = norm_title(a["desc"]), norm_title(b["desc"])
                if not na or not nb:
                    continue
                # アケアカ同士の別タイトルは除外
                if na.startswith("アーケードアーカイブス") and nb.startswith("アーケードアーカイブス"):
                    continue
                if na in nb or nb in na or (len(na) >= 6 and len(nb) >= 6 and na[:6] == nb[:6]):
                    near_duplicates.append(
                        {
                            "date": d_str,
                            "hw": hw,
                            "a": {"desc": a["desc"], "level": a["level"], "note": a["note"]},
                            "b": {"desc": b["desc"], "level": b["level"], "note": b["note"]},
                        }
                    )

    return {
        "total_rows": len(rows),
        "unique_titles": len(grouped),
        "polish_candidates": polish_candidates,
        "near_duplicates": near_duplicates,
    }


def apply_overrides(rows: list[dict], overrides: dict) -> list[dict]:
    """AI 仕上げ用の overrides JSON を各行へ適用し、重複除去・再ソートして返す。

    キー形式:
      - `"<date>|<hw>|<desc>"`: 単一行に適用
      - `"<desc>"`: 同じ `desc` の全機種行に適用
    値には `note`, `keywords`, `level`, `desc`, `pub`, `URL`, または `"drop": true` を指定できる。
    """
    allowed_fields = {"note", "keywords", "level", "desc", "pub", "URL"}
    updated: list[dict] = []
    seen_exact: set[tuple[str, str, str]] = set()

    for row in rows:
        row_key = f"{row['date']}|{row['hw']}|{row['desc']}"
        patch_title = overrides.get(row["desc"])
        patch_row = overrides.get(row_key)
        merged_patch: dict = {}
        if isinstance(patch_title, dict):
            merged_patch.update(patch_title)
        if isinstance(patch_row, dict):
            merged_patch.update(patch_row)

        if merged_patch.get("drop") is True:
            continue

        new_row = dict(row)
        for field in allowed_fields:
            if field in merged_patch and merged_patch[field] is not None:
                new_row[field] = str(merged_patch[field]).strip()
        for field in CSV_FIELDNAMES:
            new_row[field] = str(new_row.get(field, "")).strip()

        dedup_key = (new_row["date"], new_row["hw"], new_row["desc"])
        if dedup_key in seen_exact:
            continue
        seen_exact.add(dedup_key)
        updated.append(new_row)

    updated.sort(key=lambda r: (r["date"], r["desc"], r["hw"]))
    return updated


def write_raw_csv(rows: list[dict], csv_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_raw_csv(csv_path: Path) -> list[dict]:
    raw_bytes = csv_path.read_bytes()
    text = raw_bytes.removeprefix(b"\xef\xbb\xbf").decode("utf-8")
    import io

    reader = csv.DictReader(io.StringIO(text, newline=""))
    if reader.fieldnames != CSV_FIELDNAMES:
        raise ValueError(f"ヘッダーが一致しません: {reader.fieldnames}")
    return [{k: (row.get(k) or "") for k in CSV_FIELDNAMES} for row in reader]


def validate_raw_csv(csv_path: Path, start_date: date, end_date: date) -> list[dict]:
    """raw CSV のエンコード・改行・スキーマ・値範囲を厳格に検証する。"""
    raw_bytes = csv_path.read_bytes()
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        raise ValueError(f"UTF-8 BOM が含まれています: {csv_path}")
    if b"\r" in raw_bytes:
        raise ValueError(f"CR 改行が含まれています（LF のみ許可）: {csv_path}")

    rows = read_raw_csv(csv_path)
    problems: list[str] = []
    for idx, row in enumerate(rows, start=2):
        try:
            dt = date.fromisoformat(row["date"])
            if not (start_date <= dt <= end_date):
                problems.append(
                    f"行{idx}: 対象期間外の日付です ({row['date']} / 許可: {start_date}..{end_date})"
                )
        except ValueError:
            problems.append(f"行{idx}: 日付が不正です ({row['date']!r})")

        if row["hw"] not in TARGET_HWS:
            problems.append(f"行{idx}: 対象外の hw です ({row['hw']!r})")
        if row["level"] not in {"6", "7"}:
            problems.append(f"行{idx}: level は 6 または 7 が必要です ({row['level']!r})")
        if not row["note"]:
            problems.append(f"行{idx}: note が空です")
        if not row["desc"]:
            problems.append(f"行{idx}: desc が空です")
        for col, val in row.items():
            if val != val.strip():
                problems.append(f"行{idx}: {col} に前後空白があります ({val!r})")

    if problems:
        raise ValueError(
            "raw CSV の検証に失敗しました:\n" + "\n".join(f"  - {p}" for p in problems)
        )
    return rows


def write_gsheets_batch_json(rows: list[dict], batch_path: Path) -> None:
    """`gsheets mutate batch` 用の JSON ファイル（`data` キー必須）を出力する。"""
    ops: list[dict] = [{"op": "clear", "range": "candidates!A2:H"}]
    if rows:
        data = [
            [
                row["date"],
                row["hw"],
                row["note"],
                int(row["level"]),
                row["desc"],
                row["keywords"],
                row["pub"],
                row["URL"],
            ]
            for row in rows
        ]
        ops.append({"op": "write", "range": "candidates!A2", "data": data})
    batch_path.parent.mkdir(parents=True, exist_ok=True)
    batch_path.write_text(json.dumps(ops, ensure_ascii=False, indent=2), encoding="utf-8")


def _fetch_4gamer_all(
    target_months: set[str], workers: int, fetch_details: bool
) -> list[dict]:
    items: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    for section in ("ps", "switch", "xbox"):
        url = f"https://www.4gamer.net/{section}/index.html"
        html = fetch_bytes(url).decode("euc-jp", errors="replace")
        for row in parse_4gamer_calendar_html(html, target_months):
            key = (row["date"], row["hw"], row["detail_url"])
            if key in seen:
                continue
            seen.add(key)
            items.append(row)

    if not items or not fetch_details:
        return items

    def enrich(row: dict) -> dict:
        try:
            detail_html = fetch_bytes(row["detail_url"], timeout=10).decode("utf-8", errors="replace")
            return {**row, **parse_4gamer_detail_html(detail_html)}
        except Exception:
            return {**row, "pub": "", "official_url": "", "price": "", "level_4g": None}

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(enrich, items))


def _fetch_famitsu_all(
    target_months: set[str],
) -> list[dict]:
    items: list[dict] = []
    yms = sorted(m.replace("-", "") for m in target_months)
    for fam_hw in FAMITSU_HW_MAP:
        for ym in yms:
            url = f"https://www.famitsu.com/schedule/{fam_hw}/{ym}"
            html = fetch_bytes(url).decode("utf-8", errors="replace")
            items.extend(parse_famitsu_schedule_html(html, fam_hw, target_months))
    return items


def _enrich_famitsu_details(merged: list[dict], workers: int) -> None:
    missing_gids = sorted(
        {
            m["group_id"]
            for m in merged
            if m.get("group_id") is not None and (not m.get("pub") or not m.get("url"))
        }
    )
    if not missing_gids:
        return

    def fetch_one(gid: int) -> tuple[int, str, str]:
        try:
            html = fetch_bytes(f"https://www.famitsu.com/game/title/{gid}/page/1", timeout=10).decode(
                "utf-8", errors="replace"
            )
            pub, url = parse_famitsu_detail_html(html)
            return gid, pub, url
        except Exception:
            return gid, "", ""

    meta: dict[int, tuple[str, str]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for gid, pub, url in ex.map(fetch_one, missing_gids):
            meta[gid] = (pub, url)

    for m in merged:
        gid = m.get("group_id")
        if gid in meta:
            fpub, furl = meta[gid]
            if not m["pub"] and fpub:
                m["pub"] = fpub
            if not m["url"] and furl:
                m["url"] = furl


def _print_summary(label: str, rows: list[dict], conflicts: list[str] | None = None) -> None:
    by_level = dict(sorted(Counter(r["level"] for r in rows).items()))
    by_hw = dict(sorted(Counter(r["hw"] for r in rows).items()))
    by_month = dict(sorted(Counter(r["date"][:7] for r in rows).items()))
    print(f"{label}: {len(rows)} rows")
    print(f"  by_month: {by_month}")
    print(f"  by_level: {by_level}")
    print(f"  by_hw: {by_hw}")
    if conflicts:
        print(f"  conflicts (4Gamer prioritized): {len(conflicts)}")
        for c in conflicts:
            print(f"    - {c}")


def cmd_collect(args: argparse.Namespace) -> int:
    ref_date = date.fromisoformat(args.date) if args.date else date.today()
    start_date, end_date, target_months = get_target_months(ref_date)
    output_path = (
        Path(args.output)
        if args.output
        else RAW_DIR / f"{ref_date.strftime('%Y%m%d')}.csv"
    )

    g4_items = _fetch_4gamer_all(
        target_months, workers=args.workers, fetch_details=not args.no_details
    )
    if not g4_items:
        raise RuntimeError(
            "4Gamer から対象月の発売予定を取得できませんでした（HTML構造変更または通信エラーの可能性）"
        )

    fam_items = _fetch_famitsu_all(target_months)
    if not fam_items:
        raise RuntimeError(
            "ファミ通から対象月の発売予定を取得できませんでした（__NEXT_DATA__ 構造変更または通信エラーの可能性）"
        )

    merged, conflicts = merge_sources(g4_items, fam_items)
    if not args.no_details:
        _enrich_famitsu_details(merged, workers=args.workers)

    rows = build_initial_rows(merged)
    write_raw_csv(rows, output_path)
    validated = validate_raw_csv(output_path, start_date, end_date)

    _print_summary(f"Collected & verified {output_path}", validated, conflicts)
    if args.review_json:
        review = find_review_targets(validated)
        review["conflicts"] = conflicts
        review["target_window"] = {"start": str(start_date), "end": str(end_date)}
        review_path = Path(args.review_json)
        review_path.parent.mkdir(parents=True, exist_ok=True)
        review_path.write_text(
            json.dumps(review, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(
            f"  review_json: {review_path} "
            f"(polish_candidates={len(review['polish_candidates'])}, "
            f"near_duplicates={len(review['near_duplicates'])})"
        )
    return 0


def cmd_finalize(args: argparse.Namespace) -> int:
    csv_path = Path(args.csv)
    ref_date = (
        date.fromisoformat(args.date)
        if args.date
        else infer_ref_date_from_csv(csv_path)
    )
    start_date, end_date, _ = get_target_months(ref_date)

    rows = read_raw_csv(csv_path)
    if args.overrides:
        overrides = json.loads(Path(args.overrides).read_text(encoding="utf-8"))
        rows = apply_overrides(rows, overrides)
        write_raw_csv(rows, csv_path)

    validated = validate_raw_csv(csv_path, start_date, end_date)
    _print_summary(f"Finalized & verified {csv_path}", validated)

    if args.batch_out:
        batch_path = Path(args.batch_out)
        write_gsheets_batch_json(validated, batch_path)
        print(f"  batch_json: {batch_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_collect = sub.add_parser(
        "collect", help="4Gamer / ファミ通から収集し raw CSV とレビュー JSON を生成する"
    )
    p_collect.add_argument("--date", default=None, help="基準日 YYYY-MM-DD（既定: 今日）")
    p_collect.add_argument(
        "--output", default=None, help="出力 CSV パス（既定: database/annotation/raw/YYYYMMDD.csv）"
    )
    p_collect.add_argument(
        "--review-json", default=None, help="AI 仕上げ用レビュー JSON の出力先"
    )
    p_collect.add_argument(
        "--workers", type=int, default=8, help="詳細ページ取得の並列数（既定: 8）"
    )
    p_collect.add_argument(
        "--no-details", action="store_true", help="個別ページの pub / URL / 価格取得を省略"
    )
    p_collect.set_defaults(func=cmd_collect)

    p_finalize = sub.add_parser(
        "finalize", help="overrides JSON を適用して検証し gsheets バッチ JSON を生成する"
    )
    p_finalize.add_argument("--csv", required=True, help="対象の raw CSV パス")
    p_finalize.add_argument(
        "--date", default=None, help="基準日 YYYY-MM-DD（未指定時はファイル名または今日）"
    )
    p_finalize.add_argument("--overrides", default=None, help="AI 補完 overrides JSON パス")
    p_finalize.add_argument(
        "--batch-out", default=None, help="gsheets mutate batch 用 JSON 出力先"
    )
    p_finalize.set_defaults(func=cmd_finalize)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
