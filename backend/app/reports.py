"""Turn reconciliation results into owner messages. Every figure comes from code.

The model may only reword. Its text is used only if it contains the exact leakage figure,
no naira amount outside the payload, and no staff name; otherwise the template is sent.
"""

import json
import logging
import re
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.fmt import day_label, local_tz, naira, qty
from app.llm.client import LLMClient, LLMError
from app.llm.prompts import ALERT_WORDING
from app.models import Item, Reconciliation

logger = logging.getLogger("stockbook.reports")

ALERT_STATUSES = ("gap", "check_data")
LOW_STOCK_DAYS = 3
_NAIRA_RE = re.compile(r"₦\s?[\d,]+(?:\.\d{2})?")
# Words that point at a person or a crime. Gaps are described, never blamed.
_ACCUSING = re.compile(
    r"\b(st[eo]al\w*|stolen|thie[fv]\w*|theft|took|pocket\w*|suspect\w*|culprit|fraud\w*|"
    r"dishonest\w*|someone|somebody|staff|employee|worker|cashier|attendant|blame\w*)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class AlertPayload:
    status: str
    window: str
    leakage: str
    give_or_take: str | None
    expected_sales: str
    recorded_money: str
    top_categories: list[str]
    missing_cash_days: list[str]
    language: str = "english"


def window_label(start: datetime, end: datetime) -> str:
    s, e = start.astimezone(local_tz()), end.astimezone(local_tz())

    def hm(d: datetime) -> str:
        h = d.hour % 12 or 12
        return f"{h}{'' if d.minute == 0 else f':{d.minute:02d}'}{'am' if d.hour < 12 else 'pm'}"

    if s.date() == e.date():
        return f"{day_label(s.date())}, {hm(s)} to {hm(e)}"
    return f"{day_label(s.date())} {hm(s)} to {day_label(e.date())} {hm(e)}"


def build_payload(rec: Reconciliation) -> AlertPayload:
    leakage = rec.leakage or Decimal(0)
    cats = sorted(
        ((k, Decimal(v)) for k, v in (rec.by_category or {}).items() if Decimal(v) > 0),
        key=lambda kv: -kv[1],
    )
    return AlertPayload(
        status=rec.status or "within_band",
        window=window_label(rec.period_start, rec.period_end),
        leakage=naira(abs(leakage)),
        give_or_take=naira(rec.band) if rec.band else None,
        expected_sales=naira(rec.expected_sales or 0),
        recorded_money=naira(rec.recorded_money or 0),
        top_categories=[k for k, _ in cats[:2]],
        missing_cash_days=missing_cash_days(rec),
    )


def missing_cash_days(rec: Reconciliation) -> list[str]:
    return [
        day_label(datetime.fromisoformat(d).date())
        for d, v in sorted((rec.by_day or {}).items())
        if not v.get("cash_counted", True)
    ]


def template_text(p: AlertPayload) -> str:
    plus = f" (give or take {p.give_or_take})" if p.give_or_take else ""
    if p.status == "check_data":
        text = (
            f"StockBook check, {p.window}: the numbers don't add up. There's about {p.leakage} "
            f"more stock on the shelf than your records explain{plus}. A restock may not have "
            "been logged, or a count may be off. Please check."
        )
    else:
        cats = " and ".join(p.top_categories)
        where = f" Most of the stock that moved was {cats}." if cats else ""
        text = (
            f"StockBook check, {p.window}: about {p.leakage} of stock left the shelves with no "
            f"matching payment or cash{plus}.{where} Worth a look."
        )
    if p.missing_cash_days:
        text += f" No cash count for {', '.join(p.missing_cash_days)}, so this is less certain."
    return text


def valid_wording(text: str, p: AlertPayload, forbidden_names: list[str]) -> bool:
    if not text or len(text) > 700 or p.leakage not in text:
        return False
    allowed = {x for x in (p.leakage, p.give_or_take, p.expected_sales, p.recorded_money) if x}
    if any(m.replace(" ", "") not in allowed for m in _NAIRA_RE.findall(text)):
        return False
    if _ACCUSING.search(text):
        return False
    lowered = text.lower()
    for name in forbidden_names:
        for part in re.split(r"\s+", name.lower()):
            if len(part) >= 3 and re.search(rf"\b{re.escape(part)}\b", lowered):
                return False
    return True


async def alert_text(llm: LLMClient, p: AlertPayload, forbidden_names: list[str]) -> str:
    try:
        text = await llm.write(ALERT_WORDING, json.dumps(asdict(p)), role="fast")
    except LLMError:
        logger.warning("Alert wording failed; using template")
        return template_text(p)
    if valid_wording(text, p, forbidden_names):
        return text
    logger.warning("Alert wording failed validation; using template")
    return template_text(p)


async def weekly_report(
    session: AsyncSession, shop_id: uuid.UUID, now: datetime, stock: dict[uuid.UUID, Decimal]
) -> str:
    """Leakage this week, items likely to run out, top 3 sellers. Template only: all numbers."""
    week_ago = now - timedelta(days=7)
    recs = (
        (
            await session.execute(
                select(Reconciliation).where(
                    Reconciliation.shop_id == shop_id, Reconciliation.period_end > week_ago
                )
            )
        )
        .scalars()
        .all()
    )
    leakage = sum((r.leakage or 0 for r in recs if (r.leakage or 0) > 0), Decimal(0))
    band = sum((r.band or 0 for r in recs), Decimal(0))
    sold = units_sold_by_item(recs)
    days = max(Decimal((now - min((r.period_start for r in recs), default=now)).days), 1)
    items = {
        i.id: i
        for i in (await session.execute(select(Item).where(Item.shop_id == shop_id))).scalars()
    }

    lines = [
        f"Your week ({day_label(week_ago.astimezone(local_tz()).date())} to "
        f"{day_label(now.astimezone(local_tz()).date())}):"
    ]
    if recs:
        lines.append(f"Gap: {naira(leakage)} with no matching money (give or take {naira(band)}).")
    else:
        lines.append("No full stock check yet this week. Send shelf photos to start one.")
    low = low_stock(stock, sold, days)
    if low:
        lines.append(
            "Running low: "
            + ", ".join(f"{items[i].name} ({qty(q)} left)" for i, q, _ in low if i in items)
        )
    top = sorted(sold.items(), key=lambda kv: -kv[1][1])[:3]
    if top:
        lines.append(
            "Top sellers: "
            + ", ".join(
                f"{items[uuid.UUID(i)].name} {naira(v)}"
                for i, (_, v) in top
                if uuid.UUID(i) in items
            )
        )
    return "\n".join(lines)


def units_sold_by_item(recs: list[Reconciliation]) -> dict[str, tuple[Decimal, Decimal]]:
    """item id -> (units sold, value) summed over reconciliations. Ignores negative rows."""
    out: dict[str, tuple[Decimal, Decimal]] = {}
    for r in recs:
        for row in r.by_item or []:
            units, value = Decimal(row["units_sold"]), Decimal(row["expected_value"])
            if units <= 0:
                continue
            u, v = out.get(row["item_id"], (Decimal(0), Decimal(0)))
            out[row["item_id"]] = (u + units, v + value)
    return out


def low_stock(
    stock: dict[uuid.UUID, Decimal],
    sold: dict[str, tuple[Decimal, Decimal]],
    days: Decimal,
    threshold_days: int = LOW_STOCK_DAYS,
) -> list[tuple[uuid.UUID, Decimal, Decimal]]:
    """(item id, stock, days left) for items that will run out within threshold_days."""
    out = []
    for item_id, on_hand in stock.items():
        units = sold.get(str(item_id), (Decimal(0), Decimal(0)))[0]
        if units <= 0:
            continue
        days_left = on_hand / (units / days)
        if days_left <= threshold_days:
            out.append((item_id, on_hand, days_left.quantize(Decimal("0.1"))))
    return sorted(out, key=lambda x: x[2])


async def send_due_alerts(
    session: AsyncSession,
    llm: LLMClient,
    shop_id: uuid.UUID,
    channel_name: str,
    send_to: Callable[[str, str], Awaitable[None]],
    *,
    older_than: timedelta = timedelta(0),
) -> int:
    """Alert the owner about saved gaps or data problems not yet alerted. Returns count sent."""
    from app.identity import owner_addresses, staff_names

    cutoff = datetime.now(local_tz()) - older_than
    recs = (
        (
            await session.execute(
                select(Reconciliation)
                .where(
                    Reconciliation.shop_id == shop_id,
                    Reconciliation.alerted_at.is_(None),
                    Reconciliation.status.in_(ALERT_STATUSES),
                    Reconciliation.created_at <= cutoff,
                )
                .order_by(Reconciliation.period_end)
            )
        )
        .scalars()
        .all()
    )
    if not recs:
        return 0
    owners = await owner_addresses(session, shop_id, channel_name)
    if not owners:
        logger.info("Shop %s has no reachable owner for alerts", shop_id)
        return 0
    names = await staff_names(session, shop_id)
    for rec in recs:
        text = await alert_text(llm, build_payload(rec), names)
        for address in owners:
            await send_to(address, text)
        rec.alerted_at = datetime.now(local_tz())
        await session.commit()
    return len(recs)
