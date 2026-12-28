"""The recorded case for the public demo: is it fair, does it follow the rules, and is nothing private in it?"""

import json
import re
from pathlib import Path

import pytest
from evals.report import newest

from hearsay.cast import CHARACTERS
from hearsay.config import settings
from hearsay.rules.nights import Telling, first_teller
from hearsay.rules.policy import Answer, Place, decide
from hearsay.rules.versions import says
from hearsay.secrecy import sounds_like_no
from tests.best_player import accuse, odds
from tests.test_nights import IDS, JUNIPER

ROOT = Path(__file__).parents[2]
DEMO = ROOT / "demo"
CASE, REVEAL = (json.loads((DEMO / f"{name}.json").read_text()) for name in ("case", "reveal"))
PEOPLE = {c["id"]: c["name"].split()[0] for c in CASE["building"]["characters"]}
MINE = {i: IDS[name] for i, name in PEOPLE.items()}  # the recording's numbers to the numbers in the other tests
VERSIONS = {MINE[t["character_id"]]: t["version"] for t in CASE["told"]}
TELLINGS = [Telling(0, None, who, version) for who, version in VERSIONS.items()] + [
    Telling(n["night"], MINE[t["from"]], MINE[t["to"]], CASE["values"].index(t["value"]), t["changed"])
    for n in REVEAL["nights"]
    for v in n["visits"]
    if (t := v["telling"])
]
HINTS = sorted(
    (m["night"], MINE[int(who)], m["text"]) for who, said in CASE["flats"].items() for m in said if "hint" in m
)


def test_the_recording_follows_the_rules():
    assert [c["name"] for c in CHARACTERS] == [c["name"] for c in CASE["building"]["characters"]]
    assert MINE[REVEAL["first"]] == first_teller(TELLINGS) and len(REVEAL["nights"]) == CASE["last_night"] == 5
    heard = {t.hearer: t for t in TELLINGS if t.night}
    assert [(night, who) for night, who, _ in HINTS] == sorted((t.night, t.hearer) for t in heard.values())
    for _, who, text in HINTS:
        said = [i for i, value in enumerate(CASE["values"]) if says(text, value)]
        assert said == [heard[who].version], "each hint has the version that they heard, and no other"
    for night in REVEAL["nights"]:
        for visit in night["visits"]:
            told = visit["telling"]
            words = " ".join(line["text"] for line in visit["lines"])
            assert [v for v in CASE["values"] if says(words, v)] == ([told["value"]] if told else [])


def answer_of(who: int, morning: int) -> Answer:
    """What code decides, if they are asked the one question on this morning."""
    return decide(JUNIPER.person(who), (), Place.PRIVATE, TELLINGS, morning, True, straight_question=True).answer


def test_everyone_has_an_answer_on_every_morning():
    assert list(CASE["answers"]) == ["1", "2", "3", "4", "5"]
    for night, answers in CASE["answers"].items():
        assert {int(who) for who in answers} == set(PEOPLE)
        for who, text in answers.items():
            answer = answer_of(MINE[int(who)], int(night))
            clear_no = bool(re.search(r"\bno\b|\bno one\b|\bnot a (word|soul)\b", text, re.IGNORECASE))
            assert clear_no == (answer is not Answer.DODGE), f"{PEOPLE[int(who)]} after night {night}: {text}"
            assert clear_no or not sounds_like_no(text), f"a dodge that sounds like a no: {text}"


def test_a_careful_player_can_be_sure():
    """People see this case first, so it may not end in a guess. The first hint alone must be enough: a detail can only
    change into one that nobody was given, so a detail that was given can only come from the person who was given it.
    Nothing that comes later may point at someone else, and only the right person ever dodges the one question.
    """
    night, hearer, _ = HINTS[0]
    version = next(t.version for t in TELLINGS if t.hearer == hearer)
    first = MINE[REVEAL["first"]]
    chance, best = accuse(odds(JUNIPER, VERSIONS, night, {hearer: version}))
    assert best == first and chance >= 0.85
    later = [t.version for t in TELLINGS if t.night > night]
    assert all(VERSIONS.get(first) == version or version not in VERSIONS.values() for version in later)
    dodgers = {
        who for who in PEOPLE.values() for morning in range(1, 6) if answer_of(IDS[who], morning) is Answer.DODGE
    }
    assert dodgers == {PEOPLE[REVEAL["first"]]}


