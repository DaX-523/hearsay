"""What a character remembers, where it came from, and "Forget this". Whatever a prompt can hold about earlier talks is
shown here: memories, the summary of the private chats, and the notes from the courtyard."""

from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select

from hearsay.db.session import Session
from hearsay.db.tables import Memory, Message
from hearsay.memory.forget import forget, forget_note, forget_summary
from hearsay.routes.auth import OwnCharacter, OwnMemory, place_in, private_room

router = APIRouter(prefix="/api")


class Note(BaseModel):
    text: Annotated[str, StringConstraints(min_length=1, max_length=1000)]


@router.get("/characters/{character_id}/notebook")
async def notebook(character: OwnCharacter) -> dict:
    room, yard = await private_room(character.id), await place_in("courtyard", character.id)
    async with Session() as db:
        memories = (
            await db.scalars(
                select(Memory)
                .where(Memory.character_id == character.id)
                .order_by(Memory.updated.desc(), Memory.id.desc())
            )
        ).all()
        ids = {i for memory in memories for i in memory.source_ids}
        ids |= {i for note in yard.notes for i in note["message_ids"]}
        messages = {m.id: m for m in await db.scalars(select(Message).where(Message.id.in_(ids)))} if ids else {}

    def sources(wanted: list[int]) -> list[dict]:
        return [
            {
                "id": m.id,
                "sender": m.sender,
                "character_id": m.character_id,
                "text": m.text,
                "created": m.created.isoformat(),
            }
            for m in (messages[i] for i in wanted if i in messages)
        ]

    return {
        "summary": room.summary,
        "summary_pending": room.summary_stale,
        "memories": [
            {
                "id": memory.id,
                "text": memory.text,
                "updated": memory.updated.isoformat(),
                "sources": sources(memory.source_ids),
            }
            for memory in memories
        ],
        "courtyard": [{"text": note["text"], "sources": sources(note["message_ids"])} for note in yard.notes],
        "courtyard_pending": yard.summary_stale,
    }


@router.delete("/memories/{memory_id}")
async def forget_memory(memory: OwnMemory) -> dict:
    return {"also_forgotten": await forget(memory.id)}


@router.post("/characters/{character_id}/courtyard-notes/forget")
async def forget_courtyard_note(body: Note, character: OwnCharacter) -> dict:
    """By its words and not by its place in the list, because the list is written again after each change."""
    yard = await place_in("courtyard", character.id)
    also = await forget_note(yard.room_id, character.id, body.text)
    if also is None:
        raise HTTPException(404, "That memory is already gone.")
    return {"also_forgotten": also}


@router.delete("/characters/{character_id}/summary", status_code=204)
async def forget_chats(character: OwnCharacter) -> None:
    room = await private_room(character.id)
    await forget_summary(room.room_id, character.id)
