"""Timed jobs. For the demo, APScheduler runs inside the API process."""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import reports
from app.channels.base import Channel
from app.config import get_settings
from app.db import get_sessionmaker
from app.fmt import local_today, local_tz
from app.identity import address_for, owner_addresses
from app.inbound import log_outbound
from app.ledger import current_stock
from app.llm.client import get_llm
from app.models import CashCount, Shop, Staff

logger = logging.getLogger("stockbook.scheduler")

CASH_REMINDER_TEXT = (
    "Good evening! Please send today's cash count before you close, e.g. 45000 or cash 45k."
)


@dataclass(frozen=True, slots=True)
class Recipient:
    shop_id: uuid.UUID
    address: str  # what channel.send_text takes: phone (WhatsApp) or chat id (Telegram)


async def cash_reminder_recipients(session: AsyncSession, channel_name: str) -> list[Recipient]:
    """Staff (or the owner, if a shop has no reachable staff) of shops with no cash today."""
    today = local_today()
    has_cash = exists().where(CashCount.shop_id == Shop.id, CashCount.date == today)
    shops = (await session.execute(select(Shop).where(~has_cash))).scalars().all()
    out: list[Recipient] = []
    for shop in shops:
        people = (await session.execute(select(Staff).where(Staff.shop_id == shop.id))).scalars()
        by_role: dict[str, list[str]] = {"staff": [], "owner": []}
        for person in people:
            if (addr := address_for(person, channel_name)) is not None:
                by_role.setdefault(person.role or "staff", []).append(addr)
        targets = by_role["staff"] or by_role["owner"]
        if not targets:
            logger.info("Shop %s has no one reachable for the cash reminder", shop.id)
        out += [Recipient(shop.id, a) for a in targets]
    return out


async def send_cash_reminders(channel: Channel) -> int:
    async with get_sessionmaker()() as session:
        recipients = await cash_reminder_recipients(session, channel.name)
        for r in recipients:
            try:
                await channel.send_alert(r.address, CASH_REMINDER_TEXT)
            except Exception:
                logger.exception("Cash reminder failed for shop %s", r.shop_id)
                continue
            await log_outbound(session, channel.name, r.address, CASH_REMINDER_TEXT, r.shop_id)
    return len(recipients)


def _sender(session: AsyncSession, channel: Channel, shop_id: uuid.UUID):
    async def send(address: str, text: str) -> None:
        await channel.send_alert(address, text)
        await log_outbound(session, channel.name, address, text, shop_id)

    return send


async def send_evening_alerts(channel: Channel) -> int:
    """Alerts for counts nobody confirmed with "ok" within 30 minutes."""
    sent = 0
    async with get_sessionmaker()() as session:
        for shop_id in (await session.execute(select(Shop.id))).scalars().all():
            try:
                sent += await reports.send_due_alerts(
                    session,
                    get_llm(),
                    shop_id,
                    channel.name,
                    _sender(session, channel, shop_id),
                    older_than=timedelta(minutes=30),
                )
            except Exception:
                logger.exception("Evening alerts failed for shop %s", shop_id)
    return sent


async def send_weekly_reports(channel: Channel) -> int:
    sent = 0
    async with get_sessionmaker()() as session:
        for shop_id in (await session.execute(select(Shop.id))).scalars().all():
            try:
                stock = await current_stock(session, shop_id)
                text = await reports.weekly_report(
                    session, shop_id, datetime.now(local_tz()), stock
                )
                send = _sender(session, channel, shop_id)
                for address in await owner_addresses(session, shop_id, channel.name):
                    await send(address, text)
                    sent += 1
            except Exception:
                logger.exception("Weekly report failed for shop %s", shop_id)
    return sent


def start_scheduler(channel: Channel) -> AsyncIOScheduler:
    tz = get_settings().timezone
    scheduler = AsyncIOScheduler(timezone=tz)
    scheduler.add_job(
        send_cash_reminders,
        CronTrigger(hour=20, minute=0, timezone=tz),
        args=[channel],
        id="cash_reminder",
        misfire_grace_time=1800,
        coalesce=True,
    )
    scheduler.add_job(
        send_evening_alerts,
        CronTrigger(hour=21, minute=30, timezone=tz),
        args=[channel],
        id="evening_alerts",
        misfire_grace_time=1800,
        coalesce=True,
    )
    scheduler.add_job(
        send_weekly_reports,
        CronTrigger(day_of_week="sun", hour=19, minute=0, timezone=tz),
        args=[channel],
        id="weekly_report",
        misfire_grace_time=3600,
        coalesce=True,
    )
    scheduler.start()
    return scheduler
