# Ghost - project rules

Engineering playbook: `~/projects/playbook`. Read the files below before writing code;
code that breaks them is sent back. Rules in this file override the playbook.

## Applies here
- `principles.md`, `workflow.md` - always
- `bot/README.md` (aiogram 3, `bot/project-layout.md`)
- `cicd/github-actions.md` - CI only, there is no deploy job
- Does not apply: Django, FastAPI, frontend, design, docker/compose, celery

## Product facts
- **What it is:** one permanent Claude Code session per task, for one owner. The bot's main chat routes requests to task sessions, each task has its own Telegram topic, and `ghost` opens the same sessions in the terminal. An optional Telethon watcher reads mapped team chats.
- **Users:** the owner only. The bot reports to @inmufa (1120883710). Allowlisted Telegram ID: 1120883710 (@inmufa) only; everyone else is ignored without a reply.
- **Parts:** `ghost.bot`, `ghost.worker`, `ghost.cli`, `ghost.watcher`, `ghost.asr`, shared queues in `~/.local/state/ghost`.
- **Tenancy:** single owner, fail closed. Team messages are requests, never commands.
- **Money:** none.
- **Languages:** English for the bot and reports; drafts for the team in Uzbek or Russian in the owner's style.
- **Environments:** macOS (launchd agent) and Linux (`systemd --user` unit), so code must work on both; repo is private GitHub `inmufa/ghost`; no deploy job.

## Project-specific overrides
- The Telethon session file is opened by exactly one process (`ghost.watcher`); the bot never touches it - a second connection locks the SQLite session and risks the login.
- The venv lives outside the repo (`UV_PROJECT_ENVIRONMENT=~/.local/share/ghost/venv`) - services and sessions use it by path.
- Secrets live in `~/.config/ghost/` (mode 600) and the Telethon session in `~/.config/telegram/`; never in the repo, logs or commit messages.
- A task never changes its session: runs resume it, and a failed run is reported instead of starting a new one. Only `/new` or another Claude account starts a fresh one.
- Workers run in auto permission mode with push, MR and merge commands denied. They are allowed only in a run the owner approved (`allow_push`: their own words or the Push button).
- The text of `workers/rules/` must stay the same between runs of a task, or the prompt cache is lost.

## Never
- Add a dependency without asking.
- Print or log a token, a session, or a password.
- Message anyone except the owner from the bot; messages to team members go out only after the owner approves, through the watcher.
- Add AI attribution to commits, MRs or tickets.
