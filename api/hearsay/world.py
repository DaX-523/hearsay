"""Making a user's building, and removing everything about a user."""

import uuid

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from hearsay import events
from hearsay.cast import BUILDING, CHARACTERS, CLOSENESS, WORLD_NOTES
from hearsay.db.session import Session
from hearsay.db.tables import Building, Character, Closeness, Room, RoomMember, User, WorldNote


async def create_user(db: AsyncSession) -> User:
    user = User(id=uuid.uuid4(), age_confirmed=True)
    db.add(user)
    await db.flush()
    building = Building(user_id=user.id, name=BUILDING)
    db.add(building)
    await db.flush()
    db.add_all(WorldNote(building_id=building.id, text=text, triggers=triggers) for text, triggers in WORLD_NOTES)
    cast = {data["name"]: Character(building_id=building.id, **data) for data in CHARACTERS}
    db.add_all(cast.values())
    await db.flush()
    for (one, two), value in CLOSENESS.items():
        a, b = sorted((cast[one].id, cast[two].id))
        db.add(Closeness(a_id=a, b_id=b, value=value))
    for character in cast.values():
        room = Room(building_id=building.id, kind="private")
        db.add(room)
        await db.flush()
        db.add(RoomMember(room_id=room.id, character_id=character.id))
    return user


async def delete_everything(user_id: uuid.UUID) -> None:
    """Every table hangs off `users` with ON DELETE CASCADE, so one delete removes all of the rows."""
    async with Session.begin() as db:
        await db.execute(delete(User).where(User.id == user_id))
    await events.delete_user_keys(user_id)
