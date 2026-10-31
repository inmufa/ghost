from dataclasses import dataclass

from ghost.settings import Settings


@dataclass(frozen=True)
class Credentials:
    api_id: int
    api_hash: str


def read_credentials(settings: Settings) -> Credentials:
    values = {}
    for line in settings.TG_ENV_FILE.read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            key, _, value = line.partition("=")
            values[key.strip().upper()] = value.strip().strip("'\"")
    api_id = next(v for k, v in values.items() if "ID" in k)
    api_hash = next(v for k, v in values.items() if "HASH" in k)
    return Credentials(int(api_id), api_hash)
