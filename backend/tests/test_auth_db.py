"""Owner accounts against a real Postgres: sign-up, sign-in codes, sessions, team, chat commands
and the HTTP API. Phones are clearly labelled mock numbers.

Skipped unless TEST_DATABASE_URL is set (see conftest.py).
"""

import re
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

import httpx
import pytest
from sqlalchemy import func, select

from app import api, auth, inbound
from app.channels.base import IncomingMessage
from app.config import Settings
from app.fmt import local_tz
from app.models import CashCount, LoginCode, Shop, Staff
from tests.conftest import TEST_URL

pytestmark = pytest.mark.skipif(not TEST_URL, reason="TEST_DATABASE_URL not set")

SECRET = "test-session-secret-0123456789"  # mock secret
KEY = "test-dashboard-key"  # mock key
NOW = datetime(2026, 12, 15, 12, 0, tzinfo=local_tz())
OWNER, STAFF, STAFF2 = "08030000001", "08030000002", "08030000003"  # mock numbers
OWNER_TG = 7001  # mock Telegram user id


async def make_shop(session, *, link_owner: bool = True) -> Shop:
    shop = await auth.signup(
        session, "Test Provisions", "Ada Owner", OWNER, [auth.NewPerson("Musa", STAFF)], NOW
    )
    if link_owner:
        owner = (await session.execute(select(Staff).where(Staff.role == "owner"))).scalar_one()
        owner.telegram_user_id = OWNER_TG
        await session.commit()
    return shop


# ---------- sign-up ----------


async def test_signup_creates_shop_owner_and_staff(session) -> None:
    shop = await make_shop(session, link_owner=False)
    people = (await session.execute(select(Staff.name, Staff.phone, Staff.role))).all()
    assert shop.owner_phone == "2348030000001"
    assert sorted(people) == [
        ("Ada Owner", "2348030000001", "owner"),
        ("Musa", "2348030000002", "staff"),
    ]


async def test_signup_refuses_a_number_already_in_use(session) -> None:
    await make_shop(session)
    with pytest.raises(auth.AuthError) as e:
        await auth.signup(
            session, "Other Shop", "Bola", STAFF2, [auth.NewPerson("Xavi", OWNER)], NOW
        )
    assert e.value.code == "phone_taken"
    with pytest.raises(auth.AuthError) as e:
        await auth.signup(session, "Shop", "Bola", STAFF2, [auth.NewPerson("Yemi", STAFF2)], NOW)
    assert e.value.code == "duplicate_phone"


async def test_unclaimed_signup_frees_the_number_after_a_day(session) -> None:
    await make_shop(session, link_owner=False)
    with pytest.raises(auth.AuthError):
        await auth.signup(session, "Real Shop", "Real Owner", OWNER, [], NOW + timedelta(hours=1))
    shop = await auth.signup(session, "Real Shop", "Real Owner", OWNER, [], NOW + timedelta(days=2))
    assert shop.name == "Real Shop"
    assert await session.scalar(select(func.count()).select_from(Shop)) == 1


# ---------- sign-in codes ----------


async def test_code_needs_a_known_linked_owner(session) -> None:
    assert (await auth.request_code(session, STAFF2, NOW, SECRET)).status == "unknown"
    await make_shop(session, link_owner=False)
    assert (await auth.request_code(session, OWNER, NOW, SECRET)).status == "not_linked"
    assert (await auth.request_code(session, STAFF, NOW, SECRET)).status == "unknown"  # staff


async def test_code_sign_in_and_single_use(session) -> None:
    shop = await make_shop(session)
    req = await auth.request_code(session, OWNER, NOW, SECRET)
    assert req.status == "sent" and req.send_to == OWNER_TG and len(req.code) == 6
    stored = (await session.execute(select(LoginCode.code_hash))).scalar_one()
    assert req.code not in stored

    token = await auth.verify_code(session, OWNER, req.code, NOW + timedelta(minutes=1), SECRET)
    got_shop, staff = await auth.session_owner(session, token, NOW, SECRET)
    assert got_shop.id == shop.id and staff.role == "owner"
    with pytest.raises(auth.AuthError):  # used already
        await auth.verify_code(session, OWNER, req.code, NOW + timedelta(minutes=2), SECRET)


