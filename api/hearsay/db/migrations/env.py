import asyncio

from alembic import context
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import create_async_engine

from hearsay.config import settings
from hearsay.db.tables import Base


def ours(name, kind, _parents) -> bool:
    return kind != "table" or name in Base.metadata.tables  # LangGraph makes and changes its own tables


def run(connection):
    context.configure(connection=connection, target_metadata=Base.metadata, include_name=ours)
    with context.begin_transaction():
        context.run_migrations()


async def online():
    url = context.config.get_main_option("sqlalchemy.url") or settings.database_url
    engine = create_async_engine(url, poolclass=pool.NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(run)
    await engine.dispose()
    async with AsyncPostgresSaver.from_conn_string(url.replace("+psycopg", "")) as checkpoints:
        await checkpoints.setup()


asyncio.run(online())
