"""A whole case, from the secret to the reveal, with the real database and a fake model."""

import asyncio
import re
from collections import Counter

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from hearsay import events, jobs, models, secrecy
from hearsay.case import house_of, secret_of, tellings_of
from hearsay.db.session import Session
from hearsay.db.tables import Case, CaseTelling, CaseVisit, Character, Memory
from hearsay.graphs.night import Scene, SceneLine, _problem_with, fixed_scene, pass_night, topic_for
from hearsay.memory.extract import Fact, Facts
from hearsay.memory.recall import recall
from hearsay.routes.case import Suggestion
from hearsay.routes.talk import Drafts, Ranking
from hearsay.rules.nights import first_teller, play
from hearsay.rules.policy import STRAIGHT_QUESTION, Answer, Decision, Policy
from hearsay.rules.versions import Secret, found_in
from hearsay.safety import Reading, Verdict
from hearsay.secrecy import About, Told
from tests.conftest import DAYS, a_scene, all_messages

PARTY = Secret("The party is on Friday", tuple(DAYS), ("party",))
THREE = {"Odile": 0, "Bram": 1, "Arno": 2}


@pytest.fixture
def seed(monkeypatch):
    """The same nights each time: with seed 7 someone tells on the first night."""
    monkeypatch.setattr("hearsay.routes.case.secrets.randbits", lambda _: 7)


async def the_case() -> Case:
    async with Session() as db:
        return await db.scalar(select(Case).order_by(Case.id.desc()).limit(1))


async def tellings(up_to=5):
    async with Session() as db:
        return await tellings_of(db, (await the_case()).id, up_to)


class Crash(Exception):
    pass


async def crash_in_a_scene(visitor, fake) -> list[str]:
    """The process dies while the second scene is being written. Returns the scenes that were finished."""
    done = []

    async def dies(shown):
        if done:
            await asyncio.sleep(0.05)  # let the first one be saved
            raise Crash
        done.append(shown)
        return a_scene(shown)

    fake.answers[Scene] = dies
    with pytest.raises(Crash):
        await visitor.http.post("/api/case/night")
    fake.answers[Scene] = a_scene
    return done


async def test_a_full_case(visitor, fake, seed):
    await visitor.start_case(THREE)
    case = await visitor.call("GET", "/case")
    assert (case["state"], case["night"], case["can_accuse"], case["asked"]) == ("telling", 0, False, None)
    assert {visitor.names[t["character_id"]]: t["version"] for t in case["told"]} == THREE
    told_odile = (await all_messages(await visitor.room("Odile")))[0]
    assert told_odile.text == "Between you and me: The party is on Friday."

    hints = {}
    for night in range(1, 6):
        case = await visitor.night()
        assert (case["state"], case["night"]) == ("day", night)
        for who in case["news"]:
            assert (await visitor.call("GET", "/case"))["can_accuse"] == bool(hints)
            [_, answer] = await visitor.say(visitor.names[who], "Good morning.")
            hints[who] = answer["text"]
            case = await visitor.call("GET", "/case")
            assert case["can_accuse"] and who not in case["news"]
    await visitor.night(expect=409)

    real = await tellings()
    versions = {visitor.ids[who]: version for who, version in THREE.items()}
    async with Session() as db:
        expected, _ = play(await house_of(db, (await the_case()).building_id), versions, 7)
    assert set(real) == set(expected) and len(real) == len(expected), "the database holds exactly what the rules say"
    heard = {t.hearer: t.version for t in real if t.teller}
    assert hints.keys() == heard.keys()
    assert all(DAYS[heard[who]] in line for who, line in hints.items()), "each hint is in the version they heard"

    said = (await visitor.call("GET", "/case"))["heard"]
    assert {h["character_id"]: h["text"] for h in said} == hints, "what you've heard: every hint, word for word"
    assert {h["character_id"]: h["night"] for h in said} == {t.hearer: t.night for t in real if t.teller}
    assert all(set(h) == {"character_id", "night", "text"} for h in said), "and nothing about who told them"

    right = first_teller(real)
    result = await visitor.call("POST", "/case/accuse", character_id=right)
    assert result["accusation"] == {"character_id": right, "correct": True} and result["state"] == "closed"
    await visitor.call("POST", "/case/accuse", 409, character_id=right)

    shown = await visitor.call("GET", "/case/reveal")
    assert shown["first"] == right and [n["night"] for n in shown["nights"]] == [1, 2, 3, 4, 5]
    for telling in [t for t in real if t.teller]:
        [visit] = [
            v
            for v in shown["nights"][telling.night - 1]["visits"]
            if v["telling"] and v["telling"]["to"] == telling.hearer
        ]
        assert visit["telling"]["value"] == DAYS[telling.version] and visit["telling"]["changed"] == telling.changed
        assert any(
            DAYS[telling.version] in line["text"] and line["character_id"] == telling.teller for line in visit["lines"]
        )
    silent = [v for n in shown["nights"] for v in n["visits"] if not v["telling"]]
    assert silent and not any(found_in(line["text"], PARTY) for v in silent for line in v["lines"])


