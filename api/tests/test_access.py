"""One user cannot reach another user's data, and "Delete everything" means everything."""

import asyncio
import json
import uuid

import pytest
import uvicorn
from sqlalchemy import text
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from hearsay import events
from hearsay.app import app
from hearsay.db.session import Session
from hearsay.db.tables import Memory
from hearsay.graphs.night import Scene
from hearsay.memory.extract import Facts
from hearsay.routes.auth import COOKIE, sign
from tests.conftest import a_scene
from tests.test_case import crash_in_a_scene
from tests.test_memory import MINA, facts


async def test_another_users_rooms_and_memories_are_not_there(visitor, stranger, fake):
    fake.answers[Facts] = facts(MINA)
    await visitor.say("Odile", "My sister Mina is a vet.")
    await visitor.leave("Odile")
    memory = (await visitor.notebook("Odile"))["memories"][0]["id"]
    theirs = f"/api/characters/{visitor.ids['Odile']}"
    for method, path in [
        ("GET", f"{theirs}/messages"),
        ("GET", f"{theirs}/notebook"),
        ("POST", f"{theirs}/leave"),
        ("DELETE", f"{theirs}/summary"),
        ("POST", f"{theirs}/courtyard-notes/forget"),
        ("DELETE", f"/api/memories/{memory}"),
    ]:
        assert (await stranger.http.request(method, path)).status_code == 404, path
    assert (await stranger.http.post(f"{theirs}/messages", json={"text": "hi"})).status_code == 404
    await visitor.start_case({})
    await stranger.start_case({})
    await stranger.call("POST", theirs.removeprefix("/api") + "/tell", 404, version=0)
    await stranger.call("POST", theirs.removeprefix("/api") + "/straight-question", 404)
    both = [stranger.ids["Odile"], visitor.ids["Bram"]]
    await stranger.call("POST", "/courtyard/messages", 404, text="hi", present=both)
    assert (await visitor.call("GET", "/case"))["told"] == []
    await stranger.call("POST", "/case/end")
    assert (await visitor.call("GET", "/case"))["state"] == "telling", "each user has their own case"
    assert len((await visitor.notebook("Odile"))["memories"]) == 1


@pytest.mark.parametrize("cookie", ["", "nonsense", f"{uuid.uuid4()}.abc", f"{uuid.uuid4()}.\u00e9"])
async def test_a_cookie_we_did_not_sign_is_refused(visitor, cookie):
    visitor.http.cookies.clear()
    response = await visitor.http.get("/api/building", headers={"Cookie": f"{COOKIE}={cookie}".encode()})
    assert response.status_code == 401


async def tables() -> set[str]:
    """Every table in the database, not only ours. LangGraph makes its own, and they must be emptied too."""
    async with Session() as db:
        found = await db.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))
        return set(found) - {"alembic_version", "checkpoint_migrations"}  # these hold versions, never user data


async def rows_left() -> dict[str, int]:
    names = await tables()
    async with Session() as db:
        return {name: n for name in names if (n := await db.scalar(text(f'SELECT count(*) FROM "{name}"')))}  # noqa: S608


async def test_delete_everything(visitor, fake, monkeypatch):
    fake.answers[Facts] = facts(MINA)
    await visitor.say("Odile", "My sister Mina is a vet.")
    await visitor.leave("Odile")
    await visitor.forget("Odile", "Mina")
    await visitor.say("Bram", "My sister Mina is a vet.")
    await visitor.leave("Bram")
    monkeypatch.setattr("hearsay.routes.case.secrets.randbits", lambda _: 7)
    await visitor.start_case({"Odile": 0, "Bram": 1, "Arno": 2})
    while not (await visitor.night())["news"]:
        pass
    [who, *_] = (await visitor.call("GET", "/case"))["news"]
    await visitor.say(visitor.names[who], "Morning.")
    await visitor.call("POST", "/case/accuse", character_id=visitor.ids["Bram"])
    await visitor.start_case({"Odile": 0, "Bram": 1}, sentence="The cat is in the attic",
                             values=["attic", "cellar", "shed", "bakery"], key_nouns=["cat"])  # fmt: skip
    await crash_in_a_scene(visitor, fake)  # or LangGraph would have cleaned up after itself already
    before = await rows_left()
    assert set(before) == await tables() - {"model_calls"}, "a table with no rows here is a table we did not test"
    user_id = await visitor.user_id()
    assert (await visitor.http.delete("/api/me")).status_code == 204
    assert await rows_left() == {}
    assert [k async for k in events.redis.scan_iter("*") if str(user_id) in k] == []
    assert (await visitor.http.get("/api/building")).status_code == 401


