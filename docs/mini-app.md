# Ghost Mini App and web view

## What and who
One app for the owner only, in two shapes: a Telegram Mini App on the phone and a web view on a computer. It is a second face of the same sessions the bot and the `ghost` terminal use; nothing is stored twice. What was said in a task is kept in `talk/<task>.jsonl`, and both the app and the alerts come from there.

## Screens
| Phone (dock) | Computer | Holds |
|---|---|---|
| Ghost | centre column | chat with the orchestrator: text, voice, files, live steps, answers |
| Tasks | left column | every task with its state; opens that session's chat |
| Needs you | right column | questions, plans, follow-ups, runs the limit stopped, Start / Skip, Allow, Push, drafts to send |
| You | settings window | limits, the main chat's model, theme, signed-in devices |

## Look
- Base: components of an earlier Mini App of the owner (dock, pages that slide in, sheets, composer, spring, haptics), copied, not linked.
- Layout ideas only from dot: sessions on the left, chat in the middle, a side panel for what needs attention, a calm text-first chat, a line that shows what the session is doing.
- Brand: the Ghost mark. Real black, bone white, one signal red taken from the visor. Wide letters only for the name.
- The visor is the one memorable thing: it is the state light. Still = idle, sweeping = working, bright = needs you. No face, no eyes that blink, no jokes.
- Pills and circles, every change animated, reduced motion respected, English.

## Access
- The server (`src/ghost/app/`) runs inside the bot process, only when `APP_URL` is set, on 127.0.0.1:8907. nginx gives it the https address and is the only one that can say who is calling (`X-Real-IP`).
- Login and password always, at least 14 characters, kept as a scrypt hash in `~/.config/ghost/app.json` (mode 600). No password set means nobody gets in.
- The first password is chosen in the app opened inside the owner's Telegram ("Choose your password"), and only while that file does not exist. A browser never gets this screen and is not told that the password is missing before it tries. A damaged file counts as set. The owner gets an alert when it happens.
- Changing it later: `ghost web-login` on the computer, which signs every device out. Forgotten: delete `app.json` and open Ghost in Telegram.
- Inside Telegram: also signed `initData` from an account in `ALLOWED_IDS`, at most an hour old. Telegram is the second proof, so this signs in at once.
- In a browser: also a yes. When a device is signed in, it gives the yes and Telegram only shows an Open button. When none is, Telegram shows Allow and No. Both screens show the same two-digit number to compare.
- 5 wrong tries from one address, or 20 from everywhere, pause sign-in for 15 minutes and alert the owner. Signed-in devices keep working, and the owner's own Telegram skips the overall limit.
- Session cookie: HttpOnly, Secure, SameSite=Strict, 30 days, only its hash is stored. Telegram's website shows the app in a frame, so there alone it is `SameSite=None; Partitioned`.
- Every change must come from our own page (Origin). Signing a device out ends its live connection at once.
- A yes settles only what was on the screen: a draft, a push or a question that changed since is refused, and an edited draft is marked again before it is sent.

## Live updates
`/api/state` gives everything once, `/api/live` (SSE) only what changed after it. A dropped connection heals itself and starts from a fresh state. Chats show the newest 100 messages.

## Where it runs
Ghost stays on the owner's Mac, next to the projects and sessions. An SSH tunnel (`ghost tunnel on`, a launchd job) links port 8765 on the server to port 8907 on the Mac, and nginx on the server gives it the address. The Mac asleep or offline: the page says so and opens by itself later.

## The switch
1. `make app` builds the pages into `mini-app/dist`; the server reads them from there.
2. Copy `nginx/` to the server and run `sudo nginx/install.sh` there. Back: `sudo nginx/install.sh undo`.
3. `APP_URL=https://ghost.inmufa.com` and `CHAT_IN_BOT=true` in `~/.config/ghost/bot.env`, then restart the bot. Back: remove `APP_URL`, restart.
4. `ghost tunnel on`. Back: `ghost tunnel off`.
5. `ghost menu app` sets the bot's menu button to the app. Back: `ghost menu reset`.
6. Open Ghost in Telegram and choose the password.

`CHAT_IN_BOT=true` keeps the old chat working until the owner says the app is right.

## The clean chat
`CHAT_IN_BOT=false` and a restart: no topics, the bot sends only short results and what needs the owner (a limit with its reset, a question, a failure, a yes to give), each with a button that opens that chat in the app; the whole text is in the app. Nothing is deleted. Back: `CHAT_IN_BOT=true`, restart.

Once the owner says the app works, `ghost topics` lists the old topics and `ghost topics --delete` deletes them with their messages.

## Bot commands
Telegram's command list is empty. `/start` answers with the button that opens the app, and so does any message the bot has no use for. The buttons under alerts stay.

Removed, because the app does the same:

| Command | In the app |
|---|---|
| `/sessions`, `/tasks` | Tasks; ask Ghost about other windows |
| `/queue`, `/send` | a busy task reads a new message at its next step |
| `/stop` | the stop button of the chat |
| `/close` | chat menu, Close task |
| `/new` | chat menu, Start fresh |
| `/retry` | Needs you, after a limit; otherwise ask Ghost to send it again |
| `/pending` | Needs you, drafts |
| `/waits`, `/remind` | ask Ghost, also to cancel or forget one |
| `/help` | not needed |

Nothing in the app forces a waiting message past a long command: stop the task and send it again.

Kept and typed by hand, because the app cannot do it:

| Command | Missing in the app |
|---|---|
| `/status` | pause and resume |
| `/model` | the effort level (the model is in the chat menu) |
| `/account` | switching the Claude account by hand |
| `/usage` | tokens and last runs |
| `/compact` | compacting now (a session also does it by itself) |
| `/chats`, `/intent` | the watched team chats |
| `/venice` | Venice |
| `/login` | signing the hidden browser in to a site |
| `/doctor` | the health check |

## Later
- The hidden browser's screen, for signing in to sites from the phone.
- Screens for reminders, waits and accounts. Today the main chat answers for them.

## Build notes
- `mini-app/`: shell, ui and lib came from an earlier Mini App of the owner; the styles are one small set for Ghost.
- One app, two layouts: under 1000 px the dock and sliding pages, from 1000 px three columns (tasks, chat, needs you).
- Dependencies: react, react-dom, zustand. No Tailwind, no router, no markdown package.
- Screens use only `features/data/store.ts` and `actions.ts`; `api.ts` and `live.ts` are the only files that talk to the server.
- Work on it: `cd mini-app && npm run dev` with a Ghost that runs on `APP_URL=http://127.0.0.1:5190`; `/api` is passed on to port 8907.
- Red means "needs you" or "working", never a plain highlight. A task that works and waits at the same time shows that it waits.
