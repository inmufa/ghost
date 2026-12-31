import asyncio
import contextlib
import logging
import time

from aiogram import Bot

from ghost import control, inbox, outbox, saved, slots, tokens, waits
from ghost.bot.supervise import alert
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.settings import Settings

log = logging.getLogger(__name__)
TICK_SECONDS = 5
CHECK_TIMEOUT = 60
THEN_HEAD = (
    "A background wait you registered finished. Continue the task with the next step."
)


async def probe(settings: Settings, wait: waits.Wait) -> tuple[int, str]:
    task = saved.get(StatePaths(settings.STATE_DIR), wait.project)
    proc = await asyncio.create_subprocess_shell(
        wait.check,
        cwd=task.repo if task else None,
        env=tokens.worker_env(settings.TOKENS_DIR, wait.project),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        start_new_session=True,
    )
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), CHECK_TIMEOUT)
    except TimeoutError:
        with contextlib.suppress(ProcessLookupError):
            proc.kill()
        return 124, ""
    return proc.returncode or 0, out.decode(errors="replace")


def settle(
    settings: Settings, paths: StatePaths, wait: waits.Wait, state: str, output: str
) -> None:
    waits.remove(paths, wait.id)
    shown = waits.tail(output)
    outbox.put(
        paths,
        t(f"wait.{state}", say=wait.say, output=shown, tries=wait.tries),
        slot=slots.name_of(wait.project),
    )
    if state == "done" and wait.then:
        text = f"{THEN_HEAD}\nWaited for: {wait.say}\nCheck output:\n{shown}\nNext: {wait.then}"
        entry = {
            "text": text,
            "project": wait.project,
            "kind": "owner",
            "chat_id": settings.REPORT_CHAT_ID,
            "reply_to": None,
            "cleanup": [],
        }
        sp = slots.scoped(paths, slots.name_of(wait.project))
        if not inbox.offer(sp, entry):
            control.stack(sp, entry)


async def tick(settings: Settings, paths: StatePaths) -> None:
    for wait in waits.due(paths, time.time()):
        code, output = await probe(settings, wait)
        now = time.time()
        wait.tries += 1
        state = waits.verdict(wait, code, output, now)
        if state:
            settle(settings, paths, wait, state, output)
            continue
        if (paths.waits / f"{wait.id}.json").exists():
            wait.next_at = now + wait.every
            waits.save(paths, wait)


async def wait_loop(bot: Bot, settings: Settings, paths: StatePaths) -> None:
    while True:
        try:
            await tick(settings, paths)
        except (OSError, ValueError) as error:
            log.warning("wait check failed: %s", error)
        except Exception as error:  # noqa: BLE001
            await alert(bot, settings, "waits", error)
        await asyncio.sleep(TICK_SECONDS)
