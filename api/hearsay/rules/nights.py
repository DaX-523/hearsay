"""Who visits whom, who tells, and what changes on the way. Pure code: no models and no database.

The random numbers for a night come from the seed and the number of the night, and from nothing else. So a night that
crashed and runs again gives the same result.
"""

import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import combinations

from hearsay.rules.versions import VERSIONS, pass_on

LAST_NIGHT = 5
NO_DULL_GAMES_FROM = 2


@dataclass(frozen=True)
class Person:
    id: int
    gossip: int
    loyalty: int
    honesty: int


@dataclass(frozen=True)
class Telling:
    night: int  # 0 is the day the user told the sources
    teller: int | None  # None is the user
    hearer: int
    version: int
    changed: bool = False


@dataclass(frozen=True)
class Visit:
    guest: int
    host: int
    telling: Telling | None = None


@dataclass(frozen=True)
class House:
    people: tuple[Person, ...]
    closeness: dict[frozenset[int], int]

    def __post_init__(self):
        if not 4 <= len(self.people) <= 6:
            raise ValueError("A building has 4 to 6 characters.")
        if missing := [pair for pair in combinations(self.ids, 2) if frozenset(pair) not in self.closeness]:
            raise ValueError(f"These pairs have no closeness: {missing}")

    @property
    def ids(self) -> list[int]:
        return sorted(person.id for person in self.people)

    def person(self, person_id: int) -> Person:
        return next(person for person in self.people if person.id == person_id)

    def weight(self, one: int, other: int) -> int:
        return self.closeness[frozenset((one, other))] ** 2


def tell_sources(house: House, versions: dict[int, int]) -> list[Telling]:
    """The user tells 2 or 3 people. With only one there is nothing to work out."""
    if not 2 <= len(versions) <= 3:
        raise ValueError("Tell 2 or 3 people.")
    if not set(versions) <= set(house.ids) or not set(versions.values()) <= set(VERSIONS):
        raise ValueError("That person or that version does not exist.")
    return [Telling(night=0, teller=None, hearer=who, version=version) for who, version in sorted(versions.items())]


def chance_to_tell(house: House, teller: int, hearer: int, is_source: bool) -> float:
    person = house.person(teller)
    direct = 12 if is_source else 24
    closeness = house.closeness[frozenset((teller, hearer))]
    return min(0.9, 1.6 * person.gossip / 10 * closeness / 10 * (1 - person.loyalty / direct))


def _pick_pairs(house: House, rng: random.Random, must_have: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Separate pairs, each one weighted by closeness squared. If `must_have` is given, the first pair is from it."""
    free = house.ids
    pairs: list[tuple[int, int]] = []
    for _ in range(3 if len(house.people) == 6 else 2):
        options = must_have if must_have and not pairs else list(combinations(free, 2))
        pair = rng.choices(options, [house.weight(*option) for option in options])[0]
        pairs.append(pair)
        free = [person for person in free if person not in pair]
    return pairs


def plan_night(house: House, before: Iterable[Telling], night: int, seed: int) -> list[Visit]:
    """All the visits of one night. `before` holds every telling so far, the user's own included."""
    if not 1 <= night <= LAST_NIGHT:
        raise ValueError("A case has 5 nights.")
    # Only what was known before tonight counts, so nobody passes on tonight what they heard tonight.
    known = {telling.hearer: telling for telling in before if telling.night < night}
    given = {telling.version for telling in known.values() if telling.teller is None}
    nobody_told_yet = all(telling.teller is None for telling in known.values())
    rng = random.Random(f"{seed}:{night}")

    must_have = []
    if nobody_told_yet and night == LAST_NIGHT:
        must_have = [pair for pair in combinations(house.ids, 2) if (pair[0] in known) != (pair[1] in known)]
    pairs = _pick_pairs(house, rng, must_have)

    chances: dict[tuple[int, int], float] = {}  # (teller, hearer): chance
    tells: set[tuple[int, int]] = set()
    for pair in pairs:
        for teller, hearer in (pair, pair[::-1]):
            if teller in known and hearer not in known:
                chance = chance_to_tell(house, teller, hearer, is_source=known[teller].teller is None)
                chances[teller, hearer] = chance
                if rng.random() < chance:
                    tells.add((teller, hearer))
    if not tells and chances and nobody_told_yet and night >= NO_DULL_GAMES_FROM:
        tells.add(max(chances, key=lambda way: (chances[way], way)))
    if len(tells) > 1 and nobody_told_yet:
        tells = {rng.choice(sorted(tells))}  # so "Who told first?" has one right answer in every case

    visits = []
    for pair in pairs:
        telling = None
        for teller, hearer in (pair, pair[::-1]):
            if (teller, hearer) in tells:
                heard = pass_on(known[teller].version, given, rng)
                telling = Telling(night, teller, hearer, heard, changed=heard != known[teller].version)
        # Who is the guest is drawn last and on its own, so it has nothing to do with who told.
        guest, host = pair if rng.random() < 0.5 else pair[::-1]
        visits.append(Visit(guest, host, telling))
    return visits


def parent_of(telling: Telling, tellings: Iterable[Telling]) -> Telling | None:
    """How the teller came to know. Each person is told once, so there is only one answer."""
    if telling.teller is None:
        return None
    return next(other for other in tellings if other.hearer == telling.teller and other.night < telling.night)


def first_teller(tellings: Iterable[Telling]) -> int | None:
    """The one right answer to "Who told first?", or None while nobody has told anyone."""
    passed_on = [telling for telling in tellings if telling.teller is not None]
    first = min(passed_on, key=lambda telling: telling.night, default=None)
    return first.teller if first else None


def play(house: House, versions: dict[int, int], seed: int) -> tuple[list[Telling], list[list[Visit]]]:
    """A whole case at once, for tests and for the balance table."""
    tellings: list[Telling] = tell_sources(house, versions)
    nights: list[list[Visit]] = []
    for night in range(1, LAST_NIGHT + 1):
        nights.append(plan_night(house, tellings, night, seed))
        tellings += [visit.telling for visit in nights[-1] if visit.telling]
    return tellings, nights


def visited(nights: Sequence[Sequence[Visit]]) -> list[list[frozenset[int]]]:
    """Who met whom, for the reveal. The user must not see it before: it would solve every case."""
    return [[frozenset((visit.guest, visit.host)) for visit in night] for night in nights]
