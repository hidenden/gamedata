---
name: annotation-raw
description: "Collect confirmed Japanese game release schedules for the current and next month from 4Gamer and Famitsu, diff against database/annotation/game_annotation.csv, and save unregistered titles and release-date changes to database/annotation/raw/YYYYMMDD.csv. Use when gathering upcoming release candidates for manual annotation review; not for editing game_annotation.csv, DB updates, or git operations."
---

# Annotation Raw Release Collector

Collect confirmed Japanese game release schedules for the current month and next month from 4Gamer and Famitsu, compare them against `database/annotation/game_annotation.csv`, and write the diff to `database/annotation/raw/YYYYMMDD.csv` for manual review and transcription.

## Scope and Sources

- **Sources**: 4Gamer (`4gamer.net`) and Famitsu (`famitsu.com`).
- **Date window**: Only **confirmed** release dates (`YYYY-MM-DD`) within the **current month and next month** based on the local execution date (`YYYYMMDD`). Exclude TBD / unconfirmed dates (e.g., "今冬", "2027年予定") and any release dated after the end of next month.
- **Target hardware (`hw`)**: Only titles releasable on the following 5 codes. Exclude PC (Steam/Epic), mobile (iOS/Android), and standalone VR titles.
  - Nintendo Switch 2 / Switch 2 → `NS2`
  - Nintendo Switch / Switch → `NSW`
  - PlayStation 5 / PS5 → `PS5`
  - PlayStation 4 / PS4 → `PS4`
  - Xbox Series X|S / Xbox Series X / Xbox Series S → `XSX`

## Inclusion, Exclusion, and `level` Rules

- **Multi-platform titles**: Output **one row per target hardware**.
- **Same-day editions**: Merge edition variants released on the same day (e.g., 通常版, 限定版, コレクターズエディション, デラックス版) into **one row** per `(date, hw, title)`.
- **Packaged new releases**: `level = 6` (indicates unreviewed by a human).
- **Download-only titles (DL専売)**: Include with `level = 7`.
- **DLC and expansion packs (DLC・拡張パック)**: Include with `level = 7`.
- **Budget re-releases (廉価版 / Best版 / 新価格版)**: **Exclude**.
- Never assign `level` 1–5; those are reserved for human curation in `game_annotation.csv`.

## Source Merging and Deduplication

1. Collect confirmed release schedules for the current and next month from both 4Gamer and Famitsu.
2. Deduplicate matching titles across the two sources into a single row per `(hw, title)`.
3. If 4Gamer and Famitsu disagree on release date, title spelling, or release format (packaged vs DL-only), **prioritize 4Gamer**.

## Diffing Against `database/annotation/game_annotation.csv`

1. Read `database/annotation/game_annotation.csv` (matching against `hw`, `desc`, `note`, and `keywords`, accounting for minor punctuation, spacing, or subtitle variations).
2. **Already registered with the same release date**: Exclude from the output CSV.
3. **Unregistered titles**: Include in the output CSV.
4. **Release-date changes (発売日変更)**: If a title already exists in `game_annotation.csv` for that `hw` but its confirmed release date has changed, **include it in the output CSV** with the new `date` and append `（発売日変更: 旧YYYY-MM-DD）` to `desc` (ensuring the keyword `発売日変更` is included).

## Column Generation

Use the 6 columns of `database/annotation/game_annotation.csv` followed by 2 review-only columns (`pub`, `URL`) for human triage:

`date,hw,note,level,desc,keywords,pub,URL`

- `date`: `YYYY-MM-DD` using ASCII hyphens (`-`) only.
- `hw`: One of `NS2`, `NSW`, `PS5`, `PS4`, `XSX`.
- `note`: Short, chart-friendly Japanese label matching the conventions in `game_annotation.csv` (e.g., `MHワイルズ`, `DQM4`, `P4R`, `FF7R3`).
- `level`: `6` (packaged new release) or `7` (DL-only / DLC / expansion pack).
- `desc`: Official Japanese title (plus `（発売日変更: 旧YYYY-MM-DD）` when reporting a date change).
- `keywords`: Pipe-separated (`|`) search aliases such as English/romaji titles, common abbreviations, or series names (e.g., `モンハンワイルズ|MHWs|Monster Hunter Wilds`). Leave empty only if no useful alias exists.
- `pub`: Publisher (販売元) name in Japanese/official notation (e.g., `スクウェア・エニックス`, `セガ`, `カプコン`). Review-only; not copied into `game_annotation.csv`.
- `URL`: Official homepage URL of the game (leave empty if not found). Do not use search redirect URLs; use the direct official URL or leave blank. Review-only; not copied into `game_annotation.csv`.

## Output File and Formatting

- **Path**: `database/annotation/raw/YYYYMMDD.csv` (execution date; create `database/annotation/raw/` if it does not exist; **overwrite** if a file for the same day already exists).
- **Sort order**: `date` ascending, then `desc` ascending, then `hw` ascending.
- **Encoding & line endings**: UTF-8 (no BOM), LF (`\n`).
- **CSV formatting**: Standard CSV quoting — wrap any field containing `,`, `"`, or newlines in double quotes (`"`). Trim all leading and trailing whitespace from every field.
- **Verification**: Before finishing, verify the generated CSV programmatically (e.g., with Python `csv.DictReader`) to confirm:
  - Header is `date,hw,note,level,desc,keywords,pub,URL`
  - Every `date` is valid `YYYY-MM-DD` within the current or next month
  - Every `hw` is in `{NS2, NSW, PS5, PS4, XSX}`
  - Every `level` is `6` or `7`
  - No field has leading or trailing whitespace, and line endings are LF

## Boundaries and Handoff

- Do **not** edit `database/annotation/game_annotation.csv` (transcription is manual).
- Do **not** run `refresh_annotation.py` or modify the SQLite database.
- Do **not** run `git add`, `git commit`, or `git push` (`database/annotation/raw/` is gitignored).
- After writing the file, report concisely:
  - Output file path and covered months
  - Total rows written (breakdown by `level = 6` vs `level = 7`, and by `hw`)
  - Any detected **発売日変更** entries (`old_date` → `new_date`)
  - Any titles or source pages that had ambiguities or could not be retrieved
