# Run `make` or `make help` to list commands.
.PHONY: help dev backend frontend install bootstrap seed-add test migrate migration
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

seed-add: ## Save a list page for bootstrap/tests: make seed-add URL=https://... [KIND=book] [FILE=saved.html]
	@test -n "$(URL)" || (echo "usage: make seed-add URL=https://... [KIND=book] [FILE=saved.html]" && exit 1)
	cd backend && uv run python -m app.bootstrap add "$(URL)" --kind "$(or $(KIND),album)" $(if $(FILE),--file "$(if $(filter ~%,$(FILE)),$(FILE),$(abspath $(FILE)))")

test: ## Run backend tests
	cd backend && uv run pytest

migrate: ## Apply pending database migrations (the app also does this on startup)
	cd backend && uv run alembic upgrade head

migration: ## Generate a migration from model changes: make migration MSG="add foo"
	@test -n "$(MSG)" || (echo 'usage: make migration MSG="describe the change"' && exit 1)
	cd backend && uv run alembic revision --autogenerate -m "$(MSG)"
