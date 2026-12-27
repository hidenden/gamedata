#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
from datetime import datetime
import html
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

from bs4 import BeautifulSoup

REPORT_DIR = Path(__file__).resolve().parent
if str(REPORT_DIR) not in sys.path:
    sys.path.insert(0, str(REPORT_DIR))

from report_charts import save_sns_card_png
from report_config import format_description, get_config

NOTEBOOK = REPORT_DIR / "weekly_report.py"
HTMLFILE = REPORT_DIR / "marimo_out.html"
PUBLIC_DIR = REPORT_DIR.parent.parent / "public"
INDEX_HTML = PUBLIC_DIR / "index.html"
POST_MEMO = REPORT_DIR / "post_memo.txt"
SITEURL = "https://gamehardrecord.netlify.app"

X_WEIGHTED_LIMIT = 280
X_URL_WEIGHT = 23
URL_PATTERN = re.compile(r"https?://\S+")
POST_MEMO_SEPARATOR = "==========================================="


def marimo_export_html(input_path: Path, output_path: Path) -> None:
    cmd = [
        "uv",
        "run",
        "marimo",
        "export",
        "html",
        "--no-include-code",
        "--no-sandbox",
        str(input_path),
        "-o",
        str(output_path),
        "--",
        "--publish",
        "1",
    ]
    result = subprocess.run(cmd, cwd=REPORT_DIR, capture_output=True, text=True)
    if result.returncode != 0:
        output_path.unlink(missing_ok=True)
        raise RuntimeError(f"Marimo export failed: {result.stderr}")


def load_soup(input_path: Path) -> BeautifulSoup:
    with input_path.open("r", encoding="utf-8") as f:
        soup = BeautifulSoup(f, "html.parser")
    input_path.unlink()
    return soup


def set_page_title(soup: BeautifulSoup, config: dict[str, Any]) -> BeautifulSoup:
    head = soup.find("head")
    if not head:
        raise RuntimeError("Error: <head> not found")

    report_date: datetime = config["date"]
    title_text = f"ゲームハード週販レポート ({report_date:%Y.%m.%d})"

    if head.title is not None:
        head.title.string = title_text
    else:
        title_tag = soup.new_tag("title")
        title_tag.string = title_text
        head.append(title_tag)
        head.append(soup.new_string("\n"))

    return soup


def set_html_lang(soup: BeautifulSoup) -> BeautifulSoup:
    html_tag = soup.find("html")
    if not html_tag:
        raise RuntimeError("Error: <html> not found")

    html_tag["lang"] = "ja"
    return soup


def insert_og_tags(soup: BeautifulSoup, config: dict[str, Any]) -> BeautifulSoup:
    head = soup.find("head")
    if not head:
        raise RuntimeError("Error: <head> not found")

    # 既存の og / twitter タグを削除（重複防止）
    for tag in head.find_all(
        "meta", attrs={"property": lambda x: x and x.startswith(("og:", "article:"))}
    ):
        tag.decompose()
    for tag in head.find_all(
        "meta", attrs={"name": lambda x: x and x.startswith("twitter:")}
    ):
        tag.decompose()

    report_date: datetime = config["date"]
    yymmdd = report_date.strftime("%Y%m%d")
    description: str = config["description"]

    meta_tags = [
        ("property", "og:title", f"ゲームハード週販レポート({yymmdd})"),
        ("property", "og:description", description),
        (
            "property",
            "og:image",
            f"{SITEURL}/{report_date.year}/weekly_report_{yymmdd}.png",
        ),
        (
            "property",
            "og:url",
            f"{SITEURL}/{report_date.year}/weekly_report_{yymmdd}.html",
        ),
        ("property", "og:type", "website"),
        ("property", "og:site_name", "国内ゲームハード週販レポート"),
        ("name", "twitter:card", "summary_large_image"),
        ("name", "twitter:title", f"ゲームハード週販レポート({yymmdd})"),
        ("name", "twitter:description", description),
        (
            "name",
            "twitter:image",
            f"{SITEURL}/{report_date.year}/weekly_report_{yymmdd}.png",
        ),
    ]

    for attr_type, key, content in meta_tags:
        meta = soup.new_tag("meta")
        meta[attr_type] = key
        meta["content"] = content
        head.append(meta)
        head.append(soup.new_string("\n"))

    return soup


