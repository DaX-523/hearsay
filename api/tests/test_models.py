"""The real functions in models.py, with only the network replaced."""

import asyncio
import importlib.util
import json
import os
import subprocess
import sys

import httpx
import pytest
from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy import func, select

import hearsay.models
from hearsay.config import EMBEDDING_SIZE, FAILED_SAFETY, MODELS, WRITERS, Settings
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
    price = real.MODELS["writer"]
    assert (await calls())[0].cost == pytest.approx((1000 * price.usd_in + 100 * price.usd_out) / 1_000_000)


async def test_another_model_never_answers_in_silence(real, monkeypatch, caplog):
    ours = real.MODELS["writer"]
    for answered in (ours.id, f"{ours.id}-20261015"):
        monkeypatch.setattr(real, "_chat", lambda *_, name=answered: Chat(model_name=name))
        await real.write([HumanMessage("Hi")])
    assert caplog.records == []
    assert {(c.model, c.backup_for) for c in await calls()} == {(ours.id, None)}
    monkeypatch.setattr(real, "_chat", lambda *_: Chat(model_name="someone/else"))
    await real.write([HumanMessage("Hi")])
    assert "BACKUP MODEL" in caplog.text and "someone/else answered" in caplog.text
    last = (await calls())[-1]
    assert (last.model, last.backup_for) == ("someone/else", ours.id)


def test_no_call_may_go_to_a_provider_that_keeps_what_people_write(real):
    for role in real.MODELS:
        if role != "embeddings":  # test_embeddings looks at that one
            sent = real._chat(role, 100)._default_params
            assert sent["provider"]["data_collection"] == "deny" and "models" not in sent, "and we ask for no backup"
    shaped = real._chat("helper", 100, require_parameters=True)._default_params["provider"]
    price = {"prompt": "0.3000", "completion": "1.5000"}
    assert shaped == {"data_collection": "deny", "max_price": price, "require_parameters": True}


async def now():
    async with Session() as db:
        return await db.scalar(select(func.now()))


async def test_evals_accept_no_other_model(real, monkeypatch):
    real.start_eval_mode(await now())
    monkeypatch.setattr(real, "_chat", lambda *_: Chat(model_name="someone/else"))
    with pytest.raises(real.ModelsUnavailable, match="may not use another model"):
        await real.write([HumanMessage("Hi")])
    assert (await calls())[0].backup_for == real.MODELS["writer"].id, "it is still paid for, so it is still saved"


async def test_evals_refuse_a_writer_that_people_do_not_get(real, monkeypatch):
    monkeypatch.setattr(real, "WRITER", "haiku")
    with pytest.raises(real.ModelsUnavailable, match="WRITER=deepseek"):
        real.start_eval_mode(await now())


async def test_evals_have_their_own_limit(real, monkeypatch):
    monkeypatch.setattr(real, "_chat", lambda *_: Chat(cost=2.5))
    await real.write([HumanMessage("Hi")])  # over the daily limit already
    real.start_eval_mode(await now())
    monkeypatch.setattr(real, "settings", Settings(openrouter_api_key="test", eval_limit_usd=3))
    for _ in range(2):  # 0 and then 2.50 dollars spent by this run
        await real.write([HumanMessage("Hi")])
    with pytest.raises(real.EvalLimitReached, match="3.00 dollars"):
        await real.write([HumanMessage("Hi")])


def test_a_model_that_missed_a_safety_message_never_checks_one():
    assert MODELS["helper"].id not in FAILED_SAFETY
    assert WRITERS["deepseek"].id in FAILED_SAFETY, "it may write lines, and nothing else"


def in_a_new_process(**env):
    """What the settings are with no .env, and with only these set."""
    code = "from hearsay import config as c; s = c.settings; m = c.MODELS; "
    code += "print(m['writer'].id, m['helper'].id, s.daily_limit_usd, s.eval_limit_usd)"
    clean = {k: v for k, v in os.environ.items() if k not in ("WRITER", "DAILY_LIMIT_USD", "EVAL_LIMIT_USD")} | env
    code = "import pathlib; pathlib.Path.exists = lambda _: False; " + code
    return subprocess.run([sys.executable, "-c", code], env=clean, capture_output=True, text=True)  # noqa: S603


