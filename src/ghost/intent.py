import re

QUESTION_START = re.compile(
    r"^(what|which|who|when|where|why|how|is|are|do|does|did|any|show|list|tell me)\b",
    re.IGNORECASE,
)
ACTION_WORDS = re.compile(
    r"\b(fix|merge|deploy|push|create|add|remove|delete|update|implement|run|release|"
    r"open an?|write|change|rename|revert|rebase)\b",
    re.IGNORECASE,
)


def is_question(text: str) -> bool:
    body = text.strip()
    asks = body.endswith("?") or bool(QUESTION_START.match(body))
    return asks and not ACTION_WORDS.search(body)
