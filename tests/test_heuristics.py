"""gamedata.heuristics の合成 DataFrame ベース受入・回帰テスト（ローカル DB 非依存）。"""

from __future__ import annotations

import ast
from datetime import date, timedelta
import math
from pathlib import Path
import sqlite3
import sys

import polars as pl
import pytest

import gamedata as g


# ---------------------------------------------------------------------------
# スキーマ・参照計算ヘルパー
# ---------------------------------------------------------------------------

EXPECTED_LIFECYCLE_COLUMNS = [
    "hw",
    "full_name",
    "maker_name",
    "launch_date",
    "observed_weeks",
    "is_mature",
    "w1_units",
    "cum_26w",
    "cum_52w",
    "cum_horizon",
    "total_units",
    "future_mult_52w",
    "future_mult_horizon",
    "post_holiday_median",
    "post_holiday_end_dw",
    "floor_q20_52w",
    "keep_rate_26w",
    "keep_rate_52w",
    "top4_share_52w",
    "gini_52w",
    "gini_horizon",
    "sa_h2_h1_52w",
    "yoy_same_season",
    "tier_label",
    "pred_human_units",
    "pred_ai_units",
    "ape_human",
    "ape_ai",
]

EXPECTED_DRAWDOWN_SUMMARY_COLUMNS = [
    "hw",
    "crossed_threshold",
    "trigger_date",
    "trigger_delta_week",
    "peak_before_trigger",
    "max_ma52w_after",
    "max_after_date",
    "recovered_new_peak",
    "outcome_label",
]

EXPECTED_SPIKE_EVENTS_COLUMNS = [
    "hw",
    "report_date",
    "delta_week",
    "spike_units",
    "pre_base_sa",
    "spike_ratio",
    "w23_retention_ratio",
    "regime_lift_ratio",
    "event_category",
    "annotation",
]

EXPECTED_ANNUAL_COLUMNS = [
    "hw",
    "year",
    "maker_name",
    "n_weeks",
    "min_dw",
    "annual_units",
    "gw_cum_units",
    "spring_sa_median",
    "autumn_sa_median",
    "nov_dec_units",
    "gw_to_annual_mult",
    "autumn_spring_sa_ratio",
    "nov_dec_share",
]

EXPECTED_TRANSITIONS_COLUMNS = EXPECTED_ANNUAL_COLUMNS + [
    "next_annual_units",
    "next_year_yoy",
    "momentum_regime",
]


def _make_hw_series(
    hw: str,
    *,
    launch_date: date = date(2017, 3, 5),
    maker_name: str = "Nintendo",
    full_name: str | None = None,
    n_weeks: int = 160,
    start_delta_week: int = 0,
    units_fn=None,
    ma52w_override: list[int | float | None] | None = None,
    sa_units_override: list[float] | None = None,
) -> pl.DataFrame:
    """ローカルDBを使わずに1機種分の週次販売 DataFrame を生成する。"""
    if full_name is None:
        full_name = f"Hardware {hw}"
    rows: list[dict[str, object]] = []
    cum = 0
    history_units: list[int] = []
    for i in range(n_weeks):
        dw = start_delta_week + i
        rd = launch_date + timedelta(days=7 * dw)
        if units_fn is None:
            # 年末(12月)に山、春・秋に緩やかな変動を持つ合成週販
            seasonal = 2.4 if rd.month == 12 else (0.8 if rd.month in (5, 10) else 1.0)
            base = 60_000 if dw < 4 else 25_000
            u = max(1_200, int(round(base * seasonal)))
        else:
            u = int(units_fn(i, dw, rd))
        cum += u
        history_units.append(u)
        if ma52w_override is not None:
            ma52w_val = ma52w_override[i]
        elif len(history_units) >= 52:
            ma52w_val = round(sum(history_units[-52:]) / 52)
        else:
            ma52w_val = None
        yweek = int(rd.strftime("%U")) + 1
        yday = rd.timetuple().tm_yday
        rows.append(
            {
                "hw": hw,
                "full_name": full_name,
                "maker_name": maker_name,
                "launch_date": launch_date,
                "report_date": rd,
                "year": rd.year,
                "month": rd.month,
                "yday": yday,
                "yweek": yweek,
                "delta_week": dw,
                "units": u,
                "sum_units": cum,
                "ma52w": ma52w_val,
            }
        )

    df = pl.DataFrame(rows).with_columns(
        pl.col("launch_date").cast(pl.Date),
        pl.col("report_date").cast(pl.Date),
        pl.col("year").cast(pl.Int16),
        pl.col("month").cast(pl.Int16),
        pl.col("yday").cast(pl.Int16),
        pl.col("yweek").cast(pl.Int16),
        pl.col("delta_week").cast(pl.Int32),
        pl.col("units").cast(pl.Int64),
        pl.col("sum_units").cast(pl.Int64),
    )
    if sa_units_override is not None:
        df = df.with_columns(pl.Series("sa_units", sa_units_override, dtype=pl.Float64))
    return df


