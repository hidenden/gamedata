"""Static annotation-level policy for AI-facing editorial decisions.

The values intentionally mirror ``database/annotation/level.md``. Runtime
code never reads that document, so the catalog works from any notebook cwd.
"""

from copy import deepcopy

from .models import record


_LEVELS = (
    ("非表示", "注釈を表示しない", "disabled"),
    ("年に3件", "年に3件の表示密度", "mention_when_relevant"),
    ("年に6件", "年に6件の表示密度", "mention_when_relevant"),
    ("月に1件", "月に1件（年に12件）の表示密度", "mention_if_explanatory"),
    ("月に2件", "月に2件（年に24件）の表示密度", "usually_omit"),
    ("全件表示", "全件を表示対象とする（年に52件が目安）", "omit_unless_article_topic"),
)

_BANDS = tuple(
    {
        "min_level": level,
        "max_level": level,
        "label": label,
        "logical_meaning": density,
        "chart_visibility": density,
        "editorial_priority": priority,
        "examples": [],
    }
    for level, (label, density, priority) in enumerate(_LEVELS)
)

_EDITORIAL_RULES = [
    "レベルは表示・記事化の優先度であり、販売変化との因果関係を保証しない。",
    "対象ハードと記事対象期間に関係しない注釈は、レベルにかかわらず記事に書かない。",
    "発売前のイベントは、販売データに反映される集計週を確認してから言及する。",
]


def _validate_level(level: int) -> None:
    if isinstance(level, bool) or not isinstance(level, int):
        raise TypeError("level must be an integer between 0 and 5")
    if not 0 <= level < len(_BANDS):
        raise ValueError("level must be an integer between 0 and 5")


def _validate_flag(name: str, value: bool) -> None:
    if not isinstance(value, bool):
        raise TypeError(f"{name} must be bool")


def annotation_level_policy() -> dict:
    """Return the static annotation-level policy without reading files or a DB."""
    return record(
        "guide:annotation_levels",
        "注釈レベルの表示密度と記事化判断の方針",
        policy_version=2,
        runtime_source="Pythonの静的定数。database/annotation/level.mdは実行時に読まない",
        bands=deepcopy(_BANDS),
        editorial_rules=list(_EDITORIAL_RULES),
    )


def annotation_level_guidance(
    level: int,
    *,
    related_hardware: bool = True,
    in_reporting_window: bool = True,
    explains_sales_change: bool = False,
    is_article_topic: bool = False,
) -> dict:
    """Return a deterministic editorial decision for one annotation level."""
    _validate_level(level)
    for name, value in (
        ("related_hardware", related_hardware),
        ("in_reporting_window", in_reporting_window),
        ("explains_sales_change", explains_sales_change),
        ("is_article_topic", is_article_topic),
    ):
        _validate_flag(name, value)

    band = _BANDS[level]
    relevant = related_hardware and in_reporting_window
    priority = band["editorial_priority"]
    if priority == "disabled":
        should_mention = False
        reason = "レベル0は注釈を表示しない設定のため"
    elif not relevant:
        should_mention = False
        reason = "対象ハードまたは記事対象期間に関係しないため"
    elif priority == "mention_when_relevant":
        should_mention = True
        reason = "重要度が高く、対象ハード・期間に関係するため"
    elif priority == "mention_if_explanatory":
        should_mention = explains_sales_change or is_article_topic
        reason = (
            "販売変化の説明または記事テーマに必要なため"
            if should_mention
            else "販売変化の説明にも記事テーマにも必要ではないため"
        )
    else:
        should_mention = is_article_topic
        reason = (
            "記事テーマそのものに当たるため"
            if should_mention
            else "軽微な出来事であり記事テーマではないため"
        )

    result = deepcopy(band)
    result.update(
        {
            "level": level,
            "related_hardware": related_hardware,
            "in_reporting_window": in_reporting_window,
            "explains_sales_change": explains_sales_change,
            "is_article_topic": is_article_topic,
            "should_consider": relevant and priority not in {"disabled", "omit_unless_article_topic"},
            "should_mention": should_mention,
            "reason": reason,
        }
    )
    return result
