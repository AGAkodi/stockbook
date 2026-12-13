"""Pydantic models for everything the LLM returns. Validated before any use."""

from typing import Literal

from pydantic import BaseModel, Field


class RestockLine(BaseModel):
    item_name: str = Field(min_length=1, max_length=80)
    quantity: float = Field(gt=0, le=100000)
    unit: str = Field(max_length=20)
    total_cost: float | None = Field(default=None, ge=0, le=100_000_000)


class RestockLines(BaseModel):
    lines: list[RestockLine] = Field(max_length=40)


class TextIntent(BaseModel):
    intent: Literal["restock", "question", "other"]


class ShelfCount(BaseModel):
    item_name: str = Field(max_length=80)
    count: int = Field(ge=0, le=10000)
    confidence: float = Field(ge=0, le=1)


class PhotoReading(BaseModel):
    photo_kind: Literal["shelf", "receipt", "statement", "other"]
    shelf_counts: list[ShelfCount] = Field(max_length=60)
    receipt_lines: list[RestockLine] = Field(max_length=60)
    supplier: str | None = Field(default=None, max_length=120)


# --- Statements -------------------------------------------------------------------------


class StatementTxn(BaseModel):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="YYYY-MM-DD")
    time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}(:\d{2})?$")
    amount: float = Field(gt=0, le=1_000_000_000)
    direction: Literal["credit", "debit"]
    counterparty: str | None = Field(default=None, max_length=160)
    narration: str | None = Field(default=None, max_length=400)


class StatementPage(BaseModel):
    """What the model reads from one chunk of a statement. Totals only if printed."""

    provider: Literal["moniepoint", "opay", "palmpay", "bank", "unknown"]
    transactions: list[StatementTxn] = Field(max_length=400)
    total_credits: float | None = Field(default=None, ge=0)
    total_debits: float | None = Field(default=None, ge=0)
    opening_balance: float | None = None
    closing_balance: float | None = None


MoneyClass = Literal[
    "sale", "personal", "supplier", "loan", "refund", "expense", "withdrawal", "unknown"
]


class TxnLabel(BaseModel):
    index: int = Field(ge=0)
    label: MoneyClass
    confidence: float = Field(ge=0, le=1)


class TxnLabels(BaseModel):
    labels: list[TxnLabel] = Field(max_length=400)
