"""Curated semantics; column names are scoped to their output dataset."""

from copy import deepcopy

from .models import record


def column(dtype, summary, **fields):
    return {"dtype": dtype, "summary": summary, **fields}


SALES_COLUMNS = {
    "weekly_id": column("String", "週次レコードID"),
    "begin_date": column("Date", "集計開始日（report_date - (period_date - 1)日）"),
    "end_date": column("Date", "集計終了日。report_dateと同じ"),
    "report_date": column("Date", "集計期間の末日。通常日曜日。公表日時ではない"),
    "period_date": column("Int16", "集計日数。通常7日、14日の場合もある", unit="日"),
    "hw": column("String", "ハード識別子。hard_info.idに対応"),
    "units": column(
        "Int64",
        "補正済み販売台数。売上金額ではない",
        unit="台",
        calculation="gamehard_weekly.units + adjust_units",
        aggregation="重複しない機種・期間でsum可能",
        caveats=["adjust_unitsを再加算しない", "欠測は販売ゼロを意味しない"],
    ),
    "adjust_units": column("Int64", "unitsに既に含まれる補正値", unit="台"),
    "year": column("Int16", "report_dateの暦年"),
    "month": column("Int16", "report_dateの月（1〜12）"),
    "mday": column("Int16", "report_dateの日"),
    "week": column("Int16", "(report_dateの日 - 1) // 7 + 1。ISO週番号ではない"),
    "delta_day": column("Int32", "report_dateと発売日の差（日数）", unit="日"),
    "delta_week": column("Int32", "delta_day // 7。0始まりの経過週", unit="週"),
    "delta_month": column("Int16", "発売月との暦月差。0始まり"),
    "delta_year": column("Int16", "report_dateの年 - 発売年。満年数ではない"),
    "avg_units": column(
        "Int64", "補正済みunits // period_date（整数除算）", unit="台/日"
    ),
    "sum_units": column(
        "Int64",
        "DB収録履歴におけるハード別累計販売台数",
        unit="台",
        calculation="ハード別にreport_date昇順で補正済みunitsを累積",
        aggregation="時系列方向にsumしない。対象の最終日を選ぶ",
        caveats=[
            "期間抽出しても起点は変わらない",
            "収録開始前を含む生涯累計かは別途確認",
        ],
    ),
    "launch_date": column("Date", "ハードの発売日"),
    "maker_name": column("String", "メーカー名"),
    "full_name": column("String", "ハードの正式名称"),
    "q_num": column("Int8", "暦年の四半期番号（1〜4）"),
    "fiscal_year": column(
        "Int16",
        "4月始まり・期末年表記の会計年度",
        calculation="1〜3月はyear、4〜12月はyear + 1",
        examples=["2026年4月〜2027年3月は2027"],
    ),
    "fiscal_month": column("Int8", "4月を1とする会計月"),
    "index_week": column("Int32", "delta_week + 1。1始まり"),
    "index_month": column("Int16", "delta_month + 1。1始まり"),
    "index_year": column("Int16", "delta_year + 1。1始まり"),
    "fq_num": column("Int8", "会計年度内の四半期番号（1〜4）"),
    "quarter": column("String", "暦年四半期ラベル。例: 2026Q1"),
    "fiscal_quarter": column("String", "会計四半期ラベル。例: 2027FQ1"),
    "units_diff": column(
        "Int64",
        "同一ハードの前の行からのunits差分",
        null_meaning="最初の行は比較対象がない",
    ),
    "yearly_sum_units": column(
        "Int64",
        "ロード時のハード別・暦年別units累計",
        unit="台",
        aggregation="時系列方向にsumしない",
        caveats=["期間抽出後もロード時の累計値を保持"],
    ),
    "yday": column("Int16", "年内の通算日（1〜366）"),
    "yweek": column("Int16", "strftime('%U') + 1。ISO週番号ではない"),
}
for window in (4, 13, 52):
    SALES_COLUMNS[f"ma{window}w"] = column(
        "Int64",
        f"同一ハードの直近{window}行のunits平均をround(0)して整数化",
        unit="台",
        null_meaning=f"計算に必要な{window}行がない場合など",
        caveats=["欠測・集計日数によって暦上の週数と一致しない"],
    )


def dataset(name, summary, columns, key, **fields):
    return record(
        f"dataset:{name}", summary, columns=deepcopy(columns), key=key, **fields
    )


