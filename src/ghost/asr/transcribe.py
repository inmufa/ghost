"""Standalone script run by the asr venv: transcribe.py <audio> <auto|language>."""

import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

HOME = Path(os.environ["GHOST_ASR_HOME"])
FFMPEG = os.environ.get("GHOST_FFMPEG", "ffmpeg")
os.environ.setdefault("HF_HOME", str(HOME / "hf"))
SAMPLE_RATE = 16000
MODEL = "large-v3-turbo"
UZBEK = HOME / "models" / "ct2-whisper-small-uzbek"


def load_audio(source: str) -> np.ndarray:
    with tempfile.TemporaryDirectory() as tmp:
        wav = f"{tmp}/a.wav"
        convert = [FFMPEG, "-y", "-loglevel", "error", "-i", source, "-vn", "-ac", "1"]
        subprocess.run([*convert, "-ar", str(SAMPLE_RATE), wav], check=True)
        with wave.open(wav) as reader:
            frames = reader.readframes(reader.getnframes())
    return np.frombuffer(frames, np.int16).astype(np.float32) / 32768


def main() -> None:
    from faster_whisper import WhisperModel

    source, lang = sys.argv[1], sys.argv[2]
    # The tuned Uzbek model is used where someone put it; the same model as on
    # a Mac serves everything else and finds the language itself.
    model_path = str(UZBEK) if lang == "uz" and UZBEK.is_dir() else MODEL
    model = WhisperModel(model_path, device="cpu", compute_type="int8", cpu_threads=4)
    segments, _ = model.transcribe(
        load_audio(source),
        language=None if lang == "auto" else lang,
        beam_size=1,
        condition_on_previous_text=False,
        vad_filter=False,
    )
    print(" ".join(segment.text.strip() for segment in segments))


if __name__ == "__main__":
    main()
