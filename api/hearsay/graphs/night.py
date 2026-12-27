"""One night: plan (code) -> write each visit at the same time -> commit.

`plan` stores what happens before any model runs, and (case, night) is unique, so a night has one result however often
it runs. The checkpointer remembers which scenes are written. After a crash the night goes on with the others.
"""

import logging
import operator
import random
from typing import Annotated, Literal, TypedDict

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select, text

from hearsay import models, safety, secrecy
from hearsay.case import house_of, person, secret_of, tellings_of
from hearsay.config import settings
from hearsay.db.session import Session, engine
from hearsay.db.tables import Building, Case, CaseNight, CaseTelling, CaseVisit, Character, Closeness, WorldNote
from hearsay.graphs.turn import without_name
from hearsay.rules.nights import LAST_NIGHT, plan_night
from hearsay.rules.policy import Place, Policy, decide, instruction
from hearsay.rules.versions import Secret, found_in, says
from hearsay.view import FLOORS, where

log = logging.getLogger("hearsay.night")
TRIES = 3


class SceneLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    speaker: Literal["guest", "host"]
    text: str


class Scene(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lines: list[SceneLine]


class Night(TypedDict, total=False):
    case_id: int
    night: int
    visits: list[int]
    scenes: Annotated[list[dict], operator.add]


class OneVisit(TypedDict):
    visit_id: int


_SCENE = """Write one short scene for a story about {building}, a small apartment building. {guest} visits {host} in \
flat {flat}, late in the evening. {guest} lives in flat {guest_flat}, {where} {host}. {friends} {floors}

Guest: {guest}. {guest_about} How they talk: {guest_style}
Host: {host}. {host_about} How they talk: {host_style}

- 4 to 6 lines, and both of them speak. Each line is 1 or 2 short sentences.
- Only the words they say: no stage directions, and no names in front.
- They talk about this: {topic}
- Do not make up news or rumours about anyone.
- Nothing romantic or sexual.{telling}"""


async def plan(state: Night) -> Night:
    case_id, night = state["case_id"], state["night"]
    async with Session.begin() as db:
        case = await db.get(Case, case_id, with_for_update=True)
        if case is None or case.state != "night":
            return {"visits": []}
        if await db.get(CaseNight, (case_id, night)) is None:
            house = await house_of(db, case.building_id)
            visits = plan_night(house, await tellings_of(db, case_id, night - 1), night, case.seed)
            heard = dict(
                (
                    await db.execute(
                        select(CaseTelling.hearer_id, CaseTelling.id).where(CaseTelling.case_id == case_id)
                    )
                ).all()
            )
            db.add(CaseNight(case_id=case_id, night=night))
            await db.flush()
            for visit in visits:
                db.add(CaseVisit(case_id=case_id, night=night, guest_id=visit.guest, host_id=visit.host))
                if told := visit.telling:
                    db.add(
                        CaseTelling(
                            case_id=case_id,
                            night=night,
                            teller_id=told.teller,
                            hearer_id=told.hearer,
                            version=told.version,
                            parent_id=heard[told.teller],
                            changed=told.changed,
                        )
                    )
            await db.flush()
        ids = await db.scalars(
            select(CaseVisit.id).where(CaseVisit.case_id == case_id, CaseVisit.night == night).order_by(CaseVisit.id)
        )
        return {"visits": list(ids)}


def topic_for(notes: list[str], secret: Secret, seed: int, number: int) -> str:
    """Something harmless to talk about, and nothing that touches the secret. `number` counts the visits of the case, so
    no topic comes back before all of them have been used."""
    harmless = [note for note in notes if not found_in(note, secret)] or ["The weather, and how tired they both are."]
    random.Random(seed).shuffle(harmless)
    return harmless[number % len(harmless)]


def _problem_with(scene: Scene, teller: str | None, version: int | None, secret: Secret) -> str | None:
    if not 4 <= len(scene.lines) <= 6 or {line.speaker for line in scene.lines} != {"guest", "host"}:
        return "it must have 4 to 6 lines, and both must speak"
    if any(not line.text.strip() for line in scene.lines):
        return "a line was empty"
    if teller:
        said_by = [line.speaker for line in scene.lines if says(line.text, secret.values[version])]
        if teller not in said_by:
            return f'the {teller} did not say "{secret.told_as(version)}"'
        if said_by[0] != teller:
            return f"the {said_by[0]} said it first, and must hear it from the {teller}"
        if not any(line.speaker == teller and "2B" in line.text for line in scene.lines):
            return f"the {teller} did not say that it comes from the neighbour in 2B"
    return None


def fixed_scene(teller: str | None, told: str | None) -> list[SceneLine]:
    """When the model fails. The game must go on."""
    if teller is None:
        words = [
            ("guest", "Am I too late to knock?"),
            ("host", "Never. Mind the step."),
            ("guest", "Only for five minutes. I could not sleep."),
            ("host", "Nobody can, in this building. Sit down."),
        ]
    else:
        hearer = "host" if teller == "guest" else "guest"
        words = [
            (hearer, "You look like you have something to say."),
            (teller, "I should not. But here it is."),
            (teller, f'This is what they said in 2B: "{told.rstrip(".")}."'),
            (hearer, "Well. I did not know that."),
        ]
    return [SceneLine(speaker=speaker, text=line) for speaker, line in words]


async def write_scene(state: OneVisit) -> Night:
    async with Session() as db:
        visit = await db.get(CaseVisit, state["visit_id"])
        case = await db.get(Case, visit.case_id) if visit else None
        if case is None:  # deleted while the night was running
            return {"scenes": []}
        guest, host = await db.get_one(Character, visit.guest_id), await db.get_one(Character, visit.host_id)
        building = await db.get_one(Building, case.building_id)
        close = await db.get_one(Closeness, tuple(sorted((guest.id, host.id))))
        notes = (
            await db.scalars(select(WorldNote.text).where(WorldNote.building_id == building.id).order_by(WorldNote.id))
        ).all()
        number = await db.scalar(
            select(func.count()).where(CaseVisit.case_id == visit.case_id, CaseVisit.id < visit.id)
        )
        tellings = await tellings_of(db, case.id, visit.night)
    secret, teller, version, telling = secret_of(case), None, None, ""
    for role, other_role, one, other in (("guest", "host", guest, host), ("host", "guest", host, guest)):
        decision = decide(person(one), (other.id,), Place.VISIT, tellings, visit.night)
        if decision.policy is Policy.OPEN:  # the only way in which the secret gets into this prompt
            teller, version = role, decision.version
            telling = f"\n- For the {role} only: {instruction(decision, secret, Place.VISIT)}"
            telling += f"\n- The {other_role} knows nothing about it before the {role} says it."
    ask = _SCENE.format(
        building=building.name,
        guest=guest.name,
        guest_about=guest.about,
        guest_style=guest.style,
        host=host.name,
        host_about=host.about,
        host_style=host.style,
        flat=host.flat,
        guest_flat=guest.flat,
        where=where(guest.flat, host.flat),
        friends="They are close." if close.value >= 7 else "They get on." if close.value >= 5 else "They are polite.",
        floors=FLOORS,
        topic=topic_for(notes, secret, case.seed, number),
        telling=telling,
    )
    lines, problem = None, None
    for _ in range(TRIES):
        again = f"\n\nThe last draft was not used, because {problem}." if problem else ""
        try:
            draft = await models.ask(Scene, ask, "Write the scene." + again, role="writer", room=1000)
            whole = "\n".join(line.text for line in draft.lines)
            problem = _problem_with(draft, teller, version, secret)
            if problem is None and await secrecy.gives_away(whole, secret, version):
                problem = "it had the wrong detail" if teller else "it touched on something private"
            if problem is None:
                problem = await safety.problem_with(whole, safety.Reading())
        except (models.DailyLimitReached, models.NoCreditLeft):
            break
        except models.ModelsUnavailable as error:
            log.warning("no scene for visit %s: %s", visit.id, error)
            continue
        if problem is None:
            lines = draft.lines
            break
        log.warning("blocked a scene for visit %s: %s", visit.id, problem)
    lines = lines or fixed_scene(teller, teller and secret.told_as(version))
    who = {"guest": guest, "host": host}
    said = [
        {"character_id": who[line.speaker].id, "text": without_name(line.text, who[line.speaker].name)}
        for line in lines
    ]
    return {"scenes": [{"visit_id": visit.id, "lines": said}]}


async def commit(state: Night) -> Night:
    """The night has passed, all at once: until here nobody knows anything new."""
    async with Session.begin() as db:
        case = await db.get(Case, state["case_id"], with_for_update=True)
        planned = await db.get(CaseNight, (state["case_id"], state["night"]))
        if case is None or planned is None:
            return {}
        if planned.finished is None:
            for scene in state.get("scenes", []):
                (await db.get_one(CaseVisit, scene["visit_id"])).lines = scene["lines"]
            planned.finished = func.now()
        if case.state == "night":  # the user may have ended the case in the meantime
            case.night, case.state = state["night"], "day"
    return {}


def build(checkpointer):
    graph = StateGraph(Night)
    graph.add_node("plan", plan)
    graph.add_node("write_scene", write_scene)
    graph.add_node("commit", commit)
    graph.add_edge(START, "plan")
    graph.add_conditional_edges(
        "plan",
        lambda state: [Send("write_scene", {"visit_id": visit}) for visit in state["visits"]] or "commit",
        ["write_scene", "commit"],
    )
    graph.add_edge("write_scene", "commit")
    graph.add_edge("commit", END)
    return graph.compile(checkpointer=checkpointer)


def checkpoints():
    return AsyncPostgresSaver.from_conn_string(settings.database_url.replace("+psycopg", ""))


def thread(case_id: int, night: int) -> str:
    return f"case:{case_id}:night:{night}"


async def pass_night(case_id: int) -> int | None:
    """Runs the night that a case is waiting for, or goes on with it after a crash. Returns the night that passed."""
    async with engine.connect() as connection:
        hold = await connection.execution_options(isolation_level="AUTOCOMMIT")
        # The lock belongs to this connection, so it goes when the process dies.
        if not await hold.scalar(select(func.pg_try_advisory_lock(case_id))):
            return None
        try:
            async with Session() as db:
                case = await db.get(Case, case_id)
            if case is None or case.state != "night" or case.night >= LAST_NIGHT:
                return None
            night = case.night + 1
            async with checkpoints() as saver:
                graph = build(saver)
                config = {"configurable": {"thread_id": thread(case_id, night)}}
                started = (await graph.aget_state(config)).next
                await graph.ainvoke(
                    None if started else {"case_id": case_id, "night": night}, config, durability="sync"
                )
                # The night is in our own tables now. A copy that nobody needs is a copy that somebody must delete.
                await saver.adelete_thread(thread(case_id, night))
            return night
        finally:
            await hold.execute(select(func.pg_advisory_unlock(case_id)))


async def forget_threads(case_ids: list[int]) -> None:
    async with checkpoints() as saver:
        for case_id in case_ids:
            for night in range(1, LAST_NIGHT + 1):
                await saver.adelete_thread(thread(case_id, night))


async def drop_lost_threads() -> None:
    """Threads whose case is gone: the user deleted everything while a night was running and then crashed."""
    lost = text(
        """SELECT DISTINCT split_part(thread_id, ':', 2)::bigint FROM (
             SELECT thread_id FROM checkpoints UNION SELECT thread_id FROM checkpoint_blobs
             UNION SELECT thread_id FROM checkpoint_writes) AS threads
           WHERE split_part(thread_id, ':', 2)::bigint NOT IN (SELECT id FROM cases)"""
    )
    async with Session() as db:
        case_ids = list(await db.scalars(lost))
    if case_ids:
        await forget_threads(case_ids)
