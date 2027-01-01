from collections.abc import Iterable
from itertools import groupby
from math import ceil

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from ghost import models
from ghost.bot.callbacks import (
    AccountCb,
    AdoptCb,
    AllowCb,
    ApprovalCb,
    AskCb,
    ControlCb,
    EffortCb,
    FollowCb,
    ModelCb,
    PadCb,
    PlanCb,
    PushCb,
    QueueCb,
    SessionCb,
    SuggestCb,
    WaitCb,
)
from ghost.locales import t

# The longest label that is still readable on a phone with this many in a row.
LONGEST = {5: 5, 4: 7, 3: 10, 2: 17}


def _in_a_row(labels: list[str]) -> int:
    """How many fit side by side, so that the rows come out even."""
    longest = max(map(len, labels))
    fitting = next((n for n, most in LONGEST.items() if longest <= most), 1)
    return ceil(len(labels) / ceil(len(labels) / fitting))


def side_by_side(buttons: Iterable[InlineKeyboardButton]) -> InlineKeyboardMarkup:
    """Short labels share a row, a label too long for that gets its own."""
    rows = []
    for is_short, group in groupby(buttons, lambda b: len(b.text) <= LONGEST[2]):
        same = list(group)
        width = _in_a_row([button.text for button in same]) if is_short else 1
        rows += [same[i : i + width] for i in range(0, len(same), width)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def approval_keyboard(key: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=t("button.send"), callback_data=ApprovalCb(action="send", key=key)
    )
    builder.button(
        text=t("button.cancel"), callback_data=ApprovalCb(action="cancel", key=key)
    )
    return side_by_side(builder.buttons)


def pad_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for digit in "123456789":
        builder.button(text=digit, callback_data=PadCb(key=digit))
    builder.button(text=t("button.cancel"), callback_data=PadCb(key="cancel"))
    builder.button(text="0", callback_data=PadCb(key="0"))
    builder.button(text=t("button.back"), callback_data=PadCb(key="back"))
    builder.adjust(3)
    return builder.as_markup()


def plan_keyboard(key: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("button.run"), callback_data=PlanCb(action="run", key=key))
    builder.button(text=t("button.skip"), callback_data=PlanCb(action="skip", key=key))
    builder.button(
        text=t("button.discuss"), callback_data=PlanCb(action="discuss", key=key)
    )
    return side_by_side(builder.buttons)


def control_keyboard(*, paused: bool) -> InlineKeyboardMarkup:
    toggle = "resume" if paused else "pause"
    builder = InlineKeyboardBuilder()
    builder.button(text=t("button.stop"), callback_data=ControlCb(action="stop"))
    builder.button(text=t(f"button.{toggle}"), callback_data=ControlCb(action=toggle))
    return side_by_side(builder.buttons)


def question_keyboard(key: str, options: list[str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for index, option in enumerate(options):
        builder.button(text=option[:60], callback_data=AskCb(key=key, index=index))
    return side_by_side(builder.buttons)


def model_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for name in models.CHOICES:
        builder.button(text=name, callback_data=ModelCb(name=name))
    for name in models.EFFORTS:
        builder.button(
            text=t("effort.button", name=name), callback_data=EffortCb(name=name)
        )
    builder.adjust(len(models.CHOICES), len(models.EFFORTS))
    return builder.as_markup()


def account_keyboard(names: list[str], key: str = "") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    label = "account.continue" if key else "account.switch"
    for name in names:
        builder.button(
            text=t(label, name=name), callback_data=AccountCb(name=name, key=key)
        )
    return side_by_side(builder.buttons)


def queue_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("button.queue_send"), callback_data=QueueCb(action="send"))
    builder.button(text=t("button.queue_drop"), callback_data=QueueCb(action="drop"))
    return side_by_side(builder.buttons)


def followup_keyboard(name: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for action in ("continue", "ignore"):
        builder.button(
            text=t(f"followup.{action}"),
            callback_data=FollowCb(action=action, name=name),
        )
    return side_by_side(builder.buttons)


def waits_keyboard(ids: list[str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for index, wait_id in enumerate(ids, start=1):
        builder.button(
            text=t("wait.cancel", index=index), callback_data=WaitCb(id=wait_id)
        )
    return side_by_side(builder.buttons)


def push_keyboard(slot: str, waiting: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    names = ", ".join(dict.fromkeys(item["branch"] for item in waiting))
    builder.button(
        text=t("button.push", branch=names)[:60], callback_data=PushCb(slot=slot)
    )
    return side_by_side(builder.buttons)


def suggestion_keyboard(task: str, key: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for action in ("start", "skip"):
        builder.button(
            text=t(f"suggest.{action}"),
            callback_data=SuggestCb(action=action, task=task, key=key),
        )
    return side_by_side(builder.buttons)


def allow_keyboard(task: str, key: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for action in ("yes", "no"):
        builder.button(
            text=t(f"allow.{action}"),
            callback_data=AllowCb(action=action, task=task, key=key),
        )
    return side_by_side(builder.buttons)


def sessions_keyboard(
    found: list[dict], current: str, others: list[tuple[str, str]] = ()
) -> InlineKeyboardMarkup:
    """Tasks (a link when they have a topic), then other sessions to take over."""
    builder = InlineKeyboardBuilder()
    widths = []
    for item in found:
        slot, state = item["slot"], item["state"]
        mark = t("session.current") if slot == current else ""
        label = t("session.button", slot=slot, state=t(f"session.{state}"), mark=mark)
        if link := item.get("link"):
            builder.button(text=label, url=link)
        else:
            builder.button(text=label, callback_data=SessionCb(action="use", slot=slot))
        if state == "running":
            builder.button(
                text=t("session.stop"),
                callback_data=SessionCb(action="stop", slot=slot),
            )
        widths.append(2 if state == "running" else 1)
    for session, title in others:
        builder.button(
            text=t("session.adopt", title=title)[:60],
            callback_data=AdoptCb(session=session),
        )
        widths.append(1)
    builder.adjust(*widths)
    return builder.as_markup()
