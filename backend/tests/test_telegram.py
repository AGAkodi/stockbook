import json

import httpx

from app.channels.telegram import TelegramChannel, parse_update
from app.config import Settings


def _update(**message) -> dict:
    """Mock Telegram update (shape per Bot API docs)."""
    base = {
        "message_id": 7,
        "from": {"id": 555, "first_name": "Ada"},
        "chat": {"id": 555, "type": "private"},
        "date": 1765450000,
    }
    return {"update_id": 1, "message": {**base, **message}}


def test_parse_text() -> None:
    raw = parse_update(_update(text="45k"))
    assert raw is not None
    assert (raw.kind, raw.text, raw.sender, raw.message_id) == ("text", "45k", "555", "tg:555:7")


def test_parse_photo_takes_largest() -> None:
    raw = parse_update(_update(photo=[{"file_id": "small"}, {"file_id": "big"}], caption="shelf"))
    assert raw is not None
    assert (raw.kind, raw.file_id, raw.text) == ("image", "big", "shelf")


def test_parse_voice_and_document() -> None:
    voice = parse_update(_update(voice={"file_id": "V", "mime_type": "audio/ogg"}))
    doc = parse_update(
        _update(document={"file_id": "D", "mime_type": "application/pdf", "file_name": "s.pdf"})
    )
    img_doc = parse_update(_update(document={"file_id": "P", "mime_type": "image/png"}))
    assert voice and (voice.kind, voice.file_id) == ("audio", "V")
    assert doc and (doc.kind, doc.media_filename) == ("document", "s.pdf")
    assert img_doc and img_doc.kind == "image"


def test_parse_contact_own_vs_other() -> None:
    own = parse_update(_update(contact={"phone_number": "+2348000000001", "user_id": 555}))
    other = parse_update(_update(contact={"phone_number": "+2348000000002", "user_id": 999}))
    assert own and own.contact_is_sender and own.contact_phone == "+2348000000001"
    assert other and not other.contact_is_sender


def test_non_message_updates_ignored() -> None:
    assert parse_update({"update_id": 2, "edited_message": {}}) is None


async def test_onboarding_has_contact_button(settings: Settings) -> None:
    sent: list[dict] = []

    def handler(req: httpx.Request) -> httpx.Response:
        sent.append(json.loads(req.content))
        return httpx.Response(200, json={"ok": True, "result": {}})

    ch = TelegramChannel(settings, httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    await ch.send_onboarding("555", "Welcome")
    [body] = sent
    assert body["chat_id"] == 555
    assert body["reply_markup"]["keyboard"][0][0]["request_contact"] is True
