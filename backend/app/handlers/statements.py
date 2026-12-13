"""Statement uploads: read -> check totals -> classify -> save (deduped) -> summary."""

import re
import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.fmt import day_label, local_tz, naira
from app.ledger import NewMoneyEvent, insert_money_events, money, txn_timestamp
from app.llm.client import LLMClient
from app.models import MoneyEvent
from app.parsing.classify import classify, needs_check
from app.parsing.statement_llm import UnreadableStatement, read_with_llm
from app.parsing.statement_rules import parse_known_layout
from app.parsing.totals_check import Printed, check_totals
from app.pending import clear_pending, set_pending
from app.schemas import StatementPage

SHOW_UNCERTAIN = 8
LABELS = ("sale", "personal", "supplier", "loan", "refund", "expense", "withdrawal")
PROVIDER_NAMES = {"moniepoint": "Moniepoint", "opay": "OPay", "palmpay": "Palmpay", "bank": "bank"}
CLEARER_FILE = (
    "Please send a clearer copy: the PDF or Excel export from your app or bank works best."
)


def _dec(v: float | None) -> Decimal | None:
    return None if v is None else money(v)


async def read_statement(llm: LLMClient, data: bytes, mime: str, filename: str) -> StatementPage:
    return parse_known_layout(data, mime, filename) or await read_with_llm(
        llm, data, mime, filename
    )


async def handle_statement(
    session: AsyncSession,
    llm: LLMClient,
    shop_id: uuid.UUID,
    staff_id: uuid.UUID | None,
    data: bytes,
    mime: str,
    filename: str,
    source_ref: str,
) -> str:
    try:
        page = await read_statement(llm, data, mime, filename)
    except UnreadableStatement:
        return "I couldn't read any text in that file (it may be a scanned copy). " + CLEARER_FILE
    txns = page.transactions
    if not txns:
        return "I couldn't find any transactions in that file. " + CLEARER_FILE

    credits = sum((money(t.amount) for t in txns if t.direction == "credit"), Decimal(0))
    debits = sum((money(t.amount) for t in txns if t.direction == "debit"), Decimal(0))
    printed = Printed(
        _dec(page.total_credits),
        _dec(page.total_debits),
        _dec(page.opening_balance),
        _dec(page.closing_balance),
    )
    check = check_totals(credits, debits, printed)
    if not check.ok:
        # Don't save figures that don't add up (CLAUDE.md: 0.5% rule).
        return (
            "The transactions I read don't add up to the totals on your statement, "
            f"so I haven't saved anything. {CLEARER_FILE}"
        )

    labels = await classify(llm, txns)
    events = [
        NewMoneyEvent(
            amount=money(t.amount),
            direction=t.direction,
            ts=txn_timestamp(t),
            counterparty=t.counterparty,
            narration=t.narration,
            class_=lab.label,
            confidence=round(lab.confidence, 2),
        )
        for t, lab in zip(txns, labels, strict=True)
    ]
    channel = page.provider if page.provider != "unknown" else "bank"
    new_ids = set(await insert_money_events(session, shop_id, channel, events, source_ref))
    uncertain = [
        e for e, lab in zip(events, labels, strict=True) if e.id in new_ids and needs_check(lab)
    ]

    name = PROVIDER_NAMES.get(page.provider, "")
    lines = [
        f"Got your {name + ' ' if name else ''}statement: {len(txns)} transactions, "
        f"{naira(credits)} in, {naira(debits)} out."
    ]
    if skipped := len(txns) - len(new_ids):
        lines.append(f"{skipped} were already saved from an earlier upload.")
    if check.basis == "none":
        lines.append("It had no totals for me to check against, so please glance at those figures.")
    if uncertain:
        lines.append(f"{len(uncertain)} need your check:")
        shown = uncertain[:SHOW_UNCERTAIN]
        for n, e in enumerate(shown, 1):
            lines.append(f"{n}. {describe(e)}")
        lines.append("Reply like: 1 sale, 2 personal. Or reply ok to leave them.")
        await set_pending(
            session, shop_id, staff_id, "money_check", {"ids": [str(e.id) for e in shown]}
        )
    await session.commit()
    return "\n".join(lines)


def describe(e: NewMoneyEvent | MoneyEvent) -> str:
    ts = e.ts.astimezone(local_tz())
    who = e.counterparty or (e.narration or "")[:40] or "no name"
    way = "in from" if e.direction == "credit" else "out to"
    guess = e.class_ if e.class_ != "unknown" else "not sure"
    return f"{day_label(ts.date())}, {naira(e.amount)} {way} {who} ({guess})"


_LABEL_RE = re.compile(r"(\d{1,2})\s*[-:.=)]?\s*([a-z]+)", re.IGNORECASE)


def parse_labels(text: str, count: int) -> dict[int, str] | None:
    """'1 sale, 2 personal' -> {0: 'sale', 1: 'personal'}. None if it isn't such a reply."""
    found = {}
    for num, word in _LABEL_RE.findall(text or ""):
        word = word.lower()
        word = {"sales": "sale", "suppliers": "supplier", "expenses": "expense"}.get(word, word)
        n = int(num)
        if word not in LABELS or not 1 <= n <= count:
            return None
        found[n - 1] = word
    return found or None


async def answer_money_check(
    session: AsyncSession, staff_id: uuid.UUID | None, payload: dict[str, Any], text: str
) -> str | None:
    ids = [uuid.UUID(i) for i in payload["ids"]]
    if text.strip().lower().rstrip(".!") in ("ok", "okay", "skip", "leave it", "fine"):
        await clear_pending(session, staff_id)
        await session.commit()
        return "Okay, I left them as they are."
    labels = parse_labels(text, len(ids))
    if labels is None:
        return None
    for index, label in labels.items():
        await session.execute(
            update(MoneyEvent)
            .where(MoneyEvent.id == ids[index])
            .values(class_=label, confidence=1.0, confirmed=True)
        )
    remaining = [i for n, i in enumerate(ids) if n not in labels]
    rows = {
        r.id: r
        for r in (
            await session.execute(select(MoneyEvent).where(MoneyEvent.id.in_(remaining)))
        ).scalars()
    }
    if not remaining:
        await clear_pending(session, staff_id)
    await session.commit()
    done = f"Saved {len(labels)} label{'s' if len(labels) != 1 else ''}."
    if not remaining:
        return done + " All checked, thank you!"
    left = "\n".join(f"{n}. {describe(rows[i])}" for n, i in enumerate(ids, 1) if i in rows)
    return f"{done} Still to check:\n{left}"
