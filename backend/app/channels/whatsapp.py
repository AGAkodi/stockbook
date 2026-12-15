"""WhatsApp Cloud API adapter: webhook verify, signature check, parse, media download, send."""

import hashlib
import hmac
import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response

from app.channels.base import ChannelName, IncomingMessage, MessageKind
from app.config import Settings, get_settings

logger = logging.getLogger("stockbook.whatsapp")

GRAPH = "https://graph.facebook.com"
OUTSIDE_WINDOW_CODE = 131047  # "Re-engagement message": more than 24h since the user wrote

_KIND_MAP: dict[str, MessageKind] = {
    "text": "text",
    "image": "image",
    "audio": "audio",
    "document": "document",
    "contacts": "contact",
    "interactive": "text",
    "button": "text",
}


class WhatsAppError(Exception):
    def __init__(self, status: int, code: int | None, message: str) -> None:
        super().__init__(f"WhatsApp API {status} (code {code}): {message}")
        self.status = status
        self.code = code


# ---------- pure helpers (no I/O) ----------


def verify_subscription(mode: str | None, token: str | None, expected: str) -> bool:
    return mode == "subscribe" and bool(expected) and hmac.compare_digest(token or "", expected)


def verify_signature(body: bytes, header: str | None, app_secret: str) -> bool:
    """Check X-Hub-Signature-256 = 'sha256=' + HMAC-SHA256(app_secret, raw body)."""
    if not header or not app_secret or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(header.removeprefix("sha256="), expected)


@dataclass(slots=True)
class RawWhatsAppMessage:
    """A parsed webhook message whose media (if any) has not been downloaded yet."""

    message_id: str
    sender: str
    kind: MessageKind
    ts: datetime
    text: str | None = None
    media_id: str | None = None
    media_mime: str | None = None
    media_filename: str | None = None
    contact_phone: str | None = None
    sender_name: str | None = None


def parse_webhook(payload: dict[str, Any]) -> list[RawWhatsAppMessage]:
    """Extract user messages from a webhook payload. Status updates are ignored."""
    out: list[RawWhatsAppMessage] = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            names = {
                c.get("wa_id"): c.get("profile", {}).get("name") for c in value.get("contacts", [])
            }
            for m in value.get("messages", []):
                out.append(_parse_message(m, names))
    return out


def _parse_message(m: dict[str, Any], names: dict[str, str | None]) -> RawWhatsAppMessage:
    wa_type = m.get("type", "")
    sender = m.get("from", "")
    raw = RawWhatsAppMessage(
        message_id=m.get("id", ""),
        sender=sender,
        kind=_KIND_MAP.get(wa_type, "unknown"),
        ts=datetime.fromtimestamp(int(m.get("timestamp", "0")), tz=UTC),
        sender_name=names.get(sender),
    )
    if wa_type == "text":
        raw.text = m.get("text", {}).get("body")
    elif wa_type in ("image", "audio", "document"):
        media = m.get(wa_type, {})
        raw.media_id = media.get("id")
        raw.media_mime = media.get("mime_type")
        raw.media_filename = media.get("filename")
        raw.text = media.get("caption")
    elif wa_type == "contacts":
        phones = (m.get("contacts") or [{}])[0].get("phones") or [{}]
        raw.contact_phone = phones[0].get("wa_id") or phones[0].get("phone")
    elif wa_type == "interactive":
        inter = m.get("interactive", {})
        reply = inter.get("button_reply") or inter.get("list_reply") or {}
        raw.text = reply.get("title") or reply.get("id")
    elif wa_type == "button":
        raw.text = m.get("button", {}).get("text")
    return raw


def template_param(text: str) -> str:
    """Template body params may not contain newlines, tabs or 4+ spaces in a row."""
    return re.sub(r"\s{2,}", " ", text.replace("\n", " ").replace("\t", " ")).strip()[:1024]


# ---------- the channel ----------


