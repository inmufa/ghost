import tempfile
from pathlib import Path

from telethon import TelegramClient
from telethon.tl.custom import Message

from ghost.asr.client import LowMemoryError, NoSpeechError, transcribe
from ghost.locales import t
from ghost.settings import Settings


async def voice_text(
    client: TelegramClient, settings: Settings, message: Message
) -> str:
    duration = getattr(message.file, "duration", 0) or 0
    if duration > settings.MAX_VOICE_SECONDS:
        return t("item.voice_too_long")
    with tempfile.TemporaryDirectory() as folder:
        path = await client.download_media(message, file=str(Path(folder) / "note"))
        try:
            heard = await transcribe(settings, Path(str(path)), "uz")
        except NoSpeechError:
            return t("item.voice_failed")
        except LowMemoryError:
            return t("item.voice_low_memory")
    return t("item.voice_uzbek", text=heard) if heard else t("item.voice_failed")
