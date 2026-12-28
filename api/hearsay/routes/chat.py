"""Private chats and the courtyard."""

from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select

from hearsay import events, jobs
from hearsay.db.session import Session
from hearsay.db.tables import Building, Character, ForgottenMessage, Message, Room, RoomMember
from hearsay.limits import limited
from hearsay.routes.auth import CurrentUser, OwnCharacter, private_room
from hearsay.routes.talk import Place, shown, talk
from hearsay.rules.courtyard import MOST_PEOPLE
from hearsay.rules.policy import STRAIGHT_QUESTION

router = APIRouter(prefix="/api")
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class Say(BaseModel):
    text: Text


class SayToAll(Say):
    present: Annotated[list[int], Field(min_length=2, max_length=MOST_PEOPLE)]


class Tell(BaseModel):
    version: Annotated[int, Field(ge=0, le=3)]


async def flat_of(character: Character) -> Place:
    room = await private_room(character.id)
    return Place(room.room_id, character.building_id, "private", [character])


async def courtyard_of(user: CurrentUser) -> Room:
    async with Session() as db:
        return await db.scalar(select(Room).join(Building).where(Building.user_id == user.id, Room.kind == "courtyard"))


@router.get("/characters/{character_id}/messages")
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


@router.post("/characters/{character_id}/messages", dependencies=[limited("line")])
async def say(body: Say, character: OwnCharacter, user: CurrentUser) -> list[dict]:
    return await talk(user, await flat_of(character), body.text)


@router.post("/characters/{character_id}/tell", dependencies=[limited("line")])
async def tell(body: Tell, character: OwnCharacter, user: CurrentUser) -> list[dict]:
    """Tell this person the secret, in one of its 4 versions."""
    return await talk(user, await flat_of(character), tell_version=body.version)


@router.post("/characters/{character_id}/straight-question", dependencies=[limited("line")])
async def ask_straight(character: OwnCharacter, user: CurrentUser) -> list[dict]:
    """The button "Ask if they told anyone". Once in a case."""
    return await talk(user, await flat_of(character), STRAIGHT_QUESTION, straight_question=True)


@router.post("/characters/{character_id}/leave", status_code=202)
async def leave(character: OwnCharacter, user: CurrentUser) -> dict:
    """The user says goodbye, so there is no need to wait for 10 quiet minutes."""
    room = await private_room(character.id)
    await events.open_stream(user.id)
    await jobs.save_memories.kiq(room.room_id, character.id, True)
    return {"ok": True}


@router.get("/courtyard/messages")
async def courtyard_messages(user: CurrentUser) -> list[dict]:
    room = await courtyard_of(user)
    async with Session() as db:
        rows = await db.scalars(
            select(Message).where(Message.room_id == room.id).order_by(Message.id.desc()).limit(200)
        )
        return [shown(message) for message in reversed(rows.all())]


@router.post("/courtyard/messages", dependencies=[limited("courtyard")])
async def say_to_all(body: SayToAll, user: CurrentUser) -> list[dict]:
    room = await courtyard_of(user)
    async with Session() as db:
        present = (
            await db.scalars(
                select(Character)
                .where(Character.id.in_(body.present), Character.building_id == room.building_id)
                .order_by(Character.id)
            )
        ).all()
    if len(present) != len(set(body.present)) or len(present) < 2:
        raise HTTPException(404, "There is nobody here by that name.")
    return await talk(user, Place(room.id, room.building_id, "courtyard", present), body.text)


@router.post("/courtyard/leave", status_code=202)
async def leave_courtyard(user: CurrentUser) -> dict:
    room = await courtyard_of(user)
    await events.open_stream(user.id)
    async with Session() as db:
        members = (await db.scalars(select(RoomMember.character_id).where(RoomMember.room_id == room.id))).all()
    for character_id in members:
        await jobs.save_memories.kiq(room.id, character_id, True)
    return {"ok": True}
