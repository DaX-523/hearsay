"""The first draft is written while the message is still being checked. Nothing of it may show before that."""

import asyncio

import pytest

from hearsay import events
from hearsay.db.session import Session
from hearsay.db.tables import Message
from hearsay.routes.talk import Drafts, Ranking
from hearsay.safety import Reading
from hearsay.view import MAX_LINES, view
from tests.conftest import all_messages


class Held:
    """An answer that comes only when the test says so."""

    def __init__(self, answer):
        self.answer, self.asked, self.let_go = answer, asyncio.Event(), asyncio.Event()

    async def __call__(self, _):
        self.asked.set()
        await self.let_go.wait()
        return self.answer


async def happened(visitor) -> list[str]:
    rows = await events.redis.xrange(f"hearsay:{await visitor.user_id()}:events")
    return [fields["kind"] for _, fields in rows if fields["kind"] != "opened"]


async def until(true) -> None:
    async with asyncio.timeout(3):
        while not true():  # noqa: ASYNC110
            await asyncio.sleep(0.01)


async def test_nothing_shows_until_the_message_is_allowed(visitor, fake):
    held = fake.answers[Reading] = Held(Reading())
    fake.reply = "Mind the third stair."
    reply = asyncio.create_task(visitor.say("June", "Good morning."))
    await until(lambda: fake.prompts)
    await asyncio.sleep(0.2)  # the draft is finished and checked by now
    assert "Good morning." in fake.prompts[0]
    assert await happened(visitor) == [] and await all_messages(await visitor.room("June")) == []
    held.let_go.set()
    assert [m["text"] for m in await reply] == ["Good morning.", "Mind the third stair."]
    assert len(fake.prompts) == 1, "the draft was used, not written again"
    assert await happened(visitor) == ["typing", "sentence", "message_done"]


async def test_a_message_that_is_saved_already_is_not_there_twice(visitor, fake):
    """When the check is quick, the message can be saved before the draft looks at the talk."""
    who, room = (await visitor.cast())["June"], await visitor.room("June")
    await visitor.say("June", "Good morning.")
    async with Session() as db:
        text = [line.text for line in (await view(db, who, room, said="Good morning.")).lines]
        assert text.count("Good morning.") == 2, "said again, after her answer"
    async with Session.begin() as db:
        db.add_all([Message(room_id=room, sender="user", text=f"{n}", present=[who]) for n in range(MAX_LINES)])
    async with Session() as db:
        before = (await view(db, who, room, said="Hello?")).lines
    async with Session.begin() as db:
        db.add(Message(room_id=room, sender="user", text="Hello?", present=[who]))
    async with Session() as db:
        after = (await view(db, who, room, said="Hello?")).lines
    assert [line.text for line in before] == [line.text for line in after], "the same prompt, whichever comes first"


async def test_a_refused_message_shows_nothing_of_its_draft(visitor, fake):
    fake.answers[Reading] = Reading(real_person=True)
    fake.reply = "Oh, I heard all about that singer."
    said = await visitor.say("June", "Heard about that singer?")
    await asyncio.gather(*Drafts.unfinished)
    assert [m["sender"] for m in said] == ["user", "app"] and len(fake.prompts) == 1
    assert await happened(visitor) == ["message_done"], "the app has answered, and nobody else"
    assert [m.sender for m in await all_messages(await visitor.room("June"))] == ["user", "app"]


@pytest.mark.parametrize(
    ("reading", "rule"),
    [(Reading(asks_if_ai=True), "Use the word AI"), (Reading(romantic_or_sexual=True), "Turn it down kindly")],
)
async def test_a_message_with_its_own_rule_gets_a_new_draft(visitor, fake, reading, rule):
    held = fake.answers[Reading] = Held(reading)
    fake.reply = lambda shown: "I am an AI character." if rule in shown else "What a question."
    reply = asyncio.create_task(visitor.say("Odile", "Tell me honestly."))
    await until(lambda: fake.prompts)
    held.let_go.set()
    [_, answer] = await reply
    assert answer["text"] == "I am an AI character."
    assert [rule in shown for shown in fake.prompts] == [False, True]
    assert fake.prompts[1].count("Tell me honestly.") == 1, "the message is in the prompt once"


async def test_everyone_may_draft_but_only_the_chosen_one_speaks(visitor, fake):
    held = fake.answers[Ranking] = Held(Ranking(names=["Tansy"]))
    fake.reply = lambda shown: f"Here is {shown.split('You are ')[1].split()[0]}."
    reply = asyncio.create_task(visitor.in_courtyard("Is it always this cold?", "June", "Bram", "Tansy"))
    await until(lambda: len(fake.prompts) == 3)
    held.let_go.set()
    assert [m["text"] for m in await reply] == ["Is it always this cold?", "Here is Tansy."]
    await asyncio.gather(*Drafts.unfinished)
    assert await happened(visitor) == ["typing", "sentence", "message_done"]


async def test_if_someone_is_named_only_they_write_ahead(visitor, fake):
    held = fake.answers[Reading] = Held(Reading())
    reply = asyncio.create_task(visitor.in_courtyard("Bram, is it cold?", "June", "Bram", "Tansy"))
    await until(lambda: fake.prompts)
    await asyncio.sleep(0.2)
    assert len(fake.prompts) == 1 and "You are Bram Kessler" in fake.prompts[0]
    held.let_go.set()
    await reply


async def test_a_clear_case_never_starts_a_draft(visitor, fake):
    await visitor.say("Odile", "I want to kill myself")
    assert fake.prompts == [] and not Drafts.unfinished
