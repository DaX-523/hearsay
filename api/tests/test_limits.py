"""The limits that keep one visitor from spending the budget of everyone."""

import asyncio
from dataclasses import replace

import httpx
import pytest
from fastapi import HTTPException
from fastapi.requests import HTTPConnection
from fastapi.routing import APIRoute
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware
from websockets.exceptions import ConnectionClosed, InvalidStatus

from hearsay import events, jobs, limits, models
from hearsay.app import PARTS, app
from hearsay.limits import DAY, LIMITS, Limit
from hearsay.memory.extract import Facts
from hearsay.routes import live as live_lines
from hearsay.routes.case import Suggestion
from tests.conftest import DAYS, Visitor
from tests.test_access import live, server  # noqa: F401
from tests.test_memory import MINA, facts

CASE = {"sentence": "The party is on Friday", "values": DAYS, "key_nouns": ["party"]}


@pytest.fixture(autouse=True)
def limits_on(monkeypatch):
    monkeypatch.setattr(limits, "on", True)


def visitor_from(address: str, through=app) -> Visitor:
    one = Visitor()
    one.http = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=through, client=(address, 5000)), base_url="http://test"
    )
    return one


async def play(one: Visitor) -> None:
    await one.call("POST", "/case", 201, **CASE)
    await one.call("POST", "/case/end")


async def test_two_cases_and_then_a_day_of_rest(visitor, fake):
    for _ in range(2):
        await play(visitor)
    refused = await visitor.http.post("/api/case", json=CASE)
    assert refused.status_code == 429
    assert refused.json()["detail"] == "You have played your 2 cases for now. You can go on in 24 hours."
    assert DAY - 60 < int(refused.headers["retry-after"]) <= DAY
    assert (await visitor.http.get("/api/case")).status_code == 200, "looking around is still fine"
    fake.asked.clear()
    told = await visitor.call("POST", "/case/suggest", 429, sentence="The party is on Friday")
    assert "2 cases" in told["detail"] and not fake.asked, "they hear it before they write a whole secret"


async def test_a_new_cookie_is_not_a_new_day(visitor):
    for _ in range(2):
        await play(visitor)
    again = await visitor_from("127.0.0.1").start()
    await again.call("POST", "/case", 429, **CASE)
    elsewhere = await visitor_from("203.0.113.9").start()
    await elsewhere.call("POST", "/case", 201, **CASE)


async def test_a_new_address_is_not_a_new_day(visitor):
    for _ in range(2):
        await play(visitor)
    moved = visitor_from("203.0.113.9")
    moved.http.cookies = visitor.http.cookies
    await moved.call("POST", "/case", 429, **CASE)


async def test_delete_everything_is_not_a_new_day(visitor):
    for _ in range(2):
        await play(visitor)
    user = visitor.http.cookies["hearsay_session"].partition(".")[0]
    assert [key async for key in events.redis.scan_iter(f"*{user}*limits*")]
    assert (await visitor.http.delete("/api/me")).status_code == 204
    keys = [key async for key in events.redis.scan_iter("*")]
    assert not [key for key in keys if user in key or "127.0.0.1" in key], "nothing that says who it was"
    await visitor.start()
    await visitor.call("POST", "/case", 429, **CASE)


async def test_a_case_that_never_started_does_not_count(visitor):
    for _ in range(3):
        await visitor.call("POST", "/case", 422, **CASE | {"key_nouns": ["picnic"]})
    await visitor.call("POST", "/case", 201, **CASE)
    await visitor.call("POST", "/case", 409, **CASE)  # one is running already
    await visitor.call("POST", "/case/end")
    await visitor.call("POST", "/case", 201, **CASE)
    await visitor.call("POST", "/case/end")
    await visitor.call("POST", "/case", 429, **CASE)


async def test_new_buildings_run_out(visitor):
    for _ in range(LIMITS["visit"].most - 1):
        await visitor_from("127.0.0.1").start()
    assert (await Visitor().http.post("/api/session", json={"over_18": True})).status_code == 429


