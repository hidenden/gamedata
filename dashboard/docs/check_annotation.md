# check_annotation.pyの作成

> **廃止済み（2026-12-29）**: `database/annotation/check_annotation.py` は廃止・削除されました。
> - **レベル密度チェック（警告のみ）**: Google スプレッドシートの GAS（`database/annotation/gas/Code.gs`、`L1:1 / L2:2 / L3:3 / L4:6 / L5:制限なし`）へ移管。
> - **構造チェック（DB反映時エラー停止）**: `database/annotation/refresh_annotation.py`（`make annotation-refresh`）へ移管。
> - 詳細は `docs/design/annotation_workflow.md` を参照してください。

以下は当時の仕様記録です。

game_annotation.csvに定義されたlevel値が想定の範囲に収まっているかどうか､チェックするための
pythonスクリプトを作成する｡

## ファイル名

database/annotation/check_annotation.py

## 機能概要

引数なしで実行すると､カレントディレクトリの game_annotation.csvを読み込み level値の出現頻度検査を行う｡

## 出現頻度検査

各ハードウェア毎にannotationのレベル値の数が適正かどうかチェックし､
NGの場合は､機種と問題事項を報告する｡

- 1以下の件数: 同じ年に3件まではOK.それ以上はNG
- 2以下の件数: 同じ年に6件まではOK.それ以上はNG
- 3以下の件数: 同じ年に12件まではOK.同じ月に2件まではOK.それ以上はNG
- 4以下の件数: 同じ年に24件まではOK.同じ月に3件まではOK.それ以上はNG
- 5以下の件数: 件数制限なし

なお､上記の出現件数の計上は､ハードウェア毎である｡異なるハードウェアのannotationは合算しない｡

## --lowオプション

--lowオプションを指定すると､annotationの件数が過小になっているか検査する｡

- 1以下の件数: 同じ年に0件なら警告
- 2以下の件数: 同じ年に2件未満なら警告
- 3以下の件数: 同じ年に4件未満なら警告


