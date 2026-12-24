from hearsay.cast import CHARACTERS, CLOSENESS, WORLD_NOTES
from hearsay.db.session import Session
from hearsay.view import matching_notes, view


async def test_a_character_sees_only_rooms_they_were_in(visitor, fake):
    await visitor.say("Odile", "I am allergic to walnuts.")
    await visitor.say("Bram", "What did I tell Odile?")
    assert "walnuts" not in fake.prompts[-1]
    async with Session() as db:
        seen = await view(db, visitor.ids["Bram"], await visitor.room("Bram"))
    assert [line.text for line in seen.lines] == ["What did I tell Odile?", "Hello there."]


async def test_a_note_comes_only_with_its_trigger_word(visitor, fake):
    await visitor.say("Odile", "How are you?")
    assert "Mister Nibs" not in fake.prompts[-1]
    await visitor.say("Odile", "Who is up on the roof?")
    assert "Mister Nibs" in fake.prompts[-1]


def test_at_most_five_notes_and_whole_words_only():
    everything = " ".join(word for _, triggers in WORLD_NOTES for word in triggers)
    assert len(matching_notes(WORLD_NOTES, everything)) == 5
    assert matching_notes(WORLD_NOTES, "I lifted a treetop") == []


def test_the_default_cast_is_complete():
    names = {c["name"] for c in CHARACTERS}
    assert len(names) == 5 and len(CLOSENESS) == 10
    assert {name for pair in CLOSENESS for name in pair} == names
    assert len({frozenset(pair) for pair in CLOSENESS}) == 10
    assert all(3 <= value <= 9 for value in CLOSENESS.values())