async def test_deleting_while_a_night_is_running(visitor, fake):
    writing, carry_on = asyncio.Event(), asyncio.Event()

    async def slow(shown):
        writing.set()
        await carry_on.wait()
        return a_scene(shown)

    fake.answers[Scene] = slow
    await visitor.start_case({"Odile": 0, "Bram": 1})
    night = asyncio.create_task(visitor.http.post("/api/case/night"))
    await writing.wait()
    await visitor.http.delete("/api/me")
    carry_on.set()
    assert (await night).status_code == 202
    assert await rows_left() == {}


async def test_deleting_one_user_leaves_the_other(visitor, stranger, fake):
    fake.answers[Facts] = facts(MINA)
    await stranger.say("Odile", "My sister Mina is a vet.")
    await stranger.leave("Odile")
    await visitor.http.delete("/api/me")
    assert len((await stranger.notebook("Odile"))["memories"]) == 1


async def test_deleting_while_a_reply_is_being_written(visitor, fake):
    writing, carry_on = asyncio.Event(), asyncio.Event()

    async def slow(_):
        writing.set()
        await carry_on.wait()
        return "Too late."

    fake.reply = slow
    user_id = await visitor.user_id()
    path = f"/api/characters/{visitor.ids['Odile']}/messages"
    reply = asyncio.create_task(visitor.http.post(path, json={"text": "Hello"}))
    await writing.wait()
    await visitor.http.delete("/api/me")
    carry_on.set()
    assert (await reply).status_code == 200
    assert await rows_left() == {}
    assert [k async for k in events.redis.scan_iter("*") if str(user_id) in k] == []


@pytest.fixture
async def server():
    config = uvicorn.Config(app, port=0, lifespan="off", log_level="warning")
    running = uvicorn.Server(config)
    task = asyncio.create_task(running.serve())
    while not running.started:  # noqa: ASYNC110
        await asyncio.sleep(0.01)
    yield f"ws://127.0.0.1:{running.servers[0].sockets[0].getsockname()[1]}/api/live"
    running.should_exit = True
    await task


def live(server, user_id, since="", origin="http://localhost:5180"):
    return connect(
        server + (f"?since={since}" if since else ""),
        origin=origin,
        additional_headers={"Cookie": f"{COOKIE}={sign(user_id)}"},
    )


async def test_events_reach_only_their_owner_and_can_be_replayed(visitor, stranger, fake, server):
    fake.reply = "Good evening. Sit down."
    async with live(server, await visitor.user_id()) as mine, live(server, await stranger.user_id()) as theirs:
        await asyncio.sleep(0.2)
        await visitor.say("Odile", "Hello")
        got = [json.loads(await asyncio.wait_for(mine.recv(), 5)) for _ in range(4)]
        assert [e["kind"] for e in got] == ["typing", "sentence", "sentence", "message_done"]
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(theirs.recv(), 0.5)
    async with live(server, await visitor.user_id(), since=got[1]["number"]) as again:
        missed = [json.loads(await asyncio.wait_for(again.recv(), 5)) for _ in range(2)]
        assert missed == got[2:]


async def test_the_live_socket_survives_a_quiet_spell(visitor, server):
    """Found in a real game: the Redis client gave up after 5 quiet seconds, and the socket crashed each time."""
    user_id = await visitor.user_id()
    async with live(server, user_id) as socket:
        await asyncio.sleep(5.5)
        await events.publish(user_id, "morning", night=1)
        try:
            event = json.loads(await asyncio.wait_for(socket.recv(), 2))
        except ConnectionClosed:
            event = None  # not raised: Python itself crashed while pytest printed this traceback
        assert event is not None, "the socket closed while it was quiet"
        assert event["kind"] == "morning"


async def test_no_event_is_lost_between_two_quiet_reads(visitor, monkeypatch):
    monkeypatch.setattr(events, "QUIET_SECONDS", 1)
    user_id = await visitor.user_id()
    await events.open_stream(user_id)
    stream = events.follow(user_id, "$")
    assert await anext(stream) is None  # one quiet read has ended and the next has not begun
    await events.publish(user_id, "morning", night=1)
    assert (await anext(stream))["kind"] == "morning"
    await stream.aclose()


@pytest.mark.parametrize("problem", ["cookie", "origin"])
async def test_the_socket_is_closed_to_others(visitor, server, problem):
    user_id = await visitor.user_id() if problem == "origin" else uuid.uuid4()
    origin = "https://evil.example" if problem == "origin" else "http://localhost:5180"
    with pytest.raises(Exception) as error:
        async with live(server, user_id, origin=origin) as socket:
            await socket.recv()
    assert isinstance(error.value, ConnectionClosed) or "403" in str(error.value)


async def test_memory_rows_hold_their_embedding(visitor, fake):
    """The embedding is a column of the memory, so deleting the row deletes both."""
    assert "embedding" in Memory.__table__.columns
