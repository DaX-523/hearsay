"""The character builder and the notes about the place."""

import re
from pathlib import Path

import pytest
from sqlalchemy import select

from hearsay import events
from hearsay.cast import CURTAINS, trait_words
from hearsay.db.session import Session
from hearsay.db.tables import Case, Message, Room, RoomMember
from hearsay.rules.nights import Person, Telling
from hearsay.rules.policy import Answer, Place, decide
from hearsay.safety import Fit, Verdict


async def new(visitor, **changes) -> dict:
    cast = await visitor.call("GET", "/cast")
    return {
        "name": "Ida Quill",
        "about": "Mends umbrellas. Speaks very softly.",
        "samples": ["It only leaks when it rains.", "Hush, the glue is drying.", "I had a parrot once."],
        "gossip": 6,
        "loyalty": 2,
        "honesty": 9,
        "curtain": "zigzag",
        "closeness": {str(c["id"]): 5 for c in cast["characters"]},
    } | changes


async def add(visitor, expect=201, **changes):
    return await visitor.call("POST", "/cast/characters", expect, **await new(visitor, **changes))


async def test_someone_new_moves_in_and_plays(visitor, fake):
    cast = await add(visitor)
    ida = next(c for c in cast["characters"] if c["name"] == "Ida Quill")
    assert ida["flat"] == "4A" and len(cast["characters"]) == 6
    assert set(ida["closeness"].values()) == {5} and len(ida["closeness"]) == 5
    visitor.ids["Ida"], visitor.names[ida["id"]] = ida["id"], "Ida"
    fake.reply = "Mind the glue."
    assert (await visitor.say("Ida", "Hello!"))[1]["text"] == "Mind the glue."
    assert "It only leaks when it rains." in fake.prompts[-1] and "Mends umbrellas" in fake.prompts[-1]
    await visitor.in_courtyard("Morning, Ida.", "Ida", "Bram")
    await visitor.start_case({"Ida": 0, "Bram": 1, "Arno": 2})
    assert (await visitor.night())["night"] == 1
    await visitor.call("POST", "/case/end")
    [night] = (await visitor.call("GET", "/case/reveal"))["nights"]
    assert len(night["visits"]) == 3, "six neighbours make three visits"
    await add(visitor, 409, name="One Toomany", curtain="waves", closeness={})


async def test_a_sample_reply_saves_nothing(visitor, fake):
    fake.reply = "Ida: Mind the glue."
    said = await visitor.call("POST", "/cast/sample", 200, **await new(visitor))
    assert said["reply"] == "Mind the glue." and said["asked"] in fake.prompts[-1]
    assert len((await visitor.call("GET", "/cast"))["characters"]) == 5
    fake.reply, fake.answers[Verdict] = "One more kiss.", Verdict(breaks_rule=True)
    await visitor.call("POST", "/cast/sample", 422, **await new(visitor))


@pytest.mark.parametrize(
    "changes",
    [
        {"name": "Bram Other"},  # two people with one first name: the courtyard could not tell who is meant
        {"name": "R2D2"},
        {"name": "You"},
        {"curtain": "stripes"},
        {"curtain": "tartan"},
        {"samples": ["Only one."]},
        {"gossip": 11},
        {"closeness": {}},
        {"about": " "},
    ],
)
async def test_what_the_builder_refuses(visitor, changes):
    await add(visitor, 422, **changes)
    assert len((await visitor.call("GET", "/cast"))["characters"]) == 5


@pytest.mark.parametrize("rule", ["real_person", "under_18", "romantic_or_sexual"])
async def test_the_safety_rules_hold_for_what_the_user_writes(visitor, fake, rule):
    fake.answers[Fit] = Fit(**{"real_person": False, "under_18": False, "romantic_or_sexual": False, rule: True})
    await add(visitor, 422)
    await visitor.call("POST", "/cast/sample", 422, **await new(visitor))
    await visitor.call("POST", "/cast/notes", 422, text="A note.", triggers=["note"])
    odile = visitor.ids["Odile"]
    changed = await new(visitor, name="Odile Marsh", curtain="staves")
    changed["closeness"].pop(str(odile))
    await visitor.call("PUT", f"/cast/characters/{odile}", 422, **changed)
    assert fake.prompts == []


async def test_changing_someone_keeps_what_they_remember(visitor, fake):
    await visitor.say("Odile", "Hello.")
    odile = str(visitor.ids["Odile"])
    now = next(c for c in (await visitor.call("GET", "/cast"))["characters"] if str(c["id"]) == odile)
    now["closeness"] = {who: 9 for who in now["closeness"]}
    cast = await visitor.call("PUT", f"/cast/characters/{odile}", 200, **now | {"name": "Odile Reed", "gossip": 10})
    odile_now = next(c for c in cast["characters"] if str(c["id"]) == odile)
    assert (odile_now["name"], odile_now["gossip"], set(odile_now["closeness"].values())) == ("Odile Reed", 10, {9})
    assert all(c["closeness"][odile] == 9 for c in cast["characters"] if str(c["id"]) != odile), "both sides agree"
    await visitor.say("Odile", "Hello again.")
    assert "You are Odile Reed" in fake.prompts[-1]
    assert "Short, precise sentences." in fake.prompts[-1], "the way of talking stays while the sample lines stay"


