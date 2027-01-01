"""Messages of a task in the shape the app shows."""

from aiohttp import web

from ghost import talk
from ghost.app.context import CONTEXT
from ghost.app.errors import NOT_FOUND, AppError
from ghost.app.view import tasks
from ghost.bot import layout
from ghost.paths import StatePaths

routes = web.RouteTableDef()
NEWEST = 100
MILLISECONDS = 1000


def shown(row: dict) -> dict:
    """An answer shows its point first; the long part stays folded."""
    message = {
        "id": row["id"],
        "from": row["from"],
        "text": row["text"],
        "at": int(row["at"] * MILLISECONDS),
    }
    if row["from"] == "ghost":
        head, details, question = layout.split(row["text"])
        message["text"] = f"{head}\n\n{question}" if question else head
        if details:
            message["details"] = details
    if row.get("files"):
        message["files"] = row["files"]
    return message


def since(paths: StatePaths, slot: str, last_id: str) -> list[dict]:
    """The messages after this one, all of the newest when it is not among them."""
    rows = talk.last(paths, slot, NEWEST)
    places = [index for index, row in enumerate(rows) if row["id"] == last_id]
    return [shown(row) for row in rows[places[-1] + 1 if places else 0 :]]


def task_of(request: web.Request) -> str:
    """The slot of the task in the address; only tasks that exist get through."""
    task_id = request.match_info["task"]
    slot = tasks.slot_of(task_id)
    is_known = tasks.exists(request.app[CONTEXT].paths, slot)
    if not is_known or tasks.id_of(slot) != task_id:
        raise AppError(NOT_FOUND)
    return slot


@routes.get("/api/tasks/{task}/talk")
async def newest(request: web.Request) -> web.Response:
    slot = task_of(request)
    return web.json_response(since(request.app[CONTEXT].paths, slot, ""))
