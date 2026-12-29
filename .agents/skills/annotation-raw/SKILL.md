---
name: annotation-raw
description: "Collect confirmed Japanese game release schedules for the current and next month from 4Gamer and Famitsu using database/annotation/collect_raw.py, polish note/keywords for level=6 and flagged titles via AI overrides, save to database/annotation/raw/YYYYMMDD.csv, and replace the candidates tab in the master Google Spreadsheet via gsheets CLI. Does not deduplicate against game_annotation.csv or touch the master tab or SQLite DB."
---

# Annotation Raw Release Collector

Collect confirmed Japanese game release schedules for the current month and next month from 4Gamer and Famitsu using the deterministic Python collector (`database/annotation/collect_raw.py`), polish `note` / `keywords` (and resolve flagged near-duplicates or misclassified `level`s) via a compact AI review pass, save the verified CSV to `database/annotation/raw/YYYYMMDD.csv`, and replace the `candidates` tab in the master Google Spreadsheet via `gsheets` CLI.

## Target Spreadsheet

- **Spreadsheet ID**: `1sNq9UXPHPsEfwqhP8IXWReKJMN8xARO7PrMMy45s9Ko`
- **Target tab**: `candidates` (fixed tab)
- **Columns**: `A:H` = `date, hw, note, level, desc, keywords, pub, URL`
- **Protected column**: `I` contains the dynamic status formula in `I1` (`既存` / `日付違い` / `新規` compared against the `game_annotation` tab). **Do not clear or overwrite column `I`.**

## Scope and Rules (Enforced by `collect_raw.py` + AI Review)

- **Sources**: 4Gamer (`4gamer.net`) and Famitsu (`famitsu.com`). On date, title spelling, or format conflicts, **4Gamer takes priority**.
- **Date window**: Only **confirmed** release dates (`YYYY-MM-DD`) within the **current month and next month** based on the execution date.
- **Target hardware (`hw`)**: `NS2`, `NSW`, `PS5`, `PS4`, `XSX` (PC, mobile, standalone VR, and Xbox One are excluded).
- **`level` values**:
  - `6`: Packaged new releases (unreviewed)
  - `7`: Download-only titles (DL専売), DLC, and expansion packs
  - Never assign `level` 1–5 (reserved for human curation in Google Sheets).
- **Exclusions**: Budget re-releases (廉価版 / Best版 / 新価格版) and hardware bundles are excluded.
- **No master diffing**: Do **NOT** diff or deduplicate against `database/annotation/game_annotation.csv` or the `game_annotation` sheet tab. Duplicate/date-change detection is performed in Google Sheets by `I1` and the GAS `候補をマージ＆ソート` menu.

## Execution Workflow (Python + AI Quality-Focused Pass)

### 1. Collect & generate draft CSV + compact review JSON

Run from the repository root:

```bash
uv run database/annotation/collect_raw.py collect --review-json /tmp/ann_review.json
```

This fetches 4Gamer (`ps` / `switch` / `xbox` `#CALENDER_TOP` + detail pages) and Famitsu (`switch2` / `switch` / `ps5` / `ps4` / `xsx` `__NEXT_DATA__` + missing detail pages), merges and deduplicates (prioritizing 4Gamer), writes and validates `database/annotation/raw/YYYYMMDD.csv`, and writes a compact review payload to `/tmp/ann_review.json` grouped by unique `desc`.

- If `collect_raw.py` fails with a 0-row guardrail error (HTML/`__NEXT_DATA__` layout change or network error), stop immediately and report the error.

### 2. AI Quality Pass (`note`, `keywords`, near-duplicates)

Read `/tmp/ann_review.json` and inspect:

- `polish_candidates`: unique titles with `level=6` (packaged) or long/truncated `note` (`len > 18` or containing `…`) or empty `keywords`.
- `near_duplicates`: same `(date, hw)` pairs that may be duplicate listings across sources/editions.
- `conflicts`: 4Gamer vs Famitsu release-date disagreements (already resolved in favor of 4Gamer; include in the handoff report).

Write `/tmp/ann_overrides.json` to polish only the rows that benefit from improvement (omit untouched rows):

- Key by `"<desc>"` to apply across all target `hw` rows of that title, or by `"<date>|<hw>|<desc>"` for a single row.
- Allowed fields: `note`, `keywords`, `level` (`6` or `7`), `desc`, `pub`, `URL`, or `"drop": true` (to remove a true duplicate or hardware bundle/budget re-release).
- `note`: Short, natural, chart-friendly Japanese label (avoid trailing `…`, match existing repository conventions such as `MHワイルズ`, `DQM4`, `P4R`, `FF7R3`).
- `keywords`: Pipe-separated (`|`) search aliases (English/romaji titles, common abbreviations, series names).

Example `/tmp/ann_overrides.json`:

```json
{
  "餓狼伝説 City of the Wolves Starter Edition": {
    "note": "餓狼伝説CotW SE",
    "keywords": "Fatal Fury: City of the Wolves|CotW"
  },
  "2026-12-10|NSW|重複タイトル名": {
    "drop": true
  }
}
```

### 3. Finalize, validate, and build `gsheets` batch JSON

Run (replacing `YYYYMMDD` with the execution date):

```bash
uv run database/annotation/collect_raw.py finalize \
  --csv database/annotation/raw/YYYYMMDD.csv \
  --overrides /tmp/ann_overrides.json \
  --batch-out /tmp/candidates_batch.json
```

If no overrides were needed, omit `--overrides`. Confirm exit code `0` and note the printed breakdown (`by_month`, `by_level`, `by_hw`).

### 4. Push to Google Sheets (`candidates` tab) & verify

Follow the `gsheets` skill if authentication/permission prompts appear:

1. Push the batch JSON (clears `candidates!A2:H` and writes rows to `candidates!A2`, preserving row 1 headers and column `I`):
   ```bash
   gsheets mutate batch 1sNq9UXPHPsEfwqhP8IXWReKJMN8xARO7PrMMy45s9Ko -f /tmp/candidates_batch.json
   ```
2. Verify the upload and dynamic status column:
   ```bash
   gsheets readonly read 1sNq9UXPHPsEfwqhP8IXWReKJMN8xARO7PrMMy45s9Ko 'candidates!A1:I350' --json
   ```
   Confirm `I1` is `"status"`, populated rows match the CSV count, zero cells in column `I` start with `#` (`#ERROR!`, `#NAME?`, etc.), and tally `既存` / `日付違い` / `新規`.
3. Remove temporary files:
   ```bash
   rm -f /tmp/ann_review.json /tmp/ann_overrides.json /tmp/candidates_batch.json
   ```

## Boundaries and Handoff

- Do **not** edit `database/annotation/game_annotation.csv` or the `game_annotation` tab in Google Sheets.
- Do **not** run `refresh_annotation.py`, `make annotation-refresh`, or modify the SQLite database.
- Do **not** run `git add`, `git commit`, or `git push` (`database/annotation/raw/` is gitignored).
- After completing the push, report concisely:
  - Output CSV path and covered months
  - Total rows saved and pushed (breakdown by `level = 6` vs `level = 7`, and by `hw`)
  - Count of `既存` / `日付違い` / `新規` in `candidates!I` (listing any `日付違い` rows)
  - Number of titles polished via AI overrides (and any dropped duplicates)
  - Any 4Gamer / Famitsu date conflicts (noting 4Gamer priority) or ambiguities
  - Reminder of next human step: open the `candidates` tab, change desired rows' `level` to `1–5`, and run **アノテーション → 候補をマージ＆ソート**
