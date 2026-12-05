# weekly_reportのアップデート手順

## 次の集計日の特定

ファミ通の次の週販集計日を特定します｡
一般に次の集計日は前回の集計日の次の日曜日です｡
稀に2週合算となり集計がスキップする場合もあります｡その場合は
前回の集計ページの下部に次回の集計日について注意事項が書かれています｡

ここでは説明のために次回集計日が「YYYY/MM/DD」と決まったと仮定します｡

## ブランチの作成

mainから `report/YYYYMMDD` というブランチを引き出し､このブランチで週報の更新作業をします｡

## 事前の更新

ファミ通の週販レポートが発表される前に行う作業です｡

### notebook/report/report_config.py更新

the_dateに設定するdatetimeの引数を YYYY, MM, DDに変更します｡
この日付が weekly_report.pyが「最新」と認識する日付になります｡

```python
    the_date = datetime(2026, 11, 29)
```

### public/index.htmlに行追加

YYYY-MM-DDのレポートのためのリンク業を追加します｡

レポートHTMLは  YYYY/weekly_report_YYYYMMDD.html の名前で､
格納されるので､リンクと書いておきます｡
ただし､この時点ではアンカーの本文は日付だけで､説明文は書けません

```HTML
例
  <li><a href="2026/weekly_report_20261129.html">2026.11.29 </a></li>
```

### notebook/report/post_memo.txtの準備

このファイルの内容は､そのままコピペしてXへの投稿に使用します｡

YYYY-MM-DDのレポートのため､過去の記載を複製し､
日付とリンクをYYYY-MM-DD用に更新します｡

本文の記事はまだ内容が書けないので削除だけしておきます｡

### notebook/report/post_memo.txtの準備

このファイルの内容は､そのままコピペしてXへの投稿に使用します｡

YYYY-MM-DDのレポートのため､過去の記載を複製し､
日付とリンクをYYYY-MM-DD用に更新します｡

本文の記事はまだ内容が書けないので削除だけしておきます｡

## データの更新

### ファミ通の週販ページのURLの把握

毎週木曜日の22時頃にファミ通の新しい週販集計ページが追加されます｡
Xのポストなどを監視し､最新の週販ページのURLを得ます｡

### データベースへの登録

データベースへの登録は famitsu.py を使用します

```shell
cd database/update
uv run famitsu.py -c ファミ通の週販ページURL
```

ファミ通側のミスや､フォーマット変更が稀に発生し､
famitsu.pyがエラーになることがあります｡
その場合は一旦作業を止めて､原因調査し､famitsu.py修正の上､
再実行で登録します｡

### prompts.mdの準備

このファイルには後ほどLLMによって記事を更新するためのスキル呼び出しのプロンプトを記載しています｡
以下の情報を更新します｡

- ファミ通の週販レポートのURLを更新
- 特に記事に含めたい分析や情報を追記

## weekly_report.pyの更新

### weekly_report.pyの実行

ターミナルで以下を実行して weekly_report.pyをmarimoで実行します｡

```shell
cd notebook/report
uv run marimo edit --no-token --no-sandbox  weekly_report.py
```

ブラウザで http://localhost:2718/ に接続すると､
weekly_report.pyのmarimo notebook の画面が開きます｡
全体を実行して､先ほどfamitsu.pyで登録した最新のデータが､
グラフや表に反映されていることを確認します｡

### marimo-pairでの接続

Agent(Antigravity(Neon) or Codex)のchat UIで marimo-pariスキルを呼び出し､
LLMと weekly_report.pyを接続します｡

```
/marimo-pair http://localhost:2718/ に接続 weekly_report.pyとセッション確立
```

### 記事更新依頼

セッションが確立したら､ `prompt.md` に記載されてる､
**/weekly-report-update** スキル呼び出しのプロンプトを
Chat UIにコピペします｡

これで記事の更新が開始されるので､完了まで待ちます｡(10分~20分)

## 記事の確認と更新 (必要があれば)

LLMが更新した記事の内容レビューを実施します｡
追加､更新の必要がある場合は､そのままLLMに marimo-pair経由の更新を依頼してもいいですし､
ブラウザ上で weekly_report.pyを人手で修正しても構いません｡

## レポート更新の後作業

### SNSのカード用画像の格納

weekly_report.pyの セル:weekly_sales_trend_2 が生成したグラフ画像を
PNG型式で保存し､ `public/YYYY/weekly_report_YYYYMMDD.png` の
名前で保存します｡

### SNSカード用の説明の更新 (report_config.py)

### notebook/report/report_config.py更新

今週のレポートを要約した1行のキャプションを考えます｡
文字数は10文字から15文字前後です｡

1行キャプションを report_config.pyの return値のdescriptionに記載します｡

```python
例
    return {
        "date": the_date,
        "year": the_date.year,
        "large": True,
        "description": f"ここにキャプションを書く:{date_str}ハード週販レポート",
    }
```

### キャプションを index.htmlにも挿入

public/index.htmlに挿入しておいた､最新レポートへのリンクの
アンカー本文にキャプションを挿入します｡

```HTML
例
  <li><a href="2026/weekly_report_20261129.html">ここにキャプションを書く 2026.11.29 </a></li>
```

### X投稿原稿作成

投稿用に今週のレポートの要約を作成します｡
要約の長さは､リンクや､冒頭のタイトル文も含めて
Xの投稿可能な文字列に収まる必要があります｡

post_memo.txt の､今週用の投稿記事のプレースホルダに､
投稿用の要約を挿入します｡

これは後ほど､そのままXにコピペして投稿されます｡

## デプロイ作業

### 静的レポートの生成

修正された weekly_report.pyを保存後､以下のコマンドを実行します｡

```shell
cd notebook/report
uv run pub_marimo.py
```

このコマンドにより､ weekly_report.pyがHTMLにexportされ､
public/YYYY/weekly_report_YYYYMMDD.html に格納されます｡

### dashboard用の更新

データベースが更新されているため､以下のコマンドでダッシュボードの
デプロイ資材を更新します｡

```shell
make -C dashboard/
```

### 修正のcommit/push

変更されたファイル､追加ファイル(HTML, PNG)を全て commitします｡
commit後に originへpushします｡

### 修正のmerge

以下の手順で2回マージを行います｡

- report/YYYYMMDD -> master へマージ and push
- master -> pub へマージ and push

pubが更新されると､自動的にgithubからnetlifyに更新ファイルが転送されます｡
実質的にデプロイ完了です｡

## デプロイ確認と広報

### デプロイ確認

‐ https://gamehardrecord.netlify.app/ を開き最新の集計レポートへのリンクが追加されていることを確認します｡
- https://gamehardrecord.netlify.app/YYYY/weekly_report_YYYYMMDD.html にアクセスし､ページが存在していることと､ページの内容が最新のweekly_report.pyと一致していることを確認します｡

### Xに投稿

post_memo.txt に準備しておいた投稿記事をコピペでXに投稿します｡
もし､文字数が超過している場合は適宜編集して文字数制限内に収まるよう､
その場で修正します｡

Xに投稿後､そのポスト記事をプロフィールに固定表示にします｡


以上で､更新作業完了です｡



