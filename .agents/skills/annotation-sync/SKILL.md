---
name: annotation-sync
description: "Pull the master game_annotation tab from Google Sheets via gsheets CLI, normalize and structurally validate it, update database/annotation/game_annotation.csv, run make annotation-refresh to update SQLite, and show a diff summary. Does not run make dashboard or git commands."
---

# Annotation Master Sync

Pull the master `game_annotation` tab from Google Sheets into `database/annotation/game_annotation.csv`, validate it structurally, refresh the SQLite `gamehard_annotation` table via `make annotation-refresh`, and stop with a concise diff summary for human review.

## Source Spreadsheet

- **Spreadsheet ID**: `1sNq9UXPHPsEfwqhP8IXWReKJMN8xARO7PrMMy45s9Ko`
- **Source tab**: `game_annotation`
- **Master columns (6)**: `date,hw,note,level,desc,keywords`

## Execution Steps

### 1. Export `game_annotation` tab to a temporary file

Use `gsheets` CLI (follow the `gsheets` skill if authentication/permission prompts appear) to export the `game_annotation` tab as CSV to a temporary path (e.g., `/tmp/game_annotation_export.csv`):

```bash
gsheets readonly export 1sNq9UXPHPsEfwqhP8IXWReKJMN8xARO7PrMMy45s9Ko /tmp/game_annotation_export.csv --format csv --sheet game_annotation
```

### 2. Normalize and structurally validate BEFORE overwriting the local CSV

Run a Python script via `uv run python` to:

1. Read the exported CSV as UTF-8 (stripping BOM if present).
2. Keep only the 6 master columns `date,hw,note,level,desc,keywords` (drop any trailing empty columns).
3. Drop completely blank rows.
4. Trim leading/trailing whitespace on every field.
5. Normalize Unicode hyphens (`‐‑‒–—−`) in `date` to ASCII `-`.
6. Stable-sort rows by `date` ascending.
7. Validate structurally using `validate_annotation_df` and `load_valid_hws` from `database/annotation/refresh_annotation.py` (ensures required headers, real `YYYY-MM-DD` dates, valid `hw` from `database/hard_info.csv`, non-empty `note`, integer `level` in `1..5`, and no exact `(date, hw, note)` duplicates).
   - **If validation fails, STOP immediately without overwriting `database/annotation/game_annotation.csv` or touching SQLite**, and report all error lines so the user can fix them in Google Sheets.
8. Only after validation succeeds, write the normalized CSV to `database/annotation/game_annotation.csv` using:
   - Encoding: UTF-8 (no BOM)
   - Line endings: LF (`\n`)
   - Standard CSV quoting (`csv.writer`, `lineterminator="\n"`)
9. Remove the temporary exported CSV file.

### 3. Refresh SQLite database

Run from the repository root:

```bash
make annotation-refresh
```

Confirm it prints `Refreshed gamehard_annotation: <N> rows -> <db_path>` and exits with status `0`.

### 4. Inspect and report diff summary

Run:

```bash
git diff --stat database/annotation/game_annotation.csv
```

Also inspect `git diff database/annotation/game_annotation.csv` (or compare old vs new row keys via Python if the diff is large) to summarize added, modified, and removed rows concisely.

## Safety Boundaries and Handoff

- Do **not** edit the Google Spreadsheet during sync.
- Do **not** run `make dashboard` (Parquet rebuild is left to the user).
- Do **not** run `git add`, `git commit`, or `git push`.
- Report concisely:
  - Total rows written to `database/annotation/game_annotation.csv` and refreshed in SQLite (with target DB path)
  - `git diff --stat` and summary of added / modified / removed entries
  - Reminder of next human steps: review diff, run `make dashboard` if needed, and commit `database/annotation/game_annotation.csv`