def _make_multi_hw_panel(n_weeks: int = 160) -> pl.DataFrame:
    """複数ハード・複数年にまたがる合成週次パネルを生成する。"""
    specs = [
        # (hw, launch_date, maker, base_units, growth_slope, spike_amp)
        ("WIN_A", date(2017, 3, 5), "Nintendo", 70_000, 1.004, 1.1),
        ("WIN_B", date(2017, 6, 4), "Sony", 58_000, 1.002, 1.4),
        ("WIN_C", date(2018, 2, 4), "Nintendo", 52_000, 1.001, 1.8),
        ("MID_D", date(2018, 7, 1), "Sony", 24_000, 0.994, 2.5),
        ("MID_E", date(2019, 1, 6), "Microsoft", 12_000, 0.989, 3.2),
        ("LOW_F", date(2019, 5, 5), "Sony", 5_000, 0.985, 4.0),
        ("INPROG", date(2020, 3, 1), "Nintendo", 45_000, 1.000, 1.5),
    ]
    frames = []
    for hw, launch, maker, base, slope, spike in specs:
        def _units(i: int, dw: int, rd: date, b=base, s=slope, sp=spike) -> int:
            season = 2.2 if rd.month == 12 else (0.75 if rd.month in (4, 10) else 1.0)
            launch_boost = 2.5 * sp if dw < 4 else 1.0
            trend = s ** min(dw, 140)
            wave = 1.0 + 0.15 * math.sin(dw * 0.4) * (sp - 1.0)
            return max(1_200, int(round(b * season * launch_boost * trend * wave)))

        frames.append(
            _make_hw_series(
                hw,
                launch_date=launch,
                maker_name=maker,
                n_weeks=n_weeks,
                units_fn=_units,
            )
        )
    return pl.concat(frames)


def _ref_gini(values: list[float]) -> float:
    x = sorted(float(v) for v in values)
    n = len(x)
    total = sum(x)
    if n == 0 or total <= 0.0:
        return 0.0
    weighted = sum((i + 1) * v for i, v in enumerate(x))
    return (2.0 * weighted / (n * total)) - (n + 1.0) / n


def _ref_linear_quantile(values: list[float], q: float) -> float:
    x = sorted(float(v) for v in values)
    n = len(x)
    pos = (n - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    return x[lo] + (x[hi] - x[lo]) * (pos - lo)


def _ref_ols_solve(X: list[list[float]], y: list[float]) -> list[float]:
    """正規方程式 (X^T X) beta = X^T y をガウス消去法で解く独立リファレンス。"""
    p = len(X[0])
    m = len(X)
    xtx = [
        [sum(X[i][r] * X[i][c] for i in range(m)) for c in range(p)]
        for r in range(p)
    ]
    xty = [sum(X[i][r] * y[i] for i in range(m)) for r in range(p)]
    aug = [xtx[r][:] + [xty[r]] for r in range(p)]
    for col in range(p):
        piv = max(range(col, p), key=lambda r: abs(aug[r][col]))
        aug[col], aug[piv] = aug[piv], aug[col]
        div = aug[col][col]
        for c in range(col, p + 1):
            aug[col][c] /= div
        for r in range(p):
            if r == col:
                continue
            factor = aug[r][col]
            for c in range(col, p + 1):
                aug[r][c] -= factor * aug[col][c]
    return [aug[r][p] for r in range(p)]


# ---------------------------------------------------------------------------
# 1. トップレベル公開 & 外部依存ゼロ AST ガード
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "name",
    [
        "DEFAULT_HW_ACTION_KEYWORDS",
        "add_seasonal_adjusted_units",
        "summarize_early_lifecycle_features",
        "evaluate_ma52w_drawdown_turning_points",
        "detect_sales_spikes_and_regime_shifts",
        "summarize_annual_momentum_transitions",
    ],
)
def test_top_level_exports_from_gamedata(name):
    import gamedata.heuristics as heuristics_mod

    assert hasattr(g, name)
    assert getattr(g, name) is getattr(heuristics_mod, name)


def test_heuristics_module_uses_only_polars_and_stdlib():
    heuristics_path = (
        Path(__file__).resolve().parents[1] / "src" / "gamedata" / "heuristics.py"
    )
    source = heuristics_path.read_text(encoding="utf-8")
    tree = ast.parse(source)

    forbidden = {"numpy", "scipy", "statsmodels", "pandas", "sklearn"}
    allowed = set(sys.stdlib_module_names) | {"__future__", "polars"}
    imported_roots: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported_roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            imported_roots.add(node.module.split(".")[0])

    assert imported_roots
    assert not (imported_roots & forbidden), f"禁止ライブラリを import しています: {imported_roots & forbidden}"
    unexpected = imported_roots - allowed
    assert not unexpected, f"許可されていない外部依存があります: {unexpected}"


# ---------------------------------------------------------------------------
# 2. 全5関数の正常系（SQLite 接続なし）
# ---------------------------------------------------------------------------

