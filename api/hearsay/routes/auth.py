"""Who is asking. A signed cookie holds the user id, and every lookup starts from that user's building."""

import hashlib
import hmac
import logging
import secrets
import uuid
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.requests import HTTPConnection
from sqlalchemy import select

from hearsay.config import settings
from hearsay.db.session import Session
from hearsay.db.tables import Building, Character, Memory, Room, RoomMember, User

COOKIE = "hearsay_session"

if settings.session_secret:
    _secret = settings.session_secret.encode()
else:
    logging.getLogger("hearsay").warning("SESSION_SECRET is empty. Visitors lose their building at every restart.")
    _secret = secrets.token_bytes(32)


def sign(user_id: uuid.UUID) -> str:
    return f"{user_id}.{hmac.new(_secret, str(user_id).encode(), hashlib.sha256).hexdigest()}"


def read_cookie(value: str) -> uuid.UUID | None:
    user_id, _, mark = value.partition(".")
    try:
        parsed = uuid.UUID(user_id)
    except ValueError:
        return None
    good = sign(parsed).partition(".")[2]
    return parsed if hmac.compare_digest(good.encode(), mark.encode()) else None


async def find_user(connection: HTTPConnection) -> User | None:
    user_id = read_cookie(connection.cookies.get(COOKIE, ""))
    if user_id is None:
        return None
    async with Session() as db:
        return await db.get(User, user_id)


async def current_user(connection: HTTPConnection) -> User:
    user = await find_user(connection)
    if user is None:
        raise HTTPException(401, "Please start on the first screen.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


async def own_character(character_id: int, user: CurrentUser) -> Character:
    async with Session() as db:
        character = await db.scalar(
            select(Character).join(Building).where(Character.id == character_id, Building.user_id == user.id)
        )
    if character is None:
        raise HTTPException(404, "There is nobody here by that name.")
    return character


OwnCharacter = Annotated[Character, Depends(own_character)]


async def own_memory(memory_id: int, user: CurrentUser) -> Memory:
    async with Session() as db:
        memory = await db.scalar(
            select(Memory).join(Character).join(Building).where(Memory.id == memory_id, Building.user_id == user.id)
        )
    if memory is None:
        raise HTTPException(404, "That memory is already gone.")
    return memory


OwnMemory = Annotated[Memory, Depends(own_memory)]


async def place_in(kind: str, character_id: int) -> RoomMember:
    async with Session() as db:
        return await db.scalar(
            select(RoomMember).join(Room).where(RoomMember.character_id == character_id, Room.kind == kind)
        )


async def private_room(character_id: int) -> RoomMember:
    """This character's own place in the room that they share with the user alone."""
    return await place_in("private", character_id)
