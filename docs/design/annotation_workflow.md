# annotation マスターデータ更新ワークフロー

## 目標・背景

`database/annotation/` 配下のマスターデータ（`game_annotation`）更新について、現在の手作業・不整合を解消し、継続運用しやすいワークフローへ改善する。

現在確認できている課題は以下のとおり。

- 原本（マスター）が Google スプレッドシート上にある一方、`annotation-raw` が生成した `database/annotation/raw/YYYYMMDD.csv` の手動アップロード、Sheets 上での手動マージ・ソート、編集後の手動 CSV ダウンロードが発生している。
- `database/annotation/refresh_annotation.py` がカレントディレクトリ依存（`./game_annotation.csv`）で、デフォルト実行時に全件ダンプを行う。
- `database/annotation/level.md` / Sheets の `Level基準` と `database/annotation/check_annotation.py` の上限基準が乖離している（かつ現行 `game_annotation.csv` に対して `check_annotation.py` が大量に NG を返す）。
- スプレッドシート側で `level` 列の条件付き書式が `1850` 行目までしか適用されておらず、追記行に色が付かなくなる。

## マスターと責務境界（ハイブリッド構成）

マスター（Source of Truth）は引き続き **Google スプレッドシート `game_annotation`** とし、Sheets 内編集・トリアージとローカルの収集・DB 反映で責務を分離する。

- 対象スプレッドシート ID: `1sNq9UXPHPsEfwqhP8IXWReKJMN8xARO7PrMMy45s9Ko`
- 対象スプレッドシート URL: https://docs.google.com/spreadsheets/d/1sNq9UXPHPsEfwqhP8IXWReKJMN8xARO7PrMMy45s9Ko/edit

| 領域 | 担当 | 役割 |
| --- | --- | --- |
| 候補収集（Push） | Antigravity スキル（`annotation-raw`）＋ `gsheets` CLI | 4Gamer・ファミ通から発売予定を収集し、`raw/YYYYMMDD.csv` 保存と Sheets の `candidates` タブ全置換を行う |
| 編集・トリアージ | Google スプレッドシート ＋ GAS | 候補確認、`level` 1〜5 付与、重複／発売日変更チェック付きマージ、ソート、レベル密度警告を Sheets 内で完結させる |
| 同期・DB 反映（Pull） | Antigravity スキル（`annotation-sync`）＋ `make annotation-refresh` | `game_annotation` タブを取得・正規化して `game_annotation.csv` を更新し、構造チェックと SQLite 反映・差分サマリ表示まで行う |

> `gsheets` CLI は Antigravity 実行環境専用の PATH で動作するため、スプレッドシートとの通信は Antigravity スキル経由で行う。通常ターミナル向けには、ローカルの `game_annotation.csv` から SQLite へ反映する `make annotation-refresh` を用意する（追加の Google API 認証設定は不要）。

## 全体フロー

```mermaid
flowchart LR
    Web["4Gamer / ファミ通"] -->|"annotation-raw スキル (重複チェックなし)"| Raw["raw/YYYYMMDD.csv"]
    Raw -->|"gsheets CLI (全置換)"| Cand["Sheets: candidates タブ"]
    Cand -->|"人間が level 1〜5 に編集 / GAS マージ＆ソート"| Master["Sheets: game_annotation タブ"]
    Master -->|"GAS 密度チェック (警告のみ)"| Master
    Master -->|"annotation-sync スキル (gsheets CLI 取得・正規化)"| LocalCSV["game_annotation.csv"]
    LocalCSV -->|"make annotation-refresh (構造チェック・1TX更新)"| DB["SQLite: gamehard_annotation"]
    LocalCSV -.->|"人間が確認して実行"| After["git commit / make dashboard"]
```

## スプレッドシート構成

### 1. `game_annotation` タブ（マスター）

- カラム（6列）: `date, hw, note, level, desc, keywords`
- `level` 列の条件付き書式範囲を現行の 1850 行上限から `D2:D`（末尾まで自動適用）に拡張する。

### 2. `candidates` タブ（固定・却下ログなし）

- 毎回日付タブを作る運用や却下ログタブは設けず、固定の `candidates` タブのみを置くシンプル構成とする。
- カラム（8列 ＋ 補助列）: `date, hw, note, level, desc, keywords, pub, URL` ＋ 補助列（数式）
- 補助列は数式で `game_annotation` タブと照合し、各行の状態を自動表示する。
  - `既存`: 同 `date`・`hw`・タイトル一致
  - `日付違い`: 同 `hw`・タイトル一致で `date` 不一致（発売日変更候補）
  - `新規`: 上記以外

