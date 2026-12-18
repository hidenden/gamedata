# 週次レポート更新ワークフロー 一気通貫自動化 改造案

## 目的

[famitsu_search.md](./famitsu_search.md) の「将来目標」を実現するため、現在の週次更新フロー（`make weekly-start` → `make weekly-edit` → `/weekly-report-update`）を、**ファミ通記事 URL が未知の状態から AI 記事ドラフト完成（人手レビュー直前）まで安全に一気通貫で実行できる構成**へ発展させる改造案を整理する。

> **安全境界（Human-in-the-loop）**: 記事内容の最終確認、`make weekly-publish`、`git commit / merge / push`、および X 投稿は引き続き人手レビュー後に実行する前提とする。

---

## 現状の課題とボトルネック

現在の運用（[weekly_report_update_guide.md](../weekly_report_update_guide.md)）では、以下の手動ハンドオフがボトルネックになっている。

1. **URL 待ちの手動開始**: `Makefile` / `notebook/report/weekly_start.py` が `URL` を必須引数としており、木曜 22:00 頃に人間が記事を見つけて URL をコピーするまで処理を開始できない。
2. **DB 変更の巻き戻し手段が無い**: `database/update/famitsu.py -c` はリポジトリ外の SQLite DB（`GAMEHARD_DB`）を直接更新するため、フォーマット変更や誤取り込み時に Git でロールバックできない。また `normalize_hw_units()` で未知のハード名が来た場合に `None` キーへ合算される潜在リスクがある。
3. **Marimo 起動のブロッキング**: `make weekly-edit` はフォアグラウンドで待機するため、後続の `/weekly-report-update`（`marimo-pair` 経由のライブ接続）へ自動接続しにくい。
4. **URL の再入力**: `weekly_start.py` に渡した URL を、チャット UI で `/weekly-report-update <URL>` として再度手動入力する必要がある。

---

## 目指す全体フロー

```mermaid
flowchart TD
    A["開始 (URL省略可 / 22:00待機)"] --> B["事前チェック (git clean / DB存在確認)"]
    B --> C["famitsu_search.py で最新記事URL探索"]
    C --> D["SQLite DB バックアップ作成"]
    D --> E["famitsu.py -c で DB 更新 (バリデーション付)"]
    E --> F["report/YYYYMMDD ブランチ作成・切替"]
    F --> G["release_meta.toml 初期化 (source_url 記録)"]
    G --> H["make -C dashboard/ ビルド"]
    H --> I["Marimo バックグラウンド起動 & ヘルスチェック"]
    I --> J["/weekly-report-update 自動実行 (記事・メタドラフト生成)"]
    J --> K["完了通知 → 人手レビュー & make weekly-publish"]

    E -. "異常時" .-> R["DB リストア & 作業ツリー復旧"]
```

---

## 改造領域ごとの詳細案

### 1. DB バックアップ・ロールバック基盤（最優先の安全策）

リポジトリ外の SQLite DB を保護し、万一の異常時に即座に原状復帰できるようにする。

| 対象ファイル | 改造内容 |
| --- | --- |
| `database/update/db_backup.py`（新設） | SQLite 標準の `sqlite3.Connection.backup()` API を用いたオンラインバックアップ／リストアユーティリティを実装する（WAL モードでも整合性を保証）。<br>- 保存先: `<DBディレクトリ>/backups/gamehard_YYYYMMDD_HHMMSS.db`<br>- 世代管理: 直近 N 世代（デフォルト 10 世代）を自動ローテーション<br>- リストア機能: `--latest` または指定ファイルから復元。復元前にも現在 DB の退避コピーを自動作成する。 |
| `database/update/famitsu.py` | - **未知ハード名の検知**: `normalize_hw_units()` で `HW_MAP.get(hw)` が `None` の場合に黙って登録せず `ValueError` で停止する（新ハード発売・表記変更時の DB 汚染防止）。<br>- **件数バリデーション**: 抽出件数 0 件や負数・異常値がある場合にコミット前にエラー停止する。<br>- `-c` 実行前に自動でバックアップを作成するオプション（デフォルト有効、`--no-backup` でスキップ可）。 |
| `Makefile` | `make db-backup` / `make db-restore`（直近バックアップからの復元）を追加する。 |

