"""Write and read ledger events. The only module that turns ledger rows into numbers."""

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.fmt import local_tz
from app.models import CashCount, Item, MoneyEvent, Reconciliation, StockEvent
from app.reconcile import CashDay, ItemPeriod, MoneyIn, Period, Result, reconcile
from app.schemas import StatementTxn


@dataclass(frozen=True, slots=True)
class NewMoneyEvent:
    amount: Decimal
    direction: str
    ts: datetime
    counterparty: str | None
    narration: str | None
    class_: str
    confidence: float
    id: uuid.UUID = field(default_factory=uuid.uuid4)


def txn_timestamp(txn: StatementTxn) -> datetime:
    """Statement date + time as Lagos local time. No time printed -> start of day."""
    t = time.fromisoformat(txn.time) if txn.time else time(0, 0)
    return datetime.combine(datetime.fromisoformat(txn.date).date(), t, tzinfo=local_tz())


def money(value: float | str | Decimal) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


async def insert_money_events(
    session: AsyncSession,
    shop_id: uuid.UUID,
    channel: str,
    events: list[NewMoneyEvent],
    source_ref: str,
) -> list[uuid.UUID]:
    """Insert, skipping rows already saved from an earlier upload. Returns the new rows' ids."""
    if not events:
        return []
    rows = [
        {
            "id": e.id,
            "shop_id": shop_id,
            "amount": e.amount,
            "direction": e.direction,
            "channel": channel,
            "counterparty": e.counterparty,
            "narration": e.narration,
            "class_": e.class_,
            "confidence": e.confidence,
            "source_ref": source_ref,
            "confirmed": False,
            "ts": e.ts,
        }
        for e in events
    ]
    stmt = (
        insert(MoneyEvent)
        .values(rows)
        .on_conflict_do_nothing(constraint="money_events_dedupe")
        .returning(MoneyEvent.id)
    )
    return list((await session.execute(stmt)).scalars())


# --- Reading the ledger -----------------------------------------------------------------

SNAPSHOT_GAP = timedelta(hours=3)  # counts closer together than this are one shelf count


@dataclass(frozen=True, slots=True)
class Snapshot:
    """One shelf count (possibly several photos): item id -> (quantity, confidence)."""

    end: datetime
    counts: dict[uuid.UUID, tuple[Decimal, float]]


async def snapshots(session: AsyncSession, shop_id: uuid.UUID) -> list[Snapshot]:
    rows = (
        await session.execute(
            select(StockEvent.item_id, StockEvent.quantity, StockEvent.confidence, StockEvent.ts)
            .where(StockEvent.shop_id == shop_id, StockEvent.type.in_(("opening", "count")))
            .order_by(StockEvent.ts)
        )
    ).all()
    groups: list[list[Any]] = []
    for row in rows:
        if groups and row.ts - groups[-1][-1].ts <= SNAPSHOT_GAP:
            groups[-1].append(row)
        else:
            groups.append([row])
    return [Snapshot(g[-1].ts, {r.item_id: (r.quantity, r.confidence) for r in g}) for g in groups]


async def period_input(
    session: AsyncSession, shop_id: uuid.UUID, before: Snapshot, after: Snapshot
) -> Period:
    start, end = before.end, after.end
    items = (await session.execute(select(Item).where(Item.shop_id == shop_id))).scalars().all()
    restock_rows = (
        await session.execute(
            select(StockEvent.item_id, StockEvent.quantity, StockEvent.confidence).where(
                StockEvent.shop_id == shop_id,
                StockEvent.type == "restock",
                StockEvent.confirmed.is_(True),
                StockEvent.ts > start,
                StockEvent.ts <= end,
            )
        )
    ).all()
    restocks: dict[uuid.UUID, Decimal] = defaultdict(Decimal)
    restock_conf: dict[uuid.UUID, float] = {}
    for r in restock_rows:
        restocks[r.item_id] += r.quantity
        restock_conf[r.item_id] = min(restock_conf.get(r.item_id, 1.0), r.confidence)

    periods = []
    for it in items:
        opening, closing = before.counts.get(it.id), after.counts.get(it.id)
        confs = [c[1] for c in (opening, closing) if c] + (
            [restock_conf[it.id]] if it.id in restock_conf else []
        )
        periods.append(
            ItemPeriod(
                str(it.id),
                it.name,
                it.category or "other",
                it.selling_price,
                opening[0] if opening else None,
                restocks.get(it.id, Decimal(0)),
                closing[0] if closing else None,
                min(confs, default=1.0),
            )
        )
    sales = (
        await session.execute(
            select(MoneyEvent.ts, MoneyEvent.amount).where(
                MoneyEvent.shop_id == shop_id,
                MoneyEvent.direction == "credit",
                MoneyEvent.class_ == "sale",
                MoneyEvent.ts > start,
                MoneyEvent.ts <= end,
            )
        )
    ).all()
    cash = (
        await session.execute(
            select(CashCount.date, CashCount.amount).where(
                CashCount.shop_id == shop_id,
                CashCount.date >= start.astimezone(local_tz()).date(),
                CashCount.date <= end.astimezone(local_tz()).date(),
            )
        )
    ).all()
    return Period(
        start,
        end,
        local_tz(),
        periods,
        [MoneyIn(s.ts, s.amount) for s in sales],
        [CashDay(c.date, c.amount) for c in cash],
    )