async def test_code_expires_and_dies_after_five_wrong_guesses(session) -> None:
    await make_shop(session)
    req = await auth.request_code(session, OWNER, NOW, SECRET)
    with pytest.raises(auth.AuthError):
        await auth.verify_code(session, OWNER, req.code, NOW + timedelta(minutes=11), SECRET)

    req = await auth.request_code(session, OWNER, NOW + timedelta(minutes=20), SECRET)
    wrong = f"{(int(req.code) + 1) % 1_000_000:06d}"
    for _ in range(auth.MAX_ATTEMPTS):
        with pytest.raises(auth.AuthError):
            await auth.verify_code(session, OWNER, wrong, NOW + timedelta(minutes=21), SECRET)
    with pytest.raises(auth.AuthError):  # the right code no longer works either
        await auth.verify_code(session, OWNER, req.code, NOW + timedelta(minutes=21), SECRET)


async def test_new_code_replaces_old_and_requests_are_limited(session) -> None:
    await make_shop(session)
    first = await auth.request_code(session, OWNER, NOW, SECRET)
    second = await auth.request_code(session, OWNER, NOW + timedelta(seconds=30), SECRET)
    with pytest.raises(auth.AuthError):
        await auth.verify_code(session, OWNER, first.code, NOW + timedelta(minutes=1), SECRET)
    await auth.request_code(session, OWNER, NOW + timedelta(minutes=1), SECRET)
    with pytest.raises(auth.AuthError) as e:
        await auth.request_code(session, OWNER, NOW + timedelta(minutes=2), SECRET)
    assert e.value.code == "too_many_codes"
    assert second.code


async def test_session_ends_when_owner_changes(session) -> None:
    await make_shop(session)
    req = await auth.request_code(session, OWNER, NOW, SECRET)
    token = await auth.verify_code(session, OWNER, req.code, NOW, SECRET)
    shop = (await session.execute(select(Shop))).scalar_one()
    shop.owner_phone = "2348039999999"  # ownership moved
    await session.commit()
    with pytest.raises(auth.AuthError):
        await auth.session_owner(session, token, NOW, SECRET)


# ---------- team ----------


async def test_add_and_remove_staff_keeps_cash_history(session) -> None:
    shop = await make_shop(session)
    added = await auth.add_staff(session, shop.id, "Bisi", STAFF2, NOW)
    session.add(
        CashCount(
            shop_id=shop.id,
            date=date(2026, 12, 14),
            amount=Decimal(45000),
            reported_by=added.id,
            source_ref="test",
        )
    )
    await session.commit()
    assert await auth.remove_staff(session, shop.id, added.id) == "Bisi"
    cash = (await session.execute(select(CashCount))).scalar_one()
    assert cash.amount == Decimal(45000) and cash.reported_by is None

    owner = next(m for m in await auth.team(session, shop.id) if m.role == "owner")
    with pytest.raises(auth.AuthError):
        await auth.remove_staff(session, shop.id, owner.id)
    with pytest.raises(auth.AuthError):  # someone else's shop
        await auth.remove_staff(session, uuid.uuid4(), owner.id)


# ---------- chat commands ----------


class Chan:
    name = "telegram"

    def __init__(self) -> None:
        self.sent: list[str] = []

    async def send_text(self, to, text):
        self.sent.append(text)

    async def send_alert(self, to, text):
        self.sent.append(text)

    async def send_onboarding(self, to, text):
        self.sent.append(text)

    async def chat_link(self) -> str:
        return "https://t.me/test_bot"


class Store:
    async def put(self, key, data, mime):
        return f"s3://test/{key}"


async def say(session, text: str, sender: int) -> str:
    ch = Chan()
    msg = IncomingMessage(
        channel="telegram", sender=str(sender), kind="text", text=text, message_id=uuid.uuid4().hex
    )
    await inbound.process(session, msg, ch, Store(), llm=object())
    return ch.sent[-1]


