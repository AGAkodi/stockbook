"""FastAPI app entry point."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.channels import whatsapp
from app.config import get_settings
from app.db import dispose_engine

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
# httpx logs full request URLs at INFO, and Telegram puts the bot token in the URL.
for _noisy in ("httpx", "httpcore"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)
logger = logging.getLogger("stockbook")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    if missing := settings.missing_required():
        # Names only, never values.
        logger.warning("Running without: %s", ", ".join(missing))

    poller: asyncio.Task[None] | None = None
    scheduler = None
    if settings.channel == "telegram" and settings.telegram_bot_token:
        from app.channels.telegram import TelegramChannel
        from app.inbound import handle_incoming
        from app.scheduler import start_scheduler

        telegram = TelegramChannel(settings)
        poller = asyncio.create_task(telegram.poll_forever(handle_incoming))
        scheduler = start_scheduler(telegram)
        logger.info("Telegram polling started; cash reminder at 20:00 %s", settings.timezone)
    yield
    if scheduler:
        scheduler.shutdown(wait=False)
    if poller:
        poller.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await poller
    await dispose_engine()


app = FastAPI(title="StockBook", version="0.1.0", lifespan=lifespan)
app.include_router(whatsapp.router)


@app.get("/health")
async def health() -> dict[str, str]:
    settings = get_settings()
    return {"status": "ok", "env": settings.app_env, "channel": settings.channel}
