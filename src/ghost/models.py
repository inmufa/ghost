from ghost.paths import StatePaths

CHOICES = ("opus", "sonnet", "haiku")
DEFAULT_LABEL = "default"


def chosen(paths: StatePaths) -> str:
    if not paths.model_file.exists():
        return ""
    name = paths.model_file.read_text().strip()
    return name if name in CHOICES else ""


def choose(paths: StatePaths, name: str) -> None:
    paths.model_file.write_text(name)


def active(paths: StatePaths, fallback: str = "") -> str:
    return chosen(paths) or fallback
