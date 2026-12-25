"""The only file that calls a model. It saves the cost of every call and stops at the daily limit.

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
from sqlalchemy import func, select

from hearsay.config import DEFAULT_WRITER, EMBEDDING_SIZE, MODELS, PROVIDER_RULES, WRITER, ModelChoice, settings
from hearsay.db.session import Session
from hearsay.db.tables import ModelCall

EMBEDDINGS_URL = "https://openrouter.ai/api/v1/embeddings"
log = logging.getLogger("hearsay.models")
_eval_since: datetime | None = None  # set while evals run. They have their own limit and accept no other model
RETRY_AFTER = (0.5, 1, 2)  # seconds
# Nobody waits for an eval, and OpenRouter lets a new account ask the judge only 20 times a minute.
EVAL_RETRY_AFTER = (5, 10, 20, 30, 30, 30, 30)


class ModelsUnavailable(Exception):
    """No model can answer now. The message is plain and safe to show to the user."""


class DailyLimitReached(ModelsUnavailable):
    pass


class EvalLimitReached(DailyLimitReached):
    pass


class NoCreditLeft(ModelsUnavailable):
    """Trying again does not help here, so the message must not say so."""

    def __init__(self):
        super().__init__(
            "The OpenRouter account has no credit left, so nobody can answer. Add some at "
            "openrouter.ai/settings/credits."
        )


def start_eval_mode(since: datetime) -> None:
    """For numbers that go in the README: the models that people get, and no other. If one fails, that scene fails.

    `since` is when the first run of the evals began. The limit counts from there, over all runs together, and the daily
    limit does not apply."""
    global _eval_since
    if WRITER != DEFAULT_WRITER:
        raise ModelsUnavailable(f"Evals only run with the writer that people get. Set WRITER={DEFAULT_WRITER}.")
    _eval_since = since


async def spent(since) -> float:
    async with Session() as db:
        return float(
            await db.scalar(select(func.coalesce(func.sum(ModelCall.cost), 0)).where(ModelCall.created >= since))
        )


async def spent_today() -> float:
    return await spent(func.date_trunc("day", func.now(), "UTC"))


async def _before_call() -> None:
    if not settings.openrouter_api_key:
        raise ModelsUnavailable("There is no OPENROUTER_API_KEY yet. Add it to .env and restart the API.")
    if _eval_since:
        if await spent(_eval_since) >= settings.eval_limit_usd:
            raise EvalLimitReached(f"The evals have spent their {settings.eval_limit_usd:.2f} dollars.")
    elif await spent_today() >= settings.daily_limit_usd:
        raise DailyLimitReached("Juniper House has used up its budget for today. Please come back tomorrow.")


def _same(choice: ModelChoice, answered: str) -> bool:
    """OpenRouter may add a date to the id, as in "anthropic/claude-haiku-5.5-20261015"."""
    return bool(re.fullmatch(re.escape(choice.id) + r"(-\d{8})?(:\w+)?", answered))


async def _record(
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
        db.add(
            ModelCall(
                role=role,
                model=choice.id,
                backup_for=backup_for,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                cost=cost,
                seconds=seconds,
            )
        )
    if backup_for and _eval_since:
        raise ModelsUnavailable(f"{backup_for} did not answer, and evals may not use another model.")


def _chat(role: str, max_tokens: int, **provider_rules) -> ChatOpenRouter:
    choice = MODELS[role]
    return ChatOpenRouter(
        model=choice.id,
        openrouter_api_key=settings.openrouter_api_key,
        max_tokens=max_tokens,
        reasoning={"effort": choice.effort},
        timeout=60_000,  # milliseconds
        openrouter_provider={**PROVIDER_RULES, **provider_rules},
    )


def _too_many_at_once(error: Exception) -> bool:
    """We asked too often in a minute (429), or for too much at one time (402). OpenRouter counts the longest answer
    that each running call could give, and an account with little credit may only have a little running."""
    status = getattr(error, "status_code", None)
    return status == 429 or (status == 402 and "in-flight" in str(error))


def _unavailable(what: str, error: Exception) -> ModelsUnavailable:
    """The type is enough to debug with. The full error can hold the prompt, so it is not shown."""
    status = getattr(error, "status_code", None) or getattr(getattr(error, "response", None), "status_code", None)
    if status == 402 and not _too_many_at_once(error):
        log.error("OpenRouter refused a call: the account has no credit left")
        return NoCreditLeft()
    return ModelsUnavailable(f"{what} ({type(error).__name__}). Please try again.")


async def _invoke(role: str, build, messages: Sequence[BaseMessage]):
    await _before_call()  # before build(), which fails without a key
    waits = iter(EVAL_RETRY_AFTER if _eval_since else RETRY_AFTER)
    try:
        while True:
            started = time.perf_counter()
            try:
                result = await build().ainvoke(list(messages))
                break
            except Exception as error:
                wait = next(waits, None) if _too_many_at_once(error) else None
                if wait is None:
                    raise
                log.warning("too many calls at once, so the %s waits %s seconds", role, wait)
                await asyncio.sleep(wait)
    except Exception as error:
        raise _unavailable("The model did not answer", error) from error
    raw = result["raw"] if isinstance(result, dict) else result
    usage = raw.usage_metadata or {}
    await _record(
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
    reply = await _invoke(role, lambda: _chat(role, room), messages)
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

    result = await _invoke(role, build, [SystemMessage(instructions), HumanMessage(material)])
    if result["parsed"] is None:
        raise ModelsUnavailable("The helper model gave an answer we could not read. Please try again.")
    return result["parsed"]


async def embed(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    await _before_call()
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
                    "provider": PROVIDER_RULES,
                },
            )
            response.raise_for_status()
            body = response.json()
            vectors = [row["embedding"] for row in sorted(body["data"], key=lambda row: row["index"])]
    except (httpx.HTTPError, KeyError, ValueError) as error:
        raise _unavailable("Embeddings failed", error) from error
    if len(vectors) != len(texts) or any(len(v) != EMBEDDING_SIZE for v in vectors):
        raise ModelsUnavailable("Embeddings came back in the wrong shape. Please try again.")
    usage = body.get("usage", {})
    await _record("embeddings", usage.get("prompt_tokens", 0), 0, usage.get("cost"), time.perf_counter() - started)
    return vectors
