---
name: annotation-raw
description: "Collect confirmed Japanese game release schedules for the current and next month from 4Gamer and Famitsu, save to database/annotation/raw/YYYYMMDD.csv, and replace the candidates tab in the master Google Spreadsheet via gsheets CLI. Does not deduplicate against game_annotation.csv or touch the master tab or SQLite DB."
---

# Annotation Raw Release Collector

Collect confirmed Japanese game release schedules for the current month and next month from 4Gamer and Famitsu, save them to `database/annotation/raw/YYYYMMDD.csv`, and replace the `candidates` tab in the master Google Spreadsheet via `gsheets` CLI for review and GAS merging.

## Target Spreadsheet

- **Spreadsheet ID**: `1sNq9UXPHPsEfwqhP8IXWReKJMN8xARO7PrMMy45s9Ko`
- **Target tab**: `candidates` (fixed tab)
- **Columns**: `A:H` = `date, hw, note, level, desc, keywords, pub, URL`
- **Protected column**: `I` contains the dynamic status formula in `I1` (`既存` / `日付違い` / `新規` compared against the `game_annotation` tab). **Do not clear or overwrite column `I`.**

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
- Never assign `level` 1–5; those are reserved for human curation in Google Sheets.

## Source Merging and No Master Diffing

1. Collect confirmed release schedules for the current and next month from both 4Gamer and Famitsu.
2. Deduplicate matching titles across the two sources into a single row per `(hw, title)`.
3. If 4Gamer and Famitsu disagree on release date, title spelling, or release format (packaged vs DL-only), **prioritize 4Gamer**.
4. **Do NOT diff or deduplicate against `database/annotation/game_annotation.csv` or the `game_annotation` sheet tab.** Duplicate detection and release-date change handling (`既存` / `日付違い` / `新規`) are performed in Google Sheets by the `I1` formula and the GAS `候補をマージ＆ソート` menu.

## Column Generation

Use the 6 master columns followed by 2 review-only columns (`pub`, `URL`):

`date,hw,note,level,desc,keywords,pub,URL`

- `date`: `YYYY-MM-DD` using ASCII hyphens (`-`) only.
- `hw`: One of `NS2`, `NSW`, `PS5`, `PS4`, `XSX`.
- `note`: Short, chart-friendly Japanese label matching existing conventions (e.g., `MHワイルズ`, `DQM4`, `P4R`, `FF7R3`).
- `level`: `6` (packaged new release) or `7` (DL-only / DLC / expansion pack).
- `desc`: Official Japanese title.
- `keywords`: Pipe-separated (`|`) search aliases such as English/romaji titles, common abbreviations, or series names (e.g., `モンハンワイルズ|MHWs|Monster Hunter Wilds`). Leave empty only if no useful alias exists.
- `pub`: Publisher (販売元) name in Japanese/official notation (e.g., `スクウェア・エニックス`, `セガ`, `カプコン`). Review-only.
- `URL`: Official homepage URL of the game (leave empty if not found). Do not use search redirect URLs; use the direct official URL or leave blank. Review-only.

## Output File and Formatting

- **Path**: `database/annotation/raw/YYYYMMDD.csv` (execution date; create `database/annotation/raw/` if it does not exist; **overwrite** if a file for the same day already exists).
- **Sort order**: `date` ascending, then `desc` ascending, then `hw` ascending.
- **Encoding & line endings**: UTF-8 (no BOM), LF (`\n`).
- **CSV formatting**: Standard CSV quoting — wrap any field containing `,`, `"`, or newlines in double quotes (`"`). Trim all leading and trailing whitespace from every field.
- **Local verification**: Before pushing, verify the generated CSV programmatically (e.g., with Python `csv.DictReader`) to confirm:
  - Header is `date,hw,note,level,desc,keywords,pub,URL`
  - Every `date` is valid `YYYY-MM-DD` within the current or next month
  - Every `hw` is in `{NS2, NSW, PS5, PS4, XSX}`
  - Every `level` is `6` or `7`
  - No field has leading or trailing whitespace, and line endings are LF

## Push to Google Sheets (`candidates` tab)

After generating and verifying `database/annotation/raw/YYYYMMDD.csv`, replace the data rows in the `candidates` tab via `gsheets` CLI (follow the `gsheets` skill if authentication/permission prompts appear):

1. Build a temporary JSON batch file (e.g., under `/tmp` or scratch) containing `clear` on `candidates!A2:H` and, if there are rows, `write` on `candidates!A2` using the **`data`** field (a 2D array of rows; pass `level` as an integer `6`/`7` and strings as-is so commas and quotes are preserved without escaping):
   ```json
   [
     {"op": "clear", "range": "candidates!A2:H"},
     {"op": "write", "range": "candidates!A2", "data": [["2026-12-17", "NSW", "タイトル", 6, "正式タイトル", "別名", "販売元", "https://..."]]}
   ]
   ```
2. Run:
   ```bash
   gsheets mutate batch 1sNq9UXPHPsEfwqhP8IXWReKJMN8xARO7PrMMy45s9Ko -f <batch_json_path>
   ```
   Do **not** touch row 1 (`A1:I1`) or column `I`.
3. Verify the upload and dynamic status column:
   ```bash
   gsheets readonly read 1sNq9UXPHPsEfwqhP8IXWReKJMN8xARO7PrMMy45s9Ko 'candidates!A1:I10'
   ```
   Confirm `I1` is `status` and populated rows in column `I` evaluate cleanly (`既存`, `日付違い`, or `新規`) without `#ERROR!` or `#NAME?`.
4. Delete the temporary JSON batch file after verification.

## Boundaries and Handoff

- Do **not** edit `database/annotation/game_annotation.csv` or the `game_annotation` tab in Google Sheets.
- Do **not** run `refresh_annotation.py`, `make annotation-refresh`, or modify the SQLite database.
- Do **not** run `git add`, `git commit`, or `git push` (`database/annotation/raw/` is gitignored).
- After completing the push, report concisely:
  - Output CSV path and covered months
  - Total rows saved and pushed (breakdown by `level = 6` vs `level = 7`, and by `hw`)
  - Count of `既存` / `日付違い` / `新規` shown in `candidates!I` (from Sheets verification)
  - Any titles or source pages that had ambiguities or could not be retrieved
  - Reminder of next human step: open the `candidates` tab, change desired rows' `level` to `1–5`, and run **アノテーション → 候補をマージ＆ソート**
