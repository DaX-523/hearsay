"""Tests use their own database and Redis number, and a fake model. They never spend money."""

import asyncio
import hashlib
import math
import os
import re

# Parts of the tests can run at the same time, each with its own TEST_PART: 1, 2 or 3.
PART = int(os.getenv("TEST_PART", "1"))
DATABASE = f"hearsay_test_{PART}"
os.environ["DATABASE_URL"] = f"postgresql+psycopg://hearsay:hearsay@127.0.0.1:5440/{DATABASE}"
os.environ["REDIS_URL"] = f"redis://127.0.0.1:6390/{PART + 12}"
os.environ["OPENROUTER_API_KEY"] = "test-key-that-is-never-sent"
os.environ["SESSION_SECRET"] = "test-secret"  # noqa: S105
os.environ["DAILY_LIMIT_USD"] = "2"
os.environ["WRITER"] = ""  # the default, whatever .env says
os.environ["RATE_LIMITS"] = "off"  # test_limits.py turns them on

import httpx  # noqa: E402
import psycopg  # noqa: E402
import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import select, text  # noqa: E402

from hearsay import events, jobs, models  # noqa: E402
from hearsay.app import app  # noqa: E402
from hearsay.config import EMBEDDING_SIZE  # noqa: E402
from hearsay.db.session import Session  # noqa: E402
from hearsay.db.tables import Base, Building, Character, Message, Room, RoomMember  # noqa: E402
from hearsay.graphs.night import Scene, SceneLine  # noqa: E402
from hearsay.memory.extract import Facts, Notes, Summary  # noqa: E402
from hearsay.memory.forget import Found  # noqa: E402
from hearsay.routes.talk import Drafts, Ranking  # noqa: E402
from hearsay.safety import Fit, Reading, Verdict  # noqa: E402
from hearsay.secrecy import About, Told  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def database():
    with psycopg.connect("postgresql://hearsay:hearsay@127.0.0.1:5440/postgres", autocommit=True) as db:
        db.execute(f"DROP DATABASE IF EXISTS {DATABASE} WITH (FORCE)")
        db.execute(f"CREATE DATABASE {DATABASE}")
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
async def finish_drafts():
    yield
    await asyncio.gather(*Drafts.unfinished, return_exceptions=True)


@pytest.fixture(autouse=True)
async def clean():
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    async with Session.begin() as db:
        await db.execute(text(f"TRUNCATE {tables} CASCADE"))
    await events.redis.flushdb()


def words_as_vector(words: str) -> list[float]:
    """Sentences that share words get similar vectors, which is all the tests need."""
    vector = [0.0] * EMBEDDING_SIZE
    for word in re.findall(r"\w+", words.lower()):
        vector[int(hashlib.md5(word.encode(), usedforsecurity=False).hexdigest(), 16) % EMBEDDING_SIZE] += 1
    size = math.sqrt(sum(x * x for x in vector)) or 1
    return [x / size for x in vector]


def a_scene(instructions: str) -> Scene:
    """Says what it is told to say, and nothing else."""
    lines = [("guest", "Those stairs."), ("host", "Always."), ("guest", "Well, good night."), ("host", "Good night.")]
    if told := re.search(r'For the (guest|host) only: .*own words were: "(.+?)"\.', instructions):
        lines.insert(2, (told[1], f"2B says: {told[2]}."))
    return Scene(lines=[SceneLine(speaker=who, text=words) for who, words in lines])


class FakeModel:
    """Plays every role. Each answer can be a value or a function of what the model was shown."""

    def __init__(self):
        self.reply = "Hello there."
        self.answers = {
            Reading: Reading(),
            Verdict: Verdict(breaks_rule=False),
            Fit: Fit(real_person=False, under_18=False, romantic_or_sexual=False),
            Facts: Facts(facts=[]),
            Summary: lambda material: Summary(summary="Summary of: " + material),
            Notes: Notes(notes=[]),
            Found: Found(numbers=[]),
            Told: Told(answer="no"),
            About: About(about_neighbours="everyday"),
            Ranking: Ranking(names=[]),
            Scene: a_scene,
        }
        self.prompts: list[str] = []  # everything the writer was shown
        self.asked: list[tuple[type, str]] = []  # everything the helper was shown
        self.down = False
        self.broken = models.ModelsUnavailable("One model call failed.")

    async def _give(self, answer, shown):
        if self.down:
            raise models.ModelsUnavailable("The model is down.")
        answer = answer(shown) if callable(answer) else answer
        return await answer if hasattr(answer, "__await__") else answer

    async def write(self, messages, role="writer"):
        shown = "\n".join(m.text for m in messages)
        self.prompts.append(shown)
        return await self._give(self.reply, shown)

    async def ask(self, schema, instructions, material, role="helper", room=300):
        self.asked.append((schema, material))
        return await self._give(self.answers[schema], instructions if schema is Scene else material)

    async def embed(self, texts):
        if self.down:
            raise models.ModelsUnavailable("The model is down.")
        return [words_as_vector(t) for t in texts]


