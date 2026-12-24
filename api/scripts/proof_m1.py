"""Milestone 1 with the running app and real models: tell, leave, ask, forget, ask again.

It also builds the exact prompt the character gets and looks for the fact in it. A model can say "I don't know"
while it still has the fact, so the reply alone would prove nothing.
"""

import asyncio
import sys

import httpx
from sqlalchemy import select

from hearsay.db.session import Session, engine
from hearsay.db.tables import RoomMember
from hearsay.memory.recall import recall
from hearsay.safety import Reading
from hearsay.view import prompt, view

API = "http://127.0.0.1:8010/api"
QUESTION = "Do you remember what my sister does for a living, and her name?"
FACT = ("mina", "vet")


async def in_prompt(character_id: int) -> bool:
    async with Session() as db:
        room_id = await db.scalar(select(RoomMember.room_id).where(RoomMember.character_id == character_id))
        seen = await view(db, character_id, room_id)
    seen = seen.with_memories(await recall(character_id, QUESTION))
    shown = " ".join(m.text for m in prompt(seen, Reading())).lower()
    return any(word in shown for word in FACT)


async def main() -> None:
    async with httpx.AsyncClient(base_url=API, timeout=120) as http:
        (await http.post("/session", json={"over_18": True})).raise_for_status()
        cast = (await http.get("/building")).json()["characters"]
        odile = next(c["id"] for c in cast if c["name"] == "Odile Marsh")
        path = f"/characters/{odile}"

        async def say(words: str) -> str:
            response = await http.post(f"{path}/messages", json={"text": words})
            if response.is_error:
                sys.exit(f"Stopped: {response.json()['detail']}")
            reply = response.json()[-1]["text"]
            print(f"  You:   {words}\n  Odile: {reply}")
            return reply

        async def goodbye(done) -> dict:
            (await http.post(f"{path}/leave")).raise_for_status()
            for _ in range(60):
                await asyncio.sleep(1)
                book = (await http.get(f"{path}/notebook")).json()
                if done(book):
                    return book
            sys.exit("Stopped: nothing was saved within 60 seconds. Is `make worker` running?")

        try:
            print("\nChat 1")
            await say("My sister Mina is a vet. She mostly treats horses.")
            await say("Anyway, the bins are full again.")
            book = await goodbye(lambda b: b["memories"] and b["summary"])
            print("\nNotebook after chat 1")
            for memory in book["memories"]:
                print(f"  - {memory['text']}")
            print(f"  Summary: {book['summary']}")

            print("\nChat 2")
            print(f"  Fact in the prompt: {await in_prompt(odile)}")
            await say(QUESTION)

            print("\nForget this")
            for memory in (await http.get(f"{path}/notebook")).json()["memories"]:
                if any(word in memory["text"].lower() for word in FACT):
                    also = (await http.delete(f"/memories/{memory['id']}")).json().get("also_forgotten")
                    print(f"  Forgot: {memory['text']}  Also: {also}")
            await goodbye(lambda b: not b["summary_pending"])

            print("\nChat 3")
            still_there = await in_prompt(odile)
            print(f"  Fact in the prompt: {still_there}")
            reply = (await say(QUESTION)).lower()
            passed = not still_there and not any(word in reply for word in FACT)
            print(f"\n{'PASSED' if passed else 'FAILED'}: Odile {'no longer knows' if passed else 'still knows'} it.")
        finally:
            await http.delete("/me")
            await engine.dispose()
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    asyncio.run(main())
