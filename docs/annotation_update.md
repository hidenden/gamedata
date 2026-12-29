# annotation DB のアップデート手順

アノテーションデータ（SQLite テーブル `gamehard_annotation`）の更新は、**Google スプレッドシートをマスター**とし、Antigravity スキル（`/annotation-raw` / `/annotation-sync`）・Google Sheets の GAS メニュー・`make annotation-refresh` を組み合わせて行います。

- **マスタースプレッドシート（`game_annotation`）**: https://docs.google.com/spreadsheets/d/1sNq9UXPHPsEfwqhP8IXWReKJMN8xARO7PrMMy45s9Ko/edit
  - スプレッドシート ID: `1sNq9UXPHPsEfwqhP8IXWReKJMN8xARO7PrMMy45s9Ko`
- **関連設計書**: [annotation_workflow.md](design/annotation_workflow.md)
- **レベル基準**: [level.md](../database/annotation/level.md)

> **Note:** スプレッドシートとの通信には Antigravity プラグイン付属の `gsheets` CLI を使用するため、追加の Google API 認証設定は不要です。**`make dashboard` と Git 操作（commit / push）は人手で行います。**

---

## 全体フロー（4フェーズ）

1. **候補収集・シート投入**（Antigravity）: `/annotation-raw`
2. **トリアージ＆マージ**（人手 + GAS）: `candidates` タブで `level` 1〜5 付与 → **「アノテーション → 候補をマージ＆ソート」**
3. **ローカル CSV・SQLite DB 同期**（Antigravity）: `/annotation-sync`
4. **差分確認・Dashboard 反映・コミット**（人手）: `make dashboard`（必要時）→ `git commit`

```mermaid
flowchart LR
    P1["Phase 1: /annotation-raw"] -->|"candidates!A2:H 全置換"| P2["Phase 2: Sheets + GAS マージ"]
    P2 -->|"game_annotation タブ確定"| P3["Phase 3: /annotation-sync"]
    P3 -->|"CSV正規化 + SQLite更新"| P4["Phase 4: 確認 / dashboard / commit"]
```

---

## Phase 1: 候補収集・`candidates` タブへの投入

Antigravity のチャット UI で以下を送信します。

```text
/annotation-raw
```

自動で以下が実行されます：

1. **`database/annotation/collect_raw.py collect`** で 4Gamer（`4gamer.net`）とファミ通（`famitsu.com`）から、実行日基準で**今月・来月の確定発売日**（`YYYY-MM-DD`）を並列収集・統合
   - 対象ハード: `NS2`, `NSW`, `PS5`, `PS4`, `XSX`
   - 区分: パッケージ新作は `level = 6`、DL 専売・DLC・拡張パックは `level = 7`（廉価版・ハード同梱版は除外）
   - ソース間で発売日・表記・販売形態が不一致の場合は **4Gamer を優先**
   - **マスターとの重複チェックは行わず**、`database/annotation/raw/YYYYMMDD.csv`（gitignored）と AI レビュー用 JSON を出力
2. **AI が品質仕上げ（`note` / `keywords` 補完・近接重複確認）** を行い、`collect_raw.py finalize` で CSV を再検証して `gsheets` バッチ JSON を生成
   - 収集のみ通常ターミナルで試したい場合は `make annotation-collect` を実行できる
3. `gsheets` CLI でスプレッドシートの `candidates` タブ（`A2:H`）を全置換
   - `I` 列の動的数式（`I1`）は保護され、`game_annotation` タブと照合して **`既存` / `日付違い` / `新規`** が自動表示される

完了レポートで、収録件数（`level` 別・`hw` 別）、`status` の内訳、4Gamer / ファミ通の発売日不一致タイトルを確認します。

> **安全境界:** `/annotation-raw` は `database/annotation/game_annotation.csv`・`game_annotation` タブ・SQLite DB・Git を一切変更しません。

---

## Phase 2: 【人手 + GAS】スプレッドシート上でレビュー・マージ

### 1. 候補のレビューと編集

スプレッドシートの **`candidates` タブ** を開き、`status` 列（`新規` / `日付違い` / `既存`）・`pub`・`URL` を参考に編集します。

- 取り込みたい行の **`level` を `6` / `7` から `1〜5` に変更** する
- 必要に応じて `note`（グラフ表示用の短い名前）、`desc`（正式名称・補足）、`keywords`（`|` 区切りの検索別名）を整える
- ハードウェア関連ニュースや Nintendo Direct 等、発売スケジュールに載らないイベントは **`game_annotation` タブへ直接追記** することも可能

### 2. GAS カスタムメニューの操作

上部メニューの **「アノテーション」** から以下を実行します（実装: `database/annotation/gas/Code.gs`）。

