"""Live updates. One Redis stream for each user, so every event has a number and a client can ask for what it missed."""

import json
import uuid
from collections.abc import AsyncIterator

from redis.asyncio import Redis

from hearsay.config import settings

redis = Redis.from_url(settings.redis_url, decode_responses=True)
KEEP_EVENTS = 500
KEEP_SECONDS = 24 * 3600


def _key(user_id: uuid.UUID) -> str:
    return f"hearsay:{user_id}:events"


async def open_stream(user_id: uuid.UUID) -> None:
    """Make sure the stream exists. Only a request from a signed-in user does this."""
    if not await redis.exists(_key(user_id)):
        await redis.xadd(_key(user_id), {"kind": "opened", "data": "{}"})
    await redis.expire(_key(user_id), KEEP_SECONDS)


async def publish(user_id: uuid.UUID, kind: str, **data) -> None:
    # nomkstream: a reply still being written cannot bring the key back after "Delete everything".
    await redis.xadd(
        _key(user_id), {"kind": kind, "data": json.dumps(data)}, maxlen=KEEP_EVENTS, approximate=True, nomkstream=True
    )


async def follow(user_id: uuid.UUID, since: str) -> AsyncIterator[dict]:
    """Every event after `since`, then new ones as they come. Yields None when it is quiet."""
    while True:
        batches = await redis.xread({_key(user_id): since}, block=15_000, count=100)
        if not batches:
            yield None
            continue
        for number, fields in batches[0][1]:
            since = number
            yield {"number": number, "kind": fields["kind"], **json.loads(fields["data"])}


async def lock_room(user_id: uuid.UUID, room_id: int) -> bool:
    return bool(await redis.set(f"hearsay:{user_id}:busy:{room_id}", "1", nx=True, ex=120))


async def unlock_room(user_id: uuid.UUID, room_id: int) -> None:
    await redis.delete(f"hearsay:{user_id}:busy:{room_id}")


async def delete_user_keys(user_id: uuid.UUID) -> None:
    keys = [key async for key in redis.scan_iter(f"hearsay:{user_id}:*")]
    if keys:
        await redis.delete(*keys)
