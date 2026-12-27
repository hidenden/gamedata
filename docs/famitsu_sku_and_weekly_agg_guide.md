# 汎用関数リファレンス（ファミ通SKU生ログ読込・日次外部データのファミ通週次集計）

PS5販売動向と新品買取価格の相関分析（[notebook/ai_analysis/ps5_used_price.py](../notebook/ai_analysis/ps5_used_price.py)）から抽出・汎用化された2つの関数は、Polars と Python 標準ライブラリのみに依存する形で `gamedata` ライブラリへ実装されており、パッケージトップレベル（`import gamedata as g`）から直接呼び出せます。

- **`g.load_famitsu_sku_logs()`** — 実装先: `src/gamedata/famitsu_logs.py`
- **`g.aggregate_daily_to_famitsu_weekly()`** — 実装先: `src/gamedata/util.py`

また、AI エージェントやカタログ参照向けに、`gamedata.catalog`（`datasets.py`, `functions.py`, `famitsu_logs.py`）へデータセット定義および関数契約が登録されています。

```python
from datetime import date
import polars as pl
import gamedata as g

hard_sales_all_df = g.load_hard_sales()
```

---

## 全体のデータフロー

ファミ通週販DB（`hard_sales_all_df`）では派生モデル（例: PS5通常版／デジタル・エディション／Pro、Switch通常／Lite／有機EL）が `hw` 単位で合算されています。また、買取価格・為替レート・EC実売価格などの外部市況データは通常日次で取得されます。これら2関数を使うことで、**SKU別内訳** と **日次外部データ** をいずれもファミ通週次キー（`report_date`＝集計末日の日曜日）へ揃え、`hard_sales_all_df` に1ステップで結合できます。

```text
database/update/logs/*.log, *.txt
  └──► ① g.load_famitsu_sku_logs() ─────────► sku_long_df (report_date × sku)
                                                      │
hard_sales_all_df (g.load_hard_sales) ◄───────────────┼── join on report_date
                                                      │
日次の外部市況データ（買取価格・為替等）               │
  └──► ② g.aggregate_daily_to_famitsu_weekly() ──────► weekly_ext_df (report_date)
```

---

## ① `g.load_famitsu_sku_logs` — ファミ通生ログからのモデル別（SKU別）週販読込

- **目的**: `database/update/logs/` 配下に保存されているファミ通ハード集計生ログ（`.log` / `.txt`）をパースし、DB側では `hw` 単位に合算される **派生モデル（SKU）別の週間販売台数・累計台数・親ハード内構成比** を tidy な long 形式 DataFrame（`dataset:famitsu_sku_logs`）として読み込みます。
- **シグネチャと引数**
  ```python
  g.load_famitsu_sku_logs(
      log_dir: str | Path | None = None,      # ログディレクトリ。省略時は環境変数 FAMITSU_LOG_DIR または <repo>/database/update/logs
      *,
      hw: str | Sequence[str] | None = None,  # 抽出する親ハードID（例: "PS5" または ["PS5", "NSW"]）。省略時は全ハード
      begin: date | None = None,              # report_date の下限（両端含む）
      end: date | None = None,                # report_date の上限（両端含む）
  ) -> pl.DataFrame
  ```
- **出力スキーマ（`dataset:famitsu_sku_logs`、`report_date`, `hw`, `sku` 昇順）**

  | カラム名 | 型 | 内容 |
  | :--- | :--- | :--- |
  | `begin_date` | `Date` | 集計開始日（本文末尾の『集計期間は...』注記から抽出） |
  | `report_date` | `Date` | 集計終了日（通常日曜日。ファイル名ではなく注記から厳密に特定） |
  | `period_date` | `Int16` | 集計日数（通常7日、年末年始合併号等は14日） |
  | `hw` | `String` | `hard_sales` に対応する親ハードID（`NS2`, `NSW`, `PS5`, `PS4`, `XSX`）。既知マップにないSKUは `null` |
  | `sku` | `String` | 表記ゆれを正規化したモデル名（例: `XBOX Series X` → `Xbox Series X`、`Nintendo Switch（有機ELモデル）` → `Switch（有機ELモデル）`） |
  | `units` | `Int64` | 当該SKUの期間販売台数（生ログ記載値） |
  | `sum_units` | `Int64` | 当該SKUの累計販売台数（『592万34』→ `5920034` のように『万』表記を整数展開） |
  | `hw_units` | `Int64` | 同一 `report_date × hw` 内の生ログSKU合算台数 |
  | `sku_share_pct` | `Float64` | 同一 `report_date × hw` 内における当該SKU構成比（`%`、小数第2位丸め） |
  | `source_url` | `String` | ログ1行目のファミ通元記事URL（未記載時は `null`） |
  | `log_file` | `String` | 読み込み元のファイル名 |

- **実装上の主な仕様**
  - **ファイル名非依存の日付解決**: 2026年9〜11月初旬の初期 `.txt` ログはファイル名の日付が集計末日とずれる場合があるため、ファイル名ではなく本文末尾の『集計期間はYYYY年M月D日～M月D日』注記から `begin_date` と `report_date` を抽出します（年またぎ表記にも対応）。
  - **重複週の優先ルール**: 同一 `report_date` に対して複数ファイルが存在する場合、`.log` を `.txt` より優先し、同一拡張子ならファイル名昇順の後発を採用します。
  - **空・未存在時の安全性**: 指定ディレクトリが存在しない場合や該当ファイルが0件の場合も、例外を送出せず `FAMITSU_SKU_LOGS_SCHEMA` を保持した空の DataFrame を返します。
