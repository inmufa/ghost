"""Does the owner's message itself approve pushing?"""

import re

PUSH = re.compile(
    r"\b(push|merge|deploy|release)\b(?!\s+(notification|message|token|button|note))"
    r"|\bopen (an? |the )?(mr|pr|pull request|merge request)\b"
    r"|\b(запушь|запуш|пуш|пушь|смержи|задеплой)\b",
    re.IGNORECASE,
)
NEGATED = re.compile(
    r"\b(don'?t|do not|not|no|never|without|before|не|без)\b[^.!?\n]{0,30}"
    r"\b(push|merge|deploy|release|пуш\w*|мерж\w*|депло\w*)",
    re.IGNORECASE,
)


def asks_push(text: str) -> bool:
    return bool(PUSH.search(text)) and not NEGATED.search(text)
