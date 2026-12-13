"""The demo week: seven days of DEMO ledger data with exactly one planted gap.

    python -m app.seed --demo-week --yes

Everything here is synthetic demo data, labelled so in every row (source_ref "demo-week",
narrations starting "DEMO"). It is not a real shop's statement or sales.

Each day: staff count the shelves at 8pm, some sales are paid by POS/transfer, the rest in
cash, and a cash count is sent. Tuesday has a restock (20 carton Indomie, 10 crate Coke,
matching the demo voice note). Every day reconciles to ₦0 except Wednesday, when one crate of
Coke and one crate of Fanta (48 bottles) leave the shelf with no payment.

Wednesday's alert is left unsent, so it goes out live when staff reply "ok" to the next
shelf count in the demo. The owner can also type "report" for the weekly report.
"""

import itertools
import random
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.fmt import local_tz
from app.ledger import NewMoneyEvent, insert_money_events, save_reconciliation, snapshots
from app.models import (
    CashCount,
    Item,
    MoneyEvent,
    PendingReply,
    Reconciliation,
    Staff,
    StockEvent,
)

SOURCE = "demo-week"
COUNT_AT = time(20, 0)
CARD_SHARE = Decimal("0.55")  # roughly half of informal sales are cash

# Daily units sold (min, max) per item name, and opening stock in base units.
DEMO_ITEMS: dict[str, tuple[int, int, int]] = {
    "Indomie Chicken 70g": (25, 45, 160),
    "Coca-Cola 35cl glass": (18, 30, 120),
    "Fanta Orange 35cl glass": (10, 20, 96),
    "Malta Guinness can": (6, 14, 72),
    "Eva Water 75cl": (10, 20, 96),
    "Peak Evaporated Milk 160g": (8, 16, 96),
    "Milo Refill 400g": (1, 4, 24),
    "Golden Penny Spaghetti 500g": (4, 10, 60),
    "Dangote Sugar 500g": (3, 8, 40),
    "Kings Vegetable Oil 1L": (1, 4, 24),
    "Local Rice (per kg)": (5, 12, 100),
    "Dettol Soap 70g": (3, 8, 72),
}
# Tuesday restock, in base units (cartons/crates converted with the seed's pack sizes).
TUESDAY_RESTOCK = {"Indomie Chicken 70g": 20 * 40, "Coca-Cola 35cl glass": 10 * 24}
# Items left to run low on purpose, so "Wetin dey finish?" has a clear answer in the demo.
# Everything else is topped up a pack at a time to keep KEEP_DAYS of the busiest day's sales.
RUN_LOW = {"Fanta Orange 35cl glass", "Peak Evaporated Milk 160g"}
KEEP_DAYS = 4
# The planted gap on Wednesday: units that leave with no payment.
WEDNESDAY_MISSING = {"Coca-Cola 35cl glass": 24, "Fanta Orange 35cl glass": 24}


@dataclass
class DemoDay:
    day: date
    sold: dict[str, int]  # paid-for units
    missing: dict[str, int]  # units gone with no payment
    restock: dict[str, int]
    closing: dict[str, int]
    card: list[Decimal] = field(default_factory=list)  # POS / transfer credits
    cash: Decimal = Decimal(0)


def week_days(today: date) -> list[date]:
    """The seven full days before today."""
    return [today - timedelta(days=n) for n in range(7, 0, -1)]


def split_card(total: Decimal, rng: random.Random) -> list[Decimal]:
    """Split a card/transfer total into customer-sized payments that add up exactly."""
    out: list[Decimal] = []
    left = total
    while left > 0:
        amount = min(left, Decimal(rng.choice([350, 400, 700, 800, 1200, 1500, 2500, 4500])))
        out.append(amount)
        left -= amount
    return out


def plan_week(
    prices: dict[str, Decimal], today: date, pack: dict[str, int] | None = None, seed: int = 7
) -> tuple[dict[str, int], list[DemoDay]]:
    """Pure: opening stock and seven days of paid sales, restocks, counts, card and cash.

    Besides Tuesday's scripted restock, items are topped up a pack at a time in the morning
    (``pack`` = units per pack): RUN_LOW items only when they could run out that day, the rest
    to keep KEEP_DAYS of stock. No count ever goes negative.
    """
    rng = random.Random(seed)
    pack = pack or {}
    opening = {name: spec[2] for name, spec in DEMO_ITEMS.items()}
    stock = dict(opening)
    days = []
    for d in week_days(today):
        restock = dict(TUESDAY_RESTOCK) if d.weekday() == 1 else {}
        missing = WEDNESDAY_MISSING if d.weekday() == 2 else {}
        for name, (_, high, _) in DEMO_ITEMS.items():
            size = max(pack.get(name, 24), 1)
            days_cover = 1 if name in RUN_LOW else KEEP_DAYS
            while stock[name] + restock.get(name, 0) < high * days_cover + missing.get(name, 0):
                restock[name] = restock.get(name, 0) + size
        sold = {}
        for name, (low, high, _) in DEMO_ITEMS.items():
            available = stock[name] + restock.get(name, 0) - missing.get(name, 0)
            sold[name] = min(rng.randint(low, high), available)
        closing = {
            n: stock[n] + restock.get(n, 0) - sold[n] - missing.get(n, 0) for n in DEMO_ITEMS
        }
        value = sum((prices[n] * sold[n] for n in DEMO_ITEMS), Decimal(0))
        card_total = (value * CARD_SHARE / 50).quantize(Decimal(1)) * 50
        day = DemoDay(d, sold, dict(missing), dict(restock), closing)
        day.card = split_card(card_total, rng)
        day.cash = value - card_total
        days.append(day)
        stock = closing
    return opening, days