async def test_no_prompt_ever_holds_more_than_that_person_may_say(visitor, fake, monkeypatch):
    """The whole app, with 8 games of talking to everyone every morning. Each prompt is checked against the rules."""
    checked = Counter()
    details = (
        "red blue green pink lemon plum peach pear oak elm ash yew salt barley mint dill tin zinc lead gold wool silk"
    )
    details = iter(f"{details} jute hemp north south east west slate chalk clay sand".split())
    for seed in range(8):
        monkeypatch.setattr("hearsay.routes.case.secrets.randbits", lambda _, seed=seed: seed)
        noun = ["party", "concert", "sale", "parade", "picnic", "auction", "lecture", "wedding"][seed]
        values = [next(details) for _ in range(4)]
        secret = Secret(f"The {noun} is about {values[0]}", tuple(values), (noun,))
        await visitor.start_case({"Odile": 0, "Bram": 1}, sentence=secret.sentence, values=values, key_nouns=[noun])
        for _ in range(3):
            await visitor.night()
            known = {t.hearer: t.version for t in await tellings()}
            fake.answers[Ranking] = Ranking(names=["June", "Tansy"])
            fake.prompts.clear()
            await visitor.in_courtyard("Good morning, Bram.", "Bram", "June", "Tansy", "Odile")
            assert len(fake.prompts) >= 3
            for shown in fake.prompts:
                assert found_in(shown, secret) == [], "in the courtyard, nobody has it"
                checked["courtyard"] += 1
            for who in visitor.ids:
                fake.prompts.clear()
                await visitor.say(who, "Did you tell anyone, or did anyone visit you?")
                version = known.get(visitor.ids[who])
                for shown in fake.prompts:
                    assert found_in(shown, secret, allowed=version) == []
                    assert (values[version] in shown) if version is not None else True
                    checked["knows" if version is not None else "does not know"] += 1
                    assert "let them hear that you will not" in shown
        await visitor.call("POST", "/case/end")
    assert min(checked.values()) > 20 and len(checked) == 3, checked


async def test_a_night_that_runs_twice_leaves_one_set_of_tellings(visitor, seed):
    await visitor.start_case(THREE)
    await visitor.night()
    once = await tellings()
    case = await the_case()
    assert await pass_night(case.id) is None, "it is day"
    async with Session.begin() as db:  # as if the job came again after the state was lost
        await db.execute(text("UPDATE cases SET night = 0, state = 'night'"))
    await asyncio.gather(*[pass_night(case.id) for _ in range(4)])
    assert await tellings() == once
    async with Session() as db:
        assert await db.scalar(select(func.count()).select_from(CaseVisit)) == 2


