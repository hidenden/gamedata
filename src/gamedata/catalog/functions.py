"""Explicit function contracts supplemented by live Python signatures."""

import inspect
from importlib import import_module

from .models import record

DATE_RULES = [
    "begin/endはreport_dateに対する両端を含む条件",
    "月途中で抽出するとその月は抽出範囲分だけの集計になる",
]

FUNCTIONS = {
    "load_hard_sales": (
        "hard_sales",
        "元テーブルから販売データをロード（キャッシュあり）",
        None,
        "hard_sales",
        [],
        ["no_cache=Trueで選択中のデータソースから再読込"],
    ),
    "load_hard_info": (
        "hard_info",
        "ハード情報をロード",
        None,
        "hard_info",
        [],
        ["選択中のデータソースから読み込む"],
    ),
    "load_hard_annotation": (
        "hard_annotation",
        "出来事・注釈をロード（キャッシュあり）",
        None,
        "hard_annotation",
        [],
        ["no_cache=Trueで選択中のデータソースから再読込"],
    ),
    "search_annotation": (
        "hard_annotation",
        "イベント名やキーワードでハードウェア注釈を部分一致検索",
        None,
        "hard_annotation",
        [],
        [
            "note・desc・keywordsの3列をUnicode NFKC正規化＋小文字化してリテラル部分一致（OR）で検索",
            "queryはstrまたはlist[str]を受け入れ、list[str]はいずれかに一致するOR検索（空白のみの語は無視）",
            "hw（単一strまたはlist[str]）とlevel（1 <= level <= 指定値）で任意絞り込みが可能",
            "結果はannotation_date・level・id昇順で返す。該当なし・有効クエリなしはスキーマを保持した空DataFrame",
        ],
    ),
    "date_filter": (
        "hard_sales_filter",
        "集計日で期間抽出",
        "hard_sales",
        "hard_sales",
        ["report_date"],
        DATE_RULES,
    ),
    "sales_long": (
        "hard_sales_long",
        "機種と期間を抽出して日付順に並べる",
        "hard_sales",
        "hard_sales",
        ["report_date", "hw"],
        DATE_RULES + ["hw=[]は全機種。入力の全列を保持"],
    ),
    "weekly_sales": (
        "hard_sales_filter",
        "週次販売台数と期間内累計を集計",
        "hard_sales",
        "weekly_sales",
        ["report_date", "hw", "units"],
        DATE_RULES + ["sum_unitsは抽出後に再計算"],
    ),
    "monthly_sales": (
        "hard_sales_filter",
        "月次販売台数と期間内累計を集計",
        "hard_sales",
        "monthly_sales",
        ["report_date", "year", "month", "hw", "units"],
        DATE_RULES + ["sum_unitsは抽出後に再計算"],
    ),
    "monthly_sales_long": (
        "hard_sales_long",
        "月次販売台数をlong形式で取得",
        "hard_sales",
        "monthly_sales_long",
        ["report_date", "year", "month", "hw", "units"],
        DATE_RULES,
    ),
    "cumulative_sales_by_delta_long": (
        "hard_sales_long",
        "発売からの経過週・月・年を揃えて累計を比較",
        "hard_sales",
        "cumulative_sales_by_delta_long_week",
        ["delta_week", "index_week", "hw", "sum_units"],
        [
            "入力はハードごとにreport_date昇順が必要。グループ内のlastを採用",
            "begin/endは経過期間に対する条件。現実装では0は条件に適用されない",
            "modeはweek/month/year（w/m/yも可）。hw=[]は全機種",
        ],
    ),
    "forecast_year_end_all": (
        "forecast",
        "3つの年末予測モデルと中央値アンサンブルを実行",
        "hard_sales",
        "year_end_forecast",
        ["report_date", "year", "hw", "maker_name", "units", "ma52w", "q_num", "sum_units"],
        [
            "7日集計済みのma52w、メーカー別四半期構成比、前年季節ナイーブを併用",
            "as_ofを省略すると入力の最新report_dateを基準にする",
            "予測精度は保証されない。過去年のバックテストと併用する",
        ],
    ),
    "forecast_52w": (
        "forecast",
        "52週移動平均で任意期間と将来累計の販売台数を予測",
        "hard_sales",
        "forecast_52w",
        ["report_date", "year", "hw", "maker_name", "units", "ma52w", "sum_units"],
        [
            "period_start_dateを省略するとas_of年の1月1日、target_dateとweeksを省略すると同年12月31日",
            "weeks指定時はas_ofから指定週数後をtarget_dateとする（target_dateとの同時指定は不可）",
            "target_dateは年をまたいで指定できる。period_start_date <= as_of <= target_dateが必要",
            "forecast_cumulative_unitsはハードごとのsum_unitsを起点にするため、発売日を個別指定する必要がない",
        ],
    ),
    "forecast_crossover_52w": (
        "forecast",
        "52週移動平均の差から2機種間の累計逆転時期と予測累計を算出",
        "hard_sales",
        "forecast_crossover_52w",
        ["report_date", "hw", "sum_units", "ma52w"],
        [
            "基準日時点のsum_unitsとma52wを使い、切り上げ整数週で交差予測日と累計台数を計算",
            "すでに逆転済みまたは追う側のma52wが上回っていない場合は交差関連列をnullで返す",
        ],
    ),
    "add_seasonal_adjusted_units": (
        "heuristics",
        "年間週番号（yweek）別の経験的季節指数を推定し、季節調整済み週販（sa_units）を付与",
        "hard_sales",
        "seasonal_adjusted_hard_sales",
        ["hw", "year", "yweek", "delta_week", "units", "report_date"],
        [
            "戻り値はタプル (adjusted_df, seasonal_table)。第1要素が dataset:seasonal_adjusted_hard_sales、第2要素が dataset:seasonal_index_table",
            "delta_week >= min_launch_offset_weeks かつ収録週数 >= min_weeks_per_year かつ年間中央値 >= min_yearly_median のハード×年から季節指数を算出",
            "yweek <= 52 の平均季節指数が1.0になるよう正規化し、条件を満たす母集団が空のときは seasonal_index=1.0 でフォールバックする",
        ],
    ),
    "summarize_early_lifecycle_features": (
        "heuristics",
        "発売初期〜中期の統計特徴量・伸び倍率・LOOCV予測値をハード別に集計",
        "seasonal_adjusted_hard_sales",
        "early_lifecycle_features",
        [
            "hw",
            "full_name",
            "maker_name",
            "launch_date",
            "delta_week",
            "month",
            "units",
            "sum_units",
            "sa_units",
        ],
        [
            "入力には add_seasonal_adjusted_units() で sa_units を付与した DataFrame が必要",
            "delta_week=0から収録され min(52, horizon_weeks) 週以上あるハードを対象に、年明け閑散期中央値・下位20%底値・ジニ係数・同季節YoY等を算出",
            "exclude_in_progress_hw（文字列以外のSequence[str]）に指定したハードはLOOCV学習から除外し、成熟全機種モデルで予測する",
            "tier_label は winner_threshold_units に連動し、成熟ハード数が4未満のときはLOOCV予測列・APE列をnullにする",
        ],
    ),
    "evaluate_ma52w_drawdown_turning_points": (
        "heuristics",
        "初動一巡後の52週移動平均ピーク下落率を追跡し、不可逆減衰ラインとV字回復有無を判定",
        "hard_sales",
        "ma52w_drawdown_summary",
        ["hw", "report_date", "delta_week", "ma52w"],
        [
            "戻り値はタプル (valid_ts_df, summary_df)。第1要素が dataset:ma52w_drawdown_ts、第2要素が dataset:ma52w_drawdown_summary",
            "delta_week >= min_delta_week かつ ma52w が非null・非NaNの行から累積最高値と下落率を計算し、12週以上あるハードを集計する",
            "drawdown_threshold（既定0.25）以上下落後、peak_before_trigger * (1 + recovery_margin) 超へ回復したかでV字回復を判定",
        ],
    ),
    "detect_sales_spikes_and_regime_shifts": (
        "heuristics",
        "季節調整済み週販の急騰イベントを検出し、2〜3週後残存率と3ヶ月後ベースラインシフトを定量化",
        "seasonal_adjusted_hard_sales",
        "sales_spike_events",
        ["hw", "report_date", "delta_week", "units", "sa_units"],
        [
            "入力には add_seasonal_adjusted_units() で sa_units を付与した DataFrame が必要",
            "annotation_df（任意、load_hard_annotation()形式）を与えると t-1〜t+1週の level <= 3 注釈を結合してイベント分類を行う",
            "hw_action_keywords を省略すると DEFAULT_HW_ACTION_KEYWORDS を用い、文字列以外のSequence[str]で上書きできる",
            "cooldown_weeks 間隔で連続検出を抑制し、pre_base_sa < min_pre_baseline の期間や境界不足の末尾はスキップする",
        ],
    ),
    "summarize_annual_momentum_transitions": (
        "heuristics",
        "通年稼働ハード×暦年からGW倍率・秋春季節調整比・翌年YoYモメンタム遷移を集計",
        "seasonal_adjusted_hard_sales",
        "annual_momentum_transitions",
        ["hw", "year", "month", "yday", "maker_name", "delta_week", "units", "sa_units"],
        [
            "戻り値はタプル (annual_df, transitions_df)。第1要素が dataset:annual_momentum_panel、第2要素が dataset:annual_momentum_transitions",
            "入力には add_seasonal_adjusted_units() で sa_units を付与した DataFrame が必要",
            "n_weeks >= min_weeks かつ annual_units >= min_annual_units かつ年間最小 delta_week >= 1 の年を通年稼働として扱う",
            "gw_yday_cutoff（既定130）までのGW累計と、春（2〜4月）・秋（10〜11月）の季節調整済み週販中央値比を算出する",
        ],
    ),
    "load_famitsu_sku_logs": (
        "famitsu_logs",
        "database/update/logs 配下のファミ通生ログからモデル別（SKU別）週販をロード",
        None,
        "famitsu_sku_logs",
        [],
        [
            "ファイル名ではなく本文末尾の『集計期間は...』注記から begin_date / report_date を厳密に特定する",
            "同一 report_date の重複ファイルは .log を .txt より優先する",
            "hw（単一strまたはSequence[str]）・begin・end で任意に絞り込み可能",
            "DBの adjust_units 補正は含まない生ログ値のため、ハード合算の正値は dataset:hard_sales を参照する",
        ],
    ),
    "aggregate_daily_to_famitsu_weekly": (
        "util",
        "日次の外部時系列データ（買取価格・為替等）をファミ通週次（月〜日、末尾日曜=report_date）へ集計",
        None,
        None,
        [],
        [
            "date_col（Date/Datetime/ISO String）から月曜始まりの日曜末日（report_date）と begin_date を算出し、obs_days と指定統計量を集計する",
            "value_cols 省略時は date_col・group_by 以外の全数値列を自動集計する",
            "group_by を指定するとモデル別・通貨別などの単位で同時集計できる",
            "first / last は date_col 昇順で評価されるため、入力が未ソートでも決定論的に動作する",
        ],
    ),
}