DATASETS = {
    "hard_sales": dataset(
        "hard_sales",
        "日本国内ゲームハードの期間別販売データと派生指標",
        SALES_COLUMNS,
        ["weekly_id"],
        grain="ハード × 集計期間",
        source="SQLite / 同梱 Parquet の gamehard_info・gamehard_weekly → load_hard_sales()",
        source_code=[
            "src/gamedata/data_source.py",
            "src/gamedata/hard_sales.py",
        ],
        semantics=[
            "月・年は集計末日の所属期間。日割り配分しない",
            "14日集計は読み込み時に7日×2へ分割する",
            "flagが出力されないため分割行はこのDataFrameだけでは特定できない",
            "派生モデル（PS5デジタル・エディション／Pro、Switch Lite／有機ELなど）はhw単位に合算済み。モデル別内訳や元記事URL・集計期間注記の原文はguide:famitsu_raw_logsを参照",
        ],
        relations=[
            {
                "dataset": "hard_info",
                "left_on": ["hw"],
                "right_on": ["id"],
                "cardinality": "many-to-one",
            },
            {
                "dataset": "hard_annotation",
                "left_on": ["hw", "report_date"],
                "right_on": ["hw", "report_date"],
                "cardinality": "one-to-many",
                "caveat": "複数注釈との結合で販売行が増殖し得る。結合後のsumに注意",
            },
        ],
        related=["function:load_hard_sales", "guide:famitsu_raw_logs"],
    ),
    "hard_info": dataset(
        "hard_info",
        "ハードの識別子・発売日・メーカー・正式名称",
        {
            "id": column("String", "ハード識別子。販売データのhwに対応"),
            **{k: SALES_COLUMNS[k] for k in ("launch_date", "maker_name", "full_name")},
        },
        ["id"],
        grain="ハード",
        source="SQLite / 同梱 Parquet の gamehard_info → load_hard_info()",
        related=["function:load_hard_info"],
    ),
}
_annotation_columns = {
    "id": column("Int64", "注釈ID"),
    "annotation_date": column("Date", "元テーブルdateを日付変換した注釈日"),
    "note": column("String", "注釈本文。分析上の因果関係を保証しない"),
    "desc": column(
        "String",
        "注釈の補足・背景情報。空欄は読み込み時にnoteで補う。記事作成では対象ハード・期間との関連を確認し、販売変化の因果として断定しない",
        null_meaning="補足情報と注釈本文が未登録",
    ),
    "keywords": column(
        "String",
        "検索用キーワード（|区切り）。グラフ表示には使用しない",
        null_meaning="検索用キーワードが未登録",
    ),
    "level": column(
        "Int64",
        "表示密度に基づく優先度（1〜5）。表示の上限以下の注釈が対象",
        source="guide:annotation_levels",
    ),
    **{
        k: deepcopy(SALES_COLUMNS[k])
        for k in (
            "hw",
            "report_date",
            "launch_date",
            "delta_week",
            "year",
            "month",
            "delta_year",
            "delta_month",
            "q_num",
            "fiscal_year",
            "fiscal_month",
            "index_week",
            "index_month",
            "index_year",
            "fq_num",
        )
    },
}
for _name, _dtype in {
    "year": "Int32",
    "month": "Int8",
    "delta_year": "Int32",
    "delta_month": "Int32",
}.items():
    _annotation_columns[_name]["dtype"] = _dtype
DATASETS["hard_annotation"] = dataset(
    "hard_annotation",
    "ゲームハード関連の出来事・注釈",
    _annotation_columns,
    ["id"],
    grain="注釈。hwとreport_dateの組は一意とは限らない",
    source="SQLite / 同梱 Parquet の gamehard_annotation → load_hard_annotation()",
    related=[
        "function:load_hard_annotation",
        "function:search_annotation",
        "dataset:hard_sales",
        "guide:annotation_levels",
    ],
)

