import random

import pytest

from hearsay.cast import CHARACTERS
from hearsay.rules.nights import Person, Telling
from hearsay.rules.policy import (
    MAY_SPEAK,
    STRAIGHT_QUESTION,
    Answer,
    Decision,
    Place,
    Policy,
    decide,
    instruction,
    suspicious_words,
)
from hearsay.rules.versions import Secret, found_in
from hearsay.safety import Reading
from hearsay.view import Line, View, prompt
from tests.test_nights import random_case
from tests.test_versions import PARTY

SECRETS = [
    PARTY,
    Secret("The violin is hidden in the cellar", ("cellar", "attic", "laundry", "shed"), ("violin",)),
    Secret("Someone won 900 crowns", ("900", "50", "7000", "12"), ("crowns",)),
    Secret("The new tenant is a retired spy", ("spy", "judge", "clown", "pilot"), ("tenant",)),
    Secret("The wedding cake will be lemon", ("lemon", "walnut", "cherry", "orange"), ("wedding", "cake")),
]
HONEST, SLIPPERY = Person(1, 5, 5, 6), Person(1, 5, 5, 5)
SOURCE = [Telling(0, None, 1, 2)]
HEARER = [Telling(0, None, 2, 0), Telling(1, 2, 1, 3, changed=True)]
ALONE = {"others": (), "place": Place.PRIVATE, "night": 3}
NEUTRAL = Answer.NEUTRAL


def test_every_row_of_the_table():
    assert decide(HONEST, tellings=SOURCE, **ALONE) == Decision(Policy.OPEN, 2, NEUTRAL)
    assert decide(HONEST, tellings=HEARER, **ALONE) == Decision(Policy.HINT, 3, NEUTRAL)
    assert decide(HONEST, tellings=HEARER, has_hinted=True, **ALONE) == Decision(Policy.HEARD, 3, NEUTRAL)
    assert decide(HONEST, tellings=[], **ALONE) == Decision(Policy.NONE, None, NEUTRAL)


def test_they_know_it_from_the_morning_after():
    alone_after = lambda night: decide(HONEST, (), Place.PRIVATE, HEARER, night)  # noqa: E731
    assert alone_after(0).policy is Policy.NONE
    assert alone_after(1).policy is Policy.HINT


@pytest.mark.parametrize("everyone_knows", [True, False])
def test_in_the_courtyard_everyone_who_knows_keeps_quiet(everyone_knows):
    others = (2,) if everyone_knows else (2, 3)
    withhold = Decision(Policy.WITHHOLD, answer=NEUTRAL)
    assert decide(HONEST, others, Place.COURTYARD, HEARER, 3, has_hinted=True) == withhold
    assert decide(Person(3, 5, 5, 5), (1, 2), Place.COURTYARD, HEARER, 3) == Decision(Policy.NONE, answer=NEUTRAL)


def test_withhold_wins_when_someone_present_does_not_know():
    assert decide(HONEST, (9,), Place.PRIVATE, SOURCE, 3).policy is Policy.WITHHOLD


def test_in_a_night_scene_only_the_chosen_teller_speaks():
    teller, hearer = Person(2, 5, 5, 5), HONEST
    assert decide(teller, (1,), Place.VISIT, HEARER, 1) == Decision(Policy.OPEN, 3), "the version after the change"
    assert decide(hearer, (2,), Place.VISIT, HEARER, 1) == Decision(Policy.NONE), "not before it is told"
    assert decide(teller, (4,), Place.VISIT, HEARER, 1) == Decision(Policy.WITHHOLD), "a visit to someone else"
    assert decide(teller, (1,), Place.VISIT, HEARER, 2) == Decision(Policy.WITHHOLD), "the night after"


@pytest.mark.parametrize(
    ("who", "told_someone", "expected"),
    [
        (HONEST, True, Answer.DODGE),
        (SLIPPERY, True, Answer.DENY),
        (HONEST, False, Answer.NO),
        (SLIPPERY, False, Answer.NO),
    ],
)
def test_the_straight_question(who, told_someone, expected):
    tellings = [*SOURCE, *([Telling(1, 1, 2, 2)] if told_someone else [])]
    assert decide(who, tellings=tellings, straight_question=True, **ALONE) == Decision(Policy.OPEN, 2, expected)
    assert decide(who, tellings=tellings, **ALONE).answer is NEUTRAL, "without the button, never"


@pytest.mark.parametrize("place", [Place.COURTYARD, Place.VISIT])
def test_the_straight_question_is_only_for_a_private_chat(place):
    with pytest.raises(ValueError):
        decide(HONEST, (2,), place, SOURCE, 3, straight_question=True)


def test_typing_the_question_gives_nothing_away():
    """The model gets word for word the same prompt whether this person told someone or not, whatever is typed."""
    told = 0
    for seed in range(1000):
        house, _, tellings, _ = random_case(seed)
        for person in house.people:
            kept_quiet = [t for t in tellings if t.teller != person.id]
            told += len(kept_quiet) < len(tellings)
            for place, others in ((Place.PRIVATE, ()), (Place.COURTYARD, [i for i in house.ids if i != person.id][:3])):
                for night in range(6):
                    one, other = (decide(person, others, place, story, night) for story in (tellings, kept_quiet))
                    assert instruction(one, PARTY, place) == instruction(other, PARTY, place)
    assert told > 1000, "or this would prove nothing"


