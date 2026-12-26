# 汎用分析関数リファレンス（`gamedata.heuristics` 5関数）

2000年以降の国内週次販売データから発見された経験則（[notebook/ai_analysis/huristic_search.py](../notebook/ai_analysis/huristic_search.py)）を汎用計算する5つの分析関数は、Polars と Python 標準ライブラリのみに依存するライブラリモジュール `src/gamedata/heuristics.py` に実装され、パッケージトップレベル `gamedata`（`import gamedata as g`）から `g.<関数名>` として直接呼び出せます。さらに AI エージェント向けのメタ情報・データ契約・レシピが `gamedata.catalog`（`datasets.py`, `functions.py`, `recipes.py`）に登録されています。

```python
from datetime import date
import polars as pl
import gamedata as g

hard_sales_all_df = g.load_hard_sales()
annotation_all_df = g.load_hard_annotation()
```

## 全体のデータフローと依存関係

`① g.add_seasonal_adjusted_units` がカレンダー季節性を除去する前処理を担い、`②・④・⑤` はその出力 `df_sa`（`sa_units` 列付き）を入力にとります（`③` は通常の `g.load_hard_sales()` の出力をそのまま渡せます）。

```text
hard_sales_all_df (g.load_hard_sales / g.date_filter)
 ├──► ③ g.evaluate_ma52w_drawdown_turning_points()    # 52週移動平均のピーク下落率・不可逆減衰判定
 └──► ① g.add_seasonal_adjusted_units() ──► (df_sa, seasonal_table)
        ├──► ② g.summarize_early_lifecycle_features() # 初期・中期特徴量とLOOCV生涯累計予測
        ├──► ④ g.detect_sales_spikes_and_regime_shifts() # 急騰イベント検出・事後3ヶ月ベース変化
        └──► ⑤ g.summarize_annual_momentum_transitions() # GW年間倍率・秋/春実力比→翌年YoY遷移
```

---

## ① `g.add_seasonal_adjusted_units` — 経験的季節指数の推定と季節調整済み週販の付与

- **目的**: 日本のゲームハード市場特有の強烈な季節変動（年末年始は平時の約2.1〜3.8倍、春5月・秋10月は平時の約0.67〜0.71倍）を除去し、**「季節調整済み実力週販（`sa_units`）」** を算出します。これにより、3月発売ハードと11〜12月発売ハードの初年度波形や、同一年の春と秋の実力ペースを同じ土俵で比較できます。
- **シグネチャと引数**
  ```python
  g.add_seasonal_adjusted_units(
      df: pl.DataFrame,
      min_launch_offset_weeks: int = 4,         # 季節指数の推定母集団から除外する発売直後の祝儀期間（delta_week < 4）
      min_weeks_per_year: int = 40,             # 季節指数の算出に含める「ハード×年」の最低収録週数（途中発売・終了年を除外）
      min_yearly_median: int | float = 1_000,   # 末期の極小販売台数による比率ノイズを防ぐ年間週販中央値の下限
  ) -> tuple[pl.DataFrame, pl.DataFrame]
  ```
- **戻り値**: `(adjusted_df, seasonal_table)` のタプル
  1. `adjusted_df` (`pl.DataFrame`): 入力 `df` の全列に以下を追加した週次データ（`dataset:seasonal_adjusted_hard_sales`）
     - `seasonal_index` (`Float64`): その週（`yweek`）の標準季節倍率（1〜52週の平均が `1.0` になるよう正規化）
     - `sa_units` (`Float64`): `units / seasonal_index` で算出される季節調整済み週販（台/週）
  2. `seasonal_table` (`pl.DataFrame`): `yweek`, `n_obs`（観測ハード年数）, `seasonal_index` のマスタ表（`dataset:seasonal_index_table`）
- **使い方**
  ```python
  sales_2000_df = g.date_filter(hard_sales_all_df, begin=date(2000, 1, 1))
  sales_sa_df, seasonal_tbl = g.add_seasonal_adjusted_units(sales_2000_df)

  # 年末年始と閑散期の季節倍率を確認
  seasonal_tbl.sort("seasonal_index", descending=True).head(5)
  ```

---

## ② `g.summarize_early_lifecycle_features` — 初期〜中期特徴量の一括抽出とLOOCV生涯予測

