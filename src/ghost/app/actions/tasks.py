"""Starting, naming and closing tasks, and the model each of them uses."""

import asyncio

from aiohttp import web

from ghost import chat, closing, control, models, runner, saved, slots, talk
from ghost.app.actions.send import MAX_TEXT, deliver, halt
from ghost.app.context import CONTEXT, Context, body_of, text_of
from ghost.app.errors import CANNOT_CLOSE, INVALID, NOT_FOUND, AppError
from ghost.app.view.live import HUB
from ghost.app.view.messages import task_of
from ghost.app.view.tasks import id_of
from ghost.paths import StatePaths

routes = web.RouteTableDef()
MAX_TITLE = 60
FIRST_WORDS = 40
STOP_LOOKS = 50
STOP_LOOK = 0.2


def _title(text: str) -> str:
    """The first words of the first line, cut between words."""
    line = " ".join(text.strip().split("\n", 1)[0].split())
    if len(line) > FIRST_WORDS:
        line = line[:FIRST_WORDS].rsplit(" ", 1)[0].rstrip(",.;:- ")
    return line[:1].upper() + line[1:]


def _free_slug(context: Context, title: str) -> str:
    """A name no open, closed or project task has; other alphabets get a number."""
    try:
        base = saved.slugify(title)
    except ValueError:
        base = "task"
    taken = {*saved.load(context.paths), *context.registry.get(), saved.GENERAL}
    slug, number = base, 1
    while slug in taken:
        number += 1
        slug = f"{base}-{number}"
    return slug


def _named(title: str) -> str:
    title = " ".join(title.split())
    if not title or not title.isprintable():
        raise AppError(INVALID)
    return title


@routes.post("/api/tasks")
async def start(request: web.Request) -> web.Response:
    context, body = request.app[CONTEXT], await body_of(request)
    text = text_of(body, "text", MAX_TEXT).strip()
    folder = text_of(body, "folder", MAX_TITLE, needed=False)
    project = context.registry.get().get(folder)
    if folder and project is None:
        raise AppError(INVALID)
    title = _title(text)
    try:
        item = saved.create(
            context.paths,
            _free_slug(context, title),
            title=title,
            kind="code" if project else "general",
            repo=project.repo if project else "",
            separate=True,
        )
    except ValueError as error:
        raise AppError(INVALID) from error
    talk.add(context.paths, item.slug, "me", text)
    deliver(context, item.slug, text)
    await request.app[HUB].look()
    return web.json_response({"id": id_of(item.slug)}, status=201)


@routes.post("/api/tasks/{task}/rename")
async def rename(request: web.Request) -> web.Response:
    context, slot, body = request.app[CONTEXT], task_of(request), await body_of(request)
    title = _named(text_of(body, "name", MAX_TITLE))
    if slot == saved.GENERAL:
        raise AppError(NOT_FOUND)
    saved.update(context.paths, slot, title=title, renamed=True)
    await request.app[HUB].look()
    return web.Response(status=204)


@routes.post("/api/tasks/{task}/model")
async def choose_model(request: web.Request) -> web.Response:
    context, slot, body = request.app[CONTEXT], task_of(request), await body_of(request)
    if (name := body.get("model")) not in models.CHOICES:
        raise AppError(INVALID)
    models.choose_for(context.paths, slot, name)
    await request.app[HUB].look()
    return web.Response(status=204)


async def _wait_until_still(paths: StatePaths, slot: str) -> None:
    """Stop the task and give its last step a moment to end."""
    halt(paths, slot)
    scopes = [paths.at(name) for name in (slot, slot + saved.TEAM_SUFFIX)]
    scopes = [sp for sp in scopes if sp.slot in slots.names(paths)]
    for _ in range(STOP_LOOKS):
        if not any(runner.is_busy(sp) for sp in scopes):
            return
        await asyncio.sleep(STOP_LOOK)
    raise AppError(CANNOT_CLOSE)


@routes.post("/api/tasks/{task}/fresh")
async def start_fresh(request: web.Request) -> web.Response:
    context, slot = request.app[CONTEXT], task_of(request)
    await _wait_until_still(context.paths, slot)
    control.clear_stack(slots.scoped(context.paths, slot))
    chat.drop(context.paths, slot)
    talk.clear(context.paths, slot)
    await request.app[HUB].look()
    return web.Response(status=204)


@routes.post("/api/tasks/{task}/close")
async def close(request: web.Request) -> web.Response:
    context, slot = request.app[CONTEXT], task_of(request)
    if slot == saved.GENERAL:
        raise AppError(NOT_FOUND)
    await _wait_until_still(context.paths, slot)
    try:
        closing.close(context.paths, slot)
    except ValueError as error:
        raise AppError(CANNOT_CLOSE) from error
    await request.app[HUB].look()
    return web.Response(status=204)
