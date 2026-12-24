"""Private chat."""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints
from sqlalchemy import delete, select, update

from hearsay import events, jobs, models, safety
from hearsay.db.session import Session
from hearsay.db.tables import ForgottenMessage, Message, User
from hearsay.graphs.turn import turn
from hearsay.routes.auth import CurrentUser, OwnCharacter, private_room
from hearsay.view import visible_to

router = APIRouter(prefix="/api/characters/{character_id}")


class Say(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


def shown(message: Message, forgotten: bool = False) -> dict:
    return {
        "id": message.id,
        "sender": message.sender,
        "text": message.text,
        "created": message.created.isoformat(),
        "forgotten": forgotten,
    }


@router.get("/messages")
async def messages(character: OwnCharacter) -> list[dict]:
    room = await private_room(character.id)
    async with Session() as db:
        rows = (
            await db.execute(
                select(Message, ForgottenMessage.message_id.is_not(None))
                .outerjoin(
                    ForgottenMessage,
                    (ForgottenMessage.message_id == Message.id) & (ForgottenMessage.character_id == character.id),
                )
                .where(Message.room_id == room.room_id)
                .order_by(Message.id.desc())
                .limit(200)
            )
        ).all()
    return [shown(message, forgotten) for message, forgotten in reversed(rows)]


async def _add(room_id: int, character_id: int, sender: str, text: str, app_only: bool = False) -> Message:
    async with Session.begin() as db:
        message = Message(room_id=room_id, sender=sender, text=text, present=[character_id], app_only=app_only)
        db.add(message)
        await db.flush()
        await db.refresh(message)
        return message


async def _answer_as_app(
    user: User, room_id: int, character_id: int, text: str, reply: str, reading: safety.Reading
) -> list[dict]:
    """Stop the character. Neither message ever reaches a prompt, a memory or a summary."""
    if reading.under_18 and not reading.distress:  # someone in distress gets help first, not a closed door
        async with Session.begin() as db:
            await db.execute(update(User).where(User.id == user.id).values(closed_reason="under_18"))
    return [
        shown(await _add(room_id, character_id, "user", text, app_only=True)),
        shown(await _add(room_id, character_id, "app", reply, app_only=True)),
    ]


async def _reply(user_id: uuid.UUID, room_id: int, character_id: int, reading: safety.Reading) -> Message | None:
    message_id = None
    async for mode, chunk in turn.astream(
        {"room_id": room_id, "character_id": character_id, "reading": reading}, stream_mode=["custom", "updates"]
    ):
        if mode == "custom":
            await events.publish(user_id, "sentence", character_id=character_id, text=chunk)
        elif "save" in chunk:
            message_id = chunk["save"]["message_id"]
    async with Session() as db:
        return await db.get(Message, message_id) if message_id else None


@router.post("/messages")
async def say(body: Say, character: OwnCharacter, user: CurrentUser) -> list[dict]:
    if user.closed_reason:
        raise HTTPException(403, "This chat has ended.")
    room = await private_room(character.id)
    await events.open_stream(user.id)
    if not await events.lock_room(user.id, room.room_id):
        raise HTTPException(409, f"{character.name} is still answering.")
    try:
        async with Session() as db:
            before = await db.scalar(
                select(Message.text)
                .where(Message.room_id == room.room_id, visible_to(character.id))
                .order_by(Message.id.desc())
                .limit(1)
            )
        reading = await safety.read_message(body.text, before or "")
        if reply := safety.app_reply(reading):
            return await _answer_as_app(user, room.room_id, character.id, body.text, reply, reading)

        await events.publish(user.id, "typing", character_id=character.id)
        asked = await _add(room.room_id, character.id, "user", body.text)
        try:
            answered = await _reply(user.id, room.room_id, character.id, reading)
        except Exception:
            # No reply, so the message was never heard. The page keeps the text so the user can send it again.
            async with Session.begin() as db:
                await db.execute(delete(Message).where(Message.id == asked.id))
            raise
        await events.publish(
            user.id, "message_done", character_id=character.id, message_id=answered.id if answered else None
        )
    except models.ModelsUnavailable as error:
        raise HTTPException(503, str(error)) from error
    finally:
        await events.unlock_room(user.id, room.room_id)
    if await jobs.new_message_count(room.room_id, character.id) >= jobs.MANY_MESSAGES:
        await jobs.save_memories.kiq(room.room_id, character.id, False)
    return [shown(asked)] + ([shown(answered)] if answered else [])


@router.post("/leave", status_code=202)
async def leave(character: OwnCharacter, user: CurrentUser) -> dict:
    """The user says goodbye, so there is no need to wait for 10 quiet minutes."""
    room = await private_room(character.id)
    await events.open_stream(user.id)
    await jobs.save_memories.kiq(room.room_id, character.id, True)
    return {"ok": True}
