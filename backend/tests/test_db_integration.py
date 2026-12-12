"""Integration tests against a real Postgres. Skipped unless TEST_DATABASE_URL is set.

The database is wiped (downgrade to base, then upgrade) — never point this at Neon prod.

    docker run -d --name stockbook-pg -e POSTGRES_PASSWORD=pg -p 55432:5432 postgres:17
    $env:TEST_DATABASE_URL="postgresql://postgres:pg@localhost:55432/postgres"; pytest -q
"""

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import func, select

from app import inbound
from app.channels.base import IncomingMessage
from app.identity import find_member
from app.models import Base, Item, Message, Staff
from app.seed import ITEMS, seed
from tests.conftest import TEST_URL

pytestmark = pytest.mark.skipif(not TEST_URL, reason="TEST_DATABASE_URL not set")
OWNER, STAFF = "08000000001", "08000000002"  # mock numbers


async def test_models_match_migration(session) -> None:
    def diff(sync_conn):
        ctx = MigrationContext.configure(sync_conn)
        return compare_metadata(ctx, Base.metadata)

    conn = await session.connection()
    changes = [c for c in await conn.run_sync(diff) if "alembic_version" not in str(c)]
    assert changes == []


async def test_seed_is_idempotent_and_lookup_works(session) -> None:
    await seed(session, OWNER, STAFF)
    await seed(session, OWNER, STAFF)
    assert await session.scalar(select(func.count()).select_from(Item)) == len(ITEMS)
    assert await session.scalar(select(func.count()).select_from(Staff)) == 2

    owner = await find_member(session, "whatsapp", "2348000000001")
    staff = await find_member(session, "whatsapp", "+234 800 000 0002")
    assert owner and owner.role == "owner"
    assert staff and staff.role == "staff" and staff.shop_id == owner.shop_id
    assert await find_member(session, "whatsapp", "2348099999999") is None


async def test_reseed_with_new_owner_phone_updates_same_shop(session) -> None:
    from app.models import Shop

    await seed(session, OWNER, STAFF)
    await seed(session, "08000000009", STAFF)  # owner changed their demo number
    shops = (await session.execute(select(Shop))).scalars().all()
    assert len(shops) == 1 and shops[0].owner_phone == "2348000000009"
    assert await session.scalar(select(func.count()).select_from(Staff)) == 2
    assert await find_member(session, "whatsapp", "2348000000001") is None
    new_owner = await find_member(session, "whatsapp", "2348000000009")
    assert new_owner and new_owner.role == "owner"


class _Channel:
    name = "whatsapp"

    def __init__(self) -> None:
        self.sent: list[str] = []

    async def send_text(self, to, text):
        self.sent.append(text)

    async def send_alert(self, to, text):
        self.sent.append(text)

    async def send_onboarding(self, to, text):
        self.sent.append(text)


class _Store:
    async def put(self, key, data, mime):
        return f"s3://test/{key}"


async def test_cash_message_end_to_end_and_dedupe(session) -> None:
    from app.fmt import day_label, local_today

    await seed(session, OWNER, STAFF)
    ch = _Channel()
    msg = IncomingMessage(
        channel="whatsapp",
        sender="2348000000002",
        kind="text",
        message_id="wamid.E2E",
        text="cash 45k",
    )
    await inbound.process(session, msg, ch, _Store(), llm=object())
    await inbound.process(session, msg, ch, _Store(), llm=object())  # webhook retry
    assert ch.sent == [f"Cash for {day_label(local_today())}: ₦45,000 logged. Thank you!"]
    rows = (await session.execute(select(Message).order_by(Message.created_at))).scalars().all()
    assert [(r.direction, r.kind) for r in rows] == [("in", "text"), ("out", "text")]


async def test_media_ref_is_stored(session) -> None:
    await seed(session, OWNER, STAFF)
    msg = IncomingMessage(
        channel="whatsapp",
        sender="2348000000002",
        kind="document",
        message_id="wamid.DOC",
        media_bytes=b"%PDF",
        media_mime="application/pdf",
        media_filename="opay.pdf",
    )
    await inbound.process(session, msg, _Channel(), _Store(), llm=object())
    row = (await session.execute(select(Message).where(Message.direction == "in"))).scalar_one()
    assert row.media_ref and row.media_ref.startswith("s3://test/shops/")