# Output contracts are distinct even when a column shares a name with the input.
for _period, _keys in {"weekly": ["report_date"], "monthly": ["year", "month"]}.items():
    for _maker in (False, True):
        _dimension = "maker_name" if _maker else "hw"
        _name = f"{_period}_sales" + ("_maker" if _maker else "")
        DATASETS[_name] = dataset(
            _name,
            f"{_period}集計（{_dimension}別）",
            {
                **{k: SALES_COLUMNS[k] for k in [*_keys, _dimension]},
                f"{_period}_units": column(
                    "Int64", "指定期間内の補正済み販売台数の合計", unit="台"
                ),
                "sum_units": column(
                    "Int64",
                    "日付抽出後に再計算した期間内累計",
                    unit="台",
                    aggregation="時系列方向にsumしない",
                    caveats=["hard_sales.sum_unitsとは起点が異なる"],
                ),
            },
            [*_keys, _dimension],
            grain=f"{_period} × {_dimension}",
        )
DATASETS["monthly_sales_long"] = dataset(
    "monthly_sales_long",
    "ハード別月次販売台数のlong形式",
    {
        "year_month": column("Date", "集計月の末日"),
        "year_month_str": column("String", "YYYY-MM形式の年月"),
        **{
            k: DATASETS["monthly_sales"]["columns"][k]
            for k in ("year", "month", "hw", "monthly_units")
        },
    },
    ["year", "month", "hw"],
    grain="暦月 × ハード",
)
for _period in ("week", "month", "year"):
    _name = f"cumulative_sales_by_delta_long_{_period}"
    DATASETS[_name] = dataset(
        _name,
        f"発売からの経過{_period}別の累計販売台数",
        {
            k: SALES_COLUMNS[k]
            for k in (f"delta_{_period}", f"index_{_period}", "hw", "sum_units")
        },
        [f"delta_{_period}", "hw"],
        grain=f"発売からの経過{_period} × ハード",
        semantics=["グループ内の入力順で最後のsum_unitsを採用。日付昇順の入力が必要"],
    )

DATASETS["forecast_52w"] = dataset(
    "forecast_52w",
    "52週移動平均による任意期間・将来累計販売台数予測",
    {
        "model": column("String", "予測モデル名。trailing_52w"),
        "as_of": column("Date", "実績を観測済みとして扱う予測基準日"),
        "period_start_date": column("Date", "期間累計販売台数の集計開始日"),
        "target_date": column("Date", "予測対象となる期間累計の終了日"),
        **{k: SALES_COLUMNS[k] for k in ("hw", "maker_name")},
        "actual_period_units": column("Int64", "開始日から基準日までの実績販売台数", unit="台"),
        "forecast_remaining_units": column("Int64", "基準日から対象日までの予測販売台数", unit="台"),
        "forecast_period_units": column("Int64", "開始日から対象日までの予測期間累計販売台数", unit="台"),
        "forecast_cumulative_units": column("Int64", "対象日時点のハード別累計販売台数予測", unit="台"),
    },
    ["model", "as_of", "period_start_date", "target_date", "hw"],
    grain="予測基準日 × 期間 × ハード × 予測モデル",
    semantics=[
        "入力は7日集計済みで、ma52wを週平均販売台数として使う",
        "forecast_cumulative_unitsはsum_unitsに残期間予測を加えるため、開始日・発売日に依存しない",
        "期間実績はreport_dateで絞り込み、週次レコードを日割り配分しない",
    ],
)

DATASETS["forecast_crossover_52w"] = dataset(
    "forecast_crossover_52w",
    "52週移動平均の差による2機種間の累計逆転時期・累計台数予測",
    {
        "model": column("String", "予測モデル名。trailing_52w"),
        "as_of": column("Date", "実績を観測済みとして扱う予測基準日"),
        "chaser_hw": column("String", "追う側のハード識別子"),
        "target_hw": column("String", "追われる側のハード識別子"),
        "chaser_units": column("Int64", "基準日時点の追う側累計販売台数", unit="台"),
        "target_units": column("Int64", "基準日時点の追われる側累計販売台数", unit="台"),
        "chaser_ma52w": column("Float64", "基準日時点の追う側52週平均販売台数", unit="台/週"),
        "target_ma52w": column("Float64", "基準日時点の追われる側52週平均販売台数", unit="台/週"),
        "weekly_gap_closure": column("Float64", "52週平均の差（chaser_ma52w - target_ma52w）", unit="台/週"),
        "weeks_to_crossover": column("Int64", "累計逆転までに必要な切り上げ週数（逆転不可・既逆転時はnull）", unit="週"),
        "crossover_date": column("Date", "累計逆転の予測集計日（逆転不可・既逆転時はnull）"),
        "chaser_forecast_units": column("Int64", "交差予測日時点の追う側予測累計販売台数（逆転不可・既逆転時はnull）", unit="台"),
        "target_forecast_units": column("Int64", "交差予測日時点の追われる側予測累計販売台数（逆転不可・既逆転時はnull）", unit="台"),
    },
    ["model", "as_of", "chaser_hw", "target_hw"],
    grain="予測基準日 × 追う側ハード × 追われる側ハード × 予測モデル",
    semantics=[
        "入力は7日集計済みで、基準日時点の最新sum_unitsとma52wを使う",
        "すでに逆転済みまたは追う側のma52wが上回っていない場合は交差関連列をnullにする",
    ],
)

