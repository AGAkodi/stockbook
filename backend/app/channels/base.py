"""Channel-agnostic message types. Nothing outside app/channels/ knows WhatsApp or Telegram."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal, Protocol

ChannelName = Literal["whatsapp", "telegram"]
MessageKind = Literal["text", "audio", "image", "document", "contact", "unknown"]


@dataclass(slots=True)
class IncomingMessage:
    channel: ChannelName
    sender: str  # WhatsApp: phone digits (2348...). Telegram: numeric user id as text.
    kind: MessageKind
    message_id: str
    text: str | None = None  # message text or media caption
    media_bytes: bytes | None = None
    media_mime: str | None = None
    media_filename: str | None = None
    contact_phone: str | None = None  # kind == "contact": the shared phone number
    contact_is_sender: bool = False  # the shared contact is the sender's own number
    sender_name: str | None = None
    ts: datetime = field(default_factory=lambda: datetime.now(UTC))


class Channel(Protocol):
    name: ChannelName

    async def send_text(self, to: str, text: str) -> None:
        """Send a plain text reply."""
        ...

    async def send_alert(self, to: str, text: str) -> None:
        """Send a proactive alert. Uses an approved template when the channel requires one."""
        ...

    async def send_onboarding(self, to: str, text: str) -> None:
        """Reply to an unknown sender. A channel may attach a way to identify themselves."""
        ...

    async def chat_link(self) -> str:
        """A link people can tap to open a chat with StockBook, or "" if unknown."""
        ...