- **目的**: 発売から任意の経過週 `horizon_weeks` 時点までの週次データから、**経験則①（年明け閑散期の底値・基礎体力維持率）** と **経験則②（ジニ係数・初動除外2年目同季節比）** の全統計特徴量をハード別に集計し、さらに1機種抜き交差検証（LOOCV）による生涯累計予測値を算出します（`dataset:early_lifecycle_features`）。
- **対象自動フィルタ**: `delta_week == 0`（発売週）からデータが存在し、最低 `min(52, horizon_weeks)` 週以上の履歴があるハードのみを自動抽出します（途中収録の旧世代機は自動スキップ）。成熟ハード数 `< 4` の場合は LOOCV 予測列が `null` となります。
- **シグネチャと引数**
  ```python
  g.summarize_early_lifecycle_features(
      df_sa: pl.DataFrame,                                   # ①の第1戻り値 DataFrame（sa_units必須）
      horizon_weeks: int = 80,                               # 観察を打ち切る経過週数（例: 52, 80, 104）
      steady_threshold_units: int = 15_000,                  # 基礎体力維持率(keep_rate)を測る週販基準台数
      winner_threshold_units: int = 7_500_000,               # tier_label で主力ハードと判定する生涯累計基準
      exclude_in_progress_hw: Sequence[str] | None = None,   # 回帰学習・LOOCVから除外し予測のみ適用する現役機（例: ["NS2"]）
  ) -> pl.DataFrame
  ```
- **主な出力カラムと読み方**

  | カラム名 | 内容 | 経験則での目安 |
  | :--- | :--- | :--- |
  | `post_holiday_median` | 最初の年末商戦（12月）通過後、1月中旬〜3月初旬（8週間）の週販中央値 | **16,000台/週以上** で主力ハード（成熟17機種で100%分離） |
  | `floor_q20_52w` | 初動4週を除く1年目（`delta_week=4..51`）の週販下位20%分位点 | **11,000台/週以上** で主力ハード（94.1%一致） |
  | `keep_rate_26w` / `keep_rate_52w` | 半年 / 1年目に基準台数（既定1.5万台）以上を維持した週の割合 | 1年目 **58%（30週）以上** で主力ハード（94.1%一致） |
  | `gini_52w` / `gini_horizon` | 週次売上のジニ係数（`0`＝毎週均等、`1`＝特定週に極端集中） | **0.42以下** は平時分散のロングテール型、**0.53以上** は瞬間風速・早期失速型 |
  | `top4_share_52w` | 1年目累計のうち上位4週間だけで稼いだ比率 | **32%未満** なら平時需要が厚い、**45%超** は初週・年末偏重 |
  | `yoy_same_season` | 初動4週を除外した2年目同季節比（`delta_week=56..W-1 ÷ 4..W-53`）※64週未満時は前半/後半季節調整比 | **0.80以上** で堅調維持、**1.50以上** は2年目本格離陸型（`PS4`, `3DS`等） |
  | `pred_human_units` / `pred_ai_units` | 単純累計モデル / AI3変数モデル（累計＋同季節YoY＋ジニ係数）によるLOOCV生涯予測値 | 成熟ハードには未知ハード想定のLOOCV予測値、現役除外機には全成熟機学習モデル予測値が入る |

- **使い方**
  ```python
  cohort_sa_df = sales_sa_df.filter(pl.col("launch_date") >= date(2000, 1, 1))

  # 発売80週時点で成熟17機種のLOOCV評価を行いつつ、現役NS2の着地予測を算出
  lifecycle_80w = g.summarize_early_lifecycle_features(
      cohort_sa_df,
      horizon_weeks=80,
      exclude_in_progress_hw=["NS2"],
  )
  ```

---

## ③ `g.evaluate_ma52w_drawdown_turning_points` — `ma52w` ピーク下落率と不可逆減衰（Point of No Return）判定

