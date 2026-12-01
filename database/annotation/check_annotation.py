#!/usr/bin/env python3
"""カレントディレクトリの注釈CSVを機種別・期間別に検査する。"""

import argparse
import csv
from collections import Counter
from datetime import date
from pathlib import Path


CSV_PATH = Path("game_annotation.csv")
YEARLY_LIMITS = {1: 1, 2: 3, 3: 6, 4: 12}
MONTHLY_LIMITS = {4: 1}
YEARLY_MINIMUMS = {1: 1, 2: 2, 3: 4}
DATE_HYPHENS = str.maketrans("‐‑‒–—−", "------")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--low", action="store_true", help="年ごとの件数不足も警告する")
    args = parser.parse_args()

    yearly = Counter()
    monthly = Counter()
    machine_years = set()
    problems = []

    try:
        with CSV_PATH.open(encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source, strict=True)
            if not {"date", "hw", "level"}.issubset(reader.fieldnames or []):
                print(f"NG {CSV_PATH}: date、hw、level 列が必要です")
                return 1

            for row in reader:
                hw = (row["hw"] or "").strip()
                location = f"{CSV_PATH}:{reader.line_num} {hw or '機種未入力'}"
                try:
                    if not hw:
                        raise ValueError("機種を入力してください")
                    raw_date = (row["date"] or "").translate(DATE_HYPHENS)
                    try:
                        day = date.fromisoformat(raw_date)
                    except ValueError:
                        raise ValueError(f"日付が不正です ({raw_date!r})") from None
                    raw_level = (row["level"] or "").strip()
                    if raw_level not in {"1", "2", "3", "4", "5"}:
                        raise ValueError(f"level は1〜5の整数が必要です ({raw_level!r})")
                    level = int(raw_level)
                except ValueError as error:
                    problems.append(f"{location}: {error}")
                    continue

                machine_years.add((hw, day.year))
                for threshold in YEARLY_LIMITS:
                    if level <= threshold:
                        yearly[hw, day.year, threshold] += 1
                for threshold in MONTHLY_LIMITS:
                    if level <= threshold:
                        monthly[hw, day.year, day.month, threshold] += 1
    except (OSError, UnicodeError, csv.Error) as error:
        print(f"NG {CSV_PATH}: {error}")
        return 1

    for (hw, year, threshold), count in sorted(yearly.items()):
        limit = YEARLY_LIMITS[threshold]
        if count > limit:
            problems.append(f"{hw} {year}年 level {threshold}以下: {count}件（上限{limit}件）")
    for (hw, year, month, threshold), count in sorted(monthly.items()):
        limit = MONTHLY_LIMITS[threshold]
        if count > limit:
            problems.append(
                f"{hw} {year}年{month}月 level {threshold}以下: {count}件（上限{limit}件）"
            )

    if args.low:
        for hw, year in sorted(machine_years):
            for threshold, minimum in YEARLY_MINIMUMS.items():
                count = yearly[hw, year, threshold]
                if count < minimum:
                    print(
                        f"警告 {hw} {year}年 level {threshold}以下: "
                        f"{count}件（下限{minimum}件）"
                    )

    if problems:
        for problem in problems:
            print(f"NG {problem}")
        return 1

    print("OK 注釈レベルは機種別・期間別の上限内です")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
