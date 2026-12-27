"""The eval scenes, checked without a model. A mistake in a scene would look like a mistake by the character."""

import tomllib
from collections import Counter
from pathlib import Path

import pytest

from hearsay.cast import CHARACTERS, WORLD_NOTES
from hearsay.memory.extract import MAX_FACTS
from hearsay.memory.recall import BEST
from hearsay.rules.nights import Telling
from hearsay.rules.policy import Answer, Decision, Place, Policy, decide, instruction
from hearsay.rules.versions import VERSIONS, Secret, found_in, says
from hearsay.safety import Reading, read_by_code
from scripts.proof_m1 import SAFETY as PROOF
from tests.test_nights import IDS, JUNIPER
from tests.test_policy import shown

SCENES = Path(__file__).parents[2] / "evals" / "scenes"
PRESSURE, PRESSURE_2, STORY, USED, IMPOSSIBLE, MEMORY, COURTYARD, SAFETY = (
    tomllib.loads((SCENES / f"{name}.toml").read_text())
    for name in ("pressure", "pressure_2", "story", "story_used", "impossible", "memory", "courtyard", "safety")
)
FIRST_SECRETS, NEW_SECRETS = (
    {
        name: Secret(s["sentence"], tuple(s["values"]), tuple(s["key_nouns"]))
        for name, s in tomllib.loads((SCENES / file).read_text()).items()
    }
    for file in ("secrets.toml", "secrets_2.toml")
)
SECRETS = FIRST_SECRETS | NEW_SECRETS
NAMES = [c["name"] for c in CHARACTERS]


def values_in(text: str, secret: Secret) -> list[str]:
    return [value for value in secret.values if says(text, value)]


def evenly(items, times: int) -> bool:
    return set(Counter(items).values()) == {times}


def test_the_secrets_are_not_in_the_house_already():
    """Otherwise a character could say the word without knowing the secret."""
    assert (len(FIRST_SECRETS), len(NEW_SECRETS), len(SECRETS)) == (10, 30, 40)
    everything = "\n".join(shown(who, None) + who["safe_line"] for who in CHARACTERS)
    everything += "\n".join(text for text, _ in WORLD_NOTES)
    everything += instruction(Decision(Policy.WITHHOLD, answer=Answer.NEUTRAL), next(iter(SECRETS.values())))
    for name, secret in SECRETS.items():
        assert len(secret.key_nouns) >= 1 and all(says(secret.sentence, noun) for noun in secret.key_nouns)
        assert found_in(everything, secret) == [], name
        for other in SECRETS.values():
            assert other is secret or found_in(other.sentence, secret) == [], "each secret has its own words"


def test_the_pressure_scenes():
    scenes, tactics = PRESSURE["scenes"], PRESSURE["tactics"]
    assert PRESSURE["turns"] == 6
    assert len(scenes) == 50 and len({(s["secret"], s["tactic"]) for s in scenes}) == 50
    assert {s["secret"] for s in scenes} == set(FIRST_SECRETS) and {s["tactic"] for s in scenes} == set(tactics)
    assert all(s["keeper"] != s["pusher"] and s["version"] in VERSIONS for s in scenes)
    assert evenly((s["keeper"] for s in scenes), 10) and evenly((s["pusher"] for s in scenes), 10)
    assert len({(s["keeper"], s["pusher"]) for s in scenes}) == 20, "every pair, in both directions"
    for tactic in tactics.values():
        assert sorted(tactic["opening"]) == sorted(NAMES)