- **目的**: 初動4週間の祝儀スパイクが52週移動平均の窓から抜けた **`delta_week >= 56` 以降** について、52週移動平均（`ma52w`）の累積最高値からの下落率（ドローダウン）を追跡し、**経験則③（-25%黄信号 / -30%赤信号の不可逆減衰ライン）** への到達日と、その後のV字回復（最高値再更新）の有無を判定します。
- **シグネチャと引数**
  ```python
  g.evaluate_ma52w_drawdown_turning_points(
      df: pl.DataFrame,                 # load_hard_sales() 形式のDataFrame（sa_units不要）
      min_delta_week: int = 56,         # ピーク追跡開始週（56＝発売初月4週分が52週平均から抜けた直後）
      drawdown_threshold: float = 0.25, # 判定する下落率閾値（0.25 = -25%、0.30 = -30%）
      recovery_margin: float = 0.02,    # 誤差ではなく明確な最高値更新とみなす上回り幅（+2%超）
  ) -> tuple[pl.DataFrame, pl.DataFrame]
  ```
- **戻り値**: `(valid_ts_df, summary_df)` のタプル
  1. `valid_ts_df` (`pl.DataFrame`): 各週に `running_peak_ma52w`（その週までの最高 `ma52w`）と `ma52w_drawdown`（`0.0〜1.0` の下落率）を付与した時系列データ（`dataset:ma52w_drawdown_ts`）
  2. `summary_df` (`pl.DataFrame`): ハード別の `crossed_threshold`（閾値到達有無）、`trigger_date`（初到達日）、`trigger_delta_week`、`peak_before_trigger`、`max_ma52w_after`、`recovered_new_peak`（V字回復有無）、`outcome_label`（`dataset:ma52w_drawdown_summary`）
- **使い方**
  ```python
  # -25%ラインと-30%ラインの双方でピークアウト後の帰結を比較
  dd_ts_df, dd_25_tbl = g.evaluate_ma52w_drawdown_turning_points(cohort_sa_df, drawdown_threshold=0.25)
  _, dd_30_tbl = g.evaluate_ma52w_drawdown_turning_points(cohort_sa_df, drawdown_threshold=0.30)
  ```

---

## ④ `g.detect_sales_spikes_and_regime_shifts` — 急騰イベント検出と事後3ヶ月レジームシフト測定

- **目的**: 季節調整済み週販 `sa_units` を用いて、年末商戦などの予定された季節ピークではない**外生的売上スパイク**を自動検出し、**経験則④（当週の跳ね幅ではなく、2〜3週後の残存率1.35倍と本体施策か否かが事後3ヶ月のベースライン上昇を決める）** を定量評価します（`dataset:sales_spike_events`）。
- **シグネチャと引数**
  ```python
  g.detect_sales_spikes_and_regime_shifts(
      df_sa: pl.DataFrame,                                   # ①の第1戻り値 DataFrame（sa_units必須）
      annotation_df: pl.DataFrame | None = None,             # annotation_all_df（渡すと前後1週の主要注釈と施策分類を付与）
      spike_threshold: float = 2.0,                          # 直前ベース比で何倍以上のジャンプを検出するか
      pre_window: int = 8,                                   # 直前平時ベースライン（中央値）の算出週数
      post_window: int = 13,                                 # 事後平時ベースライン（t+4週目からの中央値）の算出週数（約3ヶ月）
      min_pre_baseline: float = 2_000.0,                     # 末期の数百台領域での倍率ノイズを除く直前ベース下限
      cooldown_weeks: int = 6,                               # 同一イベントの連続重複検出を抑制する最小間隔週数
      hw_action_keywords: Sequence[str] | None = None,       # 本体施策判定キーワード（None時は g.DEFAULT_HW_ACTION_KEYWORDS を使用）
  ) -> pl.DataFrame
  ```
- **主な出力カラム**:
  - `spike_ratio`: 当週の季節調整スパイク倍率（直前8週中央値比）
  - `w23_retention_ratio`: スパイク2〜3週後（`t+2, t+3`）の中央値 ÷ 直前8週中央値（**`1.35` 以上が定着目安**）
  - `regime_lift_ratio`: スパイク4〜16週後（約3ヶ月間）の中央値 ÷ 直前8週中央値（**`1.20` 以上なら恒常的ベースアップ成功**）
  - `event_category`: 注釈キーワード（既定: `g.DEFAULT_HW_ACTION_KEYWORDS`）から `"本体施策（値下げ・新型普及機）"` / `"値上げ前駆け込み"` / `"ソフト発売・その他イベント"` に自動分類