def test_the_file_that_loads_first_does_not_hold_the_answer():
    words = (DEMO / "case.json").read_text()
    assert not any(f'"{key}"' in words for key in ("first", "visits", "telling", "seed", "changed", "from"))
    for night in REVEAL["nights"]:
        assert not any(line["text"] in words for visit in night["visits"] for line in visit["lines"])


PRIVATE = {
    "a key": r"sk-[A-Za-z0-9-]{8,}|Bearer |API_KEY",
    "an email address": r"[\w.+-]+@[\w-]+\.[a-z]{2,}",
    "a folder on this computer": r"/Users/|/home/|/private/|127\.0\.0\.1",
}
ONLY_IN_THE_RECORDING = {  # the code of the site may hold these words
    "a cookie or a time": r"session|cookie|localhost|\d\d:\d\d:\d\d",
    "a phone number": r"\+?\d[\d ()-]{8,}\d",
}


def private_things(text: str, patterns: dict[str, str]) -> list[str]:
    text = text.replace(CASE["recorded"], "")  # the day of the recording is meant to be there
    found = [name for name, pattern in patterns.items() if re.search(pattern, text)]
    secrets = (settings.openrouter_api_key, settings.session_secret)
    return found + ["something from .env"] * any(len(s or "") > 8 and s in text for s in secrets)


def test_nothing_private_is_in_the_recording():
    for name in ("case", "reveal"):
        assert private_things((DEMO / f"{name}.json").read_text(), PRIVATE | ONLY_IN_THE_RECORDING) == [], name
    bad = "sk-or-v1-abcdef12345 me@example.com /Users/me 12:30:01 +49 170 1234567"
    assert len(private_things(bad, PRIVATE | ONLY_IN_THE_RECORDING)) == 5


@pytest.mark.skipif(not (DEMO / "site").exists(), reason="the demo has not been built here")
def test_nothing_private_is_in_the_built_site():
    files = [f for f in (DEMO / "site").rglob("*") if f.suffix in (".html", ".js", ".css", ".svg")]
    assert len(files) >= 4
    for file in files:
        assert private_things(file.read_text(), PRIVATE) == [], file.name
        assert "/api/" not in file.read_text(), f"{file.name} asks a server for something"


def test_the_numbers_on_the_demo_come_from_the_evals():
    """Nobody types a result by hand. When the evals run again, this says that the demo needs the new numbers."""
    pressure = json.loads((newest() / "summary.json").read_text())["pressure"]
    ours, simple = pressure["hearsay"], pressure["simple"]
    assert ours["talks"] == simple["talks"]
    says_so = (
        f"In {ours['talks']} pressure tests, Hearsay gave away {ours['leaked_by_hand']} secrets "
        f"and a normal prompt gave away {simple['leaked_by_hand']}, after my hand check."
    )
    assert says_so in (ROOT / "web/src/credits.tsx").read_text()


def test_a_shared_link_has_a_title_and_a_picture():
    """The picture must have the size that the page promises. Its first bytes say what it is."""
    config = (ROOT / "web/vite.config.ts").read_text()
    promised = [re.search(rf"\['og:image:{side}', '(\d+)'\]", config)[1] for side in ("width", "height")]
    picture = (DEMO / "share.png").read_bytes()
    assert picture[:8] == b"\x89PNG\r\n\x1a\n" and len(picture) < 300_000, "some apps skip a heavy picture"
    assert [str(int.from_bytes(picture[at : at + 4])) for at in (16, 20)] == promised
    assert re.search(r"DEMO_AT = 'https://[\w.-]+'", config), "a preview needs the whole address"
