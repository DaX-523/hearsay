"""One reply: load view -> recall -> write -> check -> wait -> say -> save.

`write` only puts its draft in the graph's state. `say` is the only node that sends text out, so a draft that `check`
blocks never reaches the user. `wait` comes right before `say`: a draft may be written while the user's own message is
still being checked, but nothing is said until that message is allowed.

There is no checkpointer here on purpose: a saved state would keep a copy of the prompt, and "Forget this" could not
reach it.
"""

import logging
import re
from collections.abc import Awaitable
from typing import TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from sqlalchemy.dialects.postgresql import insert

from hearsay import models, safety, secrecy
from hearsay.case import CaseNow, running_case
from hearsay.db.session import Session
from hearsay.db.tables import Case, ForgottenMessage, Hint, Message, Room, RoomMember
from hearsay.memory.recall import recall
from hearsay.rules.policy import Policy
from hearsay.view import View, prompt, view

log = logging.getLogger("hearsay.turn")
MAX_REWRITES = 2


class Turn(TypedDict, total=False):
    room_id: int
    character_id: int
    reading: safety.Reading
    others: list[int]  # characters who are there too, in the courtyard
    straight_question: bool
    said: str  # what the user just said, while it is not saved yet
    allowed: Awaitable[safety.Reading | None] | None  # None in the end means: do not say this
    stop: bool
    again: bool
    case: CaseNow | None
    view: View
    draft: str
    problem: str | None
    rewrites: int
    blocked: int  # how many drafts were not said. The evals count them
    message_id: int | None


async def load_view(state: Turn) -> Turn:
    reading = state["reading"]
    async with Session() as db:
        room = await db.get_one(Room, state["room_id"])
        case = await running_case(db, room.building_id)
        seen = await view(
            db,
            state["character_id"],
            state["room_id"],
            case,
            others=state.get("others", []),
            straight_question=state.get("straight_question", False),
            hint_can_wait=reading.asks_if_ai or reading.romantic_or_sexual,
            said=state.get("said", ""),
        )
    return {"view": seen, "case": case, "rewrites": 0, "problem": None}


async def recall_memories(state: Turn) -> Turn:
    seen = state["view"]
    asked = next((line.text for line in reversed(seen.lines) if line.from_user), "")
    # Whoever has to keep the secret here may know more about it than its words, such as the name of the snail.
    case = state["case"]
    private_since = case.started if case and seen.decision.policy is Policy.WITHHOLD else None
    return {"view": seen.with_memories(await recall(state["character_id"], asked, private_since))}


def without_name(line: str, name: str) -> str:
    """Models like to start a line with the speaker's name, as in a play."""
    return re.sub(rf"^\s*({re.escape(name)}|{re.escape(name.split()[0])})\s*:\s*", "", line).strip()


def speaks_for(line: str, names: list[str]) -> str | None:
    """The name of the neighbour whose words this line puts in the script, or None. In the courtyard, models see a talk
    with names in it, and like to go on with the next person's line."""
    for name in names:
        if re.search(rf"(^|\n)\W*({re.escape(name)}|{re.escape(name.split()[0])})\W*:", line):
            return name
    return None


async def write(state: Turn) -> Turn:
    seen = state["view"]
    draft = await models.write(prompt(seen, state["reading"], state["problem"]))
    return {"draft": without_name(draft, seen.name)}


async def check(state: Turn) -> Turn:
    seen, case = state["view"], state["case"]
    if other := speaks_for(state["draft"], seen.names):
        problem = f"it was written as {other}, and you are {seen.name}. Say only your own words, with no name in front"
    else:
        problem = await safety.problem_with(state["draft"], state["reading"])
    if problem is None and case:
        problem = await secrecy.problem_with(state["draft"], seen.decision, case.secret, seen.names)
    if problem is None:
        return {"problem": None}
    log.warning("blocked a line from character %s: %s", state["character_id"], problem)
    blocked = state.get("blocked", 0) + 1
    if state["rewrites"] >= MAX_REWRITES:
        line = secrecy.fixed_line(seen.decision, case.secret, seen.safe_line) if case else seen.safe_line
        return {"problem": None, "draft": safety.safe_line(line, state["reading"]), "blocked": blocked}
    return {"problem": problem, "rewrites": state["rewrites"] + 1, "blocked": blocked}


async def wait(state: Turn) -> Turn:
    """The draft was written as if the message was ordinary. If it was not, write again and start from the view."""
    if state.get("allowed") is None:
        return {"stop": False, "again": False}
    reading = await state["allowed"]
    if reading is None:
        return {"stop": True}
    return {"allowed": None, "said": "", "reading": reading, "stop": False, "again": reading != state["reading"]}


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
            room_id=room_id,
            sender="character",
            character_id=character_id,
            text=state["draft"],
            present=[character_id, *state.get("others", [])],
        )
        db.add(message)
        await db.flush()
        if member.epoch != state["view"].epoch:
            # "Forget this" ran after we built the prompt, so this line may repeat the forgotten fact.
            db.add(ForgottenMessage(character_id=character_id, message_id=message.id))
        case = state["case"]
        if case and state["view"].decision.policy is Policy.HINT and await db.get(Case, case.id):
            hint = insert(Hint).values(case_id=case.id, character_id=character_id, message_id=message.id)
            await db.execute(hint.on_conflict_do_nothing())
        return {"message_id": message.id}


def build():
    graph = StateGraph(Turn)
    for name, node in [
        ("load_view", load_view),
        ("recall", recall_memories),
        ("write", write),
        ("check", check),
        ("wait", wait),
        ("say", say),
        ("save", save),
    ]:
        graph.add_node(name, node)
    graph.add_edge(START, "load_view")
    graph.add_edge("load_view", "recall")
    graph.add_edge("recall", "write")
    graph.add_edge("write", "check")
    graph.add_conditional_edges("check", lambda s: "write" if s["problem"] else "wait", ["write", "wait"])
    graph.add_conditional_edges(
        "wait", lambda s: END if s["stop"] else "load_view" if s["again"] else "say", [END, "load_view", "say"]
    )
    graph.add_edge("say", "save")
    graph.add_edge("save", END)
    return graph.compile()


turn = build()