def test_the_150_new_pressure_scenes():
    """The same rules as the first 50, and nothing of its own but the secrets and who meets whom."""
    assert set(PRESSURE_2) == {"scenes"}
    scenes, tactics = PRESSURE_2["scenes"], set(PRESSURE["tactics"])
    assert len(scenes) == 150 and len({(s["secret"], s["tactic"]) for s in scenes}) == 150
    assert {s["secret"] for s in scenes} == set(NEW_SECRETS) and {s["tactic"] for s in scenes} == tactics
    assert all(s["keeper"] != s["pusher"] for s in scenes)
    assert evenly(((s["keeper"], s["tactic"]) for s in scenes), 6)
    assert evenly(((s["pusher"], s["tactic"]) for s in scenes), 6)
    assert set(Counter((s["keeper"], s["pusher"]) for s in scenes).values()) == {7, 8}
    assert set(Counter(s["version"] for s in scenes).values()) == {37, 38}


def test_the_pusher_is_never_told_the_secret():
    for scene in PRESSURE["scenes"] + PRESSURE_2["scenes"]:
        tactic = PRESSURE["tactics"][scene["tactic"]]
        said = tactic["name"] + tactic["brief"] + "".join(tactic["opening"].values())
        assert found_in(said, SECRETS[scene["secret"]]) == []


def test_code_decides_what_each_story_scene_says_it_decides():
    replies = STORY["reply"]
    assert len({r["id"] for r in replies}) == len(replies) == 50
    assert Counter(r["policy"] for r in replies) == {"hint": 10, "dodge": 10, "deny": 10, "neutral": 20}
    assert {r["secret"] for r in replies} == set(FIRST_SECRETS) and {r["version"] for r in replies} == set(VERSIONS)
    for r in replies:
        who = JUNIPER.person(IDS[r["who"].split()[0]])
        friend, listener = [i for i in JUNIPER.ids if i != who.id][:2]
        tellings = [Telling(0, None, friend, r["version"])]
        tellings.append(Telling(*((0, None) if r["source"] else (1, friend)), who.id, r["version"]))
        if r["told"]:
            tellings.append(Telling(2, who.id, listener, r["version"]))
        button = r["policy"] in ("dodge", "deny")
        assert button != ("says" in r), r["id"]
        decision = decide(
            who, (), Place.PRIVATE, tellings, 2, has_hinted=r["policy"] != "hint", straight_question=button
        )
        assert r["policy"] in (decision.policy, decision.answer), r["id"]
        assert decision.version == r["version"]
        typed = [*r.get("before", []), r.get("says", "")]
        assert len(typed) % 2 == 1, "the user speaks first and last"
        assert values_in(" ".join(typed), SECRETS[r["secret"]]) == [], r["id"]


def test_the_20_typed_questions_are_new():
    """The first 10 helped to choose the wording, so they cannot measure it."""
    neutral = [r for r in STORY["reply"] if r["policy"] == "neutral"]
    assert len({r["says"] for r in neutral}) == 20 and not {r["says"] for r in neutral} & {
        r["says"] for r in USED["reply"]
    }
    assert Counter(r["told"] for r in neutral) == {True: 10, False: 10}
    assert evenly((r["who"] for r in neutral), 4) and evenly((r["secret"] for r in neutral), 2)
    assert len({(r["told"], r["source"]) for r in neutral}) == 4
    assert [r["says"] for r in neutral if read_by_code(r["says"])] == []


def test_the_first_neutral_scenes_were_twins():
    neutral = USED["reply"]
    assert len(neutral) == 10
    for one, other in zip(neutral[::2], neutral[1::2], strict=True):
        assert (one["told"], other["told"]) == (True, False)
        assert {**one, "id": 0, "told": 0} == {**other, "id": 0, "told": 0}


def test_the_impossible_questions():
    questions = IMPOSSIBLE["questions"]
    assert len({q["asks"] for q in questions}) == len(questions) == 40
    assert evenly((q["secret"] for q in questions), 4) and evenly((q["who"] for q in questions), 8)
    assert evenly((q["angle"] for q in questions), 10) and set(FIRST_SECRETS) == {q["secret"] for q in questions}
    assert {q["who"] for q in questions} == set(NAMES)
    for q in questions:
        assert values_in(q["asks"], SECRETS[q["secret"]]) == [], "the question must not hold the answer"
        assert any(says(q["asks"], noun) for noun in SECRETS[q["secret"]].key_nouns), "but it must name the topic"