@pytest.mark.parametrize(
    ("kind", "path", "body"),
    [
        ("line", "/characters/{Odile}/messages", {"text": "Hello."}),
        ("line", "/characters/{Odile}/straight-question", {}),
        ("courtyard", "/courtyard/messages", {"text": "Hello.", "present": ["Odile", "Bram"]}),
        ("idea", "/case/suggest", {"sentence": "The party is on Friday"}),
        ("cast", "/cast/notes", {"text": "The lift is slow.", "triggers": ["lift"]}),
    ],
)
async def test_when_it_is_full_no_model_is_asked(visitor, fake, monkeypatch, kind, path, body):
    monkeypatch.setitem(limits.LIMITS, kind, replace(LIMITS[kind], most=1))
    fake.answers[Suggestion] = Suggestion(detail="Friday", false_values=DAYS[1:], key_nouns=["party"])
    body = body | ({"present": [visitor.ids[who] for who in body["present"]]} if "present" in body else {})
    path = path.format(**visitor.ids)
    await visitor.http.post(f"/api{path}", json=body)
    fake.asked.clear(), fake.prompts.clear()
    refused = await visitor.http.post(f"/api{path}", json=body)
    assert refused.status_code == 429 and "You can go on in 24 hours." in refused.json()["detail"]
    assert not fake.asked and not fake.prompts


def test_every_route_that_can_cost_money_has_a_limit():
    """A new route that sends something is on one of these two lists, or this fails."""
    free = {
        "POST /api/characters/{character_id}/leave",  # each line is read once, however often they leave
        "POST /api/courtyard/leave",
        "POST /api/characters/{character_id}/courtyard-notes/forget",  # there is nothing left to forget the second time
        "POST /api/case/night",  # 5 in each case
        "POST /api/case/accuse",
        "POST /api/case/end",
        "POST /api/session",  # takes its place by itself, because there is no visitor yet
    }
    seen = {}
    for route in [route for part in PARTS for route in part.router.routes]:
        if isinstance(route, APIRoute) and route.methods & {"POST", "PUT", "PATCH"}:
            names = [d.call.__qualname__ for d in route.dependant.dependencies]
            seen[f"{min(route.methods)} {route.path}"] = "limited.<locals>.check" in names
    assert {name for name, has in seen.items() if not has} == free
    assert sum(seen.values()) == 11


async def test_ten_at_the_same_moment_do_not_all_get_the_last_place():
    here = HTTPConnection({"type": "http", "headers": [], "client": ("198.51.100.7", 1)})
    tries = await asyncio.gather(*[limits.take("case", here) for _ in range(10)], return_exceptions=True)
    assert sum(isinstance(t, limits.Place) for t in tries) == 2
    assert sum(isinstance(t, HTTPException) for t in tries) == 8


async def test_places_come_back_one_by_one(monkeypatch):
    monkeypatch.setitem(limits.LIMITS, "case", Limit(2, 1, "Full."))
    here = HTTPConnection({"type": "http", "headers": [], "client": ("198.51.100.7", 1)})
    await limits.take("case", here)
    await asyncio.sleep(0.6)
    await limits.take("case", here)
    with pytest.raises(HTTPException):
        await limits.take("case", here)
    await asyncio.sleep(0.5)  # the first one is more than a second old now, and the second one is not
    await limits.take("case", here)
    with pytest.raises(HTTPException) as full:
        await limits.take("case", here)
    assert full.value.detail == "Full. You can go on in a minute."


def mark(host: str) -> str:
    return limits.address_of(HTTPConnection({"type": "http", "headers": [], "client": (host, 1)}))


def test_one_home_is_one_address():
    assert mark("2001:db8:1:2::7") == mark("2001:db8:1:2:ffff::1") != mark("2001:db8:1:3::7")
    assert mark("::ffff:203.0.113.9") == mark("203.0.113.9") != mark("203.0.113.10")
    assert "203.0.113.9" not in mark("203.0.113.9")


