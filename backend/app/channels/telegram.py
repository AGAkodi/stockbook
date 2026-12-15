"""Telegram Bot API adapter (long polling). Same interface as the WhatsApp channel.

Telegram does not reveal a user's phone number, so unknown users are asked to share their
contact with a one-tap button; inbound links that phone to their staff row.
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx

from app.channels.base import ChannelName, IncomingMessage, MessageKind
from app.config import Settings

logger = logging.getLogger("stockbook.telegram")

API = "https://api.telegram.org"


@dataclass(slots=True)
class RawTelegramMessage:
    message_id: str
    sender: str
    kind: MessageKind
    ts: datetime
    text: str | None = None
    file_id: str | None = None
    media_mime: str | None = None
    media_filename: str | None = None
    contact_phone: str | None = None
    contact_is_sender: bool = False
    sender_name: str | None = None


def parse_update(update: dict[str, Any]) -> RawTelegramMessage | None:
    """Turn a getUpdates item into a raw message. Returns None for non-message updates."""
    m = update.get("message")
    if not m or "from" not in m:
        return None
    user = m["from"]
    raw = RawTelegramMessage(
        message_id=f"tg:{m['chat']['id']}:{m['message_id']}",
        sender=str(user["id"]),
        kind="unknown",
        ts=datetime.fromtimestamp(m.get("date", 0), tz=UTC),
        text=m.get("text") or m.get("caption"),
        sender_name=user.get("first_name"),
    )
    if "text" in m:
        raw.kind = "text"
    elif "photo" in m:
        raw.kind, raw.file_id, raw.media_mime = "image", m["photo"][-1]["file_id"], "image/jpeg"
    elif "voice" in m or "audio" in m:
        media = m.get("voice") or m["audio"]
        raw.kind, raw.file_id = "audio", media["file_id"]
        raw.media_mime = media.get("mime_type", "audio/ogg")
    elif "document" in m:
        doc = m["document"]
        raw.kind, raw.file_id = "document", doc["file_id"]
        raw.media_mime, raw.media_filename = doc.get("mime_type"), doc.get("file_name")
        if (raw.media_mime or "").startswith("image/"):
            raw.kind = "image"  # a photo sent "as file"
    elif "contact" in m:
        c = m["contact"]
        raw.kind = "contact"
        raw.contact_phone = c.get("phone_number")
        raw.contact_is_sender = c.get("user_id") == user["id"]
    return raw


class TelegramChannel:
    name: ChannelName = "telegram"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        token = (
            settings.telegram_bot_token.get_secret_value() if settings.telegram_bot_token else ""
        )
        self._token = token
        self._client = client or httpx.AsyncClient(timeout=60)
        self._username = settings.telegram_bot_username.lstrip("@")

    def _url(self, method: str) -> str:
        return f"{API}/bot{self._token}/{method}"

    async def _call(self, method: str, **params: Any) -> Any:
        resp = await self._client.post(self._url(method), json=params)
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram {method} failed: {data.get('description')}")
        return data["result"]

    async def send_text(self, to: str, text: str) -> None:
        await self._call("sendMessage", chat_id=int(to), text=text[:4096])

    async def send_alert(self, to: str, text: str) -> None:
        await self.send_text(to, text)  # Telegram has no 24h window

    async def send_onboarding(self, to: str, text: str) -> None:
        keyboard = {
            "keyboard": [[{"text": "Share my phone number", "request_contact": True}]],
            "one_time_keyboard": True,
            "resize_keyboard": True,
        }
        text += "\n\nIf the owner already added your number, tap the button below to share it."
        await self._call("sendMessage", chat_id=int(to), text=text, reply_markup=keyboard)

    async def chat_link(self) -> str:
        """https://t.me/<bot> so new owners and staff can find the bot."""
        if not self._username:
            try:
                self._username = (await self._call("getMe")).get("username", "")
            except Exception:  # link is a nicety; sign-up still works without it
                return ""
        return f"https://t.me/{self._username}" if self._username else ""

    async def download_file(self, file_id: str) -> bytes:
        info = await self._call("getFile", file_id=file_id)
        resp = await self._client.get(f"{API}/file/bot{self._token}/{info['file_path']}")
        resp.raise_for_status()
        return resp.content

    async def to_incoming(self, raw: RawTelegramMessage) -> IncomingMessage:
        media = await self.download_file(raw.file_id) if raw.file_id else None
        return IncomingMessage(
            channel="telegram",
            sender=raw.sender,
            kind=raw.kind,
            message_id=raw.message_id,
            text=raw.text,
            media_bytes=media,
            media_mime=raw.media_mime,
            media_filename=raw.media_filename,
            contact_phone=raw.contact_phone,
            contact_is_sender=raw.contact_is_sender,
            sender_name=raw.sender_name,
            ts=raw.ts,
        )

    async def poll_forever(self, dispatch: Any) -> None:
        """Long-poll getUpdates and dispatch each message. Cancel the task to stop."""
        await self._call("deleteWebhook")
        offset = 0
        while True:
            try:
                updates = await self._call("getUpdates", offset=offset, timeout=30)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("getUpdates failed; retrying in 5s")
                await asyncio.sleep(5)
                continue
            for update in updates:
                offset = update["update_id"] + 1
                raw = parse_update(update)
                if raw is None:
                    continue
                try:
                    await dispatch(await self.to_incoming(raw), self)
                except Exception:
                    logger.exception("Failed to process Telegram message %s", raw.message_id)
