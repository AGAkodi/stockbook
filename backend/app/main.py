"""FastAPI app entry point. Routers and the scheduler are added in later phases."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings

logger = logging.getLogger("stockbook")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    if missing := settings.missing_required():
        # Names only, never values.
        logger.warning("Running without: %s", ", ".join(missing))
    yield


app = FastAPI(title="StockBook", version="0.1.0", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    settings = get_settings()
    return {"status": "ok", "env": settings.app_env, "channel": settings.channel}
