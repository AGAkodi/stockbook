"""Inbound pipeline logic with the database calls replaced by fakes (mock data, tests only)."""

import uuid
from typing import Any

import pytest

from app import inbound
from app.channels.base import IncomingMessage
from app.identity import Member
from app.models import Message

SHOP = Member(uuid.uuid4(), "Mama Ngozi Provisions, Minna", uuid.uuid4(), "staff", "Ada")


class FakeSession:
    def __init__(self) -> None:
        self.added: list[Any] = []
        self.executed: list[Any] = []
        self.commits = 0
        self.rollbacks = 0

    def add(self, obj: Any) -> None:
        self.added.append(obj)

    async def execute(self, stmt: Any) -> None:
        self.executed.append(stmt)

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1


class FakeChannel:
    name = "whatsapp"

    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str]] = []

    async def send_text(self, to: str, text: str) -> None:
        self.sent.append(("text", to, text))

    async def send_alert(self, to: str, text: str) -> None:
        self.sent.append(("alert", to, text))

    async def send_onboarding(self, to: str, text: str) -> None:
        self.sent.append(("onboarding", to, text))


class FakeStore:
    def __init__(self) -> None:
        self.puts: list[str] = []

    async def put(self, key: str, data: bytes, mime: str | None) -> str:
        self.puts.append(key)
        return f"s3://stockbook-media/{key}"


@pytest.fixture
def fakes(monkeypatch: pytest.MonkeyPatch):
    state: dict[str, Any] = {"member": SHOP, "duplicate": False, "linked": None, "logged": []}

    async def find_member(session, channel, sender):
        return state["member"]

    async def link_sender(session, channel, sender, phone):
        return state["linked"]

    async def log_inbound(session, msg, shop_id):
        state["logged"].append((msg.message_id, shop_id))
        return None if state["duplicate"] else uuid.uuid4()

    monkeypatch.setattr(inbound, "find_member", find_member)
    monkeypatch.setattr(inbound, "link_sender", link_sender)
    monkeypatch.setattr(inbound, "log_inbound", log_inbound)
    return state


def _msg(**kw) -> IncomingMessage:
    base = {"channel": "whatsapp", "sender": "2348000000001", "kind": "text", "message_id": "m1"}
    return IncomingMessage(**(base | kw))


def _outbound(session: FakeSession) -> list[Message]:
    return [o for o in session.added if isinstance(o, Message) and o.direction == "out"]


async def test_known_sender_is_routed_and_replies_are_logged(fakes, monkeypatch) -> None:
    seen = {}

    async def fake_route(ctx):
        seen["ctx"] = ctx
        await ctx.say("Working on it...")
        return "routed"

    monkeypatch.setattr(inbound, "route_message", fake_route)
    session, channel, store = FakeSession(), FakeChannel(), FakeStore()
    await inbound.process(session, _msg(text="hello"), channel, store, llm=object())
    assert [s[2] for s in channel.sent] == ["Working on it...", "routed"]
    assert fakes["logged"] == [("m1", SHOP.shop_id)]
    assert [o.body for o in _outbound(session)] == ["Working on it...", "routed"]
    assert seen["ctx"].source_ref == "m1"  # no media: the message id is the provenance


async def test_media_is_stored_and_ref_passed_to_router(fakes, monkeypatch) -> None:
    seen = {}

    async def fake_route(ctx):
        seen["ref"] = ctx.source_ref
        return "ok"

    monkeypatch.setattr(inbound, "route_message", fake_route)
    session, channel, store = FakeSession(), FakeChannel(), FakeStore()
    msg = _msg(kind="audio", media_bytes=b"OGG", media_mime="audio/ogg")
    await inbound.process(session, msg, channel, store, llm=object())
    assert len(store.puts) == 1 and store.puts[0].startswith(f"shops/{SHOP.shop_id}/")
    assert len(session.executed) == 1  # UPDATE messages SET media_ref
    assert seen["ref"] == f"s3://stockbook-media/{store.puts[0]}"


async def test_unknown_sender_gets_onboarding(fakes) -> None:
    fakes["member"] = None
    session, channel = FakeSession(), FakeChannel()
    await inbound.process(session, _msg(text="hi"), channel, FakeStore())
    assert channel.sent == [("onboarding", "2348000000001", inbound.onboarding_text())]
    assert fakes["logged"] == [("m1", None)]


async def test_duplicate_is_ignored(fakes) -> None:
    fakes["duplicate"] = True
    session, channel, store = FakeSession(), FakeChannel(), FakeStore()
    await inbound.process(session, _msg(kind="image", media_bytes=b"x"), channel, store)
    assert channel.sent == [] and store.puts == [] and session.rollbacks == 1


async def test_telegram_contact_share_links_sender(fakes) -> None:
    fakes["member"], fakes["linked"] = None, SHOP
    channel = FakeChannel()
    msg = _msg(
        channel="telegram",
        sender="555",
        kind="contact",
        contact_phone="+2348000000001",
        contact_is_sender=True,
    )
    await inbound.process(FakeSession(), msg, channel, FakeStore())
    assert channel.sent == [
        ("text", "555", "Thanks, Ada! You're now linked to Mama Ngozi Provisions, Minna.")
    ]


async def test_someone_elses_contact_does_not_link(fakes) -> None:
    fakes["member"], fakes["linked"] = None, SHOP
    channel = FakeChannel()
    msg = _msg(
        channel="telegram",
        sender="555",
        kind="contact",
        contact_phone="+234800",
        contact_is_sender=False,
    )
    await inbound.process(FakeSession(), msg, channel, FakeStore())
    assert channel.sent[0][0] == "onboarding"