async def wipe_ledger(session: AsyncSession, shop_id: uuid.UUID) -> None:
    """Delete this shop's stock, money, cash, reconciliations and open questions."""
    for model in (Reconciliation, StockEvent, MoneyEvent, CashCount, PendingReply):
        await session.execute(delete(model).where(model.shop_id == shop_id))


def _at(d: date, t: time) -> datetime:
    return datetime.combine(d, t, tzinfo=local_tz())


async def build_demo_week(session: AsyncSession, shop_id: uuid.UUID, today: date) -> Decimal:
    """Wipe the shop's ledger and write the demo week. Returns the planted gap in naira."""
    await wipe_ledger(session, shop_id)
    items = {
        i.name: i
        for i in (await session.execute(select(Item).where(Item.shop_id == shop_id))).scalars()
    }
    missing_names = set(DEMO_ITEMS) - set(items)
    if missing_names:
        raise SystemExit(f"Run the plain seed first; missing items: {sorted(missing_names)}")
    prices = {n: items[n].selling_price or Decimal(0) for n in DEMO_ITEMS}
    packs = {n: items[n].units_per_pack or 1 for n in DEMO_ITEMS}
    opening, days = plan_week(prices, today, packs)
    staff_id = (
        await session.execute(select(Staff.id).where(Staff.shop_id == shop_id).limit(1))
    ).scalar()
    rng = random.Random(11)

    def count(name: str, qty: int, ts: datetime, kind: str) -> StockEvent:
        return StockEvent(
            shop_id=shop_id,
            item_id=items[name].id,
            type=kind,
            quantity=Decimal(qty),
            source="photo",
            confidence=1.0,
            source_ref=SOURCE,
            confirmed=True,
            ts=ts,
        )

    first = _at(days[0].day - timedelta(days=1), COUNT_AT)
    session.add_all(count(n, q, first, "opening") for n, q in opening.items())
    for day in days:
        for name, qty in day.restock.items():
            session.add(
                StockEvent(
                    shop_id=shop_id,
                    item_id=items[name].id,
                    type="restock",
                    quantity=Decimal(qty),
                    source="voice",
                    confidence=1.0,
                    source_ref=SOURCE,
                    confirmed=True,
                    ts=_at(day.day, time(10, 0)),
                )
            )
        session.add_all(
            count(n, q, _at(day.day, COUNT_AT), "count") for n, q in day.closing.items()
        )
        events = []
        for n, amount in enumerate(day.card):
            minute = 8 * 60 + rng.randint(0, 11 * 60)
            pos = n % 3 != 0
            events.append(
                NewMoneyEvent(
                    amount=amount,
                    direction="credit",
                    ts=_at(day.day, time(minute // 60, minute % 60, n % 60)),
                    counterparty=None if pos else f"DEMO CUSTOMER {n + 1}",
                    narration="DEMO POS PURCHASE" if pos else "DEMO TRANSFER FROM CUSTOMER",
                    class_="sale",
                    confidence=1.0,
                )
            )
        await insert_money_events(session, shop_id, "moniepoint", events, SOURCE)
        session.add(
            CashCount(
                shop_id=shop_id,
                date=day.day,
                amount=day.cash,
                reported_by=staff_id,
                source_ref=SOURCE,
            )
        )
    await session.execute(
        MoneyEvent.__table__.update()
        .where(MoneyEvent.shop_id == shop_id, MoneyEvent.source_ref == SOURCE)
        .values(confirmed=True)
    )
    await session.flush()

    snaps = await snapshots(session, shop_id)
    now = datetime.now(local_tz())
    gap = Decimal(0)
    for before, after in itertools.pairwise(snaps):
        rec = await save_reconciliation(session, shop_id, before, after)
        if rec.status == "gap":
            gap += rec.leakage or 0  # left unalerted: it goes out live in the demo
        else:
            rec.alerted_at = now
    await session.commit()
    return gap
