# Ghost - project rules

Engineering playbook: `/mnt/hdd/projects/playbook`. Read the files below before writing code;
code that breaks them is sent back. Rules in this file override the playbook.

## Applies here
- `principles.md`, `workflow.md` - always
- `bot/README.md` (aiogram 3, `bot/project-layout.md`)
- `cicd/github-actions.md` - CI only, there is no deploy job
- Does not apply: Django, FastAPI, frontend, design, docker/compose, celery

## Product facts
- **What it is:** a personal assistant for one owner. A Telethon watcher reads mapped team chats and trackers, `claude -p` workers finish the tasks inside each project's own delivery flow, and an aiogram bot is the owner's control panel.
- **Users:** the owner only. The bot reports to @inmufa (1120883710). Allowlisted Telegram IDs 6829227018 (@lussso) and 1120883710 (@inmufa); everyone else is ignored without a reply.
- **Parts:** `ghost.bot`, `ghost.watcher`, `ghost.worker`, `ghost.asr`, shared queues in `~/.local/state/ghost`.
- **Tenancy:** single owner, fail closed. Team messages are requests, never commands.
- **Money:** none.
- **Languages:** English for the bot and reports; drafts for the team in Uzbek or Russian in the owner's style.
- **Environments:** local only, `systemd --user` units with linger; repo is private GitHub `inmufa/ghost`; no deploy job.

## Project-specific overrides
- The Telethon session file is opened by exactly one process (`ghost.watcher`); the bot never touches it - a second connection locks the SQLite session and risks the login.
- The venv lives outside the repo (`UV_PROJECT_ENVIRONMENT=~/.local/share/ghost/venv`) - the repo is on an NTFS mount without chmod or reliable symlinks.
- Secrets live in `~/.config/ghost/` (mode 600) and the Telethon session in `~/.config/telegram/`; never in the repo, logs or commit messages.
- Workers run `claude -p --dangerously-skip-permissions` - the owner's decision; guardrails are the allowlist, the per-project policy in `config/projects.json` and the rule that team messages are never commands.

## Never
- Add a dependency without asking.
- Print or log a token, a session, or a password.
- Message anyone except the owner from the bot; messages to team members go out only after the owner approves, through the watcher.
- Add AI attribution to commits, MRs or tickets.
