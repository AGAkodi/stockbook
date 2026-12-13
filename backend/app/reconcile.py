"""Reconciliation: how much money should have come in, versus how much did.

Pure: plain dataclasses in, a dataclass out. No database, no model, Decimal for money.

For a period between two shelf counts (CLAUDE.md):
    units_sold_i   = opening_i + confirmed_restocks_i - closing_i
    expected_sales = sum(units_sold_i * selling_price_i)
    recorded_money = sale credits in the period + cash counts for days in the period
    leakage        = expected_sales - recorded_money
    band           = sum(expected_value_i * (1 - confidence_i)) + missing-cash allowance

Which days a period covers: day d belongs to the period if d at 14:00 local (mid trading day)
falls in (start, end]. So an evening-to-evening period covers the second day only, and a
morning-to-evening period on one day covers that day.

Missing cash: a day in the period with no cash count is not treated as zero cash. It widens
the band by the average daily cash of the days that were reported; if none were, by half of
that day's share of expected sales (about half of informal sales are cash).
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, tzinfo
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

CENT = Decimal("0.01")
MID_DAY = time(14, 0)
CASH_SHARE_IF_UNKNOWN = Decimal("0.5")


@dataclass(frozen=True, slots=True)
class ItemPeriod:
    item_id: str
    name: str
    category: str
    selling_price: Decimal | None
    opening: Decimal | None  # base units at the start count; None if not counted then
    restocks: Decimal  # confirmed restocks in the period, base units
    closing: Decimal | None  # base units at the end count; None if not counted now
    confidence: float  # lowest confidence among the counts and restocks used


@dataclass(frozen=True, slots=True)
class MoneyIn:
    ts: datetime
    amount: Decimal


@dataclass(frozen=True, slots=True)
class CashDay:
    day: date
    amount: Decimal


@dataclass(frozen=True, slots=True)
class Period:
    start: datetime
    end: datetime
    tz: tzinfo
    items: list[ItemPeriod]
    sales: list[MoneyIn]  # credits classified as sale, any time; filtered here
    cash: list[CashDay]  # any days; filtered here


@dataclass(frozen=True, slots=True)
class ItemRow:
    item_id: str
    name: str
    category: str
    units_sold: Decimal
    expected_value: Decimal
    confidence: float
    note: Literal["", "more_than_expected"] = ""  # closing > opening + restocks


@dataclass(frozen=True, slots=True)
class Result:
    start: datetime
    end: datetime
    expected_sales: Decimal
    recorded_money: Decimal
    sales_money: Decimal
    cash_money: Decimal
    leakage: Decimal
    band: Decimal
    status: Literal["gap", "within_band", "check_data"]
    days: list[date]
    missing_cash_days: list[date]
    items: list[ItemRow]
    skipped: dict[str, list[str]] = field(default_factory=dict)  # reason -> item names
    by_category: dict[str, Decimal] = field(default_factory=dict)  # expected sales value
    by_day: dict[date, Decimal] = field(default_factory=dict)  # recorded money per day


def _round(d: Decimal) -> Decimal:
    return d.quantize(CENT, rounding=ROUND_HALF_UP)


def period_days(start: datetime, end: datetime, tz: tzinfo) -> list[date]:
    day = start.astimezone(tz).date() - timedelta(days=1)
    last = end.astimezone(tz).date() + timedelta(days=1)
    days = []
    while day <= last:
        if start < datetime.combine(day, MID_DAY, tzinfo=tz) <= end:
            days.append(day)
        day += timedelta(days=1)
    return days


def reconcile(p: Period) -> Result:
    rows: list[ItemRow] = []
    skipped: dict[str, list[str]] = defaultdict(list)
    for it in p.items:
        if it.opening is None or it.closing is None:
            skipped["not_counted_both_times"].append(it.name)
            continue
        if it.selling_price is None:
            skipped["no_selling_price"].append(it.name)
            continue
        sold = it.opening + it.restocks - it.closing
        rows.append(
            ItemRow(
                it.item_id,
                it.name,
                it.category,
                sold,
                _round(sold * it.selling_price),
                it.confidence,
                "more_than_expected" if sold < 0 else "",
            )
        )

    expected = sum((r.expected_value for r in rows), Decimal(0))
    days = period_days(p.start, p.end, p.tz)
    day_set = set(days)

    by_day: dict[date, Decimal] = {d: Decimal(0) for d in days}
    sales_money = Decimal(0)
    for s in p.sales:
        if p.start < s.ts <= p.end:
            sales_money += s.amount
            d = s.ts.astimezone(p.tz).date()
            by_day[d] = by_day.get(d, Decimal(0)) + s.amount
    cash_by_day = {c.day: c.amount for c in p.cash if c.day in day_set}
    for d, amount in cash_by_day.items():
        by_day[d] += amount
    cash_money = sum(cash_by_day.values(), Decimal(0))
    recorded = sales_money + cash_money
    leakage = expected - recorded

    band = sum(
        (r.expected_value.copy_abs() * Decimal(str(1 - r.confidence)) for r in rows), Decimal(0)
    )
    missing = [d for d in days if d not in cash_by_day]
    if missing:
        if cash_by_day:
            per_day = cash_money / len(cash_by_day)
        else:
            per_day = expected / max(len(days), 1) * CASH_SHARE_IF_UNKNOWN
        band += per_day.copy_abs() * len(missing)
    band = _round(band)
    leakage = _round(leakage)

    if leakage < 0 and -leakage > band:
        status: Literal["gap", "within_band", "check_data"] = "check_data"
    elif leakage > band:
        status = "gap"
    else:
        status = "within_band"

    by_category: dict[str, Decimal] = defaultdict(Decimal)
    for r in rows:
        by_category[r.category] += r.expected_value

    return Result(
        start=p.start,
        end=p.end,
        expected_sales=_round(expected),
        recorded_money=_round(recorded),
        sales_money=_round(sales_money),
        cash_money=_round(cash_money),
        leakage=leakage,
        band=band,
        status=status,
        days=days,
        missing_cash_days=missing,
        items=rows,
        skipped=dict(skipped),
        by_category=dict(by_category),
        by_day={d: _round(v) for d, v in sorted(by_day.items())},
    )
