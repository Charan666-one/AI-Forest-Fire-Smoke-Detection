.PHONY: help install install-dev backend frontend test lint train docker-up docker-down clean

BACKEND := backend
FRONTEND := frontend/dashboard
PY := $(BACKEND)/../.venv/bin/python

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

install: ## Install backend runtime deps
	cd $(BACKEND) && pip install -r requirements.txt

install-dev: ## Install backend dev/test deps
	cd $(BACKEND) && pip install -r requirements-dev.txt

backend: ## Run the API with autoreload (dev)
	cd $(BACKEND) && uvicorn app.main:app --reload --port 8000

frontend: ## Run the dashboard dev server
	cd $(FRONTEND) && npm run dev

test: ## Run backend tests
	cd $(BACKEND) && pytest

lint: ## Lint backend
	cd $(BACKEND) && ruff check .

train: ## Retrain the model and regenerate metrics.json
	cd $(BACKEND) && python train.py

docker-up: ## Build and start the full stack
	docker compose up --build

docker-down: ## Stop the stack
	docker compose down

clean: ## Remove caches and build artifacts
	rm -rf $(BACKEND)/.pytest_cache $(BACKEND)/.ruff_cache $(FRONTEND)/dist
	find $(BACKEND) -type d -name __pycache__ -prune -exec rm -rf {} +
