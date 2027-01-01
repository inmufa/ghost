from aiogram.filters.callback_data import CallbackData


class ApprovalCb(CallbackData, prefix="appr"):
    action: str
    key: str


class PlanCb(CallbackData, prefix="plan"):
    action: str
    key: str


class ControlCb(CallbackData, prefix="ctl"):
    action: str


class AskCb(CallbackData, prefix="ask"):
    key: str
    index: int


class ModelCb(CallbackData, prefix="mdl"):
    name: str


class EffortCb(CallbackData, prefix="eff"):
    name: str


class AccountCb(CallbackData, prefix="acct"):
    name: str
    key: str = ""


class QueueCb(CallbackData, prefix="que"):
    action: str


class FollowCb(CallbackData, prefix="fup"):
    action: str
    name: str


class WaitCb(CallbackData, prefix="wait"):
    id: str


class PushCb(CallbackData, prefix="push"):
    slot: str


class SuggestCb(CallbackData, prefix="sug"):
    action: str
    task: str
    key: str


class AllowCb(CallbackData, prefix="alw"):
    action: str
    task: str
    key: str


class AdoptCb(CallbackData, prefix="adp"):
    session: str


class PadCb(CallbackData, prefix="pad"):
    key: str


class SessionCb(CallbackData, prefix="ses"):
    action: str
    slot: str


class KnockCb(CallbackData, prefix="knock"):
    action: str
    key: str
