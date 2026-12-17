"""Seed the demo shop. Safe to run more than once (updates in place).

    python -m app.seed

Phones come from DEMO_SHOP_PHONE (owner) and DEMO_STAFF_PHONE (staff).

    python -m app.seed --demo-week --yes   # also WIPES the shop's ledger and writes the
                                           # demo week (see app/demo_week.py)

PRICES: the 100 items, pack sizes and unit selling prices were supplied and confirmed by the
owner on 2026-12-17. Garri, beans (per paint rubber) and palm oil (per 75cl bottle) are counted
in those selling units until the owner says how many fit in a 50 kg bag or a 25 L gallon.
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
PRICES_CONFIRMED = True  # owner confirmed all 100 items and prices on 2026-12-17


@dataclass(frozen=True)
class SeedItem:
    name: str
    category: str
    unit: str  # pack name used when restocking
    units_per_pack: int  # base units in one pack
    selling_price: Decimal  # per base unit
    aliases: list[str] = field(default_factory=list)


ITEMS: list[SeedItem] = [
    SeedItem(n, c, u, p, Decimal(price), aliases)
    for n, c, u, p, price, aliases in [
        (
            "Indomie Chicken 70g",
            "noodles",
            "carton",
            40,
            "350",
            ["indomie", "noodles", "indomie chicken", "indomie belle full"],
        ),
        ("Coca-Cola 35cl glass", "drinks", "crate", 24, "400", ["coke", "coca cola", "coca-cola"]),
        ("Fanta Orange 35cl glass", "drinks", "crate", 24, "400", ["fanta", "orange drink"]),
        ("Malta Guinness can", "drinks", "pack", 24, "900", ["malt", "malta", "malta guinness"]),
        (
            "Eva Water 75cl",
            "drinks",
            "pack",
            12,
            "300",
            ["water", "eva", "eva water", "bottle water"],
        ),
        (
            "Peak Evaporated Milk 160g",
            "dairy",
            "carton",
            48,
            "700",
            ["peak", "peak milk", "milk", "tin milk", "peak tin", "evaporated milk"],
        ),
        ("Milo Refill 400g", "beverages", "carton", 24, "4500", ["milo", "milo refill"]),
        (
            "Golden Penny Spaghetti 500g",
            "pasta",
            "bag",
            20,
            "1300",
            ["spaghetti", "golden penny spaghetti", "spag"],
        ),
        ("Dangote Sugar 500g", "provisions", "bag", 20, "1200", ["sugar", "dangote sugar"]),
        (
            "Kings Vegetable Oil 1L",
            "provisions",
            "carton",
            12,
            "3800",
            ["oil", "kings oil", "vegetable oil", "groundnut oil"],
        ),
        ("Local Rice (per kg)", "grains", "bag", 50, "1800", ["rice", "local rice", "ofada"]),
        ("Dettol Soap 70g", "toiletries", "carton", 72, "600", ["dettol", "soap", "bathing soap"]),
        (
            "Garri Yellow (per paint rubber)",
            "grains",
            "paint rubber",
            1,
            "3200",
            ["garri", "yellow garri", "gari"],
        ),
        (
            "Beans Oloyin (per paint rubber)",
            "grains",
            "paint rubber",
            1,
            "4500",
            ["beans", "oloyin", "honey beans"],
        ),
        ("Golden Penny Semovita 1kg", "grains", "bag", 10, "1600", ["semovita", "semo"]),
        (
            "Peak Milk Sachet 14g",
            "dairy",
            "roll",
            10,
            "150",
            ["peak sachet", "peak milk sachet", "sachet milk"],
        ),
        ("Milo Sachet 20g", "beverages", "roll", 10, "200", ["milo sachet"]),
        ("Dangote Salt 500g", "seasoning", "bag", 40, "350", ["salt", "dangote salt"]),
        (
            "Maggi Star Seasoning (per cube)",
            "seasoning",
            "pack",
            100,
            "30",
            ["maggi", "maggi star", "maggi cube"],
        ),
        (
            "Gino Tomato Paste 70g sachet",
            "seasoning",
            "pack",
            50,
            "200",
            ["gino", "tomato paste", "tomatoes paste", "gino tomato"],
        ),
        (
            "Titus Sardines 125g",
            "canned food",
            "carton",
            50,
            "1200",
            ["titus", "sardine", "sardines"],
        ),
        ("Cabin Biscuits (single pack)", "snacks", "carton", 24, "300", ["cabin", "cabin biscuit"]),
        ("Gala Sausage Roll", "snacks", "carton", 32, "250", ["gala", "sausage roll"]),
        (
            "Lipton Yellow Label Tea (25 bags)",
            "beverages",
            "carton",
            24,
            "1100",
            ["lipton", "lipton tea"],
        ),
        (
            "Close-Up Toothpaste 50g",
            "toiletries",
            "carton",
            72,
            "550",
            ["close up", "closeup", "close-up toothpaste"],
        ),
        ("Viva Plus Detergent 170g", "household", "carton", 48, "400", ["viva", "viva plus"]),
        ("Hypo Bleach Sachet 45ml", "household", "pack", 30, "100", ["hypo", "bleach"]),
        (
            "Morning Fresh Liquid Soap 400ml",
            "household",
            "carton",
            24,
            "1100",
            ["morning fresh", "liquid soap", "dish soap"],
        ),
        (
            "Rose Tissue Paper (single roll)",
            "toiletries",
            "bag",
            48,
            "250",
            ["tissue", "rose tissue", "toilet roll", "tissue paper"],
        ),
        (
            "Always Sanitary Pad (8 pads)",
            "toiletries",
            "pack",
            12,
            "950",
            ["always", "sanitary pad", "pad"],
        ),
        (
            "Indomie Hungry Man 180g",
            "noodles",
            "carton",
            24,
            "700",
            ["hungry man", "indomie hungry man"],
        ),
        (
            "Indomie Super Pack 120g",
            "noodles",
            "carton",
            40,
            "500",
            ["super pack", "indomie super pack"],
        ),
        (
            "Golden Penny Noodles 70g",
            "noodles",
            "carton",
            40,
            "320",
            ["golden penny noodles", "gp noodles"],
        ),
        (
            "Power Pasta Spaghetti 500g",
            "pasta",
            "bag",
            20,
            "1250",
            ["power pasta", "power spaghetti"],
        ),
        (
            "Golden Penny Macaroni 500g",
            "pasta",
            "bag",
            20,
            "1300",
            ["macaroni", "golden penny macaroni"],
        ),
        ("Honeywell Semolina 1kg", "grains", "bag", 10, "1600", ["honeywell semolina", "semolina"]),
        (
            "Poundo Yam Flour 1kg",
            "grains",
            "bag",
            10,
            "2200",
            ["poundo", "poundo yam", "yam flour"],
        ),
        ("Golden Penny Golden Vita 1kg", "grains", "bag", 10, "1500", ["golden vita"]),
        ("Quaker Oats 500g", "grains", "carton", 12, "2500", ["quaker", "oats", "quaker oats"]),
        ("Golden Morn 45g sachet", "cereals", "roll", 10, "250", ["golden morn sachet"]),
        (
            "Golden Morn 300g pack",
            "cereals",
            "carton",
            12,
            "1800",
            ["golden morn", "golden morn pack"],
        ),
        (
            "Kellogg's Corn Flakes 32g sachet",
            "cereals",
            "roll",
            10,
            "200",
            ["cornflakes sachet", "corn flakes sachet"],
        ),
        (
            "Kellogg's Corn Flakes 350g pack",
            "cereals",
            "carton",
            12,
            "2600",
            ["cornflakes", "corn flakes", "kelloggs"],
        ),
        (
            "Three Crowns Evaporated Milk 160g",
            "dairy",
            "carton",
            48,
            "650",
            ["three crowns", "three crown", "3 crowns"],
        ),
        (
            "Three Crowns Milk Sachet 14g",
            "dairy",
            "roll",
            10,
            "140",
            ["three crowns sachet", "three crown sachet"],
        ),
        (
            "Dano Cool Cow Sachet 12g",
            "dairy",
            "roll",
            10,
            "120",
            ["dano", "cool cow", "dano sachet"],
        ),
        ("Cowbell Milk Sachet 12g", "dairy", "roll", 10, "130", ["cowbell", "cowbell sachet"]),
        (
            "Bournvita Refill 400g",
            "beverages",
            "carton",
            24,
            "4200",
            ["bournvita", "bournvita refill"],
        ),
        ("Bournvita Sachet 20g", "beverages", "roll", 10, "180", ["bournvita sachet"]),
        ("Ovaltine Sachet 18g", "beverages", "roll", 10, "180", ["ovaltine"]),
        ("Nescafe 3-in-1 Sachet 25g", "beverages", "roll", 10, "250", ["nescafe", "coffee"]),
        ("Top Tea (25 bags)", "beverages", "carton", 24, "950", ["top tea"]),
        (
            "St. Louis Cube Sugar 500g",
            "provisions",
            "carton",
            20,
            "1500",
            ["st louis", "cube sugar", "st louis sugar"],
        ),
        (
            "Blue Band Margarine 250g",
            "dairy",
            "carton",
            24,
            "1400",
            ["blue band", "blueband", "margarine"],
        ),
        (
            "Blue Band Margarine Sachet 15g",
            "dairy",
            "pack",
            24,
            "150",
            ["blue band sachet", "blueband sachet"],
        ),
        (
            "Bama Mayonnaise 235ml",
            "condiments",
            "carton",
            12,
            "2200",
            ["bama", "mayonnaise", "mayo"],
        ),
        ("Heinz Baked Beans 415g", "canned food", "carton", 24, "1900", ["baked beans", "heinz"]),
        ("Geisha Mackerel 155g", "canned food", "carton", 50, "1400", ["geisha", "mackerel"]),
        (
            "Exeter Corned Beef 200g",
            "canned food",
            "carton",
            24,
            "3200",
            ["exeter", "corned beef", "corn beef"],
        ),
        (
            "Derica Tomato Paste 70g sachet",
            "seasoning",
            "pack",
            50,
            "200",
            ["derica", "derica tomato"],
        ),
        (
            "Sonia Tomato Paste 70g sachet",
            "seasoning",
            "pack",
            50,
            "190",
            ["sonia", "sonia tomato"],
        ),
        ("Knorr Chicken Cube (per cube)", "seasoning", "pack", 50, "40", ["knorr", "knorr cube"]),
        ("Royco Beef Cube (per cube)", "seasoning", "pack", 100, "30", ["royco", "royco cube"]),
        ("Onga Stew Seasoning 10g sachet", "seasoning", "pack", 50, "100", ["onga", "onga stew"]),
        (
            "Ducros Curry Powder 25g sachet",
            "seasoning",
            "pack",
            24,
            "250",
            ["curry", "ducros curry"],
        ),
        ("Ducros Thyme 15g sachet", "seasoning", "pack", 24, "250", ["thyme", "ducros thyme"]),
        (
            "Power Oil 75ml sachet",
            "provisions",
            "strip",
            10,
            "350",
            ["power oil sachet", "sachet oil"],
        ),
        (
            "Power Oil 750ml bottle",
            "provisions",
            "carton",
            12,
            "2900",
            ["power oil", "power oil bottle"],
        ),
        (
            "Red Palm Oil (75cl bottle)",
            "provisions",
            "bottle",
            1,
            "2200",
            ["palm oil", "red oil", "red palm oil"],
        ),
        (
            "Mamador Vegetable Oil 1L",
            "provisions",
            "carton",
            12,
            "3900",
            ["mamador", "mamador oil"],
        ),
        ("Sprite 35cl glass", "drinks", "crate", 24, "400", ["sprite"]),
        ("Pepsi 50cl PET bottle", "drinks", "pack", 12, "450", ["pepsi"]),
        ("Mirinda Orange 50cl PET bottle", "drinks", "pack", 12, "450", ["mirinda"]),
        ("Maltina Classic 33cl can", "drinks", "pack", 24, "900", ["maltina"]),
        ("Amstel Malta 33cl can", "drinks", "pack", 24, "900", ["amstel", "amstel malta"]),
        ("Nutri-Milk 500ml PET bottle", "drinks", "pack", 12, "750", ["nutri milk", "nutrimilk"]),
        ("Hollandia Yoghurt 1L", "drinks", "pack", 10, "2200", ["hollandia", "yoghurt", "yogurt"]),
        (
            "Chivita Active 1L juice",
            "drinks",
            "pack",
            10,
            "2100",
            ["chivita", "juice", "chivita active"],
        ),
        (
            "Lucozade Boost 50cl PET bottle",
            "drinks",
            "pack",
            12,
            "950",
            ["lucozade", "lucozade boost"],
        ),
        (
            "Fearless Energy Drink 50cl PET",
            "drinks",
            "pack",
            12,
            "600",
            ["fearless", "energy drink"],
        ),
        ("Cway Table Water 75cl", "drinks", "pack", 12, "250", ["cway", "cway water"]),
        (
            "Pure Water (Sachet Water)",
            "drinks",
            "bag",
            20,
            "30",
            ["pure water", "sachet water", "pure-water"],
        ),
        ("Digestive Biscuits (single pack)", "snacks", "carton", 24, "500", ["digestive"]),
        ("Yale Shortbread Biscuits", "snacks", "carton", 36, "200", ["yale", "shortbread"]),
        (
            "Minimie Chin Chin 45g",
            "snacks",
            "carton",
            48,
            "200",
            ["minimie", "chin chin", "chinchin"],
        ),
        ("Plantain Chips (single pack)", "snacks", "bag", 20, "300", ["plantain chips", "chips"]),
        ("TomTom Menthol Sweet (per sweet)", "snacks", "pack", 60, "30", ["tomtom", "tom tom"]),
        ("Buttermint Sweet (per sweet)", "snacks", "pack", 60, "30", ["buttermint"]),
        ("Lux Beauty Soap 70g", "toiletries", "carton", 72, "450", ["lux", "lux soap"]),
        ("Premier Cool Soap 70g", "toiletries", "carton", 72, "500", ["premier", "premier cool"]),
        (
            "Oral-B Toothpaste 50g",
            "toiletries",
            "carton",
            72,
            "600",
            ["oral b", "oral-b", "toothpaste"],
        ),
        ("Medium Toothbrush (single)", "toiletries", "pack", 12, "400", ["toothbrush", "brush"]),
        ("Vaseline Blue Seal 50ml", "toiletries", "carton", 24, "1200", ["vaseline", "blue seal"]),
        (
            "Nivea Body Lotion 250ml",
            "toiletries",
            "carton",
            12,
            "3800",
            ["nivea", "body lotion", "cream"],
        ),
        (
            "Sure Roll-On Deodorant 50ml",
            "toiletries",
            "pack",
            6,
            "2400",
            ["sure", "roll on", "deodorant"],
        ),
        ("Sunlight Detergent 170g", "household", "carton", 48, "420", ["sunlight"]),
        ("Ariel Detergent 170g", "household", "carton", 48, "450", ["ariel", "detergent"]),
        (
            "Canoe Laundry Bar Soap 200g",
            "household",
            "carton",
            36,
            "600",
            ["canoe", "bar soap", "laundry soap"],
        ),
        (
            "Raid Insecticide Spray 300ml",
            "household",
            "carton",
            12,
            "3200",
            ["raid", "insecticide", "otapiapia"],
        ),
        (
            "Safety Matches (single box)",
            "household",
            "pack",
            10,
            "50",
            ["matches", "match", "matchbox"],
        ),
    ]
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
