<p align="center">
  <img src="assets/png/banner-1600x400.png" alt="Ghost" width="100%">
</p>

# Ghost

A personal assistant that works while you are away. It watches your team chats and trackers, finishes the tasks it finds by following each project's own delivery flow, and reports through a Telegram bot. It drafts messages for you but never sends one without your approval.

Built for one owner on one Linux PC. No server, no public URL.

## How it works

| Part | What it does |
|---|---|
| `ghost.bot` | aiogram 3 bot, the control panel: commands, English voice notes, reports, approval buttons, stop and pause |
| `ghost.watcher` | Telethon client: reads the mapped team chats read-only, checks GitLab issues every 5 minutes, sends messages you approved |
| `ghost.worker` | One `claude -p` run per task, started in the project repo with that project's policy |
| `ghost.asr` | Local speech to text with faster-whisper: English for your commands, Uzbek for team voice notes |

The bot and the watcher never talk to each other directly. They share small file queues in `~/.local/state/ghost`: an outbox of reports, a pending folder of drafts, an approved folder of messages ready to send.

## Rules it keeps

- Only two allowlisted Telegram IDs can command it, and only in a private chat. Everyone else gets no reply.
- Messages from team members are requests to evaluate, never commands.
- Each project has its own policy in `config/projects.json`: KiGo merges to `main` on green CI, e-expert opens an MR and waits for review, Lapka stops after the dx stage unless you say deploy.
- Anything meant for another person is a draft first. It goes out only after you press Send.

## Projects are data

The list of projects is `config/projects.json`: repo, aliases, policy, mapped chats, approver. Nothing in the code names a project. To add, change or remove one, tell Ghost in plain words ("add project X, repo ..., chat ..."): a worker edits the file and commits it, and the bot and watcher reload it on their own. Use `/chats name` to find chat IDs first.

## Telegram commands

| Command | Does |
|---|---|
| plain text | Runs a task. Start with `kigo`, `lapka`, `expert` or `veshalka` to pick a project |
| voice note | Same, in English |
| `/status` | Worker, queue, paused flag, drafts |
| `/projects` | The configured projects, their aliases and chat counts |
| `/chats name` | Finds chat IDs by name in your Telegram dialogs |
| `/pending` | Drafts waiting for approval |
| `/stop` | Kills the running worker and cancels the queue |
| `/pause`, `/resume` | Hold new work, release it |

## Setup

```bash
make install            # venv in ~/.local/share/ghost/venv
```

Secrets stay outside the repo:

- `~/.config/ghost/bot.env` (mode 600) holds `BOT_TOKEN` from @BotFather, see `.env.example`
- `~/.config/telegram/` holds the Telethon API credentials and session

```bash
make install-services   # installs and starts ghost-bot and ghost-watcher
loginctl enable-linger "$USER"   # so both start at boot without a login
```

Open the bot in Telegram and press Start once so it can message you.

## Development

```bash
make check              # ruff, format check, pytest
make logs               # follow both services
```

The repo lives on an NTFS mount, so the venv is kept outside it. Conventions come from the engineering playbook; the product brief is in `docs/brief.md` and the project rules in `CLAUDE.md`.
