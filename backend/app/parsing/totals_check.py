"""Check parsed statement rows against the totals or balances printed on the statement.

Pure. If the parsed figures are more than 0.5% off, the statement is not saved.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

TOLERANCE = Decimal("0.005")


@dataclass(frozen=True, slots=True)
class Printed:
    total_credits: Decimal | None = None
    total_debits: Decimal | None = None
    opening_balance: Decimal | None = None
    closing_balance: Decimal | None = None


@dataclass(frozen=True, slots=True)
class TotalsResult:
    ok: bool
    basis: Literal["totals", "balances", "none"]
    credits: Decimal
    debits: Decimal
    worst_gap_pct: Decimal  # largest relative difference found, 0 when nothing to compare


def _gap(parsed: Decimal, printed: Decimal) -> Decimal:
    if printed == 0:
        return Decimal(0) if parsed == 0 else Decimal(1)
    return abs(parsed - printed) / abs(printed)


def check_totals(credits: Decimal, debits: Decimal, printed: Printed) -> TotalsResult:
    """Prefer printed totals; else opening + credits - debits must equal closing."""
    gaps: list[Decimal] = []
    basis: Literal["totals", "balances", "none"] = "none"
    if printed.total_credits is not None or printed.total_debits is not None:
        basis = "totals"
        if printed.total_credits is not None:
            gaps.append(_gap(credits, printed.total_credits))
        if printed.total_debits is not None:
            gaps.append(_gap(debits, printed.total_debits))
    elif printed.opening_balance is not None and printed.closing_balance is not None:
        basis = "balances"
        movement = printed.closing_balance - printed.opening_balance
        scale = max(credits + debits, abs(printed.closing_balance), Decimal(1))
        gaps.append(abs(credits - debits - movement) / scale)
    worst = max(gaps, default=Decimal(0))
    return TotalsResult(worst <= TOLERANCE, basis, credits, debits, worst)
