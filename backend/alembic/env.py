"""Alembic environment. Uses the direct (non-pooler) Neon URL when available."""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.engine import Connection

from app.config import get_settings
from app.db import make_engine, to_asyncpg_url
from app.models import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _raw_url() -> str:
    s = get_settings()
    secret = s.database_url_direct or s.database_url
    if secret is None or not secret.get_secret_value():
        raise RuntimeError("Set DATABASE_URL_DIRECT (or DATABASE_URL) to run migrations")
    return secret.get_secret_value()


def run_migrations_offline() -> None:
    """`alembic upgrade head --sql`: print SQL without a database."""
    try:
        url = to_asyncpg_url(_raw_url())[0]
    except RuntimeError:
        url = "postgresql+asyncpg://offline/offline"
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def _do_run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    engine = make_engine(_raw_url(), pooled=False)
    async with engine.connect() as connection:
        await connection.run_sync(_do_run)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
