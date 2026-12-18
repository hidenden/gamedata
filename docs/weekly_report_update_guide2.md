# weekly_report のアップデート手順

毎週のレポート更新は、リポジトリルートの `Makefile`（ロジック自動化）と `/weekly-auto`・`/weekly-report-update` スキル（一気通貫準備・AI 記事執筆・ドラフト作成）を組み合わせて行います。
**記事内容の確認・修正**と**最終の Git マージ・デプロイ確認・X 投稿**は人手で行います。

> **Note:** 集計日は DB（`gamehard_weekly`）の最新 `report_date` から自動取得されるため、事前の日付更新やプレースホルダ作成は不要です。
> また、ファミ通の週販記事 URL が未確定の状態でも、`/weekly-auto` または `make weekly-start` から自動探索で作業を開始できます。

---

## 全体フロー

### おすすめ: エージェント一気通貫フロー（Phase 1〜2 を 1 指示で実行）

1. **準備〜記事ドラフト生成**（チャット 1 指示）: `/weekly-auto`（または `/weekly-auto --now`）
2. **【人手】記事・メタデータレビュー**: ブラウザで `http://localhost:2718/` と `release_meta.toml` を確認・修正
3. **成果物の一括生成**（コマンド 1 発）: `make weekly-publish`（終わったら `make weekly-edit-stop`）
4. **【人手】最終確認・マージ・広報**: `commit` / `merge` / `push` → デプロイ確認 → X 投稿

### ステップ別実行（従来どおり個別に進める場合）

1. **データ取り込み＆準備**: `make weekly-start`（URL 省略で自動探索／`URL=...` 指定も可）
2. **記事生成＆人手レビュー**: `make weekly-edit`（または `make weekly-edit-bg`）→ `/weekly-report-update` → レビュー・修正
3. **成果物の一括生成**: `make weekly-publish`
4. **最終確認・マージ・広報**: `commit` / `merge` / `push` → デプロイ確認 → X 投稿

---

## 一気通貫モード: `/weekly-auto`（Phase 1〜2 自動実行）

Agent（Antigravity / Codex）のチャット UI で、状況に応じて以下のいずれかを 1 回送信します。

- **木曜 22:00 前に待機開始する場合（デフォルト）**
  ```text
  /weekly-auto
  ```
- **木曜 22:00 以降や金曜朝に、待たずに今すぐ探索する場合**
  ```text
  /weekly-auto --now
  ```
- **ファミ通 URL が既にわかっている場合**
  ```text
  /weekly-auto https://www.famitsu.com/article/202612/XXXXX
  ```

特定のトピックを記事に含めたい場合は、続けて 1〜2 行添えます。

### 自動実行される処理

1. `make weekly-start` を実行（事前チェック → URL 自動探索 → DB バックアップ → DB 更新 → `report/YYYYMMDD` ブランチ作成・切替 → `release_meta.toml` 初期化・`source_url` 記録 → ダッシュボード更新）
2. `make weekly-edit-bg` で Marimo サーバーをバックグラウンド起動（`http://localhost:2718`、既に起動中なら再利用）
3. `/weekly-report-update` の手順で全 Markdown セルの記事更新、重複削減、文字数・52週予測チェック、`release_meta.toml` のキャプション・X 投稿ドラフト作成を実行
4. **人手レビューゲートで停止**（`make weekly-publish` や Git `commit / merge / push` は実行せず、変更サマリー・キャプション候補 3 案・X 投稿案を報告）

