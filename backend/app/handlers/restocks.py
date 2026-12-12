"""Restocks from voice notes, text or receipt photos.

The model only turns words into lines. Matching, unit conversion and costs are done here.
Rows are saved unconfirmed and only count in reconciliation after the owner replies 1.
"""

import re
import uuid
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.fmt import naira, qty
from app.item_match import ItemRef, canonical_unit, match_item, to_base_units
from app.llm.client import LLMClient
from app.llm.prompts import RESTOCK_PARSE
from app.models import Item, StockEvent
from app.pending import clear_pending, set_pending
from app.schemas import RestockLine, RestockLines

CONFIRM_WORDS = {"1", "yes", "y", "ok", "okay", "confirm", "correct", "na im", "sure", "yes o"}
FIX_WORDS = {"2", "no", "fix", "wrong", "change", "edit"}
SKIP_WORDS = {"skip", "no", "leave it", "remove"}

HOW_TO = "Try: 20 carton Indomie, 10 crate Coke"


@dataclass(frozen=True, slots=True)
class Planned:
    line: RestockLine
    item: ItemRef | None
    base_qty: Decimal | None  # None: the unit can't be converted for this item
    unit_cost: Decimal | None
    score: int


def plan_lines(lines: list[RestockLine], items: list[ItemRef]) -> list[Planned]:
    """Match each line to an item and convert to base units. Pure, no I/O."""
    planned = []
    for line in lines:
        item, score = match_item(line.item_name, items)
        quantity = Decimal(str(line.quantity))
        base = to_base_units(quantity, line.unit, item) if item else None
        unit_cost = None
        if base and line.total_cost:
            unit_cost = (Decimal(str(line.total_cost)) / base).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        planned.append(Planned(line, item, base, unit_cost, score))
    return planned


async def load_items(session: AsyncSession, shop_id: uuid.UUID) -> list[ItemRef]:
    rows = (await session.execute(select(Item).where(Item.shop_id == shop_id))).scalars()
    return [
        ItemRef(r.id, r.name, r.unit or "unit", r.units_per_pack or 1, tuple(r.aliases or ()))
        for r in rows
    ]


async def parse_restock_text(llm: LLMClient, text: str) -> list[RestockLine]:
    return (await llm.extract(RestockLines, RESTOCK_PARSE, text, role="fast")).lines


async def start_restock(
    session: AsyncSession,
    shop_id: uuid.UUID,
    staff_id: uuid.UUID | None,
    lines: list[RestockLine],
    *,
    source: str,
    source_ref: str,
    confidence: float = 1.0,
) -> str:
    """Save matched lines unconfirmed, then ask about new items or for confirmation."""
    items = await load_items(session, shop_id)
    planned = plan_lines(lines, items)
    event_ids: list[str] = []
    unclear: list[str] = []
    new_items: list[dict[str, Any]] = []
    for p in planned:
        if p.item is None:
            new_items.append(p.line.model_dump())
        elif p.base_qty is None:
            unclear.append(f"{qty(p.line.quantity)} {p.line.unit} {p.item.name}")
        else:
            event = StockEvent(
                shop_id=shop_id,
                item_id=p.item.id,
                type="restock",
                quantity=p.base_qty,
                source=source,
                confidence=round(min(confidence, p.score / 100), 2),
                source_ref=source_ref,
                confirmed=False,
                unit_cost=p.unit_cost,
            )
            session.add(event)
            await session.flush()
            event_ids.append(str(event.id))

    notes = []
    if unclear:
        notes.append(
            f"I couldn't tell how many pieces are in: {', '.join(unclear)}. "
            "Send those again with the unit you buy them in."
        )
    if not event_ids and not new_items:
        await session.commit()
        return " ".join(notes) or f"I couldn't find any items in that. {HOW_TO}."

    payload = {
        "event_ids": event_ids,
        "new_items": new_items,
        "source": source,
        "source_ref": source_ref,
        "notes": notes,
    }
    reply = await _next_step(session, shop_id, staff_id, payload)
    await session.commit()
    return reply


async def _next_step(
    session: AsyncSession, shop_id: uuid.UUID, staff_id: uuid.UUID | None, payload: dict[str, Any]
) -> str:
    """Ask about the next new item, or show the summary and ask for confirmation."""
    notes = " ".join(payload.get("notes", []))
    if payload["new_items"]:
        await set_pending(session, shop_id, staff_id, "new_item", payload)
        line = RestockLine.model_validate(payload["new_items"][0])
        ask = new_item_question(line)
        return f"{notes}\n\n{ask}".strip()
    if not payload["event_ids"]:
        await clear_pending(session, staff_id)
        return (notes or "Nothing left to log from that restock.").strip()
    await set_pending(session, shop_id, staff_id, "restock_confirm", payload)
    summary = await summarise(session, payload["event_ids"])
    return f"I logged: {summary}.\nReply 1 to confirm, 2 to fix. {notes}".strip()


def new_item_question(line: RestockLine) -> str:
    unit = canonical_unit(line.unit)
    pack = (
        f" It came by {unit}, so also say how many pieces are in one {unit}, e.g. 1500 x 12."
        if unit not in ("unit", "dozen")
        else ""
    )
    return (
        f'New item? "{line.item_name}" is not on your list. '
        f"What's the selling price for one piece? e.g. 1500.{pack} Reply skip to leave it out."
    )