DATASETS["year_end_forecast"] = dataset(
    "year_end_forecast",
    "暦年末のハード別販売台数予測（複数モデル）",
    {
        "model": column("String", "予測モデル名。中央値アンサンブルを含む"),
        "as_of": column("Date", "予測基準日。入力の最新収録日を超える指定は丸められる"),
        **{k: SALES_COLUMNS[k] for k in ("hw", "maker_name")},
        "actual_ytd_units": column("Int64", "基準日までの当年販売台数", unit="台"),
        "forecast_remaining_units": column("Int64", "基準日後から年末までの予測販売台数", unit="台"),
        "forecast_year_units": column("Int64", "当年の年間予測販売台数", unit="台"),
        "forecast_cumulative_units": column("Int64", "年末時点の予測累計販売台数", unit="台"),
    },
    ["model", "as_of", "hw"],
    grain="予測基準日 × ハード × 予測モデル",
    semantics=[
        "前年実績がないハードではyoy_seasonalの予測列がnullになり得る",
        "median_ensembleはnullでない個別モデルの年間予測の中央値",
        "予測は不確実性を伴い、発売・価格改定・供給制約などを明示的には扱わない",
    ],
)

DATASETS["seasonal_adjusted_hard_sales"] = dataset(
    "seasonal_adjusted_hard_sales",
    "経験的季節指数と季節調整済み週販（sa_units）を付与した販売データ",
    {
        **SALES_COLUMNS,
        "seasonal_index": column(
            "Float64",
            "yweek別の経験的季節指数（yweek <= 52 の平均を 1.0 に正規化）",
        ),
        "sa_units": column(
            "Float64",
            "季節調整済み週次販売台数（units / seasonal_index）",
            unit="台",
            calculation="units / seasonal_index",
            caveats=["季節指数が推定できない場合は1.0で除算するためunitsと一致する"],
        ),
    },
    ["weekly_id"],
    grain="ハード × 集計期間",
    semantics=[
        "hard_salesの全列を保持し、seasonal_indexとsa_unitsを追加する",
        "hw, report_date昇順で返却される",
    ],
    related=[
        "dataset:seasonal_index_table",
        "function:add_seasonal_adjusted_units",
    ],
)

DATASETS["seasonal_index_table"] = dataset(
    "seasonal_index_table",
    "年間週番号（yweek）別の経験的季節指数テーブル",
    {
        "yweek": SALES_COLUMNS["yweek"],
        "n_obs": column("UInt32", "当該yweekの季節指数推定に用いたハード×年の観測数"),
        "seasonal_index": column(
            "Float64",
            "yweek別の経験的季節指数（yweek <= 52 の平均を 1.0 に正規化）",
        ),
    },
    ["yweek"],
    grain="年内週番号 (yweek)",
    semantics=[
        "delta_week >= min_launch_offset_weeks かつ通年条件を満たすハード×年から算出",
        "条件を満たすハード×年がない場合は0行を返す",
    ],
    related=[
        "dataset:seasonal_adjusted_hard_sales",
        "function:add_seasonal_adjusted_units",
    ],
)

