# One entry point for humans. `make` shows help.
export UV_PROJECT_ENVIRONMENT := $(HOME)/.local/share/ghost/venv

.DEFAULT_GOAL := help
.PHONY: help install bot watcher test lint format check install-services logs

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

install: ## Create the venv outside the repo and install everything
	uv sync

bot: ## Run the Telegram bot in the foreground
	uv run python -m ghost.bot

watcher: ## Run the team-chat watcher in the foreground
	uv run python -m ghost.watcher

test: ## Run the tests
	uv run pytest

lint: ## Ruff check + format check
	uv run ruff check . && uv run ruff format --check .

format: ## Ruff fix + format
	uv run ruff check --fix . && uv run ruff format .

check: lint test ## Everything CI runs

install-services: ## Install and start the systemd user units
	bash systemd/install.sh

logs: ## Tail both services
	journalctl --user -u ghost-bot -u ghost-watcher -f -n 50