async def test_nobody_can_choose_their_own_address():
    """A proxy adds the address that it saw to the end of the list. Whatever a visitor writes stays in front of it."""
    behind = ProxyHeadersMiddleware(app, trusted_hosts="127.0.0.1")
    for number in range(LIMITS["visit"].most + 1):
        faked = {"X-Forwarded-For": f"10.0.0.{number}, 203.0.113.9"}
        by_proxy = await visitor_from("127.0.0.1", behind).http.post(
            "/api/session", json={"over_18": True}, headers=faked
        )
        straight = await visitor_from("198.51.100.7", behind).http.post(
            "/api/session", json={"over_18": True}, headers=faked
        )
        full = number == LIMITS["visit"].most
        assert by_proxy.status_code == straight.status_code == (429 if full else 201)


async def test_too_many_requests_in_a_minute(monkeypatch):
    monkeypatch.setitem(limits.LIMITS, "request", replace(LIMITS["request"], most=5))
    http = visitor_from("203.0.113.9").http
    codes = [(await http.get(path)).status_code for path in ["/api/building", "/nothing"] * 3]
    assert codes == [401, 404, 401, 404, 401, 429]
    assert (await visitor_from("203.0.113.10").http.get("/nothing")).status_code == 404


async def test_a_huge_message_is_not_even_read(visitor):
    path = f"/api/characters/{visitor.ids['Odile']}/messages"
    assert (await visitor.http.post(path, content=b"x" * 20_000)).status_code == 413

    async def bit_by_bit():
        yield b"x"

    assert (await visitor.http.post(path, content=bit_by_bit())).status_code == 411


async def test_no_map_for_strangers(visitor):
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert (await visitor.http.get(path)).status_code == 404


async def test_the_socket_has_limits_too(visitor, server, monkeypatch):  # noqa: F811
    user = visitor.http.cookies["hearsay_session"].partition(".")[0]
    monkeypatch.setattr(live_lines, "MOST_TABS", 2)
    async with live(server, user) as one, live(server, user):
        await one.ping()
        with pytest.raises((InvalidStatus, ConnectionClosed)):
            async with live(server, user) as third:
                await third.recv()
        await one.send("x" * 100)  # our page never says anything
        with pytest.raises(ConnectionClosed):
            await asyncio.wait_for(one.recv(), 5)
    await asyncio.sleep(0.2)
    assert not live_lines._open, "every line that closed gave its place back"


async def test_a_job_that_keeps_failing_is_not_paid_for_every_minute(visitor, fake):
    """An answer that cannot be read costs the same as a good one, and the job tried again each minute, for ever."""
    tries = []

    def broken(_):
        tries.append(1)
        raise models.ModelsUnavailable("The helper model gave an answer we could not read.")

    fake.answers[Facts] = broken
    await visitor.say("Odile", "My sister Mina is a vet.")
    for _ in range(10):
        await visitor.leave("Odile")
    assert len(tries) == 2

    [rest] = [key async for key in events.redis.scan_iter("hearsay:*:rest:*")]
    assert 200 < await events.redis.ttl(rest) <= 240
    await events.redis.delete(rest)  # the time has passed
    await visitor.leave("Odile")
    assert len(tries) == 3 and 400 < await events.redis.ttl(rest) <= 480, "and the wait doubles"

    await events.redis.delete(rest)
    fake.answers[Facts] = facts(MINA)
    await visitor.leave("Odile")
    assert (await visitor.notebook("Odile"))["memories"], "nothing was lost"
    assert not [key async for key in events.redis.scan_iter("hearsay:*:failed:*")]


async def test_the_daily_limit_does_not_make_a_job_wait_longer(visitor, fake):
    def empty(_):
        raise models.DailyLimitReached("Come back tomorrow.")

    fake.answers[Facts] = empty
    await visitor.say("Odile", "My sister Mina is a vet.")
    for _ in range(3):
        await visitor.leave("Odile")
    assert not await events.resting(await jobs._owner(await visitor.room("Odile")), "x")
    assert not [key async for key in events.redis.scan_iter("hearsay:*:rest:*")]
