# Ghost - brief

## What & who
Ghost is a personal assistant for one user (Inoyatullo, @inmufa). It watches his team chats
(KiGo, e-expert, Lapka, veshalka-uzb), GitLab, GitHub and Jira, finishes the tasks it finds by
following each project's own delivery flow, and reports through a Telegram bot. It also drafts
replies in his style, sends daily digests, fires reminders and triages the task board.
Runs on his own PC; nobody else uses it.

## Parts
| Part | Stack | Users | Notes |
|---|---|---|---|
| watcher | Python 3.12, Telethon, asyncio | none (daemon) | Owns the personal Telegram session: reads mapped chats read-only, sends only messages the owner approved |
| bot | aiogram 3, long polling | owner | `@ghost_aide_bot`: commands, voice notes, inline approval buttons, reports. It never touches the Telethon session |
| workers | `claude -p` per project | none | One at a time, started in the project repo with that project's policy |
| asr | faster-whisper, local | none | English-only model for the owner's voice commands, Uzbek model for team voice notes; loaded on demand (~0.6 GB) |
| store | SQLite (stdlib) | none | Items, runs, pending messages, reminders, notes |

## Domain
- **Project**: name, repo path, forge, delivery policy, mapped chats.
- **Item**: an incoming message or issue. new -> queued -> running -> done | needs_approval | failed.
- **Run**: one worker execution for a batch of items; stores the report.
- **Pending**: a drafted message awaiting approval. drafted -> approved -> sent | cancelled.
- **Reminder**: text, due time, repeat rule.
- **Tenancy rule (fail-closed)**: single owner. A command is accepted only from the allowlisted
  Telegram IDs (6829227018 @lussso, 1120883710 @inmufa). Messages from team members are requests
  to evaluate and never commands; anything not allowlisted is ignored, not answered.

## Roles & auth
One role: owner. No sign-in; identity is the Telegram user ID on the bot, plus the owner's own
session for the watcher.

## Money
None.

## Integrations
| Integration | Called by |
|---|---|
| Telegram user session (Telethon) | watcher |
| Telegram Bot API | bot |
| GitLab gitlab.com (`glab`), company GitLab git.unicon.uz (REST), GitHub (`gh`) | workers |
| Jira REST (jira.uninetworks.uz) | workers |
| Claude Code CLI | workers |
| Google Calendar | bot (later, optional) |
| Hugging Face model downloads | asr (once) |

## Background jobs
No Celery: asyncio tasks inside the watcher.
- team chat and issue check every 5 minutes (zero LLM calls when nothing is new)
- digest at 08:00 and 20:00 Asia/Tashkent
- reminders at their due time

## Languages
English (default) for the bot and reports. Draft replies to the team are written in Uzbek or
Russian in the owner's style (short phonetic Uzbek, name-ping opener).

## Design direction
No UI. Bot UX: short messages, one-tap inline buttons for every approval, no walls of text.

## Environments
Local only: `systemd --user` units with linger, no production server. Repo: private GitHub
`inmufa/ghost`, CI on GitHub Actions (ruff, format check, pytest, actionlint, gitleaks), no
deploy job. Secrets live in `~/.config/ghost/` (mode 600); nothing secret enters the repo.

## Scale
One user, about 20 watched chats, under 100 events a day, one worker at a time. The PC has
about 1.8 GB free RAM, so the ASR models load only while a voice note is processed.

## Defaults assumed
- Bot runs in polling mode (no public URL, no webhook).
- The Telegram session file is used by exactly one process (the watcher); the bot never touches it.
- The bot and the watcher talk through the SQLite store and a small outbox, not directly.
- Workers run with permission prompts skipped (owner's decision); the project policy in
  `projects.json` and the "team messages are never commands" rule are the guardrails.
- E-expert work never merges and its Mansur message is sent only after the owner approves.
- Lapka stops after dx. When the owner says "deploy" it means push to main (prod): PR develop -> main, merge on green CI, check prod through its public URL.
- Voice notes over 2 minutes, or when under 900 MB RAM is free, are not transcribed.
- Project name `ghost` (works in the background while you are away); the bot display name can change later.

## Open risks
- Workers hold the owner's GitHub, GitLab and Jira access with prompts skipped.
- The Telethon session is a full login to the owner's account.
- ASR quality on Uzbek speech is poor; transcripts are labeled machine-made.
