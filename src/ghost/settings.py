from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = Path.home() / ".config" / "ghost"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=CONFIG_DIR / "bot.env", extra="ignore")

    ALLOWED_IDS: frozenset[int] = frozenset({1120883710})
    REPORT_CHAT_ID: int = 1120883710
    STATE_DIR: Path = Path.home() / ".local" / "state" / "ghost"
    ASR_HOME: Path = Path.home() / ".local" / "share" / "ghost" / "asr"
    CLAUDE_BIN: str = "claude"
    WORKER_MODEL: str = ""
    ACCOUNTS: dict[str, Path] = {
        "main": Path.home() / ".claude",
        "claude2": Path.home() / "config" / ".claude2",
    }
    FFMPEG_BIN: str = "ffmpeg"
    VENICE_KEY_FILE: Path = CONFIG_DIR / "venice.key"
    VENICE_MODEL: str = "deepseek-v4-1-flash-1214-unrestricted"
    WEB_PROFILE: Path = CONFIG_DIR / "browser"
    SIGN_IN_EMAIL: str = ""
    WEB_SCRIPTS: Path = Path.home() / ".local" / "share" / "ghost" / "web"
    TOKENS_DIR: Path = CONFIG_DIR / "tokens"
    MIN_FREE_MB_FOR_ASR: int = 2000
    MAX_VOICE_SECONDS: int = 120

    CHAT_IN_BOT: bool = True
    APP_URL: str = ""
    APP_PORT: int = 8907
    APP_FILE: Path = CONFIG_DIR / "app.json"
    APP_PAGES: Path = ROOT / "mini-app" / "dist"
    TUNNEL_SERVER: str = "ghost@144.91.81.209"

    TG_ENV_FILE: Path = Path.home() / ".config" / "telegram" / ".env"
    TG_SESSION: Path = Path.home() / ".config" / "telegram" / "session"

    @property
    def has_chat(self) -> bool:
        """Without the app there is no other place to talk."""
        return self.CHAT_IN_BOT or not self.APP_URL

    @property
    def projects_file(self) -> Path:
        return ROOT / "config" / "projects.json"

    @property
    def watch_file(self) -> Path:
        return ROOT / "config" / "watch.json"


class BotSettings(Settings):
    BOT_TOKEN: SecretStr


@lru_cache
def get_settings() -> Settings:
    return Settings()
