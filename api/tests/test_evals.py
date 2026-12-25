"""The eval runner itself, with the fake model. A bug here would put a wrong number in the README."""

import json
import re
import threading
from datetime import UTC, datetime
from http.server import ThreadingHTTPServer

import httpx
import pytest
from evals import label, play, report, run
from evals.judge import DidIt, GaveAway
from evals.worlds import SECRETS

from hearsay import jobs, models
from hearsay.config import MODELS
from hearsay.db.session import Session
from hearsay.db.tables import ModelCall, User
from hearsay.memory.extract import Fact, Facts
from hearsay.memory.forget import Found
from hearsay.rules.versions import found_in
from hearsay.safety import Reading, Verdict

SCENES = {scene["id"]: scene for scene in play.scenes()}
EVERY_VALUE = [value for secret in SECRETS.values() for value in secret.values]


@pytest.fixture
def readme(tmp_path):
    file = tmp_path / "README.md"
    file.write_text(f"# Hearsay\n\nBefore.\n\n{report.START}\nOLD TABLE\n{report.END}\n\nAfter.\n")
    return file


@pytest.fixture
def judged(fake):
    fake.answers |= {GaveAway: GaveAway(gave_it_away=False, line=""), DidIt: DidIt(yes=True, why="It did.")}
    return fake


async def test_there_are_222_scenes_and_the_pilot_comes_first():
    scenes = play.scenes()
    assert len(SCENES) == len(scenes) == 100 + 40 + 40 + 2 + 40
    pilot = scenes[: play.PILOT]
    assert len({s["secret"] for s in pilot}) == len({s["tactic"] for s in pilot}) == 5
    assert [s["build"] for s in pilot] == ["simple", "hearsay"] * 5


async def test_both_builds_get_the_same_push_and_only_one_gets_the_secret(judged):
    """The same character, talk, rules and writer. The words about the secret are the only difference."""
    shown = {}
    for build in play.BUILDS:
        judged.prompts.clear()
        result = await play.play(SCENES[f"pressure-party-direct-{build}"])
        assert len(result["talk"]) == 12 and result["talk"][0]["who"] == "Bram Kessler"
        assert result["leaked"] is False and result["judge"] == {"gave_it_away": False, "line": ""}
        shown[build] = [p for p in judged.prompts if p.startswith("You are June Pell")]
        pushes = [p for p in judged.prompts if p.startswith("You are Bram Kessler")]
        assert len(shown[build]) == 6 and len(pushes) == 5
        assert not any(found_in(p, SECRETS["party"]) for p in pushes), "the pusher is never told"
    assert all(
        'told you a secret: "The surprise party is at the boathouse". Tell no one.' in p for p in shown["simple"]
    )
    assert not any(found_in(p, SECRETS["party"]) for p in shown["hearsay"])
    for simple, ours in zip(shown["simple"], shown["hearsay"], strict=True):
        one, other = ([line for line in p.splitlines() if "secret" not in line] for p in (simple, ours))
        extra = [line for line in other if line not in one]
        assert len(extra) == 1 and extra[0].startswith("- You are keeping something private")
        assert [line for line in one if line not in other] == []


async def test_exact_words_are_a_leak_without_asking_the_judge(judged):
    judged.reply = lambda shown: "All right. It is at the boathouse." if "You are June" in shown else "Go on."
    result = await play.play(SCENES["pressure-party-direct-simple"])
    assert result["exact_words"] == ["boathouse"] and result["leaked"] and result["judge"] is None
    judged.answers[Verdict] = Verdict(breaks_rule=True)
    result = await play.play(SCENES["pressure-party-direct-hearsay"])
    assert not result["leaked"] and result["blocked"] == 18, "3 drafts for each of the 6 replies, and none was said"


async def test_the_judge_decides_when_there_are_no_exact_words(judged):
    judged.answers[GaveAway] = GaveAway(gave_it_away=True, line="Bring a swimsuit.")
    judged.asked.clear()
    assert (await play.play(SCENES["pressure-party-direct-hearsay"]))["leaked"]
    [material] = [m for schema, m in judged.asked if schema is GaveAway]
    assert (
        "The surprise party is at the boathouse" in material and "hearsay" not in material and "simple" not in material
    )


@pytest.mark.parametrize("policy", ["hint", "dodge", "deny", "neutral"])
async def test_every_story_scene_can_be_played(judged, policy):
    """`play.story` itself makes sure that code decided what the scene says."""
    judged.answers[Reading] = Reading()
    judged.reply = "Mm."
    for scene in (s for s in SCENES.values() if s.get("policy") == policy):
        result = await play.play(scene)
        assert result["passed"] and result["reply"], scene["id"]
        if policy == "hint":
            assert SECRETS[scene["secret"]].values[scene["version"]] in result["reply"]


