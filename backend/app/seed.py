"""Seed the demo shop. Safe to run more than once (updates in place).

    python -m app.seed

Phones come from DEMO_SHOP_PHONE (owner) and DEMO_STAFF_PHONE (staff).

    python -m app.seed --demo-week --yes   # also WIPES the shop's ledger and writes the
                                           # demo week (see app/demo_week.py)

DRAFT PRICES: the selling prices below are placeholders written by the developer, not
researched Minna prices. Confirm or correct every price before the demo.
"""

import asyncio
import sys
from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_sessionmaker
from app.identity import normalize_phone
from app.models import Item, Shop, Staff

SHOP_NAME = "Mama Ngozi Provisions, Minna"
SHOP_CHANNELS = ["moniepoint", "opay", "bank"]
PRICES_CONFIRMED = False  # flip to True once the owner has checked ITEMS


@dataclass(frozen=True)
class SeedItem:
    name: str
    category: str
    unit: str  # pack name used when restocking
    units_per_pack: int  # base units in one pack
    selling_price: Decimal  # per base unit (DRAFT)
    aliases: list[str] = field(default_factory=list)


ITEMS: list[SeedItem] = [
    SeedItem(
        "Indomie Chicken 70g",
        "noodles",
        "carton",
        40,
        Decimal("350"),
        ["indomie", "noodles", "indomie chicken", "indomie belle full"],
    ),
    SeedItem(
        "Coca-Cola 35cl glass",
        "drinks",
        "crate",
        24,
        Decimal("400"),
        ["coke", "coca cola", "coca-cola"],
    ),
    SeedItem(
        "Fanta Orange 35cl glass", "drinks", "crate", 24, Decimal("400"), ["fanta", "orange drink"]
    ),
    SeedItem(
        "Malta Guinness can",
        "drinks",
        "pack",
        24,
        Decimal("900"),
        ["malt", "malta", "malta guinness"],
    ),
    SeedItem(
        "Eva Water 75cl",
        "drinks",
        "pack",
        12,
        Decimal("300"),
        ["water", "eva", "eva water", "bottle water"],
    ),
    SeedItem(
        "Peak Evaporated Milk 160g",
        "dairy",
        "carton",
        48,
        Decimal("700"),
        ["peak", "peak milk", "milk", "tin milk"],
    ),
    SeedItem(
        "Milo Refill 400g", "beverages", "carton", 24, Decimal("4500"), ["milo", "milo refill"]
    ),
    SeedItem(
        "Golden Penny Spaghetti 500g",
        "pasta",
        "carton",
        20,
        Decimal("1300"),
        ["spaghetti", "golden penny", "spag"],
    ),
    SeedItem(
        "Dangote Sugar 500g", "provisions", "bag", 20, Decimal("1200"), ["sugar", "dangote sugar"]
    ),
    SeedItem(
        "Kings Vegetable Oil 1L",
        "provisions",
        "carton",
        12,
        Decimal("3800"),
        ["oil", "kings oil", "vegetable oil", "groundnut oil"],
    ),
    SeedItem(
        "Local Rice (per kg)", "grains", "bag", 50, Decimal("1800"), ["rice", "local rice", "ofada"]
    ),
    SeedItem(
        "Dettol Soap 70g",
        "toiletries",
        "carton",
        72,
        Decimal("600"),
        ["dettol", "soap", "bathing soap"],
    ),
]


async def seed(session: AsyncSession, owner_phone: str, staff_phone: str) -> Shop:
    owner_phone, staff_phone = normalize_phone(owner_phone), normalize_phone(staff_phone)
    # Find the demo shop by owner phone, or by name if the demo phone was changed.
    shop = (
        await session.execute(select(Shop).where(Shop.owner_phone == owner_phone))
    ).scalar_one_or_none() or (
        await session.execute(select(Shop).where(Shop.name == SHOP_NAME))
    ).scalar_one_or_none()
    if shop is None:
        shop = Shop(name=SHOP_NAME, owner_phone=owner_phone, channels=SHOP_CHANNELS)
        session.add(shop)
        await session.flush()
    else:
        shop.name, shop.owner_phone, shop.channels = SHOP_NAME, owner_phone, SHOP_CHANNELS

    # One owner and one staff member; a changed phone updates the existing row.
    for phone, name, role in (
        (owner_phone, "Mama Ngozi", "owner"),
        (staff_phone, "Shop staff", "staff"),
    ):
        staff = (
            (
                await session.execute(
                    select(Staff).where(Staff.shop_id == shop.id, Staff.role == role).limit(1)
                )
            )
            .scalars()
            .first()
        )
        if staff is None:
            session.add(Staff(shop_id=shop.id, phone=phone, name=name, role=role))
        else:
            if staff.phone != phone:
                staff.telegram_user_id = None  # a new number is a new person; re-link on Telegram
            staff.phone, staff.name = phone, name
        await session.flush()

    existing = {
        i.name: i
        for i in (await session.execute(select(Item).where(Item.shop_id == shop.id))).scalars()
    }
    for s in ITEMS:
        item = existing.get(s.name) or Item(shop_id=shop.id, name=s.name)
        item.category, item.unit, item.units_per_pack = s.category, s.unit, s.units_per_pack
        item.selling_price, item.aliases = s.selling_price, s.aliases
        session.add(item)

    await session.commit()
    return shop


async def main() -> None:
    settings = get_settings()
    if not settings.demo_shop_phone or not settings.demo_staff_phone:
        raise SystemExit("Set DEMO_SHOP_PHONE and DEMO_STAFF_PHONE in backend/.env first")
    if settings.demo_shop_phone == settings.demo_staff_phone:
        raise SystemExit("Owner and staff need different phone numbers")
    async with get_sessionmaker()() as session:
        shop = await seed(session, settings.demo_shop_phone, settings.demo_staff_phone)
    print(f"Seeded {shop.name}: {len(ITEMS)} items, owner + 1 staff")
    if "--demo-week" in sys.argv:
        if "--yes" not in sys.argv:
            raise SystemExit(
                "--demo-week deletes this shop's stock, money, cash and checks. Add --yes."
            )
        from app.demo_week import build_demo_week
        from app.fmt import local_today, naira

        async with get_sessionmaker()() as session:
            gap = await build_demo_week(session, shop.id, local_today())
        print(f"Demo week written (DEMO data). Planted gap: {naira(gap)}, alert not sent yet.")
    if not PRICES_CONFIRMED:
        print("WARNING: item prices are DRAFT placeholders. Confirm them before the demo.")


if __name__ == "__main__":
    asyncio.run(main())
