import random
from itertools import combinations

import pytest

from hearsay.cast import CHARACTERS, CLOSENESS
from hearsay.rules.nights import (
    LAST_NIGHT,
    House,
    Person,
    chance_to_tell,
    first_teller,
    parent_of,
    plan_night,
    play,
    tell_sources,
    visited,
)

IDS = {c["name"].split()[0]: number for number, c in enumerate(CHARACTERS, start=1)}
JUNIPER = House(
    tuple(Person(n, c["gossip"], c["loyalty"], c["honesty"]) for n, c in enumerate(CHARACTERS, start=1)),
    {frozenset(IDS[name.split()[0]] for name in pair): value for pair, value in CLOSENESS.items()},
)


def random_house(rng: random.Random) -> House:
    people = tuple(Person(n, *(rng.randint(0, 10) for _ in range(3))) for n in range(1, rng.randint(4, 6) + 1))
    ids = [p.id for p in people]
    return House(people, {frozenset(pair): rng.randint(3, 9) for pair in combinations(ids, 2)})


def random_case(seed: int, house: House | None = None, sources: int | None = None):
    rng = random.Random(f"case {seed}")
    house = house or random_house(rng)
    who = rng.sample(house.ids, sources or rng.randint(2, 3))
    versions = dict(zip(who, rng.sample(range(4), len(who)), strict=True))
    return house, versions, *play(house, versions, seed)


def test_the_same_seed_gives_the_same_nights():
    for seed in range(300):
        assert random_case(seed) == random_case(seed)
    assert len({str(random_case(seed, JUNIPER)[3]) for seed in range(50)}) == 50


def test_one_night_can_be_planned_again_on_its_own():
    """A night that crashed runs again with only what is in the database, and must come out the same."""
    for seed in range(300):
        house, _, tellings, nights = random_case(seed)
        for number, visits in enumerate(nights, start=1):
            before = [t for t in tellings if t.night < number]
            assert plan_night(house, before, number, seed) == visits
            assert plan_night(house, tellings, number, seed) == visits, "later tellings must not matter"


def test_every_telling_is_possible():
    for seed in range(1000):
        _, versions, tellings, nights = random_case(seed)
        hearers = [t.hearer for t in tellings]
        assert len(hearers) == len(set(hearers)), "nobody is told twice, and no source is told again"
        for t in tellings:
            parent = parent_of(t, tellings)
            if t.teller is None:
                assert parent is None and t.night == 0 and t.version == versions[t.hearer] and not t.changed
                continue
            assert parent.hearer == t.teller and parent.night < t.night, (
                "told tonight, passed on tomorrow at the soonest"
            )
            assert t.changed == (t.version != parent.version)
            assert frozenset((t.teller, t.hearer)) in visited(nights)[t.night - 1], "only during a visit"


def test_visits_are_separate_pairs():
    for seed in range(1000):
        house, _, _, nights = random_case(seed)
        assert len(nights) == LAST_NIGHT
        for visits in nights:
            assert len(visits) == {4: 2, 5: 2, 6: 3}[len(house.people)]
            people = [who for v in visits for who in (v.guest, v.host)]
            assert len(people) == len(set(people)) and set(people) <= set(house.ids)


def test_no_dull_games():
    waits = 0
    for seed in range(3000):
        _, versions, tellings, nights = random_case(seed)
        knows, told = set(versions), False
        for number, visits in enumerate(nights, start=1):
            could = any((v.guest in knows) != (v.host in knows) for v in visits)
            tonight = [v.telling for v in visits if v.telling]
            if number >= 2 and could and not told:
                assert tonight, "from night 2 on, somebody tells as soon as somebody can"
            waits += number >= 2 and not could and not told
            told = told or bool(tonight)
            knows |= {t.hearer for t in tonight}
        assert first_teller(tellings) in versions, "every case has an answer, and it is always a source"
        nights_with_news = [t.night for t in tellings if t.teller is not None]
        assert nights_with_news.count(min(nights_with_news)) == 1, "and there is only one right answer"
    assert waits, "some of these games did have a night when nobody could tell"


def test_later_nights_can_have_more_than_one_telling():
    """The rule of one teller is only for the first night with news. After that, gossip spreads as it likes."""
    busy = 0
    for seed in range(500):
        _, _, _, nights = random_case(seed, JUNIPER, sources=2)
        told = [len([v for v in visits if v.telling]) for visits in nights]
        first = next(i for i, count in enumerate(told) if count)
        assert told[first] == 1
        busy += any(count > 1 for count in told[first + 1 :])
    assert busy > 25


def test_chance_to_tell_by_hand():
    bram, tansy, odile, arno = (IDS[n] for n in ("Bram", "Tansy", "Odile", "Arno"))
    assert chance_to_tell(JUNIPER, bram, tansy, is_source=True) == pytest.approx(1.6 * 0.8 * 0.8 * (1 - 3 / 12))
    assert chance_to_tell(JUNIPER, bram, tansy, is_source=False) == pytest.approx(1.6 * 0.8 * 0.8 * (1 - 3 / 24))
    assert chance_to_tell(JUNIPER, odile, arno, is_source=True) == pytest.approx(1.6 * 0.3 * 0.4 * (1 - 8 / 12))
    loud = House(tuple(Person(n, 10, 0, 5) for n in range(4)), {frozenset(p): 9 for p in combinations(range(4), 2)})
    assert chance_to_tell(loud, 0, 1, is_source=True) == 0.9, "never certain"


def test_close_friends_meet_more_often_and_the_guest_gives_nothing_away():
    met, tellers, as_guest = dict.fromkeys(JUNIPER.closeness, 0), 0, 0
    for seed in range(4000):
        _, _, _, nights = random_case(seed, JUNIPER)
        for visit in (v for night in nights for v in night):
            met[frozenset((visit.guest, visit.host))] += 1
            if visit.telling:
                tellers += 1
                as_guest += visit.telling.teller == visit.guest
    closest, farthest = frozenset((IDS["Bram"], IDS["Tansy"])), frozenset((IDS["June"], IDS["Arno"]))
    assert met[closest] > 2 * met[farthest]
    assert abs(as_guest / tellers - 0.5) < 0.03, "who is the guest has nothing to do with who told"


@pytest.mark.parametrize("sources", [{}, {1: 0}, {1: 0, 2: 1, 3: 2, 4: 3}, {1: 0, 99: 1}, {1: 0, 2: 7}])
def test_unfair_starts_are_refused(sources):
    with pytest.raises(ValueError):
        tell_sources(JUNIPER, sources)
