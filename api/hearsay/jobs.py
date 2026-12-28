"""Background jobs. Run `make worker` for the jobs and `make scheduler` for the one that runs each minute."""

import asyncio
import uuid
from datetime import timedelta

from sqlalchemy import func, or_, select
from taskiq import TaskiqScheduler
from taskiq.schedule_sources import LabelScheduleSource
from taskiq_redis import RedisStreamBroker

from hearsay import events, models
from hearsay.config import settings
from hearsay.db.session import Session
from hearsay.db.tables import Building, Case, Message, Room, RoomMember
from hearsay.graphs import night
from hearsay.memory.extract import rebuild_summary, remember

QUIET = timedelta(minutes=10)
MANY_MESSAGES = 20
# Saving one chat holds a database connection while it waits for a model, and each call to a model needs a second one.
# There are 15. After a week away, 17 chats were saved at once, all waited for each other, and one of them failed.
CHATS_AT_ONCE = 4
_slots = asyncio.Semaphore(CHATS_AT_ONCE)

# A stream keeps a job until a worker confirms it, so a crash does not lose the job.
broker = RedisStreamBroker(settings.redis_url, queue_name="hearsay:jobs", maxlen=1000)
scheduler = TaskiqScheduler(broker, [LabelScheduleSource(broker)])


async def _owner(room_id: int) -> uuid.UUID | None:
    async with Session() as db:
        return await db.scalar(
            select(Building.user_id).join(Room, Room.building_id == Building.id).where(Room.id == room_id)
        )


async def _failed(user_id: uuid.UUID, job: str, error: models.ModelsUnavailable) -> None:
    if not isinstance(error, models.DailyLimitReached | models.NoCreditLeft):  # those two were not paid for
        await events.rest_longer(user_id, job)


@broker.task
async def save_memories(room_id: int, character_id: int, chat_over: bool) -> None:
    user_id, job = await _owner(room_id), f"memories:{room_id}:{character_id}"
    if user_id is None or await events.resting(user_id, job):
        return
    try:
        async with _slots:
            count = await remember(room_id, character_id, chat_over=chat_over)
    except models.ModelsUnavailable as error:
        await _failed(user_id, job, error)
        await events.publish(user_id, "memory_saved", character_id=character_id, count=0, problem=str(error))
        return  # nothing was marked as done, so the job that runs each minute tries again
    await events.went_well(user_id, job)
    await events.publish(user_id, "memory_saved", character_id=character_id, count=count)


@broker.task
async def finish_summary(room_id: int, character_id: int) -> None:
    user_id, job = await _owner(room_id), f"summary:{room_id}:{character_id}"
    if user_id is None or await events.resting(user_id, job):
        return
    try:
        async with _slots:
            await rebuild_summary(room_id, character_id)
    except models.ModelsUnavailable as error:
        await _failed(user_id, job, error)
        return
    await events.went_well(user_id, job)


@broker.task
async def pass_night(case_id: int) -> None:
    async with Session() as db:
        user_id = await db.scalar(select(Building.user_id).join(Case).where(Case.id == case_id))
    passed = await night.pass_night(case_id)
    if user_id and passed:
        await events.publish(user_id, "morning", night=passed)
    await night.drop_lost_threads()


async def quiet_chats() -> list[tuple[int, int]]:
    """Chats where nobody has spoken for 10 minutes and something is not yet remembered."""
    newest = (
        select(Message.room_id, func.max(Message.id).label("id"), func.max(Message.created).label("at"))
        .group_by(Message.room_id)
        .subquery()
    )
    async with Session() as db:
        rows = await db.execute(
            select(RoomMember.room_id, RoomMember.character_id)
            .join(newest, newest.c.room_id == RoomMember.room_id)
            .where(
                newest.c.at < func.now() - QUIET,
                or_(RoomMember.extracted_upto < newest.c.id, RoomMember.summary_upto < newest.c.id),
            )
        )
        return [tuple(row) for row in rows]


@broker.task(schedule=[{"cron": "* * * * *"}])
async def every_minute() -> None:
    for room_id, character_id in await quiet_chats():
        await save_memories.kiq(room_id, character_id, True)
    async with Session() as db:
        stale = (
            await db.execute(select(RoomMember.room_id, RoomMember.character_id).where(RoomMember.summary_stale))
        ).all()
        waiting = (await db.scalars(select(Case.id).where(Case.state == "night"))).all()
    for room_id, character_id in stale:
        await finish_summary.kiq(room_id, character_id)
    for case_id in waiting:  # a night that is still running holds a lock, so this only helps one that crashed
        await pass_night.kiq(case_id)
    await night.drop_lost_threads()


async def new_message_count(room_id: int, character_id: int) -> int:
    async with Session() as db:
        member = await db.get(RoomMember, (room_id, character_id))
        if member is None:
            return 0
        return await db.scalar(
            select(func.count())
            .select_from(Message)
            .where(Message.room_id == room_id, Message.id > member.extracted_upto)
        )
