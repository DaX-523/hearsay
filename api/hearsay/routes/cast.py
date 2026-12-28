"""Who lives in the building, and the notes about the place. Nothing here changes while a case is running."""

import re
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import AfterValidator, BaseModel, Field, StringConstraints
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from hearsay import events, models, safety
from hearsay.case import running
from hearsay.cast import BUILDING, CURTAINS, FEWEST, FLATS, MOST
from hearsay.db.session import Session
from hearsay.db.tables import Building, Case, Character, Closeness, Room, RoomMember, User, WorldNote
from hearsay.graphs.night import forget_threads
from hearsay.graphs.turn import without_name
from hearsay.limits import limited
from hearsay.routes.auth import CurrentUser, OwnCharacter
from hearsay.view import Line, View, prompt
from hearsay.world import friends, give_rooms

router = APIRouter(prefix="/api/cast")
MOST_NOTES = 20
HELLO = "Good morning. I just moved into 2B. What should I know about this place?"
STYLE = "Just as in the lines you have said before."
SAFE_LINE = "I would rather talk about something else. How was your day?"


def _a_name(name: str) -> str:
    if not re.fullmatch(r"[^\W\d_][^\W\d_'\u2019.-]*( [^\W\d_][^\W\d_'\u2019.-]*){0,2}", name):
        raise ValueError("Use one to three words, with letters only.")
    if name.split()[0].lower() in ("you", "hearsay"):
        raise ValueError("Please pick another name.")
    return name


def _text(longest: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=longest)]


Trait = Annotated[int, Field(ge=0, le=10)]


class Neighbour(BaseModel):
    name: Annotated[_text(30), AfterValidator(_a_name)]
    about: _text(160)
    samples: Annotated[list[_text(160)], Field(min_length=3, max_length=3)]
    gossip: Trait
    loyalty: Trait
    honesty: Trait
    curtain: Literal[CURTAINS]
    closeness: dict[int, Annotated[int, Field(ge=3, le=9)]]  # every other character, by id


class Note(BaseModel):
    text: _text(200)
    triggers: Annotated[list[_text(30)], Field(min_length=1, max_length=8)]


async def _safe(text: str) -> None:
    try:
        reason = await safety.why_not(text)
    except models.ModelsUnavailable as error:
        raise HTTPException(503, str(error)) from error
    if reason:
        raise HTTPException(422, reason)


def _written(body: Neighbour) -> str:
    return "\n".join([f"{body.name}. {body.about}", *body.samples])


async def _open_house(db: AsyncSession, user: User) -> Building:
    """The lock on the building keeps a case from starting while the cast changes."""
    if user.closed_reason:
        raise HTTPException(403, "This chat has ended.")
    house = await db.scalar(select(Building).where(Building.user_id == user.id).with_for_update())
    if await db.scalar(running(house.id)):
        raise HTTPException(409, "You can change this when the case is over.")
    if await events.anyone_busy(user.id):
        raise HTTPException(409, "Someone is still answering you.")
    return house


async def _others(db: AsyncSession, house: Building, but: int | None = None) -> list[Character]:
    return list(
        await db.scalars(
            select(Character)
            .where(Character.building_id == house.id, Character.id != (but or 0))
            .order_by(Character.flat)
        )
    )


def _check_against(others: list[Character], body: Neighbour) -> None:
    first = body.name.split()[0].lower()
    if any(first == other.name.split()[0].lower() for other in others):
        raise HTTPException(422, f"Someone called {body.name.split()[0]} lives here already. Pick another first name.")
    if any(body.curtain == other.curtain for other in others):
        raise HTTPException(422, "Someone has that curtain already. Pick another.")
    if set(body.closeness) != {other.id for other in others}:
        raise HTTPException(422, "Say how close they are to everyone who lives here.")


async def _cast(user: User) -> dict:
    async with Session() as db:
        house = await db.scalar(select(Building).where(Building.user_id == user.id))
        people = await _others(db, house)
        close = (await db.scalars(select(Closeness).where(Closeness.a_id.in_([p.id for p in people])))).all()
        notes = await db.scalars(select(WorldNote).where(WorldNote.building_id == house.id).order_by(WorldNote.id))
        return {
            "locked": bool(await db.scalar(running(house.id))),
            "fewest": FEWEST,
            "most": MOST,
            "characters": [
                {
                    "id": p.id,
                    "name": p.name,
                    "flat": p.flat,
                    "curtain": p.curtain,
                    "about": p.about,
                    "samples": p.samples,
                    "gossip": p.gossip,
                    "loyalty": p.loyalty,
                    "honesty": p.honesty,
                    "closeness": {
                        c.b_id if c.a_id == p.id else c.a_id: c.value for c in close if p.id in (c.a_id, c.b_id)
                    },
                }
                for p in people
            ],
            "notes": [{"id": n.id, "text": n.text, "triggers": n.triggers} for n in notes],
        }


@router.get("")
async def cast(user: CurrentUser) -> dict:
    return await _cast(user)


