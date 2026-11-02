import asyncio
import logging
import time

from telethon import TelegramClient
from telethon.errors import RPCError
from telethon.tl.custom import Message

from ghost import followups, intents, ledger, outbox, runlog, runner
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import Project, ProjectRegistry, chat_projects
from ghost.settings import Settings
from ghost.watcher import hold
from ghost.watcher.context import save_attachment, thread_context
from ghost.watcher.issues import WatchConfig, new_issues
from ghost.watcher.state import WatcherState
from ghost.watcher.triage import is_relevant
from ghost.watcher.voice import voice_text

log = logging.getLogger(__name__)
FETCH_LIMIT = 100
TEXT_LIMIT = 1200


async def _fresh(
    client: TelegramClient, chat: int, state: WatcherState
) -> list[Message]:
    last = state.last_id.get(chat)
    if last is None:
        top = await client.get_messages(chat, limit=1)
        state.last_id[chat] = top[0].id if top else 0
        return []
    found = [
        m
        async for m in client.iter_messages(chat, min_id=last, limit=FETCH_LIMIT)
        if m.id > last
    ]
    if found:
        state.last_id[chat] = max(m.id for m in found)
    return list(reversed(found))


def _name(sender) -> str:
    parts = (getattr(sender, "first_name", ""), getattr(sender, "last_name", ""))
    return " ".join(part for part in parts if part)


async def _item(
    client: TelegramClient,
    settings: Settings,
    message: Message,
    is_dm: bool,
    watch: WatchConfig,
    refs: set[str],
) -> dict | None:
    if message.out or getattr(message.reply_to, "story_id", None):
        return None
    text = message.message or ""
    if not text and (message.voice or message.audio or message.video_note):
        text = await voice_text(client, settings, message)
    sender = await message.get_sender()
    if not text or getattr(sender, "bot", False):
        return None
    mentioned = bool(message.mentioned)
    relevant = is_relevant(
        text, mentioned=mentioned, is_dm=is_dm, triggers=watch.triggers
    )
    if not relevant and not followups.refs_of(text) & refs:
        return None
    item = {
        "src": "dm" if is_dm else "group",
        "chat": message.chat_id,
        "msg_id": message.id,
        "from": _name(sender),
        "text": text[:TEXT_LIMIT],
        **await thread_context(client, message),
    }
    files = await save_attachment(message, settings.STATE_DIR / "attachments")
    return {**item, "files": files} if files else item


async def collect(
    client: TelegramClient,
    settings: Settings,
    projects: dict[str, Project],
    watch: WatchConfig,
    state: WatcherState,
) -> dict[str, list[dict]]:
    batches: dict[str, list[dict]] = {}
    dm_chats = {chat for project in projects.values() for chat in project.dms}
    refs = followups.watched_refs(StatePaths(settings.STATE_DIR))
    for chat, project in chat_projects(projects).items():
        for message in await _fresh(client, chat, state):
            item = await _item(client, settings, message, chat in dm_chats, watch, refs)
            if item:
                batches.setdefault(project, []).append(item)
    return batches


def launch_batch(
    paths: StatePaths, watch: WatchConfig, project: str, items: list[dict]
) -> bool:
    """False when the cap is full: the caller keeps the items for later."""
    payload = {"kind": "team_batch", "items": items}
    if ledger.is_duplicate(paths, project, payload):
        return True
    if runlog.team_runs_today(paths) >= watch.daily_team_cap:
        if not paths.cap_notice.exists():
            paths.cap_notice.touch()
            outbox.put(paths, t("cap.reached", cap=watch.daily_team_cap))
        return False
    paths.cap_notice.unlink(missing_ok=True)
    runner.launch(paths, payload, project)
    return True


def fire_intents(paths: StatePaths, items: list[dict]) -> None:
    for item in items:
        for hit in intents.fire(paths, item["text"]):
            text = t(
                "intent.fire",
                word=hit["word"],
                message=hit["message"],
                sender=item.get("from", ""),
                text=item["text"][:200],
            )
            outbox.put(paths, text)


async def poll_loop(
    client: TelegramClient,
    settings: Settings,
    paths: StatePaths,
    registry: ProjectRegistry,
    watch: WatchConfig,
) -> None:
    state = WatcherState.load(paths)
    while True:
        try:
            batches = await collect(client, settings, registry.get(), watch, state)
            issues = await new_issues(watch, state)
            if issues:
                batches.setdefault(watch.issue_project, []).extend(issues)
            state.save(paths)
            log.info(
                "poll ok: %d chats, %d batch(es)", len(state.last_id), len(batches)
            )
            paths.heartbeat.touch()
            for items in batches.values():
                fire_intents(paths, items)
            for project, found in batches.items():
                if items := followups.split(paths, found):
                    hold.add(paths, project, items, time.time())
            for project, items in hold.ready(paths, time.time()).items():
                if not launch_batch(paths, watch, project, items):
                    hold.add(paths, project, items, time.time())
        except (RPCError, OSError) as error:
            log.warning("poll failed, retrying next round: %s", error)
        await asyncio.sleep(watch.poll_seconds)