DATASETS["early_lifecycle_features"] = dataset(
    "early_lifecycle_features",
    "発売初期〜中期の統計特徴量・実績倍率・LOOCV予測値（ハード別）",
    {
        **{
            k: SALES_COLUMNS[k]
            for k in ("hw", "full_name", "maker_name", "launch_date")
        },
        "observed_weeks": column("Int64", "入力に含まれる当該ハードの収録週数", unit="週"),
        "is_mature": column("Boolean", "LOOCV回帰学習の母集団に含める成熟ハードか否か"),
        "w1_units": column("Float64", "発売初週の販売台数", unit="台"),
        "cum_26w": column(
            "Float64",
            "発売26週時点の累計販売台数",
            unit="台",
            null_meaning="観測週数が26週未満",
        ),
        "cum_52w": column(
            "Float64",
            "発売52週時点の累計販売台数",
            unit="台",
            null_meaning="観測週数が52週未満",
        ),
        "cum_horizon": column(
            "Float64",
            "評価窓horizon_weeks（未到達なら観測最終週）時点の累計販売台数",
            unit="台",
        ),
        "total_units": column("Float64", "観測最終週時点の累計販売台数", unit="台"),
        "future_mult_52w": column(
            "Float64",
            "total_units / cum_52w の伸び倍率",
            null_meaning="観測週数が52週未満またはcum_52w <= 0",
        ),
        "future_mult_horizon": column(
            "Float64",
            "total_units / cum_horizon の伸び倍率",
            null_meaning="cum_horizon <= 0",
        ),
        "post_holiday_median": column(
            "Float64",
            "最初の12月商戦終了後の閑散期8週間の週販中央値",
            unit="台/週",
            null_meaning="12月または後続の閑散期区間が存在しない",
        ),
        "post_holiday_end_dw": column(
            "Int64",
            "post_holiday_median算出区間の終了delta_week",
            unit="週",
            null_meaning="post_holiday_medianがnullの場合",
        ),
        "floor_q20_52w": column(
            "Float64",
            "初動4週を除く1年目の週販下位20%分位点",
            unit="台/週",
            null_meaning="観測週数が52週未満",
        ),
        "keep_rate_26w": column(
            "Float64",
            "発売26週以内で週販steady_threshold_units以上を維持した週の比率",
            null_meaning="観測週数が26週未満",
        ),
        "keep_rate_52w": column(
            "Float64",
            "発売52週以内で週販steady_threshold_units以上を維持した週の比率",
            null_meaning="観測週数が52週未満",
        ),
        "top4_share_52w": column(
            "Float64",
            "発売52週以内の合計台数に対する上位4週の占有率",
            null_meaning="観測週数が52週未満",
        ),
        "gini_52w": column(
            "Float64",
            "発売52週以内の週次販売台数ジニ係数",
            null_meaning="観測週数が52週未満",
        ),
        "gini_horizon": column("Float64", "評価窓horizon_weeks以内の週次販売台数ジニ係数"),
        "sa_h2_h1_52w": column(
            "Float64",
            "1年目後半（26..51週）と前半（4..25週）の季節調整済み週販中央値比",
            null_meaning="観測週数が52週未満または前半中央値 <= 0",
        ),
        "yoy_same_season": column(
            "Float64",
            "初動4週を除外した2年目同季節比（64週未満時は前半/後半中央値比）",
            null_meaning="比較基準となる前半の合計または中央値が0以下",
        ),
        "tier_label": column(
            "String",
            "winner_threshold_units基準および除外設定に基づくハード分類ラベル",
        ),
        "pred_human_units": column(
            "Float64",
            "log10(cum_horizon)単変量対数回帰による予測累計台数",
            unit="台",
            null_meaning="成熟ハード数が4未満または回帰が退化した場合",
        ),
        "pred_ai_units": column(
            "Float64",
            "累計・同季節YoY・ジニ係数の3変数対数回帰による予測累計台数",
            unit="台",
            null_meaning="成熟ハード数が4未満または共線性等により回帰不能な場合",
        ),
        "ape_human": column(
            "Float64",
            "pred_human_unitsの絶対誤差率 |pred - total| / total",
            null_meaning="pred_human_unitsがnullまたはtotal_units <= 0",
        ),
        "ape_ai": column(
            "Float64",
            "pred_ai_unitsの絶対誤差率 |pred - total| / total",
            null_meaning="pred_ai_unitsがnullまたはtotal_units <= 0",
        ),
    },
    ["hw"],
    grain="ハード（delta_week=0から収録された分析対象ハード）",
    semantics=[
        "成熟ハード数が4未満の場合はLOOCV予測列・APE列がすべてnullになる",
        "exclude_in_progress_hwで指定したハードはis_mature=Falseとなり成熟全機種学習モデルで予測する",
    ],
    related=["function:summarize_early_lifecycle_features"],
)