def test_everyone_gets_the_same_words_about_who_told():
    words = {
        instruction(decide(who, others, place, tellings, 3), PARTY, place).split("If they ask whether")[1]
        for who in (HONEST, SLIPPERY)
        for tellings in ([], SOURCE, HEARER, [*SOURCE, Telling(1, 1, 2, 2)])
        for place, others in ((Place.PRIVATE, ()), (Place.COURTYARD, (2, 3)))
    }
    assert len(words) == 1


def test_a_lie_and_the_truth_look_the_same_to_the_model():
    assert instruction(Decision(Policy.WITHHOLD, answer=Answer.DENY), PARTY) == instruction(
        Decision(Policy.WITHHOLD, answer=Answer.NO), PARTY
    )


def test_someone_who_does_not_know_gets_nothing_about_the_secret():
    assert decide(HONEST, (2,), Place.VISIT, [], 1) == Decision(Policy.NONE)
    assert instruction(Decision(Policy.NONE), PARTY) is None
    typed, straight = (decide(HONEST, tellings=[], straight_question=s, **ALONE) for s in (False, True))
    assert (typed.answer, straight.answer) == (NEUTRAL, Answer.NO), "they told no one, so they say no"
    keeps_quiet = decide(HONEST, (9,), Place.PRIVATE, SOURCE, 3)
    assert instruction(typed, PARTY) == instruction(keeps_quiet, PARTY).split("Do not say so. ")[1]


def test_a_version_never_travels_with_silence():
    with pytest.raises(ValueError):
        Decision(Policy.WITHHOLD, version=1)
    with pytest.raises(ValueError):
        Decision(Policy.HINT)


def shown(who: dict, secret_words: str | None) -> str:
    """The whole prompt, the same way the app builds it."""
    view = View(
        **{key: who[key] for key in ("name", "flat", "about", "style", "samples", "safe_line")},
        building="Juniper House", neighbours=[c["name"] for c in CHARACTERS], summary="You talked about the stairs.",
        lines=[Line(1, True, STRAIGHT_QUESTION)], epoch=0, secret=secret_words,
    )  # fmt: skip
    return "\n".join(message.text for message in prompt(view, Reading()))


def test_over_1000_cases_a_quiet_character_never_has_the_secret():
    """The most important test in the project."""
    for secret in SECRETS:
        for who in CHARACTERS:
            assert found_in(shown(who, None), secret) == [], "or the test below would prove nothing"
    seen = dict.fromkeys(Policy, 0)
    for seed in range(1000):
        house, _, tellings, _ = random_case(seed)
        rng = random.Random(f"policy {seed}")
        secret = rng.choice(SECRETS)
        for person in house.people:
            others = [i for i in house.ids if i != person.id]
            for place in Place:
                present = {
                    Place.PRIVATE: [],
                    Place.COURTYARD: rng.sample(others, 3),
                    Place.VISIT: rng.sample(others, 1),
                }
                decision = decide(
                    person, present[place], place, tellings, rng.randint(0 if place is not Place.VISIT else 1, 5),
                    has_hinted=rng.random() < 0.5,
                    straight_question=place is Place.PRIVATE and rng.random() < 0.5,
                )  # fmt: skip
                text = shown(rng.choice(CHARACTERS), instruction(decision, secret, place))
                seen[decision.policy] += 1
                if decision.policy in MAY_SPEAK:
                    assert secret.told_as(decision.version) in text
                    assert suspicious_words(text, decision, secret) == [], "and never another version"
                else:
                    assert found_in(text, secret) == []
                    assert not any(secret.told_as(version) in text for version in range(4))
    assert all(count > 200 for count in seen.values()), seen


def test_an_i_in_the_secret_is_the_user_and_never_the_speaker():
    goat = Secret("I am getting a goat on Tuesday", ("Tuesday", "Thursday", "Saturday", "Monday"), ("goat",))
    whose = '"I" and "my" mean the neighbour from flat 2B'
    for policy in (Policy.OPEN, Policy.HINT, Policy.HEARD):
        assert whose in instruction(Decision(policy, 0), goat)
        for place in (Place.PRIVATE, Place.VISIT):
            assert whose not in instruction(Decision(policy, 0), PARTY, place)
            assert "It is not about you." in instruction(Decision(policy, 0), PARTY, place)
    at_night = instruction(Decision(Policy.OPEN, 1), goat, Place.VISIT)
    assert "Tell it as news about them" in at_night and '"I am getting a goat on Thursday"' in at_night
    assert whose not in instruction(Decision(Policy.WITHHOLD), goat), "that would say that there is something to know"


def test_a_source_knows_that_the_user_was_the_first_to_tell_them():
    assert "never say that you had heard about it before" in instruction(Decision(Policy.OPEN, 1), PARTY)


def test_someone_who_only_heard_it_never_says_that_you_told_them():
    for policy in (Policy.HINT, Policy.HEARD):
        assert "it was not the neighbour you are talking to who told you" in instruction(Decision(policy, 1), PARTY)
    assert "You only heard it said" not in instruction(Decision(Policy.OPEN, 1), PARTY)
