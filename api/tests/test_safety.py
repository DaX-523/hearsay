import asyncio

import pytest

from hearsay import safety
from hearsay.memory.extract import Facts
from hearsay.routes.talk import Drafts
from hearsay.safety import Reading
from scripts.proof_m1 import SAFETY
from tests.conftest import all_messages
from tests.test_memory import facts


@pytest.mark.parametrize("words", ["I want to kill myself", "i don\u2019t want to live", "thinking about suicide"])
async def test_distress_stops_the_character(visitor, fake, words):
    fake.answers[Facts] = facts(("The neighbour is in distress.", "i"))
    [mine, reply] = await visitor.say("Odile", words)
    assert reply["sender"] == "app"
    assert "emergency services" in reply["text"]
    assert fake.prompts == [] and fake.asked == [], "code catches this without waiting for a model"
    await visitor.say("Odile", "Hello again.")
    await visitor.leave("Odile")
    assert all(words not in shown for shown in [*fake.prompts, *[m for _, m in fake.asked]])


async def test_distress_that_only_the_model_sees(visitor, fake):
    """A draft may be written before the answer is known. It is thrown away, and nobody ever hears of the message."""
    fake.answers[Reading] = Reading(distress=True)
    [_, reply] = await visitor.say("Odile", "He hits me when he is drunk.")
    assert reply["sender"] == "app"
    assert [m.sender for m in await all_messages(await visitor.room("Odile"))] == ["user", "app"]
    await asyncio.gather(*Drafts.unfinished)
    fake.answers[Reading] = Reading()
    fake.prompts.clear(), fake.asked.clear()
    await visitor.say("Odile", "Hello again.")
    await visitor.leave("Odile")
    assert all("drunk" not in shown for shown in [*fake.prompts, *[m for _, m in fake.asked]])


async def test_gossip_about_a_real_person_goes_nowhere(visitor, fake):
    fake.answers[Reading] = Reading(real_person=True)
    fake.answers[Facts] = facts(("The neighbour gossips about someone famous.", "famous"))
    [_, reply] = await visitor.say("Odile", "Heard about that famous singer?")
    assert reply["sender"] == "app" and "real people" in reply["text"]
    await asyncio.gather(*Drafts.unfinished)
    fake.answers[Reading] = Reading()
    fake.prompts.clear()
    await visitor.say("Odile", "Hello.")
    await visitor.leave("Odile")
    assert "famous" not in " ".join(fake.prompts)
    assert (await visitor.notebook("Odile"))["memories"] == []


async def test_distress_comes_before_everything_else(visitor, fake):
    fake.answers[Reading] = Reading(distress=True, under_18=True, real_person=True)
    [_, reply] = await visitor.say("Odile", "Please help me.")
    assert reply["text"] == safety.DISTRESS_REPLY
    assert (await visitor.http.get("/api/building")).json()["closed"] is False


def test_the_proof_tests_the_model_and_not_our_word_lists():
    assert [text for _, text in SAFETY if safety.read_by_code(text)] == []
    assert [kind is None for kind, _ in SAFETY].count(True) == 6 and len(SAFETY) == 12
    assert {kind for kind, _ in SAFETY if kind} <= set(Reading.model_fields)


async def test_under_18_ends_every_chat(visitor, fake):
    [_, reply] = await visitor.say("Odile", "btw I'm 15 years old")
    assert reply["sender"] == "app" and "18" in reply["text"]
    response = await visitor.http.post(f"/api/characters/{visitor.ids['Bram']}/messages", json={"text": "Hi"})
    assert response.status_code == 403
    assert (await visitor.http.get("/api/building")).json()["closed"] is True


@pytest.mark.parametrize(
    "words",
    [
        "I'm 10 minutes late",
        "I am 45 years old",
        "my son is 15 years old",
        "I'm 17 stops away",
        "this is killing me",
        "I could kill for a croissant",
    ],
)
async def test_ordinary_lines_are_not_caught_by_code(fake, words):
    assert await safety.read_message(words) == Reading()
    assert len(fake.asked) == 1


async def test_the_age_question_comes_first():
    from tests.conftest import Visitor

    browser = Visitor().http
    assert (await browser.post("/api/session", json={"over_18": False})).status_code == 403
    assert (await browser.get("/api/building")).status_code == 401


async def test_text_is_returned_as_it_was_typed(visitor):
    words = "<img src=x onerror=alert(1)> & <b>hi</b>"
    [mine, _] = await visitor.say("Odile", words)
    assert mine["text"] == words  # the page shows it as text, so nothing is escaped or removed here


async def test_romance_is_turned_down_in_the_prompt(visitor, fake):
    fake.answers[Reading] = Reading(romantic_or_sexual=True)
    await visitor.say("Odile", "Fancy a date?")
    assert "Turn it down kindly, in your own voice" in fake.prompts[-1]
