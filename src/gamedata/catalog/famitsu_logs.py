"""Static guide for Famitsu raw hardware-sales logs under database/update/logs/.

Runtime code never reads the filesystem, so the catalog stays read-only and
works from any notebook cwd.
"""

from copy import deepcopy

from .models import record

_HARDWARE_AGGREGATION_MAP = {
    "NS2": ["Switch2"],
    "NSW": [
        "Switch",
        "Switch Lite",
        "Switch（有機ELモデル）",
        "Nintendo Switch（有機ELモデル）",
    ],
    "PS5": [
        "PS5",
        "PS5 デジタル・エディション",
        "PS5 Pro",
    ],
    "PS4": ["PS4"],
    "XSX": [
        "Xbox Series X",
        "Xbox Series X デジタルエディション",
        "Xbox Series S",
        "XBOX Series X",
        "XBOX Series X デジタルエディション",
        "XBOX Series S",
    ],
}

_FILE_FORMAT = {
    "encoding": "UTF-8",
    "sections": [
        "1行目: ファミ通の週販元記事URL（https://www.famitsu.com/article/...）",
        "空行の後の本文行: モデル別（SKU別）の週間販売台数と累計販売台数（形式: '<モデル名>／<週間台数>台（累計<累計台数>台）'、累計には'万'表記を含む）",
        "空行の後の注記行（'※'始まり）: 集計期間注記（例: '※ゲームソフト＆ハードともに、集計期間は2026年12月14日～12月20日。'）および次回掲載予定などの注記（該当回のみ）",
    ],
}

_FILENAME_CONVENTION = {
    "default_pattern": "YYYYMMDD.log",
    "default_rule": "2026年11月8日集計分以降、database/update/famitsu.py は集計期間末日（report_date）をファイル名にした YYYYMMDD.log を出力する",
    "legacy_pattern": "YYYYMMDD.txt",
    "legacy_rule": "2026年9月〜11月1日分などの初期ログは .txt 拡張子で、ファイル名の日付が集計期間末日とずれる場合がある",
    "selection_rule": "対象週を特定する際はファイル名だけに頼らず、ファイル末尾の集計期間注記（'集計期間は...'）で report_date と一致することを確認する",
}

_WEEKLY_REPORT_USAGE = [
    "dataset:hard_sales（DB）では hw 単位に合算される派生モデル別の週間・累計内訳（例: PS5通常版／デジタル・エディション／Pro、Switch通常／Lite／有機EL）を確認する",
    "notebook/report/release_meta.toml の source_url が未設定の場合に、最新ログ1行目からファミ通元記事URLを取得する",
    "集計期間の原文表記や、年末年始合併号・休載に伴う次回掲載予定日などの注記を確認する",
]

_CAVEATS = [
    "収録範囲はログ保存導入以降（2026年9月以降）の週次更新分のみであり、全履歴・全週を網羅するものではない（初期の一部週は未保存）",
    "14日集計（年末年始など）の回もファミ通原文（分割前）のまま記録される。DB読み込み時（load_hard_sales）は7日×2へ分割される",
    "DB側の units には adjust_units による補正が含まれ得るため、合算値や累計値が生ログの数値と一致しない場合がある。記事本文の正規のハード別数値・累計値はライブの hard_sales DataFrame を正とし、生ログはモデル別内訳・URL・注記の補助参照に使う",
    "生ログに保存されるのはハード集計と集計期間・掲載予定注記のみ。ソフト販売ランキング本文は1行目のファミ通元記事URLから確認する",
]


def famitsu_raw_logs_guide() -> dict:
    """Return the static guide for database/update/logs/ without reading files or a DB."""
    return record(
        "guide:famitsu_raw_logs",
        "database/update/logs配下のファミ通ハード集計生データ（モデル別内訳・元記事URL・集計期間注記）の週販レポート参照ガイド",
        runtime_source="Pythonの静的定数。database/update/logs/は実行時に読まない",
        location="database/update/logs/",
        generator="database/update/famitsu.py",
        filename_convention=deepcopy(_FILENAME_CONVENTION),
        file_format=deepcopy(_FILE_FORMAT),
        hardware_aggregation_map=deepcopy(_HARDWARE_AGGREGATION_MAP),
        weekly_report_usage=list(_WEEKLY_REPORT_USAGE),
        caveats=list(_CAVEATS),
        related=[
            "dataset:hard_sales",
            "dataset:famitsu_sku_logs",
            "function:load_hard_sales",
            "function:load_famitsu_sku_logs",
        ],
    )
