from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class StatePaths:
    root: Path

    @property
    def outbox(self) -> Path:
        return self.root / "outbox"

    @property
    def pending(self) -> Path:
        return self.root / "pending"

    @property
    def announced(self) -> Path:
        return self.root / "announced"

    @property
    def approved(self) -> Path:
        return self.root / "approved"

    @property
    def sent(self) -> Path:
        return self.root / "sent"

    @property
    def stacked(self) -> Path:
        return self.root / "stacked"

    @property
    def runs(self) -> Path:
        return self.root / "runs"

    @property
    def runs_active(self) -> Path:
        return self.runs / "active"

    @property
    def runs_done(self) -> Path:
        return self.runs / "done"

    @property
    def runs_cancelled(self) -> Path:
        return self.runs / "cancelled"

    @property
    def plans(self) -> Path:
        return self.root / "plans"

    @property
    def plans_used(self) -> Path:
        return self.plans / "used"

    @property
    def ctx_file(self) -> Path:
        return self.root / "ctx.json"

    @property
    def model_file(self) -> Path:
        return self.root / "model"

    @property
    def heartbeat(self) -> Path:
        return self.root / "watcher.heartbeat"

    @property
    def requests(self) -> Path:
        return self.root / "requests"

    @property
    def tg_requests(self) -> Path:
        return self.root / "tg" / "requests"

    @property
    def tg_replies(self) -> Path:
        return self.root / "tg" / "replies"

    @property
    def notes(self) -> Path:
        return self.root / "notes"

    @property
    def worker_lock(self) -> Path:
        return self.root / "worker.lock"

    @property
    def paused_flag(self) -> Path:
        return self.root / "paused"

    @property
    def active_file(self) -> Path:
        return self.root / "active.json"

    @property
    def watcher_state(self) -> Path:
        return self.root / "watcher_state.json"

    @property
    def runlog(self) -> Path:
        return self.root / "runs.jsonl"

    @property
    def activity(self) -> Path:
        return self.root / "activity"

    @property
    def usage(self) -> Path:
        return self.root / "usage"

    @property
    def chat_file(self) -> Path:
        return self.root / "chats.json"

    @property
    def auto(self) -> Path:
        return self.root / "auto"

    @property
    def tasks(self) -> Path:
        return self.root / "tasks"

    @property
    def questions(self) -> Path:
        return self.root / "questions"

    @property
    def attachments(self) -> Path:
        return self.root / "attachments"

    @property
    def worktrees(self) -> Path:
        return self.root / "worktrees"

    @property
    def reminders(self) -> Path:
        return self.root / "reminders.json"

    @property
    def intents(self) -> Path:
        return self.root / "intents.json"

    @property
    def digest_state(self) -> Path:
        return self.root / "digest.json"

    @property
    def inbox(self) -> Path:
        return self.root / "inbox"

    @property
    def live_file(self) -> Path:
        return self.root / "live.json"

    @property
    def inbox_lock(self) -> Path:
        return self.root / "inbox.lock"

    @property
    def interrupt_flag(self) -> Path:
        return self.root / "interrupt"

    @property
    def account_file(self) -> Path:
        return self.root / "account"

    @property
    def effort_file(self) -> Path:
        return self.root / "effort"

    @property
    def limited(self) -> Path:
        return self.root / "limited"

    @property
    def stack_notice(self) -> Path:
        return self.root / "stack_notice.json"

    @property
    def watches(self) -> Path:
        return self.root / "watches.json"

    @property
    def followups(self) -> Path:
        return self.root / "followups"

    @property
    def cap_notice(self) -> Path:
        return self.root / "cap_notice"

    @property
    def held(self) -> Path:
        return self.root / "held.json"

    @property
    def waits(self) -> Path:
        return self.root / "waits"

    def ensure(self) -> None:
        for folder in (
            self.waits,
            self.inbox,
            self.followups,
            self.limited,
            self.outbox,
            self.pending,
            self.announced,
            self.approved,
            self.sent,
            self.runs,
            self.stacked,
            self.runs_active,
            self.runs_done,
            self.runs_cancelled,
            self.usage,
            self.plans,
            self.plans_used,
            self.requests,
            self.tg_requests,
            self.tg_replies,
            self.notes,
            self.auto,
            self.activity,
            self.tasks,
            self.questions,
            self.attachments,
            self.worktrees,
        ):
            folder.mkdir(parents=True, exist_ok=True)
