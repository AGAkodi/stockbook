"""Tools for "Ask StockBook". Each calls ledger.py; every figure is formatted here, in code.

Each tool returns {"summary": plain sentence, ...data}. If the model's final answer fails
validation, the summaries themselves are sent.
"""

import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app import ledger, reports
from app.fmt import day_label, local_tz, naira, qty

TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "stock_status",
            "description": "Estimated stock of every item now (last count + confirmed restocks).",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "low_stock",
            "description": "Items likely to run out soon, based on recent sales speed.",
            "parameters": {
                "type": "object",
                "properties": {"threshold_days": {"type": "integer", "minimum": 1, "maximum": 14}},
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "top_sellers",
            "description": "Best-selling items by units and by value over the last N days.",
            "parameters": {
                "type": "object",
                "properties": {"days": {"type": "integer", "minimum": 1, "maximum": 31}},
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "leakage",
            "description": "Money gap (stock sold vs money received) over the last N days.",
            "parameters": {
                "type": "object",
                "properties": {"days": {"type": "integer", "minimum": 1, "maximum": 31}},
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "sales_total",
            "description": "Money in from sales over the last N days, by channel, plus cash.",
            "parameters": {
                "type": "object",
                "properties": {"days": {"type": "integer", "minimum": 1, "maximum": 31}},
                "additionalProperties": False,
            },
        },
    },
]


def _since(days: int) -> datetime:
    return datetime.now(local_tz()) - timedelta(days=days)


async def stock_status(session: AsyncSession, shop_id: uuid.UUID) -> dict[str, Any]:
    items = await ledger.item_names(session, shop_id)
    stock = await ledger.current_stock(session, shop_id)
    rows = [
        {"item": items[i].name, "stock": qty(q)}
        for i, q in sorted(stock.items(), key=lambda kv: items[kv[0]].name)
        if i in items
    ]
    if not rows:
        return {"summary": "No shelf count yet, so I can't tell stock levels. Send a shelf photo."}
    return {
        "summary": "Stock now: " + ", ".join(f"{r['item']} {r['stock']}" for r in rows) + ".",
        "items": rows,
    }


async def low_stock(
    session: AsyncSession, shop_id: uuid.UUID, threshold_days: int = 3
) -> dict[str, Any]:
    items = await ledger.item_names(session, shop_id)
    recs = await ledger.recent_reconciliations(session, shop_id, _since(14))
    if not recs:
        return {"summary": "I need two shelf counts before I can tell what is running low."}
    sold = reports.units_sold_by_item(recs)
    days = max(Decimal((datetime.now(local_tz()) - recs[0].period_start).days), 1)
    low = reports.low_stock(
        await ledger.current_stock(session, shop_id), sold, days, threshold_days
    )
    if not low:
        return {"summary": f"Nothing looks likely to finish in the next {threshold_days} days."}
    rows = [{"item": items[i].name, "left": qty(q), "days_left": qty(d)} for i, q, d in low]
    return {
        "summary": "Running low: "
        + ", ".join(f"{r['item']} ({r['left']} left, about {r['days_left']} days)" for r in rows)
        + ".",
        "items": rows,
    }


async def top_sellers(session: AsyncSession, shop_id: uuid.UUID, days: int = 7) -> dict[str, Any]:
    items = await ledger.item_names(session, shop_id)
    sold = reports.units_sold_by_item(
        await ledger.recent_reconciliations(session, shop_id, _since(days))
    )
    if not sold:
        return {"summary": f"No completed stock check in the last {days} days yet."}
    by_value = sorted(sold.items(), key=lambda kv: -kv[1][1])[:3]
    rows = [
        {"item": items[uuid.UUID(i)].name, "units": qty(u), "value": naira(v)}
        for i, (u, v) in by_value
        if uuid.UUID(i) in items
    ]
    return {
        "summary": f"Top sellers, last {days} days: "
        + ", ".join(f"{r['item']} {r['units']} sold ({r['value']})" for r in rows)
        + ".",
        "items": rows,
    }


async def leakage(session: AsyncSession, shop_id: uuid.UUID, days: int = 7) -> dict[str, Any]:
    recs = await ledger.recent_reconciliations(session, shop_id, _since(days))
    if not recs:
        return {"summary": f"No completed stock check in the last {days} days yet."}
    gap = sum((r.leakage or 0 for r in recs if (r.leakage or 0) > 0), Decimal(0))
    band = sum((r.band or 0 for r in recs), Decimal(0))
    checks = sum(1 for r in recs if r.status == "check_data")
    latest = recs[-1]
    summary = (
        f"Last {days} days: {naira(gap)} of stock left with no matching money "
        f"(give or take {naira(band)}), over {len(recs)} stock check"
        f"{'s' if len(recs) != 1 else ''}."
    )
    if checks:
        summary += f" {checks} check{'s' if checks != 1 else ''} had numbers that need checking."
    return {
        "summary": summary,
        "gap": naira(gap),
        "give_or_take": naira(band),
        "latest_window": reports.window_label(latest.period_start, latest.period_end),
        "latest_gap": naira(max(latest.leakage or 0, Decimal(0))),
    }


async def sales_total(session: AsyncSession, shop_id: uuid.UUID, days: int = 7) -> dict[str, Any]:
    since = _since(days)
    by_channel, cash, missing = await ledger.sales_by_channel(session, shop_id, since)
    total = sum(by_channel.values(), Decimal(0)) + cash
    parts = [
        f"{c.capitalize() if c != 'opay' else 'OPay'} {naira(a)}" for c, a in by_channel.items()
    ]
    parts.append(f"cash {naira(cash)}")
    first_day = since.astimezone(local_tz()).date() + timedelta(days=1)
    summary = f"Money in from {day_label(first_day)}: {naira(total)} ({', '.join(parts)})."
    if missing > 0:
        summary += f" {missing} day{'s' if missing != 1 else ''} had no cash count."
    return {
        "summary": summary,
        "total": naira(total),
        "cash": naira(cash),
        "by_channel": {c: naira(a) for c, a in by_channel.items()},
    }


async def run_tool(
    name: str, args: dict[str, Any], session: AsyncSession, shop_id: uuid.UUID
) -> dict[str, Any]:
    funcs = {
        "stock_status": stock_status,
        "low_stock": low_stock,
        "top_sellers": top_sellers,
        "leakage": leakage,
        "sales_total": sales_total,
    }
    if name not in funcs:
        return {"summary": "That tool doesn't exist."}
    allowed = {"threshold_days", "days"}
    clean = {k: max(1, min(int(v), 31)) for k, v in args.items() if k in allowed}
    return await funcs[name](session, shop_id, **clean)
