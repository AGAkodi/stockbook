"""Shelf photos -> counts per item, which staff can correct by text ("Coke 18")."""

import io
import re
import uuid
from decimal import Decimal
from typing import Any

from PIL import Image, ImageOps
from sqlalchemy import exists, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.fmt import qty
from app.item_match import ItemRef, match_item
from app.ledger import reconcile_latest
from app.llm.client import LLMClient
from app.llm.prompts import PHOTO_READ
from app.models import StockEvent
from app.pending import clear_pending, set_pending
from app.schemas import PhotoReading, ShelfCount

DONE_WORDS = {"ok", "okay", "1", "yes", "correct", "done", "fine", "na im"}
LOW_CONFIDENCE = 0.7

_CORRECTION_RE = re.compile(r"^\s*(?P<name>[A-Za-z][\w .'&-]*?)\s*[:=-]?\s*(?P<n>\d{1,5})\s*$")


MAX_SIDE = 1024  # keeps one photo well inside Groq's per-minute token limit


def shrink_image(data: bytes, max_side: int = MAX_SIDE) -> tuple[bytes, str]:
    """Downscale to max_side, fix phone rotation, re-encode as JPEG."""
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=85)
    return buf.getvalue(), "image/jpeg"


async def read_photo(llm: LLMClient, image: bytes, mime: str, items: list[ItemRef]) -> PhotoReading:
    image, mime = shrink_image(image)
    names = "\n".join(f"- {i.name}" for i in items)
    user = f"The shop's item list:\n{names}\n\nRead this photo."
    return await llm.extract(PhotoReading, PHOTO_READ, user, role="vision", images=[(image, mime)])


def match_counts(
    counts: list[ShelfCount], items: list[ItemRef]
) -> tuple[dict[Any, tuple[ItemRef, int, float]], list[str]]:
    """Map counts to items (summing duplicates). Returns matched and unmatched names. Pure."""
    matched: dict[Any, tuple[ItemRef, int, float]] = {}
    unmatched: list[str] = []
    for c in counts:
        item, score = match_item(c.item_name, items)
        if item is None:
            unmatched.append(c.item_name)
            continue
        conf = min(c.confidence, score / 100)
        if item.id in matched:
            _, n, prev = matched[item.id]
            matched[item.id] = (item, n + c.count, min(prev, conf))
        else:
            matched[item.id] = (item, c.count, conf)
    return matched, unmatched


async def save_shelf_counts(
    session: AsyncSession,
    shop_id: uuid.UUID,
    staff_id: uuid.UUID | None,
    counts: list[ShelfCount],
    items: list[ItemRef],
    source_ref: str,
) -> str:
    matched, unmatched = match_counts(counts, items)
    if not matched:
        return (
            "I couldn't count any of your items in that photo. Try a closer, brighter photo "
            "of one shelf at a time."
        )
    # The first count for a shop is its opening stock; later ones are counts.
    has_baseline = (
        await session.execute(
            select(
                exists().where(
                    StockEvent.shop_id == shop_id, StockEvent.type.in_(("opening", "count"))
                )
            )
        )
    ).scalar()
    kind = "count" if has_baseline else "opening"
    event_ids: dict[str, str] = {}
    lines = []
    for item, n, conf in sorted(matched.values(), key=lambda m: m[0].name):
        event = StockEvent(
            shop_id=shop_id,
            item_id=item.id,
            type=kind,
            quantity=Decimal(n),
            source="photo",
            confidence=round(conf, 2),
            source_ref=source_ref,
            confirmed=True,
        )
        session.add(event)
        await session.flush()
        event_ids[str(item.id)] = str(event.id)
        lines.append(f"{item.name}: {n}" + (" (not sure)" if conf < LOW_CONFIDENCE else ""))
    await set_pending(session, shop_id, staff_id, "shelf_review", {"event_ids": event_ids})
    await reconcile_latest(session, shop_id)  # saved now; the owner is alerted once it's checked
    await session.commit()

    title = "Opening stock" if kind == "opening" else "Shelf count"
    reply = f"{title} from your photo:\n" + "\n".join(lines)
    if unmatched:
        reply += f"\nNot on your list: {', '.join(unmatched)}"
    return reply + "\n\nWrong number? Reply like: Coke 18. Reply ok if all correct."


def parse_corrections(text: str) -> list[tuple[str, int]] | None:
    """'Coke 18, Fanta 6' or one per line -> [(name, n)]. None if any part doesn't parse."""
    parts = [p for p in re.split(r"[,\n;]+", text or "") if p.strip()]
    out = []
    for part in parts:
        m = _CORRECTION_RE.match(part)
        if not m:
            return None
        out.append((m["name"].strip(), int(m["n"])))
    return out or None


async def answer_shelf_review(
    session: AsyncSession,
    shop_id: uuid.UUID,
    staff_id: uuid.UUID | None,
    payload: dict[str, Any],
    text: str,
    items: list[ItemRef],
) -> str | None:
    """Handle corrections to the last shelf count. None = not an answer to it."""
    if text.strip().lower().rstrip(".!") in DONE_WORDS:
        await clear_pending(session, staff_id)
        await session.commit()
        return "Thanks, counts saved."
    corrections = parse_corrections(text)
    if corrections is None:
        return None
    by_item: dict[str, str] = payload["event_ids"]
    fixed, unknown = [], []
    for name, n in corrections:
        item, _ = match_item(name, items)
        event_id = by_item.get(str(item.id)) if item else None
        if item is None or event_id is None:
            unknown.append(name)
            continue
        await session.execute(
            update(StockEvent)
            .where(StockEvent.id == uuid.UUID(event_id))
            .values(quantity=Decimal(n), confidence=1.0, source="manual")
        )
        fixed.append(f"{item.name}: {qty(n)}")
    if fixed:
        await reconcile_latest(session, shop_id)
    await session.commit()
    reply = f"Updated {', '.join(fixed)}." if fixed else ""
    if unknown:
        reply += f" I didn't count {', '.join(unknown)} in that photo, so I left it."
    return (reply + " Reply ok when all correct.").strip()