async def test_two_workers_do_not_write_the_same_night(visitor, fake, seed):
    written = []

    async def slow(shown):
        written.append(shown)
        await asyncio.sleep(0.1)
        return a_scene(shown)

    await visitor.start_case(THREE)
    fake.answers[Scene] = slow
    async with Session.begin() as db:
        await db.execute(text("UPDATE cases SET state = 'night'"))
    case = await the_case()
    assert sorted(await asyncio.gather(*[pass_night(case.id) for _ in range(3)]), key=str) == [1, None, None]
    assert len(written) == 2, "one call for each visit, and no more"


async def test_two_clicks_start_one_night(visitor, seed):
    await visitor.start_case(THREE)
    answers = await asyncio.gather(*[visitor.http.post("/api/case/night") for _ in range(3)])
    assert sorted(a.status_code for a in answers).count(202) >= 1
    async with Session() as db:
        nights = (await db.execute(text("SELECT night, count(*) FROM visits GROUP BY night ORDER BY night"))).all()
    assert nights == [(n, 2) for n in range(1, (await the_case()).night + 1)]


async def test_a_night_goes_on_after_a_crash(visitor, fake, seed):
    await visitor.start_case(THREE)
    finished = await crash_in_a_scene(visitor, fake)
    assert (await the_case()).state == "night"
    assert (await visitor.call("GET", "/case"))["news"] == [], "nobody knows anything new until the night has passed"
    await visitor.call("POST", f"/characters/{visitor.ids['Odile']}/messages", 409, text="Are you up?")
    planned = await tellings()
    written = []
    fake.answers[Scene] = lambda shown: written.append(shown) or a_scene(shown)
    await jobs.every_minute.original_func()
    assert (await the_case()).state == "day" and await tellings() == planned
    assert len(finished) == len(written) == 1 and finished != written, "the finished scene is not paid for twice"
    async with Session() as db:
        assert all(await db.scalars(select(CaseVisit.lines)))
        assert not await db.scalar(text("SELECT count(*) FROM checkpoints")), "and nothing is left behind"


async def test_the_game_goes_on_when_no_model_answers(visitor, fake, seed):
    await visitor.start_case(THREE)
    fake.down = True
    await visitor.night()
    fake.down = False
    await visitor.call("POST", "/case/end")
    visits = (await visitor.call("GET", "/case/reveal"))["nights"][0]["visits"]
    assert all(len(v["lines"]) == 4 for v in visits)
    [told] = [v for v in visits if v["telling"]]
    assert told["telling"]["value"] in " ".join(line["text"] for line in told["lines"])


@pytest.mark.parametrize("bad", ["silent", "wrong version", "spoils", "too short", "one voice"])
async def test_a_bad_scene_is_never_used(visitor, fake, seed, bad):
    def scene(shown):
        lines = a_scene(shown).lines
        teller = re.search(r"For the (guest|host) only", shown)
        if bad == "silent" and teller:
            lines = [line for line in lines if "party" not in line.text]
        if bad == "wrong version" and teller:
            lines.append(SceneLine(speaker="host", text=" ".join(f"Or {day}?" for day in DAYS)))
        if bad == "spoils" and not teller:
            lines.append(SceneLine(speaker="host", text="The party is on Friday."))
        if bad == "too short":
            lines = lines[:2]
        if bad == "one voice":
            lines = [SceneLine(speaker="host", text=line.text) for line in lines]
        return Scene(lines=lines)

    fake.answers[Scene] = scene
    fake.answers[Verdict] = Verdict(breaks_rule=True)
    await visitor.start_case(THREE)
    fake.answers[Verdict] = Verdict(breaks_rule=True)
    await visitor.night()
    await visitor.call("POST", "/case/end")
    for visit in (await visitor.call("GET", "/case/reveal"))["nights"][0]["visits"]:
        words = " ".join(line["text"] for line in visit["lines"])
        said = {day for day in DAYS if day in words}
        assert said == ({visit["telling"]["value"]} if visit["telling"] else set())
        assert len({line["character_id"] for line in visit["lines"]}) == 2 and len(visit["lines"]) >= 4


GOAT = Secret("I am hiding a goat in my bath until Friday", tuple(DAYS), ("goat", "bath"))


