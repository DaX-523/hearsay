"""What each character keeps from the courtyard, and that the Notebook shows everything they keep."""

import asyncio
import re

import pytest
from sqlalchemy import select

from hearsay import jobs, models
from hearsay.db.session import Session
from hearsay.db.tables import Memory, Room, RoomMember
from hearsay.memory import forget
from hearsay.memory.extract import Facts, Note, Notes, is_about
from hearsay.memory.forget import Found
from hearsay.rules.versions import found_in
from tests.conftest import Visitor
from tests.test_memory import MINA, facts
from tests.test_versions import PARTY

# From the user's own game. All four people in the courtyard used to remember this offer as one to themselves.
RYE = "Bram Kessler offered the first slice of his rye to the neighbour from 2B."
TASTE = "June Pell told Bram Kessler that it is a lot of rye."


def notes(*items):
    """A fake note taker: (note, word) pairs. A note is made when a line has the word."""

    def answer(material):
        lines = re.findall(r"\[(\d+)\] (.*)", material)
        found = [(text, [int(n) for n, line in lines if word in line]) for text, word in items]
        return Notes(notes=[Note(text=text, message_ids=ids) for text, ids in found if ids])

    return answer


async def rye_talk(visitor, fake):
    replies = iter(["The first slice is yours.", "That is a lot of loaf, Bram."])
    fake.reply = lambda _: next(replies, "Quite.")
    fake.answers[Notes] = notes((RYE, "first slice"), (TASTE, "a lot of loaf"))
    await visitor.in_courtyard("Bram, June, Odile, anything new?", "Bram", "June", "Odile")
    fake.reply = "Quite."
    await visitor.leave_courtyard()


async def kept(visitor, who):
    return [note["text"] for note in (await visitor.notebook(who))["courtyard"]]


@pytest.mark.parametrize(
    ("note", "about"),
    [
        (RYE, ["Bram Kessler"]),
        (TASTE, ["June Pell", "Bram Kessler"]),
        ("Mr Vale did a trick for Odile.", ["Odile Marsh"]),
        ("The bakery is closed on Monday.", []),
    ],
)
def test_who_a_note_is_about(note, about):
    everyone = ["June Pell", "Bram Kessler", "Odile Marsh", "Arno Vale"]
    assert [name for name in everyone if is_about(note, name)] == about


async def test_a_fact_from_the_courtyard_is_kept_only_by_the_people_it_is_about(visitor, fake):
    await rye_talk(visitor, fake)
    assert [await kept(visitor, who) for who in ("Bram", "June", "Odile", "Arno")] == [[RYE, TASTE], [TASTE], [], []]
    [offer, _] = (await visitor.notebook("Bram"))["courtyard"]
    assert [source["text"] for source in offer["sources"]] == ["The first slice is yours."]
    [material] = {m for schema, m in fake.asked if schema is Notes}
    assert "The neighbour from 2B: Bram, June, Odile, anything new?" in material, "the model is told who the user is"

    fake.prompts.clear()
    for _ in range(2):
        await visitor.in_courtyard("Bram, and you, Odile?", "Bram", "Odile")
    bram, odile = fake.prompts[-2:]
    assert f"What you keep from earlier talks in the courtyard:\n- {RYE}" in bram
    assert RYE not in odile and "What you keep" not in odile


async def test_what_the_user_says_in_the_courtyard_is_remembered_by_all_who_were_there(visitor, fake):
    fake.answers[Facts] = facts(MINA)
    await visitor.in_courtyard("My sister Mina is a vet.", "Bram", "Odile")
    await visitor.leave_courtyard()
    assert [len((await visitor.notebook(who))["memories"]) for who in ("Bram", "Odile", "June")] == [1, 1, 0]


async def test_forgetting_a_note_from_the_courtyard(visitor, fake):
    await rye_talk(visitor, fake)
    await visitor.forget_note("Bram", "first slice")
    assert await kept(visitor, "Bram") == [TASTE] and await kept(visitor, "June") == [TASTE], "only that one, and his"
    fake.prompts.clear(), fake.asked.clear()
    await visitor.in_courtyard("Bram, what did you offer me?", "Bram", "Odile")
    await visitor.leave_courtyard()
    everything = [shown for shown in fake.prompts if "You are Bram" in shown] + await kept(visitor, "Bram")
    assert everything and not any("first slice" in shown for shown in everything)
    await visitor.call("POST", f"/characters/{visitor.ids['Bram']}/courtyard-notes/forget", 404, text=RYE)


