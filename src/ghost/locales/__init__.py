from ghost.locales import en

TEXTS = en.TEXTS


def t(key: str, **ctx: object) -> str:
    text = TEXTS[key]
    return text.format(**ctx) if ctx else text
