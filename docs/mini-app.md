# Ghost Mini App and web view

## What and who
One app for the owner only, in two shapes: a Telegram Mini App on the phone and a web view on a computer. It is a second face of the same sessions the bot and the `ghost` terminal use; nothing is stored twice.

## Screens
| Phone (dock) | Computer | Holds |
|---|---|---|
| Ghost | centre column | chat with the orchestrator: text, voice, files, live steps, answers |
| Tasks | left column | every task with its state; opens that session's chat |
| Needs you | right column | questions, Start / Skip, Allow, Push, drafts to send |
| You | settings window | limits, models, accounts, theme, signed-in devices |

## Look
- Base: the Rigmate Mini App components (dock, pages that slide in, sheets, composer, spring, haptics), copied, not linked.
- Layout ideas only from dot: sessions on the left, chat in the middle, a side panel for what needs attention, a calm text-first chat, a line that shows what the session is doing.
- Brand: the Ghost mark. Real black, bone white, one signal red taken from the visor. Wide letters only for the name.
- The visor is the one memorable thing: it is the state light. Still = idle, sweeping = working, bright = needs you. No face, no eyes that blink, no jokes.
- Pills and circles, every change animated, reduced motion respected, English.

## Access
- The server listens on 127.0.0.1 only, inside the bot process. A tunnel or the VPS gives it an HTTPS address; that step needs the owner's yes.
- Telegram: signed `initData`, not older than a day, user ID in `ALLOWED_IDS`.
- Web: login and password set with `ghost web-login` (hidden prompt, at least 14 characters, stored as a scrypt hash, mode 600), then a tap on Allow in the bot. Wrong tries slow down and lock, each one is reported in the bot.
- Session cookie: HttpOnly, Secure, SameSite=Strict, 30 days, only its hash is stored. Sign out of one device or all.
- Fail closed: no password set means no web sign-in.

## Order
1. Design on localhost with sample data (`mini-app/`, Vite).
2. API in the bot process (aiohttp, already installed with aiogram), live updates over SSE.
3. Sign-in, tests, security review.
4. HTTPS address, menu button in the bot.
5. Later: the hidden browser's screen, for signing in to sites from the phone.

## Build notes
- `mini-app/` was started from `~/projects/rigmate/mini-app` (shell, ui, lib). Styles are rewritten as one small set for Ghost; only the tokens, the spring and the dock are kept from Rigmate.
- One app, two layouts: under 1000 px the dock and sliding pages, from 1000 px three columns (tasks, chat, needs you).
- Dependencies: react, react-dom, zustand. No Tailwind, no router, no markdown package.
- Parts to write: `features/brand/Mark.tsx` (mark with the visor as state light), `features/chat/` (Room, Composer, Answer with a folded "Details", small markdown), `features/tasks/`, `features/needs/` (question, suggestion, allow, push, draft), `features/you/`, `features/door/` (login, then "Allow in Telegram"), `lib/sample.ts` until the API exists.
