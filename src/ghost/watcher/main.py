import asyncio
import json
import logging

from telethon import TelegramClient

from ghost.paths import StatePaths
from ghost.projects import load_projects
from ghost.settings import Settings
from ghost.watcher.approvals import approval_loop
from ghost.watcher.credentials import read_credentials
from ghost.watcher.issues import WatchConfig
from ghost.watcher.poll import poll_loop


async def run() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = Settings()
    paths = StatePaths(settings.STATE_DIR)
    paths.ensure()
    projects = load_projects(settings.projects_file)
    watch = WatchConfig.load(json.loads(settings.watch_file.read_text()))
    credentials = read_credentials(settings)
    client = TelegramClient(
        str(settings.TG_SESSION), credentials.api_id, credentials.api_hash
    )
    await client.start()
    logging.getLogger(__name__).info("watcher up, %d projects", len(projects))
    await asyncio.gather(
        poll_loop(client, settings, paths, projects, watch),
        approval_loop(client, paths, projects),
        client.run_until_disconnected(),
    )