async def summarise(session: AsyncSession, event_ids: list[str]) -> str:
    rows = (
        await session.execute(
            select(StockEvent, Item.name, Item.unit, Item.units_per_pack)
            .join(Item, Item.id == StockEvent.item_id)
            .where(StockEvent.id.in_([uuid.UUID(e) for e in event_ids]))
        )
    ).all()
    parts = []
    for ev, name, unit, per_pack in rows:
        per_pack = per_pack or 1
        if unit and unit != "unit" and per_pack > 1 and ev.quantity % per_pack == 0:
            parts.append(f"{qty(ev.quantity / per_pack)} {unit} {name} ({qty(ev.quantity)} pcs)")
        else:
            parts.append(f"{qty(ev.quantity)} {name}")
        if ev.unit_cost:
            parts[-1] += f" at {naira(ev.unit_cost)} each"
    return ", ".join(parts)


_PRICE_RE = re.compile(
    r"^\s*(?:₦|n)?\s*(?P<price>\d[\d,]*(?:\.\d{1,2})?)\s*(?P<k>k)?"
    r"(?:\s*(?:x|\*|per|,|/|and)\s*(?P<pack>\d{1,4})(?:\s*(?:pcs|pieces|per\s+\w+|in\s+\w+))?)?\s*$",
    re.IGNORECASE,
)


def parse_price_reply(text: str) -> tuple[Decimal, int | None] | None:
    """'1500' -> (1500, None); '1.5k x 12' -> (1500, 12)."""
    m = _PRICE_RE.match(text or "")
    if not m:
        return None
    price = Decimal(m["price"].replace(",", ""))
    if m["k"]:
        price *= 1000
    if price <= 0:
        return None
    pack = int(m["pack"]) if m["pack"] else None
    return price, (pack if pack and pack > 0 else None)


async def answer_new_item(
    session: AsyncSession,
    shop_id: uuid.UUID,
    staff_id: uuid.UUID | None,
    payload: dict[str, Any],
    text: str,
) -> str | None:
    """Handle the reply to "New item? What's the selling price?". None = not an answer."""
    line = RestockLine.model_validate(payload["new_items"][0])
    answer = text.strip().lower()
    if answer in SKIP_WORDS:
        payload["new_items"] = payload["new_items"][1:]
        reply = await _next_step(session, shop_id, staff_id, payload)
        await session.commit()
        return reply
    parsed = parse_price_reply(text)
    if parsed is None:
        return None
    price, pack = parsed
    unit = canonical_unit(line.unit)
    if unit not in ("unit", "dozen") and pack is None:
        example = f"{price.normalize():f}"  # no thousands comma: the reply must parse
        return f"How many pieces are in one {unit} of {line.item_name}? e.g. {example} x 12"

    item = Item(
        shop_id=shop_id,
        name=line.item_name.strip().title(),
        unit=unit if pack else "unit",
        units_per_pack=pack or 1,
        selling_price=price,
        aliases=[line.item_name.strip().lower()],
    )
    session.add(item)
    await session.flush()
    ref = ItemRef(item.id, item.name, item.unit, item.units_per_pack, tuple(item.aliases))
    base = to_base_units(Decimal(str(line.quantity)), line.unit, ref) or Decimal(str(line.quantity))
    unit_cost = (
        (Decimal(str(line.total_cost)) / base).quantize(Decimal("0.01"))
        if line.total_cost
        else None
    )
    event = StockEvent(
        shop_id=shop_id,
        item_id=item.id,
        type="restock",
        quantity=base,
        source=payload["source"],
        confidence=1.0,
        source_ref=payload["source_ref"],
        confirmed=False,
        unit_cost=unit_cost,
    )
    session.add(event)
    await session.flush()
    payload["event_ids"].append(str(event.id))
    payload["new_items"] = payload["new_items"][1:]
    added = f"Added {item.name} at {naira(price)} each."
    reply = await _next_step(session, shop_id, staff_id, payload)
    await session.commit()
    return f"{added}\n{reply}"


async def answer_confirm(
    session: AsyncSession, staff_id: uuid.UUID | None, payload: dict[str, Any], text: str
) -> str | None:
    """Handle "Reply 1 to confirm, 2 to fix". None = not an answer to this question."""
    answer = text.strip().lower().rstrip(".!")
    ids = [uuid.UUID(e) for e in payload["event_ids"]]
    if answer in CONFIRM_WORDS:
        await session.execute(
            update(StockEvent).where(StockEvent.id.in_(ids)).values(confirmed=True)
        )
        await clear_pending(session, staff_id)
        await session.commit()
        n = len(ids)
        return f"Done. {n} restock line{'s' if n != 1 else ''} confirmed and added to your stock."
    if answer in FIX_WORDS:
        await session.execute(
            delete(StockEvent).where(StockEvent.id.in_(ids), StockEvent.confirmed.is_(False))
        )
        await clear_pending(session, staff_id)
        await session.commit()
        return (
            f"No problem, I removed it. Send the correct restock as text or a voice note. {HOW_TO}."
        )
    return None
