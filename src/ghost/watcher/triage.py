import re

TRIVIAL = re.compile(
    r"^(assalomu alaykum|assalomu aleykum|salom|va alaykum assalom|va alaykum|ok|okay|"
    r"ha|yaxshi|yaxshimisiz|rahmat|raxmat|xop|hop|bor|tushunarli|buldi|bo'ldi|zo'r|"
    r"good|thanks|thx|да|ок|окей|спасибо|привет|хорошо|понял|ага|\+|👍|🙏|❤️)"
    r"(\s+(bro|aka|uka|opa|brat|dostum|akajon))?[\s!.?,)]*$",
    re.IGNORECASE,
)
SHORT_WORDS = 2
SHORT_LENGTH = 14


def is_trivial(text: str) -> bool:
    stripped = text.strip()
    if TRIVIAL.match(stripped):
        return True
    short = len(stripped.split()) <= SHORT_WORDS and len(stripped) < SHORT_LENGTH
    return short and "?" not in stripped


def is_relevant(
    text: str, *, mentioned: bool, is_dm: bool, triggers: tuple[str, ...]
) -> bool:
    lowered = text.lower()
    if mentioned or any(trigger in lowered for trigger in triggers):
        return True
    return is_dm and not is_trivial(text)
