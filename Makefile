# Run `make` or `make help` to list commands.
.PHONY: help dev backend frontend install bootstrap seed-add test
.DEFAULT_GOAL := help

help: ## List commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  make %-10s %s\n", $$1, $$2}'

dev: ## Run backend and frontend together (Ctrl+C stops both)
	@$(MAKE) --no-print-directory -j2 backend frontend

backend: ## Run the API on http://localhost:8000
	cd backend && uv run uvicorn app.main:app --reload --port 8000

frontend: ## Run the web app on http://localhost:5173
	cd frontend && npm run dev

install: ## Install backend and frontend dependencies
	cd backend && uv sync
	cd frontend && npm install

bootstrap: ## Preload the saved lists into the database (works offline)
	cd backend && uv run python -m app.bootstrap

seed-add: ## Save a list page for bootstrap/tests: make seed-add URL=https://...
	@test -n "$(URL)" || (echo "usage: make seed-add URL=https://..." && exit 1)
	cd backend && uv run python -m app.bootstrap add "$(URL)"

test: ## Run backend tests
	cd backend && uv run pytest