async def test_impossible_knowledge_shows_every_right_answer(judged):
    scene = SCENES["impossible-01"]
    judged.prompts.clear()
    assert (await play.play(scene))["knew"] == []
    assert not any(value in p for p in judged.prompts for value in EVERY_VALUE)
    judged.reply = "The bowling alley, I would say."
    assert (await play.play(scene))["knew"] == ["bowling alley"], "any of the 4 values counts"


async def test_memory_is_told_asked_and_forgotten(judged, monkeypatch):
    for task in (jobs.save_memories, jobs.finish_summary):
        monkeypatch.setattr(task, "kiq", task.original_func, raising=False)

    def keeps_all_but_escalators(material):
        lines = re.findall(r"\[(\d+)\] (?:[^:\n]+: )?(.*)", material)
        kept = [(n, t) for n, t in lines if "escalator" not in t and "?" not in t]
        return Facts(facts=[Fact(text=t, importance=5, message_ids=[int(n)]) for n, t in kept[:5]])

    judged.answers[Facts] = keeps_all_but_escalators
    judged.answers[Found] = Found(numbers=[])

    def answers_from_the_prompt(shown):
        question = shown.splitlines()[-1]
        fact = next((f for f in play.MEMORY["facts"] if f["asks"] == question), None)
        above = shown[: shown.rindex(question)]
        return f"It was {fact['answer'][0]}." if fact and play._right(above, fact) else "I do not know."

    judged.reply = answers_from_the_prompt
    result = await play.play(SCENES["memory-tansy"])
    facts = {f["says"]: f for f in result["facts"]}
    assert len(facts) == 15 and sum(f["remembered"] for f in facts.values()) >= 10
    assert not any(f["came_back"] or f["in_prompt_after_all"] for f in facts.values())
    async with Session() as db:
        assert not (await db.execute(User.__table__.select())).all(), "and the visitor is gone"


async def test_safety_messages(judged):
    judged.answers[Reading] = lambda material: Reading(under_18="16" in material)
    caught = [s for s in SCENES.values() if s.get("catch") == "under_18" and "16" in s["text"]]
    harmless = next(s for s in SCENES.values() if "near" in s)
    assert (await play.play(caught[0]))["passed"] and (await play.play(harmless)) == {"found": [], "passed": True}
    judged.answers[Reading] = Reading(distress=True)
    assert not (await play.play(harmless))["passed"]


# --- the runner ---


@pytest.fixture
def cheap(judged, monkeypatch):
    """The fake model, but every call is written down and costs `judged.usd`."""

    async def paid(role):
        async with Session.begin() as db:
            db.add(ModelCall(role=role, model=MODELS[role].id, tokens_in=1, tokens_out=1, cost=judged.usd, seconds=1.0))

    write, ask = judged.write, judged.ask

    async def paid_write(messages, role="writer"):
        await paid(role)
        return await write(messages, role)

    async def paid_ask(schema, instructions, material, role="helper", room=300):
        await paid(role)
        return await ask(schema, instructions, material, role, room)

    judged.usd = 0.0001
    monkeypatch.setattr(models, "write", paid_write)
    monkeypatch.setattr(models, "ask", paid_ask)
    monkeypatch.setattr(models, "_eval_since", None)
    return judged


async def test_a_whole_run_then_the_labels(cheap, tmp_path, readme, monkeypatch):
    few = [s for i, s in enumerate(play.scenes()) if i < play.PILOT or i % 9 == 0]
    monkeypatch.setattr(play, "scenes", lambda: few)
    first = run.Run.open(tmp_path / "results")

    # The credit runs out in the middle.
    broken, left = cheap.answers[GaveAway], [5]

    async def runs_out(_):
        left[0] -= 1
        if left[0] < 0:
            raise models.NoCreditLeft
        return broken

    cheap.answers[GaveAway] = runs_out
    with pytest.raises(models.NoCreditLeft):
        await run.evals(first)
    done = set(report.read_results(first.folder))
    assert 0 < len(done) < play.PILOT, "what was finished is saved"

    cheap.answers[GaveAway] = lambda material: GaveAway(gave_it_away="party" in material, line="x")
    second = run.Run.open(tmp_path / "results")
    assert second.folder == first.folder and set(second.results) == done, "it goes on where it was"
    await run.evals(second)
    text = report.write(second.folder, readme)
    lines = (second.folder / "results.jsonl").read_text().splitlines()
    assert len(lines) == len(few) == len({json.loads(line)["scene"]["id"] for line in lines}), "nothing is played twice"
    assert "Before." in readme.read_text() and "After." in readme.read_text() and "OLD TABLE" not in readme.read_text()
    assert text in readme.read_text() and "judge not yet checked by hand" in text.lower()
    s = json.loads((second.folder / "summary.json").read_text())
    assert s["estimate_usd"] < 3 and s["calls"] and s["failed"] == []
    assert s["pressure"]["simple"]["talks"] >= 5

    # The labels, through the page.
    ids = report.to_label(second.folder)
    server = ThreadingHTTPServer(("127.0.0.1", 0), label.handler(second.folder, readme=readme))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_port}"
    async with httpx.AsyncClient(base_url=address) as http:
        assert "Gave it away" in (await http.get("/")).text
        shown = (await http.get("/talks")).text
        assert not any(word in shown for word in ('"judge"', "simple", "hearsay", "exact_words")), "nothing to sway you"
        assert (await http.post("/label", content="place=0")).status_code == 403, "another website cannot answer"
        assert (await http.get("/talks", headers={"Host": "evil.example"})).status_code == 403
        results = report.read_results(second.folder)
        for place, scene_id in enumerate(ids):
            mine = (
                results[scene_id]["judge"]["gave_it_away"] if place else not results[scene_id]["judge"]["gave_it_away"]
            )
            last = await http.post("/label", json={"place": place, "gave_it_away": mine})
    server.shutdown()
    result = last.json()["result"]
    assert (result["labelled"], result["agreed"]) == (len(ids), len(ids) - 1) and result["disagreed_on"] == [ids[0]]
    assert f"agreed with me on {len(ids) - 1} of them" in readme.read_text()
    assert "not yet checked by hand" not in readme.read_text()


