"""The only file that calls a model. It saves the cost of every call and stops at the daily limit.

The most that a call can cost is set aside before it starts, and the real cost takes its place afterwards. So many calls
at once cannot pass the limit together, and a call that nobody saw the end of still counts.

A model is never switched in silence. We never ask for a backup. If another model answers anyway, the log says so and
`model_calls.backup_for` is set.
"""

import asyncio
import logging
import re
import time
from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime

import httpx
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_openrouter import ChatOpenRouter
from pydantic import BaseModel
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from hearsay.config import (
    DEFAULT_WRITER,
    EMBEDDING_SIZE,
    MODELS,
    PRICE_CEILING,
    PROVIDER_RULES,
    WRITER,
    ModelChoice,
    settings,
)
from hearsay.db.session import Session
from hearsay.db.tables import ModelCall

EMBEDDINGS_URL = "https://openrouter.ai/api/v1/embeddings"
log = logging.getLogger("hearsay.models")
_eval_since: datetime | None = None  # set while evals run. They have their own limit and accept no other model
RETRY_AFTER = (0.5, 1, 2)  # seconds
# Nobody waits for an eval, and OpenRouter lets a new account ask the judge only 20 times a minute.
EVAL_RETRY_AFTER = (5, 10, 20, 30, 30, 30, 30)
_BUDGET_LOCK = 5440  # any number that nothing else in this database uses


class ModelsUnavailable(Exception):
    """No model can answer now. The message is plain and safe to show to the user."""


class DailyLimitReached(ModelsUnavailable):
    pass


class EvalLimitReached(DailyLimitReached):
    pass


class NoCreditLeft(ModelsUnavailable):
    """Trying again does not help here, so the message must not say so."""

    def __init__(self):
        super().__init__("Nobody can answer now, and trying again will not help. The owner of this site has to look.")


def start_eval_mode(since: datetime) -> None:
    """For numbers that go in the README: the models that people get, and no other. If one fails, that scene fails.

    `since` is when the first run of the evals began. The limit counts from there, over all runs together, and the daily
    limit does not apply."""
    global _eval_since
    if WRITER != DEFAULT_WRITER:
        raise ModelsUnavailable(f"Evals only run with the writer that people get. Set WRITER={DEFAULT_WRITER}.")
    _eval_since = since


_TODAY = func.date_trunc("day", func.now(), "UTC")


async def _sum(db: AsyncSession, since) -> float:
    return float(await db.scalar(select(func.coalesce(func.sum(ModelCall.cost), 0)).where(ModelCall.created >= since)))


async def spent(since) -> float:
    async with Session() as db:
        return await _sum(db, since)


async def spent_today() -> float:
    return await spent(_TODAY)


async def _set_aside(role: str, shown: str, room: int) -> int:
    """Looks at the limit and writes down the most that this call can cost, before it starts. The lock makes other
    calls wait for that moment, or a hundred at once would all see the same money."""
    if not settings.openrouter_api_key:
        raise ModelsUnavailable("There is no OPENROUTER_API_KEY yet. Add it to .env and restart the API.")
    choice = MODELS[role]
    tokens_in = len(shown.encode()) / 3 + 500  # more than it will be. The 500 are for the shape of the answer
    most = (tokens_in * choice.usd_in + room * choice.usd_out) * PRICE_CEILING / 1_000_000
    async with Session.begin() as db:
        await db.execute(select(func.pg_advisory_xact_lock(_BUDGET_LOCK)))
        if _eval_since:
            if await _sum(db, _eval_since) + most > settings.eval_limit_usd:
                raise EvalLimitReached(f"The evals have spent their {settings.eval_limit_usd:.2f} dollars.")
        elif await _sum(db, _TODAY) + most > settings.daily_limit_usd:
            raise DailyLimitReached("Juniper House has used up its budget for today. Please come back tomorrow.")
        call = ModelCall(role=role, model=choice.id, tokens_in=0, tokens_out=0, cost=most, seconds=0, settled=False)
        db.add(call)
        await db.flush()
        return call.id


async def _give_back(call_id: int) -> None:
    async with Session.begin() as db:
        await db.execute(delete(ModelCall).where(ModelCall.id == call_id))


def _same(choice: ModelChoice, answered: str) -> bool:
    """OpenRouter may add a date to the id, as in "anthropic/claude-haiku-5.5-20261015"."""
    return bool(re.fullmatch(re.escape(choice.id) + r"(-\d{8})?(:\w+)?", answered))


async def _settle(
    call_id: int,
    role: str,
    tokens_in: int,
    tokens_out: int,
    cost: float | None,
    seconds: float,
    answered: str | None = None,
) -> None:
    choice = MODELS[role]
    backup_for = None
    if answered and not _same(choice, answered):
        backup_for = choice.id
        log.warning("BACKUP MODEL: the %s should be %s, but %s answered", role, choice.id, answered)
        choice = replace(choice, id=answered)
    if cost is None:
        cost = (tokens_in * choice.usd_in + tokens_out * choice.usd_out) / 1_000_000
    async with Session.begin() as db:
        await db.execute(
            update(ModelCall)
            .where(ModelCall.id == call_id)
            .values(
                model=choice.id,
                backup_for=backup_for,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                cost=cost,
                seconds=seconds,
                settled=True,
            )
        )
    if backup_for and _eval_since:
        raise ModelsUnavailable(f"{backup_for} did not answer, and evals may not use another model.")


