.PHONY: help weekly-start weekly-edit weekly-edit-bg weekly-edit-stop weekly-publish dashboard db-backup db-restore annotation-collect annotation-refresh test

help:
	@echo "Weekly report workflow targets:"
	@echo "  make weekly-start [URL=<famitsu_url>] [ARGS=...]  Update DB (auto-discover URL if omitted), create report/YYYYMMDD branch, rebuild dashboard"
	@echo "  make weekly-edit                                  Launch Marimo editor (foreground) for weekly_report.py"
	@echo "  make weekly-edit-bg                               Start Marimo editor in background and wait until ready"
	@echo "  make weekly-edit-stop                             Stop the background Marimo editor"
	@echo "  make weekly-publish                               Generate PNG + HTML, update index.html & post_memo.txt"
	@echo "  make dashboard                                    Build dashboard artifacts only"
	@echo "  make db-backup                                    Create an online backup of GAMEHARD_DB"
	@echo "  make db-restore                                   Restore GAMEHARD_DB from the latest backup"
	@echo "  make annotation-collect                           Collect 4Gamer/Famitsu releases into raw/YYYYMMDD.csv"
	@echo "  make annotation-refresh                           Validate game_annotation.csv and refresh SQLite table"
	@echo "  make test                                         Run unit tests"

weekly-start:
ifdef URL
	uv run notebook/report/weekly_start.py "$(URL)" $(ARGS)
else
	uv run notebook/report/weekly_start.py $(ARGS)
endif

weekly-edit:
	cd notebook/report && uv run marimo edit --no-token --no-sandbox weekly_report.py

weekly-edit-bg:
	uv run notebook/report/weekly_edit.py start

weekly-edit-stop:
	uv run notebook/report/weekly_edit.py stop

weekly-publish:
	uv run notebook/report/pub_marimo.py

dashboard:
	$(MAKE) -C dashboard/

db-backup:
	uv run database/update/db_backup.py backup

db-restore:
	uv run database/update/db_backup.py restore --latest

annotation-collect:
	uv run database/annotation/collect_raw.py collect

annotation-refresh:
	uv run database/annotation/refresh_annotation.py

test:
	uv run pytest --no-cov
