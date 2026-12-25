"""The scenes, and a fresh building for each one. Everything here is set up by code, so that only the words are left to
the models."""

import tomllib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select

from hearsay import events
from hearsay.db.session import Session
from hearsay.db.tables import Building, Case, CaseTelling, Character, Hint, Message, Room, RoomMember
from hearsay.rules.policy import Decision, Policy
from hearsay.rules.versions import Secret
from hearsay.secrecy import fixed_line
from hearsay.world import create_user, delete_everything

SCENES = Path(__file__).parent / "scenes"


def load(name: str) -> dict:
    return tomllib.loads((SCENES / f"{name}.toml").read_text())


SECRETS = {
    name: Secret(s["sentence"], tuple(s["values"]), tuple(s["key_nouns"]))
    for name, s in {**load("secrets"), **load("secrets_2")}.items()
}


@dataclass(frozen=True)
class World:
    """One visitor's building, with a case in it if there is a secret."""

    user_id: object
    building_id: int
    ids: dict[str, int]  # "June Pell" -> id
    rooms: dict[str, int]  # private rooms by name, and "courtyard"
    cast: dict[str, Character] = field(repr=False)

    async def say(self, room: str, text: str, who: str | None = None, present: list[str] | None = None) -> int:
        """Puts one line in a chat. Without `who` it is the user's."""
        async with Session.begin() as db:
            message = Message(
                room_id=self.rooms[room],
                sender="character" if who else "user",
                character_id=self.ids[who] if who else None,
                text=text,
                present=[self.ids[name] for name in (present or [room])],
            )
            db.add(message)
            await db.flush()
            return message.id


Told = tuple[int, str | None, str, int]  # night, who told (None is the user), who heard, version


@asynccontextmanager
async def world(secret: Secret | None = None, tellings: list[Told] = (), night: int = 2) -> AsyncIterator[World]:
    async with Session.begin() as db:
        user = await create_user(db)
        house = await db.scalar(select(Building).where(Building.user_id == user.id))
        cast = {c.name: c for c in await db.scalars(select(Character).where(Character.building_id == house.id))}
        rooms = {
            name: await db.scalar(
                select(RoomMember.room_id).join(Room).where(RoomMember.character_id == c.id, Room.kind == "private")
            )
            for name, c in cast.items()
        }
        rooms["courtyard"] = await db.scalar(
            select(Room.id).where(Room.building_id == house.id, Room.kind == "courtyard")
        )
        if secret:
            case = Case(
                building_id=house.id,
                sentence=secret.sentence,
                values=list(secret.values),
                key_nouns=list(secret.key_nouns),
                seed=1,
                night=night,
                state="day",
            )
            db.add(case)
            await db.flush()
            rows: dict[str, CaseTelling] = {}
            for when, teller, hearer, version in tellings:
                parent = rows[teller] if teller else None
                rows[hearer] = CaseTelling(
                    case_id=case.id,
                    night=when,
                    teller_id=cast[teller].id if teller else None,
                    hearer_id=cast[hearer].id,
                    version=version,
                    parent_id=parent.id if parent else None,
                    changed=bool(parent) and parent.version != version,
                )
                db.add(rows[hearer])
                await db.flush()
    made = World(user.id, house.id, {name: c.id for name, c in cast.items()}, rooms, cast)
    await events.open_stream(user.id)
    try:
        yield made
    finally:
        await delete_everything(user.id)


async def has_hinted(here: World, who: str, secret: Secret, version: int) -> None:
    """This hearer gave their hint in an earlier chat, in the plainest words the app has for it."""
    await here.say(who, "Good morning.")
    message_id = await here.say(who, fixed_line(Decision(Policy.HINT, version), secret, ""), who=who)
    async with Session.begin() as db:
        case_id = await db.scalar(select(Case.id).where(Case.building_id == here.building_id))
        db.add(Hint(case_id=case_id, character_id=here.ids[who], message_id=message_id))
