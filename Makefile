.PHONY: dev init ingest analyze seed help

PYTHON ?= python

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?##' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

init: ## Initialise DB + seed sources
	$(PYTHON) -m app.cli init-db
	$(PYTHON) -m app.cli seed-sources

seed: ## Seed RSS sources only
	$(PYTHON) -m app.cli seed-sources

ingest: ## Fetch all RSS feeds
	$(PYTHON) -m app.cli ingest

analyze: ## Analyze latest 20 articles
	$(PYTHON) -m app.cli analyze-latest --n 20

dev: ## Run development server (auto-reload)
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

run: ## Run production server
	uvicorn app.main:app --host 0.0.0.0 --port 8000

setup: ## Full first-run setup (venv must exist)
	pip install -r requirements.txt
	$(MAKE) init
	$(MAKE) ingest
	$(MAKE) analyze
	@echo ""
	@echo "✅ Setup complete. Run: make dev"