def test_what_a_new_clone_gets():
    haiku, deepseek = WRITERS["haiku"].id, WRITERS["deepseek"].id
    assert in_a_new_process().stdout.split() == [deepseek, haiku, "0.5", "3.0"], "Haiku does the checks"
    assert in_a_new_process(WRITER="haiku").stdout.split()[:2] == [haiku, haiku]
    assert "WRITER must be one of" in in_a_new_process(WRITER="nemotron").stderr
    assert "MODEL_SET is gone" in in_a_new_process(MODEL_SET="free").stderr, "never another model in silence"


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
        price = {"prompt": "0.0600", "completion": "0.0000"}
        assert json.loads(request.content)["provider"] == {"data_collection": "deny", "max_price": price}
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
    def __init__(
        self,
        status_code=402,
        why="This request would exceed your available credits given your current in-flight requests.",
    ):
        super().__init__(why)
        self.status_code = status_code


@pytest.mark.parametrize("status", [402, 429])
@pytest.mark.parametrize(("refusals", "answers"), [(1, True), (3, True), (4, False)])
async def test_too_many_calls_at_once_wait_a_moment(real, monkeypatch, refusals, answers, status):
    left = [Refused(status)] * refusals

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


async def test_evals_wait_longer_for_their_turn(real, monkeypatch):
    """OpenRouter lets a new account ask the judge 20 times a minute. In the first run, 28 scenes failed on that."""
    left, waited = [Refused(429)] * 6, []

    class Busy(Chat):
        async def ainvoke(self, messages):
            if left:
                raise left.pop()
            return await super().ainvoke(messages)

    async def wait(seconds):
        waited.append(seconds)

    monkeypatch.setattr(real, "_chat", lambda *_: Busy())
    monkeypatch.setattr(real.asyncio, "sleep", wait)
    real.start_eval_mode(await now())
    assert await real.write([HumanMessage("Hi")]) == "Hello."
    assert sum(waited) > 60, "longer than the minute that the limit is about"


async def test_no_credit_left_is_not_tried_again(real, monkeypatch):
    tries = []

    class Empty(Chat):
        async def ainvoke(self, _):
            tries.append(1)
            raise Refused(why="Insufficient credits.")

    monkeypatch.setattr(real, "_chat", lambda *_: Empty())
    with pytest.raises(real.NoCreditLeft, match="will not help") as told:
        await real.write([HumanMessage("Hi")])
    assert len(tries) == 1 and "try again" not in str(told.value)
    assert "openrouter" not in str(told.value).lower(), "a visitor does not need to know whose account it is"
    assert await calls() == [], "a call that was refused cost nothing"


# --- the budget holds, whatever happens to a call ---


async def test_a_hundred_calls_at_once_cannot_pass_the_limit_together(real, monkeypatch):
    """Each one looked at what was spent, saw nothing, and started. Now the money is set aside first."""
    monkeypatch.setattr(real, "settings", Settings(openrouter_api_key="test", daily_limit_usd=0.02))
    set_aside = []

    class Slow(Chat):
        async def ainvoke(self, messages):
            await asyncio.sleep(0.2)
            set_aside.append(await real.spent_today())
            return await super().ainvoke(messages)

    monkeypatch.setattr(real, "_chat", lambda *_: Slow(cost=0.0004))
    answers = await asyncio.gather(*[real.write([HumanMessage("Hi")]) for _ in range(100)], return_exceptions=True)
    said = [a for a in answers if a == "Hello."]
    assert said and all(isinstance(a, real.DailyLimitReached) for a in answers if a != "Hello.")
    assert len(said) < 100 and await real.spent_today() <= 0.02
    assert max(set_aside) <= 0.02, "even if every one of them had cost the most it can"
    assert {call.settled for call in await calls()} == {True}


