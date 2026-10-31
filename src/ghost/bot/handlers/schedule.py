import time

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from ghost import intents, reminders
from ghost.bot.formatting import esc
from ghost.locales import t
from ghost.paths import StatePaths

router = Router(name="schedule")


@router.message(Command("remind"))
async def remind(message: Message, command: CommandObject, paths: StatePaths) -> None:
    if not command.args:
        rows = reminders.waiting(paths)
        lines = [
            t("reminder.line", when=reminders.when(r), text=esc(r["text"]))
            for r in rows
        ]
        text = (
            t("reminder.list", lines="\n".join(lines)) if rows else t("reminder.none")
        )
        await message.answer(text)
        return
    parsed = reminders.parse(command.args, time.time())
    if parsed is None:
        await message.answer(t("reminder.usage"))
        return
    due, what = parsed
    reminders.add(paths, due, what)
    await message.answer(t("reminder.set", when=reminders.when({"due": due})))


def _intent_lines(paths: StatePaths) -> list[str]:
    return [
        t(
            "intent.line",
            index=index,
            word=esc(row["word"]),
            message=esc(row["message"]),
            fired=row["fired"],
            limit=intents.FIRE_LIMIT,
        )
        for index, row in enumerate(intents.listing(paths), start=1)
    ]


@router.message(Command("intent"))
async def intent(message: Message, command: CommandObject, paths: StatePaths) -> None:
    verb, _, rest = (command.args or "").strip().partition(" ")
    if verb == "add" and "|" in rest:
        word, _, text = rest.partition("|")
        intents.add(paths, word.strip(), text.strip())
        await message.answer(t("intent.added", word=esc(word.strip())))
    elif verb == "rm" and rest.strip().isdigit():
        done = intents.remove(paths, int(rest))
        await message.answer(t("intent.removed" if done else "intent.usage"))
    elif verb == "list":
        lines = _intent_lines(paths)
        await message.answer(
            t("intent.list", lines="\n".join(lines)) if lines else t("intent.none")
        )
    else:
        await message.answer(t("intent.usage"))
