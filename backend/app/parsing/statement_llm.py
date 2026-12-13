"""Statement fallback: let the model copy rows out of any layout (PDF text, CSV, Excel, image).

The model only copies. Totals are re-added in code and checked by totals_check.py.
Never log statement contents.
"""

import io
from pathlib import Path

import pandas as pd
import pdfplumber

from app.llm.client import LLMClient
from app.llm.prompts import STATEMENT_READ
from app.schemas import StatementPage

CHUNK_CHARS = 9000  # keeps each request well inside Groq's per-minute token limits


class UnreadableStatement(ValueError):
    """No text we can read (e.g. a scanned PDF). Ask for a different file."""


def statement_text(data: bytes, mime: str, filename: str) -> str:
    ext = Path(filename or "").suffix.lower()
    try:
        if mime == "application/pdf" or ext == ".pdf":
            with pdfplumber.open(io.BytesIO(data)) as pdf:
                pages = [page.extract_text() or "" for page in pdf.pages]
            text = "\n".join(pages)
        elif ext in (".xlsx", ".xls") or "spreadsheet" in mime or "excel" in mime:
            sheets = pd.read_excel(io.BytesIO(data), sheet_name=None, header=None, dtype=str)
            text = "\n".join(
                df.fillna("").to_csv(index=False, header=False) for df in sheets.values()
            )
        else:
            text = data.decode("utf-8-sig", errors="replace")
    except UnreadableStatement:
        raise
    except Exception as exc:  # corrupt or password-protected files
        raise UnreadableStatement("could not open file") from exc
    if len(text.strip()) < 40:
        raise UnreadableStatement("no readable text")
    return text


def chunks(text: str, size: int = CHUNK_CHARS) -> list[str]:
    """Split on line boundaries so no transaction row is cut in half."""
    out, current = [], ""
    for line in text.splitlines(keepends=True):
        if current and len(current) + len(line) > size:
            out.append(current)
            current = ""
        current += line
    if current.strip():
        out.append(current)
    return out


def merge(pages: list[StatementPage]) -> StatementPage:
    """Join chunk results. Opening balance from the first part, closing from the last."""

    def first(attr: str) -> float | None:
        return next((getattr(p, attr) for p in pages if getattr(p, attr) is not None), None)

    def last(attr: str) -> float | None:
        return next(
            (getattr(p, attr) for p in reversed(pages) if getattr(p, attr) is not None), None
        )

    provider = next((p.provider for p in pages if p.provider != "unknown"), "unknown")
    return StatementPage(
        provider=provider,
        transactions=[t for p in pages for t in p.transactions],
        total_credits=first("total_credits"),
        total_debits=first("total_debits"),
        opening_balance=first("opening_balance"),
        closing_balance=last("closing_balance"),
    )


async def read_with_llm(llm: LLMClient, data: bytes, mime: str, filename: str) -> StatementPage:
    if mime.startswith("image/"):
        from app.handlers.shelf import shrink_image

        image, image_mime = shrink_image(data, max_side=1600)
        return await llm.extract(
            StatementPage,
            STATEMENT_READ,
            "Copy out this statement screenshot.",
            role="vision",
            images=[(image, image_mime)],
        )
    parts = chunks(statement_text(data, mime, filename))
    pages = []
    for n, part in enumerate(parts, 1):
        user = f"Part {n} of {len(parts)} of the statement:\n\n{part}"
        pages.append(await llm.extract(StatementPage, STATEMENT_READ, user, role="smart"))
    return merge(pages)