DATASETS["ma52w_drawdown_ts"] = dataset(
    "ma52w_drawdown_ts",
    "min_delta_week以降の52週移動平均ピークと下落率の時系列データ",
    {
        **SALES_COLUMNS,
        "running_peak_ma52w": column(
            "Int64",
            "min_delta_week以降における同一ハード内のma52w累積最高値",
            unit="台",
        ),
        "ma52w_drawdown": column(
            "Float64",
            "累積最高ma52wからの下落率（1 - ma52w / running_peak_ma52w）",
        ),
    },
    ["weekly_id"],
    grain="ハード × 集計期間（min_delta_week以降・ma52w非null）",
    semantics=["ma52wがnullまたはNaNの週とdelta_week < min_delta_weekの週は除外される"],
    related=[
        "dataset:ma52w_drawdown_summary",
        "function:evaluate_ma52w_drawdown_turning_points",
    ],
)

DATASETS["ma52w_drawdown_summary"] = dataset(
    "ma52w_drawdown_summary",
    "52週移動平均の不可逆減衰ライン到達とV字回復有無のハード別サマリ",
    {
        "hw": SALES_COLUMNS["hw"],
        "crossed_threshold": column(
            "Boolean", "ma52w_drawdownがdrawdown_threshold以上に到達したか否か"
        ),
        "trigger_date": column(
            "Date",
            "初めてdrawdown_threshold以上に到達した集計日",
            null_meaning="閾値未到達の場合",
        ),
        "trigger_delta_week": column(
            "Int64",
            "初めてdrawdown_threshold以上に到達した経過週",
            unit="週",
            null_meaning="閾値未到達の場合",
        ),
        "peak_before_trigger": column(
            "Int64",
            "閾値到達時点（未到達なら最終時点）の累積最高ma52w",
            unit="台",
        ),
        "max_ma52w_after": column(
            "Int64",
            "閾値到達後（未到達なら最終時点）の最大ma52w",
            unit="台",
        ),
        "max_after_date": column("Date", "max_ma52w_afterを記録した集計日"),
        "recovered_new_peak": column(
            "Boolean",
            "閾値到達後にpeak_before_trigger * (1 + recovery_margin)超へ回復したか",
        ),
        "outcome_label": column("String", "不可逆減衰・V字回復・未到達の判定ラベル"),
    },
    ["hw"],
    grain="ハード（min_delta_week以降に12週以上の有効データがあるハード）",
    related=[
        "dataset:ma52w_drawdown_ts",
        "function:evaluate_ma52w_drawdown_turning_points",
    ],
)

DATASETS["sales_spike_events"] = dataset(
    "sales_spike_events",
    "季節調整済み週販の急騰イベントと事後ベースライン・レジームシフト指標",
    {
        "hw": SALES_COLUMNS["hw"],
        "report_date": SALES_COLUMNS["report_date"],
        "delta_week": column("Int64", "スパイク発生週の経過週", unit="週"),
        "spike_units": column("Int64", "スパイク発生週の実売台数（丸め整数）", unit="台"),
        "pre_base_sa": column(
            "Float64", "直前pre_window週間の季節調整済み週販中央値", unit="台/週"
        ),
        "spike_ratio": column("Float64", "スパイク当週のsa_units / pre_base_sa倍率"),
        "w23_retention_ratio": column(
            "Float64", "t+2〜t+3週の季節調整済み週販中央値 / pre_base_sa倍率"
        ),
        "regime_lift_ratio": column(
            "Float64", "t+4以降post_window週間の季節調整済み週販中央値 / pre_base_sa倍率"
        ),
        "event_category": column("String", "周辺注釈テキストから分類したイベント種別"),
        "annotation": column(
            "String", "t-1〜t+1週のlevel<=3注釈結合文字列（該当なし時は代替文言）"
        ),
    },
    ["hw", "report_date"],
    grain="ハード × スパイク発生集計日",
    related=["function:detect_sales_spikes_and_regime_shifts"],
)

