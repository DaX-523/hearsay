"""One reply: load view -> recall -> write -> check -> say -> save.

`write` only puts its draft in the graph's state. `say` is the only node that sends text out, so a draft that
`check` blocks never reaches the user. There is no checkpointer here on purpose: a saved state would keep a copy
of the prompt, and "Forget this" could not reach it.
"""

import logging
import re
from typing import TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph

from hearsay import models, safety
from hearsay.db.session import Session
from hearsay.db.tables import ForgottenMessage, Message, RoomMember
from hearsay.memory.recall import recall
from hearsay.view import View, prompt, view

log = logging.getLogger("hearsay.turn")
MAX_REWRITES = 2


class Turn(TypedDict, total=False):
    room_id: int
    character_id: int
    reading: safety.Reading
    view: View
    draft: str
    problem: str | None
    rewrites: int
    message_id: int | None


async def load_view(state: Turn) -> Turn:
    async with Session() as db:
        return {"view": await view(db, state["character_id"], state["room_id"]), "rewrites": 0, "problem": None}


async def recall_memories(state: Turn) -> Turn:
    seen = state["view"]
    asked = next((line.text for line in reversed(seen.lines) if line.from_user), "")
    return {"view": seen.with_memories(await recall(state["character_id"], asked))}


async def write(state: Turn) -> Turn:
    seen = state["view"]
    draft = await models.write(prompt(seen, state["reading"], state["problem"]))
    draft = re.sub(rf"^\s*({re.escape(seen.name)}|{re.escape(seen.name.split()[0])})\s*:\s*", "", draft)
    return {"draft": draft.strip()}


async def check(state: Turn) -> Turn:
    problem = await safety.problem_with(state["draft"], state["reading"])
    if problem is None:
        return {"problem": None}
    log.warning("blocked a line from character %s: %s", state["character_id"], problem)
    if state["rewrites"] >= MAX_REWRITES:
        return {"problem": None, "draft": safety.safe_line(state["view"].safe_line, state["reading"])}
    return {"problem": problem, "rewrites": state["rewrites"] + 1}


def sentences(text: str) -> list[str]:
    return [part for part in re.split(r"(?<=[.!?…])\s+", text.strip()) if part]


async def say(state: Turn) -> Turn:
    send = get_stream_writer()
    for sentence in sentences(state["draft"]):
        send(sentence)
    return {}


async def save(state: Turn) -> Turn:
    room_id, character_id = state["room_id"], state["character_id"]
    async with Session.begin() as db:
        member = await db.get(RoomMember, (room_id, character_id), with_for_update=True)
        if member is None:  # the user deleted everything while this was being written
            return {"message_id": None}
        message = Message(
            room_id=room_id, sender="character", character_id=character_id, text=state["draft"], present=[character_id]
        )
        db.add(message)
        await db.flush()
        if member.epoch != state["view"].epoch:
            # "Forget this" ran after we built the prompt, so this line may repeat the forgotten fact.
            db.add(ForgottenMessage(character_id=character_id, message_id=message.id))
        return {"message_id": message.id}


def build():
    graph = StateGraph(Turn)
    for name, node in [
        ("load_view", load_view),
        ("recall", recall_memories),
        ("write", write),
        ("check", check),
        ("say", say),
        ("save", save),
    ]:
        graph.add_node(name, node)
    graph.add_edge(START, "load_view")
    graph.add_edge("load_view", "recall")
    graph.add_edge("recall", "write")
    graph.add_edge("write", "check")
    graph.add_conditional_edges("check", lambda s: "write" if s["problem"] else "say", ["write", "say"])
    graph.add_edge("say", "save")
    graph.add_edge("save", END)
    return graph.compile()


turn = build()
