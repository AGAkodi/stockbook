"""Owner accounts: self-service sign-up, one-time sign-in codes sent through the bot, signed
dashboard sessions, team management and rate limits.

There are no passwords. An owner proves who they are by receiving a code on the chat account
that is linked to their phone (linking needs Telegram's own "share my number", so it can't be
faked). Losing access is fixed by asking for a new code, so there is nothing to reset.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity import normalize_phone
from app.models import CashCount, LoginCode, Shop, Staff

CODE_TTL = timedelta(minutes=10)
MAX_ATTEMPTS = 5  # wrong guesses before a code dies
CODES_PER_15_MIN = 3  # per phone
CODES_PER_DAY = 10  # per phone
SESSION_TTL = timedelta(days=7)
UNCLAIMED_AFTER = timedelta(hours=24)  # an owner who never linked can lose the number
MAX_STAFF_AT_SIGNUP = 10
TOKEN_VERSION = "v1"


class AuthError(Exception):
    """A user-facing refusal. ``code`` is stable for the API, ``message`` is shown to people."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


# ---------- phones and names ----------

_PHONE_OK = re.compile(r"^\d{10,15}$")


def clean_phone(raw: str) -> str:
    phone = normalize_phone(raw)
    if not _PHONE_OK.match(phone):
        raise AuthError("bad_phone", "That doesn't look like a phone number. Try 0803 123 4567.")
    return phone


def clean_name(raw: str, what: str, max_len: int = 80) -> str:
    name = " ".join((raw or "").split())
    if not 2 <= len(name) <= max_len:
        raise AuthError("bad_name", f"Please enter a {what} between 2 and {max_len} characters.")
    return name


def mask_phone(phone: str) -> str:
    """'2348031234567' -> '+234 803 *** 4567' for showing back to people."""
    if len(phone) < 8:
        return phone
    return f"+{phone[:3]} {phone[3:6]} *** {phone[-4:]}"


# ---------- codes ----------


def make_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_code(code: str, staff_id: uuid.UUID, secret: str) -> str:
    msg = f"{staff_id}:{code}".encode()
    return hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()


