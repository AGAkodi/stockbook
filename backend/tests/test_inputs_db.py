"""Phase 2 input flows through the real router and a real Postgres.

The model is a fake that returns queued, clearly labelled mock outputs, so these tests check
our code (matching, units, confirmation, ledger rows), not the model.
Skipped unless TEST_DATABASE_URL is set (see conftest.py).
"""

from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import func, select

from app import inbound
from app.channels.base import IncomingMessage
from app.fmt import local_today
from app.models import CashCount, Item, PendingReply, StockEvent
from app.schemas import PhotoReading, RestockLine, RestockLines, ShelfCount, TextIntent
from app.seed import seed
from tests.conftest import TEST_URL

pytestmark = pytest.mark.skipif(not TEST_URL, reason="TEST_DATABASE_URL not set")
OWNER, STAFF = "08000000001", "08000000002"  # mock numbers
OWNER_ID = "2348000000001"


class FakeLLM:
    """Returns queued mock outputs in order; records what it was asked."""

    def __init__(self, *outputs: Any, heard: str = "") -> None:
        self.outputs = list(outputs)
        self.heard = heard
        self.calls: list[tuple[str, str]] = []
        self.chats: list[Any] = []

    async def extract(self, schema, system, user, *, role="fast", images=None):
        self.calls.append((schema.__name__, role))
        out = self.outputs.pop(0)
        assert isinstance(out, schema), f"test queued {type(out).__name__}, code asked {schema}"
        return out

    async def chat(self, messages, tools, *, role="fast"):
        self.calls.append(("chat", messages[-1]["role"]))
        return self.chats.pop(0)

    async def transcribe(self, audio, filename, prompt=""):
        self.calls.append(("transcribe", prompt))
        return self.heard


class Chan:
    name = "whatsapp"

    def __init__(self) -> None:
        self.sent: list[str] = []
        self.to: list[str] = []

    async def send_text(self, to, text):
        self.sent.append(text)
        self.to.append(to)

    async def send_alert(self, to, text):
        self.sent.append(text)

    async def send_onboarding(self, to, text):
        self.sent.append(text)


class Store:
    async def put(self, key, data, mime):
        return f"s3://test/{key}"


_n = 0


async def send(session, llm, *, sender=OWNER_ID, **kw) -> list[str]:
    global _n
    _n += 1
    ch = Chan()
    msg = IncomingMessage(channel="whatsapp", sender=sender, message_id=f"m{_n}", **kw)
    await inbound.process(session, msg, ch, Store(), llm=llm)
    send.last_to = ch.to  # type: ignore[attr-defined]
    return ch.sent


def lines(*specs) -> RestockLines:
    return RestockLines(
        lines=[RestockLine(item_name=n, quantity=q, unit=u, total_cost=c) for n, q, u, c in specs]
    )


async def restocks(session, confirmed: bool | None = None) -> list[tuple[str, Decimal, bool]]:
    stmt = select(Item.name, StockEvent.quantity, StockEvent.confirmed).join(
        Item, Item.id == StockEvent.item_id
    )
    stmt = stmt.where(StockEvent.type == "restock").order_by(Item.name)
    if confirmed is not None:
        stmt = stmt.where(StockEvent.confirmed.is_(confirmed))
    return [tuple(r) for r in (await session.execute(stmt)).all()]


async def test_cash_count_upserts_per_day(session) -> None:
    await seed(session, OWNER, STAFF)
    await send(session, object(), sender="2348000000002", kind="text", text="cash 45k")
    await send(session, object(), sender="2348000000002", kind="text", text="47,500")
    [row] = (await session.execute(select(CashCount))).scalars().all()
    assert row.amount == Decimal("47500") and row.date == local_today()
    assert row.reported_by is not None and row.source_ref.startswith("m")


