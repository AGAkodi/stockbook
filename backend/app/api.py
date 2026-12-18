"""JSON API for the dashboard: sign-up, sign-in codes and team management.

Only the dashboard's server calls these routes (it sends X-Dashboard-Key), so people's
browsers never talk to the backend directly. The dashboard forwards the visitor's IP in
X-Client-IP, which is trusted only because the key proves who is calling.
"""

from __future__ import annotations

import hmac
import logging
import uuid
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app import auth
from app.channels.base import Channel
from app.config import get_settings, secret_value
from app.db import get_sessionmaker
from app.fmt import local_tz

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


# ---------- dependencies ----------


async def db() -> AsyncIterator[AsyncSession]:
    async with get_sessionmaker()() as session:
        yield session


def get_channel(request: Request) -> Channel | None:
    return getattr(request.app.state, "channel", None)


def now() -> datetime:
    return datetime.now(local_tz())


def session_secret() -> str:
    secret = secret_value(get_settings().session_secret).strip()
    if len(secret) < 16:
        raise HTTPException(503, "Accounts are not set up on this server")
    return secret


def dashboard_only(x_dashboard_key: Annotated[str, Header()] = "") -> None:
    expected = secret_value(get_settings().dashboard_api_key)
    if not expected:
        raise HTTPException(503, "Accounts are not set up on this server")
    if not hmac.compare_digest(x_dashboard_key.encode(), expected.encode()):
        raise HTTPException(401, "Not allowed")


def client_ip(x_client_ip: Annotated[str, Header()] = "") -> str:
    return x_client_ip.strip()[:64] or "unknown"


def limit(key: str, n: int, window_s: float) -> None:
    if not auth.limiter.allow(key, n, window_s):
        raise HTTPException(429, "Too many tries. Wait a few minutes, then try again.")


DB = Annotated[AsyncSession, Depends(db)]
IP = Annotated[str, Depends(client_ip)]
Secret = Annotated[str, Depends(session_secret)]
Chan = Annotated[Channel | None, Depends(get_channel)]


def refuse(err: auth.AuthError, status: int = 400) -> JSONResponse:
    return JSONResponse({"error": err.code, "message": err.message}, status_code=status)


# ---------- models ----------


class Person(BaseModel):
    name: str = Field(max_length=120)
    phone: str = Field(max_length=40)


class SignupIn(BaseModel):
    shop_name: str = Field(max_length=200)
    owner_name: str = Field(max_length=120)
    phone: str = Field(max_length=40)
    staff: list[Person] = Field(default_factory=list, max_length=auth.MAX_STAFF_AT_SIGNUP)


class PhoneIn(BaseModel):
    phone: str = Field(max_length=40)


class VerifyIn(BaseModel):
    phone: str = Field(max_length=40)
    code: str = Field(max_length=20)


# ---------- routes ----------

router.dependencies.append(Depends(dashboard_only))

SENT_MESSAGE = (
    "If this number owns a shop on StockBook and is linked to the bot, a code is on its way "
    "in your StockBook chat."
)


@router.get("/info")
async def info(channel: Chan) -> JSONResponse:
    """Public facts the sign-in and sign-up pages show, like the link to the bot."""
    link = await channel.chat_link() if channel else ""
    return JSONResponse({"chat_link": link, "channel": get_settings().channel})


@router.post("/signup", status_code=201)
async def signup(body: SignupIn, session: DB, ip: IP, channel: Chan) -> JSONResponse:
    limit(f"signup:{ip}", 5, 3600)
    try:
        shop = await auth.signup(
            session,
            body.shop_name,
            body.owner_name,
            body.phone,
            [auth.NewPerson(p.name, p.phone) for p in body.staff],
            now(),
        )
    except auth.AuthError as err:
        await session.rollback()
        return refuse(err, 409 if err.code == "phone_taken" else 400)
    link = await channel.chat_link() if channel else ""
    logger.info("New shop signed up: %s", shop.id)
    return JSONResponse(
        {"shop_id": str(shop.id), "shop_name": shop.name, "chat_link": link}, status_code=201
    )


@router.post("/auth/request-code")
async def request_code(
    body: PhoneIn, session: DB, ip: IP, secret: Secret, channel: Chan
) -> JSONResponse:
    limit(f"code-ip:{ip}", 10, 900)
    try:
        result = await auth.request_code(session, body.phone, now(), secret)
    except auth.AuthError as err:
        return refuse(err, 429 if err.code == "too_many_codes" else 400)
    if result.status == "sent" and result.code and result.send_to is not None:
        if channel is None:
            raise HTTPException(503, "The chat service isn't running, so no code can be sent")
        await channel.send_text(str(result.send_to), auth.code_message(result.code))
    # Same answer whether or not the number exists, so the form can't be used to look people up.
    link = await channel.chat_link() if channel else ""
    return JSONResponse({"status": "ok", "message": SENT_MESSAGE, "chat_link": link})


@router.post("/auth/verify")
async def verify(body: VerifyIn, session: DB, ip: IP, secret: Secret) -> JSONResponse:
    limit(f"verify-ip:{ip}", 20, 900)
    try:
        token = await auth.verify_code(session, body.phone, body.code, now(), secret)
    except auth.AuthError as err:
        return refuse(err)
    return JSONResponse({"token": token})


async def owner(
    session: DB, secret: Secret, authorization: Annotated[str, Header()] = ""
) -> auth.TeamMember:
    token = authorization.removeprefix("Bearer ").strip()
    try:
        shop, staff = await auth.session_owner(session, token, now(), secret)
    except auth.AuthError as err:
        raise HTTPException(401, err.message) from err
    return auth.TeamMember(shop.id, staff.name, staff.phone, "owner", True)


Owner = Annotated[auth.TeamMember, Depends(owner)]


def _member(m: auth.TeamMember) -> dict[str, object]:
    return {
        "id": str(m.id),
        "name": m.name,
        "phone": auth.mask_phone(m.phone),
        "role": m.role,
        "linked": m.linked,
    }


@router.get("/team")
async def get_team(me: Owner, session: DB) -> JSONResponse:
    members = await auth.team(session, me.id)  # me.id holds the shop id
    return JSONResponse({"members": [_member(m) for m in members]})


@router.post("/team", status_code=201)
async def add_member(body: Person, me: Owner, session: DB, channel: Chan) -> JSONResponse:
    limit(f"team:{me.id}", 30, 3600)
    try:
        member = await auth.add_staff(session, me.id, body.name, body.phone, now())
    except auth.AuthError as err:
        await session.rollback()
        return refuse(err, 409 if err.code == "phone_taken" else 400)
    link = await channel.chat_link() if channel else ""
    return JSONResponse({"member": _member(member), "chat_link": link}, status_code=201)


@router.delete("/team/{staff_id}")
async def remove_member(staff_id: uuid.UUID, me: Owner, session: DB) -> JSONResponse:
    try:
        name = await auth.remove_staff(session, me.id, staff_id)
    except auth.AuthError as err:
        return refuse(err, 404 if err.code == "not_found" else 400)
    return JSONResponse({"removed": name})
