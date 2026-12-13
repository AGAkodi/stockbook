"""Who sent this message? Phone normalisation and shop/staff lookup."""

import re
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Shop, Staff


def normalize_phone(raw: str) -> str:
    """Normalise a Nigerian or international number to digits with country code, no '+'.

    '+234 801 234 5678', '08012345678' and '2348012345678' all become '2348012345678'.
    """
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        return "234" + digits[1:]
    if len(digits) == 10 and digits[0] in "789":
        return "234" + digits
    return digits


@dataclass(frozen=True, slots=True)
class Member:
    shop_id: uuid.UUID
    shop_name: str
    staff_id: uuid.UUID | None
    role: str  # owner | staff
    name: str | None


async def _member_for_staff(session: AsyncSession, staff: Staff) -> Member | None:
    shop = await session.get(Shop, staff.shop_id)
    if shop is None:
        return None
    return Member(shop.id, shop.name, staff.id, staff.role, staff.name)


async def find_by_phone(session: AsyncSession, phone: str) -> Member | None:
    phone = normalize_phone(phone)
    shop = (
        await session.execute(select(Shop).where(Shop.owner_phone == phone))
    ).scalar_one_or_none()
    if shop is not None:
        staff = (
            await session.execute(
                select(Staff).where(Staff.shop_id == shop.id, Staff.phone == phone)
            )
        ).scalar_one_or_none()
        return Member(
            shop.id, shop.name, staff.id if staff else None, "owner", staff and staff.name
        )
    staff = (
        (await session.execute(select(Staff).where(Staff.phone == phone).limit(1)))
        .scalars()
        .first()
    )
    return await _member_for_staff(session, staff) if staff else None


async def find_member(session: AsyncSession, channel: str, sender: str) -> Member | None:
    if channel == "telegram":
        staff = (
            await session.execute(select(Staff).where(Staff.telegram_user_id == int(sender)))
        ).scalar_one_or_none()
        return await _member_for_staff(session, staff) if staff else None
    return await find_by_phone(session, sender)


async def link_sender(
    session: AsyncSession, channel: str, sender: str, phone: str
) -> Member | None:
    """Attach a channel identity to a known phone (Telegram contact share).

    Returns the member if the phone belongs to a shop, else None. Caller commits.
    """
    if channel != "telegram":
        return await find_by_phone(session, phone)
    member = await find_by_phone(session, phone)
    if member is None:
        return None
    phone = normalize_phone(phone)
    if member.staff_id is None:  # owner without a staff row yet
        staff = Staff(shop_id=member.shop_id, phone=phone, role="owner")
        session.add(staff)
    else:
        staff = await session.get(Staff, member.staff_id)
        assert staff is not None
    staff.telegram_user_id = int(sender)
    await session.flush()
    return Member(member.shop_id, member.shop_name, staff.id, member.role, staff.name)


def address_for(staff: Staff, channel_name: str) -> str | None:
    """What channel.send_text takes for this person: chat id (Telegram) or phone."""
    if channel_name == "telegram":
        return str(staff.telegram_user_id) if staff.telegram_user_id else None
    return staff.phone


async def owner_addresses(
    session: AsyncSession, shop_id: uuid.UUID, channel_name: str
) -> list[str]:
    owners = (
        await session.execute(select(Staff).where(Staff.shop_id == shop_id, Staff.role == "owner"))
    ).scalars()
    return [a for o in owners if (a := address_for(o, channel_name))]


async def staff_names(session: AsyncSession, shop_id: uuid.UUID) -> list[str]:
    rows = (await session.execute(select(Staff.name).where(Staff.shop_id == shop_id))).scalars()
    return [n for n in rows if n]
