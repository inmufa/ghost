from aiogram.filters.callback_data import CallbackData


class PlanCb(CallbackData, prefix="plan"):
    action: str
    key: str


class ControlCb(CallbackData, prefix="ctl"):
    action: str


class ModelCb(CallbackData, prefix="mdl"):
    name: str


class EffortCb(CallbackData, prefix="eff"):
    name: str


class AccountCb(CallbackData, prefix="acct"):
    name: str
    key: str = ""


class FollowCb(CallbackData, prefix="fup"):
    action: str
    name: str


class PadCb(CallbackData, prefix="pad"):
    key: str


class KnockCb(CallbackData, prefix="knock"):
    action: str
    key: str
