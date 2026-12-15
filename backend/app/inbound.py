"""Inbound pipeline: identify sender, audit-log, store media, route, reply (and log the reply).

Channel-agnostic: works on IncomingMessage and calls channel.send_* only.
"""

import logging
import uuid

from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.channels.base import Channel, IncomingMessage
from app.config import get_settings
from app.db import get_sessionmaker
from app.identity import Member, find_member, link_sender
from app.llm.client import LLMClient, get_llm
from app.models import Message
from app.router import Ctx, route_message
from app.storage import MediaStore, get_store, media_key

logger = logging.getLogger("stockbook.inbound")

ONBOARDING_TEXT = (
    "Welcome to StockBook! I can't find a shop for this number yet. "
    "If you work in a shop that uses StockBook, ask the owner to add your number."
)


def onboarding_text() -> str:
    url = get_settings().dashboard_url.rstrip("/")
    if not url:
        return ONBOARDING_TEXT
    return f"{ONBOARDING_TEXT}\nOwn a shop? Sign up free at {url}/signup"


async def log_inbound(
    session: AsyncSession, msg: IncomingMessage, shop_id: uuid.UUID | None
) -> uuid.UUID | None:
    """Insert the inbound message. Returns None if this message id was already logged."""
    stmt = (
        insert(Message)
        .values(
            id=uuid.uuid4(),
            shop_id=shop_id,
            direction="in",
            channel=msg.channel,
            sender=msg.sender,
            kind=msg.kind,
            body=msg.text,
            external_id=msg.message_id,
        )
        .on_conflict_do_nothing(index_elements=["external_id"])
        .returning(Message.id)
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def send_and_log(
    session: AsyncSession,
    channel: Channel,
    to: str,
    text: str,
    shop_id: uuid.UUID | None,
    *,
    onboarding: bool = False,
) -> None:
    """Send a reply and record it. For outbound rows, `sender` holds the recipient."""
    if onboarding:
        await channel.send_onboarding(to, text)
    else:
        await channel.send_text(to, text)
    await log_outbound(session, channel.name, to, text, shop_id)


async def log_outbound(
    session: AsyncSession, channel_name: str, to: str, text: str, shop_id: uuid.UUID | None
) -> None:
    session.add(
        Message(
            shop_id=shop_id,
            direction="out",
            channel=channel_name,
            sender=to,
            kind="text",
            body=text,
        )
    )
    await session.commit()


async def process(
    session: AsyncSession,
    msg: IncomingMessage,
    channel: Channel,
    store: MediaStore,
    llm: LLMClient | None = None,
) -> None:
    member: Member | None = await find_member(session, msg.channel, msg.sender)
    linked_now = False
    if member is None and msg.kind == "contact" and msg.contact_is_sender and msg.contact_phone:
        member = await link_sender(session, msg.channel, msg.sender, msg.contact_phone)
        linked_now = member is not None

    shop_id = member.shop_id if member else None
    row_id = await log_inbound(session, msg, shop_id)
    if row_id is None:
        logger.info("Duplicate message %s ignored", msg.message_id)
        await session.rollback()
        return

    source_ref = msg.message_id
    if msg.media_bytes:
        key = media_key(shop_id, msg.message_id, msg.ts, msg.media_mime, msg.media_filename)
        source_ref = await store.put(key, msg.media_bytes, msg.media_mime)
        await session.execute(
            update(Message).where(Message.id == row_id).values(media_ref=source_ref)
        )
    await session.commit()

    if member is None:
        await send_and_log(session, channel, msg.sender, onboarding_text(), None, onboarding=True)
        return
    if linked_now:
        who = f", {member.name}" if member.name else ""
        reply = f"Thanks{who}! You're now linked to {member.shop_name}."
    else:

        async def say(text: str) -> None:
            await send_and_log(session, channel, msg.sender, text, shop_id)

        async def send_to(address: str, text: str) -> None:
            await send_and_log(session, channel, address, text, shop_id)

        ctx = Ctx(session, msg, member, source_ref, say, llm or get_llm(), send_to, channel.name)
        reply = await route_message(ctx)
    await send_and_log(session, channel, msg.sender, reply, shop_id)


async def handle_incoming(msg: IncomingMessage, channel: Channel) -> None:
    """Entry point used by every channel adapter."""
    store = get_store(get_settings())
    async with get_sessionmaker()() as session:
        await process(session, msg, channel, store)
