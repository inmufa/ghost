# Ghost Mini App and web view

## What and who
One app for the owner only, in two shapes: a Telegram Mini App on the phone and a web view on a computer. It is a second face of the same sessions the bot and the `ghost` terminal use; nothing is stored twice. What was said in a task is kept in `talk/<task>.jsonl`, and both the app and the alerts come from there.

## Screens
| Phone (dock) | Computer | Holds |
|---|---|---|
| Ghost | centre column | chat with the orchestrator: text, voice, files, live steps, answers |
| Tasks | left column | every task with its state; opens that session's chat |
| Needs you | right column | questions, Start / Skip, Allow, Push, drafts to send |
| You | settings window | limits, the main chat's model, theme, signed-in devices |

## Look
- Base: components of an earlier Mini App of the owner (dock, pages that slide in, sheets, composer, spring, haptics), copied, not linked.
- Layout ideas only from dot: sessions on the left, chat in the middle, a side panel for what needs attention, a calm text-first chat, a line that shows what the session is doing.
- Brand: the Ghost mark. Real black, bone white, one signal red taken from the visor. Wide letters only for the name.
- The visor is the one memorable thing: it is the state light. Still = idle, sweeping = working, bright = needs you. No face, no eyes that blink, no jokes.
- Pills and circles, every change animated, reduced motion respected, English.

## Access
- The server (`src/ghost/app/`) runs inside the bot process, only when `APP_URL` is set, on 127.0.0.1:8765. nginx gives it the https address and is the only one that can say who is calling (`X-Real-IP`).
- Login and password always, set with `ghost web-login`: a hidden prompt, at least 14 characters, kept as a scrypt hash in `~/.config/ghost/app.json` (mode 600). No password set means nobody gets in.
- Inside Telegram: also signed `initData` from an account in `ALLOWED_IDS`, at most an hour old. Telegram is the second proof, so this signs in at once.
- In a browser: also a yes. When a device is signed in, it gives the yes and Telegram only shows an Open button. When none is, Telegram shows Allow and No. Both screens show the same two-digit number to compare.
- 5 wrong tries from one address, or 20 from everywhere, pause sign-in for 15 minutes and alert the owner. Signed-in devices keep working, and the owner's own Telegram skips the overall limit.
- Session cookie: HttpOnly, Secure, SameSite=Strict, 30 days, only its hash is stored. Telegram's website shows the app in a frame, so there alone it is `SameSite=None; Partitioned`.
- Every change must come from our own page (Origin). Signing a device out ends its live connection at once.
- A yes settles only what was on the screen: a draft, a push or a question that changed since is refused, and an edited draft is marked again before it is sent.

## Live updates
`/api/state` gives everything once, `/api/live` (SSE) only what changed after it. A dropped connection heals itself and starts from a fresh state. Chats show the newest 100 messages.

## The switch
1. `make app` builds the pages into `mini-app/dist`; the server reads them from there.
2. `sudo nginx/install.sh` on the server: the site, the certificate, the reload.
3. `ghost web-login` on the server.
4. `APP_URL=https://ghost.inmufa.com` and `CHAT_IN_BOT=false` in `~/.config/ghost/bot.env`, then restart the bot.
5. The bot's menu button opens the same address (@BotFather or `setChatMenuButton`).

To go back: `CHAT_IN_BOT=true` and restart. The chat code stays until the app has proved itself.
After the switch the slash commands and the buttons for plans, limits and follow-ups still work in the bot, because the app has no screen for them yet. Old topics stay as they are.

## Later
- The hidden browser's screen, for signing in to sites from the phone.
- Screens for what still needs the bot: plans, accounts, reminders, waits.

## Build notes
- `mini-app/`: shell, ui and lib came from an earlier Mini App of the owner; the styles are one small set for Ghost.
- One app, two layouts: under 1000 px the dock and sliding pages, from 1000 px three columns (tasks, chat, needs you).
- Dependencies: react, react-dom, zustand. No Tailwind, no router, no markdown package.
- Screens use only `features/data/store.ts` and `actions.ts`; `api.ts` and `live.ts` are the only files that talk to the server.
- Work on it: `cd mini-app && npm run dev` with a Ghost that runs on `APP_URL=http://127.0.0.1:5190`; `/api` is passed on to port 8765.
- Red means "needs you" or "working", never a plain highlight. A task that works and waits at the same time shows that it waits.