def test_add_seasonal_adjusted_units_normal(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("ローカルDBへ接続してはなりません")

    monkeypatch.setattr(sqlite3, "connect", forbidden)
    panel = _make_multi_hw_panel(n_weeks=150)

    adjusted_df, seasonal_table = g.add_seasonal_adjusted_units(panel)

    assert seasonal_table.columns == ["yweek", "n_obs", "seasonal_index"]
    assert not seasonal_table.is_empty()
    mean_52 = seasonal_table.filter(pl.col("yweek") <= 52)["seasonal_index"].mean()
    assert mean_52 == pytest.approx(1.0, abs=1e-10)

    assert "seasonal_index" in adjusted_df.columns
    assert "sa_units" in adjusted_df.columns
    assert adjusted_df.schema["sa_units"] == pl.Float64
    assert adjusted_df.equals(adjusted_df.sort(["hw", "report_date"]))
    diffs = (
        adjusted_df.select(
            ((pl.col("units") / pl.col("seasonal_index")) - pl.col("sa_units"))
            .abs()
            .max()
        ).item()
    )
    assert diffs == pytest.approx(0.0, abs=1e-10)


def test_summarize_early_lifecycle_features_normal_and_custom_threshold():
    panel = _make_multi_hw_panel(n_weeks=150)
    sa_df, _ = g.add_seasonal_adjusted_units(panel)

    res = g.summarize_early_lifecycle_features(
        sa_df,
        horizon_weeks=80,
        steady_threshold_units=15_000,
        winner_threshold_units=7_500_000,
        exclude_in_progress_hw=["INPROG"],
    )

    assert res.columns == EXPECTED_LIFECYCLE_COLUMNS
    assert res.height == 7
    assert res["total_units"].to_list() == sorted(res["total_units"].to_list(), reverse=True)

    inprog = res.filter(pl.col("hw") == "INPROG").row(0, named=True)
    assert inprog["is_mature"] is False
    assert inprog["tier_label"] == "検証対象（現役初期）"
    assert inprog["pred_human_units"] is not None
    assert inprog["pred_ai_units"] is not None

    mature = res.filter(pl.col("is_mature"))
    assert mature.height == 6
    for col in (
        "post_holiday_median",
        "floor_q20_52w",
        "keep_rate_26w",
        "keep_rate_52w",
        "top4_share_52w",
        "gini_52w",
        "gini_horizon",
        "sa_h2_h1_52w",
        "yoy_same_season",
        "pred_human_units",
        "pred_ai_units",
        "ape_human",
        "ape_ai",
    ):
        assert mature[col].null_count() == 0

    for row in res.filter(pl.col("is_mature")).iter_rows(named=True):
        if row["total_units"] >= 7_500_000:
            assert row["tier_label"] == "主力・勝ちハード（750万台以上）"
        else:
            assert row["tier_label"] == "中堅・失速ハード（750万台未満）"
        assert row["ape_human"] == pytest.approx(
            abs(row["pred_human_units"] - row["total_units"]) / row["total_units"],
            abs=1e-12,
        )
        assert row["ape_ai"] == pytest.approx(
            abs(row["pred_ai_units"] - row["total_units"]) / row["total_units"],
            abs=1e-12,
        )

    # winner_threshold_units カスタム値に tier_label が連動すること
    res_5m = g.summarize_early_lifecycle_features(
        sa_df,
        winner_threshold_units=5_000_000,
        exclude_in_progress_hw=("INPROG",),
    )
    labels_5m = set(res_5m.filter(pl.col("is_mature"))["tier_label"].to_list())
    assert labels_5m <= {
        "主力・勝ちハード（500万台以上）",
        "中堅・失速ハード（500万台未満）",
    }
    assert any("500万台" in lbl for lbl in labels_5m)

    res_odd = g.summarize_early_lifecycle_features(
        sa_df,
        winner_threshold_units=1_234_567,
    )
    assert any("1,234,567台" in lbl for lbl in res_odd["tier_label"].to_list())


def test_evaluate_ma52w_drawdown_turning_points_normal():
    # dw=56..75 (20週) を含むデータを3機種作成
    rec_ma = [100_000] * 56 + [100_000, 95_000, 80_000, 70_000, 75_000, 90_000, 105_000, 110_000] + [108_000] * 12
    dec_ma = [100_000] * 56 + [100_000, 90_000, 72_000, 60_000, 62_000] + [60_000] * 15
    std_ma = [100_000] * 56 + [100_000, 98_000, 95_000, 90_000, 92_000] + [95_000] * 15

    df = pl.concat(
        [
            _make_hw_series("REC_HW", n_weeks=76, ma52w_override=rec_ma),
            _make_hw_series("DECAY_HW", n_weeks=76, ma52w_override=dec_ma),
            _make_hw_series("STEADY_HW", n_weeks=76, ma52w_override=std_ma),
        ]
    )

    valid_ts, summary = g.evaluate_ma52w_drawdown_turning_points(
        df, min_delta_week=56, drawdown_threshold=0.25, recovery_margin=0.02
    )

    assert summary.columns == EXPECTED_DRAWDOWN_SUMMARY_COLUMNS
    assert summary.height == 3
    assert "running_peak_ma52w" in valid_ts.columns
    assert "ma52w_drawdown" in valid_ts.columns
    assert valid_ts["delta_week"].min() >= 56

    by_hw = {row["hw"]: row for row in summary.iter_rows(named=True)}
    assert by_hw["REC_HW"]["crossed_threshold"] is True
    assert by_hw["REC_HW"]["trigger_delta_week"] == 59
    assert by_hw["REC_HW"]["peak_before_trigger"] == 100_000
    assert by_hw["REC_HW"]["max_ma52w_after"] == 110_000
    assert by_hw["REC_HW"]["recovered_new_peak"] is True
    assert by_hw["REC_HW"]["outcome_label"] == "例外：V字回復（最高値更新）"

    assert by_hw["DECAY_HW"]["crossed_threshold"] is True
    assert by_hw["DECAY_HW"]["trigger_delta_week"] == 58
    assert by_hw["DECAY_HW"]["recovered_new_peak"] is False
    assert by_hw["DECAY_HW"]["outcome_label"] == "法則通り：不可逆減衰（最高値更新なし）"

    assert by_hw["STEADY_HW"]["crossed_threshold"] is False
    assert by_hw["STEADY_HW"]["trigger_date"] is None
    assert by_hw["STEADY_HW"]["trigger_delta_week"] is None
    assert by_hw["STEADY_HW"]["recovered_new_peak"] is False
    assert by_hw["STEADY_HW"]["outcome_label"] == "未到達（ピーク圏維持）"


def test_detect_sales_spikes_and_regime_shifts_normal_and_custom_keywords():
    n = 70
    sa_vals = [10_000.0] * n
    # Episode 1 @ idx=12: 5x スパイク、その後は平時 10,000 に戻る
    sa_vals[12] = 50_000.0
    # Episode 2 @ idx=14: cooldown=6 内のため抑制されるべきローカルピーク
    sa_vals[14] = 45_000.0
    # Episode 3 @ idx=25: 4x スパイク、2-3週後 20,000、事後 20,000 (2.0x レジームシフト)
    sa_vals[25] = 40_000.0
    for j in range(26, 46):
        sa_vals[j] = 20_000.0
    # Episode 4 @ idx=48: baseline=20,000 に対し 60,000 (3x)
    sa_vals[48] = 60_000.0

    df_sa = _make_hw_series(
        "NSW",
        n_weeks=n,
        units_fn=lambda i, dw, rd: int(sa_vals[i]),
        sa_units_override=sa_vals,
    )
    rds = df_sa["report_date"].to_list()
    ann_df = pl.DataFrame(
        [
            {"hw": "NSW", "report_date": rds[12], "level": 1, "note": "値上げ実施直前"},
            {"hw": "NSW", "report_date": rds[25], "level": 2, "note": "新型Slim発売"},
            {"hw": "NSW", "report_date": rds[48], "level": 2, "note": "大作ソフト発売"},
            # level > 3 は除外されるべき
            {"hw": "NSW", "report_date": rds[48], "level": 4, "note": "値下げ噂"},
        ]
    ).with_columns(pl.col("report_date").cast(pl.Date))

    events = g.detect_sales_spikes_and_regime_shifts(
        df_sa,
        annotation_df=ann_df,
        spike_threshold=2.0,
        pre_window=8,
        post_window=13,
        min_pre_baseline=2_000.0,
        cooldown_weeks=6,
    )

    assert events.columns == EXPECTED_SPIKE_EVENTS_COLUMNS
    assert events.height == 3
    assert events["delta_week"].to_list() == [25, 12, 48]
    assert events["regime_lift_ratio"].to_list() == sorted(
        events["regime_lift_ratio"].to_list(), reverse=True
    )

    by_dw = {row["delta_week"]: row for row in events.iter_rows(named=True)}
    assert by_dw[12]["event_category"] == "値上げ前駆け込み"
    assert by_dw[12]["spike_ratio"] == pytest.approx(5.0, abs=1e-10)
    assert by_dw[25]["event_category"] == "本体施策（値下げ・新型普及機）"
    assert by_dw[25]["w23_retention_ratio"] == pytest.approx(2.0, abs=1e-10)
    assert by_dw[25]["regime_lift_ratio"] == pytest.approx(2.0, abs=1e-10)
    assert by_dw[48]["event_category"] == "ソフト発売・その他イベント"
    assert "値下げ噂" not in by_dw[48]["annotation"]

    # annotation_df=None のフォールバック
    events_no_ann = g.detect_sales_spikes_and_regime_shifts(df_sa, annotation_df=None)
    assert all(
        a == "（主要注釈なし・再出荷等）"
        for a in events_no_ann["annotation"].to_list()
    )
    assert all(
        c == "ソフト発売・その他イベント"
        for c in events_no_ann["event_category"].to_list()
    )

    # hw_action_keywords カスタム上書き（"Slim" を除外し別キーワードで分類）
    events_custom = g.detect_sales_spikes_and_regime_shifts(
        df_sa,
        annotation_df=ann_df,
        hw_action_keywords=("大作ソフト",),
    )
    by_dw_custom = {row["delta_week"]: row for row in events_custom.iter_rows(named=True)}
    assert by_dw_custom[25]["event_category"] == "ソフト発売・その他イベント"
    assert by_dw_custom[48]["event_category"] == "本体施策（値下げ・新型普及機）"


def test_summarize_annual_momentum_transitions_normal():
    # 2017年10月発売とし、2018・2019・2020年が min_dw >= 1 の通年データになるよう作成
    def _build_regime_hw(hw: str, sa_by_year_season: dict[int, tuple[float, float]], units_by_year: dict[int, int]) -> pl.DataFrame:
        launch = date(2017, 10, 1)
        df = _make_hw_series(
            hw,
            launch_date=launch,
            maker_name="Nintendo",
            n_weeks=180,
            units_fn=lambda i, dw, rd: units_by_year.get(rd.year, 5_000),
        )
        rds = df["report_date"].to_list()
        sa_vals = []
        for rd in rds:
            sp, au = sa_by_year_season.get(rd.year, (1_000.0, 1_000.0))
            if rd.month in (2, 3, 4):
                sa_vals.append(sp)
            elif rd.month in (10, 11):
                sa_vals.append(au)
            else:
                sa_vals.append(1_000.0)
        return df.with_columns(pl.Series("sa_units", sa_vals, dtype=pl.Float64))

    df_sa = pl.concat(
        [
            # HW_A: 2018(秋/春=0.60<0.80 -> 警戒), 2019(秋/春=1.20>=1.00 -> 好調), 2020
            _build_regime_hw(
                "HW_A",
                {2018: (10_000.0, 6_000.0), 2019: (10_000.0, 12_000.0), 2020: (10_000.0, 10_000.0)},
                {2018: 10_000, 2019: 5_000, 2020: 8_000},
            ),
            # HW_B: 2018(秋/春=0.90 -> 巡航), 2019
            _build_regime_hw(
                "HW_B",
                {2018: (10_000.0, 9_000.0), 2019: (10_000.0, 10_000.0)},
                {2018: 10_000, 2019: 9_000},
            ),
        ]
    )

    annual, transitions = g.summarize_annual_momentum_transitions(df_sa)

    assert annual.columns == EXPECTED_ANNUAL_COLUMNS
    assert transitions.columns == EXPECTED_TRANSITIONS_COLUMNS
    # 2017年（min_dw=0）は除外、2021年（数週のみ）も除外 -> HW_A(18,19,20) + HW_B(18,19,20)
    assert (annual["min_dw"] >= 1).all()
    assert (annual["n_weeks"] >= 48).all()

    regimes = set(transitions["momentum_regime"].to_list())
    assert {
        "警戒：秋の実力80%割れ（春比 < 0.80）",
        "巡航：やや減速（0.80〜1.00）",
        "好調：秋に維持・加速（>= 1.00）",
    } <= regimes

    hw_a_2018 = transitions.filter((pl.col("hw") == "HW_A") & (pl.col("year") == 2018)).row(0, named=True)
    assert hw_a_2018["autumn_spring_sa_ratio"] == pytest.approx(0.60, abs=1e-10)
    assert hw_a_2018["next_year_yoy"] == pytest.approx(hw_a_2018["next_annual_units"] / hw_a_2018["annual_units"], abs=1e-10)
    assert hw_a_2018["gw_to_annual_mult"] == pytest.approx(hw_a_2018["annual_units"] / hw_a_2018["gw_cum_units"], abs=1e-10)


# ---------------------------------------------------------------------------
# 3. 数値等価テスト（1e-10 許容誤差）
# ---------------------------------------------------------------------------

def test_numerical_equivalence_gini_quantile_and_loocv_against_reference():
    # (a) 既知数列での Gini と floor_q20_52w の厳密一致
    known_units = [10_000 + ((i * 7919) % 50_000) for i in range(60)]
    known_units[0] = 200_000
    df_known = _make_hw_series(
        "KNOWN",
        n_weeks=60,
        units_fn=lambda i, dw, rd: known_units[i],
        sa_units_override=[float(u) for u in known_units],
    )
    res_known = g.summarize_early_lifecycle_features(df_known, horizon_weeks=52)
    row_known = res_known.row(0, named=True)
    assert row_known["gini_52w"] == pytest.approx(_ref_gini(known_units[:52]), abs=1e-10)
    assert row_known["floor_q20_52w"] == pytest.approx(
        _ref_linear_quantile(known_units[4:52], 0.20), abs=1e-10
    )

    # 均等分布・ゼロ列での Gini == 0.0
    df_equal = _make_hw_series(
        "EQUAL",
        n_weeks=52,
        units_fn=lambda i, dw, rd: 10_000,
        sa_units_override=[10_000.0] * 52,
    )
    assert g.summarize_early_lifecycle_features(df_equal, horizon_weeks=52)["gini_52w"][0] == pytest.approx(0.0, abs=1e-12)

    df_zero = _make_hw_series(
        "ZERO",
        n_weeks=52,
        units_fn=lambda i, dw, rd: 0,
        sa_units_override=[0.0] * 52,
    )
    assert g.summarize_early_lifecycle_features(df_zero, horizon_weeks=52)["gini_52w"][0] == pytest.approx(0.0, abs=1e-12)

    # (b) 4x4 OLS LOOCV / フルフィットが正規方程式の閉形式解と 1e-10 以内で一致すること
    panel = _make_multi_hw_panel(n_weeks=140)
    sa_df, _ = g.add_seasonal_adjusted_units(panel)
    res = g.summarize_early_lifecycle_features(
        sa_df, horizon_weeks=80, exclude_in_progress_hw=["INPROG"]
    )

    rows = res.to_dicts()
    mat_indices = [i for i, r in enumerate(rows) if r["is_mature"]]
    X_hum_all = [[1.0, math.log10(max(r["cum_horizon"], 1.0))] for r in rows]
    X_ai_all = [
        [
            1.0,
            math.log10(max(r["cum_horizon"], 1.0)),
            math.log10(max(r["yoy_same_season"], 1e-3)),
            r["gini_horizon"],
        ]
        for r in rows
    ]
    y_mat = [math.log10(max(rows[i]["total_units"], 1.0)) for i in mat_indices]

    for k, row_i in enumerate(mat_indices):
        train_hum = [X_hum_all[mat_indices[j]] for j in range(len(mat_indices)) if j != k]
        train_ai = [X_ai_all[mat_indices[j]] for j in range(len(mat_indices)) if j != k]
        train_y = [y_mat[j] for j in range(len(mat_indices)) if j != k]

        beta_h = _ref_ols_solve(train_hum, train_y)
        beta_a = _ref_ols_solve(train_ai, train_y)
        ref_h = 10.0 ** sum(X_hum_all[row_i][c] * beta_h[c] for c in range(2))
        ref_a = 10.0 ** sum(X_ai_all[row_i][c] * beta_a[c] for c in range(4))

        assert rows[row_i]["pred_human_units"] == pytest.approx(ref_h, rel=1e-10, abs=1e-10)
        assert rows[row_i]["pred_ai_units"] == pytest.approx(ref_a, rel=1e-10, abs=1e-10)

    # 非成熟（INPROG）行は全成熟ハードでのフィットと一致すること
    beta_h_full = _ref_ols_solve([X_hum_all[i] for i in mat_indices], y_mat)
    beta_a_full = _ref_ols_solve([X_ai_all[i] for i in mat_indices], y_mat)
    for i, r in enumerate(rows):
        if not r["is_mature"]:
            ref_h = 10.0 ** sum(X_hum_all[i][c] * beta_h_full[c] for c in range(2))
            ref_a = 10.0 ** sum(X_ai_all[i][c] * beta_a_full[c] for c in range(4))
            assert r["pred_human_units"] == pytest.approx(ref_h, rel=1e-10, abs=1e-10)
            assert r["pred_ai_units"] == pytest.approx(ref_a, rel=1e-10, abs=1e-10)


# ---------------------------------------------------------------------------
# 4. 境界条件・空結果・フォールバック
# ---------------------------------------------------------------------------

def test_add_seasonal_adjusted_units_empty_seasonal_table_fallback():
    df = _make_hw_series("SHORT", n_weeks=10)
    adjusted_df, seasonal_table = g.add_seasonal_adjusted_units(
        df, min_weeks_per_year=40, min_yearly_median=10_000_000
    )

    assert seasonal_table.is_empty()
    assert seasonal_table.columns == ["yweek", "n_obs", "seasonal_index"]
    assert seasonal_table.schema["yweek"] == df.schema["yweek"]
    assert seasonal_table.schema["n_obs"] == pl.UInt32
    assert seasonal_table.schema["seasonal_index"] == pl.Float64

    assert adjusted_df["seasonal_index"].to_list() == [1.0] * 10
    assert adjusted_df["sa_units"].to_list() == [float(u) for u in adjusted_df["units"].to_list()]


def test_summarize_early_lifecycle_features_empty_eligible_hw():
    # delta_week > 0 のみ -> 対象外 -> 空 DataFrame かつ厳密スキーマ
    df = _make_hw_series("LATE", start_delta_week=5, n_weeks=90).with_columns(
        pl.col("units").cast(pl.Float64).alias("sa_units")
    )
    res = g.summarize_early_lifecycle_features(df)

    assert res.is_empty()
    assert res.columns == EXPECTED_LIFECYCLE_COLUMNS
    assert res.schema["launch_date"] == pl.Date
    assert res.schema["observed_weeks"] == pl.Int64
    assert res.schema["is_mature"] == pl.Boolean
    assert res.schema["pred_ai_units"] == pl.Float64


@pytest.mark.parametrize("n_mature", [1, 2, 3])
def test_summarize_early_lifecycle_features_fewer_than_4_mature_hws_null_fallback(n_mature):
    frames = [
        _make_hw_series(f"M{i}", n_weeks=90).with_columns(
            pl.col("units").cast(pl.Float64).alias("sa_units")
        )
        for i in range(n_mature)
    ]
    frames.append(
        _make_hw_series("INPROG", n_weeks=90).with_columns(
            pl.col("units").cast(pl.Float64).alias("sa_units")
        )
    )
    res = g.summarize_early_lifecycle_features(
        pl.concat(frames),
        horizon_weeks=80,
        exclude_in_progress_hw=["INPROG"],
    )

    assert res.columns == EXPECTED_LIFECYCLE_COLUMNS
    assert res.height == n_mature + 1
    for col in ("pred_human_units", "pred_ai_units", "ape_human", "ape_ai"):
        assert res.schema[col] == pl.Float64
        assert res[col].null_count() == res.height


def test_summarize_early_lifecycle_features_4_mature_and_collinear_fallback():
    panel = _make_multi_hw_panel(n_weeks=120).filter(
        pl.col("hw").is_in(["WIN_A", "WIN_B", "MID_D", "LOW_F", "INPROG"])
    )
    sa_df, _ = g.add_seasonal_adjusted_units(panel)
    res_4 = g.summarize_early_lifecycle_features(
        sa_df, horizon_weeks=80, exclude_in_progress_hw=["INPROG"]
    )
    mat_4 = res_4.filter(pl.col("is_mature"))
    assert mat_4["pred_human_units"].null_count() == 0
    assert mat_4["pred_ai_units"].null_count() == 4
    assert mat_4["ape_ai"].null_count() == 4
    inprog_4 = res_4.filter(~pl.col("is_mature")).row(0, named=True)
    assert inprog_4["pred_human_units"] is not None
    assert inprog_4["pred_ai_units"] is not None

    # 同一特徴量（共線性あり）の成熟ハード群ではランク落ちせず null フォールバックすること
    collinear_frames = [
        _make_hw_series(f"COL_{i}", n_weeks=90).with_columns(
            pl.col("units").cast(pl.Float64).alias("sa_units")
        )
        for i in range(5)
    ]
    res_col = g.summarize_early_lifecycle_features(
        pl.concat(collinear_frames), horizon_weeks=80
    )
    assert res_col["pred_human_units"].null_count() == 5
    assert res_col["pred_ai_units"].null_count() == 5


def test_summarize_early_lifecycle_features_horizon_under_52_and_26():
    df_30 = _make_hw_series("SHORT30", n_weeks=30).with_columns(
        pl.col("units").cast(pl.Float64).alias("sa_units")
    )
    res_30 = g.summarize_early_lifecycle_features(df_30, horizon_weeks=30)
    assert res_30.columns == EXPECTED_LIFECYCLE_COLUMNS
    assert res_30.height == 1
    for col_52 in (
        "cum_52w",
        "future_mult_52w",
        "floor_q20_52w",
        "keep_rate_52w",
        "top4_share_52w",
        "gini_52w",
        "sa_h2_h1_52w",
    ):
        assert res_30.schema[col_52] == pl.Float64
        assert res_30[col_52][0] is None
    assert res_30["cum_26w"][0] is not None
    assert res_30["cum_horizon"][0] is not None

    df_20 = _make_hw_series("SHORT20", n_weeks=20).with_columns(
        pl.col("units").cast(pl.Float64).alias("sa_units")
    )
    res_20 = g.summarize_early_lifecycle_features(df_20, horizon_weeks=20)
    assert res_20["cum_26w"][0] is None
    assert res_20["keep_rate_26w"][0] is None


def test_evaluate_ma52w_drawdown_turning_points_empty_and_null_nan_ma52w():
    # 全ハードが 12 週未満 -> 空 summary かつ厳密スキーマ
    df_short = _make_hw_series("SHORT", n_weeks=65, ma52w_override=[10_000] * 65)
    valid_ts, summary = g.evaluate_ma52w_drawdown_turning_points(df_short, min_delta_week=56)
    assert valid_ts.height == 9
    assert summary.is_empty()
    assert summary.columns == EXPECTED_DRAWDOWN_SUMMARY_COLUMNS
    assert summary.schema["trigger_date"] == pl.Date
    assert summary.schema["trigger_delta_week"] == pl.Int64
    assert summary.schema["recovered_new_peak"] == pl.Boolean

    # Int64 null 含む ma52w と Float64 null/NaN 含む ma52w が安全にフィルタされること
    ma_int: list[int | None] = [None] * 56 + [None, 100_000, 90_000, 70_000] + [70_000] * 12
    df_int = _make_hw_series("INT_HW", n_weeks=72, ma52w_override=ma_int)
    _, sum_int = g.evaluate_ma52w_drawdown_turning_points(df_int, min_delta_week=56)
    assert sum_int.height == 1
    assert sum_int["crossed_threshold"][0] is True

    ma_float: list[float | None] = [None] * 56 + [float("nan"), 100_000.0, 90_000.0, 70_000.0] + [70_000.0] * 12
    df_flt = _make_hw_series("FLT_HW", n_weeks=72, ma52w_override=ma_float).with_columns(
        pl.col("ma52w").cast(pl.Float64)
    )
    valid_flt, sum_flt = g.evaluate_ma52w_drawdown_turning_points(df_flt, min_delta_week=56)
    assert valid_flt["ma52w"].null_count() == 0
    assert not valid_flt["ma52w"].is_nan().any()
    assert sum_flt.height == 1


def test_detect_sales_spikes_no_spikes_and_empty_annotation_df():
    df_flat = _make_hw_series(
        "FLAT",
        n_weeks=40,
        units_fn=lambda i, dw, rd: 10_000,
        sa_units_override=[10_000.0] * 40,
    )
    empty_ann = pl.DataFrame(
        schema={"hw": pl.String, "report_date": pl.Date, "level": pl.Int64, "note": pl.String}
    )

    events = g.detect_sales_spikes_and_regime_shifts(df_flat, annotation_df=empty_ann)
    assert events.is_empty()
    assert events.columns == EXPECTED_SPIKE_EVENTS_COLUMNS
    assert events.schema["report_date"] == pl.Date
    assert events.schema["spike_ratio"] == pl.Float64


def test_summarize_annual_momentum_transitions_empty_and_zero_spring_guard():
    # min_annual_units を満たさない場合 -> 空 DataFrame かつ厳密スキーマ
    df_small = _make_hw_series(
        "SMALL",
        launch_date=date(2017, 10, 1),
        n_weeks=120,
        units_fn=lambda i, dw, rd: 100,
        sa_units_override=[100.0] * 120,
    )
    annual_empty, trans_empty = g.summarize_annual_momentum_transitions(df_small)
    assert annual_empty.is_empty()
    assert trans_empty.is_empty()
    assert annual_empty.columns == EXPECTED_ANNUAL_COLUMNS
    assert trans_empty.columns == EXPECTED_TRANSITIONS_COLUMNS

    # spring_sa_median == 0 のときに 0 除算や "好調" 誤分類が起きず null になること
    def _spring_zero_fn(i: int, dw: int, rd: date) -> int:
        return 10_000 if rd.month not in (2, 3, 4) else 5_000

    df_zero_spring = _make_hw_series(
        "ZSP",
        launch_date=date(2017, 10, 1),
        n_weeks=160,
        units_fn=_spring_zero_fn,
    )
    sa_list = [
        0.0 if rd.month in (2, 3, 4) else 5_000.0
        for rd in df_zero_spring["report_date"].to_list()
    ]
    df_zero_spring = df_zero_spring.with_columns(
        pl.Series("sa_units", sa_list, dtype=pl.Float64)
    )
    annual_z, trans_z = g.summarize_annual_momentum_transitions(df_zero_spring)
    assert not annual_z.is_empty()
    assert not trans_z.is_empty()
    assert annual_z["autumn_spring_sa_ratio"].null_count() == annual_z.height
    assert trans_z["momentum_regime"].null_count() == trans_z.height


# ---------------------------------------------------------------------------
# 5. 例外・入力バリデーション網羅
# ---------------------------------------------------------------------------

def test_non_dataframe_inputs_raise_type_error():
    base = _make_hw_series("NSW", n_weeks=5).with_columns(
        pl.col("units").cast(pl.Float64).alias("sa_units")
    )
    for fn in (
        g.add_seasonal_adjusted_units,
        g.summarize_early_lifecycle_features,
        g.evaluate_ma52w_drawdown_turning_points,
        g.detect_sales_spikes_and_regime_shifts,
        g.summarize_annual_momentum_transitions,
    ):
        with pytest.raises(TypeError):
            fn({"hw": ["NSW"]})  # type: ignore[arg-type]
        with pytest.raises(TypeError):
            fn(base.lazy())  # type: ignore[arg-type]

    with pytest.raises(TypeError):
        g.detect_sales_spikes_and_regime_shifts(base, annotation_df={"hw": ["NSW"]})  # type: ignore[arg-type]


def test_empty_dataframe_raises_value_error():
    empty_df = _make_hw_series("NSW", n_weeks=5).with_columns(
        pl.col("units").cast(pl.Float64).alias("sa_units")
    ).head(0)
    for fn in (
        g.add_seasonal_adjusted_units,
        g.summarize_early_lifecycle_features,
        g.evaluate_ma52w_drawdown_turning_points,
        g.detect_sales_spikes_and_regime_shifts,
        g.summarize_annual_momentum_transitions,
    ):
        with pytest.raises(ValueError, match="販売実績"):
            fn(empty_df)


def test_missing_columns_and_missing_sa_units_raise_value_error():
    base = _make_hw_series("NSW", n_weeks=5).with_columns(
        pl.col("units").cast(pl.Float64).alias("sa_units")
    )
    for fn in (
        g.add_seasonal_adjusted_units,
        g.summarize_early_lifecycle_features,
        g.evaluate_ma52w_drawdown_turning_points,
        g.detect_sales_spikes_and_regime_shifts,
        g.summarize_annual_momentum_transitions,
    ):
        with pytest.raises(ValueError, match="必要な列"):
            fn(pl.DataFrame({"other": [1]}))

    without_sa = base.drop("sa_units")
    for fn in (
        g.summarize_early_lifecycle_features,
        g.detect_sales_spikes_and_regime_shifts,
        g.summarize_annual_momentum_transitions,
    ):
        with pytest.raises(ValueError, match="sa_units"):
            fn(without_sa)

    with pytest.raises(ValueError, match="必要な列"):
        g.detect_sales_spikes_and_regime_shifts(
            base, annotation_df=pl.DataFrame({"hw": ["NSW"]})
        )


def test_null_or_nan_in_required_numeric_columns_raises_value_error():
    base = _make_hw_series("NSW", n_weeks=5).with_columns(
        pl.col("units").cast(pl.Float64).alias("sa_units")
    )

    with_null_units = base.with_columns(
        pl.when(pl.col("delta_week") == 0)
        .then(None)
        .otherwise(pl.col("units"))
        .alias("units")
    )
    with_nan_sa = base.with_columns(
        pl.when(pl.col("delta_week") == 0)
        .then(float("nan"))
        .otherwise(pl.col("sa_units"))
        .alias("sa_units")
    )

    for fn in (
        g.add_seasonal_adjusted_units,
        g.summarize_early_lifecycle_features,
        g.detect_sales_spikes_and_regime_shifts,
        g.summarize_annual_momentum_transitions,
    ):
        with pytest.raises(ValueError, match="null"):
            fn(with_null_units)

    for fn in (
        g.summarize_early_lifecycle_features,
        g.detect_sales_spikes_and_regime_shifts,
        g.summarize_annual_momentum_transitions,
    ):
        with pytest.raises(ValueError, match="NaN"):
            fn(with_nan_sa)


@pytest.mark.parametrize(
    ("fn", "kwargs", "exc_type"),
    [
        # bool 拒否 & 範囲外パラメータ
        (g.add_seasonal_adjusted_units, {"min_launch_offset_weeks": True}, ValueError),
        (g.add_seasonal_adjusted_units, {"min_launch_offset_weeks": -1}, ValueError),
        (g.add_seasonal_adjusted_units, {"min_weeks_per_year": 0}, ValueError),
        (g.add_seasonal_adjusted_units, {"min_yearly_median": -1}, ValueError),
        (g.add_seasonal_adjusted_units, {"min_yearly_median": True}, ValueError),
        (g.summarize_early_lifecycle_features, {"horizon_weeks": 0}, ValueError),
        (g.summarize_early_lifecycle_features, {"horizon_weeks": True}, ValueError),
        (g.summarize_early_lifecycle_features, {"steady_threshold_units": -1}, ValueError),
        (g.summarize_early_lifecycle_features, {"winner_threshold_units": 0}, ValueError),
        (g.summarize_early_lifecycle_features, {"exclude_in_progress_hw": "NS2"}, TypeError),
        (g.summarize_early_lifecycle_features, {"exclude_in_progress_hw": [123]}, TypeError),
        (g.evaluate_ma52w_drawdown_turning_points, {"min_delta_week": -1}, ValueError),
        (g.evaluate_ma52w_drawdown_turning_points, {"drawdown_threshold": 0.0}, ValueError),
        (g.evaluate_ma52w_drawdown_turning_points, {"drawdown_threshold": 1.5}, ValueError),
        (g.evaluate_ma52w_drawdown_turning_points, {"drawdown_threshold": True}, ValueError),
        (g.evaluate_ma52w_drawdown_turning_points, {"recovery_margin": -0.1}, ValueError),
        (g.detect_sales_spikes_and_regime_shifts, {"spike_threshold": 1.0}, ValueError),
        (g.detect_sales_spikes_and_regime_shifts, {"spike_threshold": True}, ValueError),
        (g.detect_sales_spikes_and_regime_shifts, {"pre_window": 0}, ValueError),
        (g.detect_sales_spikes_and_regime_shifts, {"post_window": 0}, ValueError),
        (g.detect_sales_spikes_and_regime_shifts, {"min_pre_baseline": -1.0}, ValueError),
        (g.detect_sales_spikes_and_regime_shifts, {"cooldown_weeks": 0}, ValueError),
        (g.detect_sales_spikes_and_regime_shifts, {"hw_action_keywords": "値下げ"}, TypeError),
        (g.summarize_annual_momentum_transitions, {"min_weeks": 0}, ValueError),
        (g.summarize_annual_momentum_transitions, {"min_weeks": True}, ValueError),
        (g.summarize_annual_momentum_transitions, {"min_annual_units": -1}, ValueError),
        (g.summarize_annual_momentum_transitions, {"gw_yday_cutoff": 0}, ValueError),
        (g.summarize_annual_momentum_transitions, {"gw_yday_cutoff": 367}, ValueError),
    ],
)
def test_invalid_parameter_types_and_ranges(fn, kwargs, exc_type):
    df = _make_hw_series("NSW", n_weeks=60).with_columns(
        pl.col("units").cast(pl.Float64).alias("sa_units")
    )
    with pytest.raises(exc_type):
        fn(df, **kwargs)