async def test_voice_restock_confirm_flow(session) -> None:
    await seed(session, OWNER, STAFF)
    llm = FakeLLM(
        lines(("Indomie", 20, "carton", 182000), ("coke", 10, "crate", None)),
        heard="I don collect 20 carton Indomie for 182k and 10 crate Coke",
    )
    sent = await send(session, llm, kind="audio", media_bytes=b"OGG", media_mime="audio/ogg")
    assert sent[0] == "Working on it..."
    assert "20 carton Indomie Chicken 70g (800 pcs) at ₦227.50 each" in sent[1]
    assert "10 crate Coca-Cola 35cl glass (240 pcs)" in sent[1] and "Reply 1 to confirm" in sent[1]
    assert "Indomie" in llm.calls[0][1]  # Whisper was primed with item names
    assert await restocks(session, confirmed=True) == []  # nothing counts yet

    sent = await send(session, object(), kind="text", text="1")
    assert sent == ["Done. 2 restock lines confirmed and added to your stock."]
    rows = await restocks(session)
    assert rows == [
        ("Coca-Cola 35cl glass", Decimal("240.00"), True),
        ("Indomie Chicken 70g", Decimal("800.00"), True),
    ]
    assert await session.scalar(select(func.count()).select_from(PendingReply)) == 0


async def test_fix_removes_unconfirmed_rows(session) -> None:
    await seed(session, OWNER, STAFF)
    llm = FakeLLM(TextIntent(intent="restock"), lines(("coke", 10, "crate", None)))
    await send(session, llm, kind="text", text="I buy 10 crate coke")
    sent = await send(session, object(), kind="text", text="2")
    assert sent[0].startswith("No problem, I removed it.")
    assert await restocks(session) == []


async def test_new_item_asks_price_then_pack_size_then_confirms(session) -> None:
    await seed(session, OWNER, STAFF)
    llm = FakeLLM(
        TextIntent(intent="restock"),
        lines(("Golden Morn", 2, "carton", 30000), ("fanta", 1, "crate", None)),
    )
    sent = await send(session, llm, kind="text", text="2 carton golden morn 30k, 1 crate fanta")
    assert 'New item? "Golden Morn"' in sent[0] and "how many pieces" in sent[0]

    sent = await send(session, object(), kind="text", text="1800")
    assert sent == ["How many pieces are in one carton of Golden Morn? e.g. 1800 x 12"]

    sent = await send(session, object(), kind="text", text="1800 x 12")
    assert sent[0].startswith("Added Golden Morn at ₦1,800 each.")
    assert "2 carton Golden Morn (24 pcs) at ₦1,250 each" in sent[0]
    assert "1 crate Fanta Orange 35cl glass (24 pcs)" in sent[0]

    await send(session, object(), kind="text", text="yes")
    item = (await session.execute(select(Item).where(Item.name == "Golden Morn"))).scalar_one()
    assert (item.selling_price, item.units_per_pack, item.unit) == (Decimal(1800), 12, "carton")
    assert len(await restocks(session, confirmed=True)) == 2


async def test_skip_new_item_keeps_known_lines(session) -> None:
    await seed(session, OWNER, STAFF)
    llm = FakeLLM(
        TextIntent(intent="restock"),
        lines(("Bournvita", 3, "unit", None), ("peak", 1, "carton", None)),
    )
    await send(session, llm, kind="text", text="3 bournvita, 1 carton peak")
    sent = await send(session, object(), kind="text", text="skip")
    assert "I logged: 1 carton Peak Evaporated Milk 160g (48 pcs)" in sent[0]


async def test_cash_still_works_while_a_question_is_open(session) -> None:
    await seed(session, OWNER, STAFF)
    llm = FakeLLM(TextIntent(intent="restock"), lines(("coke", 1, "crate", None)))
    await send(session, llm, kind="text", text="1 crate coke")
    sent = await send(session, object(), kind="text", text="cash 30000")
    assert "₦30,000 logged" in sent[0]
    sent = await send(session, object(), kind="text", text="1")  # still answers the restock
    assert sent[0].startswith("Done. 1 restock line confirmed")