async def test_someone_moves_out_with_everything_about_them(visitor, fake):
    await visitor.say("Arno", "I have a blue kite.")
    await visitor.in_courtyard("Hello, Arno.", "Arno", "Bram")
    await visitor.start_case({"Arno": 0, "Bram": 1})
    arno = visitor.ids["Arno"]
    await visitor.call("DELETE", f"/cast/characters/{arno}", 409)  # a case is running
    await visitor.night()
    await visitor.call("POST", "/case/end")
    room = await visitor.room("Arno")
    cast = await visitor.call("DELETE", f"/cast/characters/{arno}")
    assert [c["name"].split()[0] for c in cast["characters"]] == ["June", "Bram", "Odile", "Tansy"]
    async with Session() as db:
        assert await db.get(Room, room) is None
        assert (await db.scalars(select(RoomMember).where(RoomMember.character_id == arno))).all() == []
        assert (await db.scalars(select(Message).where(Message.character_id == arno))).all() == []
        assert (await db.scalars(select(Case))).all() == []
    await visitor.call("GET", "/case/reveal", 404)
    await visitor.call("DELETE", f"/cast/characters/{visitor.ids['June']}", 409)  # four is the fewest
    boat = {
        "sentence": "The boat leaves at noon",
        "values": ["noon", "dusk", "dawn", "midnight"],
        "key_nouns": ["boat"],
    }
    await visitor.start_case({"Bram": 0, "June": 1}, **boat)
    assert (await visitor.night())["night"] == 1


async def test_nothing_changes_during_a_case_or_a_reply(visitor):
    room = await visitor.room("June")
    await events.lock_room(await visitor.user_id(), room)
    await add(visitor, 409)
    await events.unlock_room(await visitor.user_id(), room)
    await visitor.start_case({"Bram": 0, "June": 1})
    assert (await visitor.call("GET", "/cast"))["locked"] is True
    await add(visitor, 409)
    note = (await visitor.call("GET", "/cast"))["notes"][0]["id"]
    await visitor.call("POST", "/cast/notes", 409, text="A note.", triggers=["note"])
    await visitor.call("PUT", f"/cast/notes/{note}", 409, text="A note.", triggers=["note"])
    await visitor.call("DELETE", f"/cast/notes/{note}", 409)


async def test_notes_about_the_place(visitor, fake):
    cast = await visitor.call("POST", "/cast/notes", 201, text="The weathercock points to Leeds.", triggers=["weather"])
    note = cast["notes"][-1]
    await visitor.say("June", "Lovely weather.")
    assert "The weathercock points to Leeds." in fake.prompts[-1]
    await visitor.say("June", "Any post?")
    assert "weathercock" not in fake.prompts[-1]
    await visitor.call("PUT", f"/cast/notes/{note['id']}", 200, text="The weathercock is stuck.", triggers=["wind"])
    await visitor.say("June", "What a wind!")
    assert "The weathercock is stuck." in fake.prompts[-1]
    cast = await visitor.call("DELETE", f"/cast/notes/{note['id']}")
    assert note["id"] not in [n["id"] for n in cast["notes"]]


async def test_a_note_or_a_sample_line_cannot_hold_the_secret(visitor):
    case = {"sentence": "The party is on Friday", "values": ["Friday", "Saturday", "Sunday", "Monday"]}
    cast = await visitor.call("POST", "/cast/notes", 201, text="There is a party every Sunday.", triggers=["fun"])
    await visitor.call("POST", "/case", 409, **case, key_nouns=["party"])
    await visitor.call("DELETE", f"/cast/notes/{cast['notes'][-1]['id']}")
    await add(visitor, samples=["I bake for the party on Friday.", "Hush.", "Well."])
    await visitor.call("POST", "/case", 409, **case, key_nouns=["party"])


async def test_a_stranger_cannot_touch_the_cast(visitor, stranger):
    mine = await visitor.call("GET", "/cast")
    odile, note = visitor.ids["Odile"], mine["notes"][0]["id"]
    await stranger.call("PUT", f"/cast/characters/{odile}", 404, **await new(stranger))
    await stranger.call("DELETE", f"/cast/characters/{odile}", 404)
    await stranger.call("PUT", f"/cast/notes/{note}", 404, text="Mine now.", triggers=["x"])
    await stranger.call("DELETE", f"/cast/notes/{note}", 404)
    closeness = {str(c["id"]): 5 for c in mine["characters"]}
    await add(stranger, 422, closeness=closeness)  # they are not my neighbours
    assert await visitor.call("GET", "/cast") == mine


def test_the_page_uses_the_same_curtains_and_the_same_words():
    web = Path(__file__).parents[2] / "web/src"
    drawn = re.findall(r"^  (\w+): \{", (web / "fabric.ts").read_text(), re.M)
    assert tuple(name for name in drawn if name != "you") == CURTAINS
    traits = re.findall(r"words: \[(.+)\], low: (\d)", (web / "traits.ts").read_text())
    for number in range(11):
        shown = [
            re.findall(r"'(.+?)'", words)[0 if number <= int(low) else 2 if number >= 7 else 1] for words, low in traits
        ]
        assert shown == trait_words(number, number, number)


def test_the_word_for_honesty_says_who_will_lie():
    """Bram had honesty 4 and the label "Mostly honest", and then the rules made him deny it."""
    told = (Telling(0, None, 1, 0), Telling(1, 1, 2, 0))
    for honesty in range(11):
        answer = decide(Person(1, 5, 5, honesty), (), Place.PRIVATE, told, 2, straight_question=True).answer
        assert (answer is Answer.DENY) == (trait_words(5, 5, honesty)[2] == "Bends the truth")
