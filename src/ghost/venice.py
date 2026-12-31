"""Questions to an uncensored model on Venice AI, outside the Claude sessions."""

import asyncio
import http.client
import json
import urllib.error
import urllib.request
from pathlib import Path

from ghost import files
from ghost.paths import StatePaths

URL = "https://api.venice.ai/api/v1/chat/completions"
TIMEOUT = 180
KEPT_MESSAGES = 20
SYSTEM = (
    "You answer one person in a Telegram chat. Be direct and short, in the "
    "language of the question. Use plain Markdown without tables."
)
BAD_KEY, NO_CREDIT, BUSY = 401, 402, 429
FAILED, EMPTY = "failed", "empty"
REASONS = {BAD_KEY: "key", NO_CREDIT: "credit", BUSY: "busy"}


class VeniceError(Exception):
    """`reason` names the text to show: key, credit, busy, empty or failed."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def key_of(file: Path) -> str:
    try:
        return file.read_text().strip()
    except OSError:
        return ""


def save_key(file: Path, key: str) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    file.touch(mode=0o600)
    file.chmod(0o600)
    file.write_text(key + "\n")


def complete(key: str, model: str, messages: list[dict], **extra: object) -> str:
    body = {
        "model": model,
        "messages": messages,
        "venice_parameters": {
            "include_venice_system_prompt": False,
            "strip_thinking_response": True,
        },
        **extra,
    }
    request = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "ghost",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310
            answer = json.load(response)["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as error:
        raise VeniceError(REASONS.get(error.code, FAILED)) from error
    except (
        OSError,
        http.client.HTTPException,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
    ) as error:
        raise VeniceError(FAILED) from error
    return (answer or "").strip()


def check(key: str, model: str) -> bool:
    """Whether Venice accepts the key; False when it does but there is no credit."""
    try:
        complete(key, model, [{"role": "user", "content": "Say ok"}], max_tokens=16)
    except VeniceError as error:
        if error.reason == "credit":
            return False
        raise
    return True


def history(paths: StatePaths) -> list[dict]:
    try:
        return json.loads(paths.venice.read_text())
    except (OSError, ValueError):
        return []


def forget(paths: StatePaths) -> None:
    paths.venice.unlink(missing_ok=True)


async def ask(paths: StatePaths, key: str, model: str, question: str) -> str:
    """The answer, with the last messages as context; a failed question is not kept."""
    talk = [*history(paths), {"role": "user", "content": question}]
    messages = [{"role": "system", "content": SYSTEM}, *talk]
    answer = await asyncio.to_thread(complete, key, model, messages)
    if not answer:
        raise VeniceError(EMPTY)
    talk.append({"role": "assistant", "content": answer})
    files.write_json(paths.venice, talk[-KEPT_MESSAGES:])
    return answer
