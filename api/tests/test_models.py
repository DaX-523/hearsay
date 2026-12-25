"""The real functions in models.py, with only the network replaced."""

import importlib.util
import os
import subprocess
import sys

import httpx
import pytest
from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy import select

import hearsay.models
from hearsay.config import EMBEDDING_SIZE, FAILED_SAFETY, MODEL_SETS, Settings
from hearsay.db.session import Session
from hearsay.db.tables import ModelCall
from scripts import samples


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


async def test_a_backup_never_answers_in_silence(real, monkeypatch, caplog):
    free = MODEL_SETS["free"]["writer"]
    monkeypatch.setitem(real.MODELS, "writer", free)
    sent = real._chat("writer", 100)._default_params
    assert (sent["model"], sent["models"]) == (free.id, [free.id, free.fallback.id])
    assert free.id.endswith(":free") and sent["reasoning"] == {"effort": "none"}
    for answered in (free.id, "nvidia/nemotron-3.5-super-vl-20261015:free"):
        monkeypatch.setattr(real, "_chat", lambda *_, name=answered: Chat(model_name=name))
        await real.write([HumanMessage("Hi")])
    assert caplog.records == [] and {(c.model, c.backup_for, c.cost) for c in await calls()} == {(free.id, None, 0)}
    for answered in (free.fallback.id, "someone/else"):
        monkeypatch.setattr(real, "_chat", lambda *_, name=answered: Chat(model_name=name))
        await real.write([HumanMessage("Hi")])
        assert "BACKUP MODEL" in caplog.text and f"{answered} answered" in caplog.text
        last = (await calls())[-1]
        assert (last.model, last.backup_for) == (answered, free.id)
    assert (await calls())[2].cost > 0, "at the price of the backup"


async def test_evals_have_no_backup(real, monkeypatch):
    free = MODEL_SETS["free"]["writer"]
    monkeypatch.setitem(real.MODELS, "writer", free)
    real.start_eval_mode()
    assert "models" not in real._chat("writer", 100)._default_params
    monkeypatch.setattr(real, "_chat", lambda *_: Chat(model_name=free.fallback.id))
    with pytest.raises(real.ModelsUnavailable, match="may not use another model"):
        await real.write([HumanMessage("Hi")])
    assert (await calls())[0].backup_for == free.id, "it is still paid for, so it is still saved"


def test_evals_refuse_free_models(real, monkeypatch):
    monkeypatch.setattr(real, "MODEL_SET", "free")
    with pytest.raises(real.ModelsUnavailable, match="MODEL_SET=real"):
        real.start_eval_mode()


def test_a_model_that_missed_a_safety_message_never_checks_one():
    for choices in MODEL_SETS.values():
        judge = choices["helper"]
        while judge:
            assert judge.id not in FAILED_SAFETY
            judge = judge.fallback


def test_haiku_is_the_default_and_the_day_stops_at_50_cents():
    """What a new clone gets, with no .env and nothing set."""
    code = "from hearsay import config as c; print(c.MODEL_SET, c.MODELS['writer'].id, c.settings.daily_limit_usd)"
    clean = {k: v for k, v in os.environ.items() if k not in ("MODEL_SET", "DAILY_LIMIT_USD")}
    code = "import pathlib; pathlib.Path.exists = lambda _: False; " + code
    out = subprocess.run([sys.executable, "-c", code], env=clean, capture_output=True, text=True, check=True).stdout  # noqa: S603
    assert out.split() == ["real", "anthropic/claude-haiku-5.5", "0.5"]


async def test_samples_hides_the_names_of_the_three_writers(fake, tmp_path):
    await samples.main(tmp_path)
    page, key = ((tmp_path / name).read_text() for name in ("samples.md", "samples_key.md"))
    assert page.count("Hello there.") == 30
    for writer in ("claude-haiku-5.5", "claude-sonnet-5.6", "deepseek-v4.1-flash-1214"):
        assert key.count(writer) == 10 and writer not in page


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


class Refused(Exception):
    status_code = 402

    def __init__(self, why="This request would exceed your available credits given your current in-flight requests."):
        super().__init__(why)


@pytest.mark.parametrize(("refusals", "answers"), [(1, True), (3, True), (4, False)])
async def test_too_many_calls_at_once_wait_a_moment(real, monkeypatch, refusals, answers):
    left = [Refused()] * refusals

    class Busy(Chat):
        async def ainvoke(self, messages):
            if left:
                raise left.pop()
            return await super().ainvoke(messages)

    monkeypatch.setattr(real, "_chat", lambda *_: Busy())
    monkeypatch.setattr(real, "RETRY_AFTER", (0, 0, 0))
    if answers:
        assert await real.write([HumanMessage("Hi")]) == "Hello."
        assert len(await calls()) == 1
    else:
        with pytest.raises(real.ModelsUnavailable, match="try again"):  # not the message about credit
            await real.write([HumanMessage("Hi")])


async def test_no_credit_left_is_not_tried_again(real, monkeypatch):
    tries = []

    class Empty(Chat):
        async def ainvoke(self, _):
            tries.append(1)
            raise Refused("Insufficient credits.")

    monkeypatch.setattr(real, "_chat", lambda *_: Empty())
    with pytest.raises(real.NoCreditLeft, match="no credit left") as told:
        await real.write([HumanMessage("Hi")])
    assert len(tries) == 1 and "try again" not in str(told.value)


async def test_embeddings_say_it_too_when_there_is_no_credit(real, monkeypatch):
    client = httpx.AsyncClient
    empty = httpx.MockTransport(lambda _: httpx.Response(402, json={"error": {"message": "Insufficient credits."}}))
    monkeypatch.setattr(real.httpx, "AsyncClient", lambda **_: client(transport=empty))
    with pytest.raises(real.NoCreditLeft):
        await real.embed(["a"])
