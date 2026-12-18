# annotation検索機能

## 目標

annotation DBに対して、イベント名を与えて日付などの関連情報を得るライブラリ関数を設ける。

目的は、特定のイベントやゲームタイトル、ゲームシリーズの発売日から、その前後の販売データを調べることを容易にするためである。

## 課題事項

現在のannotationデータはグラフ表示上の参考情報の位置づけのため、検索のためのキーワードを格納できるようにはなっていない。例えば GTAシリーズを検索するなら、`GTA`, `グランド・セフト・オート`, `グラセフ` など検索キーのバリエーションで探索出来ることが望ましいが、現状はそうなっていない。それも解決したい。

## 解決案

annotation DB (`gamehard_annotation`) に `keywords` カラム（`TEXT` / NULL許容）を追加する。

- `keywords` カラムには検索で引っ掛けたいワードを格納する。
- スプレッドシート上での複数キーワードの区切り文字は `|` とする（例: `GTA|グランド・セフト・オート|グラセフ`）。
- `keywords` カラムの内容は表示対象にはしない。ただし、プログラム側で列を強制除外する保証は行わず、表示処理側で使用しない紳士協定とする。
- CSV読み込み時、`keywords` 列が存在しない旧CSVも後方互換として受け入れ、空欄・空白のみの行と同様に `NULL` として扱う。

## 検索処理・関数仕様

厳密に絞り込むよりは、出来るだけ大きくキーワードで検出する方針とする。

### 実行レイヤー

- SQLite への直接クエリではなく、Polars 層（`load_hard_annotation()` が返すキャッシュ済み `pl.DataFrame` 上）で検索を実行する。
- これにより、ローカル SQLite 環境だけでなく公開ダッシュボードの WASM（Parquet）環境でも同一ロジックで動作する。

### 検索対象とマッチングルール

以下の3カラムに対して部分一致検索を行い、1〜3 の OR 集合を検索結果とする。

1. `note` カラムで部分一致検索
2. `desc` カラムで部分一致検索
3. `keywords` カラムで部分一致検索

表記揺れ・記号・NULL に対しては以下の対策を行う。

- **表記揺れ対策**: 検索クエリ・対象カラムともに Unicode NFKC 正規化＋小文字化（全角英数・記号の半角化、半角カナの全角化、大文字・小文字無視）を適用した上で比較する。
- **記号対策**: 正規表現ではなくリテラル部分一致（`str.contains(..., literal=True)`）を用い、`.` や `!`、`+`、`()` 等の記号が正規表現メタ文字として誤動作しないようにする。
- **NULL対策**: `desc` や `keywords` が `NULL` の行でも条件評価が欠損しないよう `fill_null(False)` で安全に扱う。

### 関数インターフェース案

```python
search_annotation(
    query: str | list[str],
    *,
    hw: str | list[str] | None = None,
    level: int | None = None,
) -> pl.DataFrame
```

- **クエリ (`query`)**: 単一文字列 `str` に加え、複数語 `list[str]` を受け入れる。`list[str]` 指定時はいずれかに一致する OR 検索とする（空白のみの語は無視し、有効な語が無い場合は空の `DataFrame` を返す）。
- **任意フィルタ**:
  - `hw`: 特定機種（または複数機種）で絞り込み可能とする。
  - `level`: 指定した重要度レベル以下（`1 <= level <= 指定値`）で絞り込み可能とする。
- **戻り値**:
  - `pl.DataFrame` を返す（`load_hard_annotation()` のスキーマを保持し、`annotation_date`, `report_date`, `hw`, `note`, `desc`, `level`, `delta_week` 等を含む）。
  - ソート順は `annotation_date` 昇順とする（同一日の順序を安定させるため `level` 昇順・`id` 昇順を副キーとする）。
  - 検索結果が無い場合は、スキーマを保持した空の `pl.DataFrame` を返す。

## 更新対象

- `database/annotation/refresh_annotation.py`: `gamehard_annotation` テーブルへの `keywords` カラム追加、CSV読み込み対応（`keywords` 列欠如・空欄時の `NULL` 補完を含む）
- `src/gamedata/data_source.py`: `TABLE_SCHEMAS["gamehard_annotation"]` への `keywords` 追加、および `SCHEMA_VERSION` の更新
- `src/gamedata/hard_annotation.py`: `_delta_annotation()` の選択列への `keywords` 追加、および検索関数（`search_annotation`）の実装
- `src/gamedata/__init__.py`: 検索関数のエクスポート追加
- `src/gamedata/catalog/`: 関数・データセットカタログへの反映（`functions.py`, `datasets.py` 等）
- `dashboard/`: スキーマ変更に伴う公開用 Parquet・`manifest.json` の再生成（`make -C dashboard`）
- `tests/`: 既存テストのスキーマ追従（`tests/test_annotation_storage.py`, `tests/test_hard_sales2.py` 等）および検索機能のテスト追加

## ここでは不要な作業

- `game_annotation.csv` の変更

現在は原本を Google Spreadsheet で管理しているため、そちらで `keywords` カラムの追加と `keywords` カラムの内容記述を実施する予定。
