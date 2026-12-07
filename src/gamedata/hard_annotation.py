# Game Annotation取得用のユーティリティ関数群

from datetime import datetime, date
import unicodedata
import polars as pl
from typing import List, TypedDict, Dict, Any
from .data_source import read_tables
from .mode import Mode, parse_mode

# ISO 8601形式の曜日定数
ISO_MONDAY = 1
ISO_SUNDAY = 7

_annotation_dataframe: pl.DataFrame | None = None


def load_hard_annotation(no_cache: bool = False) -> pl.DataFrame:
    """
    選択中のデータソースからハードウェアアノテーションを読み込む。

    Args:
        no_cache (bool): Trueの場合はキャッシュを無視してデータを再読み込みする。

    Returns:
        pl.DataFrame: ハードウェアアノテーションデータのDataFrame。

        DataFrameのカラム構成:
        - id (Int64): アノテーションのID
        - annotation_date (Date): アノテーション登録日
        - hw (String): ゲームハードの識別子
        - note (String): アノテーションの内容
        - desc (String): 記事作成向けの補足・背景情報。空欄は note で補う。
        - keywords (String): 検索用キーワード（`|` 区切り、NULL許容）
        - level (Int64): アノテーションのレベル
        - report_date (Date): 対象の集計日
        - launch_date (Date): 発売日
        - delta_week (Int32): 発売日から何週間後か
        - year (Int32): report_dateの年
        - month (Int8): report_dateの月
        - delta_year (Int32): 発売年から何年後か
        - delta_month (Int32): 発売日から何ヶ月後か
        - q_num (Int8): report_dateの四半期番号（1-4）
        - fiscal_year (Int16): 4月始まりの会計年度
        - fiscal_month (Int8): 4月を1とする会計月
        - index_week (Int32): 発売から何週目か（1始まり）
        - index_month (Int16): 発売から何ヶ月目か（1始まり）
        - index_year (Int16): 発売から何年目か（1始まり）
        - fq_num (Int8): fiscal_year内の四半期番号（1-4）
    """
    global _annotation_dataframe

    if _annotation_dataframe is not None and not no_cache:
        return _annotation_dataframe.clone()
    info, annotation = read_tables("gamehard_info", "gamehard_annotation")
    desc = pl.col("desc")
    note = pl.col("note")
    annotation = annotation.with_columns(
        pl.when(
            (desc.str.strip_chars().fill_null("") == "") & (note.str.strip_chars() != "")
        )
        .then(note)
        .otherwise(desc)
        .alias("desc")
    )
    df = _delta_annotation(annotation.rename({"date": "annotation_date"}), info)
    df = _refine_annotation(df)

    _annotation_dataframe = df

    return _annotation_dataframe.clone()


