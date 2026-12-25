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
from hearsay.rules.versions import CHANGE_CHANCE

Odds = dict[frozenset[int], float]  # {who told on that night: how likely}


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
            if {hearer for _, hearer in tells} != set(heard):
                continue
            for teller, hearer in tells:
                weight *= 1 - CHANGE_CHANCE if heard[hearer] == versions[teller] else CHANGE_CHANCE / 3
            found[frozenset(teller for teller, _ in tells)] += weight
    total = sum(found.values())
    return {tellers: weight / total for tellers, weight in found.items()}


def accuse(odds: Odds) -> tuple[float, int]:
    """The best person to name, and the chance that it is right. A tie for first has two right answers."""
    return max((sum(p for told, p in odds.items() if who in told), who) for who in frozenset().union(*odds))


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
    left = {tellers: p for tellers, p in odds.items() if (asked in tellers) == told}
    share = sum(left.values())
    return share, {tellers: p / share for tellers, p in left.items()} if share else {}
