from datetime import date, datetime, timedelta
import importlib.util
from pathlib import Path
import sqlite3
import sys

import pytest


_MODULE_PATH = Path(__file__).parents[1] / "database" / "update" / "famitsu_search.py"
_SPEC = importlib.util.spec_from_file_location("famitsu_search", _MODULE_PATH)
assert _SPEC is not None and _SPEC.loader is not None
fs = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = fs
_SPEC.loader.exec_module(fs)


def _make_article_html(
    *,
    period: str = "集計期間：2026年12月7日～12月13日",
    sales: list[str] | None = None,
    ld_published: str | None = "2026-12-17T22:00:00+09:00",
    meta_published: str | None = None,
    time_text: str | None = "2026.12.17 22:00",
) -> bytes:
    if sales is None:
        sales = [
            "Switch2／12万3456台（累計300万台）",
            "PS5／2万1000台（累計600万台）",
        ]
    parts = ["<!doctype html><html><head>"]
    if ld_published is not None:
        parts.append(
            '<script type="application/ld+json">'
            f'{{"@context": "https://schema.org", "@type": "Article", "datePublished": "{ld_published}"}}'
            "</script>"
        )
    if meta_published is not None:
        parts.append(f'<meta property="article:published_time" content="{meta_published}">')
    parts.append("</head><body>")
    if time_text is not None:
        parts.append(f"<time>{time_text}</time>")
    for line in sales:
        parts.append(f'<span class="article_detail_itemization_string">{line}</span>')
    if period:
        parts.append(f'<span class="article_detail_annotation">{period}</span>')
    parts.append("</body></html>")
    return "".join(parts).encode("utf-8")


def _make_list_html(entries: list[tuple[str, str]]) -> bytes:
    links = [f'<a href="{href}">{title}</a>' for href, title in entries]
    return f"<!doctype html><html><body>{''.join(links)}</body></html>".encode("utf-8")


def test_extract_candidate_urls_normalizes_fullwidth_and_deduplicates():
    html = _make_list_html(
        [
            ("/article/202612/97691", ""),
            (
                "/article/202612/97691?ref=top#headline",
                "【ソフト＆ハード週間販売数】『レイトン教授』首位【12/7～12/13】",
            ),
            (
                "/article/202612/97691",
                "【ソフト＆ハード週間販売数】重複リンク",
            ),
            (
                "https://www.famitsu.com/article/202612/97000?page=1",
                "【ソフト&ハード週間販売数】先週の記事",
            ),
            ("/article/202612/97999", "通常ニュース記事"),
            ("/category/new-article/page/2", "ソフト＆ハード週間販売数 次ページ"),
            ("https://example.com/article/202612/1", "ソフト＆ハード週間販売数 外部サイト"),
        ]
    )

    candidates, total_links = fs.extract_candidate_urls(html)

    assert candidates == [
        "https://www.famitsu.com/article/202612/97691",
        "https://www.famitsu.com/article/202612/97000",
    ]
    assert total_links == 5


def test_validate_article_html_valid_and_invalid_cases():
    valid_html = _make_article_html()
    res = fs.validate_article_html("https://www.famitsu.com/article/202612/97691", valid_html)
    assert res.is_valid is True
    assert res.start_date == date(2026, 12, 7)
    assert res.end_date == date(2026, 12, 13)
    assert res.published_date == date(2026, 12, 17)
    assert res.sales_count == 2

    # 関連記事（ハード販売数なし）
    no_sales_html = _make_article_html(sales=[])
    res_no_sales = fs.validate_article_html("https://www.famitsu.com/article/202612/97692", no_sales_html)
    assert res_no_sales.is_valid is False
    assert "hardware sales" in res_no_sales.reason

    # 集計期間なし
    no_period_html = _make_article_html(period="")
    res_no_period = fs.validate_article_html("https://www.famitsu.com/article/202612/97693", no_period_html)
    assert res_no_period.is_valid is False
    assert "reporting period" in res_no_period.reason


def test_extract_published_date_fallbacks():
    from bs4 import BeautifulSoup

    # meta fallback (UTC -> JST date boundary)
    html_meta = _make_article_html(
        ld_published=None,
        meta_published="2026-12-17T15:30:00Z",  # 2026-12-18 00:30 JST
        time_text=None,
    )
    assert fs.extract_published_date(BeautifulSoup(html_meta, "html.parser")) == date(2026, 12, 18)

    # <time> fallback
    html_time = _make_article_html(
        ld_published=None,
        meta_published=None,
        time_text="2026.12.17 22:00",
    )
    assert fs.extract_published_date(BeautifulSoup(html_time, "html.parser")) == date(2026, 12, 17)


