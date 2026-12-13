"""Alert wording rules and weekly-report maths. All figures are mock data."""

import uuid
from datetime import datetime
from decimal import Decimal as D
from zoneinfo import ZoneInfo

from app.models import Reconciliation
from app.reports import (
    AlertPayload,
    alert_text,
    build_payload,
    low_stock,
    template_text,
    units_sold_by_item,
    valid_wording,
    window_label,
)

LAGOS = ZoneInfo("Africa/Lagos")


def rec(status="gap", leakage="19200", band="0", cash_counted=True) -> Reconciliation:
    return Reconciliation(
        shop_id=uuid.uuid4(),
        period_start=datetime(2026, 12, 8, 20, 0, tzinfo=LAGOS),
        period_end=datetime(2026, 12, 9, 20, 0, tzinfo=LAGOS),
        expected_sales=D("34200"),
        recorded_money=D("15000"),
        leakage=D(leakage),
        band=D(band),
        status=status,
        by_category={"drinks": "27200.00", "noodles": "7000.00"},
        by_day={"2026-12-09": {"recorded": "15000.00", "cash_counted": cash_counted}},
        by_item=[],
    )


def test_window_label() -> None:
    s = datetime(2026, 12, 8, 20, 0, tzinfo=LAGOS)
    assert window_label(s, datetime(2026, 12, 9, 20, 0, tzinfo=LAGOS)) == (
        "Tue 8 Dec 8pm to Wed 9 Dec 8pm"
    )
    assert (
        window_label(
            datetime(2026, 12, 9, 8, 30, tzinfo=LAGOS), datetime(2026, 12, 9, 19, 0, tzinfo=LAGOS)
        )
        == "Wed 9 Dec, 8:30am to 7pm"
    )


def test_gap_template_uses_exact_figure_and_categories() -> None:
    text = template_text(build_payload(rec()))
    assert "₦19,200" in text and "drinks and noodles" in text
    assert "give or take" not in text


def test_check_data_never_calls_it_surplus() -> None:
    text = template_text(build_payload(rec(status="check_data", leakage="-4800", band="100")))
    assert "₦4,800" in text and "don't add up" in text and "give or take ₦100" in text
    assert "surplus" not in text.lower() and "-₦" not in text


def test_missing_cash_day_is_mentioned() -> None:
    p = build_payload(rec(cash_counted=False))
    assert p.missing_cash_days == ["Wed 9 Dec"]
    assert "No cash count for Wed 9 Dec" in template_text(p)


def _p() -> AlertPayload:
    return build_payload(rec(band="2000"))


def test_wording_must_keep_exact_figure() -> None:
    assert valid_wording("About ₦19,200 of drinks went missing, give or take ₦2,000.", _p(), [])
    assert not valid_wording("About ₦19k of drinks went missing.", _p(), [])


def test_wording_cannot_add_numbers() -> None:
    assert not valid_wording("₦19,200 gap, that's ₦2,743 a day.", _p(), [])


def test_wording_cannot_accuse_even_without_a_name() -> None:
    assert not valid_wording("₦19,200 gap. Someone may have stolen drinks.", _p(), [])
    assert not valid_wording("₦19,200 gap. Check your staff.", _p(), [])


def test_wording_cannot_name_staff() -> None:
    assert not valid_wording("₦19,200 gap while Chidinma was on shift.", _p(), ["Chidinma Okafor"])
    assert valid_wording("₦19,200 gap in drinks.", _p(), ["Chidinma Okafor", "Al"])


class Writer:
    def __init__(self, text: str) -> None:
        self.text = text

    async def write(self, system, user, *, role="fast"):
        return self.text


async def test_bad_wording_falls_back_to_template() -> None:
    p = _p()
    assert await alert_text(Writer("Ada took ₦19,200"), p, ["Ada Obi"]) == template_text(p)
    good = "Hi! Wed: ₦19,200 of drinks left with no payment (give or take ₦2,000)."
    assert await alert_text(Writer(good), p, ["Ada Obi"]) == good


def test_units_sold_and_low_stock() -> None:
    a, b = uuid.uuid4(), uuid.uuid4()
    recs = [
        Reconciliation(
            by_item=[
                {"item_id": str(a), "units_sold": "20", "expected_value": "8000"},
                {"item_id": str(b), "units_sold": "-3", "expected_value": "-1050"},
            ]
        ),
        Reconciliation(by_item=[{"item_id": str(a), "units_sold": "8", "expected_value": "3200"}]),
    ]
    sold = units_sold_by_item(recs)
    assert sold == {str(a): (D(28), D(11200))}
    # 28 sold in 7 days = 4/day. 10 left = 2.5 days -> low. b never sold -> not listed.
    assert low_stock({a: D(10), b: D(5)}, sold, D(7)) == [(a, D(10), D("2.5"))]
    assert low_stock({a: D(40)}, sold, D(7)) == []
