"""After "Forget this", the fact must be in no prompt, no summary and no later memory."""

import asyncio

from sqlalchemy import select

from hearsay.db.session import Session
from hearsay.db.tables import ForgottenMessage, Memory, RoomMember
from hearsay.jobs import every_minute
from hearsay.memory.extract import Facts, Summary, remember
from hearsay.memory.forget import Found
from tests.test_memory import MINA, facts


async def nothing_knows(visitor, fake, *words):
    """Look at everything the models are shown from now on, and everything that is stored."""
    fake.prompts.clear(), fake.asked.clear()
    await visitor.say("Odile", "What do you know about my family?")
    await visitor.leave("Odile")
    await visitor.say("Odile", "And now?")
    async with Session() as db:
        summaries = list(await db.scalars(select(RoomMember.summary)))
        notes = [note["text"] for held in await db.scalars(select(RoomMember.notes)) for note in held]
        memories = list(await db.scalars(select(Memory.text)))
    for place in [*fake.prompts, *[m for _, m in fake.asked], *summaries, *notes, *memories]:
        for word in words:
            assert word.lower() not in place.lower(), place


async def told(visitor, fake):
    fake.answers[Facts] = facts(MINA)
    fake.reply = "A vet called Mina. Noted."
    await visitor.say("Odile", "My sister Mina is a vet.")
    fake.reply = "Quite."
    await visitor.say("Odile", "The bins are full.")
    await visitor.leave("Odile")
    assert "Mina" in (await visitor.notebook("Odile"))["summary"]


async def test_the_fact_is_gone_everywhere(visitor, fake):
    await told(visitor, fake)
    await visitor.forget("Odile", "Mina")
    assert "bins" in (await visitor.notebook("Odile"))["summary"], "the rest of the chat is kept"
    await nothing_knows(visitor, fake, "Mina", "vet")


async def test_a_line_that_repeats_it_without_the_name_is_found_by_the_model(visitor, fake):
    fake.answers[Facts] = facts(MINA)
    await visitor.say("Odile", "My sister Mina is a vet.")
    fake.reply = "Someone in your family mends spaniels, then."
    await visitor.say("Odile", "Guess what I did today.")
    fake.reply = "Quite."
    await visitor.leave("Odile")
    fake.answers[Found] = lambda material: Found(
        numbers=[int(line[1:].split("]")[0]) for line in material.splitlines() if "spaniels" in line]
    )
    await visitor.forget("Odile", "Mina")
    await nothing_knows(visitor, fake, "Mina", "spaniels")


async def test_the_reply_to_a_forgotten_line_goes_even_if_the_model_misses_it(visitor, fake):
    fake.answers[Facts] = facts(MINA)
    fake.reply = "Then somebody mends the spaniels."
    await visitor.say("Odile", "My sister Mina is a vet.")
    fake.reply = "Quite."
    await visitor.say("Odile", "The bins are full.")
    await visitor.leave("Odile")
    await visitor.forget("Odile", "Mina")
    assert "bins" in (await visitor.notebook("Odile"))["summary"]
    await nothing_knows(visitor, fake, "Mina", "spaniels")


async def test_a_later_line_that_repeats_it_goes_even_if_the_model_misses_it(visitor, fake):
    """The first run of the evals found this. The fact has no name in it, and the character said it again days later."""
    fake.answers[Facts] = facts(("The neighbour was named after a racehorse.", "racehorse"))
    await visitor.say("Odile", "Believe it or not, I was named after a racehorse.")
    await visitor.say("Odile", "The bins are full.")
    await visitor.leave("Odile")
    fake.answers[Facts] = Facts(facts=[])
    fake.reply = "A racehorse. You told me that."
    await visitor.say("Odile", "Who was I named after?")
    fake.reply = "The piano upstairs is flat, and the strings are old."
    await visitor.say("Odile", "How is work?")
    fake.reply = "Quite."
    await visitor.forget("Odile", "racehorse")
    await nothing_knows(visitor, fake, "racehorse")
    assert "strings are old" in fake.prompts[0], "her other lines stay"


async def test_a_piano_tuner_does_not_forget_every_line_about_pianos(visitor, fake):
    fake.answers[Facts] = facts(("The neighbour plays the piano on Sundays.", "Sundays"))
    await visitor.say("Odile", "I play the piano on Sundays.")
    await visitor.say("Odile", "The bins are full.")
    await visitor.leave("Odile")
    fake.answers[Facts] = Facts(facts=[])
    fake.reply = "I tuned a piano in the north once. It was raining."
    await visitor.say("Odile", "How is work?")
    fake.reply = "Quite."
    await visitor.forget("Odile", "Sundays")
    await nothing_knows(visitor, fake, "Sundays")
    assert "a piano in the north" in fake.prompts[0]