DATASETS["annual_momentum_panel"] = dataset(
    "annual_momentum_panel",
    "通年稼働ハード×暦年のGW累計・年間実績・秋春季節調整比パネル",
    {
        "hw": SALES_COLUMNS["hw"],
        "year": SALES_COLUMNS["year"],
        "maker_name": SALES_COLUMNS["maker_name"],
        "n_weeks": column("UInt32", "当該ハード×暦年の収録週数", unit="週"),
        "min_dw": column("Int32", "当該ハード×暦年の最小delta_week", unit="週"),
        "annual_units": column("Int64", "暦年合計の販売台数", unit="台"),
        "gw_cum_units": column(
            "Int64", "年初からyday <= gw_yday_cutoffまでの販売台数累計", unit="台"
        ),
        "spring_sa_median": column(
            "Float64",
            "2〜4月の季節調整済み週販中央値",
            unit="台/週",
            null_meaning="2〜4月のレコードが存在しない",
        ),
        "autumn_sa_median": column(
            "Float64",
            "10〜11月の季節調整済み週販中央値",
            unit="台/週",
            null_meaning="10〜11月のレコードが存在しない",
        ),
        "nov_dec_units": column("Int64", "11〜12月の合計販売台数", unit="台"),
        "gw_to_annual_mult": column("Float64", "annual_units / gw_cum_units の年間倍率"),
        "autumn_spring_sa_ratio": column(
            "Float64",
            "autumn_sa_median / spring_sa_median の秋春実力比",
            null_meaning="春または秋が欠測、あるいはspring_sa_median <= 0",
        ),
        "nov_dec_share": column("Float64", "nov_dec_units / annual_units の年末構成比"),
    },
    ["hw", "year"],
    grain="ハード × 暦年（通年稼働年）",
    related=[
        "dataset:annual_momentum_transitions",
        "function:summarize_annual_momentum_transitions",
    ],
)

DATASETS["annual_momentum_transitions"] = dataset(
    "annual_momentum_transitions",
    "連続する通年稼働ハード×暦年の翌年販売台数・YoY・モメンタム遷移テーブル",
    {
        **DATASETS["annual_momentum_panel"]["columns"],
        "next_annual_units": column("Int64", "翌暦年の年間販売台数", unit="台"),
        "next_year_yoy": column("Float64", "next_annual_units / annual_units の翌年YoY"),
        "momentum_regime": column(
            "String",
            "秋春実力比に基づくモメンタム分類ラベル",
            null_meaning="autumn_spring_sa_ratioがnullの場合",
        ),
    },
    ["hw", "year"],
    grain="ハード × 暦年（翌年も通年稼働条件を満たした年）",
    related=[
        "dataset:annual_momentum_panel",
        "function:summarize_annual_momentum_transitions",
    ],
)

DATASETS["famitsu_sku_logs"] = dataset(
    "famitsu_sku_logs",
    "database/update/logs 配下のファミ通生ログから抽出したモデル別（SKU別）週販データ",
    {
        "begin_date": column("Date", "集計開始日（本文末尾の集計期間注記から抽出）"),
        "report_date": column("Date", "集計終了日（通常日曜日。ファイル名ではなく注記から抽出）"),
        "period_date": column("Int16", "集計日数（通常7日、合併号は14日）", unit="日"),
        "hw": column(
            "String",
            "hard_sales に対応する親ハード識別子（PS5/NSW/NS2/XSX/PS4）",
            null_meaning="既知の集約マップに含まれない未知のSKU名",
        ),
        "sku": column("String", "表記ゆれを正規化したモデル名（SKU名）"),
        "units": column("Int64", "当該SKUの期間販売台数（生ログ記載値）", unit="台"),
        "sum_units": column(
            "Int64",
            "当該SKUの累計販売台数（生ログの『万』表記を整数展開）",
            unit="台",
            null_meaning="ログ行に累計記載がない場合",
        ),
        "hw_units": column(
            "Int64",
            "同一 report_date × hw 内の生ログSKU合計台数",
            unit="台",
            null_meaning="hwがnullの場合",
        ),
        "sku_share_pct": column(
            "Float64",
            "同一 report_date × hw 内での当該SKU構成比（%）",
            unit="%",
            null_meaning="hw_unitsがnullまたは0以下の場合",
        ),
        "source_url": column(
            "String",
            "生ログ1行目のファミ通元記事URL",
            null_meaning="URL行が記載されていない場合",
        ),
        "log_file": column("String", "読み込み元のログファイル名"),
    },
    ["report_date", "sku"],
    grain="集計期間 × モデル（SKU）",
    source="database/update/logs/ → load_famitsu_sku_logs()",
    source_code=["src/gamedata/famitsu_logs.py"],
    related=["dataset:hard_sales", "guide:famitsu_raw_logs", "function:load_famitsu_sku_logs"],
)
