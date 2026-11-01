from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from ghost import models
from ghost.bot.callbacks import ApprovalCb, AskCb, ControlCb, ModelCb, PlanCb
from ghost.locales import t


def approval_keyboard(key: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=t("button.send"), callback_data=ApprovalCb(action="send", key=key)
    )
    builder.button(
        text=t("button.cancel"), callback_data=ApprovalCb(action="cancel", key=key)
    )
    builder.adjust(2)
    return builder.as_markup()


def plan_keyboard(key: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("button.run"), callback_data=PlanCb(action="run", key=key))
    builder.button(text=t("button.skip"), callback_data=PlanCb(action="skip", key=key))
    builder.adjust(2)
    return builder.as_markup()


def control_keyboard(*, paused: bool) -> InlineKeyboardMarkup:
    toggle = "resume" if paused else "pause"
    builder = InlineKeyboardBuilder()
    builder.button(text=t("button.stop"), callback_data=ControlCb(action="stop"))
    builder.button(text=t(f"button.{toggle}"), callback_data=ControlCb(action=toggle))
    builder.adjust(2)
    return builder.as_markup()


def question_keyboard(key: str, options: list[str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for index, option in enumerate(options):
        builder.button(text=option[:40], callback_data=AskCb(key=key, index=index))
    builder.adjust(2)
    return builder.as_markup()


def model_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for name in models.CHOICES:
        builder.button(text=name, callback_data=ModelCb(name=name))
    builder.adjust(len(models.CHOICES))
    return builder.as_markup()
