"""Message kind -> handler. Phase 1: echo mode (reply with what was detected)."""

from enum import StrEnum
from pathlib import Path

from app.channels.base import IncomingMessage
from app.identity import Member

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


async def route_message(msg: IncomingMessage, member: Member) -> str:
    """Return the reply for a message from a known shop member."""
    return echo_reply(msg)
