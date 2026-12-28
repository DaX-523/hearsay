"""Live updates. One Redis stream for each user, so every event has a number and a client can ask for what it missed."""

import json
import uuid
from collections.abc import AsyncIterator

from redis.asyncio import Redis

from hearsay.config import settings

QUIET_SECONDS = 15  # how long one read waits for an event
# The client gives up on a read after 5 seconds unless told otherwise. That must be longer than the wait above.
redis = Redis.from_url(settings.redis_url, decode_responses=True, socket_timeout=QUIET_SECONDS + 5)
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
    if since == "$":
        # "$" means "from now", and it would mean a later now after each quiet read. An event in between would be lost.
        last = await redis.xrevrange(_key(user_id), count=1)
        since = last[0][0] if last else "0-0"
    while True:
        batches = await redis.xread({_key(user_id): since}, block=QUIET_SECONDS * 1000, count=100)
        if not batches:
            yield None
            continue
        for number, fields in batches[0][1]:
            since = number
            yield {"number": number, "kind": fields["kind"], **json.loads(fields["data"])}


async def lock_room(user_id: uuid.UUID, room_id: int) -> bool:
    return bool(await redis.set(f"hearsay:{user_id}:busy:{room_id}", "1", nx=True, ex=300))


async def unlock_room(user_id: uuid.UUID, room_id: int) -> None:
    await redis.delete(f"hearsay:{user_id}:busy:{room_id}")


async def anyone_busy(user_id: uuid.UUID) -> bool:
    return bool([key async for key in redis.scan_iter(f"hearsay:{user_id}:busy:*")])


async def rest_longer(user_id: uuid.UUID, job: str) -> None:
    """A job that failed was paid for, and the job that runs each minute would try it again for ever. The first failure
    can be bad luck. After that the wait doubles, up to 6 hours."""
    failed, rest = f"hearsay:{user_id}:failed:{job}", f"hearsay:{user_id}:rest:{job}"
    times = await redis.incr(failed)
    await redis.expire(failed, KEEP_SECONDS)
    if times > 1:
        await redis.set(rest, "1", ex=min(60 * 2**times, 6 * 3600))


async def resting(user_id: uuid.UUID, job: str) -> bool:
    return bool(await redis.exists(f"hearsay:{user_id}:rest:{job}"))


async def went_well(user_id: uuid.UUID, job: str) -> None:
    await redis.delete(f"hearsay:{user_id}:failed:{job}", f"hearsay:{user_id}:rest:{job}")


async def delete_user_keys(user_id: uuid.UUID) -> None:
    keys = [key async for key in redis.scan_iter(f"hearsay:{user_id}:*")]
    if keys:
        await redis.delete(*keys)
