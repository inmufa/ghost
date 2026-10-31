import asyncio
import logging
import shutil

from telethon import TelegramClient
from telethon.errors import RPCError

from ghost import outbox
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import Project, ProjectRegistry

log = logging.getLogger(__name__)
IDLE_SECONDS = 1


def find_approver(projects: dict[str, Project]) -> int | None:
    return next((p.approver for p in projects.values() if p.approver), None)


async def send_approved(
    client: TelegramClient, paths: StatePaths, approver: int
) -> None:
    for file in sorted(paths.approved.glob("*.txt")):
        await client.send_message(approver, file.read_text().strip())
        shutil.move(file, paths.sent / f"{file.stem}.sent")
        outbox.put(paths, t("approver.sent", key=file.stem))


async def approval_loop(
    client: TelegramClient, paths: StatePaths, registry: ProjectRegistry
) -> None:
    while True:
        approver = find_approver(registry.get())
        try:
            if approver is not None:
                await send_approved(client, paths, approver)
        except (RPCError, OSError) as error:
            log.warning("sending approved message failed, retrying: %s", error)
        await asyncio.sleep(IDLE_SECONDS)