class WhatsAppChannel:
    name: ChannelName = "whatsapp"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._s = settings
        self._client = client or httpx.AsyncClient(timeout=30)

    def _auth(self) -> dict[str, str]:
        token = self._s.wa_access_token.get_secret_value() if self._s.wa_access_token else ""
        return {"Authorization": f"Bearer {token}"}

    def _url(self, path: str) -> str:
        return f"{GRAPH}/{self._s.wa_graph_version}/{path}"

    async def _post_message(self, body: dict[str, Any]) -> dict[str, Any]:
        resp = await self._client.post(
            self._url(f"{self._s.wa_phone_number_id}/messages"),
            json={"messaging_product": "whatsapp", **body},
            headers=self._auth(),
        )
        if resp.status_code >= 400:
            err = resp.json().get("error", {}) if resp.content else {}
            raise WhatsAppError(resp.status_code, err.get("code"), err.get("message", ""))
        return resp.json()

    async def send_text(self, to: str, text: str) -> None:
        await self._post_message({"to": to, "type": "text", "text": {"body": text[:4096]}})

    async def send_template(self, to: str, name: str, params: list[str], lang: str = "en") -> None:
        component = {
            "type": "body",
            "parameters": [{"type": "text", "text": template_param(p)} for p in params],
        }
        await self._post_message(
            {
                "to": to,
                "type": "template",
                "template": {"name": name, "language": {"code": lang}, "components": [component]},
            }
        )

    async def send_alert(self, to: str, text: str) -> None:
        """Free-form inside the 24h window; approved utility template outside it."""
        try:
            await self.send_text(to, text)
        except WhatsAppError as e:
            if e.code != OUTSIDE_WINDOW_CODE or not self._s.wa_alert_template:
                raise
            await self.send_template(to, self._s.wa_alert_template, [text])

    async def send_onboarding(self, to: str, text: str) -> None:
        await self.send_text(to, text)

    async def chat_link(self) -> str:
        return ""  # the business number's wa.me link isn't known to the adapter yet

    async def download_media(self, media_id: str) -> tuple[bytes, str | None]:
        meta = await self._client.get(self._url(media_id), headers=self._auth())
        meta.raise_for_status()
        info = meta.json()
        blob = await self._client.get(info["url"], headers=self._auth())
        blob.raise_for_status()
        return blob.content, info.get("mime_type")

    async def to_incoming(self, raw: RawWhatsAppMessage) -> IncomingMessage:
        media_bytes, mime = None, raw.media_mime
        if raw.media_id:
            media_bytes, fetched_mime = await self.download_media(raw.media_id)
            mime = mime or fetched_mime
        return IncomingMessage(
            channel="whatsapp",
            sender=raw.sender,
            kind=raw.kind,
            message_id=raw.message_id,
            text=raw.text,
            media_bytes=media_bytes,
            media_mime=mime,
            media_filename=raw.media_filename,
            contact_phone=raw.contact_phone,
            contact_is_sender=bool(raw.contact_phone) and raw.contact_phone == raw.sender,
            sender_name=raw.sender_name,
            ts=raw.ts,
        )


# ---------- webhook routes ----------

Dispatcher = Callable[[IncomingMessage, Any], Awaitable[None]]

router = APIRouter()
_channel: WhatsAppChannel | None = None


def get_whatsapp_channel() -> WhatsAppChannel:
    global _channel
    if _channel is None:
        _channel = WhatsAppChannel(get_settings())
    return _channel


def get_dispatcher() -> Dispatcher:
    from app.inbound import handle_incoming

    return handle_incoming


@router.get("/webhooks/whatsapp")
async def whatsapp_verify(
    mode: str | None = Query(None, alias="hub.mode"),
    token: str | None = Query(None, alias="hub.verify_token"),
    challenge: str = Query("", alias="hub.challenge"),
    settings: Settings = Depends(get_settings),
) -> Response:
    expected = settings.wa_verify_token.get_secret_value() if settings.wa_verify_token else ""
    if not verify_subscription(mode, token, expected):
        raise HTTPException(status_code=403, detail="verification failed")
    return Response(content=challenge, media_type="text/plain")


async def _process(raws: list[RawWhatsAppMessage], channel: WhatsAppChannel, dispatch: Dispatcher):
    for raw in raws:
        try:
            await dispatch(await channel.to_incoming(raw), channel)
        except Exception:
            logger.exception("Failed to process WhatsApp message %s", raw.message_id)


@router.post("/webhooks/whatsapp")
async def whatsapp_webhook(
    request: Request,
    background: BackgroundTasks,
    settings: Settings = Depends(get_settings),
    channel: WhatsAppChannel = Depends(get_whatsapp_channel),
    dispatch: Dispatcher = Depends(get_dispatcher),
) -> dict[str, str]:
    body = await request.body()
    secret = settings.wa_app_secret.get_secret_value() if settings.wa_app_secret else ""
    if not verify_signature(body, request.headers.get("X-Hub-Signature-256"), secret):
        raise HTTPException(status_code=401, detail="bad signature")
    raws = parse_webhook(await request.json())
    if raws:
        # Ack fast; Meta retries if we take too long. Media download happens in the background.
        background.add_task(_process, raws, channel, dispatch)
    return {"status": "ok"}