@router.post("/sample", dependencies=[limited("cast")])
async def sample(body: Neighbour, user: CurrentUser) -> dict:
    """How they would answer, before they are saved."""
    if user.closed_reason:
        raise HTTPException(403, "This chat has ended.")
    await _safe(_written(body))
    view = View(
        name=body.name,
        flat=FLATS[-1],
        about=body.about,
        style=STYLE,
        samples=body.samples,
        safe_line=SAFE_LINE,
        building=BUILDING,
        neighbours=[],
        summary="",
        lines=[Line(0, True, HELLO)],
        epoch=0,
    )
    problem = None
    try:
        for _ in range(3):
            line = without_name(await models.write(prompt(view, safety.Reading(), problem)), body.name)
            problem = await safety.problem_with(line, safety.Reading())
            if problem is None:
                return {"asked": HELLO, "reply": line}
    except models.ModelsUnavailable as error:
        raise HTTPException(503, str(error)) from error
    raise HTTPException(422, "Three tries in a row broke the rules of the house. Please change the sample lines.")


@router.post("/characters", status_code=201, dependencies=[limited("cast")])
async def move_in(body: Neighbour, user: CurrentUser) -> dict:
    await _safe(_written(body))
    async with Session.begin() as db:
        house = await _open_house(db, user)
        others = await _others(db, house)
        if len(others) >= MOST:
            raise HTTPException(409, f"The building is full. {MOST} neighbours is the most.")
        _check_against(others, body)
        flat = next(flat for flat in FLATS if flat not in {other.flat for other in others})
        new = Character(
            building_id=house.id, flat=flat, style=STYLE, safe_line=SAFE_LINE, **body.model_dump(exclude={"closeness"})
        )
        db.add(new)
        await db.flush()
        await give_rooms(db, new)
        db.add_all(friends(new.id, other, value) for other, value in body.closeness.items())
    return await _cast(user)


@router.put("/characters/{character_id}", dependencies=[limited("cast")])
async def change(body: Neighbour, character: OwnCharacter, user: CurrentUser) -> dict:
    await _safe(_written(body))
    async with Session.begin() as db:
        house = await _open_house(db, user)
        _check_against(await _others(db, house, but=character.id), body)
        now = await db.get_one(Character, character.id)
        if body.samples != now.samples:
            now.style = STYLE  # the old notes on how they talk no longer fit
        for name, value in body.model_dump(exclude={"closeness"}).items():
            setattr(now, name, value)
        for other, value in body.closeness.items():
            (await db.get_one(Closeness, (min(now.id, other), max(now.id, other)))).value = value
    return await _cast(user)


@router.delete("/characters/{character_id}")
async def move_out(character: OwnCharacter, user: CurrentUser) -> dict:
    """Everything about them goes: chats, memories, and old cases, because they were part of those."""
    async with Session.begin() as db:
        house = await _open_house(db, user)
        if len(await _others(db, house)) <= FEWEST:
            raise HTTPException(409, f"{FEWEST} neighbours is the fewest. Add someone first.")
        cases = list(await db.scalars(select(Case.id).where(Case.building_id == house.id)))
        await db.execute(delete(Case).where(Case.building_id == house.id))
        private = (
            select(RoomMember.room_id).join(Room).where(RoomMember.character_id == character.id, Room.kind == "private")
        )
        await db.execute(delete(Room).where(Room.id.in_(private)))
        await db.execute(delete(Character).where(Character.id == character.id))
    await forget_threads(cases)
    return await _cast(user)


@router.post("/notes", status_code=201, dependencies=[limited("cast")])
async def add_note(body: Note, user: CurrentUser) -> dict:
    await _safe(body.text)
    async with Session.begin() as db:
        house = await _open_house(db, user)
        have = await db.scalars(select(WorldNote.id).where(WorldNote.building_id == house.id))
        if len(have.all()) >= MOST_NOTES:
            raise HTTPException(409, f"{MOST_NOTES} notes is the most. Remove one first.")
        db.add(WorldNote(building_id=house.id, **body.model_dump()))
    return await _cast(user)


async def _own_note(db: AsyncSession, house: Building, note_id: int) -> WorldNote:
    note = await db.scalar(select(WorldNote).where(WorldNote.id == note_id, WorldNote.building_id == house.id))
    if note is None:
        raise HTTPException(404, "That note is already gone.")
    return note


@router.put("/notes/{note_id}", dependencies=[limited("cast")])
async def change_note(note_id: int, body: Note, user: CurrentUser) -> dict:
    await _safe(body.text)
    async with Session.begin() as db:
        note = await _own_note(db, await _open_house(db, user), note_id)
        note.text, note.triggers = body.text, body.triggers
    return await _cast(user)


@router.delete("/notes/{note_id}")
async def remove_note(note_id: int, user: CurrentUser) -> dict:
    async with Session.begin() as db:
        await db.delete(await _own_note(db, await _open_house(db, user), note_id))
    return await _cast(user)
