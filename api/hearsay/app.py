from contextlib import asynccontextmanager

from fastapi import FastAPI

from hearsay import events, limits
from hearsay.db.session import engine
from hearsay.jobs import broker
from hearsay.routes import case, cast, chat, house, live, notebook

PARTS = (house, cast, chat, case, notebook, live)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await broker.startup()
    yield
    await broker.shutdown()
    await events.redis.aclose()
    await engine.dispose()


# No list of all the routes for strangers: /docs and /openapi.json are off.
app = FastAPI(title="Hearsay", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(limits.Guard)
for part in PARTS:
    app.include_router(part.router)
