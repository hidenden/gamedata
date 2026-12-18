#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ファミ通「ソフト＆ハード週間販売数」の最新記事 URL を探索して標準出力へ返すスクリプト。"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
from typing import Callable
import unicodedata
from urllib.parse import urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup
import requests

_UPDATE_DIR = Path(__file__).resolve().parent
if str(_UPDATE_DIR) not in sys.path:
    sys.path.insert(0, str(_UPDATE_DIR))

import famitsu  # noqa: E402

BASE_URL = "https://www.famitsu.com"
NEW_ARTICLE_URL_TEMPLATE = "https://www.famitsu.com/category/new-article/page/{page}"
ARTICLE_URL_PREFIX = "https://www.famitsu.com/article/"
TARGET_KEYWORD = "ソフト&ハード週間販売数"
DEFAULT_DB_PATH = "/Users/hide/Documents/sqlite3/gamehard.db"
DEFAULT_USER_AGENT = "Mozilla/5.0 (compatible; gamedata-famitsu-search/1.0)"
DEFAULT_TIMEOUT: tuple[float, float] = (10.0, 20.0)
PAGE_FETCH_DELAY_SECONDS = 1.0
WAIT_POLL_SECONDS = 30.0
MAX_CONSECUTIVE_EMPTY_LISTS = 2

JST = timezone(timedelta(hours=9))

EXIT_FOUND = 0
EXIT_NOT_FOUND = 1
EXIT_ERROR = 2
EXIT_INTERRUPTED = 130


class FatalFetchError(RuntimeError):
    """継続不能な HTTP 取得・構造異常エラー。"""


class TransientFetchError(RuntimeError):
    """リトライ可能な一時的ネットワーク・HTTP エラー。"""


@dataclass(frozen=True)
class ArticleValidationResult:
    """候補記事の HTML 検証結果。"""

    url: str
    is_valid: bool
    start_date: date | None = None
    end_date: date | None = None
    published_date: date | None = None
    sales_count: int = 0
    reason: str = ""


def now_jst() -> datetime:
    """現在時刻を JST (UTC+09:00) で返す。"""
    return datetime.now(JST)


def normalize_text(text: str) -> str:
    """表記ゆれ吸収のため Unicode NFKC 正規化を行う。"""
    return unicodedata.normalize("NFKC", text)


