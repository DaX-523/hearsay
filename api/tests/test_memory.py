import re

from sqlalchemy import text

from hearsay.db.session import Session
from hearsay.jobs import every_minute, quiet_chats
from hearsay.memory.extract import Fact, Facts, remember
from hearsay.memory.recall import score
from tests.conftest import all_messages


def facts(*items):
    """A fake extractor: (fact, word) pairs. A fact is found when a message has the word."""

    def answer(material):
        found = []
        for fact, word in items:
            ids = [int(n) for n, line in re.findall(r"\[(\d+)\] (.*)", material) if word.lower() in line.lower()]
            if ids:
                found.append(Fact(text=fact, importance=6, message_ids=ids))
        return Facts(facts=found)

    return answer


MINA = ("The neighbour's sister Mina is a vet.", "Mina")


async def test_remembers_a_fact_from_an_earlier_chat(visitor, fake):
    fake.answers[Facts] = facts(MINA)
    await visitor.say("Odile", "My sister Mina is a vet.")
    await visitor.leave("Odile")
    await visitor.say("Odile", "What does my sister do?")
    prompt = fake.prompts[-1]
    assert "What you remember about the neighbour from flat 2B:\n- The neighbour's sister Mina is a vet." in prompt
    assert "My sister Mina is a vet." not in prompt.split("What does my sister do?")[1]


async def test_memories_belong_to_one_character(visitor, fake):
    fake.answers[Facts] = facts(MINA)
    await visitor.say("Odile", "My sister Mina is a vet.")
    await visitor.leave("Odile")
    await visitor.say("Bram", "What does my sister do?")
    assert "Mina" not in fake.prompts[-1]
    assert (await visitor.notebook("Bram"))["memories"] == []


async def test_nearly_the_same_fact_updates_the_old_one(visitor, fake):
    fake.answers[Facts] = facts(("The neighbour has a small brown dog called Pip at home now.", "Pip"))
    await visitor.say("Odile", "I have a dog called Pip.")
    await visitor.leave("Odile")
    fake.answers[Facts] = facts(("The neighbour has a small old brown dog called Pip at home now.", "Pip"))
    await visitor.say("Odile", "Pip is getting old.")
    await visitor.leave("Odile")
    [memory] = (await visitor.notebook("Odile"))["memories"]
    assert "old" in memory["text"]
    assert len(memory["sources"]) == 2


async def test_a_memory_never_comes_from_the_characters_own_line(visitor, fake):
    """This memory model believes everything it reads, and saves each line that it is shown."""
    fake.answers[Facts] = lambda material: Facts(
        facts=[
            Fact(text=line, importance=5, message_ids=[int(n)]) for n, line in re.findall(r"\[(\d+)\] (.*)", material)
        ]
    )
    fake.reply = "So your sister Mina lives in Leeds, with three dogs."
    await visitor.say("Odile", "My sister Mina is a vet.")
    await visitor.say("Odile", "Yes, she is.")
    await visitor.leave("Odile")
    [shown] = [material for schema, material in fake.asked if schema is Facts]
    assert "is a vet" in shown and "Leeds" not in shown and "dogs" not in shown
    memories = (await visitor.notebook("Odile"))["memories"]
    assert len(memories) == 2 and "Leeds" not in str(memories)
    async with Session() as db:
        senders = await db.scalars(
            text("SELECT DISTINCT sender FROM messages JOIN memories ON messages.id = ANY(source_ids)")
        )
        assert list(senders) == ["user"]


async def test_a_fact_needs_a_real_message_from_the_user(visitor, fake):
    [asked, answered] = await visitor.say("Odile", "Hello.")
    fake.answers[Facts] = Facts(
        facts=[
            Fact(text="Made up from nothing", importance=5, message_ids=[999999]),
            Fact(text="Only the character said it", importance=5, message_ids=[answered["id"]]),
            Fact(text="The user said it", importance=99, message_ids=[asked["id"], answered["id"], 999999]),
        ]
    )
    await visitor.leave("Odile")
    [memory] = (await visitor.notebook("Odile"))["memories"]
    assert memory["text"] == "The user said it"
    assert [s["id"] for s in memory["sources"]] == [asked["id"]]


async def test_long_chats_keep_at_least_20_lines_and_summarise_the_rest(visitor, fake):
    for i in range(25):
        await visitor.say("Odile", f"Line number {i}.")
    prompt = fake.prompts[-1]
    everything = [m.text for m in await all_messages(await visitor.room("Odile")) if m.sender == "user"]
    summary, recent = prompt.split("You are talking in private")
    assert "Summary of:" in summary
    for line in everything:  # nothing falls between the summary and the recent lines
        assert (line in summary) != (line in recent), line
    assert sum(line in recent for line in everything) + recent.count("Hello there.") >= 20


async def test_a_chat_that_goes_quiet_is_saved_by_the_job(visitor, fake):
    fake.answers[Facts] = facts(MINA)
    await visitor.say("Odile", "My sister Mina is a vet.")
    assert await quiet_chats() == []
    async with Session.begin() as db:
        await db.execute(text("UPDATE messages SET created = now() - interval '11 minutes'"))
    await every_minute()
    assert len((await visitor.notebook("Odile"))["memories"]) == 1
    assert await quiet_chats() == []


async def test_running_the_job_twice_saves_once(visitor, fake):
    fake.answers[Facts] = facts(MINA)
    await visitor.say("Odile", "My sister Mina is a vet.")
    room = await visitor.room("Odile")
    assert await remember(room, visitor.ids["Odile"], chat_over=True) == 1
    assert await remember(room, visitor.ids["Odile"], chat_over=True) == 0


def test_score_weights():
    assert abs(score(1, 0, 10) - 1) < 1e-9
    assert abs(score(0, 7, 0) - 0.1) < 1e-9  # recency halves in a week
    assert score(0.9, 30, 1) > score(0.2, 0, 10)
