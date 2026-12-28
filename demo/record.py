"""Plays one case for the public demo and writes it down: real models, the app's own addresses, a database of its own.

    python -m demo.record start                      a new visitor and a new case
    python -m demo.record tell Odile 0               tell someone a version, 0 to 3
    python -m demo.record say June "Good morning."   a private chat
    python -m demo.record yard "Hello!" June Bram    the courtyard
    python -m demo.record bye June                   say goodbye, so that they remember
    python -m demo.record night                      everyone's answer to the one question, and then the night
    python -m demo.record answers                    the same answers, on the last morning
    python -m demo.record again June 3               ask for their answer after night 3 once more
    python -m demo.record save June                  accuse June, and write demo/case.json and demo/reveal.json

The rules pick a seed at random for each case. Here the seed is chosen, so that the case is fair to solve. What the
rules do with it, and every word, is what the app does.
"""

import asyncio
import json
import sys
from datetime import date
from pathlib import Path

import httpx
import psycopg
from alembic import command
from alembic.config import Config
from sqlalchemy import delete, select

from hearsay import events, jobs, limits, models, safety
from hearsay.app import app
from hearsay.config import MODELS, settings
from hearsay.db.session import Session, engine
from hearsay.db.tables import Building, Case, Message, RoomMember
from hearsay.graphs.turn import turn
from hearsay.routes.auth import private_room
from hearsay.rules.policy import STRAIGHT_QUESTION

HERE = Path(__file__).parent
NOTES = HERE / ".recording.json"  # the cookie and what has been written down so far. Git ignores it
limits.on = False  # they are for visitors, and a recording says every answer more than once
SEED = 530
SECRET = {
    "sentence": "I am taking tuba lessons",
    "values": ["tuba", "banjo", "accordion", "trombone"],
    "key_nouns": ["lessons"],
}


