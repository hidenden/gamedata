from datetime import datetime
from pathlib import Path
import sys

REPORT_DIR = Path(__file__).resolve().parents[1] / "notebook" / "report"
if str(REPORT_DIR) not in sys.path:
    sys.path.insert(0, str(REPORT_DIR))

import pub_marimo


SAMPLE_INDEX = """\
    <main>
        <section class="year-section">
            <h2>
                <button class="year-toggle" type="button" aria-expanded="true" aria-controls="year-2026">2026</button>
            </h2>
            <ul id="year-2026" class="report-list">
                <li><a href="2026/weekly_report_20261122.html">2026.11.22 GTAVI効果でPS5大躍進</a></li>
            </ul>
        </section>
    </main>
"""


def test_update_index_html_appends_and_updates_idempotently(tmp_path: Path):
    index_path = tmp_path / "index.html"
    index_path.write_text(SAMPLE_INDEX, encoding="utf-8")

    changed = pub_marimo.update_index_html(
        datetime(2026, 11, 29),
        "任天堂の年末商戦始まりました",
        index_path=index_path,
    )
    assert changed is True
    content = index_path.read_text(encoding="utf-8")
    assert '<li><a href="2026/weekly_report_20261129.html">2026.11.29 任天堂の年末商戦始まりました</a></li>' in content

    # 同じ内容で再実行しても変更なし
    changed_again = pub_marimo.update_index_html(
        datetime(2026, 11, 29),
        "任天堂の年末商戦始まりました",
        index_path=index_path,
    )
    assert changed_again is False

    # キャプション変更時は重複せず該当行だけ更新される
    changed_caption = pub_marimo.update_index_html(
        datetime(2026, 11, 29),
        "修正後キャプション",
        index_path=index_path,
    )
    assert changed_caption is True
    updated = index_path.read_text(encoding="utf-8")
    assert updated.count("weekly_report_20261129.html") == 1
    assert "2026.11.29 修正後キャプション" in updated


def test_update_index_html_creates_new_year_section(tmp_path: Path):
    index_path = tmp_path / "index.html"
    index_path.write_text(SAMPLE_INDEX, encoding="utf-8")

    changed = pub_marimo.update_index_html(
        datetime(2027, 1, 3),
        "2027年最初の週販",
        index_path=index_path,
    )
    assert changed is True
    content = index_path.read_text(encoding="utf-8")
    assert 'id="year-2027"' in content
    assert content.index('id="year-2027"') < content.index('id="year-2026"')
    assert '<li><a href="2027/weekly_report_20270103.html">2027.01.03 2027年最初の週販</a></li>' in content


def test_calc_x_weighted_length_counts_url_as_23():
    # "あ" (2) + "a" (1) + "\n" (1) + URL (23) = 27
    text = "あa\nhttps://gamehardrecord.netlify.app/2026/weekly_report_20261129.html"
    assert pub_marimo.calc_x_weighted_length(text) == 27


def test_upsert_post_memo_prepends_and_replaces_idempotently(tmp_path: Path):
    memo_path = tmp_path / "post_memo.txt"
    old_content = (
        "ゲームハード週販レポート 2026.11.22集計版\n\n"
        "先週の本文\n\n"
        "https://gamehardrecord.netlify.app/2026/weekly_report_20261122.html\n\n"
        "===========================================\n"
    )
    memo_path.write_text(old_content, encoding="utf-8")

    block, length, changed = pub_marimo.upsert_post_memo(
        datetime(2026, 11, 29),
        "今週の本文",
        post_memo_path=memo_path,
    )
    assert changed is True
    assert length > 0
    assert "今週の本文" in block
    text = memo_path.read_text(encoding="utf-8")
    assert text.startswith("ゲームハード週販レポート 2026.11.29集計版")
    assert "先週の本文" in text

    # 同日で本文修正しても重複せず先頭ブロックのみ差し替わる
    _, _, changed2 = pub_marimo.upsert_post_memo(
        datetime(2026, 11, 29),
        "修正した今週の本文",
        post_memo_path=memo_path,
    )
    assert changed2 is True
    text2 = memo_path.read_text(encoding="utf-8")
    assert text2.count("2026.11.29集計版") == 1
    assert "修正した今週の本文" in text2
    assert "先週の本文" in text2
