import asyncio
import os
import subprocess
from pathlib import Path

from ghost.settings import Settings

SCRIPT = Path(__file__).with_name("transcribe.py")
TIMEOUT_SECONDS = 300


class LowMemoryError(RuntimeError):
    pass


def mem_available_mb() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable"):
            return int(line.split()[1]) // 1024
    return 0


def _run(settings: Settings, audio: Path, lang: str) -> str:
    env = {
        **os.environ,
        "GHOST_ASR_HOME": str(settings.ASR_HOME),
        "GHOST_FFMPEG": settings.FFMPEG_BIN,
    }
    result = subprocess.run(
        [str(settings.ASR_HOME / "bin" / "python"), str(SCRIPT), str(audio), lang],
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
        env=env,
    )
    return result.stdout.strip()


async def transcribe(settings: Settings, audio: Path, lang: str) -> str:
    if mem_available_mb() < settings.MIN_FREE_MB_FOR_ASR:
        raise LowMemoryError
    return await asyncio.to_thread(_run, settings, audio, lang)
