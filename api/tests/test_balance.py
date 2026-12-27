"""5,000 games with the default cast and 3 sources, against the table in section 5 of the spec."""

import random
from collections import Counter, defaultdict
from statistics import mean

import pytest

from hearsay.rules.nights import first_teller, plan_night, tell_sources, visited
from hearsay.rules.policy import Answer, Place, decide
from tests.best_player import accuse, after, best_question, odds
from tests.test_nights import IDS, JUNIPER, random_case

GAMES = 5000


@pytest.fixture(scope="module")
def games():
    return [random_case(seed, JUNIPER, sources=3) for seed in range(GAMES)]


def passed_on(tellings):
    return [t for t in tellings if t.teller is not None]


def first_night(tellings):
    return min(t.night for t in passed_on(tellings))


@pytest.mark.parametrize(
    ("measure", "expected", "margin"),
    [
        (lambda tellings: first_night(tellings) <= 2, 0.87, 0.03),
        (lambda tellings: first_night(tellings) <= 3, 0.97, 0.02),
        (lambda tellings: len(passed_on(tellings)), 1.6, 0.1),
    ],
    ids=["told by night 2", "told by night 3", "people who heard it"],
)
def test_the_balance_table(games, measure, expected, margin):
    assert mean(measure(tellings) for _, _, tellings, _ in games) == pytest.approx(expected, abs=margin)


def test_there_is_never_a_tie_for_first(games):
    for _, _, tellings, _ in games:
        assert len([t for t in passed_on(tellings) if t.night == first_night(tellings)]) == 1


def test_a_player_who_guesses_wins_one_in_three(games):
    rng = random.Random(1)
    wins = mean(rng.choice(sorted(versions)) == first_teller(tellings) for _, versions, tellings, _ in games)
    assert wins == pytest.approx(1 / 3, abs=0.04)


def test_the_first_clue_never_points_at_someone_innocent(games):
    """A detail only changes into one that the user gave to nobody. So a version that they did give to somebody has
    come from that person, on every night of every game."""
    changed = 0
    for _, versions, tellings, _ in games:
        gave = {version: who for who, version in versions.items()}
        first = min(passed_on(tellings), key=lambda t: t.night)
        assert gave.get(first.version, first.teller) == first.teller
        changed += first.changed
        for t in passed_on(tellings):
            start = t
            while start.teller is not None:
                start = next(before for before in tellings if before.hearer == start.teller)
            assert gave.get(t.version, start.hearer) == start.hearer
    assert changed / len(games) == pytest.approx(0.4, abs=0.02)


@pytest.mark.parametrize(("straight_question", "expected"), [(True, 0.93), (False, 0.83)])
def test_the_best_possible_player(games, straight_question, expected):
    wins, sure = [], []
    for house, versions, tellings, _ in games:
        won, chance = play_well(house, versions, tellings, straight_question)
        wins.append(won)
        sure.append(chance)
    assert mean(wins) == pytest.approx(expected, abs=0.02)
    assert mean(wins) == pytest.approx(mean(sure), abs=0.02), "they win as often as they expect to"


@pytest.mark.parametrize("night", [1, 2, 5])
def test_the_best_player_has_the_right_odds(night):
    """The same start 20,000 times: among nights with the same news, how often was it each teller?"""
    versions = {IDS["Bram"]: 0, IDS["Odile"]: 1, IDS["Tansy"]: 2}
    seen = defaultdict(Counter)
    for seed in range(20_000):
        told = [v.telling for v in plan_night(JUNIPER, tell_sources(JUNIPER, versions), night, seed) if v.telling]
        if told:
            [t] = told
            seen[t.hearer, t.version][t.teller] += 1
    checked = 0
    for heard, tellers in seen.items():
        if (times := tellers.total()) >= 500:
            checked += 1
            for who, chance in odds(JUNIPER, versions, night, dict([heard])).items():
                noise = 4 * (chance * (1 - chance) / times) ** 0.5
                assert tellers[who] / times == pytest.approx(chance, abs=noise + 0.001)
    assert checked >= 5, "enough kinds of news to mean something"


def play_well(house, versions, tellings, straight_question: bool) -> tuple[bool, float]:
    night = first_night(tellings)
    heard = {t.hearer: t.version for t in passed_on(tellings) if t.night == night}
    known = odds(house, versions, night, heard)
    if straight_question:
        honest = {who for who in versions if house.person(who).honesty >= 6}
        if asked := best_question(known, honest):
            decision = decide(house.person(asked), (), Place.PRIVATE, tellings, night, straight_question=True)
            _, known = after(known, asked, told=decision.answer is Answer.DODGE)
    chance, accused = accuse(known)
    return accused == first_teller(tellings), chance


def test_why_the_visits_stay_hidden(games):
    """Nobody is in two visits on one night. So a player who saw last night's visits would know who told, every time."""
    for _, _, tellings, nights in games:
        first = min(passed_on(tellings), key=lambda t: t.night)
        [visit] = [pair for pair in visited(nights)[first.night - 1] if first.hearer in pair]
        [suspect] = visit - {first.hearer}
        assert suspect == first_teller(tellings)