def parse_start_time(value: str) -> tuple[int, int]:
    """HH:MM 形式の時刻文字列を (hour, minute) に変換する。"""
    match = re.fullmatch(r"(\d{1,2}):(\d{2})", value.strip())
    if not match:
        raise ValueError(f"Invalid start time format (expected HH:MM): {value!r}")
    hour, minute = int(match.group(1)), int(match.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Start time out of range (expected 00:00..23:59): {value!r}")
    return hour, minute


def parse_since_date(value: str) -> date:
    """YYYY-MM-DD 形式の日付文字列を date に変換する。"""
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(f"Invalid date format (expected YYYY-MM-DD): {value!r}") from exc


def normalize_article_url(href: str, base_url: str = BASE_URL) -> str | None:
    """記事リンクを正規化された絶対 URL に変換する。記事 URL 以外は None。"""
    if not href:
        return None
    absolute = urljoin(base_url, href.strip())
    parts = urlsplit(absolute)
    normalized = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
    if not normalized.startswith(ARTICLE_URL_PREFIX):
        return None
    return normalized


def extract_candidate_urls(
    html: bytes | str,
    base_url: str = BASE_URL,
) -> tuple[list[str], int]:
    """新着一覧 HTML から対象キーワードを含む候補記事 URL リストと全記事リンク数を抽出する。"""
    soup = BeautifulSoup(html, "html.parser")
    candidates: list[str] = []
    seen_candidates: set[str] = set()
    total_article_links = 0

    for anchor in soup.find_all("a", href=True):
        url = normalize_article_url(str(anchor["href"]), base_url=base_url)
        if url is None:
            continue
        total_article_links += 1

        text = normalize_text(anchor.get_text(" ", strip=True))
        if TARGET_KEYWORD in text and url not in seen_candidates:
            seen_candidates.add(url)
            candidates.append(url)

    return candidates, total_article_links


def _parse_datetime_to_jst_date(raw: str) -> date | None:
    """ISO 8601 やファミ通の日時文字列から JST 基準の date を抽出する。"""
    text = raw.strip()
    if not text:
        return None

    iso_candidate = text[:-1] + "+00:00" if text.endswith("Z") else text
    try:
        dt = datetime.fromisoformat(iso_candidate)
        if dt.tzinfo is not None:
            dt = dt.astimezone(JST)
        return dt.date()
    except ValueError:
        pass

    for pattern in (
        r"(\d{4})[./-](\d{1,2})[./-](\d{1,2})",
        r"(\d{4})年(\d{1,2})月(\d{1,2})日",
    ):
        match = re.search(pattern, text)
        if match:
            try:
                return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
            except ValueError:
                continue
    return None


def _find_date_published_in_json_ld(data: object) -> str | None:
    """JSON-LD オブジェクトから datePublished を再帰的に探索する。"""
    if isinstance(data, dict):
        value = data.get("datePublished")
        if isinstance(value, str) and value.strip():
            return value
        graph = data.get("@graph")
        if graph is not None:
            found = _find_date_published_in_json_ld(graph)
            if found:
                return found
    elif isinstance(data, list):
        for item in data:
            found = _find_date_published_in_json_ld(item)
            if found:
                return found
    return None


def extract_published_date(soup: BeautifulSoup) -> date | None:
    """記事 HTML から公開日（JST）を抽出する。"""
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text()
        if not raw or not raw.strip():
            continue
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            continue
        published = _find_date_published_in_json_ld(payload)
        if published:
            parsed = _parse_datetime_to_jst_date(published)
            if parsed is not None:
                return parsed

    meta = soup.find("meta", attrs={"property": "article:published_time"})
    if meta and meta.get("content"):
        parsed = _parse_datetime_to_jst_date(str(meta["content"]))
        if parsed is not None:
            return parsed

    for time_tag in soup.find_all("time"):
        for candidate in (time_tag.get("datetime"), time_tag.get_text(" ", strip=True)):
            if not candidate:
                continue
            parsed = _parse_datetime_to_jst_date(str(candidate))
            if parsed is not None:
                return parsed

    return None


def validate_article_html(url: str, html: bytes | str) -> ArticleValidationResult:
    """候補記事 HTML が famitsu.py で処理可能な週販記事であるか検証する。"""
    soup = BeautifulSoup(html, "html.parser")
    published_date = extract_published_date(soup)

    items = soup.find_all("span", attrs={"class": "article_detail_itemization_string"})
    annotations = soup.find_all("span", attrs={"class": "article_detail_annotation"})

    raw_hard_sales = [item.get_text(strip=True) for item in items]
    raw_report_dates = [
        annotation.get_text(strip=True)
        for annotation in annotations
        if "集計期間" in annotation.get_text()
    ]

    if not raw_hard_sales:
        return ArticleValidationResult(
            url=url,
            is_valid=False,
            published_date=published_date,
            reason="hardware sales entries not found",
        )

    if not raw_report_dates:
        return ArticleValidationResult(
            url=url,
            is_valid=False,
            published_date=published_date,
            reason="reporting period annotation not found",
        )

    try:
        start_dt, end_dt = famitsu.extract_date_range(raw_report_dates)
    except Exception as exc:
        return ArticleValidationResult(
            url=url,
            is_valid=False,
            published_date=published_date,
            reason=f"failed to parse reporting period: {exc}",
        )

    try:
        parsed_sales = famitsu.parse_hard_sales_lines(raw_hard_sales)
    except Exception as exc:
        return ArticleValidationResult(
            url=url,
            is_valid=False,
            start_date=start_dt.date(),
            end_date=end_dt.date(),
            published_date=published_date,
            reason=f"failed to parse hardware sales lines: {exc}",
        )

    if not parsed_sales:
        return ArticleValidationResult(
            url=url,
            is_valid=False,
            start_date=start_dt.date(),
            end_date=end_dt.date(),
            published_date=published_date,
            reason="parsed hardware sales list is empty",
        )

    return ArticleValidationResult(
        url=url,
        is_valid=True,
        start_date=start_dt.date(),
        end_date=end_dt.date(),
        published_date=published_date,
        sales_count=len(parsed_sales),
        reason="valid",
    )


def get_latest_db_report_date(db_path: str | Path | None = None) -> date | None:
    """gamehard_weekly テーブルの最新 report_date を取得する。参照不可時は None。"""
    resolved = Path(db_path) if db_path is not None else Path(os.environ.get("GAMEHARD_DB") or DEFAULT_DB_PATH)
    if not resolved.is_file():
        return None

    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(f"file:{resolved}?mode=ro", uri=True)
        cursor = conn.cursor()
        cursor.execute("SELECT MAX(report_date) FROM gamehard_weekly")
        row = cursor.fetchone()
    except sqlite3.Error:
        return None
    finally:
        if conn is not None:
            conn.close()

    if not row or not row[0]:
        return None
    return _parse_datetime_to_jst_date(str(row[0]))


def is_target_article(
    result: ArticleValidationResult,
    *,
    latest_db_date: date | None,
    since_date: date | None,
    search_start_date: date,
) -> tuple[bool, str]:
    """検証済み記事が今回の探索対象（未取得・新規）であるか判定する。"""
    if not result.is_valid or result.end_date is None:
        return False, result.reason or "invalid article"

    if latest_db_date is not None and result.end_date <= latest_db_date:
        return (
            False,
            f"report_date {result.end_date.isoformat()} is not newer than DB latest {latest_db_date.isoformat()}",
        )

    if since_date is not None and result.end_date < since_date:
        return (
            False,
            f"report_date {result.end_date.isoformat()} is earlier than --since {since_date.isoformat()}",
        )

    if latest_db_date is None and since_date is None:
        if result.published_date is None:
            return False, "published date not found (required when DB and --since are unavailable)"
        if result.published_date < search_start_date:
            return (
                False,
                f"published_date {result.published_date.isoformat()} is earlier than {search_start_date.isoformat()}",
            )

    return True, f"matched (report_date={result.end_date.isoformat()}, sales={result.sales_count})"


def wait_until_start_time(
    hour: int,
    minute: int,
    *,
    now_fn: Callable[[], datetime] = now_jst,
    sleep_fn: Callable[[float], None] = time.sleep,
    log_fn: Callable[[str], None] | None = None,
    poll_seconds: float = WAIT_POLL_SECONDS,
) -> None:
    """当日の指定時刻になるまで短い間隔で実時刻を確認しながら待機する。"""
    current = now_fn()
    target = current.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if current >= target:
        return

    if log_fn is not None:
        log_fn(
            f"Waiting until {target.strftime('%Y-%m-%d %H:%M:%S')} "
            f"(current: {current.strftime('%Y-%m-%d %H:%M:%S')})..."
        )

    while True:
        current = now_fn()
        remaining = (target - current).total_seconds()
        if remaining <= 0:
            return
        sleep_fn(min(poll_seconds, remaining))


def build_http_session(user_agent: str = DEFAULT_USER_AGENT) -> requests.Session:
    """キャッシュ無効化ヘッダと User-Agent を設定した requests.Session を返す。"""
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": user_agent,
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
        }
    )
    return session


