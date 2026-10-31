import tempfile
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.types import Message

from ghost import control, runner
from ghost.asr.client import LowMemoryError, transcribe
from ghost.bot.formatting import esc
from ghost.bot.progress import tag, track
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.projects import ProjectRegistry, route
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
            heard = await transcribe(settings, target, "en")
        except LowMemoryError:
            await message.answer(t("voice.low_memory"))
            return
    if not heard:
        await message.answer(t("voice.empty"))
        return
    project, body = route(heard, registry.get())
    text = control.combine(control.interrupt(paths), t("voice.caution", text=body))
    run_file = runner.launch(paths, {"source": "voice", "text": text}, project)
    label = project or ""
    sent = await message.answer(t("voice.heard", heard=esc(heard), tag=tag(label)))
    track(bot, sent, paths, run_file.stem)