def test_is_target_article_db_comparison_and_next_morning_execution():
    # 金曜朝（12/18）に木曜夜（12/17）公開の今週記事（集計終了 12/13）を探索するケース
    result = fs.ArticleValidationResult(
        url="https://www.famitsu.com/article/202612/97691",
        is_valid=True,
        start_date=date(2026, 12, 7),
        end_date=date(2026, 12, 13),
        published_date=date(2026, 12, 17),
        sales_count=4,
    )

    matched, _ = fs.is_target_article(
        result,
        latest_db_date=date(2026, 12, 6),
        since_date=None,
        search_start_date=date(2026, 12, 18),
    )
    assert matched is True

    # 既に DB に登録済みの週は除外
    matched_dup, reason_dup = fs.is_target_article(
        result,
        latest_db_date=date(2026, 12, 13),
        since_date=None,
        search_start_date=date(2026, 12, 18),
    )
    assert matched_dup is False
    assert "not newer than DB latest" in reason_dup


def test_is_target_article_since_and_published_date_fallback():
    result = fs.ArticleValidationResult(
        url="https://www.famitsu.com/article/202612/97691",
        is_valid=True,
        start_date=date(2026, 12, 7),
        end_date=date(2026, 12, 13),
        published_date=date(2026, 12, 17),
        sales_count=4,
    )

    # --since 境界値
    assert fs.is_target_article(
        result,
        latest_db_date=None,
        since_date=date(2026, 12, 13),
        search_start_date=date(2026, 12, 18),
    )[0] is True
    assert fs.is_target_article(
        result,
        latest_db_date=None,
        since_date=date(2026, 12, 14),
        search_start_date=date(2026, 12, 18),
    )[0] is False

    # DB も --since も無い場合は published_date >= search_start_date
    assert fs.is_target_article(
        result,
        latest_db_date=None,
        since_date=None,
        search_start_date=date(2026, 12, 17),
    )[0] is True
    assert fs.is_target_article(
        result,
        latest_db_date=None,
        since_date=None,
        search_start_date=date(2026, 12, 18),
    )[0] is False


def test_get_latest_db_report_date(tmp_path):
    missing = tmp_path / "missing.db"
    assert fs.get_latest_db_report_date(missing) is None

    db_path = tmp_path / "test.db"
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE TABLE gamehard_weekly (id TEXT PRIMARY KEY, report_date TEXT, period_date INT, hw TEXT, units INT)"
    )
    conn.execute("INSERT INTO gamehard_weekly VALUES ('2026-12-06_NS2', '2026-12-06', 7, 'NS2', 100)")
    conn.execute("INSERT INTO gamehard_weekly VALUES ('2026-12-13_NS2', '2026-12-13', 7, 'NS2', 200)")
    conn.commit()
    conn.close()

    assert fs.get_latest_db_report_date(db_path) == date(2026, 12, 13)


def test_wait_until_start_time_polls_and_handles_sleep_jump():
    # 21:58:40 -> 22:00:00 (80秒)。poll=30s だが2回目のsleepでPCスリープ復帰のように時刻が大きく進む想定
    clock = [datetime(2026, 12, 17, 21, 58, 40, tzinfo=fs.JST)]
    sleeps: list[float] = []

    def fake_now():
        return clock[0]

    def fake_sleep(seconds: float):
        sleeps.append(seconds)
        if len(sleeps) == 1:
            clock[0] += timedelta(seconds=30)
        else:
            clock[0] = datetime(2026, 12, 17, 22, 0, 5, tzinfo=fs.JST)

    fs.wait_until_start_time(22, 0, now_fn=fake_now, sleep_fn=fake_sleep, poll_seconds=30.0)
    assert sleeps == [30.0, 30.0]

    # 既に過ぎている場合は sleep しない
    sleeps.clear()
    fs.wait_until_start_time(22, 0, now_fn=fake_now, sleep_fn=fake_sleep, poll_seconds=30.0)
    assert sleeps == []


def test_search_famitsu_url_retries_and_skips_old_candidate():
    old_url = "https://www.famitsu.com/article/202612/97000"
    new_url = "https://www.famitsu.com/article/202612/97691"
    attempt_counter = {"list1": 0}
    sleeps: list[float] = []

    def fake_fetch(url: str) -> bytes:
        if url.endswith("/page/1"):
            attempt_counter["list1"] += 1
            if attempt_counter["list1"] == 1:
                return _make_list_html([("/article/202612/97000", "【ソフト＆ハード週間販売数】先週")])
            return _make_list_html(
                [
                    ("/article/202612/97000", "【ソフト＆ハード週間販売数】先週"),
                    ("/article/202612/97691", "【ソフト＆ハード週間販売数】今週"),
                ]
            )
        if url.endswith("/page/2"):
            return _make_list_html([("/article/202612/96000", "その他ニュース")])
        if url == old_url:
            return _make_article_html(period="集計期間：2026年11月30日～12月6日")
        if url == new_url:
            return _make_article_html(period="集計期間：2026年12月7日～12月13日")
        raise AssertionError(f"unexpected url: {url}")

    code, found_url, _ = fs.search_famitsu_url(
        max_attempts=3,
        interval_seconds=180.0,
        max_pages=2,
        latest_db_date=date(2026, 12, 6),
        fetch_fn=fake_fetch,
        sleep_fn=sleeps.append,
        page_delay_seconds=1.0,
    )

    assert code == fs.EXIT_FOUND
    assert found_url == new_url
    # attempt 1: page2 delay (1.0) + retry interval (180.0), attempt 2: page 1 で即発見するため page 2 は取得しない
    assert sleeps == [1.0, 180.0]


