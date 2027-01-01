import asyncio
import os
import subprocess
import sys
from pathlib import Path

from ghost.settings import Settings

HERE = Path(__file__).parent
TIMEOUT_SECONDS = 300
IS_MAC = sys.platform == "darwin"


class LowMemoryError(RuntimeError):
    pass


class NoSpeechError(RuntimeError):
    """Speech recognition is not set up on this computer."""


def mem_available_mb() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable"):
            return int(line.split()[1]) // 1024
    return 0


def command(settings: Settings, audio: Path, lang: str) -> list[str]:
    if IS_MAC:
        script = str(HERE / "transcribe_mac.py")
        return ["uv", "run", "--quiet", "--script", script, str(audio), lang]
    python = str(settings.ASR_HOME / "bin" / "python")
    return [python, str(HERE / "transcribe.py"), str(audio), lang]


def _run(settings: Settings, audio: Path, lang: str) -> str:
    env = {
        **os.environ,
        "GHOST_ASR_HOME": str(settings.ASR_HOME),
        "GHOST_FFMPEG": settings.FFMPEG_BIN,
    }
    result = subprocess.run(
        command(settings, audio, lang),
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
        env=env,
    )
    return result.stdout.strip()


async def transcribe(settings: Settings, audio: Path, lang: str) -> str:
    if not IS_MAC and mem_available_mb() < settings.MIN_FREE_MB_FOR_ASR:
        raise LowMemoryError
    if not IS_MAC and not (settings.ASR_HOME / "bin" / "python").exists():
        raise NoSpeechError
    return await asyncio.to_thread(_run, settings, audio, lang)