def insert_css_link(soup: BeautifulSoup) -> BeautifulSoup:
    head = soup.find("head")
    if not head:
        raise RuntimeError("Error: <head> not found")
    for url in ["../custom.css"]:
        link = soup.new_tag("link")
        link["rel"] = "stylesheet"
        link["href"] = url
        head.append(link)
        head.append(soup.new_string("\n"))

    return soup


def remove_favicon_link(soup: BeautifulSoup) -> BeautifulSoup:
    head = soup.find("head")
    if not head:
        raise RuntimeError("Error: <head> not found")

    for tag in head.find_all("link"):
        href = tag.get("href", "")
        if isinstance(href, str) and "favicon.ico" in href:
            tag.decompose()

    return soup


def save_soup(soup: BeautifulSoup, config: dict[str, Any], public_dir: Path = PUBLIC_DIR) -> Path:
    report_date: datetime = config["date"]
    subdir = public_dir / str(report_date.year)
    subdir.mkdir(parents=True, exist_ok=True)
    report_path = subdir / f"weekly_report_{report_date:%Y%m%d}.html"
    report_path.write_text(str(soup), encoding="utf-8")
    return report_path


def _collapse_year_section(section_html: str) -> str:
    """既存の year-section HTML を折りたたみ状態（aria-expanded="false" + hidden）にする。"""
    collapsed = re.sub(
        r'aria-expanded="true"',
        'aria-expanded="false"',
        section_html,
    )
    collapsed = re.sub(
        r'(<ul\s+id="year-\d{4}"(?![^>]*\bhidden\b)[^>]*)(>)',
        r"\1 hidden\2",
        collapsed,
    )
    return collapsed


def _insert_li_sorted(ul_body: str, new_li: str, yyyymmdd: str) -> str:
    """<ul> 内の既存 <li> と日付（YYYYMMDD）を比較して昇順位置へ挿入する。"""
    li_pattern = re.compile(
        r'^[ \t]*<li><a href="\d{4}/weekly_report_(\d{8})\.html">.*?</a></li>[ \t]*\n?',
        re.MULTILINE,
    )
    for match in li_pattern.finditer(ul_body):
        if match.group(1) > yyyymmdd:
            return ul_body[: match.start()] + f"{new_li}\n" + ul_body[match.start() :]
    if ul_body and not ul_body.endswith("\n"):
        ul_body += "\n"
    return f"{ul_body}{new_li}\n"