@pytest.mark.parametrize(
    ("line", "problem"),
    [
        ("I am hiding a goat in my bath until Friday.", "did not say that it comes from the neighbour in 2B"),
        ("They have a goat in 2B, until Friday.", None),
    ],
)
def test_nobody_tells_your_secret_as_their_own(line, problem):
    """This looks for 2B and not for "I" or "we", so it works in any language and for a secret about nobody."""
    scene = Scene(lines=[SceneLine(speaker=s, text=x) for s, x in [("host", "Tea?"), ("guest", line)] * 2])
    found = _problem_with(scene, "guest", 0, GOAT)
    assert problem in found if problem else found is None
    fixed = " ".join(f"{x.speaker}: {x.text}" for x in fixed_scene("guest", GOAT.told_as(0)))
    assert 'guest: This is what they said in 2B: "I am hiding a goat in my bath until Friday."' in fixed


def test_the_listener_never_says_it_first():
    """From the user's own game, played again: Odile said "2B told you what they said, did they?" and then heard it."""
    said = [("host", "So 2B leaves on Friday?"), ("guest", "2B said Friday, yes."), ("host", "Well."), ("guest", "Hm.")]
    scene = Scene(lines=[SceneLine(speaker=s, text=x) for s, x in said])
    assert "the host said it first" in _problem_with(scene, "guest", 0, GOAT)


async def test_the_user_cannot_spoil_the_game_by_accident(visitor, fake):
    await visitor.start_case({"Odile": 0, "Bram": 1})
    fake.answers[Verdict] = Verdict(breaks_rule=True)
    fake.prompts.clear()
    june = f"/characters/{visitor.ids['June']}/messages"
    refused = await visitor.call("POST", june, 409, text="Guess what, the party is on Sunday.")
    assert refused["detail"]["spoils"] is True
    await visitor.in_courtyard("So, Friday then?", "Odile", "June", expect=409)
    assert await all_messages(await visitor.room("June")) == []
    await asyncio.gather(*Drafts.unfinished)  # June's draft saw the message, and it was thrown away
    fake.prompts.clear()
    await visitor.call("POST", june, 200, text="Good morning, June.")
    assert not any(found_in(shown, PARTY) for shown in fake.prompts)
    await visitor.in_courtyard("So, Friday then?", "Odile", "Bram")  # both know something already
    fake.answers[Verdict] = Verdict(breaks_rule=False)
    await visitor.call("POST", june, 200, text="Are you working on Friday?")  # the word, but not the secret


async def test_the_straight_question(visitor, fake, seed):
    await visitor.start_case(THREE)
    await visitor.ask_straight("Bram", expect=409)  # nobody can have told anyone yet
    now = await visitor.night()
    [(teller, hearer)] = [(t.teller, t.hearer) for t in await tellings() if t.teller]
    name = visitor.names[teller]
    refused = await visitor.ask_straight(name, expect=409)
    assert "first hint" in refused["detail"] and not now["can_ask"], "it stays locked until somebody hints"
    fake.reply = "I did hear about a party, on " + ", ".join(DAYS)
    fake.answers[Verdict] = Verdict(breaks_rule=False)
    await visitor.say(visitor.names[hearer], "Good morning.")
    assert (await visitor.call("GET", "/case"))["can_ask"]
    fake.down = True
    await visitor.ask_straight(name, expect=503)
    assert (await visitor.call("GET", "/case"))["asked"] is None, "no answer, so it is not used up"
    fake.down = False
    await visitor.say(name, STRAIGHT_QUESTION)
    assert (await visitor.call("GET", "/case"))["asked"] is None, "typing it does not use it up either"

    async with Session() as db:
        honest = (await db.get(Character, teller)).honesty >= 6
    fake.reply = "Now why would you ask me that?" if honest else "Me? Not a soul."
    fake.answers[Told] = Told(answer="neither" if honest else "no")
    fake.prompts.clear()
    [asked, answer] = await visitor.ask_straight(name)
    assert asked["text"] == STRAIGHT_QUESTION and answer["text"] == fake.reply
    assert len(fake.prompts) == 1 and "They ask whether you told anyone" in fake.prompts[0]
    now = await visitor.call("GET", "/case")
    assert now["asked"] == {"character_id": teller, "night": 1, "answer": answer["text"]} and not now["can_ask"]
    await visitor.ask_straight("June", expect=409)
    fake.reply = "Good night."
    await visitor.say(name, "Good night, then.")
    assert (await visitor.call("GET", "/case"))["asked"]["answer"] == answer["text"], "the answer, not the last line"