def fetch_page(
    session: requests.Session,
    url: str,
    *,
    timeout: tuple[float, float] = DEFAULT_TIMEOUT,
) -> bytes:
    """指定 URL の HTML バイト列を取得する。"""
    try:
        response = session.get(url, timeout=timeout)
    except requests.RequestException as exc:
        raise TransientFetchError(f"Network error fetching {url}: {exc}") from exc

    status = response.status_code
    if status in (403, 429):
        raise FatalFetchError(f"Access blocked (HTTP {status}) for {url}")
    if status == 408 or status >= 500:
        raise TransientFetchError(f"Temporary server error (HTTP {status}) for {url}")
    if status >= 400:
        raise FatalFetchError(f"Unexpected HTTP status {status} for {url}")

    return response.content


def search_famitsu_url(
    *,
    max_attempts: int = 10,
    interval_seconds: float = 180.0,
    max_pages: int = 2,
    latest_db_date: date | None = None,
    since_date: date | None = None,
    search_start_date: date | None = None,
    fetch_fn: Callable[[str], bytes] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    page_delay_seconds: float = PAGE_FETCH_DELAY_SECONDS,
    log_fn: Callable[[str], None] | None = None,
    verbose: bool = False,
) -> tuple[int, str | None, str]:
    """ファミ通新着一覧をポーリングし、条件を満たす週販記事 URL を探索する。"""
    if search_start_date is None:
        search_start_date = now_jst().date()

    session: requests.Session | None = None
    if fetch_fn is None:
        session = build_http_session()
        fetch_fn = lambda url: fetch_page(session, url)  # noqa: E731

    def _log(message: str, *, always: bool = False) -> None:
        if log_fn is not None and (always or verbose):
            log_fn(message)

    consecutive_empty_lists = 0

    try:
        for attempt in range(1, max_attempts + 1):
            _log(f"Attempt {attempt}/{max_attempts}: checking new-article pages (1..{max_pages})")
            seen_in_attempt: set[str] = set()

            for page in range(1, max_pages + 1):
                if page > 1 and page_delay_seconds > 0:
                    sleep_fn(page_delay_seconds)

                list_url = NEW_ARTICLE_URL_TEMPLATE.format(page=page)
                try:
                    html = fetch_fn(list_url)
                except FatalFetchError as exc:
                    return EXIT_ERROR, None, str(exc)
                except TransientFetchError as exc:
                    _log(f"Warning: {exc}", always=True)
                    break

                candidates, total_links = extract_candidate_urls(html)
                _log(f"  page {page}: {total_links} article links, {len(candidates)} candidate(s)")

                if page == 1:
                    if total_links == 0:
                        consecutive_empty_lists += 1
                        _log(
                            f"Warning: no article links extracted from page 1 "
                            f"({consecutive_empty_lists}/{MAX_CONSECUTIVE_EMPTY_LISTS})",
                            always=True,
                        )
                        if consecutive_empty_lists >= MAX_CONSECUTIVE_EMPTY_LISTS:
                            return (
                                EXIT_ERROR,
                                None,
                                "No article links extracted from Famitsu new-article page 1 repeatedly; "
                                "HTML structure may have changed.",
                            )
                    else:
                        consecutive_empty_lists = 0

                for candidate_url in candidates:
                    if candidate_url in seen_in_attempt:
                        continue
                    seen_in_attempt.add(candidate_url)

                    _log(f"  checking candidate: {candidate_url}")
                    try:
                        article_html = fetch_fn(candidate_url)
                    except FatalFetchError as exc:
                        return EXIT_ERROR, None, str(exc)
                    except TransientFetchError as exc:
                        _log(f"Warning: {exc}", always=True)
                        continue

                    validation = validate_article_html(candidate_url, article_html)
                    matched, reason = is_target_article(
                        validation,
                        latest_db_date=latest_db_date,
                        since_date=since_date,
                        search_start_date=search_start_date,
                    )
                    _log(f"    -> {reason}")
                    if matched:
                        return EXIT_FOUND, candidate_url, reason

            if attempt < max_attempts:
                _log(
                    f"Attempt {attempt}/{max_attempts}: target article not found yet; "
                    f"retrying in {int(interval_seconds)}s..."
                )
                sleep_fn(interval_seconds)

        return (
            EXIT_NOT_FOUND,
            None,
            f"Target Famitsu weekly sales article was not found after {max_attempts} attempt(s).",
        )
    finally:
        if session is not None:
            session.close()