def update_index_html(
    report_date: datetime,
    caption: str,
    index_path: Path = INDEX_HTML,
) -> bool:
    """public/index.html の該当年のリストへレポートリンクを冪等に追加・更新する。

    新しい最新年が追加される場合は既存年セクションを自動で折りたたみ、
    年セクションは年降順・各年内のリンクは日付昇順を維持する。

    Returns:
        内容が変更された場合は True、差分がなければ False。
    """
    year = report_date.year
    yyyymmdd = f"{report_date:%Y%m%d}"
    href = f"{year}/weekly_report_{yyyymmdd}.html"
    label = f"{report_date:%Y.%m.%d} {caption.strip()}" if caption.strip() else f"{report_date:%Y.%m.%d}"
    escaped_label = html.escape(label)
    new_li = f'                <li><a href="{href}">{escaped_label}</a></li>'

    original = index_path.read_text(encoding="utf-8")

    # 既存エントリがあればその行だけ置換する
    existing_pattern = re.compile(
        rf'^[ \t]*<li><a href="{re.escape(href)}">.*?</a></li>[ \t]*$',
        re.MULTILINE,
    )
    if existing_pattern.search(original):
        updated = existing_pattern.sub(new_li, original, count=1)
    else:
        # 該当年の <ul id="year-YYYY" ...> ... </ul> 内へ日付昇順で挿入する
        year_ul_pattern = re.compile(
            rf'(<ul id="year-{year}"[^>]*>\n?)(.*?)([ \t]*</ul>)',
            re.DOTALL,
        )
        match = year_ul_pattern.search(original)
        if match:
            updated_body = _insert_li_sorted(match.group(2), new_li, yyyymmdd)
            replacement = f"{match.group(1)}{updated_body}{match.group(3)}"
            updated = original[: match.start()] + replacement + original[match.end() :]
        else:
            # 既存の year-section 一覧を取得し、年降順の正しい位置へ新セクションを挿入する
            section_pattern = re.compile(
                r'([ \t]*<section class="year-section">.*?id="year-(\d{4})".*?</section>)',
                re.DOTALL,
            )
            sections = list(section_pattern.finditer(original))
            if not sections:
                raise RuntimeError(f"Could not find year-section in {index_path}")

            existing_years = [int(m.group(2)) for m in sections]
            is_newest = year > max(existing_years)
            expanded_attr = "true" if is_newest else "false"
            hidden_attr = "" if is_newest else " hidden"

            new_section = (
                '        <section class="year-section">\n'
                "            <h2>\n"
                f'                <button class="year-toggle" type="button" aria-expanded="{expanded_attr}" aria-controls="year-{year}">{year}</button>\n'
                "            </h2>\n"
                f'            <ul id="year-{year}" class="report-list"{hidden_attr}>\n'
                f"{new_li}\n"
                "            </ul>\n"
                "        </section>"
            )

            base_html = original
            if is_newest:
                # 新しい最新年を追加するときは既存年セクションを折りたたむ
                base_html = section_pattern.sub(
                    lambda m: _collapse_year_section(m.group(1)),
                    base_html,
                )
                sections = list(section_pattern.finditer(base_html))

            insert_before = next(
                (m for m in sections if int(m.group(2)) < year),
                None,
            )
            if insert_before is not None:
                updated = (
                    base_html[: insert_before.start()]
                    + f"{new_section}\n\n"
                    + base_html[insert_before.start() :]
                )
            else:
                last_section = sections[-1]
                updated = (
                    base_html[: last_section.end()]
                    + f"\n\n{new_section}"
                    + base_html[last_section.end() :]
                )

    if updated == original:
        return False

    index_path.write_text(updated, encoding="utf-8")
    return True


def calc_x_weighted_length(text: str) -> int:
    """X（Twitter）の加重文字数を概算する（ASCII=1, 全角等=2, URL=一律23）。"""
    weight = 0
    pos = 0
    for match in URL_PATTERN.finditer(text):
        segment = text[pos : match.start()]
        weight += _segment_weight(segment)
        weight += X_URL_WEIGHT
        pos = match.end()
    weight += _segment_weight(text[pos:])
    return weight


def _segment_weight(segment: str) -> int:
    total = 0
    for ch in segment:
        code = ord(ch)
        if code <= 0x00FF:
            total += 1
        else:
            total += 2
    return total


def format_x_post_block(
    report_date: datetime,
    body: str,
    site_url: str = SITEURL,
) -> str:
    """post_memo.txt 用の1回分の投稿ブロックを組み立てる。"""
    header = f"ゲームハード週販レポート {report_date:%Y.%m.%d}集計版"
    report_url = f"{site_url}/{report_date.year}/weekly_report_{report_date:%Y%m%d}.html"
    cleaned_body = body.strip()
    if cleaned_body:
        return f"{header}\n\n{cleaned_body}\n\n{report_url}"
    return f"{header}\n\n{report_url}"