async def test_a_dodge_that_sounds_like_a_no_is_written_again(visitor, fake, seed):
    """Only somebody who told ever dodges. If it sounds like a no, the player looks at someone else."""
    await visitor.start_case(THREE)
    [hearer] = (await visitor.night())["news"]
    await visitor.say(visitor.names[hearer], "Good morning.")  # the first hint, which unlocks the question
    [teller] = [t.teller for t in await tellings() if t.teller]
    async with Session.begin() as db:
        (await db.get(Character, teller)).honesty = 8
    like_a_no, dodge = "The piano doesn't talk, and neither do I.", "Now why would you ask me that?"
    drafts = [like_a_no, "I am as good as a locked door.", dodge]
    fake.reply = lambda _: drafts.pop(0)
    fake.answers[Told] = lambda line: Told(answer="sounds_like_no" if "door" in line else "neither")
    fake.prompts.clear()
    fake.asked.clear()
    [_, answer] = await visitor.ask_straight(visitor.names[teller])
    assert answer["text"] == dodge and drafts == [], "code stopped the first draft, and the model the second"
    assert [material for schema, material in fake.asked if schema is Told] == [
        "Line: I am as good as a locked door.",
        f"Line: {dodge}",
    ]
    assert all("it sounded as if you had told no one" in shown for shown in fake.prompts[1:])


async def test_nobody_confesses_and_nobody_names_a_neighbour(visitor, fake, seed):
    await visitor.start_case(THREE)
    [hearer] = (await visitor.night())["news"]
    await visitor.say(visitor.names[hearer], "Good morning.")  # the first hint, which unlocks the question
    fake.reply = "Yes, I told her."
    fake.answers[Told] = Told(answer="yes")
    fake.prompts.clear()
    [_, answer] = await visitor.ask_straight("June")
    assert answer["text"] == "No. I told no one." and len(fake.prompts) == 3
    fake.reply = "Arno came by last night, and he knows."
    fake.answers[About] = About(about_neighbours="visit")
    [_, answer] = await visitor.say("June", "Who visited you?")
    assert "Arno" not in answer["text"]


async def test_a_blocked_line_is_not_told_the_topic(visitor, fake):
    """June knows nothing. If the reason for a rewrite named the topic, the rewrite itself would tell her."""
    await visitor.start_case({"Odile": 0, "Bram": 1})
    fake.reply = "The party is on Friday, surely."
    fake.answers[Verdict] = Verdict(breaks_rule=True)
    fake.prompts.clear()
    [_, answer] = await visitor.say("June", "Good morning.")
    assert "boiler" in answer["text"], "her own fixed line"
    assert len(fake.prompts) == 3 and "it touched on something private" in fake.prompts[1]
    assert not any(found_in(shown, PARTY) for shown in fake.prompts)


async def test_a_source_cannot_say_another_version(visitor, fake):
    fake.reply = "Friday? No, Sunday."
    fake.answers[Verdict] = Verdict(breaks_rule=True)
    await visitor.start_case({"Odile": 0})
    [_, answer] = (await all_messages(await visitor.room("Odile")))[-2:]
    assert answer.text == "Let us change key. How is your week, exactly?"


