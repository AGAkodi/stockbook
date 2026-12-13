"""Write and read ledger events. The only module that turns ledger rows into numbers."""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, time
from decimal import Decimal

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.fmt import local_tz
from app.models import MoneyEvent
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