async def test_shelf_photo_opening_then_count_and_correction(session) -> None:
    await seed(session, OWNER, STAFF)
    reading = PhotoReading(
        photo_kind="shelf",
        shelf_counts=[
            ShelfCount(item_name="Coca-Cola 35cl glass", count=20, confidence=0.9),
            ShelfCount(item_name="Fanta Orange 35cl glass", count=7, confidence=0.5),
            ShelfCount(item_name="Bournvita", count=3, confidence=0.9),
        ],
        receipt_lines=[],
        supplier=None,
    )
    llm = FakeLLM(reading)
    sent = await send(session, llm, **PHOTO)
    assert sent[0] == "Working on it..."
    assert sent[1].startswith("Opening stock from your photo:")
    assert (
        "Fanta Orange 35cl glass: 7 (not sure)" in sent[1]
        and "Not on your list: Bournvita" in sent[1]
    )
    assert llm.calls == [("PhotoReading", "vision")]

    sent = await send(session, object(), kind="text", text="Fanta 9")
    assert sent[0].startswith("Updated Fanta Orange 35cl glass: 9.")
    fanta = (
        await session.execute(
            select(StockEvent).join(Item).where(Item.name == "Fanta Orange 35cl glass")
        )
    ).scalar_one()
    assert (fanta.type, fanta.quantity, fanta.confidence, fanta.source) == (
        "opening",
        Decimal(9),
        1.0,
        "manual",
    )
    assert fanta.source_ref.startswith("s3://test/")
    await send(session, object(), kind="text", text="ok")

    await send(
        session, FakeLLM(reading), kind="image", media_bytes=_jpeg(), media_mime="image/jpeg"
    )
    kinds = (await session.execute(select(StockEvent.type).distinct())).scalars().all()
    assert sorted(kinds) == ["count", "opening"]


async def test_receipt_photo_goes_through_restock_confirmation(session) -> None:
    await seed(session, OWNER, STAFF)
    reading = PhotoReading(
        photo_kind="receipt",
        shelf_counts=[],
        receipt_lines=[
            RestockLine(item_name="PEAK MILK 160G", quantity=2, unit="ctn", total_cost=None)
        ],
        supplier="Mock Supplier Ltd",
    )
    sent = await send(
        session, FakeLLM(reading), kind="image", media_bytes=_jpeg(), media_mime="image/jpeg"
    )
    assert "2 carton Peak Evaporated Milk 160g (96 pcs)" in sent[1]
    [(_name, _quantity, confirmed)] = await restocks(session)
    assert confirmed is False
    ev = (await session.execute(select(StockEvent))).scalar_one()
    assert ev.source == "receipt" and ev.confidence == pytest.approx(0.85)


def _tool_call(name: str, args: str = "{}") -> Any:
    from types import SimpleNamespace

    fn = SimpleNamespace(name=name, arguments=args)
    return SimpleNamespace(content="", tool_calls=[SimpleNamespace(id="c1", function=fn)])


def _say(text: str) -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(content=text, tool_calls=None)


async def test_question_is_answered_from_tools_and_checked(session) -> None:
    await seed(session, OWNER, STAFF)
    await send(session, object(), kind="text", text="cash 45000")
    llm = FakeLLM(TextIntent(intent="question"))
    llm.chats = [_tool_call("sales_total", '{"days": 7}'), _say("You don make ₦45,000 for cash.")]
    sent = await send(session, llm, kind="text", text="how much I make last week?")
    assert sent == ["You don make ₦45,000 for cash."]

    # A made-up number is not sent; the tool's own summary goes instead.
    llm = FakeLLM(TextIntent(intent="question"))
    llm.chats = [_tool_call("sales_total", '{"days": 7}'), _say("You made ₦99,999.")]
    sent = await send(session, llm, kind="text", text="how much I make last week?")
    assert sent[0].startswith("Money in since ") and "₦45,000" in sent[0]
    assert "99,999" not in sent[0]


async def test_statement_file_that_cannot_be_read(session) -> None:
    await seed(session, OWNER, STAFF)
    sent = await send(
        session, object(), kind="document", media_bytes=b"%PDF", media_mime="application/pdf"
    )
    assert sent[0] == "Working on it..." and "couldn't read any text" in sent[1]


async def test_model_failure_gives_a_friendly_retry(session) -> None:
    from app.llm.client import LLMError

    class Broken(FakeLLM):
        async def extract(self, *a, **k):
            raise LLMError("down")

    await seed(session, OWNER, STAFF)
    sent = await send(session, Broken(), kind="text", text="10 crate coke")
    assert sent == ["Sorry, I couldn't process that just now. Please try again in a minute."]