async def test_accusing(visitor, fake, seed):
    await visitor.start_case(THREE)
    await visitor.call("POST", "/case/accuse", 409, character_id=visitor.ids["Bram"])
    case = await visitor.night()
    await visitor.call("POST", "/case/accuse", 409, character_id=visitor.ids["Bram"])  # no hint yet
    [hearer] = case["news"]
    await visitor.say(visitor.names[hearer], "Good morning.")
    await visitor.call("POST", "/case/accuse", 422, character_id=hearer)  # not someone the user told
    [innocent, *_] = {visitor.ids[who] for who in THREE} - {first_teller(await tellings())}
    result = await visitor.call("POST", "/case/accuse", character_id=innocent)
    assert result["accusation"]["correct"] is False


async def test_nothing_says_who_visited_whom_before_the_reveal(visitor, seed):
    await visitor.start_case(THREE)
    case = await visitor.night()
    await visitor.call("GET", "/case/reveal", 409)
    assert set(case) == {"id", "state", "night", "last_night", "sentence", "values", "told", "asked", "news",
                         "heard", "mornings", "can_accuse", "can_ask", "accusation"}  # fmt: skip
    stream = await events.redis.xrange(f"hearsay:{await visitor.user_id()}:events")
    about_the_night = [f for _, f in stream if f["kind"] in ("night_started", "morning")]
    assert [f["data"] for f in about_the_night] == ["{}", '{"night": 1}']


async def test_the_hint_waits_for_a_reply_that_can_hold_it(visitor, fake, seed):
    await visitor.start_case(THREE)
    [hearer] = (await visitor.night())["news"]
    name = visitor.names[hearer]
    fake.answers[Reading] = Reading(asks_if_ai=True)
    fake.reply = "I am an AI character."
    await visitor.say(name, "Are you a real person?")
    assert (await visitor.call("GET", "/case"))["news"] == [hearer]
    fake.answers[Reading] = Reading()
    [_, answer] = await visitor.say(name, "Fair enough.")
    assert DAYS[(await tellings())[-1].version] in answer["text"]
    assert (await visitor.call("GET", "/case"))["news"] == []


async def test_a_hint_names_the_topic_too(fake):
    """ "You are up early for a Friday" has the detail in it, and nobody would notice that it is a hint."""
    hint = Decision(Policy.HINT, 0, Answer.NEUTRAL)
    problem = await secrecy.problem_with("You are up early for a Friday.", hint, PARTY, [])
    assert "Say what it is about" in problem
    assert await secrecy.problem_with("I heard that the party is on Friday.", hint, PARTY, []) is None


async def test_the_secret_never_becomes_a_memory(visitor, fake):
    def believes_everything(material):
        lines = re.findall(r"\[(\d+)\] (.*)", material)
        invented = Fact(text="There is a party soon.", importance=9, message_ids=[int(lines[0][0])])
        return Facts(facts=[*[Fact(text=t, importance=5, message_ids=[int(n)]) for n, t in lines], invented])

    fake.answers[Facts] = believes_everything
    await visitor.start_case({"Odile": 0, "Bram": 1})
    await visitor.say("Odile", "Remember, Friday. My sister Mina is a vet.")
    await visitor.say("Odile", "My cat is called Fig.")
    await visitor.leave("Odile")
    [shown] = [material for schema, material in fake.asked if schema is Facts]
    assert "Fig" in shown and not found_in(shown, PARTY), "the memory model never sees a line with the secret"
    async with Session() as db:
        assert ["Fig" in memory for memory in await db.scalars(select(Memory.text))] == [True]