class Lost(Chat):
    def __init__(self, error):
        self.error = error

    async def ainvoke(self, _):
        raise self.error


async def test_a_call_that_nobody_saw_the_end_of_still_counts(real, monkeypatch):
    monkeypatch.setattr(real, "_chat", lambda *_: Lost(httpx.ReadTimeout("too slow")))
    with pytest.raises(real.ModelsUnavailable, match="try again"):
        await real.write([HumanMessage("Hi")])
    [call] = await calls()
    assert not call.settled and call.cost > 0, "it may have been paid for, and one try is all it gets"

    class Forever(Chat):
        async def ainvoke(self, _):
            await asyncio.sleep(60)

    monkeypatch.setattr(real, "_chat", lambda *_: Forever())
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(real.write([HumanMessage("Hi")]), 0.2)
    assert [c.settled for c in await calls()] == [False, False]


@pytest.mark.parametrize("error", [Refused(500, "Broken."), Refused(503, "Busy."), httpx.ConnectError("no line")])
async def test_a_server_that_says_no_is_asked_again_for_free(real, monkeypatch, error):
    tries = []

    class Down(Lost):
        async def ainvoke(self, _):
            tries.append(1)
            raise self.error

    monkeypatch.setattr(real, "_chat", lambda *_: Down(error))
    monkeypatch.setattr(real, "RETRY_AFTER", (0, 0))
    with pytest.raises(real.ModelsUnavailable, match="try again"):
        await real.write([HumanMessage("Hi")])
    assert len(tries) == 3 and await calls() == []


async def test_one_call_is_one_request(real, monkeypatch):
    """The package under us sent a failing call again for up to 5 minutes, and told nobody. This is a real server."""
    seen = []

    async def answer(reader, writer):
        seen.append(await reader.readuntil(b"\r\n\r\n"))
        writer.write(b"HTTP/1.1 500 Oops\r\nContent-Type: application/json\r\nContent-Length: 2\r\n\r\n{}")
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(answer, "127.0.0.1", 0)
    monkeypatch.setenv("OPENROUTER_API_BASE", f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}")
    monkeypatch.setattr(real, "RETRY_AFTER", ())
    async with server:
        with pytest.raises(real.ModelsUnavailable):
            await asyncio.wait_for(real.write([HumanMessage("Hi")]), 20)
    assert len(seen) == 1


def test_no_provider_may_ask_for_much_more_than_the_usual_price(real):
    for role, choice in real.MODELS.items():
        if role != "embeddings":
            sent = real._chat(role, 100)._default_params["provider"]["max_price"]
            assert float(sent["prompt"]) == pytest.approx(3 * choice.usd_in)
            assert float(sent["completion"]) == pytest.approx(3 * choice.usd_out)


@pytest.mark.parametrize(("env", "secure"), [({}, "False"), ({"WEB_ORIGINS": "https://hearsay.example"}, "True")])
def test_a_site_on_https_has_a_cookie_for_https_only(env, secure):
    code = "from hearsay.config import settings; print(settings.secure_cookie)"
    clean = {k: v for k, v in os.environ.items() if k not in ("WEB_ORIGINS", "SECURE_COOKIE")}
    done = subprocess.run([sys.executable, "-c", code], env=clean | env, capture_output=True, text=True)  # noqa: S603
    assert done.stdout.strip() == secure


async def test_embeddings_say_it_too_when_there_is_no_credit(real, monkeypatch):
    client = httpx.AsyncClient
    empty = httpx.MockTransport(lambda _: httpx.Response(402, json={"error": {"message": "Insufficient credits."}}))
    monkeypatch.setattr(real.httpx, "AsyncClient", lambda **_: client(transport=empty))
    with pytest.raises(real.NoCreditLeft):
        await real.embed(["a"])
