from ghost.locales import en, ops, tasks

TEXTS = {**en.TEXTS, **ops.TEXTS, **tasks.TEXTS}


def t(key: str, **ctx: object) -> str:
    text = TEXTS[key]
    return text.format(**ctx) if ctx else text
