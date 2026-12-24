"""Live updates over a WebSocket. The client sends the number of the last event it saw."""

import asyncio
import re

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from hearsay import events
from hearsay.config import settings
from hearsay.routes.auth import find_user

router = APIRouter()
_NUMBER = re.compile(r"\d{1,20}-\d{1,20}")


@router.websocket("/api/live")
async def live(socket: WebSocket, since: str = "$") -> None:
    user = await find_user(socket)
    if user is None or socket.headers.get("origin") not in settings.web_origins:
        await socket.close(code=1008)
        return
    await socket.accept()
    await events.open_stream(user.id)

    async def send() -> None:
        async for event in events.follow(user.id, since if _NUMBER.fullmatch(since) else "$"):
            if await find_user(socket) is None:  # deleted while connected
                await socket.close(code=1008)
                return
            if event is not None:
                await socket.send_json(event)

    async def wait_for_close() -> None:
        while True:
            await socket.receive_text()  # nothing a client sends here is used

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