def _chat(role: str, max_tokens: int, **provider_rules) -> ChatOpenRouter:
    choice = MODELS[role]
    chat = ChatOpenRouter(
        model=choice.id,
        openrouter_api_key=settings.openrouter_api_key,
        max_tokens=max_tokens,
        reasoning={"effort": choice.effort},
        timeout=60_000,  # milliseconds
        openrouter_provider={**PROVIDER_RULES, "max_price": choice.max_price, **provider_rules},
    )
    # Left alone, it sends the same call again and again for 5 minutes after a timeout or a server error, and each one
    # may cost money that we never hear of. `max_retries=0` makes that an hour. We try again ourselves, and count.
    chat.client.sdk_configuration.retry_config = None
    return chat


def _status(error: Exception) -> int | None:
    return getattr(error, "status_code", None) or getattr(getattr(error, "response", None), "status_code", None)


def _cost_nothing(error: Exception) -> bool:
    """OpenRouter said no, or we never reached it. After a timeout or a broken line, nobody knows."""
    return (_status(error) or 0) >= 400 or isinstance(error, httpx.ConnectError)


def _too_many_at_once(error: Exception) -> bool:
    """We asked too often in a minute (429), or for too much at one time (402). OpenRouter counts the longest answer
    that each running call could give, and an account with little credit may only have a little running."""
    status = _status(error)
    return status == 429 or (status == 402 and "in-flight" in str(error))


def _unavailable(what: str, error: Exception) -> ModelsUnavailable:
    """The type is enough to debug with. The full error can hold the prompt, so it is not shown."""
    if _status(error) == 402 and not _too_many_at_once(error):
        log.error("OpenRouter refused a call: the account or the key has no credit left. See openrouter.ai/settings")
        return NoCreditLeft()
    return ModelsUnavailable(f"{what} ({type(error).__name__}). Please try again.")


async def _invoke(role: str, room: int, build, messages: Sequence[BaseMessage]):
    shown = "".join(message.text for message in messages)
    waits = iter(EVAL_RETRY_AFTER if _eval_since else RETRY_AFTER)
    while True:
        call_id = await _set_aside(role, shown, room)  # before build(), which fails without a key
        started = time.perf_counter()
        try:
            result = await build().ainvoke(list(messages))
            break
        except Exception as error:
            free = _cost_nothing(error)
            if free:
                await _give_back(call_id)
            again = _too_many_at_once(error) or (free and (_status(error) or 500) >= 500)
            wait = next(waits, None) if again else None
            if wait is None:
                raise _unavailable("The model did not answer", error) from error
            log.warning("the %s was refused (%s), so it waits %s seconds", role, _status(error), wait)
            await asyncio.sleep(wait)
    raw = result["raw"] if isinstance(result, dict) else result
    usage = raw.usage_metadata or {}
    await _settle(
        call_id,
        role,
        usage.get("input_tokens", 0),
        usage.get("output_tokens", 0),
        raw.response_metadata.get("cost"),
        time.perf_counter() - started,
        raw.response_metadata.get("model_name"),
    )
    return result


async def write(messages: Sequence[BaseMessage], role: str = "writer") -> str:
    """One character line."""
    # Reasoning tokens count towards the limit, so a reasoning model needs more room.
    room = 400 if MODELS[role].effort == "none" else 2000
    reply = await _invoke(role, room, lambda: _chat(role, room), messages)
    return reply.text.strip()


async def ask[T: BaseModel](
    schema: type[T], instructions: str, material: str, role: str = "helper", room: int = 300
) -> T:
    """One question, answered in a fixed shape. The writer uses it for night scenes. `room` is the longest answer in
    tokens. Keep it small: OpenRouter sets that much money aside while the call runs."""

    def build():
        # Without `require_parameters`, a provider that cannot keep to a fixed shape may answer, and ignore the shape.
        chat = _chat(role, room, require_parameters=True)
        return chat.with_structured_output(schema, method="json_schema", strict=True, include_raw=True)

    result = await _invoke(role, room, build, [SystemMessage(instructions), HumanMessage(material)])
    if result["parsed"] is None:
        raise ModelsUnavailable("The helper model gave an answer we could not read. Please try again.")
    return result["parsed"]


async def embed(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    call_id = await _set_aside("embeddings", "".join(texts), 0)
    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                EMBEDDINGS_URL,
                headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
                json={
                    "model": MODELS["embeddings"].id,
                    "input": texts,
                    "encoding_format": "float",
                    "provider": {**PROVIDER_RULES, "max_price": MODELS["embeddings"].max_price},
                },
            )
            response.raise_for_status()
            body = response.json()
            vectors = [row["embedding"] for row in sorted(body["data"], key=lambda row: row["index"])]
    except (httpx.HTTPError, KeyError, ValueError) as error:
        if _cost_nothing(error):
            await _give_back(call_id)
        raise _unavailable("Embeddings failed", error) from error
    usage, seconds = body.get("usage", {}), time.perf_counter() - started
    await _settle(call_id, "embeddings", usage.get("prompt_tokens", 0), 0, usage.get("cost"), seconds)
    if len(vectors) != len(texts) or any(len(v) != EMBEDDING_SIZE for v in vectors):
        raise ModelsUnavailable("Embeddings came back in the wrong shape. Please try again.")
    return vectors
