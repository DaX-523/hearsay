import pytest

from hearsay.routes.talk import Ranking
from hearsay.rules.courtyard import named_in, who_answers
from tests.conftest import all_messages

PEOPLE = {1: "June Pell", 2: "Bram Kessler", 3: "Odile Marsh", 4: "Arno Vale"}


def test_people_who_are_named_in_the_order_they_are_named():
    assert named_in("Odile, did Bram bake this?", PEOPLE) == [3, 2]
    assert named_in("Ask Mrs Marsh. Or JUNE!", PEOPLE) == [1]
    assert named_in("Good morning, all.", PEOPLE) == []
    assert named_in("We met in June Pell's kitchen", PEOPLE) == [1]


@pytest.mark.parametrize(
    ("named", "ranked", "last", "expected"),
    [
        ([3], [1, 2, 4], None, [3, 1, 2]),  # named first, and at most 3
        ([], [2, 1], None, [2, 1]),
        ([], [2, 1], 2, [1, 2]),  # whoever spoke last does not start again
        ([2], [], 2, [2]),  # unless they were named
        ([], [], 1, [2]),  # somebody always answers
        ([], [9, 2, 2], None, [2]),  # only people who are there, and once each
        ([4, 3, 2, 1], [], None, [4, 3, 2]),
    ],
)
def test_who_answers(named, ranked, last, expected):
    assert who_answers([1, 2, 3, 4], named, ranked, last) == expected


async def test_each_reply_comes_from_that_characters_own_view(visitor, fake):
    await visitor.say("Odile", "I am allergic to walnuts.")
    fake.prompts.clear()
    replies = iter(["Morning, Bram.", "Odile. Rolls?"])
    fake.reply = lambda _: next(replies)
    fake.answers[Ranking] = Ranking(names=["Bram"])
    said = await visitor.in_courtyard("Morning, Odile!", "Odile", "Bram", "June")
    assert [visitor.names.get(m["character_id"], "You") for m in said] == ["You", "Odile", "Bram"]
    odile, bram = fake.prompts
    assert "You are Odile Marsh" in odile and "with the neighbour from flat 2B and June Pell and Bram Kessler" in odile
    assert "Neighbour from flat 2B: Morning, Odile!" in odile
    assert "You are Bram Kessler" in bram and "Odile Marsh: Morning, Bram." in bram, "he heard her answer"
    assert "walnuts" not in odile + bram, "a private chat stays private"


async def test_someone_who_was_not_there_does_not_hear_it(visitor, fake):
    await visitor.in_courtyard("The fig tree is mine, Odile.", "Odile", "Bram")
    await visitor.in_courtyard("Hello, June.", "June", "Arno")
    assert "The fig tree is mine" not in fake.prompts[-1]
    await visitor.in_courtyard("Hello again, Bram.", "Bram", "Arno")
    assert "The fig tree is mine" in fake.prompts[-1] and "Hello, June" not in fake.prompts[-1]


async def test_two_to_four_people(visitor):
    await visitor.in_courtyard("Hi", "Odile", expect=422)
    await visitor.in_courtyard("Hi", "Odile", "Bram", "June", "Arno", "Tansy", expect=422)


async def test_if_one_reply_fails_the_others_stay(visitor, fake):
    def reply(shown):
        if "You are Bram" in shown:
            raise fake.broken
        return "Quite."

    fake.reply = reply
    said = await visitor.in_courtyard("Odile, Bram: tea?", "Odile", "Bram")
    assert [m["text"] for m in said] == ["Odile, Bram: tea?", "Quite."]
    fake.down = True
    await visitor.in_courtyard("And cake?", "Odile", "Bram", expect=503)
    room = (await visitor.call("GET", "/courtyard/messages"))[-1]
    assert room["text"] == "Quite.", "a message that nobody answered was never said"


async def test_a_memory_from_the_courtyard_names_the_right_speakers(visitor, fake):
    fake.reply = "Then we shall need a piano."
    await visitor.in_courtyard("My sister Mina is a vet, Odile.", "Odile", "Bram")
    await visitor.call("POST", "/courtyard/leave", 202)
    summaries = [shown for schema, shown in fake.asked if schema.__name__ == "Summary"]
    assert len(summaries) == 2 and all("Odile Marsh: Then we shall need a piano." in shown for shown in summaries)


async def test_the_rooms_do_not_mix(visitor):
    await visitor.in_courtyard("Hello, Odile.", "Odile", "Bram")
    assert await all_messages(await visitor.room("Odile")) == []


async def test_the_courtyard_talk_is_one_message_with_a_cue(visitor, fake):
    fake.reply = "Quite."
    await visitor.in_courtyard("Tea, Odile and Bram?", "Odile", "Bram")
    odile, bram = fake.prompts[-2:] if "You are Odile" in fake.prompts[-2] else reversed(fake.prompts[-2:])
    assert odile.endswith("(It is your turn to speak, Odile.)") and bram.endswith("(It is your turn to speak, Bram.)")
    assert "It is your turn" not in str(await visitor.call("GET", "/courtyard/messages"))
    await visitor.say("Odile", "And in private?")
    assert "It is your turn" not in fake.prompts[-1]
