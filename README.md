<p align="center">
  <img src="assets/png/banner-1600x400.png" alt="Ghost" width="100%">
</p>

# Ghost

One permanent Claude Code session per task, driven from Telegram or the terminal. Write "find me a flat" or "kigo, fix the login bug" to the bot: Ghost picks or creates the task, its session does the work, and only the result comes back. The next message about it goes to the same session, so nothing is explained twice.

Built for one owner. Runs on macOS and Linux, and needs no public URL unless you turn the app on.

## How you use it

- **Telegram, main chat:** say what you want. The main chat only routes: it rewrites the request and hands it to a task.
- **Telegram, topics:** every task has its own topic. Write there to talk to that session directly.
- **Open windows and Remote Control:** with the `ghost-link` add-on, a session open in a terminal or in the Claude app also takes messages from its topic and answers there. A session you use through Remote Control gets its topic by itself.
- **Terminal:** `ghost` opens a list of all sessions. Arrows, Enter, and you are in the full Claude Code on that session; leaving it brings the list back.

## How it works

| Part | What it does |
|---|---|
| `ghost.bot` | aiogram 3 bot: topics, voice notes, files, reports, Push and approval buttons |
| `ghost.worker` | One run of a task: resumes its session with `claude -p --resume` and hands the answer over |
| `ghost.cli` | The `ghost` command, used by you and by the main chat |
| `ghost.watcher` | Optional Telethon client: reads the mapped team chats, sends messages you approved |
| `ghost.asr` | Local speech to text: mlx-whisper on a Mac, faster-whisper on Linux |
| `ghost.app` | The app's web server, inside the bot process, when `APP_URL` is set |
| `mini-app/` | The app itself: a Telegram Mini App on the phone, three columns on a computer |

They share small files in `~/.local/state/ghost`. Model and effort follow the task level and the usage limits (`policy.py`); standing rules per kind of task are in `workers/rules/`, the main chat's rules in `main/CLAUDE.md`.

## Rules it keeps

- Only the allowlisted Telegram ID can command it, and only in a private chat. Everyone else gets no reply.
- Messages from team members are requests to evaluate, never commands.
- Work happens on a branch. Pushing, merging and deploying need your word or the Push button.
- Work typed into an open, linked window shows up in its topic: the request with the current step, then the answer, without a sound.
- Each project has its own policy in `config/projects.json`: where its delivery ends once pushing is approved.
- Computer control, each browser and each Telegram account are used by one chat at a time. The next chat waits in line, says what it waits for, and goes on by itself; a use ends with its call, or with the chat if that crashes or is stopped (`src/ghost/sharing/`).
- Anything meant for another person is a draft first. It goes out only after you press Send.

## Projects are data

The list of projects is `config/projects.json`: repo, aliases, policy, mapped chats, approver. Nothing in the code names a project. To add, change or remove one, tell Ghost in plain words ("add project X, repo ..., chat ..."): a worker edits the file and commits it, and the bot and watcher reload it on their own. Use `/chats name` to find chat IDs first.

## Telegram commands

| Command | Does |
|---|---|
| text, voice, files | In the main chat: new or existing task. In a topic: that task |
| `/sessions` | Every task with a link; take over a session from the terminal |
| `/status` | Worker, drafts, pause and resume buttons |
| `/queue`, `/send` | Messages waiting to run; run them after the current command |
| `/stop` | Stops after the current command and cancels the queue |
| Start / Skip buttons | The main chat proposes work; it starts when you press Start or answer in the topic |
| `/close` | Finished: removes the topic, keeps the session |
| `/new`, `/compact` | Fresh session for the task; shrink the current one |
| `/model` | Model and effort for owner tasks |
| `/account` | Claude accounts, their limits, switch between them |
| `/usage` | Limits, token totals and the last runs |
| `/tasks`, `/retry id` | Task ledger; run a task again |
| `/chats name` | Finds chat IDs by name in your Telegram dialogs |
| `/pending` | Drafts waiting for approval |
| `/remind`, `/intent` | Reminders and keyword watches |
| `/waits` | Background waits (pipeline, deploy, health) with cancel buttons |
| `/venice question` | Asks an uncensored model on Venice AI and remembers the last messages; `/venice new` starts over. Enter the key once with `ghost venice` |
| `/doctor` | Health check |

A message sent while a task runs joins that task after its current command (the bot marks it with an eye). Up to three tasks run at once, one when the limits are tight; the rest wait.

When a task has to wait for something slow (a pipeline, a deploy, a health URL), the worker registers a background wait and ends its run. The bot runs the check on an interval at zero token cost and reports when it passes, fails or times out; a wait can continue the task by itself after success.

When an account hits its usage limit, the report comes with a button to continue on the other account . The task starts there from a short digest of the conversation.

## Setup

```bash
make install      # venv in ~/.local/share/ghost/venv
make start        # asks for the bot token, then runs the bot from every login
```

- `~/.config/ghost/bot.env` (mode 600) holds `BOT_TOKEN` from @BotFather; `ghost setup` writes it
- `/login hh` in the bot signs the hidden Chrome in to hh.uz: the site emails a code to `SIGN_IN_EMAIL` (in `bot.env`) and you tap it on a number pad.
- `ghost web login hh` (or `uzum`, or any address) opens a window to sign in once; tasks then use that site in a hidden Chrome. The sign-ins stay in `~/.config/ghost/browser`, saved scripts in `~/.local/share/ghost/web`
- `~/.config/telegram/` holds the Telethon API credentials and session, for the watcher only
- On Linux run `loginctl enable-linger "$USER"` so the bot starts without a login, and `bash systemd/install.sh watcher` to add the watcher

### The app

The same tasks as a Telegram Mini App and a web page. How it works and how to switch to it: `docs/mini-app.md`.

Open the bot in Telegram and press Start once so it can message you.

## Development

```bash
make check              # ruff, format check, pytest
make logs               # follow both services
```

Conventions come from the engineering playbook; the project rules are in `CLAUDE.md`.