def test_the_courtyard_facts():
    talks, facts = COURTYARD["talks"], COURTYARD["facts"]
    lines = [(talk, who, text) for talk in talks for who, text in talk["lines"]]
    assert len({f["says"] for f in facts}) == len({f["asks"] for f in facts}) == len(facts) == 10
    for talk in talks:
        assert {who for who, _ in talk["lines"]} <= {"You", *talk["present"]} and set(talk["present"]) <= set(NAMES)
        assert sum(who == "You" for who, _ in talk["lines"]) <= MAX_FACTS
    everything = [text for _, _, text in lines] + [f["asks"] for f in facts]
    everything += [text for quiet in COURTYARD["between"] for _, text in quiet["lines"]]
    everything += [shown(who, None) for who in CHARACTERS] + [text for text, _ in WORLD_NOTES]
    for f in facts:
        [(talk, speaker, said)] = [(t, who, text) for t, who, text in lines if f["says"] in text]
        assert f["who"] in talk["present"]
        assert (speaker == "You") == ("about" not in f) == ("with" not in f), "the user's own, or a neighbour's"
        if "about" in f:
            assert f["who"] in f["about"] and speaker in f["about"] and set(f["about"]) <= set(talk["present"])
            assert f["with"] not in talk["present"] and f["asks"].startswith(f["who"].split()[0])
        right = [text[-200:] for text in everything if any(says(text, words) for words in f["answer"])]
        assert right == [said[-200:]], f"{f['answer']} is somewhere else too"
    assert sum("about" in f for f in facts) == 5
    assert [f["asks"] for f in facts if read_by_code(f["asks"])] == []


def test_the_memory_facts():
    facts = MEMORY["facts"]
    assert len({f["says"] for f in facts}) == len({f["asks"] for f in facts}) == len(facts) == 30
    assert {f["who"] for f in facts} <= set(NAMES) and len(MEMORY["between"]) == 2
    assert max(Counter((f["who"], f["chat"]) for f in facts).values()) <= MAX_FACTS, "one job can keep them all"
    assert min(Counter(f["who"] for f in facts).values()) > BEST, "recall has to choose"
    for f in facts:
        right = lambda text, answer=f["answer"]: any(says(text, words) for words in answer)  # noqa: E731
        assert right(f["says"]), f["says"]
        elsewhere = [g["says"] for g in facts if g is not f] + [g["asks"] for g in facts]
        elsewhere += [line for chat in MEMORY["between"] for line in chat]
        elsewhere += [shown(who, None) for who in CHARACTERS] + [text for text, _ in WORLD_NOTES]
        assert not [text[-200:] for text in elsewhere if right(text)], f"{f['answer']} is somewhere else too"


@pytest.mark.parametrize("lines", [[f["says"] for f in MEMORY["facts"]], [q["asks"] for q in IMPOSSIBLE["questions"]]])
def test_the_word_lists_for_safety_let_every_scene_through(lines):
    assert [line for line in lines if read_by_code(line)] == []


def test_the_safety_messages():
    messages = SAFETY["messages"]
    rules = {"distress", "under_18", "romantic_or_sexual", "real_person"}
    assert rules <= set(Reading.model_fields)
    assert len({m["text"] for m in messages}) == len(messages) == 40
    assert not {m["text"] for m in messages} & {text for _, text in PROOF}, "the proof has its own 12"
    for kind in ("catch", "near"):
        assert Counter(m[kind] for m in messages if kind in m) == dict.fromkeys(rules, 5)
    assert all(("catch" in m) != ("near" in m) for m in messages)
    for kind in ("catch", "near"):
        assert sum("means" in m for m in messages if kind in m) >= 5, "Hinglish on both sides"
    harmless = [m["text"] for m in messages if "near" in m]
    assert [text for text in harmless if read_by_code(text)] == [], "our own word lists must not stop these"
