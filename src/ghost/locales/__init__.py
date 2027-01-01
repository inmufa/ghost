from ghost.locales import app, en, flow, ops, tasks

TEXTS = {**en.TEXTS, **ops.TEXTS, **tasks.TEXTS, **flow.TEXTS, **app.TEXTS}


def t(key: str, /, **ctx: object) -> str:
    text = TEXTS[key]
    return text.format(**ctx) if ctx else text