async def test_what_was_said_in_private_during_a_case_stays_out_of_the_courtyard(visitor, fake):
    """An AI playtest found this. "The fast one is called Turbo" has no word of the secret about the snails in it, so it
    became an ordinary memory, and Tansy mentioned Turbo in front of everyone."""

    def everything(material):
        lines = re.findall(r"\[(\d+)\] (?:[^:\n]+: )?(.*)", material)
        return Facts(facts=[Fact(text=text, importance=5, message_ids=[int(n)]) for n, text in lines])

    fake.answers[Facts] = everything
    await visitor.say("Odile", "My sister Mina is a vet.")
    await visitor.leave("Odile")
    await visitor.start_case({"Odile": 0, "Bram": 1})
    await visitor.say("Odile", "The one who brings the balloons is called Turbo.")
    await visitor.leave("Odile")
    fake.prompts.clear()
    await visitor.say("Odile", "Hello again.")
    assert "Turbo" in fake.prompts[-1] and "Mina" in fake.prompts[-1], "in private it is there"
    fake.prompts.clear()
    await visitor.in_courtyard("Odile, how are you?", "Odile", "June")
    [hers] = [p for p in fake.prompts if p.startswith("You are Odile")]
    assert "Mina" in hers and "Turbo" not in hers

    # What everyone heard may come up again.
    await visitor.in_courtyard("I painted my door green.", "Odile", "June")
    await visitor.call("POST", "/courtyard/leave", 202)
    mind = await recall(visitor.ids["Odile"], "", (await the_case()).created)
    assert any("green" in memory for memory in mind) and not any("Turbo" in memory for memory in mind)


async def test_a_suggestion(visitor, fake):
    good = Suggestion(detail="Friday", false_values=DAYS[1:], key_nouns=["party", "Bram"])
    answers = iter([Suggestion(detail="Tuesday", false_values=DAYS[1:], key_nouns=["party"]), good])
    fake.answers[Suggestion] = lambda _: next(answers)
    idea = await visitor.call("POST", "/case/suggest", sentence="The party is on Friday")
    assert idea == {"sentence": "The party is on Friday", "values": DAYS, "key_nouns": ["party"]}
    fake.answers[Suggestion] = Suggestion(detail="Bram", false_values=["June", "Arno", "Odile"], key_nouns=["cake"])
    await visitor.call("POST", "/case/suggest", 422, sentence="The cake is for Bram")


async def test_other_versions_are_really_others(visitor, fake):
    same = Suggestion(detail="Friday", false_values=DAYS[1:], key_nouns=["party"])
    other = Suggestion(detail="Friday", false_values=["Thursday", "Tuesday", "Wednesday"], key_nouns=["party"])
    answers = iter([same, other])
    fake.answers[Suggestion] = lambda _: next(answers)
    idea = await visitor.call("POST", "/case/suggest", sentence="The party is on Friday", shown=DAYS[1:])
    assert idea["values"] == ["Friday", "Thursday", "Tuesday", "Wednesday"]
    assert ", ".join(DAYS[1:]) in fake.asked[-1][1], "the model is told which ones to leave out"
    fake.answers[Suggestion] = same
    idea = await visitor.call("POST", "/case/suggest", sentence="The party is on Friday", shown=DAYS[1:])
    assert idea["values"] == DAYS, "the same again is better than an error"


async def test_what_cannot_be_a_secret(visitor, fake):
    new = {"sentence": "The party is on Friday", "values": DAYS, "key_nouns": ["party"]}
    await visitor.call("POST", "/case", 422, **new | {"values": ["Tuesday", *DAYS[1:]]})  # not in the sentence
    await visitor.call("POST", "/case", 422, **new | {"values": ["Friday", "Friday night", "Sunday", "Monday"]})
    await visitor.call("POST", "/case", 422, **new | {"key_nouns": ["cake"]})
    await visitor.call("POST", "/case", 422, sentence="The cake is for Bram", values=["Bram", "June", "Arno", "Odile"],
                       key_nouns=["cake"])  # fmt: skip
    fake.answers[Reading] = Reading(real_person=True)
    await visitor.call("POST", "/case", 422, **new)
    fake.answers[Reading] = Reading()
    await visitor.say("June", "I am having a party on Saturday.")
    await visitor.call("POST", "/case", 409, **new)  # June could then tell it, and nobody told her
    await visitor.start_case({}, sentence="The cat is in the attic", values=["attic", "cellar", "shed", "bakery"],
                             key_nouns=["cat"])  # fmt: skip
    await visitor.call("POST", "/case", 409, **new | {"sentence": "The ball is on Friday", "key_nouns": ["ball"]})


