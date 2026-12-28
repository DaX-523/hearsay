"""Live updates over a WebSocket. The client sends the number of the last event it saw."""

import asyncio
import re
import uuid
from collections import Counter

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from hearsay import events, limits
from hearsay.config import settings
from hearsay.routes.auth import find_user

router = APIRouter()
_NUMBER = re.compile(r"\d{1,20}-\d{1,20}")
# Each open line holds a connection to Redis. Every tab of the page has one.
MOST_TABS, MOST_LINES = 5, 200
_open: Counter[uuid.UUID] = Counter()


@router.websocket("/api/live")
async def live(socket: WebSocket, since: str = "$") -> None:
    try:
        await limits.take("request", socket)
    except HTTPException:
        await socket.close(code=1008)
        return
    user = await find_user(socket)
    if user is None or socket.headers.get("origin") not in settings.web_origins:
        await socket.close(code=1008)
        return
    if _open[user.id] >= MOST_TABS or _open.total() >= MOST_LINES:
        await socket.close(code=1008)
        return
    _open[user.id] += 1
    try:
        await _follow(socket, user.id, since)
    finally:
        _open[user.id] -= 1
        if not _open[user.id]:
            del _open[user.id]


async def _follow(socket: WebSocket, user_id: uuid.UUID, since: str) -> None:
    await socket.accept()
    await events.open_stream(user_id)

    async def send() -> None:
        async for event in events.follow(user_id, since if _NUMBER.fullmatch(since) else "$"):
            if await find_user(socket) is None:  # deleted while connected
                await socket.close(code=1008)
                return
            if event is not None:
                await socket.send_json(event)

    async def wait_for_close() -> None:
        message = await socket.receive()
        if message["type"] != "websocket.disconnect":  # our page never says anything here
            await socket.close(code=1008)

    tasks = [asyncio.create_task(send()), asyncio.create_task(wait_for_close())]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        for task in tasks:
            task.cancel()