---

### 2. `weekly_start.py` と `Makefile` への URL 自動探索統合

URL が未確定でも `make weekly-start` を起動できるようにする。

| 対象ファイル | 改造内容 |
| --- | --- |
| `notebook/report/weekly_start.py` | - `url` 引数を任意化（`nargs="?"`）。省略時は `database/update/famitsu_search.py` を呼び出して最新 URL を取得する。<br>- 探索用オプションを追加（`--now`, `--start-time HH:MM`, `--interval`, `--max-attempts`, `--max-pages`）。<br>- **事前チェックの先行実行**: `famitsu_search.py` で長時間待機する前に `ensure_clean_worktree()` と DB パス存在確認を済ませ、待機後の無駄な失敗を防ぐ。<br>- **DB バックアップの実行**: `run_famitsu_update()` の直前にバックアップを取得し、バックアップパスを出力・保持する。<br>- **取得 URL の保存**: 後続の `/weekly-report-update` が引数なしで参照できるよう、`notebook/report/release_meta.toml` に `source_url = "..."` を記録する（`pub_marimo.py` 側では未知キーを無視するか明示的に読み飛ばす）。<br>- **失敗時の復旧ガイド**: DB 更新後に後続ステップ（ブランチ作成・ダッシュボードビルド）で失敗した場合、DB バックアップパスと `make db-restore` コマンドを STDERR に明示する（必要なら `--rollback-on-error` で自動ロールバック）。 |
| `Makefile` | - `weekly-start` の `URL` 必須チェックを外し、`URL` 指定時は従来通り即時実行、省略時は自動探索モード（22:00 待機→探索）で起動する。<br>- 即時探索用の補助引数例: `make weekly-start ARGS="--now"` または `make weekly-wait` ターゲットの追加。 |
| `notebook/report/pub_marimo.py` | `release_meta.toml` に `source_url` キーを追加する場合、読み込み処理に影響が出ないことを確認・対応する。 |

---

### 3. Marimo 起動とライフサイクル管理

`/weekly-report-update` はライブ起動中の Marimo サーバー（`http://localhost:2718`）に `marimo-pair` で接続して計算セルの実数値を参照する設計になっている。一気通貫化には以下の 2 案がある。

#### 案 3-A: バックグラウンド起動＋ヘルスチェック（推奨）
- `notebook/report/weekly_edit.py`（または `weekly_start.py --with-editor`）で `marimo edit --headless --port 2718 --no-token --no-sandbox weekly_report.py` をバックグラウンドプロセスとして起動する。
- `http://localhost:2718` が応答するまでポーリング待機してから次ステップ（AI 記事更新）へ進む。
- PID ファイル（例: `notebook/report/.marimo.pid`、`.gitignore` 対象）で多重起動を防止し、既に起動中ならそのまま再利用する。
- **利点**: 既存の `marimo-pair` / `/weekly-report-update` の仕組みと数値検証の正確性をそのまま維持でき、完了後はそのままブラウザで `http://localhost:2718` を開いてレビューできる。

#### 案 3-B: サーバーレス直接評価
- Marimo サーバーを起動せず、Python で `weekly_report.py` を直接実行・AST 編集する。
- **欠点**: 既存の `marimo-pair` ベースの `/weekly-report-update` を全面書き換えする必要があり、レビュー時のブラウザ確認とも分離するためコスト対効果が低い。

---

### 4. `/weekly-report-update` スキルとオーケストレーション方式

URL 自動探索〜記事ドラフト生成までを誰が駆動するかについて、2 つのオーケストレーション方式が考えられる。

#### 方式 A: エージェント主導型（推奨・低コスト）
木曜 21:50 などにユーザーがチャット UI から 1 コマンド（例: `/weekly-auto`）を指示する方式。

- **改造対象**:
  - `.agents/skills/weekly-report-update/SKILL.md`: URL が引数で渡されなかった場合、`notebook/report/release_meta.toml` の `source_url`（または `database/update/logs/` 最新ログの 1 行目）から自動取得する手順を追加。
  - `.agents/skills/weekly-auto/SKILL.md`（新設、または既存スキルへのモード追加）:
    1. `make weekly-start`（待機＋探索＋DBバックアップ＋DB更新＋ブランチ＋ダッシュボード）を実行
    2. Marimo をバックグラウンド起動（`--headless --port 2718`）し起動確認
    3. `/weekly-report-update` の手順を実行して記事と `release_meta.toml` をドラフト作成
    4. ユーザーへ「レビュー準備完了」と変更サマリー・キャプション候補・X 投稿案を報告
