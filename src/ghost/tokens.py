import os
from pathlib import Path

from ghost.projects import KEY_PATTERN


def read(directory: Path, project: str) -> dict[str, str]:
    file = directory / f"{project}.env"
    if not KEY_PATTERN.match(project) or not file.is_file():
        return {}
    pairs = (
        line.split("=", 1)
        for line in file.read_text().splitlines()
        if "=" in line and not line.lstrip().startswith("#")
    )
    return {key.strip(): value.strip().strip("\"'") for key, value in pairs}


def worker_env(directory: Path, project: str) -> dict[str, str]:
    return {**os.environ, **read(directory, project)}


def loose_files(directory: Path) -> list[str]:
    if not directory.is_dir():
        return []
    return [f.name for f in directory.glob("*.env") if f.stat().st_mode & 0o077]