def test_search_famitsu_url_not_found_after_max_attempts():
    sleeps: list[float] = []

    def fake_fetch(url: str) -> bytes:
        return _make_list_html([("/article/202612/99999", "通常ニュース")])

    code, found_url, msg = fs.search_famitsu_url(
        max_attempts=3,
        interval_seconds=60.0,
        max_pages=1,
        latest_db_date=date(2026, 12, 6),
        fetch_fn=fake_fetch,
        sleep_fn=sleeps.append,
    )

    assert code == fs.EXIT_NOT_FOUND
    assert found_url is None
    assert "3 attempt(s)" in msg
    assert sleeps == [60.0, 60.0]


def test_search_famitsu_url_handles_transient_and_fatal_errors():
    calls = {"n": 0}
    new_url = "https://www.famitsu.com/article/202612/97691"

    def transient_then_success(url: str) -> bytes:
        if url.endswith("/page/1"):
            calls["n"] += 1
            if calls["n"] == 1:
                raise fs.TransientFetchError("HTTP 503")
            return _make_list_html([("/article/202612/97691", "【ソフト＆ハード週間販売数】今週")])
        return _make_article_html(period="集計期間：2026年12月7日～12月13日")

    code, found_url, _ = fs.search_famitsu_url(
        max_attempts=3,
        interval_seconds=1.0,
        max_pages=1,
        latest_db_date=date(2026, 12, 6),
        fetch_fn=transient_then_success,
        sleep_fn=lambda _: None,
    )
    assert code == fs.EXIT_FOUND
    assert found_url == new_url

    # FatalFetchError -> EXIT_ERROR
    def fatal_fetch(url: str) -> bytes:
        raise fs.FatalFetchError("Access blocked (HTTP 403)")

    code_fatal, url_fatal, msg_fatal = fs.search_famitsu_url(
        max_attempts=3,
        max_pages=1,
        fetch_fn=fatal_fetch,
        sleep_fn=lambda _: None,
    )
    assert code_fatal == fs.EXIT_ERROR
    assert url_fatal is None
    assert "403" in msg_fatal

    # 記事リンク 0 件が 2 回連続 -> 構造異常として EXIT_ERROR
    code_empty, url_empty, msg_empty = fs.search_famitsu_url(
        max_attempts=5,
        max_pages=1,
        fetch_fn=lambda _url: b"<html><body>empty</body></html>",
        sleep_fn=lambda _: None,
    )
    assert code_empty == fs.EXIT_ERROR
    assert url_empty is None
    assert "HTML structure" in msg_empty


def test_main_outputs_only_url_to_stdout_and_logs_to_stderr(monkeypatch, capsys):
    target = "https://www.famitsu.com/article/202612/97691"
    monkeypatch.setattr(fs, "get_latest_db_report_date", lambda: date(2026, 12, 6))
    monkeypatch.setattr(
        fs,
        "search_famitsu_url",
        lambda **kwargs: (
            kwargs["log_fn"]("progress log") if kwargs.get("log_fn") else None,
            (fs.EXIT_FOUND, target, "matched"),
        )[1],
    )

    code = fs.main(["--now", "-v"])
    captured = capsys.readouterr()

    assert code == fs.EXIT_FOUND
    assert captured.out == f"{target}\n"
    assert "DB latest report_date: 2026-12-06" in captured.err
    assert "progress log" in captured.err


@pytest.mark.parametrize(
    "argv",
    [
        ["--now", "-t", "25:00"],
        ["--now", "--since", "2026/12/13"],
        ["--now", "--max-attempts", "0"],
        ["--now", "--max-pages", "0"],
        ["--now", "--interval", "-1"],
    ],
)
def test_main_invalid_arguments_return_exit_error(argv, capsys):
    code = fs.main(argv)
    captured = capsys.readouterr()
    assert code == fs.EXIT_ERROR
    assert captured.out == ""
    assert "Error:" in captured.err


def test_main_keyboard_interrupt_returns_130(monkeypatch, capsys):
    def raise_interrupt(**_kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(fs, "wait_until_start_time", lambda *a, **kw: (_ for _ in ()).throw(KeyboardInterrupt()))
    code = fs.main(["-t", "22:00"])
    captured = capsys.readouterr()
    assert code == fs.EXIT_INTERRUPTED
    assert captured.out == ""
    assert "Interrupted" in captured.err
