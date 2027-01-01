from dataclasses import dataclass, replace
from pathlib import Path

PRIVATE = 0o700


@dataclass(frozen=True)
class StatePaths:
    root: Path
    slot: str = ""

    def at(self, slot: str) -> "StatePaths":
        """The same state, with per-session files scoped to one session."""
        return replace(self, slot=slot)

    @property
    def slots(self) -> Path:
        return self.root / "slots"

    @property
    def _scoped(self) -> Path:
        return self.slots / self.slot if self.slot else self.root

    @property
    def venice(self) -> Path:
        return self.root / "venice.json"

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
        return self._scoped / "stacked"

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
        return self._scoped / "ctx.json"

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
        return self._scoped / "worker.lock"

    @property
    def paused_flag(self) -> Path:
        return self.root / "paused"

    @property
    def active_file(self) -> Path:
        return self._scoped / "active.json"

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
    def saved_file(self) -> Path:
        return self.root / "saved.json"

    @property
    def pushes(self) -> Path:
        return self.root / "pushes"

    @property
    def reports(self) -> Path:
        return self.root / "reports"

    @property
    def started(self) -> Path:
        """Runs launched outside the bot that it has not announced yet."""
        return self.root / "started"

    @property
    def topics_off(self) -> Path:
        """Set while the app is the chat: old topics stay and are not written to."""
        return self.root / "topics_off"

    @property
    def bot_name(self) -> Path:
        return self.root / "bot_name"

    @property
    def topics_on(self) -> Path:
        return self.root / "topics_on"

    @property
    def parallel(self) -> Path:
        return self.root / "parallel"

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
        return self._scoped / "inbox"

    @property
    def live_file(self) -> Path:
        return self._scoped / "live.json"

    @property
    def inbox_lock(self) -> Path:
        return self._scoped / "inbox.lock"

    @property
    def interrupt_flag(self) -> Path:
        return self._scoped / "interrupt"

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
        return self._scoped / "stack_notice.json"

    @property
    def watches(self) -> Path:
        return self.root / "watches.json"

    @property
    def followups(self) -> Path:
        return self.root / "followups"

    @property
    def held(self) -> Path:
        return self.root / "held.json"

    @property
    def waits(self) -> Path:
        return self.root / "waits"

    @property
    def live(self) -> Path:
        """Exchange with sessions that are open in a window."""
        return self.root / "live"

    @property
    def hold_file(self) -> Path:
        return self.root / "hold.json"

    @property
    def suggested(self) -> Path:
        return self.root / "suggested"

    @property
    def refused(self) -> Path:
        """Steps that wait for the owner's tap on Allow."""
        return self.root / "refused"

    @property
    def line(self) -> Path:
        """Who uses each shared tool now and who waits for it."""
        return self.root / "line"

    def ensure(self) -> None:
        for folder in (
            self.slots,
            self.live,
            self.suggested,
            self.refused,
            self.line,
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
            self.pushes,
            self.reports,
            self.started,
            self.parallel,
        ):
            folder.mkdir(parents=True, exist_ok=True)
        self.root.chmod(PRIVATE)