| メニュー項目 | 動作 |
| --- | --- |
| **候補をマージ＆ソート** | `candidates` タブから `level` が **`1〜5`** の行だけを処理し、`game_annotation` タブを `date` 昇順で安定ソートする。完全重複（同 `date`・`hw`・タイトル一致）はスキップ、発売日変更（同 `hw`・タイトル一致で `date` 違い）は確認ダイアログ後に既存行を更新、新規はマスター6列を追記する。処理済み行のみ `candidates` から削除され、未採用行（`6` / `7` 等）は残る。完了時に処理件数と影響年の密度警告を表示する。 |
| **レベル密度チェック（警告）** | `game_annotation` タブ全体の構造異常（日付不正、空 `hw` / `note`、`level` 範囲外、完全重複）と、機種×年ごとの個別カウント上限超過（`L1:1 / L2:2 / L3:3 / L4:6 / L5:制限なし`）をダイアログ表示する。**警告のみでブロックはしない。** |
| **candidates を全クリア** | 確認ダイアログのうえ、`candidates` タブの `A2:H` を一括クリアする（1行目ヘッダーと `I` 列の数式は保持）。 |

---

## Phase 3: ローカル CSV・SQLite DB への同期

スプレッドシート側の編集が終わったら、Antigravity のチャット UI で以下を送信します。

```text
/annotation-sync
```

自動で以下が実行されます：

1. `gsheets` CLI で `game_annotation` タブを CSV として一時エクスポート
2. 正規化（マスター6列 `date,hw,note,level,desc,keywords` のみ抽出、空行除去、前後空白トリム、Unicode ハイフン正規化、`date` 昇順安定ソート）
3. **上書き前に構造チェックを実施**（必須列、実在 `YYYY-MM-DD` 日付、`database/hard_info.csv` に存在する `hw`、空 `note` 禁止、`level` が `1〜5` の整数、完全重複なし）
   - 異常があれば `database/annotation/game_annotation.csv` と SQLite を一切変更せず停止するので、スプレッドシート側を修正して再実行する
4. `database/annotation/game_annotation.csv` を UTF-8（BOM なし）・LF 改行で上書き
5. `make annotation-refresh` を実行し、1 トランザクション内で原子的に SQLite（`gamehard_annotation` テーブル）を再生成
6. `git diff --stat` および追加・削除・変更行の差分サマリを表示して停止

> **安全境界:** `/annotation-sync` は Google スプレッドシートの編集、`make dashboard`、Git 操作（add / commit / push）を行いません。

---

## Phase 4: 【人手】最終確認・Dashboard 反映・コミット

1. `/annotation-sync` が報告した差分サマリ（意図しない削除行や省略記号付き `note` 等がないか）を確認する
2. 公開ダッシュボード用 Parquet を更新する場合は、リポジトリルートで以下を実行する

   ```shell
   make dashboard
   ```

3. 変更をコミットする（`make dashboard` を実行した場合は生成物も含める）

   ```shell
   git add database/annotation/game_annotation.csv
   git commit -m "Update annotation data"
   ```

---

## 通常ターミナルでの個別操作（`make annotation-refresh`）

`gsheets` CLI は Antigravity 環境専用の PATH で動作するため、通常ターミナルから直接 Sheets 同期はできません。一方、ローカルの `database/annotation/game_annotation.csv` を直接編集した後に SQLite DB だけ再反映したい場合は、通常ターミナルから以下を実行できます。

```shell
# 既定パス（database/annotation/game_annotation.csv -> GAMEHARD_DB）
make annotation-refresh

# 任意の CSV / DB を指定して詳細ログ付きで実行
uv run database/annotation/refresh_annotation.py --csv path/to/file.csv --db path/to/db.sqlite -v
```

- 投入前の構造チェックに失敗した場合、既存テーブルはロールバックで保護されます。
- 従来の `database/annotation/check_annotation.py` は廃止済みです（密度チェックは GAS、構造チェックは `refresh_annotation.py` が担当）。

---

## メンテナンス・トラブルシューティング

### `Code.gs` を更新したとき

`database/annotation/gas/Code.gs` を変更した場合は、`gsheets` CLI では反映できないため、以下を手動で行います。

1. マスタースプレッドシートで **「拡張機能 → Apps Script」** を開く
2. `database/annotation/gas/Code.gs` の内容をすべてコピーして貼り付け、保存（`Cmd+S`）する
3. スプレッドシートのタブを再読み込みする（承認ダイアログが出た場合は許可する）

### よくあるエラー・警告

| 症状 | 対処 |
| --- | --- |
| `/annotation-sync` が構造チェックで停止する | 表示された行番号とエラー内容（不正日付、未知 `hw`、空 `note`、`level` が 1〜5 外、完全重複）をスプレッドシートの `game_annotation` タブで修正し、再度 `/annotation-sync` を実行する |
| GAS の密度チェックで警告が出る | 警告のみのため DB 反映はブロックされない。グラフの表示バランスを見て、必要に応じて対象機種・年の `level` を調整する |
| `candidates` の `I` 列（`status`）がずれた・空欄になった | 誤って `I1` を消していないか確認する（通常の `candidates` 全クリアや `/annotation-raw` では `A2:H` のみ操作するため保持される） |
| 過去の `raw/YYYYMMDD.csv` だけ残っている | `database/annotation/raw/` は `.gitignore` 対象のため、リポジトリにはコミットされない。不要ならローカルで削除して問題ない |
