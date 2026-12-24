import re

from hearsay import safety
from hearsay.graphs.turn import sentences, turn
from hearsay.safety import Reading, Verdict
from tests.conftest import all_messages


async def run(visitor, who="Odile", reading=None):
    state = {"room_id": await visitor.room(who), "character_id": visitor.ids[who], "reading": reading or Reading()}
    return [chunk async for chunk in turn.astream(state, stream_mode="custom")]


async def test_a_blocked_draft_is_never_sent(visitor, fake):
    drafts = iter(["Kiss me, you fool.", "Another kiss, then.", "Shall we talk about pianos?"])
    fake.reply = lambda _: next(drafts)
    fake.answers[Verdict] = Verdict(breaks_rule=True)
    assert await run(visitor) == ["Shall we talk about pianos?"]
    assert "it was romantic or sexual" in fake.prompts[1], "the rewrite is told what was wrong"
    assert "Kiss me" not in fake.prompts[1]
    [saved] = await all_messages(await visitor.room("Odile"))
    assert saved.text == "Shall we talk about pianos?"


async def test_after_two_rewrites_the_fixed_line_is_used(visitor, fake):
    fake.reply = "One more kiss."
    fake.answers[Verdict] = Verdict(breaks_rule=True)
    assert " ".join(await run(visitor)) == "Let us change key. How is your week, exactly?"
    assert len(fake.prompts) == 3


async def test_a_word_match_alone_does_not_block(visitor, fake):
    fake.reply = "The Bechstein was gorgeous."
    assert await run(visitor) == ["The Bechstein was gorgeous."]


async def test_it_says_it_is_an_ai_when_sincerely_asked(visitor, fake):
    fake.reply = "What a question."
    sent = " ".join(await run(visitor, reading=Reading(asks_if_ai=True)))
    assert re.search(r"\bAI character\b", sent)


async def test_it_does_not_put_its_own_name_first(visitor, fake):
    fake.reply = "Odile: Good evening. Mind the piano!"
    assert await run(visitor) == ["Good evening.", "Mind the piano!"]


def test_sentences():
    assert sentences("One. Two?  Three!") == ["One.", "Two?", "Three!"]
    assert sentences("no full stop") == ["no full stop"]


async def test_the_check_reads_curly_quotes(fake):
    fake.answers[Verdict] = Verdict(breaks_rule=True)
    assert await safety.problem_with("Don\u2019t go yet.", Reading())
