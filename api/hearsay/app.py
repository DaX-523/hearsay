from contextlib import asynccontextmanager

from fastapi import FastAPI

from hearsay import events
from hearsay.db.session import engine
from hearsay.jobs import broker
from hearsay.routes import case, cast, chat, house, live, notebook


@asynccontextmanager
async def lifespan(_: FastAPI):
    await broker.startup()
    yield
    await broker.shutdown()
    await events.redis.aclose()
    await engine.dispose()


app = FastAPI(title="Hearsay", lifespan=lifespan)
for part in (house, cast, chat, case, notebook, live):
    app.include_router(part.router)
