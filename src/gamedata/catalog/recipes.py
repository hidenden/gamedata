from .models import record

RECIPES = {
    "compare_launch_cumulative": record(
        "recipe:compare_launch_cumulative",
        "発売からの累計を比較。普及速度を同じ経過週で比べる",
        code="g.cumulative_sales_by_delta_long(hard_sales_all_df.sort('report_date'), mode='week', hw=['NS2', 'PS5'])",
        semantics=[
            "実際の収録機種と期間はinspect_frameで先に確認",
            "同じ暦日での累計比較とは異なる",
        ],
        related=["function:cumulative_sales_by_delta_long"],
    ),
    "monthly_sales": record(
        "recipe:monthly_sales",
        "月ごとの販売台数を比較する",
        code="g.monthly_sales_long(hard_sales_all_df, hw=['NS2', 'PS5'])",
        semantics=["report_dateの所属月で集計。最新月は途中の可能性がある"],
        related=["function:monthly_sales_long"],
    ),
    "extract_sales": record(
        "recipe:extract_sales",
        "機種と日付範囲を指定して販売データを抽出する",
        code="g.sales_long(hard_sales_all_df, hw=['PS5'], begin=date(2026, 1, 1), end=date(2026, 12, 31))",
        semantics=["gはimport gamedata as g、dateはfrom datetime import dateで用意"],
        related=["function:sales_long"],
    ),
    "seasonal_adjustment": record(
        "recipe:seasonal_adjustment",
        "週次販売データに経験的季節指数と季節調整済み週販（sa_units）を付与する",
        code="g.add_seasonal_adjusted_units(hard_sales_all_df)[0]",
        semantics=[
            "戻り値は (adjusted_df, seasonal_table) のタプル。第2要素がyweek別季節指数テーブル",
            "2000年以降など期間を絞る場合は g.date_filter(hard_sales_all_df, begin=date(2000, 1, 1)) を先に適用",
        ],
        related=[
            "function:add_seasonal_adjusted_units",
            "dataset:seasonal_adjusted_hard_sales",
            "dataset:seasonal_index_table",
        ],
    ),
    "early_lifecycle_analysis": record(
        "recipe:early_lifecycle_analysis",
        "発売初期〜中期の統計特徴量とLOOCV予測値（年明け閑散期中央値・ジニ係数・同季節YoY）を算出する",
        code="g.summarize_early_lifecycle_features(g.add_seasonal_adjusted_units(hard_sales_all_df)[0], horizon_weeks=80, exclude_in_progress_hw=['NS2'])",
        semantics=[
            "入力は delta_week=0 から収録されたハードが対象（必要に応じ launch_date で抽出）",
            "exclude_in_progress_hw は学習母集団から除外して成熟全機種モデルで予測したい現役初期ハードを指定",
        ],
        related=[
            "function:add_seasonal_adjusted_units",
            "function:summarize_early_lifecycle_features",
            "dataset:early_lifecycle_features",
        ],
    ),
    "ma52w_drawdown_analysis": record(
        "recipe:ma52w_drawdown_analysis",
        "52週移動平均のピーク下落率を追跡し、不可逆減衰ライン到達とV字回復有無を判定する",
        code="g.evaluate_ma52w_drawdown_turning_points(hard_sales_all_df, min_delta_week=56, drawdown_threshold=0.25)[1]",
        semantics=[
            "戻り値は (valid_ts_df, summary_df) のタプル。時系列データを使う場合は [0] を参照",
            "drawdown_threshold=0.30 で赤信号ライン（-30%下落）を評価できる",
        ],
        related=[
            "function:evaluate_ma52w_drawdown_turning_points",
            "dataset:ma52w_drawdown_summary",
            "dataset:ma52w_drawdown_ts",
        ],
    ),
    "sales_spike_analysis": record(
        "recipe:sales_spike_analysis",
        "季節調整済み週販の急騰イベントを検出し、2〜3週後残存率と3ヶ月後レジームシフトを定量化する",
        code="g.detect_sales_spikes_and_regime_shifts(g.add_seasonal_adjusted_units(hard_sales_all_df)[0])",
        semantics=[
            "注釈付き分類を行う場合は annotation_df=annotation_all_df を渡す",
            "本体施策判定キーワードは hw_action_keywords で上書き可能（既定は g.DEFAULT_HW_ACTION_KEYWORDS）",
        ],
        related=[
            "function:add_seasonal_adjusted_units",
            "function:detect_sales_spikes_and_regime_shifts",
            "dataset:sales_spike_events",
        ],
    ),
    "annual_momentum_analysis": record(
        "recipe:annual_momentum_analysis",
        "通年稼働ハード×暦年のGW累計倍率・秋春実力比・翌年YoYモメンタム遷移を集計する",
        code="g.summarize_annual_momentum_transitions(g.add_seasonal_adjusted_units(hard_sales_all_df)[0])[1]",
        semantics=[
            "戻り値は (annual_df, transitions_df) のタプル。単年パネルを使う場合は [0] を参照",
            "翌年の通年稼働レコードが存在する年のみ transitions_df に含まれる",
        ],
        related=[
            "function:add_seasonal_adjusted_units",
            "function:summarize_annual_momentum_transitions",
            "dataset:annual_momentum_transitions",
            "dataset:annual_momentum_panel",
        ],
    ),
}
