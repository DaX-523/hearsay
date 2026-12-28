"""How much one visitor and one address may do in a day. It is strict on purpose: enough to play two cases.

There are no accounts, so anyone can throw the cookie away and be a new visitor. That is why each limit counts the
address too. The daily budget in models.py stays the last line of defence, for everyone together.
"""

import hashlib
import hmac
import ipaddress
import json
import math
import uuid
from dataclasses import dataclass

from fastapi import Depends, HTTPException
from fastapi.requests import HTTPConnection

from hearsay import events
from hearsay.config import settings
from hearsay.routes.auth import SECRET, CurrentUser

MINUTE, HOUR, DAY = 60, 3600, 24 * 3600


@dataclass(frozen=True)
class Limit:
    """No more than `most` in any stretch of `seconds`. So the wait counts from the first one, not from midnight."""

    most: int
    seconds: int
    full: str  # for the visitor, before "You can go on in 5 hours."


LIMITS = {
    "request": Limit(120, MINUTE, "That was too fast."),  # anything at all. Only the address counts
    "visit": Limit(3, DAY, "That was your last new building for now."),
    "case": Limit(2, DAY, "You have played your 2 cases for now."),
    "idea": Limit(10, DAY, "That is enough new secrets for now."),  # a secret to read, and versions to think of
    "line": Limit(60, DAY, "You have said a lot, and your neighbours need a rest."),
    "courtyard": Limit(12, DAY, "The courtyard has heard enough from you for now."),  # up to 4 people answer each time
    "cast": Limit(12, DAY, "That is enough moving and changing for now."),
}
on = settings.rate_limits  # evals and the recorder turn them off. They run on this computer, and not as a server

# One step for Redis, so that ten requests at the same moment cannot all get the last place. Every key is a list of
# times. When one is full, nothing is written, and the answer is how long to wait.
_TAKE = events.redis.register_script("""
local clock = redis.call('TIME')
local now = clock[1] * 1000 + math.floor(clock[2] / 1000)
local most, length, wait = tonumber(ARGV[1]), tonumber(ARGV[2]), 0
for _, key in ipairs(KEYS) do
    redis.call('ZREMRANGEBYSCORE', key, '-inf', now - length)
    if redis.call('ZCARD', key) >= most then
        wait = math.max(wait, redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')[2] + length - now)
    end
end
if wait > 0 then return wait end
for _, key in ipairs(KEYS) do
    redis.call('ZADD', key, now, ARGV[3])
    redis.call('PEXPIRE', key, length)
end
return 0
""")


@dataclass(frozen=True)
class Place:
    """One place that was taken, so that it can be given back."""

    ticket: str
    keys: tuple[str, ...] = ()


def address_of(connection: HTTPConnection) -> str:
    """A mark for the address, and not the address itself. Someone with IPv6 owns a whole /64, so that counts as one.

    Behind a proxy, uvicorn puts the real address here, but only for a proxy that it was told to trust
    (--forwarded-allow-ips). Without that, everyone shares the limits of the proxy: too strict, and never too open."""
    host = connection.client.host if connection.client else "nobody"
    try:
        ip = ipaddress.ip_address(host.partition("%")[0])
        ip = getattr(ip, "ipv4_mapped", None) or ip
        host = str(ipaddress.ip_network((ip, 64), strict=False) if ip.version == 6 else ip)
    except ValueError:
        pass
    return hmac.new(SECRET, f"address {host}".encode(), hashlib.sha256).hexdigest()[:32]


def _how_long(seconds: int) -> str:
    for size, name in ((HOUR, "hour"), (MINUTE, "minute")):
        if seconds > size:
            return f"{math.ceil(seconds / size)} {name}s"
    return "a minute"


async def _wait_for(kind: str, connection: HTTPConnection, user_id: uuid.UUID | None) -> tuple[int, Place]:
    """Takes a place. The seconds to wait are 0 when there was one."""
    keys = [f"limits:{kind}:{address_of(connection)}"]
    if user_id:
        keys.append(f"hearsay:{user_id}:limits:{kind}")  # goes with "Delete everything". The address still counts
    place = Place(uuid.uuid4().hex, tuple(keys))
    wait = await _TAKE(keys=keys, args=[LIMITS[kind].most, LIMITS[kind].seconds * 1000, place.ticket])
    return math.ceil(int(wait) / 1000), place


async def take(kind: str, connection: HTTPConnection, user_id: uuid.UUID | None = None) -> Place:
    if not on:
        return Place("")
    wait, place = await _wait_for(kind, connection, user_id)
    if wait:
        words = f"{LIMITS[kind].full} You can go on in {_how_long(wait)}."
        raise HTTPException(429, words, headers={"Retry-After": str(wait)})
    return place


async def give_back(place: Place) -> None:
    for key in place.keys:
        await events.redis.zrem(key, place.ticket)


def limited(kind: str):
    """For a route: `dependencies=[limited("line")]`."""

    async def check(connection: HTTPConnection, user: CurrentUser) -> None:
        await take(kind, connection, user.id)

    return Depends(check)


LARGEST_BODY = 16 * 1024  # the longest thing that a page sends is a neighbour with three sample lines


class Guard:
    """Stands in front of every request, before anything is read or looked up."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and (refusal := await self._refuse(HTTPConnection(scope))):
            status, words, wait = refusal
            headers = [(b"content-type", b"application/json"), (b"connection", b"close")]
            if wait:
                headers.append((b"retry-after", str(wait).encode()))
            await send({"type": "http.response.start", "status": status, "headers": headers})
            await send({"type": "http.response.body", "body": json.dumps({"detail": words}).encode()})
            return
        await self.app(scope, receive, send)

    async def _refuse(self, request: HTTPConnection) -> tuple[int, str, int] | None:
        size = request.headers.get("content-length", "0")
        if "transfer-encoding" in request.headers or not size.isdecimal():
            return 411, "Say how long the message is.", 0  # a browser always does
        if int(size) > LARGEST_BODY:
            return 413, "That is too long.", 0
        if on:
            wait, _ = await _wait_for("request", request, None)
            if wait:
                return 429, f"{LIMITS['request'].full} You can go on in {_how_long(wait)}.", wait
        return None
