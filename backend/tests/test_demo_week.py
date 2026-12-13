"""The demo week reconciles exactly, except one planted gap on Wednesday (DEMO data)."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.demo_week import DEMO_ITEMS, WEDNESDAY_MISSING, plan_week, week_days
from app.seed import ITEMS, seed
from tests.conftest import TEST_URL

PRICES = {s.name: s.selling_price for s in ITEMS}
PACKS = {s.name: s.units_per_pack for s in ITEMS}
TODAY = date(2026, 12, 13)  # a Sunday


def test_week_is_the_seven_days_before_today_with_one_wednesday() -> None:
    days = week_days(TODAY)
    assert days[0] == date(2026, 12, 6) and days[-1] == date(2026, 12, 12)
    assert sum(1 for d in days if d.weekday() == 2) == 1


@pytest.mark.parametrize("today", [date(2026, 12, d) for d in range(10, 17)])
def test_plan_week_money_matches_paid_sales_and_stock_flows(today: date) -> None:
    opening, days = plan_week(PRICES, today, PACKS)
    stock = dict(opening)
    for d in days:
        paid = sum((PRICES[n] * q for n, q in d.sold.items()), Decimal(0))
        assert sum(d.card, Decimal(0)) + d.cash == paid  # every paid sale is in the money
        assert d.cash >= 0 and all(a > 0 for a in d.card)
        for n in DEMO_ITEMS:
            expect = stock[n] + d.restock.get(n, 0) - d.sold[n] - d.missing.get(n, 0)
            assert d.closing[n] == expect >= 0
        assert bool(d.missing) == (d.day.weekday() == 2)
        stock = d.closing
    assert plan_week(PRICES, today, PACKS) == (opening, days)  # deterministic


@pytest.mark.skipif(not TEST_URL, reason="TEST_DATABASE_URL not set")
async def test_demo_week_has_exactly_one_gap(session) -> None:
    from app.demo_week import build_demo_week
    from app.models import MoneyEvent, Reconciliation

    shop = await seed(session, "08000000001", "08000000002")  # mock numbers
    gap = await build_demo_week(session, shop.id, TODAY)
    expected_gap = sum((PRICES[n] * q for n, q in WEDNESDAY_MISSING.items()), Decimal(0))
    assert gap == expected_gap == Decimal(19200)

    recs = (
        (await session.execute(select(Reconciliation).order_by(Reconciliation.period_end)))
        .scalars()
        .all()
    )
    assert len(recs) == 7
    for r in recs:
        if r.period_end.date().weekday() == 2:
            assert (r.leakage, r.status, r.alerted_at) == (Decimal(19200), "gap", None)
            assert set(r.by_category) >= {"drinks"}
        else:
            assert (r.leakage, r.band, r.status) == (0, 0, "within_band")
            assert r.alerted_at is not None
    narrations = (await session.execute(select(MoneyEvent.narration))).scalars().all()
    assert narrations and all(n.startswith("DEMO") for n in narrations)

    again = await build_demo_week(session, shop.id, TODAY)  # safe to rerun
    assert again == gap
    count = len((await session.execute(select(Reconciliation))).scalars().all())
    assert count == 7