def _delta_annotation(
    annotation_df: pl.DataFrame, info_df: pl.DataFrame
) -> pl.DataFrame:
    """
    annotation_dfにinfo_dfのlaunch_dateを結合し、report_dateとlaunch_dateの
    差分からdelta_weekを計算して追加する関数。
    Args:
        annotation_df (pl.DataFrame): ハードウェアアノテーションデータ
        info_df (pl.DataFrame): ハードウェア情報データ
    Returns:
        pl.DataFrame: delta_weekが追加されたハードウェアアノテーションデータ
    """
    df_event_merged = annotation_df.join(
        info_df, left_on="hw", right_on="id", how="left"
    )
    df_event_merged = df_event_merged.with_columns(
        ((pl.col("report_date") - pl.col("launch_date")).dt.total_days() // 7)
        .cast(pl.Int32)
        .alias("delta_week")
    )

    df_event_merged = df_event_merged.select(
        [
            "id",
            "annotation_date",
            "hw",
            "note",
            "desc",
            "keywords",
            "level",
            "report_date",
            "launch_date",
            "delta_week",
        ]
    )
    return df_event_merged


def _refine_annotation(annotation_df: pl.DataFrame) -> pl.DataFrame:
    """
    annotation_dfを様々な販売情報と結合できるように､日付関係のカラムを追加する｡
    Args:
        annotation_df (pl.DataFrame): ハードウェアアノテーションデータ
    Returns:
        pl.DataFrame: 日付関係のカラムが追加されたハードウェアアノテーションデータ
    """
    annotation_df = (
        annotation_df.with_columns(
            pl.col("report_date").dt.year().alias("year"),
            pl.col("report_date").dt.month().alias("month"),
            (pl.col("report_date").dt.year() - pl.col("launch_date").dt.year()).alias(
                "delta_year"
            ),
            (
                (pl.col("report_date").dt.year() - pl.col("launch_date").dt.year()) * 12
                + (pl.col("report_date").dt.month() - pl.col("launch_date").dt.month())
            ).alias("delta_month"),
        )
        .with_columns(
            q_num=pl.col("report_date").dt.quarter().cast(pl.Int8),
            fiscal_year=pl.when(pl.col("month") <= 3)
            .then(pl.col("year"))
            .otherwise(pl.col("year") + 1)
            .cast(pl.Int16),
            fiscal_month=(((pl.col("month") + 8) % 12) + 1).cast(pl.Int8),
            index_week=(pl.col("delta_week") + 1).cast(pl.Int32),
            index_month=(pl.col("delta_month") + 1).cast(pl.Int16),
            index_year=(pl.col("delta_year") + 1).cast(pl.Int16),
        )
        .with_columns(
            fq_num=((pl.col("fiscal_month") - 1) // 3 + 1).cast(pl.Int8),
        )
    )
    return annotation_df


def _summarize_annotation(annotation_df: pl.DataFrame, mode_enum: Mode) -> pl.DataFrame:
    # 空の集合でも、後続の販売データとの結合に使う日付列の型を保つ。
    if annotation_df.is_empty():
        return annotation_df

    period_columns = {
        Mode.WEEK: ["delta_week"],
        Mode.MONTH: ["year", "month"],
        Mode.QUARTER: ["year", "q_num"],
        Mode.FISCAL_QUARTER: ["fiscal_year", "fq_num"],
        Mode.YEAR: ["year"],
        Mode.FISCAL_YEAR: ["fiscal_year"],
    }[mode_enum]
    keys = ["hw", *period_columns]

    # レベルが同じときは、入力順で先にある注釈を採用する。
    return (
        annotation_df.sort("level", nulls_last=True, maintain_order=True)
        .unique(subset=keys, keep="first", maintain_order=True)
        .select(*keys, pl.all().exclude(keys))
        .sort(period_columns)
    )


def summarize_annotation(
    annotation_df: pl.DataFrame, mode: str = "week"
) -> pl.DataFrame:
    mode_enum = parse_mode(mode)
    return _summarize_annotation(annotation_df, mode_enum)


def join_annotation(
    sales_df: pl.DataFrame,
    delta: bool = False,
    mode: str = "week",
    level: int = 5,
    hw_col: str | None = None,
) -> pl.DataFrame:
    """販売データにアノテーション情報を結合して返す関数。

    Args:
    sales_df (pl.DataFrame): 販売データのDataFrame。含まれているカラムを調べ､結合ロジックを判定する｡
    delta (bool): Trueの場合、相対日付カラムを使用して結合する。Falseの場合 絶対日付カラムで結合する。デフォルトはFalse。
    mode (str): 結合に使用するモードを指定する文字列。デフォルトは"week"で、"week", "month", "quarter", "year", "fiscal_quarter", "fiscal_year"のいずれかを指定する必要があります。
    level (int): 表示するアノテーションの最大レベル（0〜5）。既定値は5。0は非表示。

    Returns:
    pl.DataFrame: sales_dfにアノテーション情報を左結合したDataFrame。追加される主なカラムは以下の通りです。
        - id (Int64): アノテーションのID
        - annotation_date (Date): アノテーション登録日
        - note (String): アノテーションの内容
        - desc (String): 注釈の補足・背景情報（NULLの場合がある）
        - level (Int64): アノテーションのレベル
        - launch_date_right (Date): アノテーション側の発売日（sales_dfにlaunch_dateがある場合）
        - *_right: sales_dfと重複するアノテーション側の日付・相対日付カラム
    """

    def contains_all(main_list: list[str], required: list[str]) -> bool:
        """main_list が required の全要素を含んでいるか確認"""
        return set(required).issubset(set(main_list))

    mode_enum = parse_mode(mode)
    annotation_df = load_hard_annotation().filter(pl.col("level").is_between(1, level))
    annotation_df = _summarize_annotation(annotation_df, mode_enum)
    if hw_col is not None:
        # カラム名 hw_col の内容を hw カラムにコピー (結合のため)
        sales_df = sales_df.with_columns(pl.col(hw_col).alias("hw"))

    if delta:  # Delta mode
        if contains_all(sales_df.columns, ["delta_week"]) and mode_enum == Mode.WEEK:
            # Weekly mode
            sales_df = sales_df.join(
                other=annotation_df, on=["hw", "delta_week"], how="left"
            )
            return sales_df

        if contains_all(sales_df.columns, ["index_week"]) and mode_enum == Mode.WEEK:
            # Weekly mode
            sales_df = sales_df.join(
                other=annotation_df, on=["hw", "index_week"], how="left"
            )
            return sales_df

        if contains_all(sales_df.columns, ["delta_month"]) and mode_enum == Mode.MONTH:
            # Monthly mode
            sales_df = sales_df.join(
                other=annotation_df, on=["hw", "delta_month"], how="left"
            )
            return sales_df

        if contains_all(sales_df.columns, ["index_month"]) and mode_enum == Mode.MONTH:
            # Monthly mode
            sales_df = sales_df.join(
                other=annotation_df, on=["hw", "index_month"], how="left"
            )
            return sales_df

        if contains_all(sales_df.columns, ["delta_year"]) and mode_enum == Mode.YEAR:
            # Yearly mode
            sales_df = sales_df.join(
                other=annotation_df, on=["hw", "delta_year"], how="left"
            )
            return sales_df

        if contains_all(sales_df.columns, ["index_year"]) and mode_enum == Mode.YEAR:
            # Yearly mode
            sales_df = sales_df.join(
                other=annotation_df, on=["hw", "index_year"], how="left"
            )
            return sales_df

    else:  # Absolute date mode
        if contains_all(sales_df.columns, ["report_date"]) and mode_enum == Mode.WEEK:
            # Weekly mode
            sales_df = sales_df.join(
                other=annotation_df, on=["hw", "report_date"], how="left"
            )
            return sales_df

        if (
            contains_all(sales_df.columns, ["year", "month"])
            and mode_enum == Mode.MONTH
        ):
            # Monthly mode
            sales_df = sales_df.join(
                other=annotation_df, on=["hw", "year", "month"], how="left"
            )
            return sales_df

        if (
            contains_all(sales_df.columns, ["year", "q_num"])
            and mode_enum == Mode.QUARTER
        ):
            # Quarterly mode
            sales_df = sales_df.join(
                other=annotation_df, on=["hw", "year", "q_num"], how="left"
            )
            return sales_df

        if (
            contains_all(sales_df.columns, ["year", "fq_num"])
            and mode_enum == Mode.FISCAL_QUARTER
        ):
            # Fiscal Quarterly mode
            sales_df = sales_df.join(
                other=annotation_df, on=["hw", "year", "fq_num"], how="left"
            )
            return sales_df

        if contains_all(sales_df.columns, ["year"]) and mode_enum == Mode.YEAR:
            # Yearly mode
            sales_df = sales_df.join(other=annotation_df, on=["hw", "year"], how="left")
            return sales_df

    raise ValueError("sales_dfのカラムに結合に必要なカラムが見つかりませんでした。")


def _normalize_search_term(term: str) -> str:
    return unicodedata.normalize("NFKC", term).strip().lower()


def search_annotation(
    query: str | list[str],
    *,
    hw: str | list[str] | None = None,
    level: int | None = None,
) -> pl.DataFrame:
    """イベント名やキーワードでハードウェアアノテーションを検索する。

    `load_hard_annotation()` が返すキャッシュ済み DataFrame 上で、`note`・`desc`・
    `keywords` の3カラムに対して Unicode NFKC 正規化＋小文字化を適用した
    リテラル部分一致検索（OR）を行う。

    Args:
        query (str | list[str]): 検索語または検索語のリスト。リスト指定時はいずれかに
            一致する行を返す（OR検索）。空白のみの語は無視され、有効な語が残らない場合は
            スキーマを保持した空の DataFrame を返す。
        hw (str | list[str] | None): 絞り込むゲームハード識別子（単一または複数）。
            None の場合は機種で絞り込まない。
        level (int | None): 絞り込む重要度レベルの上限（`1 <= level <= 指定値`）。
            0 以下を指定した場合は空の DataFrame を返す。None の場合はレベルで絞り込まない。

    Returns:
        pl.DataFrame: 一致したアノテーションの DataFrame（`load_hard_annotation()` と同じスキーマ）。
            `annotation_date` 昇順、`level` 昇順、`id` 昇順でソートされる。
            該当なしの場合はスキーマを保持した空の DataFrame を返す。
    """
    df = load_hard_annotation()

    raw_terms = [query] if isinstance(query, str) else list(query)
    terms = list(
        dict.fromkeys(
            normalized
            for term in raw_terms
            if (normalized := _normalize_search_term(term))
        )
    )
    if not terms:
        return df.head(0)

    if hw is not None:
        hw_values = [hw] if isinstance(hw, str) else list(hw)
        df = df.filter(pl.col("hw").is_in(hw_values))

    if level is not None:
        if level <= 0:
            return df.head(0)
        df = df.filter(pl.col("level").is_between(1, level))

    if df.is_empty():
        return df

    search_columns = ("note", "desc", "keywords")
    normalized_cols = [
        pl.col(col).str.normalize("NFKC").str.to_lowercase() for col in search_columns
    ]
    condition = pl.any_horizontal(
        [
            col_expr.str.contains(term, literal=True).fill_null(False)
            for col_expr in normalized_cols
            for term in terms
        ]
    )
    return df.filter(condition).sort(["annotation_date", "level", "id"], nulls_last=True)