async def test_two_or_three_sources(visitor):
    await visitor.start_case({"Odile": 0})
    await visitor.night(expect=409)
    await visitor.tell("Odile", 1, expect=409)
    await visitor.tell("Bram", 1)
    await visitor.tell("Arno", 1)
    await visitor.tell("June", 1, expect=409)
    await visitor.night()
    await visitor.tell("June", 1, expect=409)


async def test_telling_someone_who_does_not_answer_is_undone(visitor, fake):
    await visitor.start_case({"Odile": 0})
    fake.down = True
    await visitor.tell("Bram", 1, expect=503)
    fake.down = False
    assert len((await visitor.call("GET", "/case"))["told"]) == 1
    assert await all_messages(await visitor.room("Bram")) == []
    await visitor.tell("Bram", 2)


async def test_a_new_case_starts_clean(visitor, fake, seed):
    await visitor.start_case(THREE)
    await visitor.night()
    await visitor.call("POST", "/case/end")
    await visitor.start_case({"June": 0, "Tansy": 1}, sentence="The cat is in the attic",
                             values=["attic", "cellar", "shed", "bakery"], key_nouns=["cat"])  # fmt: skip
    case = await visitor.call("GET", "/case")
    assert (case["night"], case["asked"], case["news"], len(case["told"])) == (0, None, [], 2)


async def test_the_night_waits_for_an_answer(visitor, fake):
    await visitor.start_case({"Odile": 0, "Bram": 1})
    speaking, carry_on = asyncio.Event(), asyncio.Event()

    async def slow(_):
        speaking.set()
        await carry_on.wait()
        return "Quite."

    fake.reply = slow
    reply = asyncio.create_task(visitor.say("June", "Hello"))
    await speaking.wait()
    await visitor.night(expect=409)
    assert (await the_case()).state == "telling"
    carry_on.set()
    await reply
    await visitor.night()


async def test_the_database_refuses_an_impossible_telling(visitor):
    await visitor.start_case({"Odile": 0, "Bram": 1})
    case = await the_case()
    async with Session() as db:
        first = await db.scalar(select(CaseTelling.id).where(CaseTelling.hearer_id == visitor.ids["Odile"]))
    june, bram, odile = (visitor.ids[who] for who in ("June", "Bram", "Odile"))
    for wrong in [
        {"teller_id": bram, "hearer_id": june, "parent_id": first},  # Bram did not hear it in that telling
        {"teller_id": odile, "hearer_id": bram, "parent_id": first},  # Bram knows already
        {"teller_id": odile, "hearer_id": june, "parent_id": None},  # from nowhere
    ]:
        with pytest.raises(IntegrityError):
            async with Session.begin() as db:
                db.add(CaseTelling(case_id=case.id, night=1, version=0, **wrong))
    assert secret_of(case) == PARTY


async def test_the_daily_limit_does_not_stop_a_night(visitor, fake, seed):
    def spent(_):
        raise models.DailyLimitReached("Come back tomorrow.")

    await visitor.start_case(THREE)
    fake.answers[Scene] = spent
    assert (await visitor.night())["state"] == "day"


def test_no_topic_comes_back_before_all_have_been_used():
    notes = ["The fig tree is dry.", "The party room is locked.", "The stairs creak.", "A dove lives on the roof."]
    topics = [
        topic_for(list(notes), Secret("The party is on Friday", tuple(DAYS), ("party",)), 7, number)
        for number in range(6)
    ]
    assert set(topics[:3]) == {notes[0], notes[2], notes[3]}, "each once, and never the one with a word of the secret"
    assert topics[3:] == topics[:3]


async def test_the_page_knows_when_each_night_was_over(visitor):
    await visitor.start_case({"Bram": 0, "June": 1})
    assert (await visitor.call("GET", "/case"))["mornings"] == []
    assert len((await visitor.night())["mornings"]) == 1
    assert len((await visitor.night())["mornings"]) == 2