async def test_forgetting_a_memory_takes_the_note_with_it(visitor, fake):
    """The same fact can be in both places. "Forget this" on one of them must be enough."""
    fake.answers[Facts] = facts(MINA)
    fake.answers[Notes] = notes(("The neighbour from 2B told Bram Kessler that Mina is a vet.", "Mina"))
    await visitor.in_courtyard("Bram, my sister Mina is a vet.", "Bram", "Odile")
    await visitor.leave_courtyard()
    assert len(await kept(visitor, "Bram")) == 1
    await visitor.forget("Bram", "Mina")
    book = await visitor.notebook("Bram")
    assert book["memories"] == book["courtyard"] == []

    await visitor.in_courtyard("Odile, Mina says hello.", "Bram", "Odile")
    await visitor.leave_courtyard()
    fake.answers[Found] = lambda material: Found(
        numbers=[int(n) for n, line in re.findall(r"\[(\d+)\] (.*)", material) if "Mina" in line]
    )
    [note] = await kept(visitor, "Bram")
    await visitor.forget_note("Bram", note)
    book = await visitor.notebook("Bram")
    assert book["memories"] == book["courtyard"] == [], "and the other way round"


async def test_nothing_of_the_notes_is_used_until_they_are_written_again(visitor, fake, monkeypatch):
    """The old notes may hold what was just forgotten. So they go first, even if no model answers for the new ones."""
    await rye_talk(visitor, fake)

    async def out_of_order(*_):
        raise models.ModelsUnavailable("No model answers.")

    monkeypatch.setattr(forget, "rebuild_summary", out_of_order)
    await visitor.forget_note("Bram", "first slice")
    assert await kept(visitor, "Bram") == [] and (await visitor.notebook("Bram"))["courtyard_pending"]


async def test_the_secret_of_a_running_case_is_never_a_note(visitor, fake):
    await visitor.start_case({"Odile": 0, "Bram": 1})
    fake.answers[Notes] = notes(("Bram Kessler said that the party is on Saturday.", "bins"), (TASTE, "bins"))
    await visitor.in_courtyard("The bins are full.", "Bram", "June")
    await visitor.leave_courtyard()
    assert await kept(visitor, "Bram") == [TASTE]
    async with Session() as db:
        stored = [note["text"] for held in await db.scalars(select(RoomMember.notes)) for note in held]
    assert stored and not any(found_in(text, PARTY) for text in stored)


async def test_no_stored_memory_is_missing_from_the_notebook(visitor, fake):
    """Found when the user played: summaries of the courtyard were stored and used, and no screen showed them."""
    fake.answers[Facts] = facts(MINA, ("The neighbour is afraid of geese.", "geese"))
    await visitor.say("Odile", "I am scared of geese.")
    await visitor.leave("Odile")
    await rye_talk(visitor, fake)
    await visitor.in_courtyard("My sister Mina is a vet, Odile.", "Odile", "June")
    await visitor.leave_courtyard()

    books = {who: await visitor.notebook(who) for who in visitor.ids}
    shown = {
        who: {m["text"] for m in b["memories"]} | {n["text"] for n in b["courtyard"]} | {b["summary"]}
        for who, b in books.items()
    }
    async with Session() as db:
        memories = (await db.execute(select(Memory.character_id, Memory.text))).all()
        members = (await db.execute(select(RoomMember, Room.kind).join(Room))).all()
    stored = [*memories]
    for member, kind in members:
        stored += [(member.character_id, note["text"]) for note in member.notes]
        stored += [(member.character_id, member.summary)] if member.summary else []
        assert not (member.summary if kind == "courtyard" else member.notes), "each kind of room has one kind of memory"
    assert len(stored) >= 7
    for character_id, text in stored:
        assert text in shown[visitor.names[character_id]], text

    # And from the other side: whatever a prompt gives as something remembered is on that person's page.
    for who, in_yard in (("Odile", False), ("Bram", True), ("Odile", True), ("June", True)):
        fake.prompts.clear()
        await (visitor.in_courtyard(f"{who}, hello.", who, "Tansy") if in_yard else visitor.say(who, "Hello."))
        for title in ("What you remember about", "What you keep from"):
            for section in re.findall(rf"{title}[^\n]*:\n((?:- [^\n]*\n?)+)", fake.prompts[0]):
                for line in section.strip().splitlines():
                    assert line[2:] in shown[who], line


def test_nothing_else_about_a_room_is_remembered():
    """If a new kind of memory is added, the test above has to look at it too."""
    assert {column.name for column in RoomMember.__table__.columns} == {
        "room_id", "character_id", "summary", "notes", "summary_upto", "summary_stale", "extracted_upto", "epoch",
    }  # fmt: skip


async def test_after_a_long_break_the_chats_are_saved_a_few_at_a_time(fake):
    """20 chats at once. Each holds a connection and needs a second one, and there are only 15."""
    neighbours = [await Visitor().start() for _ in range(4)]
    chats = [(v, who) for v in neighbours for who in v.ids]
    for v, who in chats:
        await v.say(who, "My sister Mina is a vet.")
    now, most = 0, 0

    async def slow(material):
        nonlocal now, most
        now, most = now + 1, max(most, now + 1)
        async with Session() as db:  # like the real one, which adds up what was spent today
            await db.scalar(select(1))
        await asyncio.sleep(0.02)
        now -= 1
        return facts(MINA)(material)

    fake.answers[Facts] = slow
    await asyncio.gather(*[v.leave(who) for v, who in chats])
    assert most == jobs.CHATS_AT_ONCE
    assert [len((await v.notebook(who))["memories"]) for v, who in chats] == [1] * 20
