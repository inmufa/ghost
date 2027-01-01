import tempfile
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.types import Message

from ghost.asr.client import LowMemoryError, NoSpeechError, transcribe
from ghost.bot.formatting import esc
from ghost.bot.progress import tag
from ghost.bot.stack import address, submit
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry
from ghost.settings import Settings

router = Router(name="voice")


@router.message(F.voice | F.audio | F.video_note)
async def voice_command(
    message: Message,
    bot: Bot,
    settings: Settings,
    paths: StatePaths,
    registry: ProjectRegistry,
) -> None:
    media = message.voice or message.audio or message.video_note
    if media is None:
        return
    if (media.duration or 0) > settings.MAX_VOICE_SECONDS:
        await message.answer(t("voice.too_long"))
        return
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "note"
        await bot.download(media, destination=target)
        try:
            heard = await transcribe(settings, target, "auto")
        except NoSpeechError:
            await message.answer(t("voice.not_here"))
            return
        except LowMemoryError:
            await message.answer(t("voice.low_memory"))
            return
    if not heard:
        await message.answer(t("voice.empty"))
        return
    project, body = address(paths, message, heard, registry.get())
    shown = await message.reply(
        t("voice.heard", heard=esc(heard), tag=tag(project or "")),
        disable_notification=True,
    )
    await submit(
        message,
        bot,
        paths,
        project,
        t("voice.caution", text=body),
        {"chat_id": shown.chat.id, "message_id": shown.message_id, "text": heard},
    )
