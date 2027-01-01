# Running Ghost on the owner's server

The Mac serves through a tunnel until the switch. After it the server serves by
itself. One bot token means one running copy.

## Steps

Run on the Mac, in a terminal, while no task is working.

| Step | Command | What it does |
|---|---|---|
| Prepare | `~/.local/share/ghost/venv/bin/python -m ghost.move prepare` | committed code, dependencies, screens, speech, service (left off) |
| Switch | `bash deploy/switch.sh` | stops the Mac copy, carries state, chats and `bot.env`, starts the server, points nginx at it, checks |
| Undo | `bash deploy/undo.sh` | stops the server copy, brings state and chats back, starts the Mac, points nginx back |

A switch that fails goes back by itself. If the server is gone, and only then:
`bash deploy/undo.sh --server-is-off`.

## What moves

- `~/.local/state/ghost`, with folder paths rewritten (`/Users/<you>` to `/home/ghost`,
  this repo to `/srv/ghost`). What was said (`talk/`) is copied as written.
- Each task's chat and its notes, for the account that is active on the Mac. The
  server uses its own Claude sign-in under that account's name.
- `bot.env`, never printed.

Not moved: sign-ins of any kind, the password of the app (choose it again),
signed-in devices, task tokens, the Venice key, browser profiles, Telegram
sessions, other projects.

## Only on the Mac

| Thing | On the server | What the app says |
|---|---|---|
| Computer control (screen, apps) | no | "not on this server" under You |
| The owner's Chrome and its sign-ins | no; `ghost web` needs a browser and new sign-ins | under You |
| Telegram accounts, team-chat watcher | stay on the Mac; the watcher stops at the switch | under You |
| Projects under the Mac's folders | only what is copied there | a task answers that its folder is not on this computer |
| `gh` and `glab` sign-ins | sign in on the server | the push fails with the tool's message |
| Speech on the Mac's GPU | faster-whisper on the CPU | works, slower |

## Speech

`deploy/asr.sh` installs the project's `asr` extra in its own environment and
fetches `large-v3-turbo`, the model the Mac uses. A tuned Uzbek model is used
for team voice notes if one is put in
`~/.local/share/ghost/asr/models/ct2-whisper-small-uzbek`.
