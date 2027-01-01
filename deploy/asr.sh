#!/usr/bin/env bash
# Speech recognition for Linux, in its own environment. It installs the
# project's "asr" extra; the model downloads once. Safe to run again.
set -euo pipefail

home="${ASR_HOME:-$HOME/.local/share/ghost/asr}"
repo="$(cd "$(dirname "$0")/.." && pwd)"

[[ -x "$home/bin/python" ]] || uv venv -q --python 3.12 "$home"
uv export -q --frozen --extra asr --no-dev --no-emit-project --project "$repo" |
    uv pip install -q --python "$home/bin/python" -r /dev/stdin
HF_HOME="$home/hf" "$home/bin/python" -c \
    'from faster_whisper import download_model; download_model("large-v3-turbo")' \
    >/dev/null