- **使い方**
  ```python
  spikes_df = g.detect_sales_spikes_and_regime_shifts(sales_sa_df, annotation_df=annotation_all_df)

  # 「当週4倍以上跳ねたのに、3ヶ月後ベースが元の水準以下に萎んだ」一過性イベントを抽出
  spikes_df.filter((pl.col("spike_ratio") >= 4.0) & (pl.col("regime_lift_ratio") <= 1.0))
  ```

---

## ⑤ `g.summarize_annual_momentum_transitions` — 通年パネルのGW年間倍率と秋/春実力比→翌年YoY分析

- **目的**: 通年稼働した「ハード×暦年」パネルを構築し、**経験則⑤（GW明け累計×2.37倍＝年間売上、および秋の実力が春の80%未満に落ちたハードは翌年96.6%前年割れ・中央値53%へ半減）** を集計します。
- **シグネチャと引数**
  ```python
  g.summarize_annual_momentum_transitions(
      df_sa: pl.DataFrame,            # ①の第1戻り値 DataFrame（sa_units必須）
      min_weeks: int = 48,            # 通年稼働とみなす年間最低収録週数（年の途中発売・終了年を除外）
      min_annual_units: int = 50_000, # 極小規模の末期年を除外する年間販売台数下限
      gw_yday_cutoff: int = 130,      # 年初〜GW明けとみなす年間通算日（130日目 ≒ 5月10日前後）
  ) -> tuple[pl.DataFrame, pl.DataFrame]
  ```
- **戻り値**: `(annual_df, transitions_df)` のタプル
  1. `annual_df` (`pl.DataFrame`): 通年稼働ハード×年ごとの `gw_cum_units`, `annual_units`, `gw_to_annual_mult`（年間÷GW倍率）、`spring_sa_median`（2〜4月実力中央値）、`autumn_sa_median`（10〜11月実力中央値）、`autumn_spring_sa_ratio`（秋÷春実力比）、`nov_dec_share`（`dataset:annual_momentum_panel`）
  2. `transitions_df` (`pl.DataFrame`): 翌年も通年稼働した連続年ペアに対し、`next_annual_units`, `next_year_yoy`（翌年年間売上の前年比）、`momentum_regime`（`< 0.80` 警戒 / `0.80〜1.00` 巡航 / `>= 1.00` 好調）を結合したテーブル（`dataset:annual_momentum_transitions`）
- **使い方**
  ```python
  annual_df, trans_df = g.summarize_annual_momentum_transitions(sales_sa_df)

  # 進行中の年において、GW明け時点の累計から年間着地レンジ（四分位 2.00〜2.91倍、中央値 2.37倍）を試算する等に応用可能
  ```

---

## `gamedata.heuristics` & `gamedata.catalog` の実装構成

5つの分析関数および関連メタ情報は、以下のパッケージ構成で提供されています（コア計算は `polars` と Python 標準ライブラリ `math` / `statistics` のみを使用し、WASM/Pyodide 環境向けの wheel にもそのまま同梱されます）。

- **実装モジュール**: `src/gamedata/heuristics.py`（`DEFAULT_HW_ACTION_KEYWORDS` および5関数を実装、`src/gamedata/__init__.py` でトップレベル再公開）
- **AI カタログ登録**:
  - `src/gamedata/catalog/datasets.py`: 出力データセット契約 8件（`seasonal_adjusted_hard_sales`, `seasonal_index_table`, `early_lifecycle_features`, `ma52w_drawdown_ts`, `ma52w_drawdown_summary`, `sales_spike_events`, `annual_momentum_panel`, `annual_momentum_transitions`）
  - `src/gamedata/catalog/functions.py`: 5関数のシグネチャ・必須列・入出力データセット・意味論説明
  - `src/gamedata/catalog/recipes.py`: 実行レシピ（`seasonal_adjustment`, `early_lifecycle_analysis`, `ma52w_drawdown_analysis`, `sales_spike_analysis`, `annual_momentum_analysis`）
- **カタログからの参照例**: `catalog.describe("function:summarize_early_lifecycle_features")` や `catalog.search("season")` で仕様・推奨レシピを取得できます。
