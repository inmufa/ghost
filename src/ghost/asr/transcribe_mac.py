# /// script
# requires-python = ">=3.11"
# dependencies = ["mlx-whisper"]
# ///
"""Speech to text on a Mac's GPU: transcribe_mac.py <audio> <auto|language>."""

import sys

import mlx_whisper

MODEL = "mlx-community/whisper-large-v3-turbo"


def main() -> None:
    source, lang = sys.argv[1], sys.argv[2]
    result = mlx_whisper.transcribe(
        source,
        path_or_hf_repo=MODEL,
        language=None if lang == "auto" else lang,
        condition_on_previous_text=False,
    )
    print(result["text"].strip())


if __name__ == "__main__":
    main()