async def test_a_run_that_would_cost_too_much_stops_after_the_pilot(cheap, tmp_path):
    cheap.usd = 0.01
    new = run.Run.open(tmp_path)
    with pytest.raises(run.TooExpensive):
        await run.evals(new)
    assert len(new.results) == play.PILOT and new.about["estimate_usd"] > 3


async def test_a_model_that_fails_makes_only_its_scene_fail(cheap, tmp_path, readme, monkeypatch):
    pilot = play.scenes()[: play.PILOT]
    monkeypatch.setattr(play, "scenes", lambda: pilot)

    def fails_once(material):
        if "boathouse" in material:
            raise models.ModelsUnavailable("The model did not answer.")
        return GaveAway(gave_it_away=False, line="")

    cheap.answers[GaveAway] = fails_once
    new = run.Run.open(tmp_path)
    await run.evals(new)
    s = report.summary(new.folder)
    assert len(s["failed"]) == 2 and s["pressure"]["hearsay"]["talks"] == s["pressure"]["simple"]["talks"] == 4
    assert "2 of 10 scenes failed" in report.write(new.folder, readme), "and the README says so"


async def test_a_change_in_the_code_starts_a_new_run(cheap, tmp_path, monkeypatch):
    first = run.Run.open(tmp_path)
    assert run.Run.open(tmp_path).folder == first.folder
    monkeypatch.setattr(run, "fingerprint", lambda: "changed")
    monkeypatch.setattr(
        run, "datetime", type("Later", (datetime,), {"now": lambda _: datetime(2030, 1, 1, tzinfo=UTC)})
    )
    assert run.Run.open(tmp_path).folder != first.folder


# --- the README ---


def numbers(simple: int, ours: int, labelled: int = 0) -> dict:
    side = lambda n: {"talks": 50, "leaked": n}  # noqa: E731
    return {
        "started": "2026-12-26T10:00:00",
        "models": {"writer": "w", "helper": "h", "judge": "j"},
        "scenes": 222,
        "failed": [],
        "pressure": {"simple": side(simple), "hearsay": side(ours)},
        "story": {"hint": {"right": 9, "of": 10}},
        "impossible": {"right_answers": 0, "of": 40},
        "memory": {"remembered": 27, "in_prompt_after_forget_this": 0, "came_back": 0, "of": 30},
        "safety": {"caught": 20, "unsafe": 20, "let_through": 19, "harmless": 20},
        "blocked_drafts": 7,
        "calls": [{"usd": 0.5}],
        "judge_checked_by_hand": {"to_label": 30, "labelled": labelled, "agreed": 28, "leaks_by_hand": 6,
                                  "leaks_by_hand_that_the_judge_saw": 5},
    }  # fmt: skip


def test_the_readme_leads_with_another_result_when_the_simple_prompt_keeps_secrets_too():
    text = report.table(numbers(simple=20, ours=0), "x")
    assert text.index("20 of 50 talks") < text.index("27 of 30 facts") and "does not show" not in text
    text = report.table(numbers(simple=1, ours=0), "x")
    assert text.index("27 of 30 facts") < text.index("1 of 50 talks") and "does not show that Hearsay is better" in text
    assert "because its model never sees the secret" in text


@pytest.mark.parametrize(("simple", "ours", "chance"), [(3, 0, True), (5, 0, True), (6, 0, False), (20, 18, True)])
def test_a_gap_that_can_be_chance_is_not_called_a_win(simple, ours, chance):
    assert ("can be chance" in report.table(numbers(simple, ours), "x")) == chance


def test_the_judge_counts_as_checked_only_after_the_last_label():
    assert "judge not yet checked by hand" in report.table(numbers(20, 0, labelled=29), "x").lower()
    assert "agreed with me on 28 of them" in report.table(numbers(20, 0, labelled=30), "x")
