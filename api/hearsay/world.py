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
        db.add(friends(cast[one].id, cast[two].id, value))
    db.add(Room(building_id=building.id, kind="courtyard"))
    await db.flush()
    for character in cast.values():
        await give_rooms(db, character)
    return user


def friends(one: int, two: int, value: int) -> Closeness:
    return Closeness(a_id=min(one, two), b_id=max(one, two), value=value)


async def give_rooms(db: AsyncSession, character: Character) -> None:
    """A room to talk to the user in private, and a place in the courtyard."""
    private = Room(building_id=character.building_id, kind="private")
    db.add(private)
    await db.flush()
    courtyard = await db.scalar(
        select(Room.id).where(Room.building_id == character.building_id, Room.kind == "courtyard")
    )
    db.add_all(RoomMember(room_id=room, character_id=character.id) for room in (private.id, courtyard))


async def delete_everything(user_id: uuid.UUID) -> None:
    """Our tables hang off `users` with ON DELETE CASCADE, so one delete removes all of the rows. LangGraph's do not."""
    async with Session.begin() as db:
        cases = list(await db.scalars(select(Case.id).join(Building).where(Building.user_id == user_id)))
        await db.execute(delete(User).where(User.id == user_id))
    await forget_threads(cases)
    await events.delete_user_keys(user_id)
