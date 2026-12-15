"""Message kind -> handler.

Order: an open question for this person first, then by message kind. Channel-agnostic:
handlers get a Ctx and return the reply text; ``ctx.say`` sends interim messages.
"""

import logging
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app import reports
from app.channels.base import IncomingMessage
from app.fmt import local_today
from app.handlers import cash, chat, restocks, shelf, statements, team
from app.identity import Member
from app.llm.client import LLMClient, LLMError, get_llm
from app.llm.prompts import RESTOCK_INTENT
from app.pending import get_pending
from app.schemas import TextIntent
from app.speech import transcribe

logger = logging.getLogger("stockbook.router")

_SHEET_MIMES = {
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


class Route(StrEnum):
    STATEMENT_PDF = "statement_pdf"
    STATEMENT_CSV = "statement_csv"
    STATEMENT_SHEET = "statement_sheet"
    DOCUMENT_OTHER = "document_other"
    VOICE = "voice"
    PHOTO = "photo"
    TEXT = "text"
    CONTACT = "contact"
    UNSUPPORTED = "unsupported"


def detect_route(msg: IncomingMessage) -> Route:
    mime = (msg.media_mime or "").split(";")[0].strip().lower()
    ext = Path(msg.media_filename).suffix.lower() if msg.media_filename else ""
    match msg.kind:
        case "document":
            if mime == "application/pdf" or ext == ".pdf":
                return Route.STATEMENT_PDF
            if mime in ("text/csv", "application/csv") or ext == ".csv":
                return Route.STATEMENT_CSV
            if mime in _SHEET_MIMES or ext in (".xlsx", ".xls"):
                return Route.STATEMENT_SHEET
            if mime.startswith("image/"):
                return Route.PHOTO
            return Route.DOCUMENT_OTHER
        case "audio":
            return Route.VOICE
        case "image":
            return Route.PHOTO
        case "text":
            return Route.TEXT if (msg.text or "").strip() else Route.UNSUPPORTED
        case "contact":
            return Route.CONTACT
        case _:
            return Route.UNSUPPORTED


_ECHO = {
    Route.STATEMENT_PDF: "Got a PDF",
    Route.STATEMENT_CSV: "Got a CSV file",
    Route.STATEMENT_SHEET: "Got an Excel file",
    Route.DOCUMENT_OTHER: "Got a document, but I can only read PDF, CSV or Excel statements",
    Route.VOICE: "Got a voice note",
    Route.PHOTO: "Got a photo",
    Route.CONTACT: "Got a contact",
    Route.UNSUPPORTED: "I can't read this kind of message yet. Send text, a voice note, a photo "
    "or a statement file",
}


def echo_reply(msg: IncomingMessage) -> str:
    route = detect_route(msg)
    if route is Route.TEXT:
        text = (msg.text or "").strip()
        preview = text if len(text) <= 80 else text[:77] + "..."
        return f'Got your message: "{preview}"'
    return _ECHO[route]


WORKING = "Working on it..."
HELP = (
    "Send me:\n- a voice note or text of what you bought, e.g. 20 carton Indomie\n"
    "- a photo of your shelf to count stock\n- a supplier receipt photo\n"
    "- today's cash, e.g. cash 45000"
)
OWNER_HELP = (
    "\n\nAs the owner you can also send:\n- report, for this week's figures\n"
    "- team, to see your staff\n- add Musa 0803 123 4567, to add a staff number\n"
    "- remove Musa, to remove someone"
)
TRY_AGAIN = "Sorry, I couldn't process that just now. Please try again in a minute."


@dataclass
class Ctx:
    session: AsyncSession
    msg: IncomingMessage
    member: Member
    source_ref: str  # storage path for media, else the message id
    say: Callable[[str], Awaitable[None]]
    llm: LLMClient
    send_to: Callable[[str, str], Awaitable[None]]  # (address, text): e.g. alert the owner
    channel_name: str

    @property
    def shop_id(self) -> uuid.UUID:
        return self.member.shop_id

    @property
    def staff_id(self) -> uuid.UUID | None:
        return self.member.staff_id


async def route_message(ctx: Ctx) -> str:
    """Return the reply for a message from a known shop member."""
    try:
        return await _route(ctx)
    except LLMError:
        logger.exception("Model call failed for message %s", ctx.msg.message_id)
        await ctx.session.rollback()
        return TRY_AGAIN


async def _route(ctx: Ctx) -> str:
    route = detect_route(ctx.msg)
    text = (ctx.msg.text or "").strip()

    if route is Route.TEXT and (reply := await _answer_pending(ctx, text)) is not None:
        return reply

    match route:
        case Route.TEXT:
            return await _text(ctx, text)
        case Route.VOICE:
            await ctx.say(WORKING)
            items = await restocks.load_items(ctx.session, ctx.shop_id)
            heard = await transcribe(ctx.llm, ctx.msg.media_bytes or b"", ctx.msg.media_mime, items)
            if not heard:
                return "I couldn't hear anything in that voice note. Please try again."
            lines = await restocks.parse_restock_text(ctx.llm, heard)
            if not lines:
                return f'I heard: "{heard}". I can only log restocks by voice for now. ' + HELP
            return await restocks.start_restock(
                ctx.session,
                ctx.shop_id,
                ctx.staff_id,
                lines,
                source="voice",
                source_ref=ctx.source_ref,
                confidence=0.9,
            )
        case Route.PHOTO:
            return await _photo(ctx)
        case Route.STATEMENT_PDF | Route.STATEMENT_CSV | Route.STATEMENT_SHEET:
            await ctx.say(WORKING)
            return await _statement(ctx, ctx.msg.media_mime or "")
        case _:
            return echo_reply(ctx.msg)


async def _answer_pending(ctx: Ctx, text: str) -> str | None:
    pending = await get_pending(ctx.session, ctx.staff_id)
    if pending is None:
        return None
    payload = dict(pending.payload)
    if pending.kind == "restock_confirm":
        return await restocks.answer_confirm(ctx.session, ctx.staff_id, payload, text)
    if pending.kind == "new_item":
        return await restocks.answer_new_item(ctx.session, ctx.shop_id, ctx.staff_id, payload, text)
    if pending.kind == "money_check":
        return await statements.answer_money_check(ctx.session, ctx.staff_id, payload, text)
    if pending.kind == "shelf_review":
        items = await restocks.load_items(ctx.session, ctx.shop_id)
        reply = await shelf.answer_shelf_review(
            ctx.session, ctx.shop_id, ctx.staff_id, payload, text, items
        )
        if reply is not None and await get_pending(ctx.session, ctx.staff_id) is None:
            # Counts checked: tell the owner if the period shows a gap.
            await reports.send_due_alerts(
                ctx.session, ctx.llm, ctx.shop_id, ctx.channel_name, ctx.send_to
            )
        return reply
    return None


async def _text(ctx: Ctx, text: str) -> str:
    if (cmd := team.parse_team_command(text)) is not None:
        from datetime import datetime

        from app.config import get_settings
        from app.fmt import local_tz

        bot = get_settings().telegram_bot_username.lstrip("@")
        return await team.handle_team(
            ctx.session,
            ctx.shop_id,
            ctx.member.shop_name,
            ctx.member.role,
            cmd,
            datetime.now(local_tz()),
            f"https://t.me/{bot}" if bot and ctx.channel_name == "telegram" else "",
        )
    if (amount := cash.parse_cash(text)) is not None:
        return await cash.record_cash(
            ctx.session, ctx.shop_id, ctx.staff_id, local_today(), amount, ctx.source_ref
        )
    if text.lower().strip("/ ") in ("start", "help", "menu", "hi", "hello"):
        return HELP + (OWNER_HELP if ctx.member.role == "owner" else "")
    if text.lower().strip("/ .!") in ("report", "weekly report", "my report"):
        from datetime import datetime

        from app.fmt import local_tz
        from app.ledger import current_stock

        stock = await current_stock(ctx.session, ctx.shop_id)
        return await reports.weekly_report(
            ctx.session, ctx.shop_id, datetime.now(local_tz()), stock
        )
    intent = (await ctx.llm.extract(TextIntent, RESTOCK_INTENT, text, role="fast")).intent
    if intent == "restock":
        lines = await restocks.parse_restock_text(ctx.llm, text)
        return await restocks.start_restock(
            ctx.session,
            ctx.shop_id,
            ctx.staff_id,
            lines,
            source="manual",
            source_ref=ctx.source_ref,
        )
    if intent == "question":
        return await chat.answer_question(ctx.session, ctx.llm, ctx.shop_id, text)
    return HELP


async def _statement(ctx: Ctx, mime: str) -> str:
    return await statements.handle_statement(
        ctx.session,
        ctx.llm,
        ctx.shop_id,
        ctx.staff_id,
        ctx.msg.media_bytes or b"",
        mime,
        ctx.msg.media_filename or "",
        ctx.source_ref,
    )


async def _photo(ctx: Ctx) -> str:
    await ctx.say(WORKING)
    items = await restocks.load_items(ctx.session, ctx.shop_id)
    reading = await shelf.read_photo(
        ctx.llm, ctx.msg.media_bytes or b"", ctx.msg.media_mime or "image/jpeg", items
    )
    if reading.photo_kind == "shelf":
        return await shelf.save_shelf_counts(
            ctx.session, ctx.shop_id, ctx.staff_id, reading.shelf_counts, items, ctx.source_ref
        )
    if reading.photo_kind == "receipt":
        if not reading.receipt_lines:
            return "I couldn't read the items on that receipt. Try a flatter, brighter photo."
        return await restocks.start_restock(
            ctx.session,
            ctx.shop_id,
            ctx.staff_id,
            reading.receipt_lines,
            source="receipt",
            source_ref=ctx.source_ref,
            confidence=0.85,
        )
    if reading.photo_kind == "statement":
        return await _statement(ctx, "image/jpeg")
    return "I couldn't see a shelf or a receipt in that photo. " + HELP


__all__ = ["Ctx", "Route", "detect_route", "echo_reply", "get_llm", "route_message"]
