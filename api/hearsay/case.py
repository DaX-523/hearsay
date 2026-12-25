"""The running case, read from the database in the form that `rules/` needs."""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hearsay.db.tables import Case, CaseTelling, Character, Closeness, Hint
from hearsay.rules.nights import House, Person, Telling
from hearsay.rules.versions import Secret


@dataclass(frozen=True)
class CaseNow:
    id: int
    secret: Secret
    night: int
    state: str
    tellings: tuple[Telling, ...]  # only up to `night`. A night that is still being written has not happened yet
    hinted: frozenset[int]
    started: datetime

    @property
    def knows(self) -> set[int]:
        return {telling.hearer for telling in self.tellings}

    @property
    def sources(self) -> dict[int, int]:
        return {telling.hearer: telling.version for telling in self.tellings if telling.teller is None}

    @property
    def has_news(self) -> set[int]:
        """Hearers who have not hinted yet. Their windows are lit."""
        return {telling.hearer for telling in self.tellings if telling.teller is not None} - self.hinted


def secret_of(case: Case) -> Secret:
    return Secret(case.sentence, tuple(case.values), tuple(case.key_nouns))


async def tellings_of(db: AsyncSession, case_id: int, up_to: int) -> list[Telling]:
    rows = await db.scalars(
        select(CaseTelling).where(CaseTelling.case_id == case_id, CaseTelling.night <= up_to).order_by(CaseTelling.id)
    )
    return [Telling(row.night, row.teller_id, row.hearer_id, row.version, row.changed) for row in rows]


async def load(db: AsyncSession, case: Case) -> CaseNow:
    return CaseNow(
        id=case.id,
        secret=secret_of(case),
        night=case.night,
        state=case.state,
        tellings=tuple(await tellings_of(db, case.id, case.night)),
        hinted=frozenset(await db.scalars(select(Hint.character_id).where(Hint.case_id == case.id))),
        started=case.created,
    )


def running(building_id: int):
    return select(Case).where(Case.building_id == building_id, Case.state != "closed")


async def running_case(db: AsyncSession, building_id: int) -> CaseNow | None:
    case = await db.scalar(running(building_id))
    return await load(db, case) if case else None


def person(character: Character) -> Person:
    return Person(character.id, character.gossip, character.loyalty, character.honesty)


async def house_of(db: AsyncSession, building_id: int) -> House:
    cast = (await db.scalars(select(Character).where(Character.building_id == building_id))).all()
    pairs = await db.scalars(select(Closeness).where(Closeness.a_id.in_([c.id for c in cast])))
    return House(tuple(person(c) for c in cast), {frozenset((p.a_id, p.b_id)): p.value for p in pairs})
