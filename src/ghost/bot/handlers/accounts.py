import json
import time

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from ghost import accounts, runner
from ghost.bot.callbacks import AccountCb
from ghost.bot.keyboards import account_keyboard
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.settings import Settings

router = Router(name="accounts")


def _window(found: dict, name: str) -> str:
    window = found.get(name)
    if not window:
        return t("account.no_data")
    left = max(int(window["resets_at"] - time.time()), 0)
    return t(
        "account.window",
        pct=f"{window['pct']:.0f}",
        left=f"{left // 3600}h{left % 3600 // 60:02d}m",
    )


def overview(settings: Settings, paths: StatePaths) -> str:
    current = accounts.active(paths, settings.ACCOUNTS)
    lines = []
    for name, directory in settings.ACCOUNTS.items():
        found = accounts.usage(directory)
        lines.append(
            t(
                "account.line",
                mark=t("account.mark") if name == current else "",
                name=name,
                five=_window(found, "five_hour"),
                week=_window(found, "seven_day"),
            )
        )
    return t("account.head", lines="\n".join(lines))


@router.message(Command("account"))
async def show_accounts(
    message: Message, settings: Settings, paths: StatePaths
) -> None:
    current = accounts.active(paths, settings.ACCOUNTS)
    others = [name for name in settings.ACCOUNTS if name != current]
    await message.answer(
        overview(settings, paths), reply_markup=account_keyboard(others)
    )


def _relaunch(paths: StatePaths, key: str) -> bool:
    """Run a task that hit the limit again; the thread digest carries its context."""
    hit = paths.limited / f"{key}.json"
    done = paths.runs_done / f"{key}.json"
    if not hit.exists() or not done.exists():
        return False
    payload = {**json.loads(done.read_text()), "continued": True}
    hit.unlink(missing_ok=True)
    runner.launch(paths, payload, payload.get("project"))
    return True


@router.callback_query(AccountCb.filter())
async def switch(
    query: CallbackQuery,
    callback_data: AccountCb,
    settings: Settings,
    paths: StatePaths,
) -> None:
    if callback_data.name not in settings.ACCOUNTS:
        await query.answer()
        return
    accounts.choose(paths, callback_data.name)
    text = t("account.switched", name=callback_data.name)
    if callback_data.key:
        resumed = _relaunch(paths, callback_data.key)
        text = t(
            "account.resumed" if resumed else "account.gone", name=callback_data.name
        )
    await query.answer()
    if isinstance(query.message, Message):
        await query.message.edit_reply_markup(reply_markup=None)
        await query.message.answer(text)
