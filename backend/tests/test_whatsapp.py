import json

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from app.channels import whatsapp as wa
from app.channels.base import IncomingMessage
from app.config import Settings, get_settings
from app.main import app
from tests.conftest import TEST_VERIFY_TOKEN, dumps, sign, wa_msg, wa_payload

# ---------- signature + verification (pure) ----------


def test_signature_valid() -> None:
    body = b'{"a":1}'
    assert wa.verify_signature(body, sign(body), "test-app-secret")


@pytest.mark.parametrize(
    "header",
    [None, "", "sha1=abc", "sha256=deadbeef", sign(b'{"a":2}')],
)
def test_signature_invalid(header: str | None) -> None:
    assert not wa.verify_signature(b'{"a":1}', header, "test-app-secret")


def test_signature_rejected_when_secret_unset() -> None:
    body = b"{}"
    assert not wa.verify_signature(body, sign(body, ""), "")


def test_verify_subscription() -> None:
    assert wa.verify_subscription("subscribe", "tok", "tok")
    assert not wa.verify_subscription("subscribe", "wrong", "tok")
    assert not wa.verify_subscription("unsubscribe", "tok", "tok")
    assert not wa.verify_subscription("subscribe", "", "")


# ---------- parsing ----------


def test_parse_text() -> None:
    [m] = wa.parse_webhook(wa_payload(wa_msg("text", text={"body": "Wetin dey finish?"})))
    assert (m.kind, m.text, m.sender, m.sender_name) == (
        "text",
        "Wetin dey finish?",
        "2348000000001",
        "Test User",
    )
    assert m.media_id is None


def test_parse_media_types() -> None:
    payload = wa_payload(
        wa_msg("image", "m1", image={"id": "IMG", "mime_type": "image/jpeg", "caption": "shelf"}),
        wa_msg(
            "audio", "m2", audio={"id": "AUD", "mime_type": "audio/ogg; codecs=opus", "voice": True}
        ),
        wa_msg(
            "document",
            "m3",
            document={"id": "DOC", "mime_type": "application/pdf", "filename": "opay.pdf"},
        ),
    )
    img, aud, doc = wa.parse_webhook(payload)
    assert (img.kind, img.media_id, img.text) == ("image", "IMG", "shelf")
    assert (aud.kind, aud.media_id) == ("audio", "AUD")
    assert (doc.kind, doc.media_id, doc.media_filename) == ("document", "DOC", "opay.pdf")


def test_parse_contact_interactive_and_unknown() -> None:
    payload = wa_payload(
        wa_msg(
            "contacts",
            "c1",
            contacts=[{"phones": [{"phone": "+234 800 000 0001", "wa_id": "2348000000001"}]}],
        ),
        wa_msg(
            "interactive",
            "i1",
            interactive={"type": "button_reply", "button_reply": {"id": "1", "title": "Confirm"}},
        ),
        wa_msg("sticker", "s1", sticker={"id": "STK"}),
    )
    contact, inter, sticker = wa.parse_webhook(payload)
    assert (contact.kind, contact.contact_phone) == ("contact", "2348000000001")
    assert (inter.kind, inter.text) == ("text", "Confirm")
    assert sticker.kind == "unknown"


def test_status_only_payload_has_no_messages() -> None:
    payload = {"entry": [{"changes": [{"value": {"statuses": [{"id": "x", "status": "read"}]}}]}]}
    assert wa.parse_webhook(payload) == []


def test_template_param_strips_newlines() -> None:
    assert wa.template_param("Line one\n\nLine    two\t!") == "Line one Line two !"


# ---------- channel HTTP calls (mock transport) ----------


def _channel(settings: Settings, handler) -> wa.WhatsAppChannel:
    return wa.WhatsAppChannel(settings, httpx.AsyncClient(transport=httpx.MockTransport(handler)))


async def test_send_text_payload(settings: Settings) -> None:
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return httpx.Response(200, json={"messages": [{"id": "wamid.OUT"}]})

    await _channel(settings, handler).send_text("2348000000001", "Hello")
    [req] = seen
    assert req.url.path == "/v23.0/1111/messages"
    assert req.headers["Authorization"] == "Bearer test-access-token"
    assert json.loads(req.content) == {
        "messaging_product": "whatsapp",
        "to": "2348000000001",
        "type": "text",
        "text": {"body": "Hello"},
    }