async def test_owner_manages_team_in_chat_and_staff_cannot(session) -> None:
    await make_shop(session)
    assert "Musa (staff)" in await say(session, "team", OWNER_TG)
    reply = await say(session, "add Bisi 0803 000 0003", OWNER_TG)
    assert reply.startswith("Added Bisi, +234 803 *** 0003")
    assert "already on StockBook" in await say(session, "add Bola 08030000003", OWNER_TG)
    assert reply.startswith("Added")

    musa = (await session.execute(select(Staff).where(Staff.name == "Musa"))).scalar_one()
    musa.telegram_user_id = 7002
    await session.commit()
    assert await say(session, "remove Bisi", 7002) == "Only the shop owner can change the team."
    assert await say(session, "remove bisi", OWNER_TG) == (
        "Removed Bisi. They can no longer send to Test Provisions."
    )
    assert "can't find" in await say(session, "remove Bisi", OWNER_TG)


# ---------- HTTP API ----------


@pytest.fixture
async def client(session, monkeypatch):
    settings = Settings(
        _env_file=None, app_env="test", session_secret=SECRET, dashboard_api_key=KEY
    )
    monkeypatch.setattr(api, "get_settings", lambda: settings)
    monkeypatch.setattr(api, "now", lambda: NOW)
    auth.limiter.hits.clear()

    from app.main import app

    async def same_session():
        yield session

    chan = Chan()
    app.dependency_overrides[api.db] = same_session
    app.state.channel = chan
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        c.headers["X-Dashboard-Key"] = KEY
        c.chan = chan  # type: ignore[attr-defined]
        yield c
    app.dependency_overrides.clear()
    app.state.channel = None


async def test_api_requires_the_dashboard_key(client) -> None:
    r = await client.post(
        "/api/auth/request-code", json={"phone": OWNER}, headers={"X-Dashboard-Key": "wrong"}
    )
    assert r.status_code == 401


async def test_api_signup_then_code_sign_in_then_team(client, session) -> None:
    r = await client.post(
        "/api/signup",
        json={
            "shop_name": "API Shop",
            "owner_name": "Ada",
            "phone": OWNER,
            "staff": [{"name": "Musa", "phone": STAFF}],
        },
    )
    assert r.status_code == 201 and r.json()["chat_link"] == "https://t.me/test_bot"
    r = await client.post(
        "/api/signup", json={"shop_name": "Again", "owner_name": "Ada", "phone": OWNER}
    )
    assert r.status_code == 409

    # Not linked yet: same answer as a real send, and nothing is sent.
    r = await client.post("/api/auth/request-code", json={"phone": OWNER})
    assert r.status_code == 200 and client.chan.sent == []

    owner = (await session.execute(select(Staff).where(Staff.role == "owner"))).scalar_one()
    owner.telegram_user_id = OWNER_TG
    await session.commit()
    r = await client.post("/api/auth/request-code", json={"phone": OWNER})
    assert r.status_code == 200
    code = re.search(r"\b(\d{6})\b", client.chan.sent[-1])[1]

    r = await client.post(
        "/api/auth/verify",
        json={"phone": OWNER, "code": "000000" if code != "000000" else "111111"},
    )
    assert r.status_code == 400 and r.json()["error"] == "wrong_code"
    r = await client.post("/api/auth/verify", json={"phone": OWNER, "code": code})
    token = r.json()["token"]
    bearer = {"Authorization": f"Bearer {token}"}

    r = await client.get("/api/team", headers=bearer)
    names = sorted(m["name"] for m in r.json()["members"])
    assert names == ["Ada", "Musa"]
    assert all("***" in m["phone"] for m in r.json()["members"])

    r = await client.post("/api/team", json={"name": "Bisi", "phone": STAFF2}, headers=bearer)
    assert r.status_code == 201
    bisi = r.json()["member"]["id"]
    r = await client.delete(f"/api/team/{bisi}", headers=bearer)
    assert r.json() == {"removed": "Bisi"}
    assert (await client.get("/api/team")).status_code == 401


async def test_api_limits_repeated_tries_per_ip(client) -> None:
    for _ in range(20):
        r = await client.post(
            "/api/auth/verify",
            json={"phone": OWNER, "code": "123456"},
            headers={"X-Client-IP": "10.0.0.9"},
        )
        assert r.status_code == 400
    r = await client.post(
        "/api/auth/verify",
        json={"phone": OWNER, "code": "123456"},
        headers={"X-Client-IP": "10.0.0.9"},
    )
    assert r.status_code == 429
