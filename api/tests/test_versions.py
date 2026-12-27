import random
from collections import Counter

import pytest

from hearsay.rules.versions import BadSecret, Secret, can_become, found_in, pass_on, says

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


@pytest.mark.parametrize(("given", "free"), [({2}, {0, 1, 3}), ({0, 2}, {1, 3}), ({0, 1, 2}, {3})])
def test_four_in_ten_change_and_only_into_a_version_that_nobody_was_given(given, free):
    rng = random.Random(1)
    heard = Counter(pass_on(2, given, rng) for _ in range(20_000))
    assert heard.keys() == {2} | free
    assert abs(heard[2] / 20_000 - 0.6) < 0.015
    assert all(abs(heard[v] / 20_000 - 0.4 / len(free)) < 0.015 for v in free)


def test_a_version_that_changed_can_change_again_but_never_into_itself():
    assert can_become(3, {0, 1}) == [2]
    assert can_become(3, {0, 1, 2}) == []
    assert {pass_on(3, {0, 1, 2}, random.Random(seed)) for seed in range(50)} == {3}, "nowhere to go, so it stays"


def test_a_key_word_cannot_be_part_of_the_detail():
    """Found in a real game: Bram heard "silver spoons", and nothing stopped him from saying "coins"."""
    values = ("old coins", "silver spoons", "gold rings", "copper keys")
    with pytest.raises(BadSecret, match="key word"):
        Secret("There is a box of old coins under the fig tree", values, ("box", "coins"))
    Secret("There is a box of old coins under the fig tree", values, ("box", "fig tree"))


@pytest.mark.parametrize(
    ("line", "value"),
    [
        ("Twelve sausages, and still hungry!", "12"),
        ("It ate 12 of them.", "twelve"),
        ("Nine hundred crowns, they say.", "900"),
        ("He owes seven thousand five hundred.", "7500"),
        ("Two hundred and five steps.", "205"),
        ("Twenty-one candles.", "21"),
        ("She won 7,000 crowns.", "7000"),
        ("Be there at eight pm.", "8 pm"),
    ],
)
def test_a_number_is_the_same_in_words_and_in_digits(line, value):
    assert says(line, value)


@pytest.mark.parametrize(("line", "value"), [("Twenty sausages.", "12"), ("Often.", "10"), ("Seventeen.", "7")])
def test_another_number_is_another_number(line, value):
    assert not says(line, value)


def test_twelve_and_12_are_too_alike_for_two_versions():
    with pytest.raises(BadSecret):
        Secret("The cat ate 12 sausages", ("12", "twelve", "20", "3"), ("cat",))
