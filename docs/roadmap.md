> History of the first version. The current design is in `README.md`.

# Ghost - roadmap

Ideas come from the OpenClaw research (OC) and from the owner's task flow (G). Each phase ships working, tested and pushed before the next starts.

## Status (2026-10-31)
All four phases are built, tested and pushed. Where a feature is data-driven it is off until the owner turns it on in `config/projects.json`: `worktree` (checkout per task), `health_url`, `orders` (standing orders), `reply_tier` (`off`, `draft`, `auto`).
Known limits: one worker runs at a time even with worktrees; auto replies are sent only for projects set to `auto`; team plans can only run read commands.

## Phase 1 - safety
| Feature | Source | Done when |
|---|---|---|
| Plan-only step for team requests | OC prompt-injection | A team-triggered batch runs read-only with an allowlist of read commands, no skipped prompts. Its plan arrives in the bot with Run it / Skip. Only Run it starts the executing worker. Owner commands stay immediate. |
| `/doctor` | OC security audit | One message lists pass or fail for allowlist, token and session file permissions, project file validity, alias clashes, binaries, services and the watcher heartbeat. |
| Per-project tokens | G | `~/.config/ghost/tokens/<project>.env` (mode 600) is loaded into that project's worker only. Doctor checks the mode. |
| Run log and daily cap | G | `/usage` shows the last runs with duration, tokens and outcome. Team-triggered runs stop at a daily cap. |

## Phase 2 - task context
| Feature | Source | Done when |
|---|---|---|
| Separate checkout per task (git worktree) | G | A worker never touches the owner's working tree; two projects can run at once. |
| Thread context and attachments | G | A task carries the replied-to message, nearby messages and downloaded screenshots or files. |
| Light mode for questions | G | "What is open on kigo?" runs a short read-only job on a cheaper model. |
| Compaction that keeps the owner's asks | OC compaction | Notes digests keep the owner's asks and decisions and cut tool noise. |

## Phase 3 - control loop
| Feature | Source | Done when |
|---|---|---|
| Task ledger and `/tasks` | G | Every item has an ID, a status and links; duplicates are merged; retries work. |
| Ask-back loop | G | A worker that needs an answer asks in the bot with buttons; the answer continues the task. |
| Approvals bound to context | OC exec approvals | An approved plan or draft is refused if the underlying command or diff changed. |
| Standing orders per project | OC standing orders | Each project policy has scope, trigger, approval gate and escalation fields. |

## Phase 4 - assistant features
| Feature | Source | Done when |
|---|---|---|
| Draft replies with capability tiers | OC delegate tiers, G | Drafts for team chats appear with a Send button; sending on its own is a per-chat opt-in. |
| Reply to the requester when a task is done | G | A finished task drafts a short reply to whoever asked. |
| Quiet digests and persisted jobs | OC automations | Digests at 08:00 and 20:00 Tashkent time, silent when empty, with run history. |
| Reminders and standing intents | OC standing intents | Keyword rules run in the watcher at zero token cost, with cooldown, fire limit and expiry. |
| Post-deploy check | G | After a merge the worker verifies the pipeline and the project's health URL. |