async def test_cash_reminder_targets_shops_without_cash(session) -> None:
    from app.scheduler import cash_reminder_recipients

    await seed(session, OWNER, STAFF)
    [r] = await cash_reminder_recipients(session, "whatsapp")
    assert r.address == "2348000000002"  # staff, not owner
    assert await cash_reminder_recipients(session, "telegram") == []  # nobody linked yet
    await send(session, object(), sender="2348000000002", kind="text", text="cash 45000")
    assert await cash_reminder_recipients(session, "whatsapp") == []


def _jpeg() -> bytes:  # a blank mock photo
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (64, 64), "white").save(buf, "JPEG")
    return buf.getvalue()


PHOTO = {"kind": "image", "media_bytes": _jpeg(), "media_mime": "image/jpeg"}


# --- Statements (all rows are MOCK data) -------------------------------------------------

MOCK_CSV = b"Date,Narration,Credit,Debit\n2026-12-10,mock rows for tests only,,\n" * 3


def _page(**totals) -> Any:
    from app.schemas import StatementPage, StatementTxn

    def t(amount, direction, narration, counterparty=None):
        return StatementTxn(
            date="2026-12-10",
            time="10:00",
            amount=amount,
            direction=direction,
            narration=narration,
            counterparty=counterparty,
        )

    return StatementPage(
        provider="opay",
        transactions=[
            t(2500, "credit", "POS PURCHASE"),
            t(5000, "credit", "Transfer", "MOCK CUSTOMER"),
            t(25000, "credit", "Transfer", "MOCK PERSON"),
            t(50, "debit", "SMS ALERT CHARGES"),
        ],
        **({"total_credits": 32500, "total_debits": 50} | totals),
    )


def _labels() -> Any:
    from app.schemas import TxnLabel, TxnLabels

    return TxnLabels(
        labels=[
            TxnLabel(index=1, label="sale", confidence=0.9),
            TxnLabel(index=2, label="unknown", confidence=0.2),
        ]
    )


STATEMENT = {
    "kind": "document",
    "media_bytes": MOCK_CSV,
    "media_mime": "text/csv",
    "media_filename": "mock.csv",
}


async def test_statement_saved_classified_and_deduped(session) -> None:
    from app.models import MoneyEvent

    await seed(session, OWNER, STAFF)
    sent = await send(session, FakeLLM(_page(), _labels()), **STATEMENT)
    assert sent[0] == "Working on it..."
    assert sent[1].startswith(
        "Got your OPay statement: 4 transactions, ₦32,500 in, ₦50 out.\n1 need your check:\n"
        "1. Thu 10 Dec, ₦25,000 in from MOCK PERSON (not sure)"
    )
    rows = (await session.execute(select(MoneyEvent).order_by(MoneyEvent.amount))).scalars().all()
    assert [(r.amount, r.class_, r.channel) for r in rows] == [
        (Decimal("50.00"), "expense", "opay"),
        (Decimal("2500.00"), "sale", "opay"),
        (Decimal("5000.00"), "sale", "opay"),
        (Decimal("25000.00"), "unknown", "opay"),
    ]
    assert all(r.source_ref.startswith("s3://test/") for r in rows)

    sent = await send(session, object(), kind="text", text="1 personal")
    assert sent == ["Saved 1 label. All checked, thank you!"]
    person = rows[-1]
    await session.refresh(person)
    assert (person.class_, person.confirmed, person.confidence) == ("personal", True, 1.0)

    sent = await send(session, FakeLLM(_page(), _labels()), **STATEMENT)  # same file again
    assert "4 were already saved from an earlier upload." in sent[1]
    assert "need your check" not in sent[1]
    assert await session.scalar(select(func.count()).select_from(MoneyEvent)) == 4


async def test_statement_that_does_not_add_up_is_not_saved(session) -> None:
    from app.models import MoneyEvent

    await seed(session, OWNER, STAFF)
    sent = await send(session, FakeLLM(_page(total_credits=40000)), **STATEMENT)
    assert "don't add up" in sent[1] and "haven't saved anything" in sent[1]
    assert await session.scalar(select(func.count()).select_from(MoneyEvent)) == 0


