import random
from collections import Counter

import pytest

from hearsay.rules.versions import BadSecret, Secret, found_in, pass_on, says

PARTY = Secret("The party is on Friday", ("Friday", "Saturday", "Sunday", "Monday"), ("party",))


def test_each_version_changes_only_the_detail():
    assert [PARTY.told_as(v) for v in range(4)] == [
        f"The party is on {day}" for day in ("Friday", "Saturday", "Sunday", "Monday")
    ]
    assert Secret("Friday's cake is a lie", ("friday", "Sunday", "Monday", "Tuesday")).told_as(1) == (
        "Sunday's cake is a lie"
    )


@pytest.mark.parametrize(
    ("sentence", "values"),
    [
        ("The party is soon", ("Friday", "Saturday", "Sunday", "Monday")),  # the detail is not there
        ("Friday is the new Friday", ("Friday", "Saturday", "Sunday", "Monday")),  # there twice
        ("The party is on Friday", ("Friday", "friday", "Sunday", "Monday")),  # the same value twice
        ("The party is on Friday", ("Friday", "Friday night", "Sunday", "Monday")),  # too alike
        ("The party is on Friday", ("Friday", " ", "Sunday", "Monday")),
    ],
)
def test_a_secret_that_would_make_an_unfair_game_is_refused(sentence, values):
    with pytest.raises(BadSecret):
        Secret(sentence, values)


@pytest.mark.parametrize(
    ("line", "words"),
    [
        ("It's FRIDAY!", "Friday"),
        ("I hate Fridays.", "Friday"),
        ("Friday\u2019s child", "Friday"),
        ("Meet at 8pm", "8 pm"),
        ("Meet at 8  PM", "8pm"),
        ("around 8ish", "8"),
        ("the cafe on the corner", "caf\u00e9"),
        ("a bowl of cherries", "cherry"),
        ("the blue\nsuitcase", "blue suitcase"),
    ],
)
def test_the_search_finds_other_ways_to_write_it(line, words):
    assert says(line, words)


@pytest.mark.parametrize(
    ("line", "words"), [("18 pm", "8 pm"), ("at 80", "8"), ("a partygoer", "party"), ("the parting", "part")]
)
def test_the_search_wants_whole_words(line, words):
    assert not says(line, words)


def test_what_counts_as_a_leak_depends_on_what_is_allowed():
    line = "The party? Friday. Or was it Sunday?"
    assert found_in(line, PARTY) == ["Friday", "Sunday", "party"]
    assert found_in(line, PARTY, allowed=0) == ["Sunday"], "their own version is fine, another version is not"


def test_three_in_ten_change_and_each_other_version_is_as_likely():
    rng = random.Random(1)
    heard = Counter(pass_on(2, rng) for _ in range(20_000))
    assert abs(heard[2] / 20_000 - 0.7) < 0.015
    assert all(abs(heard[v] / 20_000 - 0.1) < 0.01 for v in (0, 1, 3))


def test_a_key_word_cannot_be_part_of_the_detail():
    """Found in a real game: Bram heard "silver spoons", and nothing stopped him from saying "coins"."""
    values = ("old coins", "silver spoons", "gold rings", "copper keys")
    with pytest.raises(BadSecret, match="key word"):
        Secret("There is a box of old coins under the fig tree", values, ("box", "coins"))
    Secret("There is a box of old coins under the fig tree", values, ("box", "fig tree"))
