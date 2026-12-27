"""The best possible player, for the balance table.

They know every trait and every closeness, and they talk to everyone each morning. A hearer hints in the first chat
after hearing it, so this player knows who heard what on which night. The one thing they cannot see is who told. For
that they add up every pair of visits that could explain the first night with news.

Later nights cannot help. Who knows what is in the open by then, and each night's visits are drawn afresh, so they say
nothing about the first night.
"""

from collections import defaultdict
from collections.abc import Collection, Iterator
from itertools import combinations, product

from hearsay.rules.nights import LAST_NIGHT, NO_DULL_GAMES_FROM, House, chance_to_tell
from hearsay.rules.versions import CHANGE_CHANCE, can_become

Odds = dict[int, float]  # {who told on that night: how likely}


def _visits(house: House, free: list[int], how_many: int, must_have: list | None) -> Iterator[tuple[list, float]]:
    """Every way to pick the pairs of one night, with its chance."""
    if not how_many:
        yield [], 1.0
        return
    pairs = must_have or list(combinations(free, 2))
    total = sum(house.weight(*pair) for pair in pairs)
    for pair in pairs:
        rest = [person for person in free if person not in pair]
        for others, chance in _visits(house, rest, how_many - 1, None):
            yield [pair, *others], chance * house.weight(*pair) / total


def odds(house: House, versions: dict[int, int], night: int, heard: dict[int, int]) -> Odds:
    """Who told on the first night with news. `versions` is {source: version} and `heard` is {hearer: version}."""
    must_have = None
    if night == LAST_NIGHT:
        must_have = [pair for pair in combinations(house.ids, 2) if (pair[0] in versions) != (pair[1] in versions)]
    found: Odds = defaultdict(float)
    for pairs, picked in _visits(house, house.ids, 3 if len(house.people) == 6 else 2, must_have):
        ways = [way for pair in pairs for way in (pair, pair[::-1]) if way[0] in versions and way[1] not in versions]
        chances = {way: chance_to_tell(house, *way, is_source=True) for way in ways}
        for outcome in product((True, False), repeat=len(ways)):
            tells = [way for way, told in zip(ways, outcome, strict=True) if told]
            weight = picked
            for way, told in zip(ways, outcome, strict=True):
                weight *= chances[way] if told else 1 - chances[way]
            if not tells and ways and night >= NO_DULL_GAMES_FROM:
                tells = [max(ways, key=lambda way: (chances[way], way))]
            for teller, hearer in tells:  # only one of them really tells, and each is as likely as the others
                if {hearer} == set(heard):
                    found[teller] += weight / len(tells) * _chance_to_hear(heard[hearer], versions, teller)
    total = sum(found.values())
    return {teller: weight / total for teller, weight in found.items() if weight}


def _chance_to_hear(heard: int, versions: dict[int, int], teller: int) -> float:
    """That this teller's version arrives as this one. A detail can only change into one that nobody was given."""
    others = can_become(versions[teller], versions.values())
    if heard == versions[teller]:
        return 1 - CHANGE_CHANCE if others else 1
    return CHANGE_CHANCE / len(others) if heard in others else 0


def accuse(odds: Odds) -> tuple[float, int]:
    """The best person to name, and the chance that it is right."""
    return max((chance, who) for who, chance in odds.items())


def best_question(odds: Odds, honest: Collection[int]) -> int | None:
    """Who to ask on the morning after the first night with news, when "did you tell anyone?" means "last night?".

    Only an honest person is worth asking: they dodge if they told and say no if they did not. The others say no
    either way. Asking later is never better, because they may have told someone else by then.
    """

    def worth(who: int) -> float:
        return sum(
            share * accuse(rest)[0] for share, rest in (after(odds, who, told) for told in (True, False)) if share
        )

    asked = max(sorted(honest), key=worth, default=None)
    return asked if asked is not None and worth(asked) > accuse(odds)[0] else None


def after(odds: Odds, asked: int, told: bool) -> tuple[float, Odds]:
    """How likely this answer is, and what is left once it is known."""
    left = {teller: p for teller, p in odds.items() if (asked == teller) == told}
    share = sum(left.values())
    return share, {teller: p / share for teller, p in left.items()} if share else {}