# ---------- session tokens ----------


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def make_token(payload: dict[str, object], secret: str) -> str:
    """``v1.<base64url json>.<hex hmac>``. The dashboard verifies the same format."""
    body = f"{TOKEN_VERSION}.{_b64(json.dumps(payload, separators=(',', ':')).encode())}"
    sig = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def read_token(token: str, secret: str, now: datetime) -> dict[str, object] | None:
    try:
        version, body, sig = token.split(".")
    except ValueError:
        return None
    if version != TOKEN_VERSION:
        return None
    expected = hmac.new(secret.encode(), f"{version}.{body}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        return None
    try:
        payload = json.loads(_unb64(body))
    except (ValueError, json.JSONDecodeError):
        return None
    exp = payload.get("exp")
    if not isinstance(exp, int | float) or exp < now.timestamp():
        return None
    return payload


def session_payload(staff: Staff, shop: Shop, now: datetime) -> dict[str, object]:
    return {
        "sid": str(staff.id),
        "shop": str(shop.id),
        "name": shop.name,
        "role": "owner",
        "exp": int((now + SESSION_TTL).timestamp()),
    }


# ---------- in-memory rate limiter (one backend replica) ----------


@dataclass
class RateLimiter:
    """Sliding-window counter per key. Fine for one process; the per-phone code limits are
    also enforced from the database, so a restart doesn't reset those."""

    hits: dict[str, deque[float]] = field(default_factory=lambda: defaultdict(deque))

    def allow(self, key: str, limit: int, window_s: float, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        q = self.hits[key]
        while q and q[0] <= now - window_s:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True


limiter = RateLimiter()


# ---------- lookups ----------


async def owner_for_phone(session: AsyncSession, phone: str) -> tuple[Shop, Staff] | None:
    shop = (
        await session.execute(select(Shop).where(Shop.owner_phone == phone))
    ).scalar_one_or_none()
    if shop is None:
        return None
    staff = (
        await session.execute(select(Staff).where(Staff.shop_id == shop.id, Staff.phone == phone))
    ).scalar_one_or_none()
    if staff is None or staff.role != "owner":
        return None
    return shop, staff


# ---------- sign-in ----------


@dataclass(frozen=True, slots=True)
class CodeRequest:
    """What happened. ``send_to`` and ``code`` are set only when a code should be delivered."""

    status: str  # sent | not_linked | unknown
    send_to: int | None = None
    code: str | None = None


async def request_code(
    session: AsyncSession, raw_phone: str, now: datetime, secret: str
) -> CodeRequest:
    phone = clean_phone(raw_phone)
    found = await owner_for_phone(session, phone)
    if found is None:
        return CodeRequest("unknown")
    _, staff = found
    if staff.telegram_user_id is None:
        return CodeRequest("not_linked")

    recent = (
        await session.execute(
            select(
                func.count().filter(LoginCode.created_at > now - timedelta(minutes=15)),
                func.count().filter(LoginCode.created_at > now - timedelta(days=1)),
            ).where(LoginCode.staff_id == staff.id)
        )
    ).one()
    if recent[0] >= CODES_PER_15_MIN or recent[1] >= CODES_PER_DAY:
        raise AuthError(
            "too_many_codes", "Too many codes asked for. Wait 15 minutes, then try again."
        )

    code = make_code()
    # Older unused codes stop working once a new one is sent.
    await session.execute(
        update(LoginCode)
        .where(LoginCode.staff_id == staff.id, LoginCode.used_at.is_(None))
        .values(used_at=now)
    )
    session.add(
        LoginCode(
            staff_id=staff.id,
            code_hash=hash_code(code, staff.id, secret),
            created_at=now,
            expires_at=now + CODE_TTL,
        )
    )
    await session.commit()
    return CodeRequest("sent", send_to=staff.telegram_user_id, code=code)


def code_message(code: str) -> str:
    return (
        f"Your StockBook sign-in code is {code}. It works for 10 minutes.\n"
        "Don't share it with anyone. StockBook will never ask you for it."
    )


async def verify_code(
    session: AsyncSession, raw_phone: str, raw_code: str, now: datetime, secret: str
) -> str:
    """Return a session token, or raise AuthError. Same message for every wrong case."""
    wrong = AuthError("wrong_code", "That code is wrong or has expired. Ask for a new one.")
    phone = clean_phone(raw_phone)
    code = re.sub(r"\D", "", raw_code or "")
    found = await owner_for_phone(session, phone)
    if found is None or len(code) != 6:
        raise wrong
    shop, staff = found
    row = (
        await session.execute(
            select(LoginCode)
            .where(LoginCode.staff_id == staff.id, LoginCode.used_at.is_(None))
            .order_by(LoginCode.created_at.desc())
            .limit(1)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if row is None or row.expires_at <= now or row.attempts >= MAX_ATTEMPTS:
        raise wrong
    if not hmac.compare_digest(row.code_hash, hash_code(code, staff.id, secret)):
        row.attempts += 1
        if row.attempts >= MAX_ATTEMPTS:
            row.used_at = now  # dead
        await session.commit()
        raise wrong
    row.used_at = now
    await session.commit()
    return make_token(session_payload(staff, shop, now), secret)


async def session_owner(
    session: AsyncSession, token: str, now: datetime, secret: str
) -> tuple[Shop, Staff]:
    """Check a dashboard token still belongs to a current owner."""
    payload = read_token(token, secret, now)
    if not payload or payload.get("role") != "owner":
        raise AuthError("signed_out", "Please sign in again.")
    try:
        staff = await session.get(Staff, uuid.UUID(str(payload["sid"])))
    except (KeyError, ValueError):
        staff = None
    if staff is None or staff.role != "owner" or str(staff.shop_id) != payload.get("shop"):
        raise AuthError("signed_out", "Please sign in again.")
    shop = await session.get(Shop, staff.shop_id)
    if shop is None or shop.owner_phone != staff.phone:
        raise AuthError("signed_out", "Please sign in again.")
    return shop, staff


# ---------- sign-up ----------


@dataclass(frozen=True, slots=True)
class NewPerson:
    name: str
    phone: str


async def _phone_in_use(session: AsyncSession, phone: str, now: datetime) -> bool:
    """True if the number belongs to someone. Frees an owner number nobody ever linked."""
    shop = (
        await session.execute(select(Shop).where(Shop.owner_phone == phone))
    ).scalar_one_or_none()
    if shop is not None:
        linked = await session.scalar(
            select(func.count())
            .select_from(Staff)
            .where(Staff.shop_id == shop.id, Staff.telegram_user_id.is_not(None))
        )
        created = shop.created_at or now
        if linked == 0 and created <= now - UNCLAIMED_AFTER:
            await session.execute(delete(Shop).where(Shop.id == shop.id))
            await session.flush()
            return False
        return True
    taken = await session.scalar(
        select(func.count()).select_from(Staff).where(Staff.phone == phone)
    )
    return bool(taken)


async def signup(
    session: AsyncSession,
    shop_name: str,
    owner_name: str,
    owner_phone: str,
    staff: list[NewPerson],
    now: datetime,
) -> Shop:
    shop_name = clean_name(shop_name, "shop name")
    owner_name = clean_name(owner_name, "name", 60)
    phone = clean_phone(owner_phone)
    if len(staff) > MAX_STAFF_AT_SIGNUP:
        raise AuthError("too_many_staff", f"Add up to {MAX_STAFF_AT_SIGNUP} staff now; more later.")
    people = [NewPerson(clean_name(p.name, "staff name", 60), clean_phone(p.phone)) for p in staff]
    numbers = [phone, *(p.phone for p in people)]
    if len(set(numbers)) != len(numbers):
        raise AuthError("duplicate_phone", "Each person needs a different phone number.")
    for number in numbers:
        if await _phone_in_use(session, number, now):
            who = "Your number" if number == phone else f"{mask_phone(number)}"
            raise AuthError(
                "phone_taken",
                f"{who} is already on StockBook. Sign in instead, or use another number.",
            )

    shop = Shop(name=shop_name, owner_phone=phone, channels=["telegram"], created_at=now)
    session.add(shop)
    await session.flush()
    session.add(Staff(shop_id=shop.id, phone=phone, name=owner_name, role="owner"))
    for p in people:
        session.add(Staff(shop_id=shop.id, phone=p.phone, name=p.name, role="staff"))
    await session.commit()
    return shop


# ---------- team ----------


@dataclass(frozen=True, slots=True)
class TeamMember:
    id: uuid.UUID
    name: str | None
    phone: str
    role: str
    linked: bool


async def team(session: AsyncSession, shop_id: uuid.UUID) -> list[TeamMember]:
    rows = (
        await session.execute(
            select(Staff).where(Staff.shop_id == shop_id).order_by(Staff.role.desc(), Staff.name)
        )
    ).scalars()
    return [
        TeamMember(s.id, s.name, s.phone, s.role or "staff", s.telegram_user_id is not None)
        for s in rows
    ]


async def add_staff(
    session: AsyncSession, shop_id: uuid.UUID, raw_name: str, raw_phone: str, now: datetime
) -> TeamMember:
    name = clean_name(raw_name, "name", 60)
    phone = clean_phone(raw_phone)
    if await _phone_in_use(session, phone, now):
        raise AuthError("phone_taken", f"{mask_phone(phone)} is already on StockBook.")
    count = await session.scalar(
        select(func.count()).select_from(Staff).where(Staff.shop_id == shop_id)
    )
    if (count or 0) >= 30:
        raise AuthError("too_many_staff", "A shop can have up to 30 people.")
    staff = Staff(shop_id=shop_id, phone=phone, name=name, role="staff")
    session.add(staff)
    await session.commit()
    return TeamMember(staff.id, name, phone, "staff", False)


async def remove_staff(session: AsyncSession, shop_id: uuid.UUID, staff_id: uuid.UUID) -> str:
    staff = await session.get(Staff, staff_id)
    if staff is None or staff.shop_id != shop_id:
        raise AuthError("not_found", "That person isn't in your shop.")
    if staff.role == "owner":
        raise AuthError("owner", "The owner can't be removed.")
    name = staff.name or mask_phone(staff.phone)
    # Past cash counts stay; they just stop pointing at the person.
    await session.execute(
        update(CashCount).where(CashCount.reported_by == staff.id).values(reported_by=None)
    )
    await session.delete(staff)
    await session.commit()
    return name