### 3. `Level基準` タブ

- 後述の新しいシンプル基準（機種×年ごとの個別カウント上限）に更新する。

## GAS 仕様

- ソースは `database/annotation/gas/Code.gs` として Git 管理する。
- Apps Script エディタへ手動で貼り付けて運用する（`clasp` は使用しない）。
- `onOpen` でカスタムメニューを追加し、以下の 3 機能を提供する。

### 1. 候補をマージ＆ソート

1. `candidates` タブから `level` が `1〜5` の行のみを採用対象として抽出する。
2. `game_annotation` タブと照合し、行ごとに処理する。
   - **完全重複**（同 `date`・`hw`・タイトル一致）: スキップする。
   - **発売日変更**（同 `hw`・タイトル一致で `date` 違い）: 既存行の日付（必要に応じて関連列）を更新し、確認または結果サマリで明示する。
   - **新規**: マスター 6 列（`date`〜`keywords`）のみを `game_annotation` タブへ追記する。
3. `game_annotation` タブを `date` 昇順で安定ソートする（同日内の順序は `src/gamedata/hard_annotation.py` の優先順タイブレーク規則を維持する）。
4. 採用・処理済みの行（`level` 1〜5）のみを `candidates` タブから削除し、**未採用行（`level` 6/7）は残す**。
5. 処理結果のサマリ（追記・日付更新・スキップ件数）と、影響を受けた年のレベル密度警告を表示する。

### 2. レベル密度チェック（警告のみ）

- 機種×年ごとの **個別カウント** に対する上限を検査する。
  - `level 1`: 上限 1 件
  - `level 2`: 上限 2 件
  - `level 3`: 上限 3 件
  - `level 4`: 上限 6 件
  - `level 5`: 制限なし
- NG によるブロックはせず、ダイアログで警告一覧を表示する。
  - 現行 1,849 行の試算では全 28 年で警告 10 件のみのため、ダイアログ表示で十分確認可能。
- あわせて基本構造異常（日付不正、`level` 1〜5 外、空 `hw` / 空 `note`、完全重複）も警告として表示する。

### 3. candidates を全クリア

- `candidates` タブの未採用行をまとめて消去したいとき用の手動メニュー（実行前に確認ダイアログを表示）。

## Push 側仕様（`collect_raw.py` ＋ `.agents/skills/annotation-raw/SKILL.md`）

品質重視パターンとして、定型処理（収集・統合・検証・`gsheets` バッチ JSON 生成）は Python スクリプト `database/annotation/collect_raw.py`（標準ライブラリのみ）へ切り出し、AI は主要タイトルの `note` / `keywords` 仕上げ・近接重複の目視判定・`gsheets` 投入のみを担う。

- **収集対象**: 現行どおり。
  - ソース: 4Gamer およびファミ通（不一致時は 4Gamer 優先）
  - 期間: 実行日基準で今月・来月の確定発売日（`YYYY-MM-DD`）のみ
  - 対象ハード: `NS2`, `NSW`, `PS5`, `PS4`, `XSX`
  - 区分: パッケージ新作は `level = 6`、DL 専売・DLC・拡張パックは `level = 7`、廉価版・ハード同梱版は除外（`level` 1〜5 は設定しない）
- **重複チェックの廃止**: 外部サイトからの収集時および `candidates` タブ投入時には `game_annotation.csv` との差分・重複チェックを行わない（重複判定は GAS マージ時に寄せる）。
- **2段階実行**:
  1. `collect_raw.py collect --review-json <tmp>`（`make annotation-collect` でも単独実行可）で `database/annotation/raw/YYYYMMDD.csv`（gitignored）と AI レビュー用 JSON（ユニーク `desc` 単位）を出力・検証。片側ソース取得件数 0 件時は構造変更・通信異常として停止。
  2. AI が `level=6`・長尺/省略 `note`・空 `keywords`・近接重複候補を確認し、`overrides.json` を作成。
  3. `collect_raw.py finalize --csv ... --overrides ... --batch-out <tmp>` で上書き・厳格検証・`gsheets mutate batch` 用 JSON を生成。
  4. `gsheets` CLI でスプレッドシートの `candidates!A2:H` を全置換し、`I` 列（動的 `status` 数式）の評価結果を確認。