- **メリット**: 現在のエージェント権限・`marimo-pair`・対話修正の流れをそのまま活かせる。追加インフラ不要。
- **デメリット**: ユーザーが事前にチャットを 1 回投げる必要がある。

#### 方式 B: CLI / スケジューラ主導型（完全無人・定時起動）
macOS の `launchd` やターミナルから `make weekly-auto` を定時起動する方式。

- **改造対象**:
  - `notebook/report/weekly_auto.py`（新設）および `Makefile` に `make weekly-auto` を追加。
  - `weekly_start.py` → Marimo ヘッドレス起動 → エージェント CLI の非対話実行（プロンプトで `/weekly-report-update` を指示）→ macOS デスクトップ通知（`osascript -e 'display notification ...'`）で完了を通知。
  - 実行ログを `database/update/logs/workflow_YYYYMMDD.log` 等へ保存。
- **メリット**: 木曜 21:55 に `launchd` で完全自動起動でき、金曜朝に起きたらレビュー待ちの状態になっている。
- **デメリット**: 非対話実行時のエージェント CLI 認証・ツール承認ポリシー・スリープ復帰（`caffeinate` 等）の運用設計が別途必要。

---

### 5. 冪等性と再実行・ロールバック設計

どの段階で失敗しても安全に再実行・原状復帰できる設計とする。

| ステップ | 失敗時の影響範囲 | 復旧・再実行方針 |
| --- | --- | --- |
| 1. `famitsu_search.py` | 副作用なし | 終了コードで原因判別（`1`: 未公開、`2`: 構造異常）。そのまま再実行可。 |
| 2. DB バックアップ & `famitsu.py -c` | 外部 SQLite DB | `INSERT OR REPLACE` で冪等。異常時は `make db-restore` で事前バックアップへ復元。 |
| 3. ブランチ作成・メタ初期化・ダッシュボード | Git ブランチ・作業ファイル | ブランチ既存時は `git switch` で再利用。`release_meta.toml` に既に手書き内容がある場合は誤消去を防ぐガード（`--force-reset-meta` なしなら警告・保持）を検討。 |
| 4. Marimo 起動 & AI 記事更新 | `weekly_report.py`, `release_meta.toml` | Git 差分として管理されるため、`git checkout -- notebook/report/` で即座にやり直し可。 |

あわせて、途中で完全にやり直したい場合の補助コマンドとして `make weekly-rollback`（直近バックアップからの DB リストア＋対象作業ツリーのクリーンアップ案内）を用意すると運用安心感が高い。

---

## 段階的な実装ロードマップ

一度にすべてを作らず、リスクが低く効果の大きい順に 3 ステップで進めるのが現実的である。

### Phase 1: 安全策＋URL 自動探索の統合（最優先）
1. `database/update/db_backup.py` の実装と `Makefile` への `db-backup` / `db-restore` 追加
2. `database/update/famitsu.py` の未知ハード検知・バリデーション強化と自動バックアップ組み込み
3. `notebook/report/weekly_start.py` と `Makefile` の `URL` 省略対応（`famitsu_search.py` 呼び出し、事前クリーンチェック、`source_url` 保存）
4. 単体テストの追加（`tests/test_db_backup.py`, `tests/test_weekly_start.py` 拡張）

### Phase 2: エージェント主導の一気通貫化（方式 A）
1. Marimo バックグラウンド起動＆ヘルスチェック用スクリプト／ターゲットの追加
2. `.agents/skills/weekly-report-update/SKILL.md` の URL 自動補完対応
3. `/weekly-auto` スキルの作成（待機〜記事ドラフト完了まで 1 指示で実行）

### Phase 3: 定時自動実行（方式 B・必要に応じて）
1. `notebook/report/weekly_auto.py` による非対話実行ラッパーとログ出力・macOS 通知
2. macOS `launchd` plist テンプレートと運用ガイドの整備