@pytest.fixture(autouse=True)
def fake(monkeypatch):
    model = FakeModel()
    for name in ("write", "ask", "embed"):
        monkeypatch.setattr(models, name, getattr(model, name))
    for task in (jobs.save_memories, jobs.finish_summary, jobs.pass_night):  # run jobs at once instead of in a worker
        monkeypatch.setattr(task, "kiq", task.original_func, raising=False)
    return model


DAYS = ["Friday", "Saturday", "Sunday", "Monday"]


class Visitor:
    """One browser."""

    def __init__(self):
        self.http = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    async def start(self):
        assert (await self.http.post("/api/session", json={"over_18": True})).status_code == 201
        cast = (await self.http.get("/api/building")).json()["characters"]
        self.ids = {c["name"].split()[0]: c["id"] for c in cast}
        self.names = {number: name for name, number in self.ids.items()}
        return self

    async def say(self, who, words):
        response = await self.http.post(f"/api/characters/{self.ids[who]}/messages", json={"text": words})
        assert response.status_code == 200, response.text
        return response.json()

    async def call(self, method, path, expect=200, **body):
        response = await self.http.request(method, f"/api{path}", json=body or None)
        assert response.status_code == expect, response.text
        return response.json()

    async def tell(self, who, version, expect=200):
        return await self.call("POST", f"/characters/{self.ids[who]}/tell", expect, version=version)

    async def ask_straight(self, who, expect=200):
        return await self.call("POST", f"/characters/{self.ids[who]}/straight-question", expect)

    async def in_courtyard(self, words, *who, expect=200):
        return await self.call("POST", "/courtyard/messages", expect, text=words, present=[self.ids[w] for w in who])

    async def start_case(self, told, **changes):
        case = {"sentence": "The party is on Friday", "values": DAYS, "key_nouns": ["party"]} | changes
        await self.call("POST", "/case", 201, **case)
        for who, version in told.items():
            await self.tell(who, version)

    async def night(self, expect=202):
        await self.call("POST", "/case/night", expect)
        return await self.call("GET", "/case")

    async def leave(self, who):
        assert (await self.http.post(f"/api/characters/{self.ids[who]}/leave")).status_code == 202

    async def notebook(self, who):
        return (await self.http.get(f"/api/characters/{self.ids[who]}/notebook")).json()

    async def forget(self, who, containing):
        memory = next(m for m in (await self.notebook(who))["memories"] if containing in m["text"])
        response = await self.http.delete(f"/api/memories/{memory['id']}")
        assert response.status_code == 200
        return response.json()

    async def forget_note(self, who, containing):
        text = next(n["text"] for n in (await self.notebook(who))["courtyard"] if containing in n["text"])
        return await self.call("POST", f"/characters/{self.ids[who]}/courtyard-notes/forget", text=text)

    async def leave_courtyard(self):
        await self.call("POST", "/courtyard/leave", 202)

    async def room(self, who) -> int:
        async with Session() as db:
            private = select(RoomMember.room_id).join(Room).where(Room.kind == "private")
            return await db.scalar(private.where(RoomMember.character_id == self.ids[who]))

    async def user_id(self):
        async with Session() as db:
            return await db.scalar(select(Building.user_id).join(Character).where(Character.id == self.ids["Odile"]))


@pytest.fixture
async def visitor():
    return await Visitor().start()


@pytest.fixture
async def stranger():
    return await Visitor().start()


async def all_messages(room_id: int) -> list[Message]:
    async with Session() as db:
        return list(await db.scalars(select(Message).where(Message.room_id == room_id).order_by(Message.id)))
