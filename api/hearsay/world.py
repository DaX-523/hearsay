"""Making a user's building, and removing everything about a user."""

import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from hearsay import events
from hearsay.cast import BUILDING, CHARACTERS, CLOSENESS, WORLD_NOTES
from hearsay.db.session import Session
from hearsay.db.tables import Building, Case, Character, Closeness, Room, RoomMember, User, WorldNote
from hearsay.graphs.night import forget_threads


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
    for kind, members in [("courtyard", list(cast.values())), *(("private", [one]) for one in cast.values())]:
        room = Room(building_id=building.id, kind=kind)
        db.add(room)
        await db.flush()
        db.add_all(RoomMember(room_id=room.id, character_id=character.id) for character in members)
    return user


async def delete_everything(user_id: uuid.UUID) -> None:
    """Our tables hang off `users` with ON DELETE CASCADE, so one delete removes all of the rows. LangGraph's do not."""
    async with Session.begin() as db:
        cases = list(await db.scalars(select(Case.id).join(Building).where(Building.user_id == user_id)))
        await db.execute(delete(User).where(User.id == user_id))
    await forget_threads(cases)
    await events.delete_user_keys(user_id)