def upsert_post_memo(
    report_date: datetime,
    body: str,
    post_memo_path: Path = POST_MEMO,
    site_url: str = SITEURL,
) -> tuple[str, int, bool]:
    """post_memo.txt 先頭に投稿原稿を冪等に反映し、(投稿テキスト, 加重文字数, 変更有無) を返す。"""
    block = format_x_post_block(report_date, body, site_url=site_url)
    weighted_len = calc_x_weighted_length(block)
    header = f"ゲームハード週販レポート {report_date:%Y.%m.%d}集計版"

    if post_memo_path.exists():
        original = post_memo_path.read_text(encoding="utf-8")
    else:
        original = ""

    sep_line = f"\n\n{POST_MEMO_SEPARATOR}\n"
    if original.startswith(header):
        sep_idx = original.find(POST_MEMO_SEPARATOR)
        if sep_idx != -1:
            rest = original[sep_idx + len(POST_MEMO_SEPARATOR) :]
            updated = f"{block}\n\n{POST_MEMO_SEPARATOR}{rest}"
        else:
            updated = f"{block}\n"
    elif original.strip():
        updated = f"{block}{sep_line}{original}"
    else:
        updated = f"{block}\n"

    changed = updated != original
    if changed:
        post_memo_path.write_text(updated, encoding="utf-8")

    return block, weighted_len, changed


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export weekly_report.py to HTML/PNG and update index.html & post_memo.txt."
    )
    parser.add_argument(
        "--caption",
        help="Override caption from release_meta.toml.",
    )
    parser.add_argument(
        "--skip-html",
        action="store_true",
        help="Skip exporting HTML.",
    )
    parser.add_argument(
        "--skip-png",
        action="store_true",
        help="Skip generating SNS card PNG.",
    )
    parser.add_argument(
        "--skip-index",
        action="store_true",
        help="Skip updating public/index.html.",
    )
    parser.add_argument(
        "--skip-post-memo",
        action="store_true",
        help="Skip updating notebook/report/post_memo.txt.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    os.chdir(REPORT_DIR)

    config = get_config()
    if args.caption is not None:
        config["caption"] = args.caption.strip()
        config["description"] = format_description(config["date"], config["caption"])

    report_date: datetime = config["date"]
    caption: str = config["caption"]
    print(f"Publishing weekly report for {report_date:%Y-%m-%d} (caption: {caption!r})")

    if not args.skip_png:
        png_path = PUBLIC_DIR / str(report_date.year) / f"weekly_report_{report_date:%Y%m%d}.png"
        save_sns_card_png(report_date, png_path)
        print(f"SNS card PNG generated: {png_path}")

    if not args.skip_html:
        marimo_export_html(NOTEBOOK, HTMLFILE)
        soup = load_soup(HTMLFILE)
        soup = set_page_title(soup, config)
        soup = set_html_lang(soup)
        soup = insert_og_tags(soup, config)
        soup = insert_css_link(soup)
        soup = remove_favicon_link(soup)
        html_path = save_soup(soup, config)
        print(f"Report HTML published:  {html_path}")

    if not args.skip_index:
        changed = update_index_html(report_date, caption)
        status = "updated" if changed else "unchanged"
        print(f"Index HTML ({status}):   {INDEX_HTML}")

    if not args.skip_post_memo:
        _, weighted_len, changed = upsert_post_memo(report_date, config["x_post"])
        status = "updated" if changed else "unchanged"
        print(f"Post memo ({status}):    {POST_MEMO}")
        print(f"X post weighted length: {weighted_len} / {X_WEIGHTED_LIMIT}")
        if weighted_len > X_WEIGHTED_LIMIT:
            over = weighted_len - X_WEIGHTED_LIMIT
            print(
                f"WARNING: X post exceeds the {X_WEIGHTED_LIMIT} weighted character limit by {over}!",
                file=sys.stderr,
            )


if __name__ == "__main__":
    try:
        main()
        sys.exit(0)
    except Exception as e:
        print(f"Error during main execution: {e}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        sys.exit(1)
