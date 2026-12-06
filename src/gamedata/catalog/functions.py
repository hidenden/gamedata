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
        output_dataset=f"dataset:{output_ds}",
        output_variants=variants,
        required_columns=required,
        semantics=semantics,
        source=f"src/gamedata/{module}.py",
        related=[f"dataset:{output_ds}"],
        docstring=inspect.getdoc(fn),
    )
