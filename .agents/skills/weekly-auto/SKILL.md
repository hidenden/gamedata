---
name: weekly-auto
description: "Run the end-to-end weekly report preparation workflow: wait/discover the latest Famitsu URL, back up and update SQLite DB, switch to report/YYYYMMDD, rebuild dashboard, start Marimo in background, and execute weekly-report-update up to human review."
---

# Weekly Auto Workflow

Run the weekly report update pipeline end-to-end from URL discovery (or an explicit URL) through AI prose drafting, stopping cleanly at the human review gate before publishing or git commits.

## Arguments and modes

Inspect the user's message to choose the `make weekly-start` mode:

- **Explicit Famitsu URL provided** (`https://www.famitsu.com/article/...`):
  - Run `make weekly-start URL="<url>"`
- **Immediate discovery requested** (e.g. `--now`, "今すぐ", "待たずに"):
  - Run `make weekly-start ARGS="--now -v"`
- **Default (scheduled wait for 22:00 JST release)**:
  - Run `make weekly-start ARGS="-v"` (waits until 22:00 if earlier, then polls `famitsu_search.py`)
- Honor any additional `weekly_start.py` flags (such as `-t HH:MM`, `--rollback-on-error`, `--skip-famitsu`) or extra editorial topics requested by the user.

## Execution steps

### 1. Data ingestion and workspace preparation

Run `make weekly-start` with the chosen arguments from the repository root.

- This performs clean-worktree and DB pre-checks, discovers the Famitsu URL if omitted, creates an online SQLite backup (`database/update/db_backup.py`), updates `GAMEHARD_DB` via `famitsu.py -c`, creates/switches to `report/YYYYMMDD`, resets `notebook/report/release_meta.toml` with `source_url`, and rebuilds `dashboard/`.
- Because Famitsu fetching requires network access, run outside the sandbox if network access is blocked.
- If `make weekly-start` fails, stop immediately and report the error. If the DB was already updated before the failure, remind the user that `make db-restore` restores the pre-update backup.

### 2. Start Marimo editor in background

Run:

```bash
make weekly-edit-bg
```

- This starts `notebook/report/weekly_report.py` headlessly on `http://localhost:2718` (or reuses an already running server) and waits until the HTTP health check passes.
- If port binding is blocked inside the sandbox, run outside the sandbox with approval.

### 3. Draft weekly report prose and release metadata

Read and follow `.agents/skills/weekly-report-update/SKILL.md`:

- Connect to the live Marimo session at `http://localhost:2718` via `marimo-pair`.
- Use the Famitsu URL discovered in Step 1 (also recorded in `notebook/report/release_meta.toml` as `source_url`) as background context, along with any extra topics requested by the user.
- Update all Markdown prose cells defined in `md_summaries`, verify forecast consistency, deduplicate across cells, and enforce `text_length` limits.
- Draft 3 caption candidates and the X post body (within X's 280 weighted-character limit), and write the recommended draft into `notebook/report/release_meta.toml` while preserving `source_url`.

### 4. Handoff for human review (Safety Boundary)

Do **not** run `make weekly-publish`, `pub_marimo.py`, HTML/PNG export, `git commit`, `git merge`, `git push`, or post to X unless the user explicitly asks.

Keep the background Marimo server running so the user can review immediately in the browser (`http://localhost:2718`), and report:

- Discovered/used Famitsu article URL and target `report/YYYYMMDD` branch
- Updated Markdown cells and key verified numbers
- Any claims needing editorial review
- The 3 caption candidates (noting which one was placed in `notebook/report/release_meta.toml`) and the X post draft with weighted character count (`N / 280`)
- Reminder of next human steps: review in `http://localhost:2718`, run `make weekly-publish`, and stop the background server with `make weekly-edit-stop` when finished