def build_parser() -> argparse.ArgumentParser:
    """CLI 引数パーサーを構築する。"""
    parser = argparse.ArgumentParser(
        description="Search Famitsu new articles for the latest weekly hardware sales report URL."
    )
    parser.add_argument(
        "-t",
        "--start-time",
        default="22:00",
        metavar="HH:MM",
        help="Start searching at this local/JST time if earlier (default: 22:00).",
    )
    parser.add_argument(
        "--now",
        action="store_true",
        help="Start searching immediately without waiting for --start-time.",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=180.0,
        metavar="SECONDS",
        help="Retry interval in seconds (default: 180).",
    )
    parser.add_argument(
        "--max-attempts",
        type=int,
        default=10,
        metavar="N",
        help="Maximum number of search attempts including the first try (default: 10).",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=2,
        metavar="N",
        help="Maximum number of new-article pages to scan per attempt (default: 2).",
    )
    parser.add_argument(
        "--since",
        default=None,
        metavar="YYYY-MM-DD",
        help="Accept only articles whose reporting end date is on or after YYYY-MM-DD.",
    )
    parser.add_argument(
        "--no-db-check",
        action="store_true",
        help="Do not compare against the latest report_date in GAMEHARD_DB.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print detailed progress logs to stderr.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI エントリーポイント。"""
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else EXIT_ERROR
        return code

    try:
        start_hour, start_minute = parse_start_time(args.start_time)
        since_date = parse_since_date(args.since) if args.since is not None else None
        if args.interval < 0:
            raise ValueError("--interval must be >= 0")
        if args.max_attempts < 1:
            raise ValueError("--max-attempts must be >= 1")
        if args.max_pages < 1:
            raise ValueError("--max-pages must be >= 1")
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    def _stderr_log(message: str) -> None:
        print(message, file=sys.stderr, flush=True)

    try:
        if not args.now:
            wait_until_start_time(
                start_hour,
                start_minute,
                log_fn=_stderr_log,
            )

        latest_db_date: date | None = None
        if not args.no_db_check:
            latest_db_date = get_latest_db_report_date()
            if args.verbose:
                if latest_db_date is not None:
                    _stderr_log(f"DB latest report_date: {latest_db_date.isoformat()}")
                else:
                    _stderr_log("DB latest report_date: unavailable (falling back to --since or published_date)")

        exit_code, url, message = search_famitsu_url(
            max_attempts=args.max_attempts,
            interval_seconds=args.interval,
            max_pages=args.max_pages,
            latest_db_date=latest_db_date,
            since_date=since_date,
            search_start_date=now_jst().date(),
            log_fn=_stderr_log,
            verbose=args.verbose,
        )
    except KeyboardInterrupt:
        print("Interrupted by user.", file=sys.stderr)
        return EXIT_INTERRUPTED

    if exit_code == EXIT_FOUND and url is not None:
        print(url)
        return EXIT_FOUND

    print(f"Error: {message}", file=sys.stderr)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
