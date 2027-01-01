# One entry point for humans. `make` shows help.
export UV_PROJECT_ENVIRONMENT := $(HOME)/.local/share/ghost/venv

.DEFAULT_GOAL := help
.PHONY: help install app bot watcher test lint format check start tunnel logs

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

install: ## Create the venv outside the repo and install everything
	uv sync

app: ## Build the pages of the app; an open app takes the new build by itself
	cd mini-app && npm ci && npm run build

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

start: ## Enter the bot token and run the bot from every login
	uv run ghost setup && uv run ghost install

tunnel: ## Open the way from the server to the app on this Mac, from every login
	uv run ghost tunnel on

logs: ## Follow the bot log
	@test -f ~/.local/state/ghost/bot.log && tail -f -n 50 ~/.local/state/ghost/bot.log || journalctl --user -u ghost-bot -f -n 50
