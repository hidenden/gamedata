.PHONY: help weekly-start weekly-edit weekly-publish dashboard test

help:
	@echo "Weekly report workflow targets:"
	@echo "  make weekly-start URL=<famitsu_url>  Update DB, create report/YYYYMMDD branch, rebuild dashboard"
	@echo "  make weekly-edit                     Launch Marimo editor for weekly_report.py"
	@echo "  make weekly-publish                  Generate PNG + HTML, update index.html & post_memo.txt"
	@echo "  make dashboard                       Build dashboard artifacts only"
	@echo "  make test                            Run unit tests"

weekly-start:
ifndef URL
	$(error URL is required. Usage: make weekly-start URL=https://www.famitsu.com/article/...)
endif
	uv run notebook/report/weekly_start.py "$(URL)"

weekly-edit:
	cd notebook/report && uv run marimo edit --no-token --no-sandbox weekly_report.py

weekly-publish:
	uv run notebook/report/pub_marimo.py

dashboard:
	$(MAKE) -C dashboard/

test:
	uv run pytest --no-cov