## Pull 側仕様

### `.agents/skills/annotation-sync/SKILL.md`（新規）

1. `gsheets` CLI で `game_annotation` タブを取得する。
2. 以下の正規化を施して `database/annotation/game_annotation.csv` を上書きする。
   - 文字コード・改行: UTF-8（BOM なし）、LF（`\n`）
   - 各フィールドの前後空白トリム
   - `date` 内の Unicode ハイフン類を ASCII `-` へ正規化
   - `date` 昇順での安定ソート
3. `make annotation-refresh` を実行し、SQLite の `gamehard_annotation` を更新する。
4. `git diff --stat` と変更行のサマリを表示して停止する。
5. **`make dashboard` と `git commit` は自動実行せず**、人間の確認・実行に委ねる。

### `database/annotation/refresh_annotation.py` 改修

- パス解決を `__file__` 基準に変更し、カレントディレクトリ非依存にする。
- CLI オプション（`--csv`, `--db`, `--verbose`）を追加し、デフォルト出力を静穏化する（全件ダンプを廃止）。
- DB 投入前に最低限の構造チェックを実施し、違反時はエラー停止する。
  - 必須ヘッダの存在
  - 実在する `YYYY-MM-DD` 日付
  - `hw` が `database/hard_info.csv` に実在すること
  - `level` が `1〜5` の整数であること
  - `note` が空でないこと
  - 完全重複行が存在しないこと
- 1 トランザクション内で原子的に `DROP TABLE` / `CREATE TABLE` / `INSERT` を実行し、制約を `CHECK(level >= 1 AND level <= 5)` に整理する（`gamehard_annotation` は CSV から完全再生成可能なため、事前の DB バックアップは不要）。
- `tests/test_annotation_storage.py` 等の既存テストとの互換を維持する。

### `Makefile` 更新

- ローカルの `game_annotation.csv` を SQLite DB へ反映する `make annotation-refresh` ターゲットを追加する。

## 廃止・ドキュメント整理

- `database/annotation/check_annotation.py`: **廃止（削除）**。密度チェックは GAS、構造チェックは `refresh_annotation.py` へ移管する。
- `database/annotation/level.md`: 新基準（`level 1: 1 / level 2: 2 / level 3: 3 / level 4: 6 / level 5: 制限なし`、機種×年ごとの個別カウント・GAS 警告運用）に更新する。
- `dashboard/docs/check_annotation.md`: `check_annotation.py` 廃止と GAS 運用に合わせて整理・更新する。

## 実装フェーズの更新対象一覧

### リポジトリ側

- `database/annotation/gas/Code.gs`: 新規作成（GAS カスタムメニュー実装）
- `.agents/skills/annotation-raw/SKILL.md`: 重複チェック廃止・`gsheets` による `candidates` タブ全置換へ改訂
- `.agents/skills/annotation-sync/SKILL.md`: 新規作成（取得・正規化・`make annotation-refresh`・差分表示）
- `database/annotation/refresh_annotation.py`: `__file__` 基準化・CLI 化・静穏化・構造チェック・1TX 更新・`level` 制約整理
- `Makefile`: `annotation-refresh` ターゲット追加
- `database/annotation/check_annotation.py`: 削除
- `database/annotation/level.md`: 新基準へ更新
- `dashboard/docs/check_annotation.md`: 廃止・移管に合わせて整理
- `tests/`: `refresh_annotation.py` の変更に応じたテスト確認・追加（`tests/test_annotation_storage.py`, `tests/test_annotation_search.py` など）

### 手動作業・スプレッドシート側（実装フェーズで対応）

- `candidates` タブの作成、補助列数式の設定
- `game_annotation` タブ `level` 列の条件付き書式範囲を `D2:D` に拡張
- `Level基準` タブを新基準へ更新
- Google Apps Script エディタへ `database/annotation/gas/Code.gs` を手動で貼り付け・保存
- 既存の `20261210` タブは必要に応じてアーカイブまたは整理（削除は人間判断）

## 今回の設計合意に含めない作業

本ドキュメント作成時点では設計方針の合意のみとし、以下は実装フェーズ着手時に行う。

- コード・スキル・`Makefile`・テスト・ドキュメントの変更および `check_annotation.py` の削除
- `game_annotation.csv` および SQLite DB の変更
- 実スプレッドシートへの変更（タブ作成、数式・条件付き書式設定、`Code.gs` 貼り付け）
