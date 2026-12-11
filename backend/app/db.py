"""Async engine and session for Neon Postgres."""

from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import uuid4

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import get_settings

# libpq query params that asyncpg does not understand. sslmode is turned into connect_args.
_LIBPQ_ONLY = {"sslmode", "channel_binding", "sslrootcert", "options"}


def to_asyncpg_url(raw: str) -> tuple[str, dict[str, Any]]:
    """Turn a Neon/libpq URL into a SQLAlchemy asyncpg URL plus connect_args.

    Neon gives `postgresql://...?sslmode=require&channel_binding=require`; asyncpg wants
    `postgresql+asyncpg://...` and `ssl=` as a connect argument.
    """
    parts = urlsplit(raw.strip())
    scheme = parts.scheme
    if scheme in ("postgres", "postgresql", "postgresql+psycopg2"):
        scheme = "postgresql+asyncpg"
    if scheme != "postgresql+asyncpg":
        raise ValueError("DATABASE_URL must be a Postgres URL")

    query = dict(parse_qsl(parts.query))
    connect_args: dict[str, Any] = {}
    sslmode = query.get("sslmode") or query.pop("ssl", None)
    if sslmode and sslmode != "disable":
        connect_args["ssl"] = "require"
    kept = {k: v for k, v in query.items() if k not in _LIBPQ_ONLY}
    url = urlunsplit((scheme, parts.netloc, parts.path, urlencode(kept), parts.fragment))
    return url, connect_args


def make_engine(raw_url: str, *, pooled: bool = True) -> AsyncEngine:
    url, connect_args = to_asyncpg_url(raw_url)
    if pooled:
        # Neon's pooler is PgBouncer in transaction mode: no cached prepared statements.
        connect_args |= {
            "statement_cache_size": 0,
            "prepared_statement_name_func": lambda: f"__asyncpg_{uuid4()}__",
        }
    return create_async_engine(url, connect_args=connect_args, pool_pre_ping=True)


_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    global _engine, _sessionmaker
    if _sessionmaker is None:
        settings = get_settings()
        if not settings.database_url:
            raise RuntimeError("DATABASE_URL is not set")
        _engine = make_engine(settings.database_url.get_secret_value())
        _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False)
    return _sessionmaker


async def get_session() -> AsyncIterator[AsyncSession]:
    async with get_sessionmaker()() as session:
        yield session


async def dispose_engine() -> None:
    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
    _engine, _sessionmaker = None, None