def _json(result: Result) -> dict[str, Any]:
    return {
        "by_category": {k: str(v) for k, v in result.by_category.items()},
        "by_day": {
            d.isoformat(): {"recorded": str(v), "cash_counted": d not in result.missing_cash_days}
            for d, v in result.by_day.items()
        },
        "by_item": [
            {
                "item_id": r.item_id,
                "name": r.name,
                "category": r.category,
                "units_sold": str(r.units_sold),
                "expected_value": str(r.expected_value),
                "confidence": r.confidence,
                "note": r.note,
            }
            for r in result.items
        ],
    }


async def save_reconciliation(
    session: AsyncSession, shop_id: uuid.UUID, before: Snapshot, after: Snapshot
) -> Reconciliation:
    """Reconcile two shelf counts and save it, replacing an older run of the same period
    (e.g. after a count correction)."""
    result = reconcile(await period_input(session, shop_id, before, after))
    existing = (
        await session.execute(
            select(Reconciliation).where(
                Reconciliation.shop_id == shop_id,
                Reconciliation.period_start == result.start,
                Reconciliation.period_end == result.end,
            )
        )
    ).scalar_one_or_none()
    row = existing or Reconciliation(
        shop_id=shop_id, period_start=result.start, period_end=result.end
    )
    data = _json(result)
    row.expected_sales, row.recorded_money = result.expected_sales, result.recorded_money
    row.leakage, row.band, row.status = result.leakage, result.band, result.status
    row.by_category, row.by_day, row.by_item = data["by_category"], data["by_day"], data["by_item"]
    if existing is None:
        session.add(row)
    await session.flush()
    return row


async def reconcile_latest(session: AsyncSession, shop_id: uuid.UUID) -> Reconciliation | None:
    """Reconcile the last two shelf counts. None if there's only one count so far."""
    snaps = await snapshots(session, shop_id)
    if len(snaps) < 2:
        return None
    return await save_reconciliation(session, shop_id, snaps[-2], snaps[-1])


async def current_stock(session: AsyncSession, shop_id: uuid.UUID) -> dict[uuid.UUID, Decimal]:
    """Last counted quantity per item plus confirmed restocks logged since that count."""
    last_count = (
        select(
            StockEvent.item_id,
            func.max(StockEvent.ts).label("ts"),
        )
        .where(StockEvent.shop_id == shop_id, StockEvent.type.in_(("opening", "count")))
        .group_by(StockEvent.item_id)
        .subquery()
    )
    counted = (
        await session.execute(
            select(StockEvent.item_id, StockEvent.quantity, StockEvent.ts).join(
                last_count,
                (StockEvent.item_id == last_count.c.item_id) & (StockEvent.ts == last_count.c.ts),
            )
        )
    ).all()
    stock = {r.item_id: r.quantity for r in counted}
    since = {r.item_id: r.ts for r in counted}
    restocks = (
        await session.execute(
            select(StockEvent.item_id, StockEvent.quantity, StockEvent.ts).where(
                StockEvent.shop_id == shop_id,
                StockEvent.type == "restock",
                StockEvent.confirmed.is_(True),
            )
        )
    ).all()
    for r in restocks:
        if r.item_id in since and r.ts > since[r.item_id]:
            stock[r.item_id] += r.quantity
    return stock


# --- Answers for "Ask StockBook" (each returns plain data with code-formatted figures) -----


async def item_names(session: AsyncSession, shop_id: uuid.UUID) -> dict[uuid.UUID, Item]:
    rows = (await session.execute(select(Item).where(Item.shop_id == shop_id))).scalars()
    return {i.id: i for i in rows}


async def recent_reconciliations(
    session: AsyncSession, shop_id: uuid.UUID, since: datetime
) -> list[Reconciliation]:
    return list(
        (
            await session.execute(
                select(Reconciliation)
                .where(Reconciliation.shop_id == shop_id, Reconciliation.period_end > since)
                .order_by(Reconciliation.period_end)
            )
        ).scalars()
    )


async def sales_by_channel(
    session: AsyncSession, shop_id: uuid.UUID, since: datetime
) -> tuple[dict[str, Decimal], Decimal, int]:
    """Sale credits and cash counts for the whole days after ``since`` (Lagos time), and how
    many finished days in that range have no cash count."""
    first_day = since.astimezone(local_tz()).date() + timedelta(days=1)
    day_start = datetime.combine(first_day, time(0, 0), tzinfo=local_tz())
    rows = (
        await session.execute(
            select(MoneyEvent.channel, func.sum(MoneyEvent.amount))
            .where(
                MoneyEvent.shop_id == shop_id,
                MoneyEvent.direction == "credit",
                MoneyEvent.class_ == "sale",
                MoneyEvent.ts >= day_start,
            )
            .group_by(MoneyEvent.channel)
        )
    ).all()
    cash_rows = (
        await session.execute(
            select(CashCount.date, CashCount.amount).where(
                CashCount.shop_id == shop_id, CashCount.date >= first_day
            )
        )
    ).all()
    # Today isn't over, so it only counts as missing from tomorrow on.
    yesterday = datetime.now(local_tz()).date() - timedelta(days=1)
    counted = {r.date for r in cash_rows}
    missing = sum(
        1
        for n in range((yesterday - first_day).days + 1)
        if first_day + timedelta(days=n) not in counted
    )
    return (
        {c or "bank": a for c, a in rows},
        sum((r.amount for r in cash_rows), Decimal(0)),
        missing,
    )
