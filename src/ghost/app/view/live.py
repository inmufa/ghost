"""Live changes for every open page.

One loop looks at the files while somebody listens and sends only what differs. A page
first gets the whole state, so a dropped connection heals by connecting again.
"""

import asyncio
import contextlib
import json
import logging
import sys
import time
from dataclasses import dataclass, field

from aiohttp import web

from ghost import accounts
from ghost.app.context import CONTEXT, Context
from ghost.app.guard import DEVICE
from ghost.app.view.snapshot import Event, Look, Reader, changes
from ghost.bot.alerts.buttons import page_version
from ghost.locales import t

log = logging.getLogger(__name__)
routes = web.RouteTableDef()
LOOK_SECONDS = 1.0
BEAT_SECONDS = 15
LIMITS_SECONDS = 60
MAX_WAITING = 200
MILLISECONDS = 1000
OUT: Event = ("out", "")
LATE: Event = ("late", "")
LAST = (OUT, LATE)
LIMITS = (("five_hour", "5 hours"), ("seven_day", "Week"))


def not_here() -> list[str]:
    """What the Mac could do and this computer cannot, said plainly."""
    if sys.platform == "darwin":
        return []
    return [t(f"app.away.{name}") for name in ("screen", "chrome", "telegram", "files")]


def _limits(context: Context) -> list[dict]:
    usage = accounts.active_usage(context.paths, context.settings.ACCOUNTS)
    return [
        {
            "id": key,
            "name": name,
            "used": round(usage.get(key, {}).get("pct") or 0),
            "resetsAt": int((usage.get(key, {}).get("resets_at") or 0) * MILLISECONDS),
        }
        for key, name in LIMITS
        if usage
    ]


@dataclass(eq=False)
class Listener:
    device: str
    events: asyncio.Queue[Event] = field(default_factory=asyncio.Queue)
    is_late: bool = False

    def put(self, event: Event) -> None:
        if event in LAST or self.events.qsize() < MAX_WAITING:
            self.events.put_nowait(event)
        elif not self.is_late:
            self.is_late = True
            self.events.put_nowait(LATE)


@dataclass
class Hub:
    context: Context
    listeners: set[Listener] = field(default_factory=set)
    limits: list[dict] = field(default_factory=list)
    _reader: Reader = field(init=False)
    _before: Look | None = None
    _turn: asyncio.Lock = field(default_factory=asyncio.Lock)
    _loop: asyncio.Task | None = None
    _limits_job: asyncio.Task | None = None
    _limits_at: float = 0.0

    def __post_init__(self) -> None:
        self._reader = Reader(self.context)

    def _tell(self, events: list[Event]) -> None:
        for listener in self.listeners:
            for event in events:
                listener.put(event)

    async def look(self) -> Look:
        """Look once now and tell every page what differs."""
        async with self._turn:
            now = await asyncio.to_thread(self._reader.look)
            if self._before is not None and self.listeners:
                said = await asyncio.to_thread(self._reader.said, self._before, now)
                self._tell([*said, *changes(self._before, now)])
            self._before = now
            inside = {device["id"] for device in now.devices}
            for listener in self.listeners:
                if listener.device not in inside:
                    listener.put(OUT)
            return now

    async def state(self, device: str) -> dict:
        now = await self.look()
        self._refresh_limits()
        return {
            **now.as_json(),
            "limits": self.limits,
            "thisDevice": device,
            "away": not_here(),
            "page": page_version(self.context.settings),
        }

    async def join(self, device: str) -> tuple[Listener, dict]:
        state = await self.state(device)
        listener = Listener(device)
        self.listeners.add(listener)
        if self._loop is None or self._loop.done():
            self._loop = asyncio.create_task(self._keep_looking())
        return listener, state

    def leave(self, listener: Listener) -> None:
        self.listeners.discard(listener)

    async def _keep_looking(self) -> None:
        while self.listeners:
            await asyncio.sleep(LOOK_SECONDS)
            try:
                await self.look()
                self._refresh_limits()
            except Exception:
                log.exception("a look at the state failed")

    def _refresh_limits(self) -> None:
        is_due = not self._limits_at or (
            time.monotonic() - self._limits_at > LIMITS_SECONDS
        )
        if is_due and (self._limits_job is None or self._limits_job.done()):
            self._limits_at = time.monotonic()
            self._limits_job = asyncio.create_task(self._read_limits())

    async def _read_limits(self) -> None:
        try:
            found = await asyncio.to_thread(_limits, self.context)
        except (OSError, ValueError, KeyError):
            log.exception("the plan limits could not be read")
            return
        if found != self.limits:
            self.limits = found
            self._tell([("limits", found)])

    async def close(self) -> None:
        self._tell([LATE])
        for job in (self._loop, self._limits_job):
            if job is not None:
                job.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await job


HUB = web.AppKey("hub", Hub)


def attach(app: web.Application) -> None:
    app[HUB] = Hub(app[CONTEXT])

    async def close(closing: web.Application) -> None:
        await closing[HUB].close()

    app.on_shutdown.append(close)


def _line(event: Event) -> bytes:
    name, data = event
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"event: {name}\ndata: {text}\n\n".encode()


@routes.get("/api/state")
async def state(request: web.Request) -> web.Response:
    return web.json_response(await request.app[HUB].state(request[DEVICE].id))


@routes.get("/api/live")
async def live(request: web.Request) -> web.StreamResponse:
    hub = request.app[HUB]
    response = web.StreamResponse(
        headers={"Content-Type": "text/event-stream", "X-Accel-Buffering": "no"}
    )
    listener, first = await hub.join(request[DEVICE].id)
    try:
        await response.prepare(request)
        await response.write(_line(("state", first)))
        await _pass_on(listener, response)
    except ConnectionResetError:
        log.debug("a page went away")
    finally:
        hub.leave(listener)
    return response


async def _pass_on(listener: Listener, response: web.StreamResponse) -> None:
    while True:
        try:
            event = await asyncio.wait_for(listener.events.get(), BEAT_SECONDS)
        except TimeoutError:
            await response.write(b": still here\n\n")
            continue
        if event == OUT:
            await response.write(_line(OUT))
        if event in LAST:
            return
        await response.write(_line(event))