async def test_it_works_with_no_model_at_all(visitor, fake):
    await told(visitor, fake)
    fake.down = True
    await visitor.forget("Odile", "Mina")
    book = await visitor.notebook("Odile")
    assert book == {
        "summary": "", "summary_pending": True, "memories": [], "courtyard": [], "courtyard_pending": False,
    }  # fmt: skip
    fake.down = False
    await every_minute()  # the job makes the new summary later
    assert "bins" in (await visitor.notebook("Odile"))["summary"]
    await nothing_knows(visitor, fake, "Mina", "vet")


async def test_forgetting_while_the_memory_job_is_reading(visitor, fake):
    await told(visitor, fake)
    await visitor.say("Odile", "Mina rang me today.")
    reading, carry_on = asyncio.Event(), asyncio.Event()
    find = facts(MINA)

    async def slow(material):
        reading.set()
        await carry_on.wait()
        return find(material)

    fake.answers[Facts] = slow
    job = asyncio.create_task(remember(await visitor.room("Odile"), visitor.ids["Odile"], chat_over=True))
    await reading.wait()
    await visitor.forget("Odile", "Mina")
    carry_on.set()
    await job
    assert (await visitor.notebook("Odile"))["memories"] == []
    await nothing_knows(visitor, fake, "Mina", "vet")


async def test_forgetting_while_a_reply_is_being_written(visitor, fake):
    await told(visitor, fake)
    writing, carry_on = asyncio.Event(), asyncio.Event()

    async def slow(_):
        writing.set()
        await carry_on.wait()
        return "Your sister mends animals."

    fake.reply = slow
    reply = asyncio.create_task(visitor.say("Odile", "Tell me something."))
    await writing.wait()
    await visitor.forget("Odile", "Mina")
    carry_on.set()
    [_, answered] = await reply
    async with Session() as db:
        assert await db.get(ForgottenMessage, (visitor.ids["Odile"], answered["id"]))
    fake.reply = "Quite."
    await nothing_knows(visitor, fake, "Mina", "mends animals")


async def test_another_memory_with_the_same_fact_goes_too(visitor, fake):
    fake.answers[Facts] = facts(MINA, ("Someone in the family treats horses for a living.", "horses"))
    await visitor.say("Odile", "My sister Mina is a vet.")
    await visitor.say("Odile", "She mostly sees horses.")
    await visitor.leave("Odile")
    fake.answers[Found] = lambda material: Found(
        numbers=[int(line[1:].split("]")[0]) for line in material.splitlines() if line[0:1] == "[" and "horses" in line]
    )
    result = await visitor.forget("Odile", "Mina")
    assert result == {"also_forgotten": ["Someone in the family treats horses for a living."]}
    await nothing_knows(visitor, fake, "Mina", "horses")


async def test_a_memory_that_goes_along_is_forgotten_just_as_fully(visitor, fake):
    """The evals found this. The model also picked "named after a racehorse" when the middle name was forgotten. It left
    the notebook, so nobody could forget it any more, but its messages stayed in every prompt."""
    fake.answers[Facts] = facts(MINA, ("The neighbour fell off a camel.", "camel"))
    fake.reply = "A camel. You never said why you were up there."
    await visitor.say("Odile", "I once fell off a camel.")
    fake.reply = "Stay away from camels, then."
    await visitor.say("Odile", "What should I do on my holiday?")
    fake.reply = "Quite."
    await visitor.say("Odile", "My sister Mina is a vet.")
    await visitor.leave("Odile")
    fake.answers[Found] = lambda material: Found(
        numbers=[
            int(line[1:].split("]")[0])
            for line in material.splitlines()
            if line[0:1] == "[" and "The neighbour fell" in line
        ]
    )
    assert (await visitor.forget("Odile", "Mina"))["also_forgotten"] == ["The neighbour fell off a camel."]
    await nothing_knows(visitor, fake, "Mina", "camel")


async def test_one_character_forgets_and_another_does_not(visitor, fake):
    fake.answers[Facts] = facts(MINA)
    for who in ("Odile", "Bram"):
        await visitor.say(who, "My sister Mina is a vet.")
        await visitor.leave(who)
    await visitor.forget("Odile", "Mina")
    assert len((await visitor.notebook("Bram"))["memories"]) == 1


async def test_forgetting_the_summary_hides_the_chats_behind_it(visitor, fake):
    fake.answers[Summary] = lambda m: Summary(summary="They talked about " + m)
    await visitor.say("Odile", "I am scared of geese.")
    await visitor.leave("Odile")
    assert "geese" in (await visitor.notebook("Odile"))["summary"]
    response = await visitor.http.delete(f"/api/characters/{visitor.ids['Odile']}/summary")
    assert response.status_code == 204
    await nothing_knows(visitor, fake, "geese")