async def test_send_alert_falls_back_to_template_outside_window(settings: Settings) -> None:
    bodies: list[dict] = []

    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        bodies.append(body)
        if body["type"] == "text":
            return httpx.Response(400, json={"error": {"code": 131047, "message": "Re-engagement"}})
        return httpx.Response(200, json={"messages": [{"id": "wamid.T"}]})

    await _channel(settings, handler).send_alert("2348000000001", "Gap found\nCheck drinks")
    assert [b["type"] for b in bodies] == ["text", "template"]
    tpl = bodies[1]["template"]
    assert tpl["name"] == "stockbook_alert"
    assert tpl["components"][0]["parameters"][0]["text"] == "Gap found Check drinks"


async def test_send_alert_other_errors_raise(settings: Settings) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"code": 190, "message": "bad token"}})

    with pytest.raises(wa.WhatsAppError) as exc:
        await _channel(settings, handler).send_alert("2348000000001", "hi")
    assert exc.value.code == 190


async def test_download_media_two_steps(settings: Settings) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.headers["Authorization"] == "Bearer test-access-token"
        if req.url.path == "/v23.0/MEDIA1":
            return httpx.Response(
                200, json={"url": "https://lookaside.example/media/abc", "mime_type": "audio/ogg"}
            )
        if req.url.host == "lookaside.example":
            return httpx.Response(200, content=b"OGGDATA")
        return httpx.Response(404)

    data, mime = await _channel(settings, handler).download_media("MEDIA1")
    assert (data, mime) == (b"OGGDATA", "audio/ogg")


# ---------- webhook routes ----------


class FakeChannel:
    """Stands in for WhatsAppChannel in route tests: no network."""

    name = "whatsapp"

    async def to_incoming(self, raw: wa.RawWhatsAppMessage) -> IncomingMessage:
        return IncomingMessage(
            channel="whatsapp",
            sender=raw.sender,
            kind=raw.kind,
            message_id=raw.message_id,
            text=raw.text,
        )


@pytest.fixture
def routed(settings: Settings):
    dispatched: list[IncomingMessage] = []

    async def dispatch(msg: IncomingMessage, channel: object) -> None:
        dispatched.append(msg)

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[wa.get_whatsapp_channel] = FakeChannel
    app.dependency_overrides[wa.get_dispatcher] = lambda: dispatch
    yield dispatched
    app.dependency_overrides.clear()


def _client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def test_get_verification_returns_challenge(routed) -> None:
    params = {"hub.mode": "subscribe", "hub.verify_token": TEST_VERIFY_TOKEN, "hub.challenge": "42"}
    async with _client() as c:
        resp = await c.get("/webhooks/whatsapp", params=params)
    assert resp.status_code == 200
    assert resp.text == "42"


async def test_get_verification_wrong_token(routed) -> None:
    params = {"hub.mode": "subscribe", "hub.verify_token": "nope", "hub.challenge": "42"}
    async with _client() as c:
        resp = await c.get("/webhooks/whatsapp", params=params)
    assert resp.status_code == 403


async def test_post_rejects_bad_signature(routed) -> None:
    body = dumps(wa_payload(wa_msg("text", text={"body": "hi"})))
    async with _client() as c:
        resp = await c.post(
            "/webhooks/whatsapp", content=body, headers={"X-Hub-Signature-256": "sha256=bad"}
        )
    assert resp.status_code == 401
    assert routed == []


async def test_post_rejects_missing_signature(routed) -> None:
    async with _client() as c:
        resp = await c.post("/webhooks/whatsapp", content=b"{}")
    assert resp.status_code == 401


async def test_post_valid_dispatches(routed) -> None:
    body = dumps(wa_payload(wa_msg("text", text={"body": "hi"})))
    async with _client() as c:
        resp = await c.post(
            "/webhooks/whatsapp", content=body, headers={"X-Hub-Signature-256": sign(body)}
        )
    assert resp.status_code == 200
    assert [(m.kind, m.text) for m in routed] == [("text", "hi")]