- **利用上の注意**
  - 生ログの `units` には DB 側の `adjust_units` 補正は含まれません。また、14日合併号はファミ通原文のまま（分割前）記録されます。ハード合算の正値は `hard_sales_all_df` を基準とし、本関数はモデル別内訳・構成比の補助参照として利用してください（詳細は `catalog.describe("guide:famitsu_raw_logs")` 参照）。
- **使い方**
  ```python
  # PS5 のモデル別週販を long 形式で取得
  ps5_sku_long_df = g.load_famitsu_sku_logs(hw="PS5", begin=date(2026, 9, 1))

  # モデル別にピボットして hard_sales_all_df と結合
  ps5_sku_wide_df = (
      ps5_sku_long_df
      .pivot(on="sku", index="report_date", values="units")
      .rename({
          "PS5": "ps5_std",
          "PS5 デジタル・エディション": "ps5_de",
          "PS5 Pro": "ps5_pro",
      })
      .sort("report_date")
  )

  ps5_merged_df = (
      g.date_filter(hard_sales_all_df.filter(pl.col("hw") == "PS5"), begin=date(2026, 9, 1))
      .join(ps5_sku_wide_df, on="report_date", how="left")
  )
  ```

---

## ② `g.aggregate_daily_to_famitsu_weekly` — 日次外部データのファミ通週次集計

- **目的**: 買取価格・為替レート（USD/JPY）・EC実売価格などの **日次時系列データ** を、ファミ通の標準集計週（**月曜始まり・日曜終わり**、`report_date`＝日曜）に合わせて集計し、`hard_sales_all_df` と直接 `join` できる週次テーブルへ変換します。
- **シグネチャと引数**
  ```python
  g.aggregate_daily_to_famitsu_weekly(
      daily_df: pl.DataFrame,                                   # 日次データの Polars DataFrame
      date_col: str = "date",                                   # 日付列名（Date / Datetime / ISO形式 String に対応）
      value_cols: str | Sequence[str] | None = None,            # 集計対象の数値列名。省略時は date_col・group_by 以外の全数値列を自動選択
      *,
      group_by: str | Sequence[str] | None = None,              # 週次に加えてグルーピングする列名（モデル別・通貨別・店舗別等）
      aggs: Sequence[str] = ("mean", "max", "min", "last"),     # 算出する集計関数の並び
  ) -> pl.DataFrame
  ```
- **出力構成（`[*group_by, "report_date"]` 昇順）**
  - キー列: `[*group_by, "begin_date", "report_date"]`
    - `report_date` (`Date`): 当該日が属する週の日曜日（月曜は+6日、日曜は+0日）
    - `begin_date` (`Date`): `report_date - 6日`（当該週の月曜日）
  - 観測日数列: `obs_days` (`Int64`) — 当該週に含まれる日次レコード数（欠測日や週途中の最新週の把握に利用）
  - 集計列: `{col}_{agg}` — `value_cols × aggs` の組み合わせで生成
- **対応する集計関数（`aggs`）**
  - `"mean"`, `"median"`, `"max"`, `"min"`, `"first"`, `"last"`, `"sum"`, `"std"`
  - `first` と `last` は内部で日付昇順にソートしてから評価するため、入力 DataFrame の行順が未ソートでも決定論的に週初・週末値を取得できます。
- **入力検証・エラー条件**
  - `date_col` / `value_cols` / `group_by` に存在しない列を指定した場合、または `aggs` が空・未対応名を含む場合は `ValueError` を送出します。
  - `date_col` の型が `Date` / `Datetime` / `String` 以外の場合は `TypeError` を送出します。
  - 空の DataFrame を渡した場合は、出力スキーマを保った空の DataFrame を返します。
- **使い方**
  ```python
  # 1. 単一モデルの買取価格（日次）をファミ通週次へ集計
  white_weekly_df = g.aggregate_daily_to_famitsu_weekly(
      white_daily_df,
      date_col="date",
      value_cols=["top_price", "core12_median"],
      aggs=("mean", "max", "min", "last"),
  )

  # 2. 複数モデルを group_by で一括週次集計（文字列日付にも対応）
  by_model_weekly_df = g.aggregate_daily_to_famitsu_weekly(
      buyback_daily_all_df,
      date_col="date",
      value_cols=["top_price", "all_median"],
      group_by="model",
      aggs=("mean", "last"),
  )

  # 3. hard_sales_all_df と report_date で結合
  ps5_with_price_df = (
      hard_sales_all_df
      .filter(pl.col("hw") == "PS5")
      .join(white_weekly_df.drop("begin_date"), on="report_date", how="left")
  )
  ```

---

## カタログ参照とテスト

### `gamedata.catalog` での参照
```python
from gamedata import catalog

print(catalog.render(catalog.describe("dataset:famitsu_sku_logs")))
print(catalog.render(catalog.describe("function:load_famitsu_sku_logs")))
print(catalog.render(catalog.describe("function:aggregate_daily_to_famitsu_weekly")))
```

### 関連テスト
- `tests/test_famitsu_sku_logs.py` — `.log`/`.txt` パース、注記優先、`万` 展開、年またぎ14日集計、フィルタ、空ディレクトリ、カタログ契約、`database/update/logs/` 実データ検証
- `tests/test_util.py`（`TestAggregateDailyToFamitsuWeekly`） — 月〜日アライメント、未ソート入力の `first`/`last`、`group_by`・数値列自動選択、`Datetime`/ISO文字列日付、年またぎ、空入力・バリデーションエラー
- `tests/test_catalog.py` — 全カタログ定義の読み取り専用性・JSON シリアライズ・相互リンク整合性
