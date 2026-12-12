"""The one open question StockBook is waiting on for each person."""

import uuid
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import PendingReply


async def get_pending(session: AsyncSession, staff_id: uuid.UUID | None) -> PendingReply | None:
    if staff_id is None:
        return None
    return (
        await session.execute(select(PendingReply).where(PendingReply.staff_id == staff_id))
    ).scalar_one_or_none()


async def set_pending(
    session: AsyncSession,
    shop_id: uuid.UUID,
    staff_id: uuid.UUID | None,
    kind: str,
    payload: dict[str, Any],
) -> None:
    """Record what we're waiting for. A new question replaces any older one."""
    if staff_id is None:
        return
    stmt = insert(PendingReply).values(
        id=uuid.uuid4(), shop_id=shop_id, staff_id=staff_id, kind=kind, payload=payload
    )
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=["staff_id"],
            set_={"kind": kind, "payload": payload, "created_at": stmt.excluded.created_at},
        )
    )


async def clear_pending(session: AsyncSession, staff_id: uuid.UUID | None) -> None:
    if staff_id is not None:
        await session.execute(delete(PendingReply).where(PendingReply.staff_id == staff_id))
