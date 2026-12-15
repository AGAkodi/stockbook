"""SQLAlchemy models. Mirrors TODO.md section 4 exactly; change both together."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, REAL, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def _pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )


def _shop_fk(nullable: bool = True) -> Mapped[Any]:
    return mapped_column(
        UUID(as_uuid=True), ForeignKey("shops.id", ondelete="CASCADE"), nullable=nullable
    )


class Shop(Base):
    __tablename__ = "shops"

    id: Mapped[uuid.UUID] = _pk()
    name: Mapped[str] = mapped_column(Text, nullable=False)
    owner_phone: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    channels: Mapped[list[str]] = mapped_column(
        ARRAY(Text), server_default=text("'{}'"), default=list, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=True
    )


class Staff(Base):
    __tablename__ = "staff"
    __table_args__ = (UniqueConstraint("shop_id", "phone"),)

    id: Mapped[uuid.UUID] = _pk()
    shop_id: Mapped[uuid.UUID | None] = _shop_fk()
    phone: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str | None] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text, server_default="staff", default="staff", nullable=True)
    telegram_user_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)


class Item(Base):
    __tablename__ = "items"

    id: Mapped[uuid.UUID] = _pk()
    shop_id: Mapped[uuid.UUID | None] = _shop_fk()
    name: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str | None] = mapped_column(Text)
    unit: Mapped[str] = mapped_column(Text, server_default="unit", default="unit", nullable=True)
    units_per_pack: Mapped[int] = mapped_column(
        Integer, server_default="1", default=1, nullable=True
    )
    selling_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    cost_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    aliases: Mapped[list[str]] = mapped_column(
        ARRAY(Text), server_default=text("'{}'"), default=list, nullable=True
    )


class StockEvent(Base):
    __tablename__ = "stock_events"
    __table_args__ = (Index("stock_events_shop_ts", "shop_id", "ts"),)

    id: Mapped[uuid.UUID] = _pk()
    shop_id: Mapped[uuid.UUID | None] = _shop_fk()
    item_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("items.id"))
    type: Mapped[str] = mapped_column(Text, nullable=False)  # opening|restock|count|adjustment
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)  # base units
    source: Mapped[str] = mapped_column(Text, nullable=False)  # voice|photo|receipt|manual
    confidence: Mapped[float] = mapped_column(
        REAL, server_default="1.0", default=1.0, nullable=True
    )
    source_ref: Mapped[str | None] = mapped_column(Text)
    confirmed: Mapped[bool] = mapped_column(
        Boolean, server_default="false", default=False, nullable=True
    )
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class MoneyEvent(Base):
    __tablename__ = "money_events"
    __table_args__ = (
        UniqueConstraint(
            "shop_id",
            "channel",
            "ts",
            "amount",
            "narration",
            name="money_events_dedupe",
            postgresql_nulls_not_distinct=True,
        ),
        Index("money_events_shop_ts", "shop_id", "ts"),
    )

    id: Mapped[uuid.UUID] = _pk()
    shop_id: Mapped[uuid.UUID | None] = _shop_fk()
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    direction: Mapped[str] = mapped_column(Text, nullable=False)  # credit|debit
    channel: Mapped[str | None] = mapped_column(Text)
    counterparty: Mapped[str | None] = mapped_column(Text)
    narration: Mapped[str | None] = mapped_column(Text)
    class_: Mapped[str | None] = mapped_column("class", Text)
    confidence: Mapped[float] = mapped_column(
        REAL, server_default="1.0", default=1.0, nullable=True
    )
    source_ref: Mapped[str | None] = mapped_column(Text)
    confirmed: Mapped[bool] = mapped_column(
        Boolean, server_default="false", default=False, nullable=True
    )
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CashCount(Base):
    __tablename__ = "cash_counts"
    __table_args__ = (UniqueConstraint("shop_id", "date"),)

    id: Mapped[uuid.UUID] = _pk()
    shop_id: Mapped[uuid.UUID | None] = _shop_fk()
    date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    reported_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("staff.id")
    )
    source_ref: Mapped[str | None] = mapped_column(Text)


class Reconciliation(Base):
    __tablename__ = "reconciliations"

    id: Mapped[uuid.UUID] = _pk()
    shop_id: Mapped[uuid.UUID | None] = _shop_fk()
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expected_sales: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    recorded_money: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    leakage: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    band: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    by_category: Mapped[Any] = mapped_column(JSONB, nullable=True)
    by_day: Mapped[Any] = mapped_column(JSONB, nullable=True)
    by_item: Mapped[Any] = mapped_column(JSONB, nullable=True)
    status: Mapped[str | None] = mapped_column(Text)  # gap | within_band | check_data
    alerted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=True
    )


class Message(Base):
    """Audit log of every inbound and outbound message."""

    __tablename__ = "messages"
    __table_args__ = (Index("messages_shop_created", "shop_id", "created_at"),)

    id: Mapped[uuid.UUID] = _pk()
    shop_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("shops.id"))
    direction: Mapped[str | None] = mapped_column(Text)  # in|out
    channel: Mapped[str | None] = mapped_column(Text)  # whatsapp|telegram
    sender: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str | None] = mapped_column(Text)  # text|audio|image|document|contact|unknown
    body: Mapped[str | None] = mapped_column(Text)
    media_ref: Mapped[str | None] = mapped_column(Text)
    external_id: Mapped[str | None] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=True
    )


class PendingReply(Base):
    """The one open question StockBook is waiting on for a person (a new one replaces it)."""

    __tablename__ = "pending_replies"

    id: Mapped[uuid.UUID] = _pk()
    shop_id: Mapped[uuid.UUID | None] = _shop_fk()
    staff_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("staff.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    kind: Mapped[str] = mapped_column(
        Text, nullable=False
    )  # restock_confirm|new_item|shelf_review|money_check
    payload: Mapped[Any] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb"), default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=True
    )


class LoginCode(Base):
    """A one-time dashboard sign-in code sent to an owner through the bot (hash only)."""

    __tablename__ = "login_codes"
    __table_args__ = (Index("login_codes_staff_created", "staff_id", "created_at"),)

    id: Mapped[uuid.UUID] = _pk()
    staff_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("staff.id", ondelete="CASCADE"), nullable=False
    )
    code_hash: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), default=0, nullable=False
    )
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
