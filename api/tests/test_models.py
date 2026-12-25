"""The real functions in models.py, with only the network replaced."""

import importlib.util

import httpx
import pytest
from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy import select

import hearsay.models
from hearsay.config import EMBEDDING_SIZE, MODEL_SETS, Settings
from hearsay.db.session import Session
from hearsay.db.tables import ModelCall


@pytest.fixture
def real():
    """A fresh copy of models.py, because the shared one is replaced by the fake model."""
    spec = importlib.util.spec_from_file_location("real_models", hearsay.models.__file__)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Chat:
    def __init__(self, **metadata):
        self.metadata = metadata

    async def ainvoke(self, _):
        return AIMessage(
            "Hello.",
            response_metadata=self.metadata,
            usage_metadata={"input_tokens": 1000, "output_tokens": 100, "total_tokens": 1100},
        )


async def calls():
    async with Session() as db:
        return list(await db.scalars(select(ModelCall).order_by(ModelCall.id)))


async def test_the_reported_cost_is_saved(real, monkeypatch):
    monkeypatch.setattr(real, "_chat", lambda *_: Chat(cost=0.0123))
    assert await real.write([HumanMessage("Hi")]) == "Hello."
    [call] = await calls()
    assert (call.role, call.cost, call.tokens_in, call.tokens_out) == ("writer", 0.0123, 1000, 100)


async def test_the_cost_is_worked_out_when_none_is_reported(real, monkeypatch):
    monkeypatch.setattr(real, "_chat", lambda *_: Chat())
    await real.write([HumanMessage("Hi")])
    assert (await calls())[0].cost == pytest.approx(0.00015)


async def test_the_free_set_names_its_fallback_and_saves_who_answered(real, monkeypatch):
    free = MODEL_SETS["free"]["writer"]
    monkeypatch.setitem(real.MODELS, "writer", free)
    sent = real._chat("writer", 100)._default_params
    assert (sent["model"], sent["models"]) == (free.id, [free.id, free.fallback.id])
    assert free.id.endswith(":free") and sent["reasoning"] == {"effort": "none"}
    for answered in (free.id, "nvidia/nemotron-3.5-super-vl-20261015", free.fallback.id):
        monkeypatch.setattr(real, "_chat", lambda *_, name=answered: Chat(model_name=name))
        await real.write([HumanMessage("Hi")])
    assert [(c.model, c.cost > 0) for c in await calls()] == [
        (free.id, False),
        (free.id, False),
        (free.fallback.id, True),
    ]


def test_the_real_set_has_no_fallback(real):
    assert "models" not in real._chat("writer", 100)._default_params


async def test_everything_stops_at_the_daily_limit(real, monkeypatch):
    monkeypatch.setattr(real, "_chat", lambda *_: Chat(cost=2.0))
    await real.write([HumanMessage("Hi")])
    for call in (real.write([HumanMessage("Hi")]), real.embed(["Hi"])):
        with pytest.raises(real.DailyLimitReached, match="come back tomorrow"):
            await call
    assert len(await calls()) == 1


async def test_no_key_gives_a_plain_message(real, monkeypatch):
    monkeypatch.setattr(real, "settings", Settings(openrouter_api_key=""))
    with pytest.raises(real.ModelsUnavailable, match="Add it to .env"):
        await real.write([HumanMessage("Hi")])


async def test_embeddings(real, monkeypatch):
    def answer(request):
        assert request.headers["authorization"].startswith("Bearer ")
        rows = [{"index": i, "embedding": [float(i)] * EMBEDDING_SIZE} for i in (1, 0)]
        return httpx.Response(200, json={"data": rows, "usage": {"prompt_tokens": 7, "cost": 0.0001}})

    client = httpx.AsyncClient
    monkeypatch.setattr(real.httpx, "AsyncClient", lambda **_: client(transport=httpx.MockTransport(answer)))
    vectors = await real.embed(["a", "b"])
    assert [v[0] for v in vectors] == [0.0, 1.0], "back in the order we asked"
    assert (await calls())[0].cost == 0.0001


def test_keys_are_not_in_the_settings_text():
    assert "sk-secret" not in repr(Settings(openrouter_api_key="sk-secret", session_secret="sk-secret"))  # noqa: S106
