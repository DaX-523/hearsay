"""Which memories come to mind: the best 6 by similarity, recency and importance."""

from datetime import UTC, datetime

from sqlalchemy import any_, exists, literal, select

from hearsay import models
from hearsay.db.session import Session
from hearsay.db.tables import Memory, Message, Room

BEST = 6
HALF_LIFE_DAYS = 7


def score(similarity: float, age_days: float, importance: int) -> float:
    recency = 0.5 ** (max(age_days, 0) / HALF_LIFE_DAYS)
    return 0.7 * similarity + 0.2 * recency + 0.1 * importance / 10


async def recall(character_id: int, asked: str, private_since: datetime | None = None) -> list[str]:
    """With `private_since`, nothing comes back that the user has said in private since then."""
    async with Session() as db:
        if not await db.scalar(select(Memory.id).where(Memory.character_id == character_id).limit(1)):
            return []
    try:
        vector = (await models.embed([asked]))[0] if asked else None
    except models.DailyLimitReached:
        raise
    except models.ModelsUnavailable:
        vector = None  # recency and importance still work when embeddings are down
    similarity = 1 - Memory.embedding.cosine_distance(vector) if vector else literal(0.0)
    wanted = Memory.character_id == character_id
    if private_since:
        wanted &= ~exists().where(
            Message.id == any_(Memory.source_ids),
            Message.created >= private_since,
            Message.room_id == Room.id,
            Room.kind == "private",
        )
    async with Session() as db:
        rows = (
            await db.execute(
                select(Memory.text, Memory.updated, Memory.importance, similarity.label("similarity")).where(wanted)
            )
        ).all()
    now = datetime.now(UTC)
    rows = sorted(
        rows, reverse=True, key=lambda r: score(r.similarity, (now - r.updated).total_seconds() / 86400, r.importance)
    )
    return [r.text for r in rows[:BEST]]
