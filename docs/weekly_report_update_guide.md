# weekly_report のアップデート手順

毎週のレポート更新は、リポジトリルートの `Makefile`（ロジック自動化）と `/weekly-report-update` スキル（AI 記事執筆・ドラフト作成）を組み合わせて行います。
**記事内容の確認・修正**と**最終の Git マージ・デプロイ確認・X 投稿**は人手で行います。

> **Note:** 集計日は DB（`gamehard_weekly`）の最新 `report_date` から自動取得されるため、事前の日付更新やプレースホルダ作成は不要です。

---

## 全体フロー（4フェーズ）

1. **データ取り込み＆準備**（コマンド1発）: `make weekly-start URL=...`
2. **記事生成＆人手レビュー**（AI + 人手）: `make weekly-edit` → `/weekly-report-update <URL>` → レビュー・修正
3. **成果物の一括生成**（コマンド1発）: `make weekly-publish`
4. **最終確認・マージ・広報**（人手）: `commit` / `merge` / `push` → デプロイ確認 → X 投稿

---

## Phase 1: データ取り込み＆作業準備

毎週木曜 22時頃に公開されるファミ通の週販記事 URL を取得したら、リポジトリルートで以下を実行します。

```shell
make weekly-start URL="https://www.famitsu.com/article/202612/XXXXX"
```

このコマンドで以下が自動実行されます：

1. 未コミット変更がないかチェック（安全停止）
2. `database/update/famitsu.py -c <URL>` で SQLite DB へ週販データを登録
   - ファミ通側のフォーマット変更等でエラーが出た場合はここで停止します。原因調査・`famitsu.py` 修正後に再実行してください。
3. DB の最新集計日 `YYYYMMDD` を取得し、`master` から `report/YYYYMMDD` ブランチを作成（既存なら切り替え）
4. `notebook/report/release_meta.toml` の `caption` / `x_post` を空テンプレートへリセット
5. `make -C dashboard/` を実行してダッシュボードのデプロイ資材を更新

---

## Phase 2: 記事生成 ＆ 人手による確認・修正

### 1. Marimo エディタの起動

```shell
make weekly-edit
```

ブラウザで `http://localhost:2718/` が開きます。最新データがグラフや表に反映されていることを確認します。

### 2. AI による記事・メタデータドラフト生成

Agent（Antigravity / Codex）のチャット UI で、以下を1回送信します（接続と記事更新、重複表現の削減、`release_meta.toml` のドラフト作成まで一括で実行されます）。

```text
/weekly-report-update https://www.famitsu.com/article/202612/XXXXX
```

特定のトピックを記事に含めたい場合は、続けて1〜2行添えます。

### 3. 【人手】記事とメタデータの確認・修正

1. ブラウザ上の `weekly_report.py` で生成された全記事をレビューし、必要に応じてブラウザ上または AI への追加指示で修正・保存します。
2. `notebook/report/release_meta.toml` を開き、AI がドラフトした `caption`（10〜15文字前後）と `x_post`（X 投稿本文）を確認・編集します。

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

以下の順で2回マージ＆push します。

- `report/YYYYMMDD` → `master` へマージ & push
- `master` → `pub` へマージ & push

`pub` が更新されると GitHub から Netlify へ自動デプロイされます。

### 3. デプロイ確認と X 投稿

- https://gamehardrecord.netlify.app/ を開き、最新レポートへのリンクとキャプションが追加されていることを確認します。
- https://gamehardrecord.netlify.app/YYYY/weekly_report_YYYYMMDD.html を開き、内容が一致していることを確認します。
- `notebook/report/post_memo.txt` 先頭の投稿文を X へコピペして投稿し、プロフィールに固定表示します。

---

## 補足・チートシート

- **過去の集計日を再生成したい場合**:
  - 一時的に環境変数で指定: `REPORT_DATE=2026-11-22 make weekly-publish`
  - または `notebook/report/release_meta.toml` の `date = "2026-11-22"` を設定
- **単体テストの実行**:
  - `make test`
- **ダッシュボードのみ再ビルド**:
  - `make dashboard`