_EXTRA_FUNCTION_RELATED = {
    "load_famitsu_sku_logs": [
        "guide:famitsu_raw_logs",
        "dataset:hard_sales",
    ],
    "aggregate_daily_to_famitsu_weekly": [
        "dataset:hard_sales",
    ],
    "add_seasonal_adjusted_units": [
        "dataset:seasonal_index_table",
        "dataset:hard_sales",
    ],
    "summarize_early_lifecycle_features": [
        "dataset:seasonal_adjusted_hard_sales",
    ],
    "evaluate_ma52w_drawdown_turning_points": [
        "dataset:ma52w_drawdown_ts",
        "dataset:hard_sales",
    ],
    "detect_sales_spikes_and_regime_shifts": [
        "dataset:seasonal_adjusted_hard_sales",
        "dataset:hard_annotation",
    ],
    "summarize_annual_momentum_transitions": [
        "dataset:annual_momentum_panel",
        "dataset:seasonal_adjusted_hard_sales",
    ],
}


def describe_function(name, params=None):
    module, summary, input_ds, output_ds, required, semantics = FUNCTIONS[name]
    fn = getattr(import_module(f"gamedata.{module}"), name)
    signature = inspect.signature(fn)
    params = {} if params is None else dict(params)
    unknown = set(params) - set(signature.parameters)
    if unknown:
        raise ValueError(f"Unknown parameters: {sorted(unknown)}")
    required = list(required)
    variants = {}
    if name in ("weekly_sales", "monthly_sales"):
        maker = params.get("maker_mode", False)
        if not isinstance(maker, bool):
            raise ValueError("maker_mode must be bool")
        variants = {
            "maker_mode=False": f"dataset:{name}",
            "maker_mode=True": f"dataset:{name}_maker",
        }
        if maker:
            output_ds += "_maker"
            required[required.index("hw")] = "maker_name"
    if name == "cumulative_sales_by_delta_long":
        from ..mode import parse_mode

        mode = parse_mode(params.get("mode", "week")).value
        if mode not in ("week", "month", "year"):
            raise ValueError("mode must be week, month or year")
        output_ds = f"cumulative_sales_by_delta_long_{mode}"
        required = [f"delta_{mode}", f"index_{mode}", "hw", "sum_units"]
        variants = {
            f"mode={m}": f"dataset:cumulative_sales_by_delta_long_{m}"
            for m in ("week", "month", "year")
        }
    parameters = {}
    for key, p in signature.parameters.items():
        parameters[key] = {
            "annotation": str(p.annotation)
            if p.annotation is not inspect.Parameter.empty
            else None,
            "required": p.default is inspect.Parameter.empty,
        }
        if p.default is not inspect.Parameter.empty:
            parameters[key]["default"] = p.default
    return record(
        f"function:{name}",
        summary,
        signature=f"{name}{signature}",
        parameters=parameters,
        input_dataset=f"dataset:{input_ds}" if input_ds else None,
        output_dataset=f"dataset:{output_ds}" if output_ds else None,
        output_variants=variants,
        required_columns=required,
        semantics=semantics,
        source=f"src/gamedata/{module}.py",
        related=([f"dataset:{output_ds}"] if output_ds else [])
        + list(_EXTRA_FUNCTION_RELATED.get(name, [])),
        docstring=inspect.getdoc(fn),
    )