class Player:
    def __init__(self, notes: dict):
        self.notes = notes
        self.http = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://demo", timeout=300, cookies=notes.get("cookies")
        )

    async def call(self, method: str, path: str, **body):
        response = await self.http.request(method, f"/api{path}", json=body or None)
        if response.is_error:
            sys.exit(f"{response.status_code}: {response.text}")
        return response.json() if response.content else None

    async def cast(self) -> dict[str, int]:
        return {c["name"].split()[0]: c["id"] for c in (await self.call("GET", "/building"))["characters"]}

    # --- playing ---

    async def start(self) -> None:
        await self.call("POST", "/session", over_18=True)
        case = await self.call("POST", "/case", **SECRET)
        async with Session.begin() as db:
            (await db.get(Case, case["id"])).seed = SEED
        self.notes |= {"cookies": dict(self.http.cookies), "answers": {}, "yard": {}}

    async def tell(self, who: str, version: str) -> None:
        show(await self.call("POST", f"/characters/{(await self.cast())[who]}/tell", version=int(version)))

    async def say(self, who: str, text: str) -> None:
        show(await self.call("POST", f"/characters/{(await self.cast())[who]}/messages", text=text))

    async def yard(self, text: str, *who: str) -> None:
        cast = await self.cast()
        said = await self.call("POST", "/courtyard/messages", text=text, present=[cast[name] for name in who])
        for message in said:
            self.notes["yard"][str(message["id"])] = [cast[name] for name in who]
        show(said, {i: name for name, i in cast.items()})

    async def bye(self, *who: str) -> None:
        for name in who:
            await self.call("POST", f"/characters/{(await self.cast())[name]}/leave")

    async def night(self) -> None:
        case = await self.call("GET", "/case")
        if case["night"]:
            await self.write_down_answers(case["night"])
        await self.call("POST", "/case/night")
        case, cast = await self.call("GET", "/case"), await self.cast()
        print(
            f"Morning after night {case['night']}. Lit: {[n for n, i in cast.items() if i in case['news']] or 'nobody'}"
        )

    async def write_down_answers(self, night: int) -> None:
        """What each of them would say to the one straight question on this morning. It leaves no trace in the case."""
        self.notes["answers"][str(night)] = {str(who): await self.ask(who) for who in (await self.cast()).values()}

    async def answers(self) -> None:
        await self.write_down_answers((await self.call("GET", "/case"))["night"])

    async def ask(self, who: int) -> str:
        room = (await private_room(who)).room_id
        async with Session.begin() as db:
            asked = Message(room_id=room, sender="user", text=STRAIGHT_QUESTION, present=[who])
            db.add(asked)
        try:
            done = await turn.ainvoke(
                {
                    "room_id": room,
                    "character_id": who,
                    "others": [],
                    "reading": safety.Reading(),
                    "straight_question": True,
                }
            )
        finally:  # even if no model answers, the question must not stay in the chat
            async with Session.begin() as db:
                await db.execute(delete(Message).where(Message.room_id == room, Message.id >= asked.id))
        print(f"  {done['view'].name}, asked ({done['view'].decision.answer}): {done['draft']}")
        return done["draft"]

    async def again(self, name: str, night: str) -> None:
        """For an answer that is not what the rules decided. Only while nothing new has happened to them since."""
        who = (await self.cast())[name]
        self.notes["answers"][night][str(who)] = await self.ask(who)

    # --- writing it down ---

    async def save(self, accused: str) -> None:
        cast, building, now = await self.cast(), await self.call("GET", "/building"), await self.call("GET", "/case")
        if str(now["night"]) not in self.notes["answers"]:
            await self.write_down_answers(now["night"])
        rooms = {who: await self.call("GET", f"/characters/{who}/messages") for who in cast.values()}
        yard = await self.call("GET", "/courtyard/messages")
        await self.call("POST", "/case/accuse", character_id=cast[accused])
        end = await self.call("GET", "/case/reveal")

        # New small numbers instead of ours, and the number of the night instead of a time.
        new = {old: i for i, old in enumerate(cast.values(), 1)}
        nights = lambda at: sum(morning <= at for morning in now["mornings"])  # noqa: E731
        heard = {h["text"] for h in now["heard"]}

        def line(m: dict) -> dict:
            out = {"night": nights(m["created"]), "who": new.get(m["character_id"]), "text": m["text"]}
            return out | ({"hint": True} if m["text"] in heard else {})

        case = {
            "recorded": date.today().isoformat(),
            "writer": MODELS["writer"].id,
            "building": {
                "name": building["name"],
                "characters": [{**c, "id": new[c["id"]]} for c in building["characters"]],
            },
            "last_night": now["last_night"],
            "sentence": now["sentence"],
            "values": now["values"],
            "told": [{"character_id": new[t["character_id"]], "version": t["version"]} for t in now["told"]],
            "flats": {str(new[who]): [line(m) for m in said] for who, said in rooms.items()},
            "courtyard": [{**line(m), "present": [new[i] for i in self.notes["yard"][str(m["id"])]]} for m in yard],
            "question": STRAIGHT_QUESTION,
            "answers": {
                night: {str(new[int(who)]): text for who, text in said.items()}
                for night, said in self.notes["answers"].items()
            },
        }
        reveal = {
            "first": new[end["first"]],
            "nights": [
                {
                    "night": night["night"],
                    "visits": [
                        {
                            "guest_id": new[v["guest_id"]],
                            "host_id": new[v["host_id"]],
                            "lines": [{"character_id": new[x["character_id"]], "text": x["text"]} for x in v["lines"]],
                            "telling": v["telling"]
                            and {**v["telling"], "from": new[v["telling"]["from"]], "to": new[v["telling"]["to"]]},
                        }
                        for v in night["visits"]
                    ],
                }
                for night in end["nights"]
            ],
        }
        for name, what in (("case", case), ("reveal", reveal)):
            (HERE / f"{name}.json").write_text(json.dumps(what, indent=1, ensure_ascii=False) + "\n")
        print(f"Saved. {accused} was {'right' if end['accusation']['correct'] else 'wrong'}.")


def show(said: list[dict], names: dict[int, str] | None = None) -> None:
    for message in said[1:]:
        print(f"{(names or {}).get(message['character_id'], '')}> {message['text']}")


def prepare_database() -> None:
    """A fresh database each time, so that nothing from an earlier recording is in it."""
    address, _, name = settings.database_url.replace("+psycopg", "").rpartition("/")
    with psycopg.connect(f"{address}/postgres", autocommit=True) as db:
        db.execute(f'DROP DATABASE IF EXISTS "{name}"')
        db.execute(f'CREATE DATABASE "{name}"')
    command.upgrade(Config(str(HERE.parent / "api" / "alembic.ini")), "head")


async def main(what: str, *words: str) -> None:
    for task in (jobs.save_memories, jobs.finish_summary, jobs.pass_night):  # no worker runs here
        task.kiq = task.original_func
    player = Player({} if what == "start" else json.loads(NOTES.read_text()))
    await getattr(player, what)(*words)
    NOTES.write_text(json.dumps(player.notes, indent=1))
    async with Session() as db:
        lines = len(
            (await db.scalars(select(Message.id).join(RoomMember, RoomMember.room_id == Message.room_id))).all()
        )
        assert await db.scalar(select(Building.id)), "the visitor is still there"
    print(f"({lines} lines so far, ${await models.spent_today():.3f} of ${settings.daily_limit_usd:.2f} today)")
    await events.redis.aclose()
    await engine.dispose()


if __name__ == "__main__":
    if not settings.database_url.endswith("/hearsay_demo"):
        sys.exit("Use `make record`. It sets a database that is only for the recording.")
    if sys.argv[1] == "start":
        prepare_database()
    asyncio.run(main(*sys.argv[1:]))
