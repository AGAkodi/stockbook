"""reconcile.py against hand-computed cases. All shop figures here are mock data.

Prices: Coke ₦400, Indomie ₦350. Period: Tue 20:00 -> Wed 20:00 Lagos, which covers Wed.
"""

from datetime import date, datetime
from decimal import Decimal as D
from zoneinfo import ZoneInfo

from app.reconcile import CashDay, ItemPeriod, MoneyIn, Period, period_days, reconcile

LAGOS = ZoneInfo("Africa/Lagos")
TUE_8PM = datetime(2026, 12, 8, 20, 0, tzinfo=LAGOS)
WED_8PM = datetime(2026, 12, 9, 20, 0, tzinfo=LAGOS)
WED = date(2026, 12, 9)


def coke(opening=48, restocks=0, closing=28, conf=1.0) -> ItemPeriod:
    return ItemPeriod("c", "Coke", "drinks", D(400), D(opening), D(restocks), D(closing), conf)


def indomie(opening=80, restocks=0, closing=60, conf=1.0) -> ItemPeriod:
    return ItemPeriod("i", "Indomie", "noodles", D(350), D(opening), D(restocks), D(closing), conf)


def at(hour: int) -> datetime:
    return datetime(2026, 12, 9, hour, 0, tzinfo=LAGOS)


def period(items, sales=(), cash=()) -> Period:
    return Period(TUE_8PM, WED_8PM, LAGOS, list(items), list(sales), list(cash))


def test_zero_leakage() -> None:
    # Coke 20 x 400 = 8,000. Indomie 20 x 350 = 7,000. Expected 15,000.
    r = reconcile(period([coke(), indomie()], [MoneyIn(at(10), D(9000))], [CashDay(WED, D(6000))]))
    assert (r.expected_sales, r.recorded_money, r.leakage, r.band) == (D(15000), D(15000), 0, 0)
    assert r.status == "within_band" and r.missing_cash_days == []
    assert r.by_category == {"drinks": D(8000), "noodles": D(7000)}
    assert r.by_day == {WED: D(15000)}


def test_known_gap_two_crates_of_drinks() -> None:
    # Same money as the zero case, but Coke went 96 -> 28: 68 sold, only 20 paid for.
    # 48 bottles (2 crates) x 400 = 19,200 with no matching payment.
    r = reconcile(
        period(
            [coke(opening=96, closing=28), indomie()],
            [MoneyIn(at(10), D(9000))],
            [CashDay(WED, D(6000))],
        )
    )
    assert r.expected_sales == D(34200)  # 68 x 400 + 20 x 350
    assert r.recorded_money == D(15000)
    assert r.leakage == D(19200) and r.status == "gap" and r.band == 0
    assert r.by_category["drinks"] == D(27200)


def test_restock_counts_only_when_given() -> None:
    # 24 Coke restocked and 44 left on the shelf: sold = 48 + 24 - 44 = 28 -> 11,200.
    r = reconcile(
        period([coke(restocks=24, closing=44)], [MoneyIn(at(12), D(11200))], [CashDay(WED, D(0))])
    )
    assert r.leakage == 0


def test_missing_restock_shows_as_negative_and_check_data() -> None:
    # A crate came in but was never logged: closing is higher than opening.
    r = reconcile(period([coke(opening=48, closing=60)], [], [CashDay(WED, D(0))]))
    assert r.items[0].units_sold == -12 and r.items[0].note == "more_than_expected"
    assert r.leakage == D(-4800) and r.status == "check_data"


def test_missing_cash_day_widens_band_not_zero() -> None:
    # No cash count for Wed and no cash history: allowance = half of the day's expected sales.
    r = reconcile(period([coke(), indomie()], [MoneyIn(at(10), D(9000))]))
    assert r.missing_cash_days == [WED]
    assert r.cash_money == 0 and r.leakage == D(6000)
    assert r.band == D(7500)  # 15,000 / 1 day x 0.5
    assert r.status == "within_band"  # the 6,000 could be the missing cash


def test_missing_day_uses_average_of_reported_days() -> None:
    start = datetime(2026, 12, 7, 20, 0, tzinfo=LAGOS)  # Mon 8pm -> Wed 8pm covers Tue, Wed
    p = Period(
        start,
        WED_8PM,
        LAGOS,
        [coke(opening=88, closing=28)],
        [],
        [CashDay(date(2026, 12, 8), D(10000))],
    )
    r = reconcile(p)
    assert r.days == [date(2026, 12, 8), WED] and r.missing_cash_days == [WED]
    assert r.band == D(10000)


def test_low_confidence_count_widens_band() -> None:
    r = reconcile(period([coke(conf=0.75)], [MoneyIn(at(10), D(8000))], [CashDay(WED, D(0))]))
    assert r.band == D(2000)  # 8,000 x 0.25


def test_money_outside_period_is_ignored_and_uncounted_items_skipped() -> None:
    no_close = ItemPeriod("f", "Fanta", "drinks", D(400), D(10), D(0), None, 1.0)
    no_price = ItemPeriod("x", "Mystery", "other", None, D(1), D(0), D(0), 1.0)
    r = reconcile(
        period(
            [coke(), no_close, no_price],
            [MoneyIn(at(10), D(8000)), MoneyIn(TUE_8PM, D(999)), MoneyIn(at(21), D(999))],
            [CashDay(WED, D(0)), CashDay(date(2026, 12, 8), D(999))],
        )
    )
    assert r.recorded_money == D(8000) and r.leakage == 0
    assert r.skipped == {"not_counted_both_times": ["Fanta"], "no_selling_price": ["Mystery"]}


def test_period_days() -> None:
    assert period_days(TUE_8PM, WED_8PM, LAGOS) == [WED]
    morning = datetime(2026, 12, 9, 8, 0, tzinfo=LAGOS)
    assert period_days(morning, WED_8PM, LAGOS) == [WED]
    assert period_days(morning, at(12), LAGOS) == []