完了後は Marimo サーバーがそのまま起動しているため、ブラウザで `http://localhost:2718/` を開いてそのまま [Phase 2-3: 【人手】記事とメタデータの確認・修正](#3-人手記事とメタデータの確認修正) へ進めます。

---

## Phase 1: データ取り込み＆作業準備（個別実行する場合）

### 実行パターン

- **パターン A: URL 未確定のまま 22:00 公開を待って自動実行する（木曜夜）**

  ```shell
  make weekly-start
  ```

  現在時刻が 22:00 より前なら 22:00 まで待機し、ファミ通の新着記事一覧から最新の「ソフト＆ハード週間販売数」記事を自動で探索して取り込みます。

- **パターン B: 待機せず今すぐ自動探索する（木曜 22:00 以降や金曜朝など）**

  ```shell
  make weekly-start ARGS="--now -v"
  ```

- **パターン C: 従来通り URL を直接指定して実行する**

  ```shell
  make weekly-start URL="https://www.famitsu.com/article/202612/XXXXX"
  ```

### 自動実行される処理

このコマンドで以下が順に自動実行されます：

1. **事前チェック（待機の前に実行）**
   - 未コミット変更がないかチェック（安全停止）
   - `GAMEHARD_DB`（未設定時は既定パス）の SQLite ファイル存在確認
2. **最新週販記事 URL の自動探索（`URL` 省略時のみ）**
   - `database/update/famitsu_search.py` が新着記事一覧を巡回し、記事本文（ハード販売数・集計期間）を検証した上で、DB の最新 `report_date` より新しい週販記事 URL を特定します（最大 10 回・3 分間隔でリトライ）。
3. **SQLite DB の自動バックアップ**
   - `database/update/db_backup.py` により、更新直前の DB をオンラインバックアップします（保存先: `<DBディレクトリ>/backups/gamehard_YYYYMMDD_HHMMSS.db`、直近 10 世代を自動保持）。
4. **DB 更新（バリデーション付き）**
   - `database/update/famitsu.py -c <URL>` で SQLite DB へ週販データを登録します。
   - 未知のハード名や不正な台数、フォーマット変更を検知した場合はコミット前に停止します。原因調査・`famitsu.py` 修正後に再実行してください。
5. **作業ブランチの作成・切り替え**
   - DB の最新集計日 `YYYYMMDD` を取得し、`master` から `report/YYYYMMDD` ブランチを作成（既存なら切り替え）します。
6. **メタデータ初期化と `source_url` 記録**
   - `notebook/report/release_meta.toml` の `caption` / `x_post` を空テンプレートへリセットし、取り込んだファミ通記事 URL を `source_url` に自動記録します。
7. **ダッシュボード資材の更新**
   - `make -C dashboard/` を実行してダッシュボードのデプロイ資材を更新します。

> **障害時のロールバック:** DB 更新後に後続ステップ（ブランチ作成・ダッシュボードビルド等）で失敗した場合は、STDERR にバックアップパスと `make db-restore` の復旧手順が表示されます。失敗時に自動で DB を巻き戻したい場合は `make weekly-start ARGS="--rollback-on-error"` を使用してください。

---

## Phase 2: 記事生成 ＆ 人手による確認・修正

### 1. Marimo エディタの起動（個別実行する場合）

- **バックグラウンド起動（推奨・ヘルスチェック付き）**
  ```shell
  make weekly-edit-bg
  ```
- **フォアグラウンド起動（従来方式）**
  ```shell
  make weekly-edit
  ```

ブラウザで `http://localhost:2718/` を開き、最新データがグラフや表に反映されていることを確認します。

### 2. AI による記事・メタデータドラフト生成（個別実行する場合）

Agent（Antigravity / Codex）のチャット UI で、以下を 1 回送信します（接続と記事更新、重複表現の削減、`release_meta.toml` のドラフト作成まで一括で実行されます）。

```text
/weekly-report-update
```

> URL を省略した場合、`notebook/report/release_meta.toml` の `source_url`（未設定時は `database/update/logs/` の最新ログ先頭行）から自動でファミ通記事 URL を読み取ります。別 URL を指定したい場合は `/weekly-report-update https://www.famitsu.com/article/...` のように明示できます。

特定のトピックを記事に含めたい場合は、続けて 1〜2 行添えます。

### 3. 【人手】記事とメタデータの確認・修正

1. ブラウザ上の `weekly_report.py`（`http://localhost:2718/`）で生成された全記事をレビューし、必要に応じてブラウザ上または AI への追加指示で修正・保存します。
2. `notebook/report/release_meta.toml` を開き、AI がドラフトした `caption`（10〜15文字前後）と `x_post`（X 投稿本文）を確認・編集します。
3. バックグラウンドで起動した Marimo サーバーは、レビュー完了後に `make weekly-edit-stop` で停止できます。

---

## Phase 3: 成果物の一括生成

記事と `notebook/report/release_meta.toml` が確定したら、以下を実行します。

```shell
make weekly-publish
```

このコマンド（`notebook/report/pub_marimo.py`）で以下が冪等に一括実行されます：

1. **SNS カード用 PNG 生成**: `public/YYYY/weekly_report_YYYYMMDD.png`
2. **静的 HTML 生成**: `public/YYYY/weekly_report_YYYYMMDD.html`（タイトル・OGP/Twitter Card・CSS 埋め込み済み）
3. **`public/index.html` 更新**: 対象日のリンク行を追加（またはキャプション変更時に上書き、年跨ぎ時は新年セクションを自動作成）
4. **`notebook/report/post_memo.txt` 更新＆文字数チェック**: X 投稿原稿を先頭へ反映し、X の加重文字数（上限 280）を表示（超過時は `WARNING` を出力）

> キャプションや X 投稿文を直した場合は、何度でも `make weekly-publish` を再実行できます（HTML や PNG の再生成を省きたい場合は `uv run notebook/report/pub_marimo.py --skip-html --skip-png` で高速更新できます）。

---

## Phase 4: 最終確認・マージ・広報（人手）

### 1. 差分確認と commit / push

`git status` / `git diff` および生成された HTML・PNG を確認し、`report/YYYYMMDD` ブランチへ全て commit & push します。

### 2. マージとデプロイ

以下の順で 2 回マージ＆push します。

- `report/YYYYMMDD` → `master` へマージ & push
- `master` → `pub` へマージ & push

`pub` が更新されると GitHub から Netlify へ自動デプロイされます。

### 3. デプロイ確認と X 投稿

- https://gamehardrecord.netlify.app/ を開き、最新レポートへのリンクとキャプションが追加されていることを確認します。
- https://gamehardrecord.netlify.app/YYYY/weekly_report_YYYYMMDD.html を開き、内容が一致していることを確認します。
- `notebook/report/post_memo.txt` 先頭の投稿文を X へコピペして投稿し、プロフィールに固定表示します。

---

## 補足・チートシート

- **バックグラウンド Marimo サーバーの管理**:
  - 起動（既に起動中なら再利用）: `make weekly-edit-bg`
  - 状態確認: `uv run notebook/report/weekly_edit.py status`
  - 停止: `make weekly-edit-stop`
- **DB の手動バックアップ・リストア**:
  - バックアップ作成: `make db-backup`
  - 最新バックアップから復元（復元前に現在 DB の退避コピーも自動作成）: `make db-restore`
  - バックアップ一覧の確認: `uv run database/update/db_backup.py list`
- **URL 探索のみ単体で試す**:
  - `uv run database/update/famitsu_search.py --now -v`
- **`weekly-start` の主な追加オプション（`ARGS="..."` で渡す）**:
  - 開始時刻の変更: `make weekly-start ARGS="-t 22:05 -v"`
  - 即時探索＋失敗時自動ロールバック: `make weekly-start ARGS="--now --rollback-on-error"`
- **過去の集計日を再生成したい場合**:
  - 一時的に環境変数で指定: `REPORT_DATE=2026-11-22 make weekly-publish`
  - または `notebook/report/release_meta.toml` の `date = "2026-11-22"` を設定
- **単体テストの実行**:
  - `make test`
- **ダッシュボードのみ再ビルド**:
  - `make dashboard`
