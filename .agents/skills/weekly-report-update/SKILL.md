---
name: weekly-report-update
description: "Update the Japanese prose cells in gamedata's Marimo weekly report from live data and annotation context, and draft release_meta.toml (caption and X post). Use when revising weekly_report.py articles; not for publishing or git operations."
---

# Weekly Report Update

Update the prose in `notebook/report/weekly_report.py` while preserving the report's established editorial voice and notebook behavior, then draft the release caption and X post for human review.

## Live notebook

Use the `marimo-pair` skill to connect to an existing live Marimo session for `notebook/report/weekly_report.py`.

- Default to `http://localhost:2718` when the user does not specify a session URL.
- Do not start a new Marimo server unless the user explicitly requests one.
- If the connection must run outside the sandbox, use the provided `marimo-pair` connection script with the required approval.

## Editorial workflow

1. Determine the Famitsu weekly sales article URL and raw hardware log for background context:
   - If the user explicitly provides a URL (for example `https://www.famitsu.com/article/...`), use it.
   - Otherwise, check `source_url` in `notebook/report/release_meta.toml`.
   - If `source_url` is empty, fall back to the first line of the newest `YYYYMMDD.log` file in `database/update/logs/`.
   - Use `database/update/logs/` (documented in `gamedata.catalog.describe("guide:famitsu_raw_logs")`) to inspect the raw Famitsu hardware-sales text—including model-level breakdowns aggregated in `hard_sales` (e.g., PS5 Standard / Digital Edition / Pro, Switch Standard / Lite / OLED), reporting period notes, and next-publication schedule notices. Verify the target week via the reporting period line inside the log file, and treat the live `hard_sales` DataFrame as authoritative for aggregate hardware totals.
   - Inspect the Famitsu article URL as background context for information not present in the raw log (software rankings, notable releases, broader context) without copying its phrasing verbatim. Also honor any extra analysis topics the user requests for the week.
2. Obtain `md_summaries` from the live notebook. Treat each item's `description` as the required scope of its Markdown cell and its `calc_cells` as primary evidence.
3. Inspect the relevant calculation cells and any other notebook data needed to make the prose accurate. Update the specified Markdown cells, or all cells described by `md_summaries` when the user requests a full update (or simply invokes the skill with a Famitsu URL).
4. Match the existing Japanese wording, level of detail, and section structure unless the user asks for a different editorial direction. Ground factual claims in the live data. Web research is allowed when background context is useful.
5. When mentioning an annotation event, use its `desc` value when it is non-empty; otherwise use the event's `note`. Append the event's `annotation_date` immediately after the event name in `(M/D)` format, for example `Nintendo Direct 2026.9.9(9/9)`. Do not invent annotation details or dates.
6. **Cross-cell deduplication**: After updating all target cells, compare all prose cells against each other. If the same observation or phrasing is repeated across cells, rephrase it from a distinct angle or remove the redundant sentence in later cells.
7. **Length limit & conciseness**: Verify that each Markdown cell's prose length (including newlines) stays strictly below the `text_length` limit defined for that cell in `md_summaries`. When tightening prose, prioritize removing redundancy: avoid narrating facts that are immediately obvious at a glance from the report's tables or charts, and instead prioritize analytical takeaways and background context (such as the impact of related events) that cannot be read directly from the tables or charts alone.

### Forecast consistency

When prose mentions an annual forecast based on a 52-week average, calculate it directly from the live kernel's weekly sales data. Use the sum of `units` for the 52 weeks ending on or before `report_date` (equivalently, `mean(units) * 52`), and ensure that the number in the prose matches that result.

- Do not use chart guide lines, existing prose, or manually entered forecast values as the source.
- Limit this check to prose cells that state a forecast; do not rerun or validate every chart or dataset.
- Record the 52-week window's start date, end date, and total in a concise check while drafting.
- If the previous report's forecast is available and the change is large or counterintuitive, inspect only the week leaving and the week entering the rolling window, then explain the change in prose when useful.

## Release metadata draft (`release_meta.toml`)

After the notebook prose is updated, draft metadata for the user's review:

1. Propose **3 one-line caption candidates** (around 10–15 Japanese characters each) summarizing the week's main headline.
2. Draft the **X post body** summarizing the week's report, and verify that the full post (header + body + URL) fits within X's 280 weighted-character limit using `notebook/report/pub_marimo.py` (`format_x_post_block` and `calc_x_weighted_length`).
3. Write the recommended caption and X post draft into `notebook/report/release_meta.toml` (leaving `date = ""` unless the user requested a specific past date, and preserving any existing `source_url` value) so the user can review and edit them directly before running `make weekly-publish`.

## Boundaries and handoff

Do not run `pub_marimo.py`, `make weekly-publish`, export HTML/PNG, or run git `commit` / `merge` / `push` unless the user explicitly asks. After editing, report:

- Updated Markdown cells and principal data points used
- Any claims that need the user's editorial review
- The 3 caption candidates (noting which one was placed in `notebook/report/release_meta.toml`) and the X post draft with its weighted character count (`N / 280`)