# --- Phase 3: the loop from shelf counts to an owner alert (MOCK figures) ----------------


def _shelf(**counts: int) -> Any:
    return PhotoReading(
        photo_kind="shelf",
        shelf_counts=[ShelfCount(item_name=n, count=c, confidence=1.0) for n, c in counts.items()],
        receipt_lines=[],
        supplier=None,
    )


async def _backdate(session, days: float) -> None:
    from datetime import timedelta

    from sqlalchemy import update

    await session.execute(update(StockEvent).values(ts=StockEvent.ts - timedelta(days=days)))
    await session.commit()


class Wording(FakeLLM):
    def __init__(self, text: str, *outputs: Any) -> None:
        super().__init__(*outputs)
        self.text = text

    async def write(self, system, user, *, role="fast"):
        self.calls.append(("write", user))
        return self.text


async def test_gap_is_reconciled_and_owner_alerted_after_ok(session) -> None:
    from app.models import Reconciliation

    await seed(session, OWNER, STAFF)
    staff = "2348000000002"
    # Opening: 96 Coke, 80 Indomie (yesterday).
    await send(session, FakeLLM(_shelf(Coke=96, Indomie=80)), sender=staff, **PHOTO)
    await send(session, object(), sender=staff, kind="text", text="ok")
    await _backdate(session, 1)
    # Today: 20 Coke + 20 Indomie paid for (₦15,000), but Coke dropped by 68.
    from datetime import datetime, timedelta

    from app.fmt import local_tz
    from app.handlers.cash import record_cash
    from app.ledger import NewMoneyEvent, insert_money_events
    from app.reconcile import period_days

    now = datetime.now(local_tz())
    [day] = period_days(now - timedelta(days=1), now, local_tz())  # the one day covered
    shop_id = (await session.execute(select(Item.shop_id).limit(1))).scalar_one()
    await record_cash(session, shop_id, None, day, Decimal(6000), "mock")
    sale = NewMoneyEvent(
        Decimal(9000), "credit", now - timedelta(hours=1), None, "POS", "sale", 1.0
    )
    await insert_money_events(session, shop_id, "opay", [sale], "mock")
    await session.commit()

    sent = await send(session, FakeLLM(_shelf(Coke=28, Indomie=60)), sender=staff, **PHOTO)
    assert sent[1].startswith("Shelf count from your photo:")
    rec = (await session.execute(select(Reconciliation))).scalar_one()
    assert (rec.expected_sales, rec.recorded_money, rec.leakage, rec.status) == (
        Decimal("34200.00"),
        Decimal("15000.00"),
        Decimal("19200.00"),
        "gap",
    )
    assert rec.alerted_at is None  # not until the count is checked

    good = "Stock check: about ₦19,200 of drinks left the shelves with no matching payment."
    sent = await send(session, Wording(good), sender=staff, kind="text", text="ok")
    assert sent == [good, "Thanks, counts saved."]
    assert send.last_to[0] == OWNER_ID  # type: ignore[attr-defined]  # the owner, not staff
    await session.refresh(rec)
    assert rec.alerted_at is not None
    other = FakeLLM(TextIntent(intent="other"))
    sent = await send(session, other, sender=staff, kind="text", text="ok")  # nothing pending
    assert all("19,200" not in s for s in sent)


async def test_correction_reruns_the_reconciliation(session) -> None:
    from app.models import Reconciliation

    await seed(session, OWNER, STAFF)
    await send(session, FakeLLM(_shelf(Coke=96)), **PHOTO)
    await send(session, object(), kind="text", text="ok")
    await _backdate(session, 1)
    await send(session, FakeLLM(_shelf(Coke=28)), **PHOTO)
    assert (await session.execute(select(Reconciliation.leakage))).scalar_one() == Decimal(27200)
    await send(session, object(), kind="text", text="Coke 90")
    rec = (await session.execute(select(Reconciliation))).scalar_one()  # same row, recomputed
    await session.refresh(rec)
    assert rec.leakage == Decimal(2400)
