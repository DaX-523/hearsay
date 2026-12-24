"""What a character remembers, where it came from, and "Forget this"."""

from fastapi import APIRouter
from sqlalchemy import select

from hearsay.db.session import Session
from hearsay.db.tables import Memory, Message
from hearsay.memory.forget import forget, forget_summary
from hearsay.routes.auth import OwnCharacter, OwnMemory, private_room

router = APIRouter(prefix="/api")


@router.get("/characters/{character_id}/notebook")
async def notebook(character: OwnCharacter) -> dict:
    room = await private_room(character.id)
    async with Session() as db:
        memories = (
            await db.scalars(
                select(Memory)
                .where(Memory.character_id == character.id)
                .order_by(Memory.updated.desc(), Memory.id.desc())
            )
        ).all()
        ids = {i for memory in memories for i in memory.source_ids}
        sources = {m.id: m for m in await db.scalars(select(Message).where(Message.id.in_(ids)))} if ids else {}
    return {
        "summary": room.summary,
        "summary_pending": room.summary_stale,
        "memories": [
            {
                "id": memory.id,
                "text": memory.text,
                "updated": memory.updated.isoformat(),
                "sources": [
                    {
                        "id": i,
                        "sender": sources[i].sender,
                        "text": sources[i].text,
                        "created": sources[i].created.isoformat(),
                    }
                    for i in memory.source_ids
                    if i in sources
                ],
            }
            for memory in memories
        ],
    }


@router.delete("/memories/{memory_id}")
async def forget_memory(memory: OwnMemory) -> dict:
    return {"also_forgotten": await forget(memory.id)}


@router.delete("/characters/{character_id}/summary", status_code=204)
async def forget_chats(character: OwnCharacter) -> None:
    room = await private_room(character.id)
    await forget_summary(room.room_id, character.id)
