"""Daily cash count from staff: "45000", "cash 45k", "₦45,000", "cash na 45,500"."""

import re
import uuid
from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.fmt import day_label, naira
from app.models import CashCount

# Optional "cash" word (with Pidgin filler), then one amount, nothing else.
_CASH_RE = re.compile(
    r"""^\s*
    (?:(?:today'?s?\s+)?cash(?:\s+(?:count|for\s+today|today))?\s*(?:na|is|=|:|-)?\s*)?
    (?:₦|n|ngn)?\s*
    (?P<num>\d{1,3}(?:,\d{3})+|\d+)(?:\.(?P<dec>\d{1,2}))?
    \s*(?P<k>k|thousand)?
    \s*(?:naira)?\s*\.?\s*$""",
    re.IGNORECASE | re.VERBOSE,
)

MIN_DAILY_CASH = Decimal("100")  # so a bare "1" or "2" (menu replies) is never cash
MAX_DAILY_CASH = Decimal("50000000")  # ₦50m: anything bigger is a typo, not a shop's day


def parse_cash(text: str | None) -> Decimal | None:
    """The naira amount if the whole message is a cash count, else None."""
    m = _CASH_RE.match(text or "")
    if not m:
        return None
    try:
        amount = Decimal(m["num"].replace(",", "") + (f".{m['dec']}" if m["dec"] else ""))
    except InvalidOperation:
        return None
    if m["k"]:
        amount *= 1000
    if not MIN_DAILY_CASH <= amount <= MAX_DAILY_CASH:
        return None
    return amount


async def record_cash(
    session: AsyncSession,
    shop_id: uuid.UUID,
    staff_id: uuid.UUID | None,
    day: date,
    amount: Decimal,
    source_ref: str,
) -> str:
    """Save today's cash count. A second count the same day replaces the first."""
    stmt = insert(CashCount).values(
        id=uuid.uuid4(),
        shop_id=shop_id,
        date=day,
        amount=amount,
        reported_by=staff_id,
        source_ref=source_ref,
    )
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=["shop_id", "date"],
            set_={
                "amount": stmt.excluded.amount,
                "reported_by": stmt.excluded.reported_by,
                "source_ref": stmt.excluded.source_ref,
            },
        )
    )
    await session.commit()
    return f"Cash for {day_label(day)}: {naira(amount)} logged. Thank you!"
