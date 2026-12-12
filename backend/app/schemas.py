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
